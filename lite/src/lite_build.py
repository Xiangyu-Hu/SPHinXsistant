"""Local construction orchestration, with independent full-reference workers."""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tarfile
import time
from .corpus_snapshot import digest, file_digest, read_json, write_json, verify_snapshot
from .corpus_snapshot_build import build_full_snapshot
from .incremental_corpus import build_incremental, current_contract
from .lite_baseline import copy_technical, copy_notices, seal, verify_baseline, PARITY_FILES
from .lite_sources import detect, checkout, verify_sources, require, REPOSITORIES, _git

ADAPTER_FILES = ('src/lite_build.py', 'src/lite_sources.py', 'src/lite_baseline.py',
                 'src/incremental_corpus.py', 'scripts/lite_maintain.py')


def orchestration(project):
    return {'version': 'lite-construction-v1',
            'files': {n: file_digest(Path(project) / n) for n in ADAPTER_FILES}}


def compare_full(candidate, full):
    """The same four exact comparisons used by upstream_provenance.compare_full."""
    comparisons = {n: {'sha256': file_digest(Path(candidate) / n),
                       'exact_bytes_equal': (Path(candidate) / n).read_bytes() == (Path(full) / n).read_bytes()}
                   for n in PARITY_FILES}
    require(all(v['exact_bytes_equal'] for v in comparisons.values()),
            'Four-artifact parity failed: ' + ', '.join(n for n, v in comparisons.items() if not v['exact_bytes_equal']))
    return comparisons


