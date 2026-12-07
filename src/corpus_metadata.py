"""Captured provenance for loaded records; independent of optional Expert use.

This consumer validates binding, not institutional authority. Deployment supplies
metadata only after the existing trusted selector has completed successfully.
"""
from copy import deepcopy
import hashlib
import inspect
import json
from pathlib import Path
import re


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def _hex(value, size):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{%d}' % size, value) is not None


class CorpusMetadata:
    def __init__(self, records, corpus_path, metadata_path=None, retriever=None):
        self._upstreams = {}
        self.metadata_reason = 'missing_metadata'
        self._construction = None
        self._selection = {}
        self.corpus_sha256 = None
        self.retrieval_version = None
        self._retrieval = {}
        try:
            raw = Path(corpus_path).read_bytes()
            if [json.loads(line) for line in raw.splitlines() if line] != records:
                raise ValueError('Loaded records differ')
            self.corpus_sha256 = hashlib.sha256(raw).hexdigest()
            if metadata_path:
                metadata = json.loads(Path(metadata_path).read_text(encoding='utf-8'))
                if metadata['corpus_sha256'] != self.corpus_sha256:
                    raise ValueError('Snapshot mismatch')
                upstreams = metadata['upstreams']
                if not isinstance(upstreams, dict) or not upstreams or not all(
                    k in ('SPHinXsys', 'SPHinXsim') and _hex(v, 40) for k, v in upstreams.items()
                ):
                    raise ValueError('Invalid revisions')
                # Optional construction identity is all-or-nothing, never guessed.
                construction = metadata.get('construction')
                if construction is not None:
                    contract = construction['contract']
                    if not (_hex(construction['build_fingerprint'], 64)
                            and canonical_hash(contract) == construction['build_fingerprint']
                            and type(contract['contract_version']) is int and contract['contract_version'] == 1
                            and isinstance(contract['extraction']['documentation_version'], str)
                            and isinstance(contract['runtime'], dict)
                            and _hex(contract['external_chunker_commit'], 40)):
                        raise ValueError('Invalid construction identity')
                    self._construction = deepcopy(construction)
                selection = metadata.get('selection', {})
                if (not isinstance(selection, dict) or not set(selection) <= {'generation','parent_id','state_sha'}
                        or ('generation' in selection and (type(selection['generation']) is not int or selection['generation'] < 0))
                        or ('parent_id' in selection and not isinstance(selection['parent_id'], str))
                        or ('state_sha' in selection and not _hex(selection['state_sha'], 40))):
                    raise ValueError('Invalid selected identity')
                self._upstreams = deepcopy(upstreams)
                self._selection = deepcopy(selection)
                self.metadata_reason = 'bound_snapshot'
        except (OSError, ValueError, KeyError, TypeError):
            self._upstreams = {}; self._construction = None; self._selection = {}
            self.metadata_reason = 'invalid_or_mismatched_metadata'
        if retriever is not None:
            implementation = type(retriever)
            if implementation.__module__ == 'src.retrieval_v1' and implementation.__name__ == 'RetrievalV1':
                source = Path(inspect.getfile(implementation))
                self.retrieval_version = ('src.retrieval_v1.RetrievalV1@sha256:' +
                    hashlib.sha256(source.read_bytes()).hexdigest())
                self._retrieval = {'k1': retriever.k1, 'b': retriever.b}

    @property
    def upstreams(self):
        return deepcopy(self._upstreams)

    def logging_fields(self):
        construction = self._construction
        provenance = {'corpus_sha256': self.corpus_sha256,
                      'metadata_status': self.metadata_reason,
                      'retrieval_parameters': deepcopy(self._retrieval)}
        if construction:
            contract = construction['contract']
            provenance['construction'] = {
                'build_fingerprint': construction['build_fingerprint'],
                'external_chunker_commit': contract['external_chunker_commit'],
                'documentation_version': contract['extraction']['documentation_version'],
                'runtime': deepcopy(contract['runtime'])}
        provenance.update(deepcopy(self._selection))
        return {'corpus_revisions': self.upstreams,
                'chunking_version': ('corpus-build-contract-sha256:' + construction['build_fingerprint']
                                     if construction else None),
                'retrieval_version': self.retrieval_version,
                'corpus_provenance': provenance}
