"""Read-only single-process corpus updates, offline recovery and explicit rollback.

No polling starts on import/construction. No Gradio callbacks, CI construction,
scientific admission, remote writes or credential persistence are involved.
"""
from dataclasses import dataclass
import json
import hashlib
from pathlib import Path
import re
from threading import Event, Lock, RLock, Thread, current_thread
import time

from .corpus_snapshot import digest, file_digest, read_json
from .lite_git import require
from . import lite_releases as releases
from .lite_release_package import ASSETS, REPOSITORY
from .lite_runtime import RuntimeProvider, ExpertConfiguration, build_generation, plain
from .lite_runtime_storage import LocalVersions, timestamp

MAX_ASSET_BYTES = 256 * 1024**2
MAX_TOTAL_BYTES = 300 * 1024**2
MAX_METADATA_BYTES = 2 * 1024**2


class _BoundedResponse:
    def __init__(self, response): self.response = response
    def __enter__(self): self.response.__enter__(); return self
    def __exit__(self, *args): return self.response.__exit__(*args)
    def __getattr__(self, name): return getattr(self.response, name)
    def read(self, n):
        raw = self.response.read(min(n, MAX_ASSET_BYTES+1))
        require(len(raw) <= MAX_ASSET_BYTES, 'Consumer response exceeds size budget')
        return raw


class _BoundedOpener:
    def __init__(self, opener): self.opener = opener
    def open(self, *args, **kwargs): return _BoundedResponse(self.opener.open(*args, **kwargs))


def readonly_transport(token=None):
    """PUBLIC_ANONYMOUS_READ by default; optional explicit read token stays in memory.

    Reuse the Lite 5 API, redirect policy and 120-second per-request timeout. Cap
    response allocation in addition to checking announced sizes before download.
    """
    transport = releases.GitHubTransport(token, write=False)
    transport.opener = _BoundedOpener(transport.opener)
    return transport


@dataclass(frozen=True)
class Selection:
    descriptor: dict
    envelope: dict


class ReleaseConsumer:
    def __init__(self, transport, *, repository=REPOSITORY):
        require(repository == REPOSITORY, 'Unconfigured consumer repository')
        require(not getattr(transport, 'write', False), 'Consumer requires read-only transport')
        self.transport = transport

    def latest(self):
        t = self.transport
        repo = t.repository()
        require(repo and repo['full_name'] == REPOSITORY and repo['private'] is False, 'Wrong consumer repository or non-public target')
        release = t.latest()
        releases.header(release, published=True)
        assets = releases.asset_map(t, release)
        require(set(assets) == set(ASSETS)|{'release.json'}, 'Missing mandatory Release assets')
        total = 0
        for name, asset in assets.items():
            size = asset['size']
            require(type(size) is int and 0 < size <= MAX_ASSET_BYTES, 'Consumer asset exceeds size budget')
            if name != 'corpus.tar.gz':
                require(size <= MAX_METADATA_BYTES, 'Oversized Release metadata')
            total += size
        require(total <= MAX_TOTAL_BYTES, 'Consumer package exceeds size budget')
        raw = t.download(assets['release.json'])
        require(isinstance(raw, bytes) and len(raw) == assets['release.json']['size'], 'Interrupted Release metadata')
        require(len(raw) <= MAX_METADATA_BYTES, 'Oversized Release envelope')
        envelope = json.loads(raw)
        require(envelope['repository'] == REPOSITORY and envelope['tag'] == release['tag_name'],
                'Release envelope repository/tag conflict')
        native = envelope['native']
        require(type(native['record_count']) is int and 0 < native['record_count'] <= 100000,
                'Consumer corpus exceeds record budget')
        # Only non-secret, relevant identity fields. Readiness is still contingent
        # on all four actual bytes and the complete native proofs being verified.
        descriptor = {'id': release['id'], 'tag': release['tag_name'],
            'published_at': release['published_at'], 'envelope_sha256': hashlib.sha256(raw).hexdigest(),
            'assets': {n: {k: a.get(k) for k in ('id','url','size','updated_at','digest')}
                       for n, a in sorted(assets.items())}}
        return Selection(descriptor, envelope)

    def download(self, selection, output, scratch):
        # Use the existing downloader/verifier, with a thin budget/read-only view
        # so even a changed asset list is size-checked before network allocation.
        parent = self
        transferred = [0.0]
        class View:
            def assets(self, rid):
                rows = parent.transport.assets(rid)
                require({a['name']: {k:a.get(k) for k in ('id','url','size','updated_at','digest')}
                         for a in rows} == selection.descriptor['assets'], 'Release assets changed during download')
                return rows
            def download(self, asset):
                require(0 < asset['size'] <= MAX_ASSET_BYTES, 'Oversized consumer asset')
                started = time.perf_counter()
                try: return parent.transport.download(asset)
                finally: transferred[0] += time.perf_counter()-started
        release = {'id': selection.descriptor['id'], 'url': releases.API+'/releases/'+str(selection.descriptor['id']),
            'tag_name': selection.descriptor['tag'], 'draft': False, 'prerelease': False,
            'published_at': selection.descriptor['published_at']}
        started = time.perf_counter()
        envelope = releases.download(View(), release, output, scratch)
        require(envelope == selection.envelope and file_digest(Path(output)/'release.json') ==
                selection.descriptor['envelope_sha256'], 'Release package changed during download')
        self.last_download_metrics = {'asset_transfer': transferred[0],
            'download_package_verification': time.perf_counter()-started-transferred[0]}
        return envelope


