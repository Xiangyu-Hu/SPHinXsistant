"""Preserve actual new API source defaults only under a revised reviewed plan."""
from copy import deepcopy
import unittest
from test_provision import p,Fake,intent
class SourceDefaultsTests(unittest.TestCase):
    def test_explicit_copilot_source_default_never_adds_routine_environment_review(self):
        wanted=p.desired(intent(True));source=wanted['rulesets']['ci-v2-protected-source']
        pr=next(r['parameters'] for r in source['rules'] if r['type']=='pull_request')
        self.assertIs(pr['require_extra_approval_for_unattributed_changes'],True)
        self.assertEqual(pr['required_reviewers'],[])
        self.assertEqual(wanted['environments']['ci-v2-automatic-writer']['policy']['reviewers'],[])
        self.assertEqual(source['conditions']['ref_name']['include'],['refs/heads/main'])
    def test_existing_different_source_control_is_conflict_never_automatically_rewritten(self):
        api=Fake();target=p.desired(intent(True))['rulesets']['ci-v2-protected-source']
        raw=deepcopy(target);raw.update(id=100,source_type='Repository')
        next(r['parameters'] for r in raw['rules'] if r['type']=='pull_request')['require_extra_approval_for_unattributed_changes']=False
        api.rules[target['name']]=raw
        plan=p.make_plan(p.inspect(api),intent(True))
        self.assertTrue(any('Existing Ruleset differs' in v for v in plan['conflicts']))
        self.assertTrue(all(c[0]=='GET' for c in api.calls))
