"""One owned, read-only application generation and short request leases.

The accepted R1 and GroundedAnswerV1 algorithms are inherited unchanged. Only
construction is adapted to inject an independently built R1 and pinned Expert
metadata. Callers must acquire one lease for an entire answer/feedback operation.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from types import MappingProxyType
import json
import time

from .corpus_snapshot import file_digest, read_json
from .lite_git import require
from .retrieval_v1 import RetrievalV1
from .grounded_answer_v1 import GroundedAnswerV1
from .expert_grounded_skill import ExpertGroundedAnsweringSkill


def freeze(value):
    if isinstance(value, dict):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(freeze(v) for v in value)
    return value


def plain(value):
    if hasattr(value, 'items'):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    return value


class _SealedR1(RetrievalV1):
    """Use exactly R1 construction/search, then seal its owned index containers."""
    def __setattr__(self, name, value):
        require(not getattr(self, '_sealed', False), 'Runtime index is sealed')
        super().__setattr__(name, value)

    def seal(self):
        for name in ('records', 'term_frequencies', 'document_lengths', 'idf'):
            setattr(self, name, freeze(getattr(self, name)))
        self._sealed = True


@dataclass(frozen=True)
class _SkillView:
    _skill: object

    @property
    def enabled(self): return self._skill.enabled

    @property
    def upstreams(self): return self._skill.upstreams

    @property
    def records(self): return self._skill.records

    def evaluate(self, query): return self._skill.evaluate(query)


class _BoundAnswer(GroundedAnswerV1):
    def __init__(self, retriever, skill):
        self.retriever = retriever
        self.expert_skill = skill
        self._sealed = True

    def __setattr__(self, name, value):
        require(not getattr(self, '_sealed', False), 'Answering generation is sealed')
        super().__setattr__(name, value)


class _SealedSkill(ExpertGroundedAnsweringSkill):
    def __setattr__(self, name, value):
        require(not getattr(self, '_sealed', False), 'Expert context is sealed')
        super().__setattr__(name, value)


@dataclass(frozen=True)
class ExpertConfiguration:
    enabled: bool = False
    collection_path: Path | None = None
    allow_synthetic: bool = False


@dataclass(frozen=True, eq=False)
class RuntimeGeneration:
    metadata: object
    validation: object
    _assistant: object
    metrics: object

    @property
    def version_id(self):
        return self.metadata['native_version_id']

    @property
    def answering(self):
        return self._assistant

    @property
    def retrieval(self):
        return self._assistant.retriever

    @property
    def records(self):
        return self.retrieval.records

    def feedback_metadata(self):
        # Bound independently of Expert enablement; Lite 7 will pass this through
        # the existing logger/callback boundary without rereading active state.
        return plain(self.metadata)

    def answer(self, query, **kwargs):
        require(kwargs.get('top_k', 5) == 5, 'Application R1 Top-K must be 5')
        result = self._assistant.answer(query, **kwargs)
        result['corpus_generation'] = self.feedback_metadata()
        for source in result['sources']:
            source['source_revision'] = self.metadata['upstreams'][source['repository']]
            source['native_version_id'] = self.version_id
        return result


def build_generation(version, *, expert=ExpertConfiguration(), index_factory=_SealedR1):
    """Called only after storage verification; no LLM or environment Expert import."""
    started = time.perf_counter()
    version = Path(version)
    envelope = read_json(version/'bundle/release.json')
    native = envelope['native']; corpus = version/'native/corpus.jsonl'
    require(file_digest(corpus) == native['corpus_sha256'], 'Runtime corpus checksum mismatch')
    before_index = time.perf_counter()
    retriever = index_factory(corpus)
    index_seconds = time.perf_counter()-before_index
    require(isinstance(retriever, _SealedR1), 'Expected owned application R1 index')
    require(len(retriever.records) == native['record_count'] and
            retriever.corpus_path == corpus, 'Runtime corpus/index binding mismatch')
    # Compare parsed records, not just count; the original R1 loader is preserved.
    rows = [json.loads(line) for line in corpus.read_text().splitlines() if line]
    require(rows == retriever.records, 'Runtime records differ from verified corpus')
    skill = _SealedSkill(retriever.records, corpus, enabled=expert.enabled,
        collection_path=expert.collection_path, metadata_path=version/'expert-metadata.json',
        allow_synthetic=expert.allow_synthetic)
    if expert.enabled:
        require(skill.metadata_reason == 'bound_snapshot' and skill.upstreams == native['upstreams']
                and skill.records == retriever.records, 'Expert generation binding mismatch')
    probes = []
    for query in ('SPHinXsys fluid dynamics', 'SPHinXsim configuration'):
        hits = retriever.search(query, top_k=5)
        require(0 < len(hits) <= 5 and all(h.record in retriever.records for h in hits),
                'Runtime deterministic retrieval health failed')
        again = retriever.search(query, top_k=5)
        require([h.record['chunk_id'] for h in hits] == [h.record['chunk_id'] for h in again],
                'Non-deterministic runtime retrieval')
        probes.append({'chunk_ids': [h.record['chunk_id'] for h in hits]})
    require(file_digest(corpus) == native['corpus_sha256'], 'Corpus changed during runtime preparation')
    expert_metadata = {'enabled': skill.enabled, 'metadata_reason': skill.metadata_reason,
        'collection_status': skill.load_reason, 'collection_sha256':
        file_digest(expert.collection_path) if expert.enabled and expert.collection_path and
        Path(expert.collection_path).is_file() else None}
    # The original evaluator serializes entries to JSON, so keep its private
    # entries as ordinary owned data; expose only a facade to requests below.
    retriever.seal()
    # Freeze records and revisions; entries stay private to the Skill evaluator.
    skill.records = retriever.records if expert.enabled else ()
    skill.upstreams = freeze(skill.upstreams)
    skill._sealed = True
    assistant = _BoundAnswer(retriever, _SkillView(skill))
    metadata = {'native_version_id': native['version_id'], 'corpus_sha256': native['corpus_sha256'],
        'record_count': native['record_count'], 'upstreams': native['upstreams'],
        'package_identity': file_digest(version/'bundle/release.json'), 'release_tag': envelope['tag'],
        'quality_decision': read_json(version/'bundle/validation.json')['decision'],
        'retrieval': 'R1', 'top_k': 5, 'expert': expert_metadata}
    validation = {'status': 'PASS', 'loading': 'PASS', 'r1_index': 'PASS',
        'grounded_answering': 'PASS', 'application_top_k': 5, 'probes': probes,
        'scope': 'PACKAGE_BINDING_AND_RUNTIME_FUNCTIONALITY; NO_SCIENTIFIC_ADMISSION'}
    return RuntimeGeneration(freeze(metadata), freeze(validation), assistant,
        freeze({'index_seconds': index_seconds, 'runtime_seconds': time.perf_counter()-started}))


class RuntimeProvider:
    """Single process ownership. Leases retain old objects without a retired cache."""
    def __init__(self):
        self._lock = RLock()
        self._active = None
        self._leases = {}
        self._closed = False

    @contextmanager
    def acquire(self):
        with self._lock:
            require(not self._closed, 'Runtime provider closed')
            generation = self._active
            require(generation is not None, 'No active runtime')
            self._leases[generation] = self._leases.get(generation, 0)+1
        try:
            yield generation
        finally:
            with self._lock:
                count = self._leases[generation]-1
                if count: self._leases[generation] = count
                else: del self._leases[generation]

    def metadata(self):
        with self._lock:
            return self._active.feedback_metadata() if self._active else None

    def leased_versions(self):
        with self._lock:
            return {g.version_id for g in self._leases}
