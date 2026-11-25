"""Bounded pull command. No scheduler installation and no GitHub writes."""
import argparse
import json
import os
import shutil
from pathlib import Path
import sys
import tempfile
import time
from .common import Blocked, require, read, atomic, lock, command, digest
from .controller import RestartController, runtime_env, spec_for, verify


def discover(settings,work,*,preflight=False):
    env=runtime_env()
    if not preflight:
        require(bool(os.environ.get('GITHUB_READ_TOKEN')),'READ_ONLY_GITHUB_CREDENTIAL_REQUIRED')
        deployment=Path(settings['deployment_file'])
        require(digest(deployment)==settings['deployment_sha256'],'DEPLOYMENT_PIN_MISMATCH')
        configured=read(deployment)
        require(configured.get('repository')=='XiangruZhang007/SPHinXsistant-CI-Test'
                and type(configured.get('repository_id')) is int
                and configured['repository_id']==1455203884,'REVIEWED_REPOSITORY_IDENTITY_MISMATCH')
        context={'GITHUB_REPOSITORY':configured['repository'],
                 'GITHUB_REPOSITORY_ID':str(configured['repository_id'])}
        require(all(os.environ.get(name) for name in context),'REPOSITORY_CONTEXT_REQUIRED')
        require(all(os.environ[name]==value for name,value in context.items()),
                'REPOSITORY_CONTEXT_MISMATCH')
        # Only selector children receive the validated locator and read credential.
        # Application runtime_env()/startup_env() remain credential-free for GitHub.
        env.update(context)
        env['GITHUB_READ_TOKEN']=os.environ['GITHUB_READ_TOKEN']
    return command([settings['selector_python'],'-s','-B','-m','g2deploy.selector',
                    settings['_config_path'],'preflight' if preflight else 'select',str(work)],
                   env=env,timeout=600)

def stage(settings,receipt):
    require(receipt['status']=='ADMITTED_PUBLISHED_VERSION' and receipt['generation']>0,
            'NO_NEWLY_ADMITTED_AUTOMATIC_VERSION')
    sys.path.insert(0,settings['ci_checkout'])
    from src import versioned_corpus_storage as storage
    corpus=Path(receipt['corpus_path']);sha=receipt['parent']['corpus_sha256']
    root=Path(settings['storage_root']);root.mkdir(mode=0o700,parents=True,exist_ok=True)
    version='corpus-'+sha
    stored=storage.register(root,version,corpus,sha)
    with corpus.open('rb') as stream:rows=sum(1 for line in stream if line.strip())
    identity={k:receipt[k] for k in ('generation','state_sha','policy_sha256','implementation_revision')}
    identity.update(parent_id=receipt['parent']['node_id'],corpus_sha256=sha)
    spec=spec_for(settings,root/version/'corpus.jsonl',sha,rows,settings['queries'],identity,selection=receipt)
    proof=verify(spec,Path(settings['state_root']))
    # Preserve full selector work (including exact archives and notices) separately;
    # do not add arbitrary files to the strict two-member version storage.
    evidence=Path(receipt['evidence_directory'])
    atomic(evidence/'application-staging.json',{'selection':receipt,'storage':stored,
                                             'loading':proof,'spec':spec})
    return spec,proof

