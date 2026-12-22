"""Bounded Lite corpus pull using the existing Application restart lifecycle."""
import argparse
import json
import os
import shutil
from pathlib import Path
import sys
import tempfile
from .common import Blocked, require, read, atomic, lock, command
from .controller import RestartController, runtime_env, spec_for, verify


def _selector_timeout(settings):
    value=settings.get('selector_timeout_seconds',600)
    require(type(value) is int and 1<=value<=14400,'INVALID_SELECTOR_TIMEOUT')
    return value


def discover(settings,work,*,preflight=False):
    # Only the existing selector child receives Lite's module root and optional
    # read token. Neither is imported into or forwarded to the Gradio worker.
    project=Path(settings['lite_checkout']).resolve()
    env=runtime_env()
    if not preflight and os.environ.get('GITHUB_READ_TOKEN'):
        env['GITHUB_READ_TOKEN']=os.environ['GITHUB_READ_TOKEN']
    return command([settings['selector_python'],'-s','-B','-m','g2deploy.selector',
                    settings['_config_path'],'preflight' if preflight else 'select',str(work)],
                   env=env,timeout=_selector_timeout(settings),cwd=project)


def selected_identity(receipt):
    return {name:receipt[name] for name in ('release','native','construction')}


def stage(settings,receipt):
    require(receipt['status']=='LITE_RELEASE_VERIFIED','VERIFIED_LITE_RELEASE_REQUIRED')
    sys.path.insert(0,str(Path(settings['app_checkout']).resolve()))
    from src import versioned_corpus_storage as storage
    native=receipt['native'];release=receipt['release']
    corpus=Path(receipt['corpus_path']);sha=native['corpus_sha256']
    root=Path(settings['storage_root']);root.mkdir(mode=0o700,parents=True,exist_ok=True)
    version='corpus-'+sha
    stored=storage.register(root,version,corpus,sha)
    with corpus.open('rb') as stream:rows=sum(1 for line in stream if line.strip())
    identity={'kind':'LITE_RELEASE','repository':'Xiangyu-Hu/SPHinXsistant',
              'release_id':release['id'],'tag':release['tag'],
              'envelope_sha256':release['envelope_sha256'],
              'native_version_id':native['version_id'],'corpus_sha256':sha}
    spec=spec_for(settings,root/version/'corpus.jsonl',sha,rows,settings['queries'],identity,selection=receipt)
    proof=verify(spec,Path(settings['state_root']))
    # Keep the complete verified package and Release locator outside the
    # existing two-member corpus storage and durable user-feedback directory.
    atomic(Path(receipt['evidence_directory'])/'application-staging.json',
           {'selection':receipt,'storage':stored,'loading':proof,'spec':spec})
    return spec,proof


def execute(settings,operation):
    root=Path(settings['state_root']).resolve()
    for key in ('state_root','storage_root'):
        path=Path(settings[key]).resolve()
        require(not path.is_relative_to(Path(settings['lite_checkout']).resolve())
                and not path.is_relative_to(Path('/tmp')),'EXTERNAL_PERSISTENT_STORAGE_REQUIRED')
    with lock(root):
        control=RestartController(root)
        if operation=='status':
            state=control.load();proof=control.health(state['active']);proof.pop('nonce',None)
            return {'status':'RUNNING_VERIFIED','proof':proof}
        if operation=='preflight':return discover(settings,root,preflight=True)
        if operation=='update-app':
            # This operation remains disabled; its frozen Strict-specific
            # maintenance implementation is outside this corpus-only adaptation.
            raise Blocked('APPLICATION_MAINTENANCE_DISABLED')
        if operation=='update':
            require(settings.get('automatic_updates_enabled') is True,'AUTOMATIC_EXECUTION_DISABLED')
        if operation in ('update','start-initial','rollback','recover'):
            require(settings.get('execution_enabled') is True,'APPLICATION_EXECUTION_DISABLED')
        if operation=='rollback':return control.rollback()
        if operation=='recover':return control.recover()
        _selector_timeout(settings)
        if operation=='start-initial':
            require(settings.get('allow_initial_parent_start') is True,'INITIAL_START_NOT_CONFIGURED')
            require(not control.state.exists(),'ALREADY_INITIALIZED')
        work=Path(tempfile.mkdtemp(prefix='pull-',dir=root))
        receipt=discover(settings,work)
        if operation=='discover':
            result={k:v for k,v in receipt.items() if k not in ('corpus_path','evidence_directory')}
            shutil.rmtree(work)
            return {**result,'temporary_packages_retained':False}
        spec,proof=stage(settings,receipt)
        if operation=='stage':return {'status':'STAGED_VERIFIED','spec':spec,'loading':proof,'activation':'NOT_ATTEMPTED'}
        require(operation in ('update','start-initial'),'UNKNOWN_OPERATION')
        recheck=Path(tempfile.mkdtemp(prefix='recheck-',dir=root))
        latest=discover(settings,recheck)
        require(selected_identity(latest)==selected_identity(receipt),'SELECTION_CHANGED_BEFORE_ACTIVATION')
        shutil.rmtree(recheck)
        if operation=='start-initial':return control.initialize(spec)
        return control.activate(spec)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('--approve-manifest')
    parser.add_argument('--authorize')
    parser.add_argument('operation',choices=('preflight','discover','stage','update','status','start-initial','rollback','recover','update-app'))
    args=parser.parse_args()
    try:
        settings=read(args.config);settings['_config_path']=str(args.config.resolve())
        settings['_approved_manifest']=args.approve_manifest
        settings['_maintenance_authorization']=args.authorize
        result=execute(settings,args.operation);print(json.dumps(result,sort_keys=True))
        return 1 if result.get('status')=='ACTIVATION_FAILED_ROLLBACK_VERIFIED' else 0
    except Exception as error:
        reason=str(error) if isinstance(error,Blocked) else 'APPLICATION_UPDATE_BLOCKED'
        print(json.dumps({'status':'BLOCKED','reason':reason,'automatic_retry':False}))
        return 1

if __name__=='__main__':raise SystemExit(main())
