"""Reuse a verified read for REST omission; never infer or rewrite protections."""
from copy import deepcopy
from pathlib import Path
import tempfile,unittest
from test_provision import p,Fake,intent
class UpdateProjectionTests(unittest.TestCase):
    def setUp(self):
        self.api=Fake();self.plan=p.make_plan(p.inspect(self.api),intent(True))
        op=next(o for o in self.plan['operations'] if o['kind']=='ruleset' and o['name']=='ci-v2-audit-writer')
        self.api.rules[op['name']]={**deepcopy(op['after']['policy']),'id':999,'source_type':'Repository','node_id':'fixture-node'}
        original=self.api.request
        def request(method,path,body=None):
            value=original(method,path,body)
            if method=='GET' and path.endswith('/rulesets/999'):
                for rule in value['rules']:
                    if rule['type']=='update':rule.pop('parameters',None)
            return value
        self.api.request=request
    def test_exact_false_read_matches_target_with_no_write(self):
        self.api.observe_update=lambda raw:False
        obs=p.inspect(self.api);p.revalidate(self.plan,obs)
        self.assertEqual(obs['resources']['rulesets']['ci-v2-audit-writer'],next(o['after'] for o in self.plan['operations'] if o['name']=='ci-v2-audit-writer' and o['kind']=='ruleset'))
        self.assertTrue(all(c[0]=='GET' for c in self.api.calls))
    def test_true_is_retained_and_conflict_is_never_normalized_to_false(self):
        self.api.observe_update=lambda raw:True
        obs=p.inspect(self.api)
        with self.assertRaises(p.Refused):p.revalidate(self.plan,obs)
        self.assertTrue(all(c[0]=='GET' for c in self.api.calls))
    def test_missing_failed_or_malformed_observation_is_not_safe_default(self):
        for value in (None,0,'false'):
            self.api.observe_update=lambda raw:value
            with self.assertRaises(p.Refused):p.check_observation(p.inspect(self.api))
        def failed(raw):raise p.Refused('UNAVAILABLE')
        self.api.observe_update=failed
        with self.assertRaises(p.Refused):p.check_observation(p.inspect(self.api))
    def test_resume_original_digest_skips_existing_writer_and_keeps_plan_unchanged(self):
        self.api.observe_update=lambda raw:False;before=deepcopy(self.plan)
        with tempfile.TemporaryDirectory() as tmp:
            result=p.apply(self.api,self.plan,self.plan['sha256'],'CONFIGURE '+p.IDENTITY['repository'],Path(tmp)/'journal')
        self.assertEqual(result['status'],'CONFIGURATION_APPLIED');self.assertEqual(self.plan,before)
        posts=[v for method,path,v in self.api.calls if method=='POST' and path==self.api.base+'/rulesets']
        self.assertNotIn('ci-v2-audit-writer',[v['name'] for v in posts])
