"""Focused selector subprocess context tests; no network, app launch or admission."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from g2deploy import cli
from g2deploy.common import Blocked
from g2deploy.controller import runtime_env, startup_env

ROOT=Path(__file__).resolve().parents[1]
SETTINGS=json.loads((ROOT/'config.example.json').read_text())
SETTINGS['_config_path']=str(ROOT/'config.example.json')
CONTEXT={'GITHUB_REPOSITORY':'XiangruZhang007/SPHinXsistant-CI-Test',
         'GITHUB_REPOSITORY_ID':'1455203884',
         'GITHUB_READ_TOKEN':'local-unit-test-value-not-a-real-token'}

class SelectorEnvironmentTests(unittest.TestCase):
    def call(self,env,settings=None,preflight=False):
        with patch.dict(os.environ,env,clear=True):
            with patch.object(cli,'command',return_value={'status':'CHILD_NOT_EXECUTED_UNIT_CHECK_ONLY'}) as child:
                result=cli.discover(settings or SETTINGS,ROOT,preflight=preflight)
                return result,child.call_args
    def test_valid_reviewed_context_reaches_only_selector_child(self):
        _,call=self.call(CONTEXT)
        env=call.kwargs['env']
        self.assertEqual({n:env[n] for n in CONTEXT},CONTEXT)
        self.assertIn('g2deploy.selector',call.args[0])
        self.assertEqual(call.args[0][-2],'select')
    def test_missing_repository_context_blocks_before_child(self):
        for missing in ('GITHUB_REPOSITORY','GITHUB_REPOSITORY_ID'):
            with self.subTest(missing=missing):
                env={k:v for k,v in CONTEXT.items() if k!=missing}
                with patch.dict(os.environ,env,clear=True),patch.object(cli,'command') as child:
                    with self.assertRaisesRegex(Blocked,'REPOSITORY_CONTEXT_REQUIRED'):
                        cli.discover(SETTINGS,ROOT)
                    child.assert_not_called()
    def test_mismatched_repository_context_blocks_before_child(self):
        for name,value in [('GITHUB_REPOSITORY','OtherOwner/OtherRepo'),
                           ('GITHUB_REPOSITORY_ID','1455203885'),
                           ('GITHUB_REPOSITORY_ID','01455203884')]:
            with self.subTest(name=name,value=value):
                with patch.dict(os.environ,{**CONTEXT,name:value},clear=True),patch.object(cli,'command') as child:
                    with self.assertRaisesRegex(Blocked,'REPOSITORY_CONTEXT_MISMATCH'):
                        cli.discover(SETTINGS,ROOT)
                    child.assert_not_called()
    def test_unpinned_deployment_cannot_supply_repository_identity(self):
        with patch.dict(os.environ,CONTEXT,clear=True),patch.object(cli,'command') as child:
            with self.assertRaisesRegex(Blocked,'DEPLOYMENT_PIN_MISMATCH'):
                cli.discover({**SETTINGS,'deployment_sha256':'0'*64},ROOT)
            child.assert_not_called()
    def test_rehashed_wrong_identity_is_not_reviewed_identity(self):
        original=json.loads(Path(SETTINGS['deployment_file']).read_text())
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'deployment.json'
            for field,value in [('repository','OtherOwner/OtherRepo'),('repository_id',1455203885),('repository_id',True)]:
                with self.subTest(field=field,value=value):
                    raw=json.dumps({**original,field:value}).encode();p.write_bytes(raw)
                    settings={**SETTINGS,'deployment_file':str(p),'deployment_sha256':hashlib.sha256(raw).hexdigest()}
                    with patch.dict(os.environ,CONTEXT,clear=True),patch.object(cli,'command') as child:
                        with self.assertRaisesRegex(Blocked,'REVIEWED_REPOSITORY_IDENTITY_MISMATCH'):
                            cli.discover(settings,ROOT)
                        child.assert_not_called()
    def test_credentials_and_hosted_identity_do_not_cross_environments(self):
        hostile={**CONTEXT,'GH_TOKEN':'fake-other-token','GITHUB_TOKEN':'fake-workflow-token',
                 'TRUSTED_RELEASE_TOKEN':'fake-release-token','PARENT_AUTHORITY_AUDIT_TOKEN':'fake-writer-token',
                 'CI_V2_AUDIT_APP_PRIVATE_KEY':'fake-test-only-key','LLM_API_KEY':'fake-llm-key',
                 'GITHUB_ACTIONS':'true','GITHUB_EVENT_NAME':'schedule','RUNNER_ENVIRONMENT':'github-hosted'}
        _,call=self.call(hostile)
        allowed=set(CONTEXT)
        for name in set(hostile)-allowed:self.assertNotIn(name,call.kwargs['env'])
        with patch.dict(os.environ,hostile,clear=True):
            for app_env in (runtime_env(),startup_env({'startup_environment':{},'credential_environment_names':[]})):
                for name in hostile:self.assertNotIn(name,app_env)
    def test_offline_preflight_remains_credential_and_context_free(self):
        _,call=self.call(CONTEXT,preflight=True)
        self.assertEqual(call.args[0][-2],'preflight')
        for name in CONTEXT:self.assertNotIn(name,call.kwargs['env'])
    def test_missing_read_credential_still_blocks_before_child(self):
        with patch.dict(os.environ,{},clear=True),patch.object(cli,'command') as child:
            with self.assertRaisesRegex(Blocked,'READ_ONLY_GITHUB_CREDENTIAL_REQUIRED'):
                cli.discover(SETTINGS,ROOT)
            child.assert_not_called()

if __name__=='__main__':unittest.main()
