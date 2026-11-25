"""Additional state/conflict boundary tests using the existing synthetic API."""
from copy import deepcopy
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from test_provision import p,Fake,intent

class Boundaries(unittest.TestCase):
    def test_string_false_cannot_enable_writer_configuration(self):
        value=intent();value['configure_writer']='false'
        with self.assertRaises(p.Refused):p.make_plan(p.inspect(Fake()),value)
    def test_unrelated_ruleset_is_preserved(self):
        api=Fake();api.rules['Unrelated']={'id':9,'name':'Unrelated','target':'branch','enforcement':'active','conditions':{'ref_name':{'include':['refs/heads/unrelated'],'exclude':[]}},'bypass_actors':[],'rules':[{'type':'deletion'}],'source_type':'Repository'}
        before=deepcopy(api.rules['Unrelated']);plan=p.make_plan(p.inspect(api),intent(True))
        with tempfile.TemporaryDirectory() as tmp:p.apply(api,plan,plan['sha256'],'CONFIGURE '+p.IDENTITY['repository'],Path(tmp)/'journal')
        self.assertEqual(api.rules['Unrelated'],before)
    def test_unavailable_bypass_visibility_stays_incomplete(self):
        api=Fake();api.rules['hidden']={'id':9,'name':'hidden','target':'branch','enforcement':'active','conditions':{'ref_name':{'include':[],'exclude':[]}},'rules':[],'source_type':'Repository'}
        obs=p.inspect(api);self.assertNotIn('rulesets',obs['resources'])
        with self.assertRaises(p.Refused):p.make_plan(obs,intent())
    def test_existing_environment_id_replacement_invalidates_plan(self):
        api=Fake();value=intent(True);plan=p.make_plan(p.inspect(api),value)
        with tempfile.TemporaryDirectory() as tmp:p.apply(api,plan,plan['sha256'],'CONFIGURE '+p.IDENTITY['repository'],Path(tmp)/'journal')
        fresh=p.make_plan(p.inspect(api),value);api.envs[p.ENVIRONMENTS[0]]['id']+=1000
        with self.assertRaises(p.Refused):p.revalidate(fresh,p.inspect(api))
    def test_pagination_reads_second_page(self):
        class Pages:
            def __init__(self):self.calls=[]
            def request(self,method,path):
                self.calls.append((method,path));return {'items':list(range(100)) if '&page=1' in path else [100]}
        api=Pages();self.assertEqual(len(p.pages(api,'/fixture','items')),101);self.assertEqual(len(api.calls),2)
    def test_transport_never_echoes_arbitrary_secret_stderr(self):
        api=p.GitHub(p.IDENTITY['repository']);sentinel='UNIT_TEST_ONLY_PRIVATE_MARKER'
        with patch.object(p.subprocess,'run',return_value=type('Result',(),{'returncode':1,'stdout':'','stderr':sentinel})()):
            with self.assertRaises(p.Refused) as error:api.secret(p.SECRET,sentinel)
        self.assertNotIn(sentinel,str(error.exception))
    def test_stdin_secret_not_command_line_and_explicit_host(self):
        api=p.GitHub(p.IDENTITY['repository']);sentinel='UNIT_TEST_ONLY_PRIVATE_MARKER'
        with patch.object(p.subprocess,'run',return_value=type('Result',(),{'returncode':0})()) as run:api.secret(p.SECRET,sentinel)
        self.assertNotIn(sentinel,' '.join(run.call_args.args[0]));self.assertEqual(run.call_args.kwargs['input'],sentinel)
        self.assertIn('https://github.com/'+p.IDENTITY['repository'],run.call_args.args[0])
    def test_app_observer_only_reads_fixed_metadata_and_does_not_put_key_in_argv(self):
        calls=[]
        class Response:
            def __init__(self,body):self.body=body
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,*args):return __import__('json').dumps(self.body).encode()
        class Opener:
            def open(self,request,**kwargs):
                calls.append(request.full_url)
                return Response({'owner':{'id':p.IDENTITY['owner_id']}} if request.full_url.endswith('/app') else {'id':7002,'app_id':7001,'account':{'id':p.IDENTITY['owner_id']},'permissions':{'contents':'write','metadata':'read'}})
        sentinel='FAKE_KEY_UNIT_TEST_ONLY'
        with patch.object(p,'private_fd',return_value=sentinel),patch.object(p,'build_opener',return_value=Opener()),patch.object(p.subprocess,'run',return_value=type('Result',(),{'returncode':0,'stdout':b'synthetic signature'})()) as run:
            result=p.app_observer(7001,3)()
        self.assertEqual(len(calls),2);self.assertTrue(all(u.startswith('https://api.github.com/') for u in calls))
        self.assertNotIn(sentinel,' '.join(run.call_args.args[0]));self.assertNotIn(sentinel,str(result));self.assertEqual(result['app_owner_id'],p.IDENTITY['owner_id'])

if __name__=='__main__':unittest.main()
