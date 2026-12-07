"""Synthetic API contract tests; never contact GitHub or generate credentials."""
from copy import deepcopy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import sys
import unittest
from urllib.parse import urlparse,parse_qs
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import provision as p

class Fake:
    def __init__(self):
        self.base='/repos/'+p.IDENTITY['repository'];self.calls=[];self.failed=None;self.next_id=100
        self.repo={'full_name':p.IDENTITY['repository'],'id':p.IDENTITY['repository_id'],'owner':{'id':p.IDENTITY['owner_id']},'default_branch':'main','visibility':'public','permissions':{'admin':True,'push':True}}
        self.variables={'UNRELATED':'leave untouched'};self.secrets={};self.envs={};self.rules={};self.ids={};self.head='a'*40;self.secret_writes=0
        self.app={'id':7002,'app_id':7001,'account':{'id':p.IDENTITY['owner_id']},'app_owner_id':p.IDENTITY['owner_id'],'permissions':{'contents':'write','metadata':'read'}}
    def request(self,method,path,body=None):
        self.calls.append((method,path,deepcopy(body)))
        if self.failed and self.failed(method,path,body):raise p.ApiError(403,method)
        url=urlparse(path);route=url.path;query=parse_qs(url.query);base=self.base
        if method=='GET':
            if route==base+'/immutable-releases':
                if getattr(self,'immutable_enabled',False):return {'enabled':True,'enforced_by_owner':False}
                raise p.ApiError(404)
            if route==base:return deepcopy(self.repo)
            if route=='/user':return {'id':p.IDENTITY['owner_id'],'login':'Xiangyu-Hu'}
            if route==base+'/branches/main':return {'commit':{'sha':self.head}}
            if route==base+'/contents':return [{'name':'README.md','type':'file','sha':'b'*40}]
            if route==base+'/actions/variables':return {'variables':[{'name':k,'value':v} for k,v in sorted(self.variables.items())]}
            if route==base+'/actions/secrets':return {'secrets':[{'name':k,'updated_at':v} for k,v in sorted(self.secrets.items())]}
            if route==base+'/actions/permissions':return {'enabled':True,'allowed_actions':'all'}
            if route==base+'/actions/permissions/workflow':return {'default_workflow_permissions':'read','can_approve_pull_request_reviews':False}
            if route==base+'/environments':return {'environments':[{'name':k,'id':v['id']} for k,v in self.envs.items()]}
            if route.startswith(base+'/environments/'):
                part=route[len(base+'/environments/'):].split('/');v=self.envs[part[0]]
                if len(part)>1:return {'branch_policies':[{'id':i+1,**r} for i,r in enumerate(v['branches'])]}
                rules=[];policy=v['policy']
                if policy['reviewers']:rules.append({'type':'required_reviewers','prevent_self_review':policy['prevent_self_review'],'reviewers':[{'type':r['type'],'reviewer':{'id':r['id']}} for r in policy['reviewers']]})
                rules.append({'type':'branch_policy'})
                return {'name':part[0],'id':v['id'],'can_admins_bypass':policy['can_admins_bypass'],'protection_rules':rules,'deployment_branch_policy':policy['deployment_branch_policy']}
            if route==base+'/rulesets':return [{'id':v['id'],'name':k,'source_type':'Repository'} for k,v in self.rules.items()]
            if route.startswith(base+'/rulesets/'):
                return deepcopy(next(v for v in self.rules.values() if str(v['id'])==route.split('/')[-1]))
            if route==base+'/rules/branches/main':
                return [{**r,'ruleset_id':v['id']} for v in self.rules.values() if 'refs/heads/main' in v['conditions']['ref_name']['include'] for r in v['rules']]
            if route==base+'/releases':return []
            if route==base+'/installation':return deepcopy(self.app)
        if method in ('POST','PATCH') and route.startswith(base+'/actions/variables'):
            self.variables[body['name']]=body['value'];return None
        if method=='PUT' and route==base+'/immutable-releases':self.immutable_enabled=True;return None
        if method=='PUT' and route.startswith(base+'/environments/'):
            self.next_id+=1;self.envs[route.split('/')[-1]]={'id':self.next_id,'policy':{**deepcopy(body),'can_admins_bypass':getattr(self,'new_environment_bypass',True)},'branches':[]};return None
        if method=='POST' and '/deployment-branch-policies' in route:
            self.envs[route.split('/')[-2]]['branches'].append(deepcopy(body));return {'id':1}
        if method=='POST' and route==base+'/rulesets':
            self.next_id+=1;self.rules[body['name']]={**deepcopy(body),'id':self.next_id,'source_type':'Repository'};return deepcopy(self.rules[body['name']])
        raise AssertionError((method,path))
    def secret(self,name,value):
        self.secret_writes+=1;self.secrets[name]='synthetic-update-time'


