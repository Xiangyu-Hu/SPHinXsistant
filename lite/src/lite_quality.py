"""Nonblocking frozen-reference monitoring and separate exact-anchor diagnostics.

No ranking, question, predicate or extraction algorithm is changed here. A report
binds native version IDs; it is a sidecar, never a new authority or corpus seal.
"""
from collections import Counter, defaultdict
from pathlib import Path
import os
import platform
import resource
import time
from .corpus_snapshot import digest, file_digest, read_json, read_records, write_json
from .lite_sources import require
from .lite_validate import validate_pair, integrity_pair
from . import lite_drift as drift
from .remediation_evaluation import current_availability, evaluate
from .retrieval_evaluation_io import validate_structure
from .retrieval_evaluation_reports import metric
from .retrieval_v2 import create_retriever

BENCHMARK_SHA = 'bac0b31b74410eaff00246e628187ee07c4aaefb8747ad076f090393b71d1ab7'
CONDITIONS = {'A': ('r1', 'previous'), 'B': ('r1', 'candidate'),
              'C': ('r2', 'previous'), 'D': ('r2', 'candidate')}
IMPLEMENTATION_FILES = ('src/lite_quality.py', 'src/lite_validate.py', 'src/lite_drift.py',
    'src/lite_baseline.py', 'src/lite_sources.py', 'src/retrieval_v1.py', 'src/retrieval_v2.py',
    'src/remediation_evaluation.py', 'src/retrieval_evaluation_criteria.py',
    'src/retrieval_evaluation_io.py', 'src/retrieval_evaluation_reports.py')


def summarize(rows):
    """Original metric formula with explicit, unchanged A/B/C and D scope."""
    return {'combined_primary': metric([r for r in rows if r['mode'] == 'combined' and r['group'] != 'D']),
            'documentation_only': metric([r for r in rows if r['mode'] == 'documentation_only']),
            'groups': {g: metric([r for r in rows if r['mode'] == 'combined' and r['group'] == g])
                       for g in ('A', 'B', 'C')},
            'diagnostic_D_questions': [r['id'] for r in rows if r['group'] == 'D'],
            'all_question_mode_combinations': len(rows)}


def transitions(previous, candidate, field='strict'):
    old = {(r['mode'], r['id']): r for r in previous}
    require(set(old) == {(r['mode'], r['id']) for r in candidate}, 'Comparison question sets differ')
    result = []
    for r in candidate:
        p = old[(r['mode'], r['id'])]
        row = {'mode': r['mode'], 'id': r['id'], 'group': r['group'],
               'previous': p[field], 'candidate': r[field], 'included_in_primary': r['group'] != 'D'}
        for k in (5, 10):
            key = 'hit_at_' + str(k)
            row['transition_at_' + str(k)] = ('LOST' if p[field][key] and not r[field][key] else
                'GAINED' if not p[field][key] and r[field][key] else 'RETAINED_HIT' if r[field][key] else 'RETAINED_MISS')
        result.append(row)
    return result


def loss_gain(rows, mode='combined'):
    primary = [r for r in rows if r['mode'] == mode and r['included_in_primary']]
    return {str(k): {kind.lower(): [r['id'] for r in primary if r['transition_at_' + str(k)] == kind]
                     for kind in ('LOST', 'GAINED')} for k in (5, 10)}


def anchor_outcome(row, requirements, label):
    ranks = []
    for req in requirements:
        ids = set(req[label + '_corpus_coverage']['single_chunk_ids'])
        ranks.append(next((x['rank'] for x in row['top_10'] if x['chunk_id'] in ids), None))
    return {'evidence_ranks': ranks, **{'hit_at_' + str(k): all(r is not None and r <= k for r in ranks) for k in (5, 10)}}


