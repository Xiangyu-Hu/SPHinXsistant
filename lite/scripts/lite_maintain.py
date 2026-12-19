#!/usr/bin/env python3
"""One local native construction contract for future manual and scheduled jobs."""
import argparse
import json
import os
from pathlib import Path
import sys
import subprocess
import tarfile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='operation', required=True)
    boot = sub.add_parser('bootstrap')
    boot.add_argument('--source', type=Path, default=PROJECT / 'local-baseline')
    boot.add_argument('--output', type=Path, required=True)
    run = sub.add_parser('run')
    run.add_argument('--baseline', type=Path, required=True)
    run.add_argument('--source-root', type=Path, required=True)
    run.add_argument('--output', type=Path, required=True)
    quality = sub.add_parser('evaluate', help='Validate and monitor an existing native version pair')
    quality.add_argument('--baseline', type=Path, required=True)
    quality.add_argument('--candidate', type=Path, required=True)
    quality.add_argument('--full-reference', type=Path, required=True)
    quality.add_argument('--output', type=Path, required=True)
    prepare = sub.add_parser('prepare-release')
    prepare.add_argument('--native',type=Path,required=True)
    prepare.add_argument('--output',type=Path,required=True)
    prepare.add_argument('--initial',action='store_true')
    prepare.add_argument('--quality',type=Path)
    prepare.add_argument('--previous',type=Path)
    prepare.add_argument('--full-reference',type=Path)
    discover = sub.add_parser('discover')
    discover.add_argument('--output',type=Path,required=True)
    publish = sub.add_parser('publish')
    publish.add_argument('--bundle',type=Path)
    publish.add_argument('--commit',required=True)
    publish.add_argument('--evidence',type=Path)
    publish.add_argument('--benchmark',type=Path)
    publish.add_argument('--benchmark-asset-id',type=int)
    publish.add_argument('--handoff',type=Path)
    publish.add_argument('--review',type=Path,default=PROJECT/'configs/lite_public_distribution.json')
    remote = sub.add_parser('release-run')
    remote.add_argument('--mode',choices=('bootstrap','maintenance'),default='maintenance')
    remote.add_argument('--output',type=Path,required=True)
    remote.add_argument('--bootstrap-asset-id',type=int,default=None)
    remote.add_argument('--bootstrap-sha256')
    remote.add_argument('--benchmark-asset-id',type=int,default=None)
    remote.add_argument('--benchmark-mode',choices=('unavailable','original-public','alternative-public'),default=None)
    args = parser.parse_args(argv)
    try:
        (PROJECT / 'state/tmp').mkdir(parents=True,exist_ok=True)
        if args.operation in ('discover','publish','release-run'):
            from src.lite_releases import GitHubTransport, discover, publish
            token = None if args.operation=='discover' else os.environ.get('GITHUB_TOKEN')
            transport = GitHubTransport(token,write=args.operation == 'publish')
            if args.operation == 'discover':
                result = discover(transport,args.output,PROJECT/'state/tmp')
            elif args.operation == 'publish':
                from src.lite_public import restore_handoff
                from src.corpus_snapshot import read_json
                review=read_json(args.review)
                bundle=args.bundle; evidence=None; benchmark=None
                if args.handoff is not None:
                    root=PROJECT/'state/publish-restored'
                    bundle=restore_handoff(args.handoff,root,PROJECT/'state/tmp',review=review)
                    if (root/'evaluation').is_dir():evidence=root/'evaluation';benchmark=root/'benchmark.json'
                if bundle is None:raise ValueError('Public handoff or bundle required')
                result = publish(transport,bundle,PROJECT/'state/tmp',commit=args.commit,
                    review=review,evidence=evidence,benchmark=benchmark)
            else:
                from src.lite_release_maintenance import run
                result = run(PROJECT,transport,args.output,mode=args.mode,
                    bootstrap_asset_id=args.bootstrap_asset_id,bootstrap_sha256=args.bootstrap_sha256,
                    benchmark_asset_id=args.benchmark_asset_id,benchmark_mode=args.benchmark_mode)
                if os.environ.get('GITHUB_OUTPUT'):
                    with Path(os.environ['GITHUB_OUTPUT']).open('a') as stream:
                        stream.write('should_publish=' + str(result['status'] == 'READY').lower() + '\n')
        elif args.operation == 'prepare-release':
            from src.lite_release_package import prepare
            result = prepare(PROJECT,args.native,args.output,bootstrap=args.initial,
                quality=args.quality,previous=args.previous,full=args.full_reference)
        elif args.operation == 'bootstrap':
            from src.lite_baseline import bootstrap
            result = bootstrap(PROJECT, args.source, args.output)
        elif args.operation == 'evaluate':
            from src.lite_quality import monitor
            result = monitor(PROJECT, args.baseline, args.candidate, args.full_reference, args.output)
        else:
            from src.lite_build import maintain
            result = maintain(PROJECT, args.baseline, args.source_root, args.output)
        print(json.dumps(result, sort_keys=True))
        return 2 if result.get('decision', result.get('status')) == 'FAIL' else 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, tarfile.TarError) as error:
        print(json.dumps({'status': 'FAIL', 'classification':type(error).__name__,
            'error':'Operation rejected; inspect local retained evidence. No unfiltered diagnostic is published.'}))
        return 2


if __name__ == '__main__':
    # Python's hash seed is fixed at startup; both trigger types use this path.
    if os.environ.get('PYTHONHASHSEED') != '0':
        env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'PYTHONHOME')}
        env.update(PYTHONHASHSEED='0', PYTHONDONTWRITEBYTECODE='1', TMPDIR=str(PROJECT / 'state/tmp'))
        os.execve(sys.executable, [sys.executable, '-B', str(Path(__file__).resolve()), *sys.argv[1:]], env)
    raise SystemExit(main())
