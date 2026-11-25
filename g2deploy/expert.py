"""Snapshot optional expert configuration beside, never inside, corpus storage."""
import hashlib
import json
import os
from pathlib import Path
import re
from .common import digest, require


def _snapshot(root, value):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False) + '\n').encode()
    return _bytes_snapshot(root, raw)


def _bytes_snapshot(root, raw):
    sha = hashlib.sha256(raw).hexdigest()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / (sha + '.json')
    if not path.exists():
        # Atomic publication with the same durable primitive as service state.
        # Preserve QA bytes exactly, including invalid JSON for normal abstention.
        import tempfile
        fd, name = tempfile.mkstemp(dir=root)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(raw); stream.flush(); os.fsync(stream.fileno())
            os.replace(name, path)
            directory = os.open(root, os.O_DIRECTORY)
            try: os.fsync(directory)
            finally: os.close(directory)
        finally:
            if os.path.exists(name): os.unlink(name)
    require(digest(path) == sha, 'EXPERT_SNAPSHOT_CHANGED')
    return {'path': str(path.resolve()), 'sha256': sha}


def prepare(config, corpus_sha256, selection=None):
    """Selection is supplied only after the existing selector has validated it.

    No caller-supplied version sidecar or local checkout HEAD replaces that receipt.
    Missing optional QA/metadata remains an ordinary RAG fallback.
    """
    settings = config.get('expert', {})
    require(isinstance(settings, dict) and set(settings) <= {'enabled', 'qa_path'},
            'INVALID_EXPERT_CONFIGURATION')
    require(type(settings.get('enabled', False)) is bool, 'INVALID_EXPERT_CONFIGURATION')
    root = Path(config['state_root']).resolve() / 'expert-assets'
    result = {'enabled': settings.get('enabled', False), 'qa': None, 'metadata': None,
              'upstreams': {}, 'qa_state': 'not_configured'}
    qa = settings.get('qa_path')
    if qa:
        require(isinstance(qa, str), 'INVALID_EXPERT_CONFIGURATION')
        try:
            result['qa'] = _bytes_snapshot(root, Path(qa).read_bytes())
            result['qa_state'] = 'snapshot'
        except OSError:
            result['qa_state'] = 'unavailable'
    if selection is not None:
        parent = selection['parent']
        require(parent['corpus_sha256'] == corpus_sha256, 'SELECTION_CORPUS_MISMATCH')
        upstreams = parent.get('upstreams')
        require(isinstance(upstreams, dict) and set(upstreams) == {'SPHinXsys', 'SPHinXsim'}
                and all(isinstance(v, str) and re.fullmatch('[0-9a-f]{40}', v)
                        for v in upstreams.values()), 'INVALID_SELECTED_UPSTREAMS')
        result['upstreams'] = upstreams
        result['metadata'] = _snapshot(root, {'corpus_sha256': corpus_sha256,
                                             'upstreams': upstreams})
    result['fingerprint'] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    return result


def environment(spec):
    expert = spec.get('expert', {})
    env = {'SPHINX_EXPERT_ENABLED': '1' if expert.get('enabled') else '0'}
    for field, name in [('qa', 'SPHINX_EXPERT_QA_PATH'),
                        ('metadata', 'SPHINX_EXPERT_CORPUS_METADATA')]:
        if expert.get(field):
            asset = expert[field]
            require(digest(asset['path']) == asset['sha256'], 'EXPERT_SNAPSHOT_CHANGED')
            env[name] = asset['path']
    return env


def bind_environment(spec):
    for name in ('SPHINX_EXPERT_MODE', 'SPHINX_EXPERT_ENABLED', 'SPHINX_EXPERT_QA_PATH',
                 'SPHINX_EXPERT_CORPUS_METADATA'):
        os.environ.pop(name, None)
    os.environ.update(environment(spec))


def binding(assistant, spec):
    """Verify the captured Skill object, independently of current shell variables."""
    environment(spec)  # Detect post-publication mutation of rollback assets.
    skill = assistant.expert_skill
    expected = spec.get('expert', {})
    require(skill.enabled == bool(expected.get('enabled')), 'EXPERT_ENABLE_BINDING_MISMATCH')
    if skill.enabled:
        require(skill.records == assistant.retriever.records, 'EXPERT_RECORD_BINDING_MISMATCH')
        if expected.get('metadata') and skill.metadata_reason == 'bound_snapshot':
            require(skill.upstreams == expected['upstreams'], 'EXPERT_METADATA_BINDING_MISMATCH')
        elif expected.get('metadata'):
            # Optional invalid metadata must abstain, while ordinary RAG stays up.
            # A changed pinned asset remains an integrity failure above.
            require(not skill.upstreams, 'EXPERT_METADATA_BINDING_MISMATCH')
    return {'enabled': skill.enabled, 'metadata_reason': skill.metadata_reason,
            'upstreams': skill.upstreams, 'collection_status': skill.load_reason,
            'configuration_fingerprint': expected.get('fingerprint')}


def same_configuration(left, right):
    return left.get('expert') == right.get('expert')