def intent(writer=False,secret=False):
    return {'schema_version':1,'identity':deepcopy(p.IDENTITY),'configure_writer':writer,'writer_secret_required':secret,
        'writer':{'app_id':7001,'installation_id':7002,'owner_control_confirmed':True} if writer else {}}

class ProvisionTests(unittest.TestCase):
    def setUp(self):
        self.api=Fake();self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.journal=Path(self.tmp.name)/'journal.jsonl'
    def plan(self,writer=False,secret=False):return p.make_plan(p.inspect(self.api),intent(writer,secret))
    def apply(self,plan,reader=None):return p.apply(self.api,plan,plan['sha256'],'CONFIGURE '+p.IDENTITY['repository'],self.journal,reader)
    def test_inspect_is_get_only_and_never_retrieves_secret_values(self):
        self.api.secrets[p.SECRET]='synthetic-time';s=p.inspect(self.api)
        self.assertTrue(all(c[0]=='GET' for c in self.api.calls));self.assertEqual(s['resources']['secrets'][p.SECRET],{'updated_at':'synthetic-time'})
    def test_dry_run_has_no_remote_writes(self):
        plan=self.plan(True);self.assertTrue(all(c[0]=='GET' for c in self.api.calls));self.assertFalse(plan['remote_writes_in_dry_run']);self.assertFalse(plan['conflicts'])
    def test_repository_id_and_owner_and_default_branch_mismatch_rejected(self):
        for key in ('id','owner','default_branch','visibility'):
            api=Fake();api.repo[key]={'id':1} if key=='owner' else 'wrong'
            with self.subTest(key=key),self.assertRaises(p.Refused):p.inspect(api)
    def test_inaccessible_variables_not_fabricated_as_missing(self):
        self.api.failed=lambda m,path,b:'/actions/variables' in path
        obs=p.inspect(self.api);self.assertTrue(obs['errors']);self.assertNotIn('variables',obs['resources'])
        with self.assertRaises(p.Refused):p.make_plan(obs,intent())
    def test_404_permission_ambiguity_is_explicit(self):
        with patch.object(self.api,'request',side_effect=p.ApiError(404)):
            with self.assertRaisesRegex(p.Refused,'inaccessible or missing'):p.inspect(self.api)
    def test_all_switches_disabled_and_unrelated_variable_preserved(self):
        self.api.variables[p.SWITCHES[0]]='true';plan=self.plan();self.apply(plan)
        self.assertEqual(self.api.variables['UNRELATED'],'leave untouched')
        self.assertTrue(all(self.api.variables[k]=='false' for k in p.SWITCHES))
    def test_enable_true_is_rejected(self):
        value=intent();value['variables']={p.SWITCHES[0]:'true'}
        with self.assertRaises(p.Refused):p.make_plan(p.inspect(self.api),value)
    def test_apply_requires_authorization_and_exact_plan_digest(self):
        plan=self.plan()
        with self.assertRaises(p.Refused):p.apply(self.api,plan,'0'*64,'CONFIGURE '+p.IDENTITY['repository'],self.journal)
        with self.assertRaises(p.Refused):p.apply(self.api,plan,plan['sha256'],'yes',self.journal)
        self.assertTrue(all(c[0]=='GET' for c in self.api.calls))
    def test_changed_head_rejected_before_write(self):
        plan=self.plan();self.api.head='c'*40
        with self.assertRaisesRegex(p.Refused,'STALE'):self.apply(plan)
        self.assertTrue(all(c[0]=='GET' for c in self.api.calls))
    def test_unrelated_state_change_also_requires_fresh_plan(self):
        plan=self.plan();self.api.variables['NEW_UNREVIEWED']='x'
        with self.assertRaisesRegex(p.Refused,'STALE'):self.apply(plan)
    def test_tampered_plan_even_rehashed_cannot_add_unreviewed_operations(self):
        plan=self.plan();plan['operations'][0]['after']={'sha256':'0'*64};plan['sha256']=p.digest({k:v for k,v in plan.items() if k!='sha256'})
        with self.assertRaises(p.Refused):self.apply(plan)
    def test_apply_is_idempotent_and_readonly_verify_reports_ids(self):
        plan=self.plan(True);self.apply(plan);writes=sum(c[0]!='GET' for c in self.api.calls);self.apply(plan)
        self.assertEqual(writes,sum(c[0]!='GET' for c in self.api.calls))
        result=p.verify(self.api,plan);self.assertEqual(result['status'],'PASS');self.assertEqual(len(result['actual_ids']['rulesets']),3)
        self.assertFalse(result['secret_credential_validated']);self.assertEqual(result['hosted_acceptance'],'NOT EXECUTED')
    def test_precise_environment_policy_difference_is_retained(self):
        plan=self.plan(True);self.apply(plan)
        audit=self.api.envs[p.ENVIRONMENTS[0]];automatic=self.api.envs[p.ENVIRONMENTS[1]]
        self.assertEqual(audit['policy']['reviewers'],[{'type':'User','id':p.IDENTITY['owner_id']}]);self.assertFalse(audit['policy']['prevent_self_review'])
        self.assertEqual(automatic['policy']['reviewers'],[]);self.assertTrue(automatic['policy']['can_admins_bypass']);self.assertTrue(audit['policy']['can_admins_bypass'])
    def test_conflicting_existing_environment_refused_without_overwrite(self):
        plan=self.plan(True);self.apply(plan);self.api.envs[p.ENVIRONMENTS[0]]['branches'].append({'name':'other','type':'branch'})
        new=self.plan(True);self.assertTrue(new['conflicts'])
        with self.assertRaises(p.Refused):self.apply(new)
        self.assertEqual(len(self.api.envs[p.ENVIRONMENTS[0]]['branches']),2)
    def test_existing_ruleset_is_never_weakened(self):
        plan=self.plan(True);self.apply(plan);self.api.rules['ci-v2-audit-history']['bypass_actors']=[{'actor_type':'User','actor_id':5,'bypass_mode':'always'}]
        new=self.plan(True);self.assertTrue(new['conflicts'])
        with self.assertRaises(p.Refused):self.apply(new)
    def test_partial_failure_records_completed_and_unsuccessful_operations(self):
        plan=self.plan(True);self.api.failed=lambda m,path,b:m=='POST' and path.endswith('/rulesets')
        with self.assertRaisesRegex(p.Refused,'PARTIAL'):self.apply(plan)
        statuses=[json.loads(l)['status'] for l in self.journal.read_text().splitlines()]
        self.assertIn('VERIFIED',statuses);self.assertIn('UNSUCCESSFUL_OR_UNCERTAIN',statuses)
        self.api.failed=None;self.apply(plan);self.assertEqual(p.verify(self.api,plan)['status'],'PASS')
    def test_interrupted_environment_creation_resumes_without_replacing_policy(self):
        plan=self.plan(True);self.api.failed=lambda m,path,b:m=='POST' and 'deployment-branch-policies' in path
        with self.assertRaises(p.Refused):self.apply(plan)
        existing_id=self.api.envs[p.ENVIRONMENTS[0]]['id'];self.api.failed=None;self.apply(plan)
        self.assertEqual(self.api.envs[p.ENVIRONMENTS[0]]['id'],existing_id)
    def test_secret_is_only_stdin_to_transport_and_never_evidence(self):
        plan=self.plan(secret=True);value='FAKE PRIVATE KEY FOR UNIT TEST ONLY'
        self.apply(plan,lambda:value);self.assertNotIn(value,self.journal.read_text()+json.dumps(plan)+p.render(plan));self.assertEqual(self.api.secret_writes,1)
        self.apply(plan,lambda:self.fail('secret must not be read on idempotent replay'))
    def test_arbitrary_secret_failure_text_never_enters_journal(self):
        plan=self.plan(secret=True);sentinel='TEST_ONLY_SENSITIVE_MARKER'
        def fail():raise RuntimeError(sentinel)
        with self.assertRaises(p.Refused):self.apply(plan,fail)
        self.assertNotIn(sentinel,self.journal.read_text())
    def test_plan_cannot_contain_a_credential(self):
        value=intent();value['private_key']='not an actual key'
        with self.assertRaises(p.Refused):p.make_plan(p.inspect(self.api),value)
    def test_missing_app_observation_is_partial_not_credential_acceptance(self):
        plan=self.plan(True);self.apply(plan);self.api.app['id']=7003
        with self.assertRaises(p.Refused):p.verify(self.api,plan)
    def test_expired_plan_refused(self):
        plan=self.plan();plan['expires_at']='2000-01-01T00:00:00+00:00';plan['sha256']=p.digest({k:v for k,v in plan.items() if k!='sha256'})
        with self.assertRaises(p.Refused):self.apply(plan)
    def test_authority_variables_need_exact_hash_and_separate_review(self):
        value=intent();raw=json.dumps({'repository':p.IDENTITY['repository'],'repository_id':p.IDENTITY['repository_id']})
        value['variables']={p.PAIRS[0]+'_JSON':raw,p.PAIRS[0]+'_SHA256':p.bytehash(raw)}
        with self.assertRaises(p.Refused):p.make_plan(p.inspect(self.api),value)
        value['authority_packet']={'status':'INDEPENDENTLY_REVIEWED','sha256':'d'*64,'successor_ci_revision':'e'*40}
        self.assertFalse(p.make_plan(p.inspect(self.api),value)['conflicts'])
    def test_transport_write_allowlist_forbids_actions_source_release_and_deletes(self):
        api=p.GitHub(p.IDENTITY['repository'])
        for method,path in [('PUT','/actions/permissions'),('PUT','/contents/a'),('POST','/releases'),('DELETE','/rulesets/1')]:
            self.assertFalse(api.writable_path(method,api.base+path))
    def test_accepted_admin_bypass_needs_no_remote_write_or_ui_save(self):
        plan=self.plan(True);self.apply(plan)
        self.assertEqual(p.verify(self.api,plan)['status'],'PASS')
        for method,path,body in self.api.calls:
            if method=='PUT':self.assertNotIn('can_admins_bypass',body)
        writes=sum(c[0]!='GET' for c in self.api.calls)
        current=self.plan(True)
        self.assertEqual(current['operations'],[]);self.assertEqual(current['conflicts'],[])
        self.assertFalse(any('disable administrator bypass' in a for a in current['professor_actions']))
        self.assertEqual(p.verify(self.api,current)['status'],'PASS')
        self.assertEqual(writes,sum(c[0]!='GET' for c in self.api.calls))
    def test_bypass_mismatch_is_not_silently_accepted_or_written(self):
        self.api.new_environment_bypass=False;plan=self.plan(True);result=self.apply(plan)
        self.assertEqual(result['status'],'PARTIAL');self.assertEqual(len(result['manual_or_unverified']),2)
        self.assertEqual(p.verify(self.api,plan)['status'],'PARTIAL')
        for env in self.api.envs.values():env['policy']['can_admins_bypass']=True
        self.assertEqual(p.verify(self.api,plan)['status'],'PASS')

if __name__=='__main__':unittest.main(verbosity=2)
