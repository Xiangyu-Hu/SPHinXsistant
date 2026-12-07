"""Destination guards and disabled workflows; no credentials or remote writes."""
import ast,json,re
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch,MagicMock
import yaml
from src import production_destination as destination, trusted_snapshot
from scripts import verify_ci_v2_writer_credentials as credentials
from scripts import parent_authority_writer_gate as gate, runtime_ruleset_observation as observation

ROOT=Path(__file__).resolve().parents[1]

def configured():
    value=destination.resources();value.update(provisioning_verified=True,writer_ownership_approved=True,
                                               credential_observation_sha256='a'*64)
    value['environments']={'ci-v2-audit-writer':101,'ci-v2-automatic-writer':102}
    value['rulesets']={'history':201,'writer':202,'source':203}
    return value

def enabled(expression,values):
    text=expression.removeprefix('${{').removesuffix('}}').strip().replace('always()','True')
    text=re.sub(r'\b(?:github|vars|needs|inputs)\.[A-Za-z0-9_.-]+',lambda m:repr(values.get(m[0],'')),text)
    text=text.replace('&&',' and ').replace('||',' or ')
    text=re.sub(r'!(?!=)',' not ',text).replace('false','False').replace('true','True')
    tree=ast.parse(text.strip(),mode='eval')
    allowed=(ast.Expression,ast.BoolOp,ast.And,ast.Or,ast.UnaryOp,ast.Not,ast.Compare,ast.Eq,ast.NotEq,ast.Constant)
    if any(not isinstance(n,allowed) for n in ast.walk(tree)):raise AssertionError('Unsupported guard test syntax')
    return eval(compile(tree,'guard','eval'),{'__builtins__':{}})

class DestinationTests(unittest.TestCase):
    def test_existing_unresolved_manifest_blocks_before_any_API_or_key_access(self):
        call=MagicMock(side_effect=AssertionError('No API before provisioning'))
        unresolved=destination.resources();unresolved['provisioning_verified']=False
        with patch.object(destination,'resources',return_value=unresolved):
            with self.assertRaisesRegex(ValueError,'DESTINATION_NOT_PROVISIONED'):
                credentials.preflight({},call=call)
            with self.assertRaisesRegex(ValueError,'DESTINATION_NOT_PROVISIONED'):gate.verify({},ROOT,call)
        call.assert_not_called()

    def test_exact_identity_and_positive_ids_are_required(self):
        valid=configured()
        with patch.object(destination,'resources',return_value=valid):self.assertEqual(destination.require_provisioned(),valid)
        for field in ('environments','rulesets'):
            for name in valid[field]:
                for bad in (None,False,0,-1,'101'):
                    value=deepcopy(valid);value[field][name]=bad
                    with patch.object(destination,'resources',return_value=value):
                        with self.assertRaises(ValueError):destination.require_provisioned()

    def test_destination_identity_cannot_be_substituted(self):
        original=destination.PATH.read_text();value=json.loads(original)
        for key,bad in [('repository','attacker/other'),('repository_id',True),('writer_app_id',5923576)]:
            row=deepcopy(value);row[key]=bad
            with patch.object(Path,'read_text',return_value=json.dumps(row)):
                with self.assertRaisesRegex(ValueError,'IDENTITY_MISMATCH'):destination.resources()

    def test_public_exception_is_exact_not_general(self):
        target={'id':1375879845,'full_name':'Xiangyu-Hu/SPHinXsistant','private':False}
        self.assertTrue(trusted_snapshot.repository_identity(target,target['full_name'],target['id']))
        target['id']=1455203884;target['full_name']='XiangruZhang007/SPHinXsistant-CI-Test'
        self.assertFalse(trusted_snapshot.repository_identity(target,target['full_name'],target['id']))
        target['id']=9;target['full_name']='attacker/other'
        self.assertFalse(trusted_snapshot.repository_identity(target,target['full_name'],target['id']))

    def test_all_operational_consumers_agree_on_destination(self):
        for module in (credentials,gate,observation):
            self.assertEqual(module.REPOSITORY,'Xiangyu-Hu/SPHinXsistant');self.assertEqual(module.REPOSITORY_ID,1375879845)
            self.assertEqual(module.OWNER_ID,37415154);self.assertEqual(module.APP_ID,6026750)
        self.assertEqual(credentials.INSTALLATION_ID,188308400)
        codeowners=(ROOT/'.github/CODEOWNERS').read_text()
        self.assertIn('* @Xiangyu-Hu',codeowners)
        self.assertNotIn('@XiangruZhang007',codeowners)

    def test_no_workflow_job_runs_with_disabled_or_missing_switches_or_wrong_repo(self):
        for p in (ROOT/'.github/workflows').glob('*.yml'):
            doc=yaml.load(p.read_text(),Loader=yaml.BaseLoader)
            for name,job in doc['jobs'].items():
                guard=job['if']
                for switches in ({},{'vars.CONTINUOUS_CONSTRUCTION_ENABLED':'false','vars.CONTINUOUS_PUBLICATION_ENABLED':'false','vars.AUTOMATIC_LIFECYCLE_ENABLED':'false','vars.PARENT_AUTHORITY_WRITER_PREPARATION_ENABLED':'false'}):
                    values={'github.repository':'Xiangyu-Hu/SPHinXsistant','github.repository_id':'1375879845',
                            'github.ref':'refs/heads/main','github.event_name':'schedule',**switches}
                    self.assertFalse(enabled(guard,values),(p.name,name))
                values={'github.repository':'attacker/other','github.repository_id':'9','github.ref':'refs/heads/main',
                        'github.event_name':'schedule',**{'vars.'+k:'true' for k in ('CONTINUOUS_CONSTRUCTION_ENABLED','CONTINUOUS_PUBLICATION_ENABLED','AUTOMATIC_LIFECYCLE_ENABLED','PARENT_AUTHORITY_WRITER_PREPARATION_ENABLED')}}
                self.assertFalse(enabled(guard,values),(p.name,name))

    def test_repaired_origin_and_receipt_paths_remain(self):
        s=(ROOT/'src/automatic_lifecycle.py').read_text()
        self.assertIn("instant(run.get('created_at')).isoformat()",s)
        self.assertIn('completion.origin(client',s)
        self.assertIn("args.work.parent/'continuous-result'",(ROOT/'scripts/automatic_lifecycle.py').read_text())

    def test_writer_token_actions_request_only_the_destination_repository(self):
        found=0
        for path in (ROOT/'.github/workflows').glob('*.yml'):
            workflow=yaml.load(path.read_text(),Loader=yaml.BaseLoader)
            for job in workflow['jobs'].values():
                for step in job.get('steps',[]):
                    if step.get('uses','').startswith('actions/create-github-app-token@'):
                        inputs=step['with'];found+=1
                        self.assertEqual(inputs['app-id'],'6026750')
                        self.assertEqual(inputs['owner'],'Xiangyu-Hu')
                        self.assertEqual(inputs['repositories'],'SPHinXsistant')
                        self.assertEqual(inputs['skip-token-revoke'],'false')
        self.assertEqual(found,2)
