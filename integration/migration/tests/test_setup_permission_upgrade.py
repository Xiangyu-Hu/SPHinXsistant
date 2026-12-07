"""Synthetic upgrade/least-privilege contracts; no real keys or network."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_setup_app import MockTransport, Signer
from test_provision import p, intent
import setup_app_auth as a

class PermissionUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.http=MockTransport();self.http.app['permissions']=dict(a.UPGRADED_PERMISSIONS)
        self.session=a.SetupSession(Signer(),transport=self.http,clock=lambda:self.http.now,
                                    authorization=a.USE_CONFIRMATION,installation_id=8001)
        self.addCleanup(self.session.close)
    def token_requests(self):
        return [body for method,path,body in self.http.calls
                if method=='POST' and path.endswith('/access_tokens') and 'repository_ids' in body]
    def test_pending_registration_and_installation_are_distinct(self):
        value=self.session.operation_status('branch_cutover')
        self.assertEqual(value['registered_permissions']['contents'],'write')
        self.assertEqual(value['installation_permissions']['contents'],'read')
        self.assertEqual(value['contents_upgrade'],'PENDING_OWNER_APPROVAL')
        self.assertEqual(value['permission_status'],'NOT_GRANTED')
        self.assertEqual(self.token_requests(),[])
    def test_pending_upgrade_preserves_read_only_inspection(self):
        obs=p.inspect(p.GitHub(a.REPOSITORY,setup_session=self.session));p.check_observation(obs)
        self.assertEqual(obs['resources']['actor']['permissions']['contents'],'read')
        self.assertEqual(obs['resources']['actor']['registered_permissions']['contents'],'write')
        self.assertEqual(self.token_requests()[-1]['permissions'],a.required_permissions('inspect'))
        self.assertTrue(all(method=='GET' for method,path,body in self.http.repo.calls))
    def test_pending_upgrade_preserves_foundation_apply_and_verify(self):
        api=p.GitHub(a.REPOSITORY,setup_session=self.session);plan=p.make_plan(p.inspect(api),intent())
        with tempfile.TemporaryDirectory() as tmp:
            result=p.apply(api,plan,plan['sha256'],'CONFIGURE '+a.REPOSITORY,Path(tmp)/'journal')
        self.assertEqual(result['status'],'CONFIGURATION_APPLIED');self.assertEqual(p.verify(api,plan)['status'],'PASS')
        self.assertTrue(all(self.http.repo.variables[n]=='false' for n in p.SWITCHES))
        requested=[b['permissions'] for b in self.token_requests()]
        self.assertTrue(all(v in (a.required_permissions('inspect'),a.required_permissions('variables')) for v in requested))
        self.assertIn(a.required_permissions('variables'),requested)
    def test_registration_alone_never_enables_branch_token(self):
        with self.assertRaisesRegex(a.AuthError,'OPERATION_PERMISSION_NOT_GRANTED'):
            self.session.credential('branch_cutover',authorization=a.CUTOVER_CONFIRMATION)
        self.assertEqual(self.token_requests(),[])
        self.assertFalse(any(path.endswith('/rename') for method,path,body in self.http.calls))
    def test_missing_branch_authorization_rejected_before_network_even_if_approved(self):
        self.http.installation['permissions']=dict(a.UPGRADED_PERMISSIONS)
        for confirmation in (None,'yes',a.USE_CONFIRMATION,'CUTOVER other/repository'):
            with self.subTest(confirmation=confirmation),self.assertRaisesRegex(a.AuthError,'EXPLICIT_BRANCH'):
                self.session.credential('branch_cutover',authorization=confirmation)
        self.assertEqual(self.http.calls,[])
    def test_approved_upgrade_issues_only_cutover_permissions(self):
        self.http.installation['permissions']=dict(a.UPGRADED_PERMISSIONS)
        self.session.credential('branch_cutover',authorization=a.CUTOVER_CONFIRMATION)
        self.assertEqual(self.token_requests(),[{'repository_ids':[a.REPOSITORY_ID],
                                                'permissions':a.required_permissions('branch_cutover')}])
        self.assertNotIn('secrets',self.token_requests()[0]['permissions'])
    def test_cached_branch_token_cannot_bypass_authorization(self):
        self.http.installation['permissions']=dict(a.UPGRADED_PERMISSIONS)
        self.session.credential('branch_cutover',authorization=a.CUTOVER_CONFIRMATION)
        calls=len(self.http.calls)
        with self.assertRaises(a.AuthError):self.session.credential('branch_cutover')
        self.assertEqual(calls,len(self.http.calls))
    def test_approved_grant_still_defaults_to_inspection_profile(self):
        self.http.installation['permissions']=dict(a.UPGRADED_PERMISSIONS)
        self.session.credential()
        self.assertEqual(self.token_requests()[-1]['permissions']['contents'],'read')
        self.assertEqual(self.token_requests()[-1]['permissions'],a.required_permissions('inspect'))
        self.assertEqual(self.token_requests()[-1]['permissions']['secrets'],'read')
        self.assertNotIn('environments',self.token_requests()[-1]['permissions'])
    def test_cached_cutover_token_is_revoked_when_live_grant_loses_contents_write(self):
        self.http.installation['permissions']=dict(a.UPGRADED_PERMISSIONS)
        self.session.credential('branch_cutover',authorization=a.CUTOVER_CONFIRMATION)
        self.http.installation['permissions']=dict(a.PERMISSIONS)
        with self.assertRaisesRegex(a.AuthError,'OPERATION_PERMISSION_NOT_GRANTED'):
            self.session.credential('branch_cutover',authorization=a.CUTOVER_CONFIRMATION)
        self.assertIsNone(self.session._credential)
        self.assertEqual(self.http.calls[-1][:2],('DELETE','/installation/token'))
    def test_operation_switch_revokes_previous_token_and_minimizes_next(self):
        first=self.session.credential();self.http.calls.clear()
        second=self.session.credential('variables')
        self.assertNotEqual(first,second);self.assertEqual(self.http.calls[0][:2],('DELETE','/installation/token'))
        self.assertEqual(self.token_requests()[-1]['permissions'],{'actions_variables':'write','metadata':'read'})
    def test_all_supported_configuration_profiles_remain_bounded(self):
        for operation in ('variables','environments','rulesets','secrets'):
            self.session.credential(operation)
            self.assertEqual(self.token_requests()[-1]['permissions'],a.required_permissions(operation))
            self.assertNotIn('contents',self.token_requests()[-1]['permissions'])
    def test_unknown_operation_rejected_without_network(self):
        with self.assertRaisesRegex(a.AuthError,'UNKNOWN_SETUP_OPERATION'):self.session.credential('write_everything')
        self.assertEqual(self.http.calls,[])
    def test_extra_registered_permission_rejected_before_token_issuance(self):
        self.http.app['permissions']['issues']='write'
        with self.assertRaises(a.AuthError):self.session.credential()
        self.assertEqual(self.token_requests(),[])
    def test_extra_installation_permission_rejected_before_token_issuance(self):
        self.http.installation['permissions']['workflows']='write'
        with self.assertRaises(a.AuthError):self.session.credential()
        self.assertFalse(any(method=='POST' for method,path,body in self.http.calls))
    def test_unreviewed_upgrade_of_other_permission_is_rejected(self):
        self.http.installation['permissions']['actions']='write'
        with self.assertRaises(a.AuthError):self.session.principal()
    def test_grant_exceeding_registration_is_rejected(self):
        self.http.app['permissions']=dict(a.PERMISSIONS);self.http.installation['permissions']=dict(a.UPGRADED_PERMISSIONS)
        with self.assertRaisesRegex(a.AuthError,'EXCEEDS_REGISTRATION'):self.session.principal()
    def test_discovery_permission_race_is_rejected(self):
        original=self.http.request
        def race(method,path,credential=None,body=None):
            value=original(method,path,credential,body)
            if path=='/app/installations/8001' and method=='GET':value['permissions']=dict(a.UPGRADED_PERMISSIONS)
            return value
        with patch.object(self.http,'request',side_effect=race),self.assertRaisesRegex(a.AuthError,'CHANGED_DURING_DISCOVERY'):
            self.session.principal()
    def test_extra_repository_blocks_approved_cutover_token(self):
        self.http.installation['permissions']=dict(a.UPGRADED_PERMISSIONS)
        self.http.repositories.append({'id':9,'full_name':'other/repo','owner':{'id':9}})
        with self.assertRaisesRegex(a.AuthError,'EXCESSIVE'):
            self.session.credential('branch_cutover',authorization=a.CUTOVER_CONFIRMATION)
        self.assertEqual(self.token_requests(),[])
    def test_wrong_repository_owner_blocks_read_token(self):
        self.http.repositories[0]['owner']['id']=9
        with self.assertRaises(a.AuthError):self.session.credential()
        self.assertEqual(self.token_requests(),[])
    def test_inflated_operational_token_response_is_revoked(self):
        original=self.http.request
        def inflated(method,path,credential=None,body=None):
            value=original(method,path,credential,body)
            if method=='POST' and body and 'repository_ids' in body:value['permissions']['contents']='write'
            return value
        with patch.object(self.http,'request',side_effect=inflated),self.assertRaises(a.AuthError):self.session.credential()
        self.assertIsNone(self.session._credential);self.assertEqual(self.http.calls[-1][:2],('DELETE','/installation/token'))
    def test_observation_rejects_unexpected_fields_or_permission_changes(self):
        obs=p.inspect(p.GitHub(a.REPOSITORY,setup_session=self.session))
        for change in ({'unreviewed':True},{'permissions':{**a.PERMISSIONS,'issues':'write'}},
                       {'registered_permissions':dict(a.PERMISSIONS),'permissions':dict(a.UPGRADED_PERMISSIONS)}):
            copy=deepcopy(obs);copy['resources']['actor'].update(change);copy['fingerprint']=p.state_hash(copy)
            with self.subTest(change=change),self.assertRaises(p.Refused):p.check_observation(copy)
    def test_historical_verified_snapshot_remains_valid_offline(self):
        obs=p.inspect(p.GitHub(a.REPOSITORY,setup_session=self.session))
        del obs['resources']['actor']['registered_permissions'];obs['fingerprint']=p.state_hash(obs)
        p.check_observation(obs);self.assertFalse(p.make_plan(obs,intent())['conflicts'])
    def test_provisioner_does_not_expose_branch_or_default_writes(self):
        api=p.GitHub(a.REPOSITORY,setup_session=self.session)
        for method,path,body in [('POST',api.base+'/branches/main/rename',{'new_name':'legacy-backup'}),
                                 ('PATCH',api.base,{'default_branch':'main'})]:
            with self.subTest(path=path),self.assertRaises(p.Refused):api.request(method,path,body)
        self.assertEqual(self.http.calls,[])
    def test_permission_observation_never_grants_execution_authority(self):
        self.http.installation['permissions']=dict(a.UPGRADED_PERMISSIONS)
        status=self.session.operation_status('branch_cutover')
        self.assertEqual(status['permission_status'],'GRANTED')
        self.assertEqual(status['execution_authorization'],'NOT_GRANTED_BY_OBSERVATION')
        self.assertEqual(self.token_requests(),[])

if __name__=='__main__':unittest.main()
