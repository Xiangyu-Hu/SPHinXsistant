"""Small native technical package: exact bytes, source proofs and extraction contract.

This is an integrity envelope, not a publisher authorization or scientific gate.
"""
from pathlib import Path
import re
import shutil
from .corpus_snapshot import (SnapshotError, checked_file, digest, file_digest,
                              read_json, read_records, write_json)
from .incremental_corpus import current_contract, _verify_materialized
from .lite_sources import REPOSITORIES, verify_proof, require

CORE = ('corpus.jsonl', 'selection.json', 'inventory.json', 'extraction-graph.json',
        'build-contract.json', 'components/sys.jsonl', 'components/sim.jsonl',
        'components/documentation.jsonl')
MANIFEST = 'lite-manifest.json'
PARITY_FILES = ('corpus.jsonl', 'selection.json', 'inventory.json', 'extraction-graph.json')


def files(root):
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), 'Invalid package root')
    result = {}
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink(), 'Symlink in native package')
        if path.is_dir():
            continue
        relative = path.relative_to(root).as_posix()
        require(path.is_file(), 'Nonregular native package member')
        if relative != MANIFEST:
            result[relative] = file_digest(checked_file(root, relative))
    return result


def copy_technical(source, output, *, layout='input'):
    """Copy only technical data to a new directory, without shared links."""
    source, output = Path(source), Path(output)
    require(not output.exists() and not output.is_symlink(), 'Output already exists')
    require(not output.resolve().is_relative_to(source.resolve()) and
            not source.resolve().is_relative_to(output.resolve()), 'Protected baseline overlap')
    selection = read_json(checked_file(source, 'selection.json'))
    output.mkdir()
    for relative in CORE:
        dest = output / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(checked_file(source, relative), dest)
    for item in selection:
        relative = item['repository'] + '/' + item['path']
        original = (layout + '/repos/' if layout == 'input' else 'sources/') + relative
        dest = output / 'input/repos' / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(checked_file(source, original), dest)
        dest.chmod(0o755 if item['git_mode'] == '100755' else 0o644)


def copy_notices(source, output):
    source, output = Path(source), Path(output)
    require(source.is_dir() and not source.is_symlink(), 'Missing notices')
    for path in source.rglob('*'):
        require(not path.is_symlink(), 'Symlink notice')
        if path.is_file():
            dest = output / 'notices' / path.relative_to(source)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)


def seal(project, root, upstreams, proofs, *, parent=None, history=None,
         validation='BOOTSTRAP_IMPORTED'):
    root = Path(root)
    require(set(upstreams) == set(REPOSITORIES), 'Missing upstreams')
    write_json(root / 'source-proofs.json', proofs)
    corpus = read_records(root / 'corpus.jsonl')
    identity = {'upstreams': upstreams, 'build_fingerprint': digest(read_json(root / 'build-contract.json')),
                'corpus_sha256': file_digest(root / 'corpus.jsonl'), 'record_count': len(corpus),
                'parent': parent, 'historical_provenance': history, 'validation': validation,
                'files': files(root)}
    write_json(root / MANIFEST, {'schema_version': 1, 'kind': 'lite-technical-corpus',
                                'version_id': 'sha256-' + digest(identity), 'identity': identity})
    return verify_baseline(project, root, identity['build_fingerprint'])


def verify_baseline(project, root, expected_fingerprint, *, expected_id=None):
    root = Path(root)
    manifest = read_json(checked_file(root, MANIFEST))
    require(set(manifest) == {'schema_version', 'kind', 'version_id', 'identity'} and
            type(manifest['schema_version']) is int and manifest['schema_version'] == 1 and
            manifest['kind'] == 'lite-technical-corpus', 'Unsupported native manifest')
    identity = manifest['identity']
    require(manifest['version_id'] == 'sha256-' + digest(identity), 'Native identity mismatch')
    require(expected_id is None or manifest['version_id'] == expected_id, 'Unexpected native version')
    require(identity['validation'] in ('BOOTSTRAP_IMPORTED', 'FULL_INCREMENTAL_PARITY_PASS'), 'Unvalidated baseline')
    require(identity['files'] == files(root), 'Native payload missing/corrupt/unexpected')
    require(set(CORE) | {'source-proofs.json'} <= set(identity['files']), 'Incomplete native package')
    require({'notices/licenses/Apache-2.0-SPHinXsys.txt', 'notices/licenses/MIT-SPHinXsim.txt'} <=
            set(identity['files']), 'Missing license notices')
    require(identity['build_fingerprint'] == expected_fingerprint == digest(current_contract(project)) ==
            digest(read_json(root / 'build-contract.json')), 'Incompatible extraction contract')
    if identity['validation'] == 'FULL_INCREMENTAL_PARITY_PASS':
        parity = read_json(checked_file(root, 'parity.json'))
        require(set(parity) == set(PARITY_FILES) and all(
            row.get('exact_bytes_equal') is True and row.get('sha256') == file_digest(root / name)
            for name, row in parity.items()), 'Invalid retained parity evidence')
    selection = read_json(root / 'selection.json')
    proofs = read_json(root / 'source-proofs.json')
    require(set(proofs) == set(identity['upstreams']) == set(REPOSITORIES), 'Incomplete source proofs')
    for repo, proof in proofs.items():
        require(proof['repository'] == repo and verify_proof(proof, selection) == identity['upstreams'][repo],
                'Wrong source revision binding')
    report = _verify_materialized(project, root, selection, read_json(root / 'inventory.json'),
                                  read_json(root / 'extraction-graph.json'))
    rows = read_records(root / 'corpus.jsonl')
    require(type(identity['record_count']) is int and len(rows) == identity['record_count'] and
            file_digest(root / 'corpus.jsonl') == identity['corpus_sha256'], 'Corpus identity mismatch')
    require(all(re.fullmatch(r'(?:[0-9a-f]{40}|doc-[0-9a-f]{64})', r['chunk_id']) for r in rows),
            'Invalid portable chunk identity')
    return {**report, 'baseline_id': manifest['version_id'], 'upstreams': identity['upstreams'],
            'corpus_sha256': identity['corpus_sha256'], 'build_compatibility': 'COMPATIBLE'}


def bootstrap(project, source, output):
    """Import the Phase A verified subset; never regenerate its corpus."""
    project, source, output = map(Path, (project, source, output))
    require(source.resolve().is_relative_to(project.resolve()) and
            output.resolve().is_relative_to(project.resolve()), 'Bootstrap must remain in the Lite workspace')
    for protected in ('src', 'scripts', 'configs', 'tools', '.git', '.venv', '.venv-app', 'local-baseline'):
        location = (project / protected).resolve()
        require(not output.resolve().is_relative_to(location) and
                not location.is_relative_to(output.resolve()), 'Protected bootstrap output overlap')
    checkpoint = read_json(project / 'LITE_WORKSPACE_CHECKPOINT.json')['initial_corpus']
    for relative, expected in checkpoint['files'].items():
        require(file_digest(checked_file(source, relative)) == expected, 'Changed initial corpus input')
    require(digest(current_contract(project)) == checkpoint['build_fingerprint'], 'Incompatible extraction contract')
    copy_technical(source, output)
    copy_notices(source / 'notices', output)
    return seal(project, output, checkpoint['upstreams'], read_json(source / 'git-proofs.json')['target'],
                history={k: checkpoint[k] for k in ('baseline_id', 'archive_sha256')})