def _reason(reason):
    require(isinstance(reason, str) and 0 < len(reason) <= 240 and
            not re.search(r'(?i)bearer|token|password|secret|api.?key', reason), 'Invalid administrative reason')
    return ' '.join(reason.split())


def _binding(generation):
    m = generation.feedback_metadata()
    return {k:m[k] for k in ('native_version_id','package_identity','upstreams','corpus_sha256','record_count')}


def _failure_code(error):
    # Classify internally; never serialize third-party exception strings (which
    # can include URLs, credentials or arbitrary response bodies).
    message = str(error).lower()
    for needle, code in (
        ('checksum', 'CHECKSUM_MISMATCH'), ('stale prepared candidate: local', 'STALE_LOCAL_ACTIVATION'),
        ('stale discovery', 'STALE_LOCAL_ACTIVATION'), ('latest changed', 'STALE_REMOTE_LATEST'),
        ('conflicting', 'CONFLICTING_IDENTITY'), ('different verified package', 'RUNTIME_PACKAGE_BINDING'),
        ('health', 'RUNTIME_HEALTH_FAILED'), ('symlink', 'UNSAFE_PATH'),
        ('unsafe', 'UNSAFE_ARCHIVE'), ('missing', 'MISSING_REQUIRED_INPUT'),
        ('wrong', 'INVALID_IDENTITY'), ('corrupt', 'CORRUPT_LOCAL_OR_REMOTE_PACKAGE')):
        if needle in message: return code
    if isinstance(error, TimeoutError): return 'TRANSPORT_TIMEOUT'
    if isinstance(error, OSError): return 'IO_FAILURE'
    return 'VALIDATION_OR_OPERATION_FAILED'