def worker(project, kind, base, source, output, frozen_path):
    """Separate processes give independent peak RSS and construction evidence."""
    frozen = read_json(frozen_path)
    contract = frozen['build_contract']
    fp = digest(contract)
    require(current_contract(project) == contract, 'Extraction contract changed')
    require(verify_sources(project, source, frozen['upstreams']) ==
            (frozen['selection'], frozen['proofs']), 'Frozen source state changed')
    started = time.perf_counter()
    if kind == 'incremental':
        result = build_incremental(project, base, source, output, expected_fingerprint=fp,
                                   baseline_format='lite')
    else:
        result = build_full_snapshot(project, source, output,
            {'chunker_commit': contract['external_chunker_commit'], 'project_head': frozen['project_head'],
             'build_contract': contract, 'upstreams': frozen['upstreams'], 'selection': frozen['selection']},
            identity_scheme='portable-v1')
    require(verify_sources(project, source, frozen['upstreams']) ==
            (frozen['selection'], frozen['proofs']), 'Source changed during construction')
    metrics = {'kind': kind, 'duration_seconds': time.perf_counter() - started,
               'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, 'result': result}
    write_json(Path(output).parent / (kind + '-metrics.json'), metrics)
    return metrics


def run_worker(project, kind, base, source, output, frozen):
    env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'PYTHONHOME', 'GITHUB_TOKEN', 'GH_TOKEN')}
    env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED='0', TMPDIR=str(Path(project) / 'state/tmp'))
    with (Path(output).parent / (kind + '.log')).open('x') as log:
        subprocess.run([sys.executable, '-B', '-m', 'src.lite_build', kind, str(project),
                        str(base), str(source), str(output), str(frozen)], cwd=project,
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    return read_json(Path(output).parent / (kind + '-metrics.json'))


def maintain(project, baseline, source, output, *, detection=None, benchmark=None, benchmark_mode="local-original"):
    require(benchmark_mode in ("local-original","unavailable","original-public"), "Unsupported benchmark mode")
    project, baseline, source, output = (Path(p).resolve() for p in (project, baseline, source, output))
    for path in (baseline, source, output):
        require(path.is_relative_to(project), 'All inputs and outputs must remain in the Lite workspace')
    for protected in (baseline, source, project / 'local-baseline', project / 'tools', project / 'src',
                      project / 'scripts', project / 'configs', project / '.venv', project / '.git'):
        require(not output.is_relative_to(protected) and not protected.is_relative_to(output), 'Protected output overlap')
    require(not output.exists() and not output.is_symlink(), 'Output already exists')
    contract = current_contract(project)
    fp = digest(contract)
    previous = verify_baseline(project, baseline, fp)
    original_manifest_sha = file_digest(baseline / 'lite-manifest.json')
    detected = detect(previous['upstreams']) if detection is None else detection
    require(detected['previous'] == previous['upstreams'] and set(detected['target']) == set(REPOSITORIES),
            'Detection does not match the verified previous source pair')
    if detection is not None:
        require(set(detected['changed']) == {r for r in detected['target'] if detected['target'][r] != previous['upstreams'][r]}
                and len(detected['changed']) == len(set(detected['changed'])), 'Incorrect frozen changed-source set')
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / 'detection.json', detected)
    if not detected['changed']:
        result = {'status': 'NO_CHANGE', 'baseline_id': previous['baseline_id'], 'detection': detected,
                  'corpus_version_created': False}
        write_json(output / 'report.json', result)
        return result
    try:
        checkout(source, detected['target'])
        selection, proofs = verify_sources(project, source, detected['target'])
        implementation = orchestration(project)
        write_json(output / 'orchestration.json', implementation)
        frozen = {'upstreams': detected['target'], 'selection': selection, 'proofs': proofs,
                  'build_contract': contract, 'project_head': _git(project, 'rev-parse', 'HEAD').decode().strip()}
        write_json(output / 'frozen-inputs.json', frozen)
        print(json.dumps({'stage': 'incremental', 'target': detected['target']}), flush=True)
        inc = run_worker(project, 'incremental', baseline, source, output / 'incremental', output / 'frozen-inputs.json')
        print(json.dumps({'stage': 'full_reference', 'incremental_seconds': inc['duration_seconds']}), flush=True)
        full = run_worker(project, 'full', baseline, source, output / 'full', output / 'frozen-inputs.json')
        require(verify_snapshot(output / 'full', fp)['build_compatibility'] == 'COMPATIBLE', 'Invalid independent full reference')
        comparisons = compare_full(output / 'incremental', output / 'full')
        candidate = output / 'candidate'
        copy_technical(output / 'incremental', candidate)
        copy_notices(baseline / 'notices', candidate)
        license_bindings = {}
        for repo, revision in detected['target'].items():
            raw = _git(source / 'repos' / repo, 'show', revision + ':LICENSE')
            dest = candidate / 'notices/target-licenses' / (repo + '.txt')
            dest.parent.mkdir(parents=True, exist_ok=True)
            # This generation is new; historical notice copies remain separate.
            dest.write_bytes(raw)
            license_bindings[repo] = {'revision': revision, 'source_path': 'LICENSE', 'sha256': file_digest(dest)}
        write_json(candidate / 'target-license-bindings.json', license_bindings)
        write_json(candidate / 'lite-orchestration.json', implementation)
        write_json(candidate / 'parity.json', comparisons)
        packaged = seal(project, candidate, detected['target'], proofs, parent=previous['baseline_id'],
                        validation='FULL_INCREMENTAL_PARITY_PASS')
        require(verify_sources(project, source, detected['target']) == (selection, proofs), 'Target changed before finalization')
        require(orchestration(project) == implementation, 'Orchestration changed during construction')
        require(verify_baseline(project, baseline, fp) == previous and
                file_digest(baseline / 'lite-manifest.json') == original_manifest_sha, 'Previous baseline changed')
        archive = output / 'candidate.tar.gz'
        with tarfile.open(archive, 'x:gz') as tar:
            for path in sorted(candidate.rglob('*')):
                require(not path.is_symlink(), 'Unsafe package file')
                if path.is_file():
                    tar.add(path, arcname=path.relative_to(candidate).as_posix(), recursive=False)
        result = {'status': 'TECHNICAL_PASS', 'detection': detected, 'previous_baseline_id': previous['baseline_id'],
                  'candidate': packaged, 'baseline_records': previous['records'], 'candidate_records': packaged['records'],
                  'reuse': inc['result']['summary'], 'parity': comparisons,
                  'incremental_duration_seconds': inc['duration_seconds'], 'full_duration_seconds': full['duration_seconds'],
                  'incremental_peak_rss_kib': inc['peak_rss_kib'], 'full_peak_rss_kib': full['peak_rss_kib'],
                  'package_bytes': archive.stat().st_size, 'package_sha256': file_digest(archive),
                  'uncompressed_package_bytes': sum(p.stat().st_size for p in candidate.rglob('*') if p.is_file()),
                  'extraction_fingerprint': fp, 'orchestration_fingerprint': digest(implementation),
                  'exact_source_spans': 'PASS_ALL_RECORDS', 'quality_monitoring': 'LITE_4_NOT_EXECUTED',
                  'remote_writes': 0, 'previous_baseline_unchanged': True}
        if benchmark_mode == 'unavailable':
            require(benchmark is None, 'Supplied benchmark cannot silently become unavailable')
            from .lite_public import monitor_unavailable
            quality = monitor_unavailable(project, baseline, candidate, output / 'full', output / 'quality')
        else:
            from .lite_quality import monitor
            quality = monitor(project, baseline, candidate, output / 'full', output / 'quality', benchmark=benchmark)
        result.update(status=quality['decision'], publication_eligible=quality['publication_eligible'],
                      quality_monitoring='COMPLETED' if not quality['diagnostic_errors'] else 'INCOMPLETE',
                      quality_report={'path': 'quality/quality-report.json', 'report_id': quality['report_id'],
                                      'sha256': file_digest(output / 'quality/quality-report.json'),
                                      'candidate_version_id': packaged['baseline_id'],
                                      'candidate_corpus_sha256': packaged['corpus_sha256']})
        write_json(output / 'report.json', result)
        return result
    except BaseException as error:
        write_json(output / 'failure.json', {'status': 'FAIL', 'error': str(error),
                   'previous_baseline_manifest_unchanged': file_digest(baseline / 'lite-manifest.json') == original_manifest_sha})
        raise


if __name__ == '__main__':
    worker(sys.argv[2], sys.argv[1], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6])
