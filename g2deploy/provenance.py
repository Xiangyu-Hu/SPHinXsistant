"""Selected metadata snapshot, using the existing content-addressed asset primitive."""
import os
from .common import require, digest, read
from .expert import _snapshot
from pathlib import Path


def prepare(config, sha, selection):
    if selection is None:
        return None
    lite = selection.get('status') == 'LITE_RELEASE_VERIFIED'
    selected = selection['native'] if lite else selection['parent']
    require(selected['corpus_sha256'] == sha, 'SELECTION_CORPUS_MISMATCH')
    value = {'corpus_sha256': sha, 'upstreams': selected['upstreams']}
    if selection.get('construction') is not None:
        value['construction'] = selection['construction']
    # parent_id is the existing generic selected-corpus identifier. Lite has no
    # Strict Registry generation or state SHA; full Release identity is retained
    # separately in the launch identity and original selection evidence.
    value['selection'] = ({'parent_id': selected['version_id']} if lite else
                          {'parent_id': selected['node_id'], 'generation': selection['generation'],
                           'state_sha': selection['state_sha']})
    return _snapshot(Path(config['state_root']).resolve()/'expert-assets', value)


def environment(spec):
    asset = spec.get('corpus_metadata')
    if not asset:
        return {}
    require(digest(asset['path']) == asset['sha256'], 'CORPUS_METADATA_CHANGED')
    require(read(asset['path'])['corpus_sha256'] == spec['corpus_sha256'], 'CORPUS_METADATA_MISMATCH')
    return {'SPHINX_CORPUS_METADATA': asset['path']}


def bind_environment(spec):
    os.environ.pop('SPHINX_CORPUS_METADATA', None)
    os.environ.update(environment(spec))


def binding(assistant, spec):
    environment(spec)
    context = getattr(assistant, 'metadata_context', None)
    if spec.get('corpus_metadata'):
        require(context is not None and context.metadata_reason == 'bound_snapshot'
                and context.corpus_sha256 == spec['corpus_sha256'], 'CORPUS_METADATA_BINDING_MISMATCH')
        actual = read(spec['corpus_metadata']['path'])
        fields = context.logging_fields()
        require(fields['corpus_revisions'] == actual['upstreams'], 'CORPUS_METADATA_BINDING_MISMATCH')
        if actual.get('construction'):
            require(fields['chunking_version'] == 'corpus-build-contract-sha256:' + actual['construction']['build_fingerprint'],
                    'CONSTRUCTION_METADATA_BINDING_MISMATCH')
    return context.logging_fields() if context is not None else None