class CorpusUpdateManager:
    def __init__(self, root, consumer=None, *, expert=ExpertConfiguration(), builder=build_generation,
                 polling_interval=900):
        require(isinstance(polling_interval, (int,float)) and polling_interval >= 1,
                'Polling interval must be at least one second')
        self.storage = LocalVersions(root)
        self.consumer = consumer
        self.expert = expert
        self.builder = builder
        self.provider = RuntimeProvider()
        self._control = RLock()
        self._update = Lock()
        self._rollback = Lock()
        self._stop = Event()
        self._thread = None
        self.interval = polling_interval
        self.last_status = None
        self.discovered = None
        self.prepared = None
        self._closed = False
        self._closing = False
        try:
            self._state = self.storage.read_state()
            if self._state is not None:
                active = self._state['active']
                path, _ = self.storage.verify(active['native_version_id'], active['package_identity'])
                generation = self._build(path)
                require(_binding(generation) == active, 'Recovered runtime/state binding mismatch')
                if self._state['previous']:
                    p = self._state['previous']
                    _, previous_envelope = self.storage.verify(p['native_version_id'], p['package_identity'])
                    require({k:previous_envelope['native'][{'native_version_id':'version_id'}.get(k,k)]
                             for k in ('native_version_id','corpus_sha256','upstreams','record_count')} ==
                            {k:v for k,v in p.items() if k != 'package_identity'},
                            'Corrupt previous activation binding')
                self.provider._active = generation
        except BaseException:
            self.storage.close()
            raise

    def _build(self, path):
        g = self.builder(path, expert=self.expert)
        require(g.validation['status'] == 'PASS', 'Runtime health validation failed')
        envelope = read_json(Path(path)/'bundle/release.json')
        native = envelope['native']
        require(g.version_id == native['version_id'] and
                g.metadata['package_identity'] == file_digest(Path(path)/'bundle/release.json') and
                g.metadata['corpus_sha256'] == native['corpus_sha256'] and
                g.metadata['record_count'] == len(g.records) == native['record_count'] and
                plain(g.metadata['upstreams']) == native['upstreams'] and
                g.retrieval is g.answering.retriever and
                g.retrieval.corpus_path == Path(path)/'native/corpus.jsonl',
                'Prepared runtime belongs to a different verified package')
        require(g.metadata['top_k'] == 5 and g.metadata['retrieval'] == 'R1', 'Wrong application retrieval')
        return g

    def _epoch(self): return self._state['epoch'] if self._state else 0

    def _result(self, status, *, previous=None, selection=None, generation=None,
                reason=None, failure=None, durations=None):
        receipt = {'schema_version': 1, 'timestamp': timestamp(), 'outcome': status,
            'previous_active_native_version': previous,
            'discovered_release': selection.descriptor if selection else None,
            'discovered_native_version': selection.envelope['native']['version_id'] if selection else None,
            'activated_native_version': generation.version_id if generation else
                (self._state['active']['native_version_id'] if self._state else None),
            'runtime': generation.feedback_metadata() if generation else self.provider.metadata(),
            'runtime_validation': plain(generation.validation) if generation else None,
            'reason': reason, 'failure_classification': failure, 'durations_seconds': durations or {}}
        return receipt

    def _record(self, receipt):
        self.last_status = receipt
        try: self.storage.receipt(receipt)
        except OSError:
            # Activation success is already durable in active.json; logging cannot
            # turn a committed activation into a reported failed update.
            receipt['receipt_warning'] = 'EVENT_LOG_WRITE_FAILED'
        return json.loads(json.dumps(receipt))

    def _activate(self, generation, expected_epoch, *, selection=None, rollback=False, reason='REMOTE_UPDATE'):
        start = time.perf_counter()
        # No network/index work under the provider lock. Persistent commit and
        # pointer swap share this short lock, so requests see one whole generation.
        with self._control, self.provider._lock:
            require(not self._closing and not self._closed, 'Manager closing')
            require(self._epoch() == expected_epoch, 'Stale prepared candidate: local activation changed')
            previous = self._state['active'] if self._state else None
            require(rollback or not (self._state and self._state['hold']['enabled']), 'Rollback hold prevents activation')
            receipt = self._result('ROLLED_BACK' if rollback else 'UPDATED',
                previous=previous['native_version_id'] if previous else None, selection=selection,
                generation=generation, reason=reason)
            state = {'schema_version': 1, 'epoch': expected_epoch+1, 'active': _binding(generation),
                'previous': previous, 'activated_at': timestamp(),
                'hold': {'enabled': rollback, 'pinned_version': generation.version_id if rollback else None,
                         'reason': reason if rollback else ''}, 'reason': reason, 'receipt': receipt, 'durability': None}
            warning = self.storage.commit(state)  # replace is the durable selection boundary
            self._state = state
            self.provider._active = generation
            if warning: receipt['durability_warning'] = warning
        receipt['durations_seconds']['activation'] = time.perf_counter()-start
        return receipt

    def check_once(self):
        require(not self._closed and not self._closing, 'Manager closed')
        if not self._update.acquire(blocking=False):
            return self._result('BUSY', reason='UPDATE_ALREADY_IN_PROGRESS')
        started = time.perf_counter(); phase = 'DISCOVERY'
        try:
            with self._control:
                epoch = self._epoch(); previous = self._state['active']['native_version_id'] if self._state else None
            require(self.consumer is not None, 'No remote transport configured')
            selected = self.consumer.latest(); self.discovered = selected.descriptor | {
                'native_version_id': selected.envelope['native']['version_id']}
            with self._control:
                require(self._epoch() == epoch, 'Stale discovery: local activation changed')
                if self._state and self._state['hold']['enabled']:
                    return self._record(self._result('HELD', previous=previous, selection=selected,
                        reason='PERSISTENT_ROLLBACK_HOLD'))
                active = self._state['active'] if self._state else None
                if active and active['native_version_id'] == selected.envelope['native']['version_id']:
                    require(active['package_identity'] == selected.descriptor['envelope_sha256'],
                            'Conflicting package for active native identity')
                    # Reject changed asset metadata, even on a same-version poll.
                    accepted = self._state['receipt'].get('discovered_release')
                    if accepted:
                        require(accepted == selected.descriptor, 'Conflicting Release metadata for active package')
                    return self._record(self._result('NO_CHANGE', previous=previous, selection=selected,
                        reason='ACTIVE_PACKAGE_UNCHANGED'))
            phase = 'DOWNLOAD_OR_PACKAGE'
            with self.storage.stage() as stage:
                identity = selected.envelope['native']['version_id']
                version = self.storage.version(identity)
                if version.exists():
                    version, envelope = self.storage.verify(identity, selected.descriptor['envelope_sha256'])
                    require(envelope == selected.envelope, 'Conflicting cached Release envelope')
                    downloaded = 0.0
                    transfer_metrics = {'asset_transfer': 0.0, 'download_package_verification': 0.0,
                                        'storage_restore_and_verification': 0.0}
                else:
                    t = time.perf_counter()
                    self.consumer.download(selected, stage/'bundle', stage)
                    downloaded = time.perf_counter()-t
                    t = time.perf_counter()
                    version = self.storage.register(stage/'bundle', stage)
                    transfer_metrics = dict(self.consumer.last_download_metrics)
                    transfer_metrics['storage_restore_and_verification'] = time.perf_counter()-t
                verified = time.perf_counter()-started
                phase = 'RUNTIME_PREPARATION'
                generation = self._build(version)
                self.prepared = generation.feedback_metadata()
                phase = 'LATEST_RECHECK'
                fresh = self.consumer.latest()
                require(fresh == selected, 'Stale prepared candidate: authoritative latest changed')
                phase = 'ACTIVATION'
                result = self._activate(generation, epoch, selection=selected)
                result['durations_seconds'].update(download_and_verification=downloaded,
                    discovery_storage_verification=verified, **plain(generation.metrics), **transfer_metrics,
                    complete_check=time.perf_counter()-started)
                # State receipt contains the success identity; extra timings are
                # operational observations appended separately, not authority.
                return self._record(result)
        except Exception as error:
            status = 'INVALID_RELEASE' if phase in ('DISCOVERY','DOWNLOAD_OR_PACKAGE','LATEST_RECHECK') and \
                isinstance(error, (ValueError, KeyError, TypeError)) else 'UPDATE_FAILED'
            return self._record(self._result(status, previous=previous, reason=phase,
                failure=type(error).__name__+':'+_failure_code(error), selection=locals().get('selected')))
        finally:
            self._update.release()

    def rollback(self, version_id=None, *, reason):
        require(not self._closed and not self._closing, 'Manager closed')
        with self._rollback:
            return self._rollback_to(version_id, reason=reason)

    def _rollback_to(self, version_id=None, *, reason):
        reason = _reason(reason)
        with self._control:
            require(self._state is not None, 'No active runtime to roll back')
            epoch = self._epoch(); previous = self._state['active']['native_version_id']
            eligible = self._state['previous']
            identity = version_id or (eligible['native_version_id'] if eligible else None)
            require(identity and identity != previous, 'No distinct previous verified version')
        try:
            path, _ = self.storage.verify(identity)
            generation = self._build(path)
            return self._record(self._activate(generation, epoch, rollback=True, reason=reason))
        except Exception as error:
            return self._record(self._result('UPDATE_FAILED', previous=previous,
                reason='ROLLBACK_PREPARATION_OR_ACTIVATION', failure=type(error).__name__+':'+_failure_code(error)))

    def resume(self, *, reason):
        reason = _reason(reason)
        with self._control, self.provider._lock:
            require(not self._closed and not self._closing and self._state, 'No active manager')
            state = json.loads(json.dumps(self._state))
            state['epoch'] += 1
            state['hold'] = {'enabled': False, 'pinned_version': None, 'reason': ''}
            state['reason'] = reason
            state['receipt'] = self._result('RESUMED', reason=reason)
            state['receipt']['discovered_release'] = self._state['receipt'].get('discovered_release')
            warning = self.storage.commit(state)
            self._state = state
            if warning: state['receipt']['durability_warning'] = warning
        return self._record(state['receipt'])

    def status(self):
        with self._control:
            return json.loads(json.dumps({'active': self.provider.metadata(), 'previous': self._state['previous'] if self._state else None,
                'hold': dict(self._state['hold']) if self._state else None,
                'latest_discovered': self.discovered, 'prepared_runtime': self.prepared,
                'verified_local_versions': sorted(p.name for p in (self.storage.root/'versions').iterdir()),
                'last_update': self.last_status, 'polling': bool(self._thread and self._thread.is_alive())}))

    def cleanup(self, *, keep=2):
        require(not self._closed and not self._closing, 'Manager closed')
        with self._update, self._rollback, self._control, self.provider._lock:
            protected = self.provider.leased_versions()
            if self._state:
                protected |= {self._state[k]['native_version_id'] for k in ('active','previous') if self._state[k]}
            return self.storage.cleanup(protected, keep=keep)

    def start(self):
        with self._control:
            require(not self._closed and not self._closing, 'Manager closed')
            if self._thread and self._thread.is_alive(): return False
            self._stop.clear()
            self._thread = Thread(target=self._poll, name='lite-corpus-poll', daemon=True)
            self._thread.start()
            return True

    def _poll(self):
        # First poll occurs after the interval. check_once is available immediately.
        while not self._stop.wait(self.interval):
            try: self.check_once()
            except Exception: pass  # Status is recorded by check_once; keep current runtime.

    def stop(self, timeout=5):
        self._stop.set()
        thread = self._thread
        if thread and thread is not current_thread(): thread.join(timeout)
        return not (thread and thread.is_alive())

    def close(self):
        with self._control: self._closing = True
        require(self.stop(), 'Poll still running: retry close after bounded network operation')
        with self._update, self._rollback, self._control, self.provider._lock:
            self.provider._closed = True
            require(not self.provider._leases, 'In-flight leases must finish before releasing storage ownership')
            self.storage.close(); self._closed = True
