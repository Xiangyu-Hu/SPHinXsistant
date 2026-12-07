"""Bounded pull command. No scheduler installation and no GitHub writes."""
import argparse
import hashlib
import re
from datetime import datetime, timezone
import json
import os
import shutil
from pathlib import Path
import sys
import tempfile
import time
from .common import Blocked, require, read, atomic, lock, command, digest
from .controller import RestartController, runtime_env, spec_for, verify



def _utcnow():
    return datetime.now(timezone.utc)


def _selector_timeout(settings):
    value=settings.get('selector_timeout_seconds',600)
    require(type(value) is int and 1<=value<=14400,'INVALID_SELECTOR_TIMEOUT')
    return value


def _pinned_temporal_json(project,name,pin):
    require(isinstance(name,str) and re.fullmatch(r'configs/[A-Za-z0-9_.-]+\.json',name)
            and isinstance(pin,str) and re.fullmatch('[0-9a-f]{64}',pin),
            'FRESHNESS_PIN_REQUIRED')
    path=project/name
    require(not any(p.is_symlink() for p in (path,*path.parents) if p!=project.parent)
            and path.is_file() and path.resolve().is_relative_to(project),'FRESHNESS_PATH_INVALID')
    raw=path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==pin,'FRESHNESS_PIN_MISMATCH')
    value=json.loads(raw)
    require(isinstance(value,dict),'FRESHNESS_EVIDENCE_INVALID')
    return value


def _temporal_time(value):
    require(isinstance(value,str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ',value),
            'FRESHNESS_TIME_INVALID')
    return datetime.strptime(value,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)


def _freshness(settings,expected=None):
    # An additional rejection gate only. The unchanged selector still validates
    # the full Policy, Owner scope, governance, source and scientific contracts.
    try:
        deployment=Path(settings['deployment_file'])
        require(deployment.is_file() and not deployment.is_symlink()
                and digest(deployment)==settings['deployment_sha256'],'DEPLOYMENT_PIN_MISMATCH')
        project=Path(settings['ci_checkout']).resolve(strict=True)
        name=settings['policy_path'];pin=settings['policy_sha256']
        policy=_pinned_temporal_json(project,name,pin)
        descriptor=policy['ruleset_observation']
        require(isinstance(descriptor,dict),'FRESHNESS_EVIDENCE_INVALID')
        obs_name=descriptor['evidence_path'];obs_pin=descriptor['evidence_sha256']
        observation=_pinned_temporal_json(project,obs_name,obs_pin)
        identity=(str(project),name,pin,obs_name,obs_pin,
                  settings['deployment_file'],settings['deployment_sha256'])
        require(expected is None or identity==expected,'FRESHNESS_IDENTITY_CHANGED')
        start=_temporal_time(policy['valid_from']);end=_temporal_time(policy['expires_at'])
        observed=_temporal_time(observation['observed_at'])
        expiry=_temporal_time(observation['expires_at']);now=_utcnow()
        require(observed<=start<end<=expiry,'FRESHNESS_INTERVAL_INVALID')
        require(start<=now<min(end,expiry),'FRESHNESS_NOT_CURRENT')
        return identity,min(end,expiry)-now
    except Blocked:
        raise
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        raise Blocked('FRESHNESS_EVIDENCE_INVALID') from None


def discover(settings,work,*,preflight=False):
    timeout=_selector_timeout(settings)
    env=runtime_env()
    if not preflight:
        require(bool(os.environ.get('GITHUB_READ_TOKEN')),'READ_ONLY_GITHUB_CREDENTIAL_REQUIRED')
        deployment=Path(settings['deployment_file'])
        require(digest(deployment)==settings['deployment_sha256'],'DEPLOYMENT_PIN_MISMATCH')
        configured=read(deployment)
        require(configured.get('repository')=='Xiangyu-Hu/SPHinXsistant'
                and type(configured.get('repository_id')) is int
                and configured['repository_id']==1375879845,'REVIEWED_REPOSITORY_IDENTITY_MISMATCH')
        context={'GITHUB_REPOSITORY':configured['repository'],
                 'GITHUB_REPOSITORY_ID':str(configured['repository_id'])}
        require(all(os.environ.get(name) for name in context),'REPOSITORY_CONTEXT_REQUIRED')
        require(all(os.environ[name]==value for name,value in context.items()),
                'REPOSITORY_CONTEXT_MISMATCH')
        # Only selector children receive the validated locator and read credential.
        # Application runtime_env()/startup_env() remain credential-free for GitHub.
        env.update(context)
        env['GITHUB_READ_TOKEN']=os.environ['GITHUB_READ_TOKEN']
    identity,remaining=_freshness(settings)
    budget=min(timeout,remaining.total_seconds())
    result=command([settings['selector_python'],'-s','-B','-m','g2deploy.selector',
                    settings['_config_path'],'preflight' if preflight else 'select',str(work)],
                   env=env,timeout=budget)
    _freshness(settings,identity)
    return result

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
        if operation=='update-app':
            from . import maintenance
            return maintenance.execute(settings,control,_freshness,discover,spec_for,verify)
        if operation=='update':
            require(settings.get('automatic_updates_enabled') is True,'AUTOMATIC_EXECUTION_DISABLED')
        if operation in ('update','start-initial','rollback','recover'):
            require(settings.get('execution_enabled') is True,'APPLICATION_EXECUTION_DISABLED')
        if operation=='rollback':return control.rollback()
        if operation=='recover':return control.recover()
        _selector_timeout(settings)
        identity,_=_freshness(settings)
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
                _freshness(settings,identity)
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
            _freshness(settings,identity)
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
        _freshness(settings,identity)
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
