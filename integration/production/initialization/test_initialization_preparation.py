"""Synthetic Owner/API inputs only; no genuine authority or network operation."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import collect_owner_observation as collect

PROJECT = collect.PROJECT
spec = importlib.util.spec_from_file_location('credential_validator', PROJECT/'scripts/verify_ci_v2_writer_credentials.py')
credentials = importlib.util.module_from_spec(spec)
spec.loader.exec_module(credentials)

class OwnerCollectionTests(unittest.TestCase):
    def setUp(self):
        self.head='a'*40
        self.now=datetime.now(timezone.utc).replace(microsecond=0)
        self.calls=[]
        self.ids=json.loads((PROJECT/'configs/production_resources.json').read_text())
        intent={'schema_version':1,'identity':collect.provisioning.IDENTITY,'configure_writer':True,
            'writer':{'app_id':6026750,'installation_id':188308400,'owner_control_confirmed':True}}
        target=collect.provisioning.desired(intent)
        base='repos/'+collect.REPO
        self.data={'user':{'id':collect.OWNER,'login':'Xiangyu-Hu'},base:{'id':1375879845,
            'full_name':collect.REPO,'owner':{'id':collect.OWNER},'default_branch':'main','private':False,'permissions':{'admin':True}},
            base+'/pulls/8':{'state':'open','merged':False,'head':{'sha':self.head},'base':{'ref':'main'}},
            base+'/git/ref/heads/main':{'object':{'sha':'b'*40}}}
        for name,value in target['environments'].items():
            rules=[{'type':'branch_policy'}]
            if name=='ci-v2-audit-writer':
                rules.append({'type':'required_reviewers','prevent_self_review':False,
                    'reviewers':[{'type':'User','reviewer':{'id':collect.OWNER}}]})
            self.data[base+'/environments/'+name]={'id':self.ids['environments'][name],
                'can_admins_bypass':True,'protection_rules':rules,'deployment_branch_policy':value['policy']['deployment_branch_policy']}
            self.data[base+'/environments/'+name+'/deployment-branch-policies?per_page=100']={
                'total_count':1,'branch_policies':value['branches']}
        for key,name in [('history','ci-v2-audit-history'),('writer','ci-v2-audit-writer'),('source','ci-v2-protected-source')]:
            number=self.ids['rulesets'][key]
            self.data[base+'/rulesets/'+str(number)]={**target['rulesets'][name],'id':number,'node_id':'fixture-only'}
        self.base=base
    def get(self,path):
        self.calls.append(path)
        return deepcopy(self.data[path])
    def invoke(self,**kwargs):
        return collect.collect(self.head,get=self.get,now=self.now,**kwargs)
    def test_one_authenticated_session_yields_both_existing_schemas(self):
        result=self.invoke()
        credentials.validate_observation(result['credential-observation.json'],now=self.now)
        evidence=result['runtime-observation.json']
        with tempfile.TemporaryDirectory() as folder:
            project=Path(folder);(project/'configs').mkdir()
            path=project/'configs/observation.json';path.write_text(json.dumps(evidence))
            subprocess.run(['git','init','-q',str(project)],check=True)
            subprocess.run(['git','-C',str(project),'add','configs/observation.json'],check=True)
            policy={**evidence,'schema_version':2,'valid_from':evidence['observed_at'],
                'ruleset_observation':{'mode':collect.runtime.MODE,'operation':'AUTOMATIC_LIFECYCLE',
                    'risk_acceptance':collect.runtime.RISK,'evidence_path':'configs/observation.json',
                    'evidence_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}}
            governance=collect.runtime.digest({'schema_version':1,'rulesets':evidence['rulesets'][:2]})
            checked=collect.runtime.load(project,policy,default_branch='main',governance_sha256=governance,
                operation='AUTOMATIC_LIFECYCLE',now=self.now)
            self.assertEqual(checked,evidence)
        self.assertFalse(result['provenance.json']['policy_approval_granted'])
        self.assertEqual(self.calls.count('user'),1)
        self.assertEqual(len([c for c in self.calls if '/rulesets/' in c]),3)
    def test_non_owner_and_installation_principal_cannot_create_owner_evidence(self):
        for user in ({'id':239840087,'login':'XiangruZhang007'},{'id':5923576,'login':'setup[bot]'}):
            self.data['user']=user;self.calls=[]
            with self.assertRaisesRegex(ValueError,'AUTHENTICATED_OWNER_REQUIRED'):self.invoke()
            self.assertEqual(self.calls,['user'])
    def test_owner_without_actual_admin_readback_rejected(self):
        self.data[self.base]['permissions']={'push':True}
        with self.assertRaisesRegex(ValueError,'OWNER_ADMIN'):self.invoke()
    def test_changed_review_subject_rejected(self):
        self.data[self.base+'/pulls/8']['head']['sha']='c'*40
        with self.assertRaisesRegex(ValueError,'REVIEW_HEAD_CHANGED'):self.invoke()
    def test_accepted_true_bypass_remains_an_explicit_readback(self):
        for name in self.ids['environments']:
            path=self.base+'/environments/'+name
            for bad in (False,None,1,'true'):
                self.data[path]['can_admins_bypass']=bad
                with self.subTest(environment=name,value=bad),self.assertRaisesRegex(ValueError,'ENVIRONMENT_IDENTITY'):self.invoke()
            self.data[path]['can_admins_bypass']=True
    def test_automatic_reviewer_and_wrong_branch_are_rejected(self):
        path=self.base+'/environments/ci-v2-automatic-writer'
        self.data[path]['protection_rules'].append({'type':'required_reviewers','reviewers':[{'type':'User','reviewer':{'id':collect.OWNER}}]})
        with self.assertRaisesRegex(ValueError,'ENVIRONMENT_POLICY_CHANGED'):self.invoke()
        self.data[path]['protection_rules']=[{'type':'branch_policy'}]
        self.data[path+'/deployment-branch-policies?per_page=100']['branch_policies'][0]['name']='other'
        with self.assertRaisesRegex(ValueError,'ENVIRONMENT_POLICY_CHANGED'):self.invoke()
    def test_audit_reviewer_is_preserved(self):
        rules=self.data[self.base+'/environments/ci-v2-audit-writer']['protection_rules']
        rules[1]['reviewers'][0]['reviewer']['id']=239840087
        with self.assertRaisesRegex(ValueError,'ENVIRONMENT_POLICY_CHANGED'):self.invoke()
    def test_graphql_is_used_only_for_omitted_update_parameter_and_never_defaults_false(self):
        path=self.base+'/rulesets/'+str(self.ids['rulesets']['writer'])
        del self.data[path]['rules'][1]['parameters']
        for value in (True,None,0,'false'):
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'WRITER_UPDATE_POLICY_CHANGED'):
                self.invoke(update=lambda _:value)
        self.assertIn('runtime-observation.json',self.invoke(update=lambda _:False))
        self.assertNotIn('parameters',self.data[path]['rules'][1])
    def test_visible_ruleset_bypass_change_remains_a_failure(self):
        self.data[self.base+'/rulesets/'+str(self.ids['rulesets']['history'])]['bypass_actors']=[{'actor_id':1}]
        with self.assertRaisesRegex(ValueError,'REVIEWED_RULESET_CHANGED'):self.invoke()

class WorkflowBoundaryTests(unittest.TestCase):
    def test_existing_selector_accepts_the_actual_public_root_and_proposed_source_scope(self):
        import os
        from unittest.mock import patch
        from src import continuous_build_policy
        templates=json.loads((PROJECT/'integration/production/initialization/binding-templates.json').read_text())
        source=templates['source_changes']['configs/ci_v2_production_source_policy.json']
        root=json.loads((PROJECT/'configs/ci_v2_production_root_registry.json').read_text())
        with patch.dict(os.environ,{'GITHUB_REPOSITORY':collect.REPO,'GITHUB_REPOSITORY_ID':'1375879845'}):
            key,entry,_=continuous_build_policy._parent(PROJECT,root,source)
        self.assertEqual(key,'official-research-parent-9519233d')
        self.assertEqual(entry['expected_reference_sha256'],'2383dfa9a158c7376186f9874311c6592c18da739cf322f0e7456681e09a7f73')

    def test_review_templates_cannot_be_loaded_as_final_authority(self):
        from src import genuine_continuous_execution as genuine,automatic_lifecycle_policy as policy
        template=json.loads((PROJECT/'integration/production/initialization/binding-templates.json').read_text())
        with self.assertRaises(ValueError):genuine._shape(template['external_deployment_template'])
        # The source policy is now a fully specified review proposal. Authority
        # still needs the actual protected merge, external pins and activation.
        checked=policy.validate(template['source_changes']['configs/ci_v2_production_lifecycle_policy.json'],'a'*64)
        self.assertIsNone(checked['expires_at'])
        self.assertTrue(json.loads((PROJECT/'configs/production_resources.json').read_text())['provisioning_verified'])

    def test_temporary_preparation_switch_exposes_only_owner_credential_verification(self):
        import yaml
        from test_production_destination import enabled
        values={'github.repository':collect.REPO,'github.repository_id':'1375879845',
            'github.ref':'refs/heads/main','github.event_name':'workflow_dispatch',
            'github.actor_id':str(collect.OWNER),'github.run_attempt':1,
            'vars.PARENT_AUTHORITY_WRITER_PREPARATION_ENABLED':'true',
            **{'vars.'+name:'false' for name in ('CONTINUOUS_CONSTRUCTION_ENABLED',
                'CONTINUOUS_PUBLICATION_ENABLED','AUTOMATIC_LIFECYCLE_ENABLED')}}
        active=[]
        for path in (PROJECT/'.github/workflows').glob('*.yml'):
            doc=yaml.load(path.read_text(),Loader=yaml.BaseLoader)
            for name,job in doc['jobs'].items():
                if enabled(job['if'],values):active.append((path.name,name))
        self.assertEqual(active,[('ci_v2_writer_credentials.yml','verify-credentials')])
        doc=yaml.load((PROJECT/'.github/workflows/ci_v2_writer_credentials.yml').read_text(),Loader=yaml.BaseLoader)
        self.assertEqual(doc['jobs']['verify-credentials']['strategy']['matrix']['environment'],['ci-v2-automatic-writer'])
        values['github.actor_id']='239840087'
        self.assertFalse(enabled(doc['jobs']['verify-credentials']['if'],values))

    def test_routine_writer_has_no_manual_audit_dependency(self):
        import yaml
        doc=yaml.safe_load((PROJECT/'.github/workflows/upstream_refresh.yml').read_text())
        writer=doc['jobs']['automatic-parent-writer']
        self.assertEqual(writer['environment'],'ci-v2-automatic-writer')
        self.assertEqual(writer['needs'],'continuous-candidate')
        self.assertNotIn('ci-v2-audit-writer',str(doc['jobs']))
        self.assertTrue(all(j.get('if')=='${{ false }}' for j in yaml.safe_load(
            (PROJECT/'.github/workflows/ci_v2_parent_authority_transition.yml').read_text())['jobs'].values()))

if __name__=='__main__':
    unittest.main()