def version_aware(mapping, previous, candidate):
    """Same bilateral eligible set; unresolved requirements receive no hit/miss."""
    grouped = defaultdict(list)
    for row in mapping['requirements']:
        grouped[(row['mode'], row['question_id'])].append(row)
    old = {(r['mode'], r['id']): r for r in previous}
    diagnostics = []; excluded = []
    for row in candidate:
        key = (row['mode'], row['id']); reqs = grouped[key]
        eligible = all(r['mapping_uniqueness'] == 'UNIQUE' and r['source_content_state'] == 'UNCHANGED'
            and r['classification'] in ('UNCHANGED', 'MOVED') and
            r['base_corpus_coverage']['state'] == r['target_corpus_coverage']['state'] == 'SINGLE_CHUNK'
            and r['original_passage']['raw_sha256'] == r['target_passage']['raw_sha256'] for r in reqs)
        provenance = [{'requirement_id': r['requirement_id'], 'classification': r['classification'],
                       'frozen_locator_state': r['frozen_locator_state'], 'method': r['mapping_evidence'],
                       'original_passage': r['original_passage'], 'target_passage': r['target_passage']}
                      for r in reqs]
        if not eligible:
            excluded.append({'mode': row['mode'], 'id': row['id'], 'group': row['group'],
                'classifications': [r['classification'] for r in reqs], 'mapping': provenance,
                'outcome': 'NOT_SCORED_UNRESOLVED_OR_NOT_BILATERALLY_ELIGIBLE'})
            continue
        p = anchor_outcome(old[key], reqs, 'base'); c = anchor_outcome(row, reqs, 'target')
        diagnostics.append({'mode': row['mode'], 'id': row['id'], 'group': row['group'],
            'previous': p, 'candidate': c, 'mapping': provenance, 'included_in_primary': row['group'] != 'D',
            **{'transition_at_' + str(k): ('LOST' if p['hit_at_' + str(k)] and not c['hit_at_' + str(k)] else
                'GAINED' if not p['hit_at_' + str(k)] and c['hit_at_' + str(k)] else
                'RETAINED_HIT' if c['hit_at_' + str(k)] else 'RETAINED_MISS') for k in (5, 10)}})
    metrics = {}
    for mode in ('combined', 'documentation_only'):
        subset = [r for r in diagnostics if r['mode'] == mode and r['included_in_primary']]
        metrics[mode] = {'denominator': len(subset), 'eligible_ids': [r['id'] for r in subset],
            **{label: {str(k): {'numerator': sum(r[label]['hit_at_' + str(k)] for r in subset),
                'denominator': len(subset)} for k in (5, 10)} for label in ('previous', 'candidate')}}
    return {'method': 'Exact identical raw anchor contained in one verified chunk on each side; ALL_OF; no semantic equivalence inferred',
        'same_eligible_question_set_for_both_versions': True, 'frozen_outcomes_unchanged': True,
        'metrics': metrics, 'rows': diagnostics, 'excluded': excluded,
        'question_counts': {'total_question_modes': len(candidate), 'eligible_question_modes': len(diagnostics),
            'excluded_question_modes': len(excluded),
            'unresolved_question_modes': sum(any(c in ('UNRESOLVED', 'AMBIGUOUS_MAPPING', 'UNSUPPORTED_REQUIREMENT_TYPE')
                for c in r['classifications']) for r in excluded),
            'excluded_classifications': dict(Counter(c for r in excluded for c in r['classifications']))},
        'loss_gain': loss_gain(diagnostics),
        'ranking_only_regressions': [r for r in diagnostics if r['included_in_primary'] and
            any(r['transition_at_' + str(k)] == 'LOST' for k in (5, 10))],
        'attribution_limit': 'Observed ranking losses over identical, indexable anchors; surrounding source/corpus changes may affect scores. No causal ablation.'}


def decide(technical, *, losses=False, reference_warnings=False, diagnostic_errors=()):
    if technical['status'] != 'PASS':
        return {'decision': 'FAIL', 'publication_eligible': False, 'warnings': [],
                'previous_retained_on_failure': True}
    warnings = []
    if losses: warnings.append('ORDINARY_RETRIEVAL_LOSSES')
    if reference_warnings: warnings.append('CHANGED_STALE_OR_UNRESOLVED_REFERENCES')
    if diagnostic_errors: warnings.append('QUALITY_DIAGNOSTICS_UNAVAILABLE')
    return {'decision': 'WARNING' if warnings else 'PASS', 'publication_eligible': True,
            'warnings': warnings, 'scientific_admission_dependency': 'NONE'}


