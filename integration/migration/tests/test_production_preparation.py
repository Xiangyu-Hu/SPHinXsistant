"""Exact approved delegation and immutable Release planning; synthetic API only."""
from copy import deepcopy
from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
from test_provision import p,Fake,intent

def delegated():
    value=intent(True)
    value['writer']={'app_id':6026750,'installation_id':188308400,'app_owner_id':239840087,
        'owner_control_confirmed':True,'delegated_ownership_approved':True}
    return value

class ProductionPreparationTests(unittest.TestCase):
    def setUp(self):
        self.api=Fake();self.value=delegated()
        self.api.app.update(app_id=6026750,id=188308400,app_owner_id=239840087)

    def test_only_exact_explicitly_approved_student_delegation_is_accepted(self):
        plan=p.make_plan(p.inspect(self.api),self.value);self.assertEqual(plan['conflicts'],[])
        for field,bad in [('app_id',6026751),('installation_id',188308401),('app_owner_id',239840088),
                          ('delegated_ownership_approved',False),('delegated_ownership_approved','true')]:
            value=deepcopy(self.value);value['writer'][field]=bad
            self.assertTrue(p.make_plan(p.inspect(self.api),value)['conflicts'],field)

    def test_wrong_installation_account_or_permissions_remain_rejected(self):
        for field,bad in [('account',{'id':239840087}),('permissions',{'contents':'write','metadata':'read','administration':'write'}),
                          ('suspended_at','2026-12-07T00:00:00Z')]:
            app=deepcopy(self.api.app);app[field]=bad
            self.assertFalse(p.writer_matches(app,self.value['writer']))

    def test_immutable_releases_are_explicit_planned_and_idempotent(self):
        self.value['enable_immutable_releases']=True
        plan=p.make_plan(p.inspect(self.api),self.value)
        self.assertEqual(len([o for o in plan['operations'] if o['kind']=='immutable_releases']),1)
        self.assertTrue(all(c[0]=='GET' for c in self.api.calls))
        with tempfile.TemporaryDirectory() as tmp:
            journal=Path(tmp)/'journal'
            p.apply(self.api,plan,plan['sha256'],'CONFIGURE '+p.IDENTITY['repository'],journal)
            writes=sum(c[0]!='GET' for c in self.api.calls)
            p.apply(self.api,plan,plan['sha256'],'CONFIGURE '+p.IDENTITY['repository'],journal)
            self.assertEqual(writes,sum(c[0]!='GET' for c in self.api.calls))
            self.assertEqual(p.verify(self.api,plan)['status'],'PASS')
        self.assertTrue(self.api.immutable_enabled)

    def test_immutability_inaccessible_is_not_disabled_and_cannot_be_applied(self):
        self.value['enable_immutable_releases']=True
        self.api.failed=lambda method,path,body:path.endswith('/immutable-releases')
        observed=p.inspect(self.api)
        self.assertNotIn('immutable_releases',observed['resources'])
        with self.assertRaises(p.Refused):p.make_plan(observed,self.value)

    def test_no_disable_endpoint_and_no_app_permission_expansion(self):
        api=p.GitHub(p.IDENTITY['repository'])
        self.assertTrue(api.writable_path('PUT',api.base+'/immutable-releases'))
        self.assertFalse(api.writable_path('DELETE',api.base+'/immutable-releases'))
        self.assertEqual(p.setup.OPERATION_PERMISSIONS['immutable_releases'],{'administration':'write','metadata':'read'})
        self.assertNotIn('workflows',p.setup.UPGRADED_PERMISSIONS)

    def test_404_without_administrative_visibility_is_not_assumed_disabled(self):
        self.api.repo['permissions']['admin']=False
        observed=p.inspect(self.api)
        self.assertNotIn('immutable_releases',observed['resources'])
        with self.assertRaises(p.Refused):p.make_plan(observed,self.value)

    def test_live_200_disabled_response_is_planned_but_never_verified_enabled(self):
        original=self.api.request
        def request(method,path,body=None):
            if method=='GET' and path.endswith('/immutable-releases'):
                return {'enabled':False,'enforced_by_owner':False}
            return original(method,path,body)
        with patch.object(self.api,'request',side_effect=request):
            observed=p.inspect(self.api)
            self.assertIs(observed['resources']['immutable_releases'],False)
            self.value['enable_immutable_releases']=True
            plan=p.make_plan(observed,self.value)
            self.assertIn('immutable_releases',[o['kind'] for o in plan['operations']])
            self.assertEqual(p.verify(self.api,plan)['status'],'PARTIAL')

    def test_malformed_200_response_remains_incomplete_not_disabled(self):
        original=self.api.request
        for value in ({},{'enabled':0},{'enabled':'false'},{'enabled':None},None):
            def request(method,path,body=None):
                if method=='GET' and path.endswith('/immutable-releases'):return value
                return original(method,path,body)
            with patch.object(self.api,'request',side_effect=request):
                observed=p.inspect(self.api)
                self.assertNotIn('immutable_releases',observed['resources'])
                with self.assertRaises(p.Refused):p.make_plan(observed,self.value)
