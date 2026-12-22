"""Isolated native Lite Release consumer; no Application runtime or remote writes."""
import json
import os
import re
from pathlib import Path
import sys
from .common import require, read

def preflight(settings):
    project=Path(settings['lite_checkout']).resolve(strict=True)
    # g2deploy is already loaded from the Application. Its src tree must not be
    # part of Lite's namespace package, including through PYTHONPATH or cwd.
    application=Path(__file__).resolve().parents[1]
    sys.path[:]=[str(project)]+[p for p in sys.path if p and Path(p).resolve() not in (application,project)]
    from src.lite_release_package import REPOSITORY
    from src.lite_update_manager import ReleaseConsumer, readonly_transport
    require(REPOSITORY=='Xiangyu-Hu/SPHinXsistant','PRODUCTION_REPOSITORY_REQUIRED')
    return project,ReleaseConsumer,readonly_transport

def run(settings,operation,work):
    project,ReleaseConsumer,readonly_transport=preflight(settings)
    if operation=='preflight':
        return {'status':'LITE_CONSUMER_PREFLIGHT_VERIFIED','repository':'Xiangyu-Hu/SPHinXsistant',
                'consumer_root':str(project),'network_access':False}
    require(operation=='select','UNKNOWN_SELECTOR_OPERATION')
    consumer=ReleaseConsumer(readonly_transport(os.environ.get('GITHUB_READ_TOKEN') or None))
    selected=consumer.latest()
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=True)
    scratch=work/'scratch';scratch.mkdir()
    envelope=consumer.download(selected,work/'release',scratch)
    from src.lite_release_package import verify_bundle
    folder=work/'native'
    verify_bundle(work/'release',scratch,restore_to=folder)
    construction=read(folder/'build-contract.json')
    return {'status':'LITE_RELEASE_VERIFIED','release':selected.descriptor,'native':envelope['native'],
            'construction':{'build_fingerprint':envelope['native']['build_fingerprint'],'contract':construction},
            'corpus_path':str(folder/'corpus.jsonl'),'evidence_directory':str(work),'github_writes':False}

if __name__=='__main__':
    settings=read(sys.argv[1])
    try: result=run(settings,sys.argv[2],sys.argv[3])
    except Exception as error:
        # Never echo raw transport errors or select a Strict/local fallback.
        code=getattr(error,'status',str(error))
        reason=code if isinstance(code,str) and re.fullmatch('[A-Z][A-Z0-9_]{0,99}',code) else 'LITE_SELECTOR_REJECTED'
        print(json.dumps({'status':'BLOCKED','reason':reason}));sys.exit(1)
    print(json.dumps(result,sort_keys=True))