def attribution(changes, mapping):
    grouped = defaultdict(list)
    for r in mapping['requirements']: grouped[(r['mode'], r['question_id'])].append(r)
    for row in changes:
        reqs = grouped[(row['mode'], row['id'])]
        row['source_changes'] = dict(Counter(r['file_change_state'] for r in reqs))
        row['mapping_classifications'] = dict(Counter(r['classification'] for r in reqs))
        row['frozen_reference_states'] = dict(Counter(r['frozen_locator_state'] for r in reqs))
        row['reference_diagnostic'] = ('REVIEW_REQUIRED' if any(r['review_required'] for r in reqs)
                                       else 'EXACT_APPLICABLE_REFERENCES')
    return changes


def monitor(project, previous, candidate, full, output, *, benchmark=None):
    project = Path(project).resolve()
    previous, candidate, full, output = (Path(p).resolve() for p in (previous, candidate, full, output))
    for p in (previous, candidate, full, output):
        require(p.is_relative_to(project), 'Lite monitoring paths must stay inside the Lite workspace')
    for p in (previous, candidate, full, project / 'local-baseline', project / 'src', project / 'scripts',
              project / 'configs', project / 'tools', project / '.git', project / '.venv', project / '.venv-app'):
        require(not output.is_relative_to(p) and not p.is_relative_to(output), 'Protected monitoring output overlap')
    require(not output.exists() and not output.is_symlink(), 'Monitoring output already exists')
    output.mkdir(parents=True)
    started = time.perf_counter()
    code_before = {n: file_digest(project / n) for n in IMPLEMENTATION_FILES}
    inputs_before = {label: (file_digest(root / 'lite-manifest.json') if (root / 'lite-manifest.json').is_file() else None) for label, root in
                     (('previous', previous), ('candidate', candidate))}
    technical = validate_pair(project, previous, candidate, full)
    report = {'schema_version': 1, 'kind': 'lite-quality-sidecar', 'technical': technical,
              'conditions': {}, 'comparisons': {}, 'diagnostic_errors': [], 'benchmark': {},
              'implementation': code_before, 'inputs': inputs_before,
              'runtime': {'python': platform.python_version(), 'hash_seed': os.environ.get('PYTHONHASHSEED'),
                          'application_top_k': 5, 'diagnostic_top_k': 10},
              'limitations': ['Retrieval metrics do not establish scientific correctness of generated answers.',
                  'Frozen legacy queries and source predicates have documented specificity limitations.',
                  'Exact byte correspondence does not prove semantic applicability of modified source.',
                  'Local execution only; no LLM, Hosted validation or publication.'],
              'remote_writes': 0, 'release_publication': 'NOT_EXECUTED',
              'scientific_admission_dependency': 'NONE'}
    mapping = None
    if technical['status'] == 'PASS':
        try:
            require(os.environ.get('PYTHONHASHSEED') == '0', 'Reproducible evaluation requires PYTHONHASHSEED=0')
            benchmark = Path(benchmark) if benchmark is not None else project / 'local-baseline/benchmark.json'
            require(file_digest(benchmark) == BENCHMARK_SHA, 'Frozen benchmark checksum mismatch')
            spec = read_json(benchmark); validate_structure(spec); frozen = digest(spec)
            report['benchmark'] = {'id': spec['benchmark_id'], 'sha256': BENCHMARK_SHA,
                'questions': len(spec['questions']), 'groups': spec['counts'], 'configuration': spec['config'],
                'primary_combined_denominator': sum(q['group'] != 'D' for q in spec['questions']),
                'documentation_denominator': sum(q['group'] == 'A' for q in spec['questions']),
                'all_question_mode_combinations': len(spec['questions']) + sum(q['group'] == 'A' for q in spec['questions']), 'D_excluded_from_primary': True}
            rows = {}
            for label, (version, side) in CONDITIONS.items():
                print('Evaluating ' + label + ': ' + version + ' ' + side, flush=True)
                root = previous if side == 'previous' else candidate
                try:
                    records = read_records(root / 'corpus.jsonl'); docs = read_records(root / 'components/documentation.jsonl')
                    available = [a for mode in ('combined', 'documentation_only') for a in current_availability(spec, records, mode)]
                    def factory(path, k1, b, version=version):
                        try:
                            index = create_retriever(path, version=version, k1=k1, b=b)
                            if version != 'r1':
                                return index
                            class RequiredR1:
                                records = index.records
                                def search(self, *args, **kwargs):
                                    try:
                                        return index.search(*args, **kwargs)
                                    except Exception as error:
                                        technical.update(status='FAIL', publication_eligible=False)
                                        technical['errors'].append({'type': 'R1RetrievalFunctionality', 'message': str(error)})
                                        raise
                            return RequiredR1()
                        except Exception as error:
                            if version == 'r1':
                                technical.update(status='FAIL', publication_eligible=False)
                                technical['errors'].append({'type': 'R1IndexLoading', 'message': str(error)})
                            raise
                    t = time.perf_counter()
                    rows[label] = evaluate(spec, root / 'corpus.jsonl', root / 'components/documentation.jsonl',
                        factory, {'combined': len(records), 'documentation_only': len(docs)},
                        {(r['mode'], r['id']): r for r in available})
                    require(digest(spec) == frozen, 'Frozen benchmark mutated in memory')
                    write_json(output / (label + '-rows.json'), rows[label])
                    write_json(output / (label + '-availability.json'), available)
                    report['conditions'][label] = {'retriever': version, 'side': side, 'status': 'COMPLETE',
                        'corpus': technical['checks'][side], 'metrics': summarize(rows[label]),
                        'retriever_sha256': code_before['src/retrieval_v1.py' if version == 'r1' else 'src/retrieval_v2.py'],
                        'duration_seconds': time.perf_counter() - t, 'rows_sha256': file_digest(output / (label + '-rows.json'))}
                except Exception as error:
                    if version == 'r1' and isinstance(error, AssertionError):
                        # The reused evaluator asserts record count and Top-K consistency.
                        technical.update(status='FAIL', publication_eligible=False)
                        technical['errors'].append({'type': 'R1RetrievalInvariant', 'message': str(error)})
                    report['conditions'][label] = {'retriever': version, 'side': side, 'status': 'UNAVAILABLE'}
                    report['diagnostic_errors'].append({'stage': label, 'type': type(error).__name__, 'message': str(error)})
            base_state = drift.load_native(project, previous); target_state = drift.load_native(project, candidate)
            mapping = drift.analyze(spec, base_state, target_state, benchmark_sha256=BENCHMARK_SHA,
                implementation_contract=drift.implementation(project), base_rows=rows.get('A'), target_rows=rows.get('B'))
            drift.write_report(output / 'mapping', mapping)
            report['mapping'] = {'report_id': mapping['report_id'], 'summary': mapping['summary']}
            for version, a, b in (('r1', 'A', 'B'), ('r2', 'C', 'D')):
                if a in rows and b in rows:
                    changed = attribution(transitions(rows[a], rows[b]), mapping)
                    aware = version_aware(mapping, rows[a], rows[b])
                    write_json(output / (version + '-transitions.json'), changed)
                    write_json(output / (version + '-version-aware.json'), aware)
                    report['comparisons'][version] = {'frozen_loss_gain': loss_gain(changed),
                        'documentation_loss_gain': loss_gain(changed, 'documentation_only'),
                        'version_aware_metrics': aware['metrics'], 'version_aware_loss_gain': aware['loss_gain'],
                        'ranking_only_regressions': [{'mode': r['mode'], 'id': r['id'],
                            'previous': r['previous'], 'candidate': r['candidate']} for r in aware['ranking_only_regressions']],
                        'excluded_from_version_aware': len(aware['excluded']), 'version_aware_question_counts': aware['question_counts']}
            require(file_digest(benchmark) == BENCHMARK_SHA, 'Benchmark changed on disk')
        except Exception as error:
            report['diagnostic_errors'].append({'stage': 'quality', 'type': type(error).__name__, 'message': str(error)})
    # Revalidate integrity after monitoring; any mutation is a mandatory failure.
    if technical['status'] == 'PASS':
        try:
            integrity_pair(project, previous, candidate, full)
            require(all(file_digest(root / 'lite-manifest.json') == inputs_before[label]
                for label, root in (('previous', previous), ('candidate', candidate))), 'Input manifest changed')
        except Exception as error:
            technical.update(status='FAIL', publication_eligible=False)
            technical['errors'].append({'type': 'InputMutation', 'message': str(error)})
        if {n: file_digest(project / n) for n in IMPLEMENTATION_FILES} != code_before:
            technical.update(status='FAIL', publication_eligible=False)
            technical['errors'].append({'type': 'CodeMutation', 'message': 'Evaluation implementation changed during execution'})
    missing = set(CONDITIONS) - {k for k, v in report['conditions'].items() if v['status'] == 'COMPLETE'}
    if technical['status'] == 'PASS' and (missing or mapping is None):
        report['diagnostic_errors'].append({'stage': 'completeness', 'message': 'Incomplete four-condition comparison or mapping'})
    losses = any(any(c['frozen_loss_gain'][str(k)]['lost'] for k in (5, 10)) or
                 any(c['documentation_loss_gain'][str(k)]['lost'] for k in (5, 10)) or
                 bool(c['ranking_only_regressions']) for c in report['comparisons'].values())
    reference_warnings = mapping is not None and any(r['review_required'] for r in mapping['requirements'])
    report.update(decide(technical, losses=losses, reference_warnings=reference_warnings,
                         diagnostic_errors=report['diagnostic_errors']))
    report['duration_seconds'] = time.perf_counter() - started
    report['peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report['report_id'] = 'sha256-' + digest(report)
    write_json(output / 'technical.json', technical)
    write_json(output / 'quality-report.json', report)
    (output / 'summary.md').write_text(markdown(report), encoding='utf-8')
    checks = {f.relative_to(output).as_posix(): file_digest(f) for f in output.rglob('*') if f.is_file()}
    write_json(output / 'checksums.json', checks)
    return report


def markdown(report):
    lines = ['# Lite quality monitoring', '', 'Decision: **' + report['decision'] + '**; publication eligible: ' + str(report['publication_eligible']) + '.',
        '', 'Native identities and exact revisions are bound in quality-report.json. No publication was executed.', '',
        '| Condition | Retriever / corpus | Hit@5 | Hit@10 |', '|---|---|---:|---:|']
    for label, c in report['conditions'].items():
        if c['status'] == 'COMPLETE':
            m = c['metrics']['combined_primary']; n = m['n']
            lines.append(f"| {label} | {c['retriever']} / {c['side']} | {m['strict_hits_at_5']}/{n} | {m['strict_hits_at_10']}/{n} |")
        else: lines.append(f"| {label} | {c['retriever']} / {c['side']} | UNAVAILABLE | UNAVAILABLE |")
    lines += ['', 'Frozen primary: A/B/C groups; D diagnostics excluded. Documentation-only is reported separately. No denominator is selected after ranking.',
              '', 'Warnings: ' + str(report['warnings']), '', 'Diagnostic errors: ' + str(report['diagnostic_errors']), '',
              'Mapping summary: ' + str(report.get('mapping', {}).get('summary')), '']
    for version, c in report['comparisons'].items():
        lines += ['## ' + version.upper(), '', 'Frozen losses/gains: ' + str(c['frozen_loss_gain']), '',
                  'Version-aware shared eligible metrics: ' + str(c['version_aware_metrics']), '',
                  'Observed ranking losses over identical indexable anchors: ' + str(c['ranking_only_regressions']), '']
    lines += report['limitations'] + ['', 'Scientific admission dependency: NONE. Ordinary losses and unresolved references do not block publication.', '']
    return '\n'.join(lines)
