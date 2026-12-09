"""Offline authorization/expiry controls; no hosted identity or acceptance claim."""
from copy import deepcopy
import hashlib,json
from pathlib import Path
import subprocess,tempfile,unittest
import test_writer_credentials as legacy
from test_runtime_ruleset_observation import EvidenceFixture
from scripts import runtime_ruleset_observation as runtime
from src import automatic_lifecycle_policy as policies,continuous_build_policy as source
from src import continuous_execution as execution,scheduled_construction as scheduled
from src import derived_parent_registry as state,native_runtime_contract as native
credentials=legacy.v
PROJECT=Path(__file__).resolve().parents[1]

def setup_snapshot(fixture):
    value=deepcopy(fixture)
    value.update(schema_version=2,source='AUTHENTICATED_SETUP_INSTALLATION',observer=deepcopy(credentials.SETUP_OBSERVER),
        provisioning_observation_sha256='e'*64,observed_at='2020-01-01T00:00:00Z',expires_at=None)
    return value

class WebCredentialTests(unittest.TestCase):
    def setUp(self):
        self.fixture=legacy.CredentialTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.observation=setup_snapshot(self.fixture.observation())
    def test_old_setup_facts_are_usable_only_with_genuine_live_owner_run(self):
        env,rows,call=self.fixture.context()
        facts=credentials.preflight(env,call,observation=self.observation)['read_only_github_token_observation']
        self.assertEqual(facts['observation_principal']['kind'],'GitHubAppInstallation')
        self.assertNotIn('owner_observation_sha256',facts)
        self.assertIsNone(facts['configuration_observation_expires_at'])
        self.assertEqual(facts['repository_data_write_authorization'],'NOT_GRANTED')
        for field in ('actor','triggering_actor'):
            bad=deepcopy(rows);bad['/repos/'+credentials.REPOSITORY+'/actions/runs/10/attempts/1'][field]['id']=239840087
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'OWNER_RUN_MISMATCH'):
                credentials.preflight(env,lambda method,path,token:bad[path],observation=self.observation)
        bad=deepcopy(env);bad['GITHUB_ACTOR_ID']='239840087'
        with self.assertRaisesRegex(ValueError,'UNTRUSTED_VERIFICATION_CONTEXT'):
            credentials.preflight(bad,call,observation=self.observation)
    def test_setup_snapshot_never_impersonates_owner_or_confers_authority(self):
        for changes in ({'observer':{'id':37415154,'login':'Xiangyu-Hu','repository_admin_observed':True}},
            {'source':'AUTHENTICATED_OWNER_CLI'},{'authorization':'GRANTED'},
            {'repository_data_writes':'AUTHORIZED'},{'provisioning_observation_sha256':None},
            {'observed_at':'2099-01-01T00:00:00Z'},{'schema_version':True}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                credentials.validate_observation({**self.observation,**changes})
    def test_old_snapshot_does_not_excuse_current_drift(self):
        env,rows,call=self.fixture.context();rows['/repos/'+credentials.REPOSITORY+'/rulesets/28926773']['enforcement']='disabled'
        with self.assertRaisesRegex(ValueError,'LIVE_RULESET_PROJECTION_CHANGED'):
            credentials.preflight(env,call,observation=self.observation)
    def test_historical_v1_cannot_acquire_null_or_long_lived_expiry(self):
        original=self.fixture.observation()
        for end in (None,'2099-01-01T00:00:00Z'):
            with self.subTest(end=end),self.assertRaises((ValueError,TypeError)):
                credentials.validate_observation({**original,'expires_at':end})

class RuntimeSnapshotTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
        self.f=EvidenceFixture(Path(folder.name),operation='AUTOMATIC_LIFECYCLE')
        self.f.evidence=setup_snapshot(self.f.evidence)
        self.f.evidence.update(kind='SETUP_RUNTIME_RULESET_OBSERVATION_V2',reviewed_base_sha='a'*40)
        self.f.policy['expires_at']=None;self.f.save()
    def test_protected_setup_facts_have_no_calendar_renewal_and_no_live_bypass_claim(self):
        value=self.f.load();result=runtime.observe(value,lambda n:next(deepcopy(r) for r in value['rulesets'] if r['id']==n))
        self.assertEqual(result['observation_source'],'AUTHENTICATED_SETUP_INSTALLATION')
        self.assertNotIn('owner_observed_at',result)
        self.assertIsNone(result['configuration_evidence_expires_at'])
        self.assertFalse(result['complete_current_ruleset_verification'])
        self.assertEqual(result['authorization'],'NOT_GRANTED')
    def test_observer_substitution_pin_tampering_and_live_bypass_still_block(self):
        self.f.evidence['observer']={'id':37415154,'login':'Xiangyu-Hu','repository_admin_observed':True};self.f.save()
        with self.assertRaisesRegex(ValueError,'SETUP_OBSERVER_REQUIRED'):self.f.load()
        self.f.evidence['observer']=deepcopy(credentials.SETUP_OBSERVER);self.f.save()
        path=self.f.project/'configs/runtime-observation.json';path.write_text('{}')
        with self.assertRaisesRegex(ValueError,'PIN_MISMATCH'):self.f.load()
        self.f.save();value=self.f.load()
        def changed(n):
            row=deepcopy(next(r for r in value['rulesets'] if r['id']==n));row['bypass_actors']=[];return row
        with self.assertRaisesRegex(ValueError,'VISIBLE_BYPASS_MISMATCH'):runtime.observe(value,changed)
    def test_policy_revocation_dates_and_future_start_remain_effective(self):
        self.f.policy['expires_at']='2021-01-01T00:00:00Z'
        with self.assertRaisesRegex(ValueError,'NOT_CURRENT'):self.f.load()
        self.f.policy.update(expires_at=None,valid_from='2099-01-01T00:00:00Z')
        with self.assertRaisesRegex(ValueError,'NOT_CURRENT'):self.f.load()

class MaterializedPolicyTests(unittest.TestCase):
    def read(self,name):return json.loads((PROJECT/name).read_text())
    def test_source_archive_schedule_and_lifecycle_all_support_explicit_no_expiry(self):
        name='configs/ci_v2_production_source_policy.json';pin=hashlib.sha256((PROJECT/name).read_bytes()).hexdigest()
        value=source.load_policy(PROJECT,name,pin);execution._archive_policy(value)
        deployment=self.read('integration/production/initialization/binding-templates.json')['external_deployment_template']
        scheduled.validate(self.read('configs/ci_v2_production_scheduled_policy.json'),deployment)
        name='configs/ci_v2_production_lifecycle_policy.json';raw=(PROJECT/name).read_bytes();original=json.loads(raw)
        policy=policies.validate(original,hashlib.sha256(raw).hexdigest())
        self.assertIsNone(policy['expires_at']);self.assertEqual(policy['component_fingerprints'],native.components(PROJECT))
        runtime.load(PROJECT,policies.observation_policy(policy),default_branch='main',
            governance_sha256=policy['governance_sha256'],operation='AUTOMATIC_LIFECYCLE')
        self.assertEqual(policy['max_generations'],512);self.assertEqual(policy['max_advance_commits'],4096)
        self.assertFalse(source.policy_current('2099-01-01T00:00:00Z',None))
        self.assertFalse(source.policy_current('2020-01-01T00:00:00Z','2021-01-01T00:00:00Z'))
        for end in ('never','',True,0):
            with self.subTest(end=end),self.assertRaises(ValueError):source.policy_interval('2020-01-01T00:00:00Z',end)
        for changes in ({'enabled':False},{'max_generations':513},{'max_advance_commits':4097},
            {'expires_at':'2021-01-01T00:00:00Z'},{'valid_from':'2099-01-01T00:00:00Z'}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):policies.validate({**original,**changes},'a'*64)
    def test_exact_planned_genesis_consumes_as_fresh_zero_without_candidate_verifier(self):
        manifest=self.read('integration/production/initialization/initialization-manifest.json');plan=manifest['genesis']
        raw=(PROJECT/'configs/ci_v2_production_lifecycle_policy.json').read_bytes();policy=policies.validate(json.loads(raw),hashlib.sha256(raw).hexdigest())
        registry=self.read('configs/ci_v2_production_root_registry.json');line=state.genesis(registry,policy)
        class Store:
            def head(self):return plan['expected_commit']
            def read(self,sha):
                if sha!=plan['expected_commit']:raise AssertionError('Unexpected history')
                return {'sha':sha,'parent':None,'registry.json':registry,'lineage.json':line}
        result=state.consume(Store(),policy,registry,lambda *a:(_ for _ in ()).throw(AssertionError('No G0 Candidate')))
        self.assertEqual(result['generation'],0);self.assertEqual(line['entries'],[])
        self.assertEqual(result['selected_parent'],policy['initial_parent_key'])
        tree_raw=b''
        for name,details in sorted(plan['blobs'].items()):
            content=state.serialize(registry if name=='registry.json' else line)
            actual=subprocess.check_output(['git','hash-object','--stdin'],input=content).decode().strip()
            self.assertEqual(actual,details['git_oid']);tree_raw+=b'100644 '+name.encode()+b'\0'+bytes.fromhex(actual)
        tree=subprocess.check_output(['git','hash-object','-t','tree','--stdin'],input=tree_raw).decode().strip()
        self.assertEqual(tree,plan['expected_tree'])
        request=plan['commit_request']
        identity='CI V2 Policy Writer <ci-v2-policy-writer@users.noreply.github.com> 946684800 +0000'
        raw=('tree '+tree+'\nauthor '+identity+'\ncommitter '+identity+'\n\n'+request['message']).encode()
        actual=subprocess.check_output(['git','hash-object','-t','commit','--stdin'],input=raw).decode().strip()
        self.assertEqual(actual,plan['expected_commit'])
        self.assertEqual(request['parents'],[])
        self.assertEqual(plan['ref_request']['sha'],actual)

if __name__=='__main__':unittest.main()