def execute(settings,operation):
    root=Path(settings['state_root']).resolve()
    # Persistent storage must not live in the frozen checkout or volatile /tmp.
    ci=Path(settings['ci_checkout']).resolve()
    for key in ('state_root','storage_root'):
        path=Path(settings[key]).resolve()
        require(not path.is_relative_to(ci) and not path.is_relative_to(Path('/tmp')),
                'EXTERNAL_PERSISTENT_STORAGE_REQUIRED')
    with lock(root):
        control=RestartController(root)
        if operation=='status':
            state=control.load();proof=control.health(state['active']);proof.pop('nonce',None)
            return {'status':'RUNNING_VERIFIED','proof':proof}
        if operation=='preflight':return discover(settings,root,preflight=True)
        if operation=='update':
            require(settings.get('automatic_updates_enabled') is True,'AUTOMATIC_EXECUTION_DISABLED')
        if operation in ('update','start-initial','rollback'):
            require(settings.get('execution_enabled') is True,'APPLICATION_EXECUTION_DISABLED')
        if operation=='rollback':return control.rollback()
        if operation=='start-initial':
            require(settings.get('allow_initial_parent_start') is True,'INITIAL_START_NOT_CONFIGURED')
            require(not control.state.exists(),'ALREADY_INITIALIZED')
        work=Path(tempfile.mkdtemp(prefix='pull-',dir=root))
        receipt=discover(settings,work)
        if operation=='discover':
            result={k:v for k,v in receipt.items() if k not in ('corpus_path','evidence_directory')}
            shutil.rmtree(work)
            return {**result,'temporary_packages_retained':False}
        if receipt['generation']==0:
            # An already-running verified initial Parent may need an Expert-only
            # restart. This never promotes generation zero or selects a new corpus.
            if operation=='update' and control.state.exists():
                previous=control.health(control.load()['active'])
                require(previous['corpus_sha256']==receipt['parent']['corpus_sha256'],
                        'INITIAL_PARENT_CONFIGURATION_SCOPE_MISMATCH')
                from src import versioned_corpus_storage as storage
                storage_root=Path(settings['storage_root']);storage_root.mkdir(parents=True,exist_ok=True)
                sha=receipt['parent']['corpus_sha256'];version='corpus-'+sha
                storage.register(storage_root,version,receipt['corpus_path'],sha)
                with Path(receipt['corpus_path']).open('rb') as stream:
                    rows=sum(1 for line in stream if line.strip())
                spec=spec_for(settings,storage_root/version/'corpus.jsonl',sha,rows,settings['queries'],
                              {'kind':'VERIFIED_INITIAL_PARENT','generation':0,
                               'parent_id':receipt['parent']['node_id']},selection=receipt)
                recheck=Path(tempfile.mkdtemp(prefix='recheck-',dir=root))
                latest=discover(settings,recheck)
                require(latest['state_sha']==receipt['state_sha'] and latest['parent']==receipt['parent'],
                        'SELECTION_CHANGED_BEFORE_ACTIVATION')
                shutil.rmtree(recheck)
                return control.activate(spec)
            if operation!='start-initial':
                result={k:v for k,v in receipt.items() if k not in ('corpus_path','evidence_directory')}
                shutil.rmtree(work)
                return {**result,'activation':'NOT_ATTEMPTED','reason':'NO_NEWLY_ADMITTED_AUTOMATIC_VERSION'}
            # Explicit initial app launch uses the verified official Parent only;
            # never relabel it as an automatically admitted generation.
            import sys
            sys.path.insert(0,settings['ci_checkout'])
            from src import versioned_corpus_storage as storage
            storage_root=Path(settings['storage_root']);storage_root.mkdir(parents=True,exist_ok=True)
            sha=receipt['parent']['corpus_sha256'];version='corpus-'+sha
            storage.register(storage_root,version,receipt['corpus_path'],sha)
            with Path(receipt['corpus_path']).open('rb') as stream:rows=sum(1 for line in stream if line.strip())
            spec=spec_for(settings,storage_root/version/'corpus.jsonl',sha,rows,settings['queries'],
                          {'kind':'VERIFIED_INITIAL_PARENT','generation':0,'parent_id':receipt['parent']['node_id']},selection=receipt)
            atomic(work/'initial-selection.json',receipt)
            return control.initialize(spec)
        require(operation!='start-initial','INITIAL_PARENT_ALREADY_ADVANCED')
        spec,proof=stage(settings,receipt)
        if operation=='stage':return {'status':'STAGED_VERIFIED','spec':spec,'loading':proof,'activation':'NOT_ATTEMPTED'}
        require(operation=='update','UNKNOWN_OPERATION')
        # Recheck current selection immediately before the effectful restart.
        recheck=Path(tempfile.mkdtemp(prefix='recheck-',dir=root))
        latest=discover(settings,recheck)
        require(latest['state_sha']==receipt['state_sha'] and latest['parent']==receipt['parent'],
                'SELECTION_CHANGED_BEFORE_ACTIVATION')
        shutil.rmtree(recheck)
        return control.activate(spec)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('operation',choices=('preflight','discover','stage','update','status','start-initial','rollback'))
    args=parser.parse_args()
    try:
        settings=read(args.config);settings['_config_path']=str(args.config.resolve())
        result=execute(settings,args.operation);print(json.dumps(result,sort_keys=True))
        return 1 if result.get('status')=='ACTIVATION_FAILED_ROLLBACK_VERIFIED' else 0
    except Exception as error:
        reason=str(error) if isinstance(error,Blocked) else 'APPLICATION_UPDATE_BLOCKED'
        print(json.dumps({'status':'BLOCKED','reason':reason,'automatic_retry':False}))
        return 1

if __name__=='__main__':raise SystemExit(main())
