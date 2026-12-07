"""Frozen selector subprocess. GET-only GitHub transport; no alternate authority."""
import json
import os
import re
from pathlib import Path
import sys
from .common import require, digest, read

def preflight(settings):
    project=Path(settings['ci_checkout']).resolve()
    sys.path.insert(0,str(project))
    from src import automatic_lifecycle_policy as policies, genuine_continuous_execution as genuine
    from src.ci_v2_research import frozen_runtime
    deployment=Path(settings['deployment_file'])
    require(digest(deployment)==settings['deployment_sha256'],'DEPLOYMENT_PIN_MISMATCH')
    config=genuine._shape(read(deployment))
    require(config['repository']=='Xiangyu-Hu/SPHinXsistant','PRODUCTION_REPOSITORY_REQUIRED')
    os.environ['AUTOMATIC_LIFECYCLE_POLICY_PATH']=settings['policy_path']
    os.environ['AUTOMATIC_LIFECYCLE_POLICY_SHA256']=settings['policy_sha256']
    genuine._checkout(project,config)
    policy=policies.load(project,config)  # Includes time, observation evidence, all component pins.
    runtime=frozen_runtime(project)
    require(policy['schema_version']==3,'V3_POLICY_REQUIRED')
    return project,config,policy,runtime

def run(settings,operation,work):
    project,config,policy,runtime=preflight(settings)
    if operation=='preflight':
        return {'status':'SELECTOR_PREFLIGHT_VERIFIED','runtime':runtime,
                'policy_expires_at':policy['expires_at'],'network_access':False}
    from src import automatic_lifecycle as lifecycle, continuous_completion, derived_parent_registry
    token=os.environ.get('GITHUB_READ_TOKEN','')
    require(bool(token),'READ_ONLY_GITHUB_CREDENTIAL_REQUIRED')
    class ReadClient(continuous_completion.Client):
        def _api(self,method,path,body=None):
            require(method=='GET' and body is None,'GITHUB_WRITE_FORBIDDEN')
            return super()._api(method,path)
    client=ReadClient(config['repository'],token)
    store=derived_parent_registry.GitState(config['repository'],config['repository_id'],token,
                                          writable=False,ref=policy['derived_ref'])
    # Existing GraphQL governance query remains the fixed read-only query.
    os.environ['TRUSTED_RELEASE_TOKEN']=token
    try:
        view,parent,folder,_=lifecycle.select(project,config,policy,client,Path(work),store)
        require(store.head()==view['head'],'SELECTION_CHANGED')
    finally:
        os.environ.pop('TRUSTED_RELEASE_TOKEN',None)
    from src.corpus_snapshot import checked_file, read_json, digest as canonical_digest
    construction = read_json(checked_file(folder, 'build-contract.json'))
    require(canonical_digest(construction) == policy['build_fingerprint'], 'SELECTED_BUILD_CONTRACT_MISMATCH')
    return {'construction': {'build_fingerprint': policy['build_fingerprint'], 'contract': construction},
            'status':'INITIAL_PARENT_ONLY'  if view['generation']==0 else 'ADMITTED_PUBLISHED_VERSION',
            'generation':view['generation'],'state_sha':view['head'],'parent':parent,
            'corpus_path':str(folder/'corpus.jsonl'),'evidence_directory':str(Path(work).resolve()),
            'policy_sha256':policy['policy_sha256'],'implementation_revision':config['implementation_revision'],
            'hosted_acceptance':'NOT_ESTABLISHED_BY_THIS_COMMAND','github_writes':False}

if __name__=='__main__':
    settings=read(sys.argv[1])
    try: result=run(settings,sys.argv[2],sys.argv[3])
    except Exception as error:
        # Fail closed. No alternate pin, time override, controlled=True or local candidate route.
        code=getattr(error,'status',str(error))
        reason=code if isinstance(code,str) and re.fullmatch('[A-Z][A-Z0-9_]{0,99}',code) else 'FROZEN_SELECTOR_REJECTED'
        print(json.dumps({'status':'BLOCKED','reason':reason}));sys.exit(1)
    print(json.dumps(result,sort_keys=True))
