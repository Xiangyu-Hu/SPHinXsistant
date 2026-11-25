"""Prepare explicitly synthetic demo inputs from the accepted retained corpus."""
import hashlib
import argparse
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = '280c1577e2821584e72219324513a7e290b53b0022f913f71545a3d40d45fe83'
REVISIONS = {'SPHinXsim': 'c4a98ca45496c5d617379f7c08d5053d49d6e20b',
             'SPHinXsys': '64d6069f7469c4171f7807e7e3118a6d7dee06a5'}


def prepare(source):
    source = Path(source).resolve()
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError('Accepted retained corpus digest mismatch')
    folder = ROOT / 'development/demo'
    folder.mkdir(parents=True, exist_ok=True)
    if source != folder / 'corpus.jsonl':
        shutil.copyfile(source, folder / 'corpus.jsonl')
    rows = [json.loads(line) for line in raw.splitlines()]
    evidence = next(r for r in rows if r['source_path'].endswith('installation-windows.md')
                    and 'If `cl` is not found' in r['content'])
    def write(name, value):
        (folder / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    write('corpus-metadata.json', {'corpus_sha256': EXPECTED, 'upstreams': REVISIONS,
          'provenance': 'Accepted g3-stock-cli-receipt.json parent; digest verified local copy',
          'source': 'Explicitly supplied digest-verified local delivery asset'})
    entry = {'id': 'synthetic-windows-cl', 'synthetic': True,
             'question': 'What should I do if cl is not found when building SPHinXsim on Windows?',
             'variants': ['How do I fix cl not found on Windows for SPHinXsim?'],
             'answer': 'Synthetic test reference: if cl is not found, reopen a Visual Studio developer shell and rerun configure. This is simulated review, not genuine expert validation.',
             'review_status': 'approved', 'authorized': True, 'enabled': True,
             'review': {'reviewer': 'Synthetic test reviewer', 'date': '2026-11-25',
                        'reference': 'Simulated authorization for local functional verification only'},
             'reviewed_revisions': {'SPHinXsim': REVISIONS['SPHinXsim']},
             'applicability': {'allow_unchanged_evidence': False},
             'evidence': [{'repository': evidence['repository'], 'source_path': evidence['source_path'],
                           'chunk_id': evidence['chunk_id'],
                           'content_sha256': hashlib.sha256(evidence['content'].encode()).hexdigest()}]}
    write('expert-qa.synthetic.json', {'schema_version': 1, 'entries': [entry]})
    stale = json.loads(json.dumps(entry))
    stale.update(id='synthetic-version-rejection', question='Demonstrate an incompatible expert reference version.', variants=[])
    stale['reviewed_revisions']['SPHinXsim'] = '0' * 40
    write('expert-qa.synthetic.json', {'schema_version': 1, 'entries': [entry, stale]})
    print(json.dumps({'records': len(rows), 'sha256': EXPECTED, 'synthetic': True}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--corpus', type=Path, required=True,
                        help='Accepted corpus asset; SHA-256 is enforced before use')
    prepare(parser.parse_args().corpus)
