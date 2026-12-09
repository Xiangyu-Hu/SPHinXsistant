"""Bounded GitHub configuration preparation. No call is made at import time.

Use only after separately authorized destination access. Temporary Setup App or
professor-local gh authentication; no existing secret values are read. No source/asset pushes,
App creation/installation, workflow dispatch, policy approval, or global Actions
writes are supported. Plans are state-bound change proposals, not CI authority.
"""
from __future__ import annotations
import argparse
import base64
from copy import deepcopy
import datetime as dt
import getpass
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
import setup_app_auth as setup

IDENTITY = {'repository': 'Xiangyu-Hu/SPHinXsistant', 'repository_id': 1375879845,
            'owner_id': 37415154, 'default_branch': 'main', 'visibility': 'public'}
SWITCHES = ('CONTINUOUS_CONSTRUCTION_ENABLED', 'CONTINUOUS_PUBLICATION_ENABLED',
            'AUTOMATIC_LIFECYCLE_ENABLED', 'PARENT_AUTHORITY_WRITER_PREPARATION_ENABLED')
PAIRS = ('CONTINUOUS_BUILD_DEPLOYMENT', 'OWNER_REGISTRATION_DEPLOYMENT',
         'HISTORICAL_ARCHIVE_DEPLOYMENT', 'PARENT_AUTHORITY_TRANSITION_DEPLOYMENT')
NAMES = set(SWITCHES) | {p+s for p in PAIRS for s in ('_JSON','_SHA256')} | {
    'AUTOMATIC_LIFECYCLE_POLICY_PATH', 'AUTOMATIC_LIFECYCLE_POLICY_SHA256'}
ENVIRONMENTS = ('ci-v2-audit-writer','ci-v2-automatic-writer')
SECRET = 'CI_V2_AUDIT_APP_PRIVATE_KEY'
MISSING = {'missing': True}

class Refused(Exception): pass
class ApiError(Refused):
    def __init__(self, status, operation='GET'):
        self.status = status
        super().__init__(f'HTTP_{status}_{operation}: inaccessible or missing; never assumed absent')

def need(ok, reason):
    if not ok: raise Refused(reason)
