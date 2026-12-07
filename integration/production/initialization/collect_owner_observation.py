"""One read-only Owner session supplies the two existing observation formats.

No policy decision, repository write, App/key verification or workflow dispatch.
Run with the supervisor's existing gh session; never transfer its credential.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT/'integration/migration'))
import provision as provisioning

spec = importlib.util.spec_from_file_location('owner_runtime_observation', PROJECT/'scripts/runtime_ruleset_observation.py')
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)
REPO = 'Xiangyu-Hu/SPHinXsistant'
OWNER = 37415154

def need(condition, reason):
    if not condition:
        raise ValueError(reason)

def read_api(path):
    result = subprocess.run(['gh','api','--method','GET','-H','X-GitHub-Api-Version: 2026-03-10',path],
        capture_output=True,text=True,timeout=45)
    need(result.returncode == 0, 'OWNER_READ_FAILED')
    need(len(result.stdout.encode()) <= 1024*1024, 'OWNER_RESPONSE_TOO_LARGE')
    return json.loads(result.stdout)

def read_update(raw):
    # Existing fixed GraphQL QUERY, never a mutation. Credential stays in RAM.
    result = subprocess.run(['gh','auth','token','--hostname','github.com'],capture_output=True,text=True,timeout=15)
    need(result.returncode == 0, 'OWNER_READ_AUTHENTICATION_UNAVAILABLE')
    return runtime.live_update(result.stdout.strip(),raw.get('node_id'),raw['id'])

def collect(review_head, runtime_days=365, *, get=read_api, update=read_update, now=None):
    need(re.fullmatch('[0-9a-f]{40}',review_head or ''), 'EXACT_REVIEW_HEAD_REQUIRED')
    need(type(runtime_days) is int and runtime_days > 0, 'POSITIVE_BOUNDED_VALIDITY_REQUIRED')
    user = get('user')
    need(user.get('id') == OWNER and user.get('login') == 'Xiangyu-Hu', 'AUTHENTICATED_OWNER_REQUIRED')
    base = 'repos/'+REPO
    repo = get(base)
    need(repo.get('id') == 1375879845 and repo.get('full_name') == REPO
         and repo.get('owner',{}).get('id') == OWNER and repo.get('default_branch') == 'main'
         and repo.get('private') is False and repo.get('permissions',{}).get('admin') is True,
         'OWNER_ADMIN_REPOSITORY_REQUIRED')
    pr = get(base+'/pulls/8')
    need(pr.get('state') == 'open' and not pr.get('merged') and pr.get('head',{}).get('sha') == review_head
         and pr.get('base',{}).get('ref') == 'main', 'REVIEW_HEAD_CHANGED')
    main = get(base+'/git/ref/heads/main')['object']['sha']
    resources = json.loads((PROJECT/'configs/production_resources.json').read_text())
    intent = {'schema_version':1,'identity':provisioning.IDENTITY,'configure_writer':True,
        'writer':{'app_id':6026750,'installation_id':188308400,'owner_control_confirmed':True}}
    target = provisioning.desired(intent)
    for name in target['environments']:
        raw = get(base+'/environments/'+name)
        branches = get(base+'/environments/'+name+'/deployment-branch-policies?per_page=100')
        need(raw.get('id') == resources['environments'][name] and raw.get('can_admins_bypass') is True,
             'ACCEPTED_ENVIRONMENT_IDENTITY_CHANGED')
        observed = {'policy':provisioning.env_projection(raw),
            'branches':[{k:r[k] for k in ('name','type')} for r in branches['branch_policies']]}
        need(branches['total_count'] == 1 and observed == target['environments'][name], 'ENVIRONMENT_POLICY_CHANGED')
    rows = []
    for key,name in [('history','ci-v2-audit-history'),('writer','ci-v2-audit-writer'),('source','ci-v2-protected-source')]:
        raw = deepcopy(get(base+'/rulesets/'+str(resources['rulesets'][key])))
        need(raw.get('id') == resources['rulesets'][key], 'RULESET_IDENTITY_CHANGED')
        updates = [r for r in raw.get('rules',[]) if r.get('type') == 'update']
        if updates and 'parameters' not in updates[0]:
            need(update(raw) is False, 'WRITER_UPDATE_POLICY_CHANGED')
            updates[0]['parameters'] = {'update_allows_fetch_and_merge':False}
        need(provisioning.rules_projection(raw) == target['rulesets'][name], 'REVIEWED_RULESET_CHANGED')
        rows.append({k:raw[k] for k in runtime.ROW})
    stamp = (now or datetime.now(timezone.utc)).replace(microsecond=0)
    encode = lambda t:t.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    observer = {'id':OWNER,'login':'Xiangyu-Hu','repository_admin_observed':True}
    credential = {'schema_version':1,'purpose':'CREDENTIAL_VERIFICATION_ONLY','repository':REPO,
        'repository_id':1375879845,'observer':observer,'source':'AUTHENTICATED_OWNER_CLI',
        'reviewed_base_sha':main,'observed_at':encode(stamp),'expires_at':encode(stamp+timedelta(hours=6)),
        'authorization':'NOT_GRANTED','repository_data_writes':'NOT_AUTHORIZED','rulesets':[rows[0],rows[2]]}
    evidence = {'schema_version':1,'kind':'OWNER_RUNTIME_RULESET_OBSERVATION_V1','purpose':'RUNTIME_GOVERNANCE_POLICY_INPUT',
        'repository':REPO,'repository_id':1375879845,'owner_id':OWNER,'default_branch':'main','observer':observer,
        'observed_at':encode(stamp),'expires_at':encode(stamp+timedelta(days=runtime_days)),
        'history_ruleset_id':rows[0]['id'],'writer_ruleset_id':rows[1]['id'],'default_ruleset_id':rows[2]['id'],
        'writer_integration_id':6026750,'rulesets':rows}
    provenance = {'purpose':'AUTHENTICATED_OWNER_READS_ONLY','review_head':review_head,'protected_main_at_observation':main,
        'observed_at':encode(stamp),'runtime_days':runtime_days,'repository_writes':0,
        'policy_approval_granted':False,'credential_verification_expires_at':credential['expires_at']}
    return {'credential-observation.json':credential,'runtime-observation.json':evidence,'provenance.json':provenance}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review-head',required=True)
    parser.add_argument('--runtime-days',type=int,default=365)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    need(not args.output.exists(), 'FRESH_OUTPUT_DIRECTORY_REQUIRED')
    need(not args.output.resolve().is_relative_to(PROJECT), 'OUTPUT_MUST_BE_OUTSIDE_CHECKOUT')
    values = collect(args.review_head,args.runtime_days)
    args.output.mkdir(mode=0o700,parents=True)
    hashes = {}
    for name,value in values.items():
        raw = (json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
        path = args.output/name
        path.write_bytes(raw);path.chmod(0o600)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    print(json.dumps({'status':'OWNER_READS_COLLECTED','repository_writes':0,'files_sha256':hashes,
        'policy_approval_granted':False,'output':str(args.output)}))

if __name__ == '__main__':
    main()
