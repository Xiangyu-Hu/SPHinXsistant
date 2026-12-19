"""Private local verified versions, atomic state, and an exclusive process owner.

Only this managed root may be cleaned. Accepted research evidence is never a
storage root. POSIX local filesystem and one owning process are required.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

from .corpus_snapshot import canonical, checked_file, file_digest, read_json
from .lite_git import require
from . import lite_release_package as package

FORMAT = 1
MARKER = {'kind': 'lite-runtime-storage', 'schema_version': FORMAT}


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def no_links(path):
    require('..' not in Path(path).parts, 'Parent traversal in storage path')
    p = Path(path).absolute()
    require(not any(x.is_symlink() for x in (p, *p.parents)), 'Symlink storage path')
    return p


def atomic_json(path, value):
    """Linearization point: os.replace. Pre-replace errors leave old state intact.

    Return directory durability errors instead of raising after replacement: the
    caller must complete its in-memory swap when the new state is already visible.
    """
    path = Path(path); no_links(path)
    fd, name = tempfile.mkstemp(prefix='.state-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(canonical(value)); stream.flush(); os.fsync(stream.fileno())
        os.replace(name, path)
        try:
            fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try: os.fsync(fd)
            finally: os.close(fd)
        except OSError:
            return 'DIRECTORY_FSYNC_FAILED_AFTER_REPLACE'
        return None
    finally:
        if os.path.exists(name): os.unlink(name)


class LocalVersions:
    def __init__(self, root):
        project = Path(__file__).resolve().parents[1]
        root = no_links(root)
        require(root == project/'state/lite-runtime/runtime-data' or
                (root.name == 'runtime-data' and any(root.parent.is_relative_to(project/'state'/scope)
                 and root.parent != project/'state'/scope for scope in ('lite6','lite6_public','lite7','lite10'))), 'Unapproved runtime storage root')
        self.root = root
        require(not root.exists() or root.is_dir(), 'Invalid runtime storage root')
        if root.exists():
            require((root/'.lite-runtime.json').is_file() and
                    read_json(checked_file(root, '.lite-runtime.json')) == MARKER, 'Existing root is not managed storage')
        else:
            root.mkdir(parents=True, mode=0o700)
            atomic_json(root/'.lite-runtime.json', MARKER)
        no_links(root/'.owner.lock')
        self._owner = (root/'.owner.lock').open('a')
        try: fcntl.flock(self._owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self._owner.close()
            raise ValueError('Runtime storage already owned by another manager/process') from None
        self.closed = False
        for name in ('versions', 'staging', 'receipts'):
            path = no_links(root/name)
            path.mkdir(exist_ok=True, mode=0o700)
        self.scratch = root/'staging'
        # Only abandoned staging owned by this root. Never follow links.
        for path in self.scratch.iterdir():
            if path.name.startswith('stage-'):
                if path.is_symlink(): path.unlink()
                elif path.is_dir(): shutil.rmtree(path)
                elif path.is_file(): path.unlink()

    def close(self):
        if not self.closed:
            fcntl.flock(self._owner, fcntl.LOCK_UN); self._owner.close(); self.closed = True

    @contextmanager
    def stage(self):
        require(not self.closed, 'Storage closed')
        no_links(self.scratch)
        with tempfile.TemporaryDirectory(prefix='stage-', dir=self.scratch) as name:
            yield Path(name)

    def version(self, identity):
        require(isinstance(identity, str) and re.fullmatch(r'sha256-[0-9a-f]{64}', identity),
                'Invalid local native version path')
        return no_links(self.root/'versions'/identity)

    def verify(self, identity, expected_package=None):
        target = self.version(identity)
        with self.stage() as stage:
            envelope = package.verify_bundle(target/'bundle', stage)
        require(envelope['native']['version_id'] == identity, 'Conflicting local native version')
        if expected_package:
            require(file_digest(target/'bundle/release.json') == expected_package,
                    'Conflicting local package identity')
        require(package.native_integrity(target/'native') == envelope['native'],
                'Restored local native differs from package')
        require(read_json(checked_file(target, 'expert-metadata.json')) == {
            'corpus_sha256': envelope['native']['corpus_sha256'],
            'upstreams': envelope['native']['upstreams']}, 'Corrupt local Expert metadata')
        return target, envelope

    def register(self, bundle, stage):
        """Publish a complete immutable version directory; no overwrites."""
        prepared = Path(stage)/'prepared'
        prepared.mkdir()
        envelope = package.verify_bundle(bundle, stage, restore_to=prepared/'native')
        identity = envelope['native']['version_id']; target = self.version(identity)
        if target.exists():
            self.verify(identity, file_digest(Path(bundle)/'release.json'))
            return target
        shutil.copytree(bundle, prepared/'bundle')
        atomic_json(prepared/'expert-metadata.json', {'corpus_sha256': envelope['native']['corpus_sha256'],
                                                     'upstreams': envelope['native']['upstreams']})
        # Flush payload before a persistent activation can reference it. Versions
        # are immutable by API/ownership, not by a claim of OS sandbox protection.
        for path in prepared.rglob('*'):
            if path.is_file():
                with path.open('rb') as stream: os.fsync(stream.fileno())
        for path in [p for p in prepared.rglob('*') if p.is_dir()] + [prepared]:
            fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
            try: os.fsync(fd)
            finally: os.close(fd)
        os.rename(prepared, target)
        fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
        return target

    def read_state(self):
        path = no_links(self.root/'active.json')
        if not path.exists(): return None
        state = read_json(path)
        require(set(state) == {'schema_version','epoch','active','previous','activated_at',
                              'hold','reason','receipt','durability'} and state['schema_version'] == FORMAT
                and type(state['epoch']) is int and state['epoch'] > 0, 'Invalid activation state')
        for key in ('active', 'previous'):
            entry = state[key]
            if entry is None:
                require(key == 'previous', 'Missing active state')
                continue
            require(set(entry) == {'native_version_id','package_identity','upstreams','corpus_sha256','record_count'},
                    'Invalid activation binding')
            self.version(entry['native_version_id'])
            require(re.fullmatch('[0-9a-f]{64}', entry['package_identity']), 'Invalid package binding')
        hold = state['hold']
        require(set(hold) == {'enabled','pinned_version','reason'} and type(hold['enabled']) is bool
                and isinstance(hold['reason'], str), 'Invalid rollback hold')
        require(hold['pinned_version'] == (state['active']['native_version_id'] if hold['enabled'] else None),
                'Rollback pin/state mismatch')
        require(isinstance(state['reason'], str) and isinstance(state['activated_at'], str)
                and isinstance(state['receipt'], dict), 'Invalid activation receipt')
        return state

    def commit(self, state):
        return atomic_json(self.root/'active.json', state)

    def receipt(self, receipt):
        # Append-only, unique event files; no questions, exceptions or credentials.
        fd, name = tempfile.mkstemp(prefix='event-', suffix='.json', dir=self.root/'receipts')
        with os.fdopen(fd, 'wb') as stream: stream.write(canonical(receipt))
        return Path(name)

    def cleanup(self, protected, *, keep=2):
        """Explicit only. Keep active/previous/all leases plus newest extra versions."""
        require(type(keep) is int and keep >= 2, 'Retention must keep at least two versions')
        versions = []
        for p in (self.root/'versions').iterdir():
            self.version(p.name)
            require(p.is_dir(), 'Invalid version directory')
            versions.append(p)
        newest = sorted(versions, key=lambda p: p.stat().st_mtime_ns, reverse=True)
        retained = set(protected) | {p.name for p in newest[:keep]}
        removed = []
        for p in versions:
            if p.name not in retained:
                shutil.rmtree(p); removed.append(p.name)
        return removed