def digest(value): return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def bytehash(value): return hashlib.sha256(value.encode('utf-8')).hexdigest()
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def read(path): return json.loads(Path(path).read_text())
def save(path, value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as stream:json.dump(value,stream,indent=2);stream.write('\n')

def save_text(path,value):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as stream:stream.write(value)

def no_credentials(value):
    if isinstance(value,dict):
        for k,v in value.items():
            need(not re.search(r'(^|_)(token|password|private_key|api_key|encrypted_value)($|_)',k,re.I),'CREDENTIAL_FIELD_FORBIDDEN')
            no_credentials(v)
    elif isinstance(value,list):
        for v in value:no_credentials(v)
    elif isinstance(value,str):
        need(not re.search(r'-----BEGIN .*PRIVATE KEY|(?:gh[pousr]_|github_pat_|nvapi-)[A-Za-z0-9_]{8,}',value),'CREDENTIAL_VALUE_FORBIDDEN')

def private_fd(number):
    need(str(number).isdigit() and int(number)>2,'INVALID_SECRET_FD')
    # pread leaves an existing private file descriptor reusable across the
    # professor's inspect/apply steps. No key is ever persisted by this tool.
    try:return os.pread(int(number),65536,0).decode()
    except OSError:
        with os.fdopen(os.dup(int(number))) as stream:return stream.read(65536)

def app_observer(app_id,key_fd):
    need(type(app_id) is int and app_id>0,'OBSERVED_APP_ID_REQUIRED')
    need(app_id!=setup.APP_ID,'SETUP_APP_CANNOT_BE_PERMANENT_WRITER')
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    def observe():
        value=private_fd(key_fd)
        def b64(data):return base64.urlsafe_b64encode(data).rstrip(b'=')
        stamp=int(dt.datetime.now(dt.timezone.utc).timestamp())
        head=b64(b'{"alg":"RS256","typ":"JWT"}')
        payload=b64(json.dumps({'iat':stamp-60,'exp':stamp+300,'iss':app_id}).encode())
        signing=head+b'.'+payload
        read_fd,write_fd=os.pipe()
        try:
            need(len(value.encode())<4096,'KEY_TOO_LARGE_FOR_BOUNDED_FD_SIGNING')
            os.write(write_fd,value.encode());os.close(write_fd);write_fd=-1
            try:
                process=subprocess.run(['openssl','dgst','-sha256','-sign',f'/dev/fd/{read_fd}'],
                    input=signing,pass_fds=(read_fd,),capture_output=True,timeout=15)
            except (OSError,subprocess.TimeoutExpired):raise Refused('APP_SIGNING_EXECUTION_FAILED') from None
            need(process.returncode==0,'APP_SIGNING_FAILED')
            jwt=(signing+b'.'+b64(process.stdout)).decode()
            def get(path):
                request=Request('https://api.github.com'+path,
                    headers={'Authorization':'Bearer '+jwt,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2026-03-10'})
                try:
                    with build_opener(NoRedirect()).open(request,timeout=30) as response:
                        return json.loads(response.read(1024*1024))
                except HTTPError as error:raise ApiError(error.code) from None
                except Exception:raise Refused('APP_OBSERVATION_FAILED') from None
            raw=get('/repos/'+IDENTITY['repository']+'/installation');app=get('/app')
            result={k:raw.get(k) for k in ('id','app_id','permissions','repository_selection','suspended_at')}
            result['account']={k:raw.get('account',{}).get(k) for k in ('id','login')}
            result['app_owner_id']=app.get('owner',{}).get('id')
            return result
        finally:
            os.close(read_fd)
            if write_fd!=-1:os.close(write_fd)
            del value
    return observe

class GitHub:
    """No shell, no credential argv/output, no redirects or blind write retry."""
    def __init__(self, repository, observe_app=None, setup_session=None):
        need(repository==IDENTITY['repository'],'UNEXPECTED_REPOSITORY')
        self.base='/repos/'+repository
        self.observe_app=observe_app
        self.setup_session=setup_session
    def principal(self):
        if self.setup_session:
            try:return self.setup_session.principal()
            except setup.AuthError:raise Refused('SETUP_AUTHORIZATION_REJECTED') from None
        raw=self.request('GET','/user');return {k:raw[k] for k in ('id','login')}
    def observe_update(self,raw):
        """Existing fixed GraphQL read, only for a REST-omitted update field."""
        path=Path(__file__).resolve().parents[2]/'scripts/runtime_ruleset_observation.py'
        spec=importlib.util.spec_from_file_location('setup_runtime_update_observation',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        credential=None
        try:
            if self.setup_session:credential=self.setup_session.credential('inspect')
            else:
                result=subprocess.run(['gh','auth','token','--hostname','github.com'],
                    capture_output=True,text=True,timeout=15)
                need(result.returncode==0,'UPDATE_READ_AUTHENTICATION_UNAVAILABLE')
                credential=result.stdout.strip()
            return module.live_update(credential,raw.get('node_id'),raw.get('id'))
        except Exception:raise Refused('UPDATE_PARAMETER_UNOBSERVABLE; no default inferred') from None
        finally:credential=None
    def request(self, method, path, body=None):
        need(path.startswith(self.base+'/') or path==self.base or path=='/user','API_SCOPE_DENIED')
        need(method=='GET' or self.writable_path(method,path),'API_WRITE_DENIED')
        if self.setup_session:
            need(path!='/user' and path!=self.base+'/installation','SETUP_ENDPOINT_REQUIRES_DIFFERENT_AUTHENTICATION')
            relative=path[len(self.base):]
            operation=('inspect' if method=='GET' else 'variables' if relative.startswith('/actions/variables')
                       else 'environments' if relative.startswith('/environments/')
                       else 'immutable_releases' if relative=='/immutable-releases' else 'rulesets')
            try:
                return self.setup_session.http.request(method,path,self.setup_session.credential(operation),body)
            except setup.AuthHttpError as error:raise ApiError(error.status,method) from None
            except setup.AuthError:raise Refused('SETUP_AUTHENTICATION_FAILED; no blind write retry') from None
        args=['gh','api','--hostname','github.com','--method',method,'-H','Accept: application/vnd.github+json',
              '-H','X-GitHub-Api-Version: 2026-03-10',path]
        if body is not None:args+=['--input','-']
        try:r=subprocess.run(args,input=json.dumps(body) if body is not None else None,text=True,capture_output=True,timeout=45)
        except (OSError,subprocess.TimeoutExpired):raise Refused('GH_EXECUTION_FAILED; inspect state before retry') from None
        if r.returncode:
            match=re.search(r'HTTP\s+(\d{3})',r.stderr)
            raise ApiError(int(match[1]) if match else 'UNKNOWN',method)
        try:return json.loads(r.stdout) if r.stdout.strip() else None
        except ValueError:raise Refused('NON_JSON_RESPONSE') from None
    def writable_path(self,method,path):
        relative=path[len(self.base):] if path.startswith(self.base) else ''
        return ((method in ('POST','PATCH') and re.fullmatch(r'/actions/variables(?:/[A-Z][A-Z0-9_]+)?',relative))
          or (method=='PUT' and re.fullmatch(r'/environments/(ci-v2-audit-writer|ci-v2-automatic-writer)',relative))
          or (method=='POST' and re.fullmatch(r'/environments/(ci-v2-audit-writer|ci-v2-automatic-writer)/deployment-branch-policies',relative))
          or (method=='POST' and relative=='/rulesets')
          or (method=='PUT' and relative=='/immutable-releases'))
    def secret(self,name,value):
        need(name==SECRET,'SECRET_SCOPE_DENIED')
        kwargs={}
        if self.setup_session:
            need(value.encode().strip()!=bytes(self.setup_session.signer.key).strip(),'SETUP_KEY_CANNOT_BECOME_WRITER_SECRET')
            try:credential=self.setup_session.credential('secrets')
            except setup.AuthError:raise Refused('SETUP_SECRET_AUTHENTICATION_FAILED') from None
            # gh receives an installation credential only in its child environment.
            # No gh auth login/config write, global environment change or argv token.
            child_env=dict(os.environ)
            for key in ('GH_TOKEN','GITHUB_TOKEN','GH_ENTERPRISE_TOKEN','GITHUB_ENTERPRISE_TOKEN','GH_DEBUG'):
                child_env.pop(key,None)
            child_env.update(GH_TOKEN=credential,GH_HOST='github.com',GH_PROMPT_DISABLED='1')
            kwargs['env']=child_env
        # gh encrypts locally with the repository public key. The raw value goes
        # through stdin only; output and failures are never copied into evidence.
        try:r=subprocess.run(['gh','secret','set',name,'--repo','https://github.com/'+IDENTITY['repository']],input=value,text=True,capture_output=True,timeout=45,**kwargs)
        except (OSError,subprocess.TimeoutExpired):raise Refused('SECRET_WRITE_UNCERTAIN; inspect name before retry') from None
        finally:
            if kwargs:kwargs['env'].pop('GH_TOKEN',None)
        need(r.returncode==0,'SECRET_WRITE_FAILED; no credential output retained')

def pages(api,path,key=None):
    result=[]
    for page in range(1,101):
        raw=api.request('GET',path+('&' if '?' in path else '?')+f'per_page=100&page={page}')
        rows=raw[key] if key else raw
        need(isinstance(rows,list),'INVALID_PAGINATION')
        result.extend(rows)
        if len(rows)<100:return result
    raise Refused('PAGINATION_LIMIT; inspection incomplete')

def env_projection(raw):
    rules=raw.get('protection_rules',[])
    known={'required_reviewers','wait_timer','branch_policy'}
    need(all(r.get('type') in known for r in rules),'UNKNOWN_ENVIRONMENT_PROTECTION; manual review required')
    reviewers=[r for r in rules if r['type']=='required_reviewers']
    return {'can_admins_bypass':raw.get('can_admins_bypass'),
      'prevent_self_review':reviewers[0].get('prevent_self_review',False) if reviewers else False,
      'reviewers':sorted([{'type':r['type'],'id':r['reviewer']['id']} for rule in reviewers for r in rule.get('reviewers',[])],key=lambda x:x['id']),
      'wait_timer':next((r.get('wait_timer',0) for r in rules if r['type']=='wait_timer'),0),
      'deployment_branch_policy':raw.get('deployment_branch_policy')}

def rules_projection(raw):
    need('bypass_actors' in raw,'RULESET_BYPASS_NOT_VISIBLE; owner-authenticated inspection required')
    return {k:raw[k] for k in ('name','target','enforcement','conditions','bypass_actors','rules')}

def identity(repo):
    value={'repository':repo['full_name'],'repository_id':repo['id'],'owner_id':repo['owner']['id'],
           'default_branch':repo['default_branch'],'visibility':repo['visibility']}
    need(value==IDENTITY,'DESTINATION_IDENTITY_MISMATCH; do not rewrite expected identity automatically')
    need(not repo.get('archived') and not repo.get('disabled'),'DESTINATION_NOT_WRITABLE')
    return value

def inspect(api):
    base=api.base;repo=api.request('GET',base);ident=identity(repo)
    result={'schema_version':1,'inspected_at':now(),'identity':ident,'resources':{},'errors':[],
            'actor':None,'permissions':repo.get('permissions',{}),'observed_ids':{},'advisories':[]}
    resources=result['resources']
    def observe(key,call):
        try:resources[key]=call()
        except (ApiError,Refused) as e:result['errors'].append({'resource':key,'reason':str(e)})
    def actor():
        if callable(getattr(api,'principal',None)):return api.principal()
        raw=api.request('GET','/user');return {k:raw[k] for k in ('id','login')}
    observe('actor',actor)
    result['actor']=resources.get('actor')
    observe('head',lambda:api.request('GET',base+'/branches/'+quote(ident['default_branch'],safe=''))['commit']['sha'])
    if 'head' in resources:
        observe('contents',lambda:[{k:r[k] for k in ('name','type','sha')} for r in api.request('GET',base+'/contents?ref='+resources['head'])])
    observe('variables',lambda:{r['name']:{'sha256':bytehash(r['value'])} for r in pages(api,base+'/actions/variables','variables')})
    observe('secrets',lambda:{r['name']:{'updated_at':r.get('updated_at')} for r in pages(api,base+'/actions/secrets','secrets')})
    for key,path in [('actions',base+'/actions/permissions'),('workflow_permissions',base+'/actions/permissions/workflow'),('selected_actions',base+'/actions/permissions/selected-actions')]:
        if key=='selected_actions' and resources.get('actions',{}).get('allowed_actions')!='selected':continue
        observe(key,lambda path=path:api.request('GET',path))
    def environments():
        listed=pages(api,base+'/environments','environments');out={}
        result['observed_ids']['environments']={r['name']:r['id'] for r in listed}
        for name in ENVIRONMENTS:
            if name not in result['observed_ids']['environments']:out[name]=MISSING;continue
            raw=api.request('GET',base+'/environments/'+name)
            branches=pages(api,base+'/environments/'+name+'/deployment-branch-policies','branch_policies')
            out[name]={'policy':env_projection(raw),'branches':sorted([{'name':r['name'],'type':r.get('type','branch')} for r in branches],key=lambda x:(x['type'],x['name']))}
        return out
    observe('environments',environments)
    def rulesets():
        rows=pages(api,base+'/rulesets?includes_parents=true');out={};ids={}
        for row in rows:
            need(row['name'] not in out,'DUPLICATE_RULESET_NAMES')
            raw=api.request('GET',base+'/rulesets/'+str(row['id']))
            policy=rules_projection(raw)
            for rule in policy['rules']:
                if rule.get('type')=='update' and 'parameters' not in rule:
                    reader=getattr(api,'observe_update',None)
                    need(callable(reader),'UPDATE_PARAMETER_UNOBSERVABLE; no default inferred')
                    value=reader(raw)
                    need(type(value) is bool,'INVALID_UPDATE_PARAMETER_OBSERVATION')
                    rule['parameters']={'update_allows_fetch_and_merge':value}
                    result['advisories'].append({'ruleset_id':row['id'],
                        'update_parameter_source':'EXISTING_FIXED_GRAPHQL_READ'})
            out[row['name']]={'scope':raw.get('source_type',row.get('source_type')),'policy':policy};ids[row['name']]=row['id']
        result['observed_ids']['rulesets']=ids
        return out
    observe('rulesets',rulesets)
    observe('effective_main_rules',lambda:api.request('GET',base+'/rules/branches/'+quote(ident['default_branch'],safe='')))
    def immutable():
        try:
            value=api.request('GET',base+'/immutable-releases')
            # The live API also returns 200 with an explicit false boolean.
            # Keep disabled as false; only a verified true satisfies publication.
            need(isinstance(value,dict) and type(value.get('enabled')) is bool,
                 'IMMUTABILITY_RESPONSE_INVALID')
            return value['enabled']
        except ApiError as error:
            # This exact documented endpoint uses 404 for disabled. Repository
            # identity and administrative inspection were established above.
            if error.status==404:
                session=getattr(api,'setup_session',None)
                need(repo.get('permissions',{}).get('admin') is True or session is not None
                     and setup.permits(session.installation_permissions,{'administration':'read'}),
                     'IMMUTABILITY_ADMIN_VISIBILITY_REQUIRED')
                return False
            raise
    observe('immutable_releases',immutable)
    observe('releases',lambda:[{'id':r['id'],'tag_name':r['tag_name'],'immutable':r.get('immutable'),'assets':[{k:a.get(k) for k in ('id','name','size','digest')} for a in r.get('assets',[])]} for r in pages(api,base+'/releases')])
    # This endpoint requires App JWT authentication, not a professor PAT. Record
    # lack of that capability rather than borrowing a student's App credential.
    observe('app_installation',getattr(api,'observe_app',None) or (lambda:api.request('GET',base+'/installation')))
    result['fingerprint']=state_hash(result)
    return result

def state_hash(observation):
    return digest({k:observation.get(k) for k in ('identity','resources','observed_ids','errors')})

def desired(intent):
    need(intent.get('schema_version')==1 and intent.get('identity')==IDENTITY,'INVALID_INTENT_IDENTITY')
    no_credentials(intent)
    need(type(intent.get('configure_writer',False)) is bool and type(intent.get('writer_secret_required',False)) is bool,'BOOLEAN_CONFIGURATION_REQUIRED')
    variables=dict(intent.get('variables',{}));need(set(variables)<=NAMES,'UNKNOWN_VARIABLE')
    for p in PAIRS:
        raw=variables.get(p+'_JSON');pin=variables.get(p+'_SHA256')
        need((raw is None)==(pin is None),'INCOMPLETE_VARIABLE_PAIR')
        if raw is not None:
            need(isinstance(raw,str) and len(raw.encode())<=16384 and bytehash(raw)==pin,'VARIABLE_BYTE_HASH_MISMATCH')
            value=json.loads(raw);no_credentials(value)
            # This is only a destination binding check. Existing complete CI
            # validators and genuine Owner approvals remain separate obligations.
            binding=value.get('request',value)
            need(binding.get('repository')==IDENTITY['repository'] and binding.get('repository_id')==IDENTITY['repository_id'],'PERSONAL_OR_UNBOUND_DEPLOYMENT_JSON')
    if 'AUTOMATIC_LIFECYCLE_POLICY_PATH' in variables:
        need(re.fullmatch(r'configs/[A-Za-z0-9_.-]+\.json',variables['AUTOMATIC_LIFECYCLE_POLICY_PATH']) and re.fullmatch('[0-9a-f]{64}',variables.get('AUTOMATIC_LIFECYCLE_POLICY_SHA256','')),'INVALID_POLICY_FILE_PIN')
    else:need('AUTOMATIC_LIFECYCLE_POLICY_SHA256' not in variables,'INCOMPLETE_POLICY_PAIR')
    for name in SWITCHES:
        need(name not in variables or variables[name]=='false','AUTOMATION_MUST_REMAIN_DISABLED')
        variables[name]='false'
    # Authority-bound variables require an independently reviewed, exact successor
    # source/policy packet. Setup does not mint a decision/approval record.
    if set(variables)-set(SWITCHES):
        a=intent.get('authority_packet',{})
        need(a.get('status')=='INDEPENDENTLY_REVIEWED' and re.fullmatch('[0-9a-f]{64}',a.get('sha256','')) and re.fullmatch('[0-9a-f]{40}',a.get('successor_ci_revision','')),'REVIEWED_AUTHORITY_PACKET_REQUIRED')
    out={'variables':variables,'environments':{},'rulesets':{},'secret_required':bool(intent.get('writer_secret_required',False))}
    need(type(intent.get('enable_immutable_releases',False)) is bool,'BOOLEAN_CONFIGURATION_REQUIRED')
    if intent.get('enable_immutable_releases'):out['immutable_releases']=True
    if intent.get('configure_writer'):
        writer=intent.get('writer',{})
        need(writer.get('app_id')!=setup.APP_ID,'SETUP_APP_CANNOT_BE_PERMANENT_WRITER')
        need(type(writer.get('app_id')) is int and writer['app_id']>0 and type(writer.get('installation_id')) is int and writer['installation_id']>0,'OBSERVED_WRITER_IDS_REQUIRED')
        need(writer.get('owner_control_confirmed') is True,'OWNER_CONTROLLED_WRITER_REQUIRED')
        for name in ENVIRONMENTS:
            policy={'wait_timer':0,'can_admins_bypass':True,'prevent_self_review':False,'reviewers':[],
                    'deployment_branch_policy':{'protected_branches':False,'custom_branch_policies':True}}
            if name=='ci-v2-audit-writer':policy['reviewers']=[{'type':'User','id':IDENTITY['owner_id']}]
            out['environments'][name]={'policy':policy,'branches':[{'name':IDENTITY['default_branch'],'type':'branch'}]}
        ref={'ref_name':{'include':['refs/heads/ci-v2-authority-audit/*'],'exclude':[]}}
        out['rulesets']={
          'ci-v2-audit-history':{'name':'ci-v2-audit-history','target':'branch','enforcement':'active','conditions':ref,'bypass_actors':[],
            'rules':[{'type':'deletion'},{'type':'non_fast_forward'},{'type':'required_linear_history'}]},
          'ci-v2-audit-writer':{'name':'ci-v2-audit-writer','target':'branch','enforcement':'active','conditions':ref,
            'bypass_actors':[{'actor_id':writer['app_id'],'actor_type':'Integration','bypass_mode':'always'}],
            'rules':[{'type':'creation'},{'type':'update','parameters':{'update_allows_fetch_and_merge':False}}]},
          'ci-v2-protected-source':{'name':'ci-v2-protected-source','target':'branch','enforcement':'active',
            'conditions':{'ref_name':{'include':['refs/heads/'+IDENTITY['default_branch']],'exclude':[]}},'bypass_actors':[],
            'rules':[{'type':'deletion'},{'type':'non_fast_forward'},{'type':'pull_request','parameters':{
                'dismiss_stale_reviews_on_push':True,'require_code_owner_review':True,'require_last_push_approval':False,
                'required_approving_review_count':1,'required_review_thread_resolution':True,
                'required_reviewers':[],'require_extra_approval_for_unattributed_changes':True,
                'allowed_merge_methods':['merge','squash','rebase']}}]}}
    return out

def check_observation(obs):
    need(obs.get('identity')==IDENTITY and obs.get('fingerprint')==state_hash(obs),'INVALID_OBSERVATION')
    actor=obs.get('resources',{}).get('actor') or {}
    if actor.get('kind')=='setup_installation':
        try:
            granted=setup.permission_profile(actor.get('permissions'))
            registered=setup.permission_profile(actor.get('registered_permissions',granted))
        except setup.AuthError:raise Refused('VERIFIED_SETUP_PERMISSION_PROFILE_REQUIRED') from None
        need(setup.permits(registered,granted),'INVALID_SETUP_REGISTERED_GRANT_RELATION')
        extra={'registered_permissions':registered} if 'registered_permissions' in actor else {}
        need(actor=={'kind':'setup_installation','app_id':setup.APP_ID,'app_owner_id':setup.APP_OWNER_ID,
            'installation_id':actor.get('installation_id'),'account_id':setup.OWNER_ID,
            'repository_id':setup.REPOSITORY_ID,'repository':setup.REPOSITORY,
            'repository_selection':'selected','full_grant_repository_ids':[setup.REPOSITORY_ID],
            'permissions':granted,'suspended_at':None,**extra}
            and type(actor.get('installation_id')) is int and actor['installation_id']>0,
            'VERIFIED_SETUP_INSTALLATION_REQUIRED')
    else:need(actor.get('id')==IDENTITY['owner_id'],'PROFESSOR_OWNER_SESSION_REQUIRED')
    # App JWT-only observation may be unavailable to a PAT. Other incomplete
    # observations are not converted into absent resources.
    fatal=[e for e in obs.get('errors',[]) if e['resource']!='app_installation']
    need(not fatal,'INCOMPLETE_INSPECTION: '+','.join(e['resource'] for e in fatal))

def writer_matches(app,writer):
    """Owner-owned Writer, or the one explicitly accepted production delegation.

    This setup observation grants no source, policy, run or publication authority.
    No other student-owned App/installation is implicitly accepted.
    """
    owner=app.get('app_owner_id')
    controlled=(owner==IDENTITY['owner_id'] or
        writer.get('delegated_ownership_approved') is True
        and writer.get('app_owner_id')==owner==239840087
        and writer.get('app_id')==6026750 and writer.get('installation_id')==188308400)
    return bool(controlled and app.get('id')==writer.get('installation_id')
        and app.get('app_id')==writer.get('app_id')
        and app.get('account',{}).get('id')==IDENTITY['owner_id']
        and app.get('permissions')=={'contents':'write','metadata':'read'}
        and not app.get('suspended_at'))

def make_plan(obs,intent):
    check_observation(obs);want=desired(intent);ops=[];conflicts=[];r=obs['resources']
    def op(kind,name,before,after):
        ops.append({'id':digest([kind,name,before,after])[:24],'kind':kind,'name':name,'before':deepcopy(before),'after':deepcopy(after)})
    # Switches are first: setup never enables any automatic route.
    for name,value in sorted(want['variables'].items(),key=lambda pair:(pair[0] not in SWITCHES,pair[0])):
        after={'sha256':bytehash(value)};before=r['variables'].get(name,MISSING)
        if before!=after:
            if before!=MISSING and name not in SWITCHES and name not in intent.get('review_existing_variables',[]):
                conflicts.append('Existing Variable requires explicit review: '+name);continue
            op('variable',name,before,after)
    for name,after in want['environments'].items():
        before=r['environments'][name]
        if before==after:continue
        if before!=MISSING:
            # Existing non-identical protection is never overwritten/normalized.
            # Only a managed safe shell with exact policy and no branches may
            # gain the single reviewed branch (e.g. interrupted creation).
            if not environment_intermediate(before,after):
                conflicts.append('Conflicting Environment; preserve and review: '+name);continue
        op('environment',name,before,after)
    for name,after in want['rulesets'].items():
        before=r['rulesets'].get(name,MISSING)
        expected={'scope':'Repository','policy':after}
        if before==expected:continue
        if before!=MISSING:conflicts.append('Existing Ruleset differs; no automatic replacement: '+name);continue
        op('ruleset',name,before,expected)
    if want.get('immutable_releases') and r.get('immutable_releases') is not True:
        op('immutable_releases','immutable-releases',r['immutable_releases'],True)
    if want['secret_required'] and SECRET not in r['secrets']:op('secret',SECRET,MISSING,{'exists':True})
    if intent.get('configure_writer'):
        app=r.get('app_installation',{});writer=intent['writer']
        if not writer_matches(app,writer):
            conflicts.append('Owner-controlled writer App/install identity and exact contents:write/metadata:read permissions require live App-JWT observation')
    if not r['actions'].get('enabled'):conflicts.append('Actions disabled; separate Owner policy decision required; no automatic global write')
    if r['actions'].get('allowed_actions')=='selected':conflicts.append('Selected-actions policy requires separate comparison with exact delivered workflow actions')
    blockers=['Destination authority/source successor review and actual hosted acceptance remain separate; setup does not authorize execution.']
    if intent.get('configure_writer'):
        blockers+=['Owner-controlled App install/key availability and live writer credential workflow verification are required.',
          'Actual App/install/Environment/Ruleset IDs and governance observations must be bound to the independently reviewed successor packet.',
          'Administrator bypass true is the accepted production configuration on both writer Environments for exceptional administrative recovery. Preserve the existing reviewer and main-only branch policies; no UI save is required.']
    plan={'schema_version':1,'created_at':now(),'expires_at':(dt.datetime.now(dt.timezone.utc)+dt.timedelta(hours=2)).isoformat(),
      'identity':IDENTITY,'observation':obs,'intent':intent,'desired':want,'operations':ops,'conflicts':conflicts,
      'required_permissions':['Administration:write (Environment/Rulesets)','Variables:write','Secrets:write (conditional)',
        'Actions:read','Contents:read','Metadata:read'],'professor_actions':blockers,'remote_writes_in_dry_run':False}
    plan['sha256']=digest(plan);return plan

def validate_plan(plan):
    raw={k:v for k,v in plan.items() if k!='sha256'}
    need(digest(raw)==plan.get('sha256'),'PLAN_DIGEST_MISMATCH')
    need(dt.datetime.now(dt.timezone.utc)<dt.datetime.fromisoformat(plan['expires_at']),'PLAN_EXPIRED; inspect/review a fresh plan')
    regenerated=make_plan(plan['observation'],plan['intent'])
    for key in ('identity','desired','operations','conflicts','required_permissions','professor_actions'):
        need(plan[key]==regenerated[key],'PLAN_CONTENT_MISMATCH')
    need(not plan['conflicts'],'PLAN_CONFLICTS; resolve through review before Apply')

def current_value(obs,op):
    r=obs['resources'];kind=op['kind'];name=op['name']
    if kind=='variable':return r['variables'].get(name,MISSING)
    if kind=='secret':return {'exists':True} if name in r['secrets'] else MISSING
    if kind=='environment':return r['environments'][name]
    if kind=='immutable_releases':return r['immutable_releases']
    return r['rulesets'].get(name,MISSING)

def environment_intermediate(actual,target):
    if actual==MISSING:return False
    # REST documents no can_admins_bypass write parameter. Never invent one or
    # infer its value from omission. Verify the accepted true value by readback.
    a=deepcopy(actual['policy']);b=deepcopy(target['policy'])
    a.pop('can_admins_bypass',None);b.pop('can_admins_bypass',None)
    return a==b and actual['branches'] in ([],target['branches'])

def revalidate(plan,current):
    check_observation(current)
    baseline=plan['observation'];expected=deepcopy(baseline)
    for op in plan['operations']:
        actual=current_value(current,op)
        # A new Environment creation can be interrupted between policy/branch.
        middle=(op['kind']=='environment' and environment_intermediate(actual,op['after']))
        need(actual in (op['before'],op['after']) or middle,'STALE_PLAN: '+op['kind']+'/'+op['name'])
        r=expected['resources'];kind=op['kind'];name=op['name']
        if kind=='variable':
            if actual!=MISSING:r['variables'][name]=actual
        elif kind=='secret':
            if actual!=MISSING:r['secrets'][name]=current['resources']['secrets'][name]
        elif kind=='environment':r['environments'][name]=actual
        elif kind=='immutable_releases':r['immutable_releases']=actual
        elif actual!=MISSING:r['rulesets'][name]=actual
    # Server-created IDs are permitted only for a newly planned object, never
    # for replacement of an existing object. Preserve all other observed IDs.
    for category,kind in [('environments','environment'),('rulesets','ruleset')]:
        old=expected['observed_ids'].get(category,{})
        new=current['observed_ids'].get(category,{})
        for op in plan['operations']:
            if op['kind']==kind and op['before']==MISSING and op['name'] in new:old[op['name']]=new[op['name']]
    # Effective rules naturally change after creating reviewed rulesets. Bind
    # pre-existing effective entries and accept only new planned ruleset IDs.
    old_rules=expected['resources']['effective_main_rules'];new_rules=current['resources']['effective_main_rules']
    ids={current['observed_ids'].get('rulesets',{}).get(o['name']) for o in plan['operations'] if o['kind']=='ruleset'}-{None}
    need([r for r in new_rules if r.get('ruleset_id') not in ids]==old_rules,'STALE_EFFECTIVE_BRANCH_RULES')
    expected['resources']['effective_main_rules']=new_rules
    need(state_hash(expected)==state_hash(current),'STALE_DESTINATION_STATE; re-inspect/re-plan')

def execute_op(api,plan,op,observed,secret_reader):
    name=op['name'];base=api.base;kind=op['kind']
    if kind=='variable':
        body={'name':name,'value':plan['desired']['variables'][name]}
        api.request('POST' if current_value(observed,op)==MISSING else 'PATCH',base+'/actions/variables'+('' if current_value(observed,op)==MISSING else '/'+name),body)
    elif kind=='environment':
        actual=current_value(observed,op);target=op['after']
        if actual==MISSING:
            body={k:v for k,v in target['policy'].items() if k!='can_admins_bypass'}
            api.request('PUT',base+'/environments/'+name,body)
        if actual==MISSING or not actual['branches']:
            api.request('POST',base+'/environments/'+name+'/deployment-branch-policies',target['branches'][0])
    elif kind=='ruleset':api.request('POST',base+'/rulesets',op['after']['policy'])
    elif kind=='immutable_releases':api.request('PUT',base+'/immutable-releases')
    else:
        need(not getattr(api,'setup_session',None) or plan['intent'].get('configure_writer') is True,
             'OWNER_CONTROLLED_WRITER_OBSERVATION_REQUIRED_FOR_SETUP_SECRET')
        value=secret_reader()
        need(isinstance(value,str) and 'PRIVATE KEY' in value and 0<len(value)<65536,'SECRET_INPUT_INVALID')
        try:api.secret(name,value)
        finally:del value

def apply(api,plan,approved_digest,authorization,journal,secret_reader=None):
    need(authorization=='CONFIGURE '+IDENTITY['repository'],'EXPLICIT_CONFIGURATION_AUTHORIZATION_REQUIRED')
    need(approved_digest==plan.get('sha256'),'EXACT_PLAN_REVIEW_REQUIRED');validate_plan(plan)
    # journal records operation IDs/results only, never request bodies/credentials.
    path=Path(journal);path.parent.mkdir(parents=True,exist_ok=True)
    def log(value):
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
        with os.fdopen(fd,'a') as stream:stream.write(json.dumps({'at':now(),'plan_sha256':plan['sha256'],**value})+'\n');stream.flush();os.fsync(stream.fileno())
    completed=[]
    for op in plan['operations']:
        current=inspect(api);revalidate(plan,current)
        if current_value(current,op)==op['after']:
            log({'operation_id':op['id'],'status':'ALREADY_SATISFIED'});completed.append(op['id']);continue
        log({'operation_id':op['id'],'status':'STARTED'})
        try:
            execute_op(api,plan,op,current,secret_reader or read_secret)
            after=inspect(api);revalidate(plan,after)
            actual=current_value(after,op)
            supported=(op['kind']=='environment' and environment_intermediate(actual,op['after']) and actual['branches']==op['after']['branches'])
            need(actual==op['after'] or supported,'POST_WRITE_VERIFICATION_FAILED')
        except (Exception,KeyboardInterrupt) as e:
            log({'operation_id':op['id'],'status':'UNSUCCESSFUL_OR_UNCERTAIN','reason':str(e) if isinstance(e,Refused) else 'INTERRUPTED_OR_LOCAL_ERROR'})
            raise Refused('PARTIAL_PROVISIONING; inspect state and journal, never blindly roll back') from None
        log({'operation_id':op['id'],'status':'VERIFIED' if actual==op['after'] else 'SUPPORTED_FIELDS_APPLIED_MANUAL_REQUIRED'});completed.append(op['id'])
    current=inspect(api);revalidate(plan,current)
    unmet=[o['kind']+'/'+o['name'] for o in plan['operations'] if current_value(current,o)!=o['after']]
    return {'status':'PARTIAL' if unmet else 'CONFIGURATION_APPLIED','completed_supported_operations':completed,
      'manual_or_unverified':unmet,'observation':current,'automatic_execution_enabled':False,'hosted_acceptance':'NOT EXECUTED'}

def read_secret():
    # A professor supplies an existing App key privately via an inherited FD or
    # hidden local terminal input; never via argv, plan or a saved fixture.
    fd=os.environ.get('SPHINX_WRITER_KEY_FD')
    if fd:
        return private_fd(fd)
    return getpass.getpass('Existing Owner-controlled App private key (one-line or use private FD): ')

def verify(api,plan):
    validate_plan(plan);obs=inspect(api);revalidate(plan,obs)
    unmet=[o['kind']+'/'+o['name'] for o in plan['operations'] if current_value(obs,o)!=o['after']]
    app=obs['resources'].get('app_installation');writer=plan['intent'].get('writer',{})
    app_verified=bool(app and writer_matches(app,writer))
    app_required=plan['intent'].get('configure_writer',False)
    return {'status':'PASS' if not unmet and (not app_required or app_verified) else 'PARTIAL','configuration_only':True,'unmet':unmet,
      'app_installation_verified':app_verified,'app_observation':'verified' if app_verified else 'requires App-JWT-authenticated observation and existing credential workflow',
      'secret_name_available':SECRET in obs['resources'].get('secrets',{}),'secret_credential_validated':False,
      'actual_ids':obs['observed_ids'],'automatic_execution_enabled':False,'hosted_acceptance':'NOT EXECUTED',
      'authority_requirements':'Independent exact source/policy binding, Owner approvals and real writer workflow remain mandatory.'}

def render(plan):
    lines=['# Reviewed configuration plan',f"Repository: {plan['identity']['repository']}",f"SHA-256: {plan['sha256']}",f"Expires: {plan['expires_at']}",'',
       'No Secret values are present. Variable contents are in the reviewed machine plan; existing values are represented only by SHA-256.','']
    lines += [f"- {o['kind']} {o['name']}: {'add' if o['before']==MISSING else 'modify'}; existing={digest(o['before'])}; required={digest(o['after'])}" for o in plan['operations']]
    for operation in plan['operations']:
        value=plan['desired']['variables'][operation['name']] if operation['kind']=='variable' else operation['after']
        lines += ['',operation['kind']+' '+operation['name']+' required configuration:','```json',json.dumps(value,indent=2),'```']
    lines += ['','Conflicts:']+['- '+v for v in plan['conflicts']]+['','Owner actions:']+['- '+v for v in plan['professor_actions']]
    return '\n'.join(lines)+'\n'

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='mode',required=True)
    i=sub.add_parser('inspect');i.add_argument('--output',required=True)
    i.add_argument('--writer-app-id',type=int);i.add_argument('--writer-key-fd',type=int)
    d=sub.add_parser('plan');d.add_argument('--observation',required=True);d.add_argument('--intent',required=True);d.add_argument('--output',required=True)
    for name in ('apply','verify'):
        q=sub.add_parser(name);q.add_argument('--plan',required=True);q.add_argument('--output',required=True)
        q.add_argument('--writer-app-id',type=int);q.add_argument('--writer-key-fd',type=int)
        if name=='apply':q.add_argument('--approve-plan',required=True);q.add_argument('--authorize',required=True);q.add_argument('--journal',required=True)
    for name in ('app-check','uninstall-setup'):
        q=sub.add_parser(name);q.add_argument('--output',required=True)
        if name=='uninstall-setup':
            q.add_argument('--installation-id',type=int,required=True)
            q.add_argument('--confirm',required=True)
    for name in ('inspect','apply','verify','app-check','uninstall-setup'):
        q=sub.choices[name];keys=q.add_mutually_exclusive_group(required=name in ('app-check','uninstall-setup'))
        keys.add_argument('--setup-key-path');keys.add_argument('--setup-key-fd',type=int)
        if name in ('inspect','apply','verify'):
            q.add_argument('--authorize-installation')
            q.add_argument('--setup-installation-id',type=int)
    a=p.parse_args()
    session=None
    try:
        if a.mode=='plan':
            result=make_plan(read(a.observation),read(a.intent));save(a.output,result);save_text(a.output+'.md',render(result));print(json.dumps({'status':'BLOCKED' if result['conflicts'] else 'PLAN_READY','plan_sha256':result['sha256']}));return 1 if result['conflicts'] else 0
        plan=read(a.plan) if a.mode in ('apply','verify') else None
        if plan is not None:validate_plan(plan)
        if a.setup_key_path is not None or a.setup_key_fd is not None:
            expected=getattr(a,'setup_installation_id',None)
            if plan is not None:
                actor=plan['observation']['resources']['actor']
                need(actor.get('kind')=='setup_installation','PLAN_AUTHENTICATION_CONTEXT_MISMATCH')
                need(expected in (None,actor['installation_id']),'SETUP_INSTALLATION_ID_MISMATCH')
                expected=actor['installation_id']
            authorization=getattr(a,'authorize_installation',None)
            if a.mode=='uninstall-setup':authorization=setup.USE_CONFIRMATION
            if a.mode not in ('app-check','uninstall-setup'):
                need(authorization==setup.USE_CONFIRMATION,'INSTALLATION_ACCESS_AUTHORIZATION_REQUIRED')
            session=setup.SetupSession(setup.KeySigner(path=a.setup_key_path,fd=a.setup_key_fd),
                authorization=authorization,installation_id=expected)
        if a.mode=='app-check':result=session.app_check()
        elif a.mode=='uninstall-setup':result=session.uninstall(a.installation_id,a.confirm)
        else:
            result=None
        if result is not None:
            session.close();session=None
            save(a.output,result);print(json.dumps({'status':result['status'],'evidence':a.output}));return 0
        need(bool(a.writer_app_id)==bool(a.writer_key_fd),'APP_OBSERVATION_ARGUMENT_PAIR_REQUIRED')
        observe_app=app_observer(a.writer_app_id,a.writer_key_fd) if a.writer_app_id else None
        api=GitHub(IDENTITY['repository'],observe_app,session)
        if a.mode=='inspect':result=inspect(api)
        elif a.mode=='apply':result=apply(api,plan,a.approve_plan,a.authorize,a.journal)
        else:result=verify(api,plan)
        if session:session.close();session=None
        save(a.output,result);print(json.dumps({'status':result.get('status','INSPECTED'),'evidence':a.output}));return 1 if result.get('status') in ('PARTIAL','BLOCKED') else 0
    except Exception as error:
        # Never echo arbitrary API bodies, JSON errors, local paths, raw keys or
        # subprocess stderr. Detailed non-sensitive API failure evidence is in
        # the observation/journal when available.
        reason=str(error) if isinstance(error,setup.AuthError) else 'CONFIGURATION_REJECTED; inspect sanitized observation/journal and reviewed inputs'
        print(json.dumps({'status':'BLOCKED','reason':reason}));return 1
    finally:
        if session:
            try:session.close()
            except setup.AuthError:print(json.dumps({'status':'PARTIAL','reason':'SETUP_TOKEN_REVOCATION_UNVERIFIED; credential expires within one hour'}))

if __name__=='__main__':sys.exit(main())
