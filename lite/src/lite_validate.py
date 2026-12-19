"""Mandatory Lite integrity, independent parity and application R1 health checks."""
import math
from pathlib import Path
from .corpus_snapshot import digest, read_records, read_json, verify_snapshot
from .lite_git import require
from .retrieval_v1 import RetrievalV1, tokenize


def retrieval_health(root, factory=RetrievalV1):
    """Exercise the actual application index and repeatable Top-K 5 search."""
    path = Path(root) / 'corpus.jsonl'
    expected = read_records(path)
    index = factory(path)
    require(index.records == expected and bool(expected), 'R1 index has incorrect records')
    queries = []
    for record in (expected[0], expected[len(expected)//2], expected[-1]):
        terms = tokenize(record['content'])[:6]
        if terms:
            queries.append(' '.join(terms))
    require(bool(queries), 'No usable content for basic retrieval')
    checked = []
    for query in queries:
        ten = index.search(query, top_k=10)
        five = index.search(query, top_k=5)
        again = index.search(query, top_k=5)
        signature = lambda rows: [(x.record['chunk_id'], x.score) for x in rows]
        require(bool(five) and signature(five) == signature(again) == signature(ten[:5]),
                'R1 retrieval empty, nondeterministic or Top-K inconsistent')
        require(len(five) <= 5 and len(ten) <= 10 and
                len({x.record['chunk_id'] for x in ten}) == len(ten), 'Invalid R1 Top-K results')
        by_id = {r['chunk_id']: r for r in expected}
        require(all(x.record == by_id.get(x.record['chunk_id']) and math.isfinite(x.score)
                    and x.score > 0 and x.lexical_score > 0 for x in ten), 'R1 retrieval returned invalid evidence/scores')
        checked.append({'query': query, 'top_5_ids': [x.record['chunk_id'] for x in five],
                        'scores_hex': [x.score.hex() for x in five]})
    return {'loading': 'PASS', 'retrieval_functionality': 'PASS', 'application_top_k': 5,
            'records': len(expected), 'queries': checked}


def integrity_pair(project, previous, candidate, full):
    from .incremental_corpus import current_contract
    from .lite_baseline import verify_baseline
    fp = digest(current_contract(project))
    checks = {label: verify_baseline(project, root, fp)
              for label, root in (('previous', previous), ('candidate', candidate))}
    manifest = read_json(Path(candidate) / 'lite-manifest.json')['identity']
    require(manifest['parent'] == checks['previous']['baseline_id'], 'Wrong candidate parent binding')
    checks['independent_full'] = verify_snapshot(Path(full), fp)
    require(checks['independent_full']['build_compatibility'] == 'COMPATIBLE', 'Incompatible full reference')
    provenance = read_json(Path(full) / 'build-provenance.json')
    require(provenance['upstreams'] == checks['candidate']['upstreams'], 'Wrong independent full revisions')
    from .lite_build import compare_full
    checks['parity'] = compare_full(candidate, full)
    return checks


def validate_pair(project, previous, candidate, full, *, health=retrieval_health):
    """Catch mandatory failures into a publication-blocking result, never quality loss."""
    result = {'status': 'FAIL', 'publication_eligible': False, 'previous_retained_on_failure': True,
              'checks': {}, 'errors': []}
    try:
        result['checks'] = integrity_pair(project, previous, candidate, full)
        for label, root in (('previous', previous), ('candidate', candidate)):
            result['checks'][label + '_r1'] = health(root)
        result.update(status='PASS', publication_eligible=True)
    except Exception as error:
        result['errors'].append({'type': type(error).__name__, 'message': str(error)})
    return result
