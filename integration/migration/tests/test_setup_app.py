"""Setup authentication contracts. All installation APIs and credentials synthetic."""
from copy import deepcopy
import base64
import datetime as dt
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from test_provision import p, Fake, intent
import setup_app_auth as a

def app():
    return {'id':a.APP_ID,'name':a.APP_NAME,'slug':'sphinxsistant-repository-setup',
        'html_url':'https://github.com/apps/sphinxsistant-repository-setup',
        'owner':{'id':a.APP_OWNER_ID,'login':a.APP_OWNER},'permissions':dict(a.PERMISSIONS),'events':[]}

def repository():
    return {'id':a.REPOSITORY_ID,'full_name':a.REPOSITORY,'owner':{'id':a.OWNER_ID}}

def installation():
    return {'id':8001,'app_id':a.APP_ID,'account':{'id':a.OWNER_ID,'login':'Xiangyu-Hu'},
        'repository_selection':'selected','suspended_at':None,'permissions':dict(a.PERMISSIONS)}

class Signer:
    key=bytearray(b'SYNTHETIC PRIVATE KEY ONLY')
    def jwt(self):return 'SYNTHETIC_JWT_ONLY'
    def close(self):pass

class MockTransport:
    def __init__(self):
        self.app=app();self.installation=installation();self.repositories=[repository()]
        self.repo=Fake();self.calls=[];self.serial=0;self.removed=False;self.now=2000000000
        self.extra_credential_scope=False;self.fail_write=False;self.revocation_failure=False
    def request(self,method,path,credential=None,body=None):
        self.calls.append((method,path,deepcopy(body)))  # Deliberately no credentials.
        if path in ('/app','/apps/sphinxsistant-repository-setup'):return deepcopy(self.app)
        if path in ('/repos/'+a.REPOSITORY+'/installation','/app/installations/8001') and method=='GET':
            if self.removed:raise a.AuthHttpError(404)
            return deepcopy(self.installation)
        if path=='/app/installations/8001' and method=='DELETE':self.removed=True;return None
        if path=='/app/installations/8001/access_tokens' and method=='POST':
            self.serial+=1
            return {'token':'SYNTHETIC_IAT_ONLY_'+str(self.serial),
                'expires_at':dt.datetime.fromtimestamp(self.now+3600,dt.timezone.utc).isoformat(),
                'permissions':deepcopy(body['permissions']),
                'repositories':deepcopy(self.repositories if self.extra_credential_scope else [repository()])}
        if path=='/installation/repositories?per_page=100&page=1':
            return {'total_count':len(self.repositories),'repositories':deepcopy(self.repositories)}
        if path=='/installation/token' and method=='DELETE':
            if self.revocation_failure:raise a.AuthHttpError(503)
            return None
        if self.fail_write and method!='GET':raise a.AuthHttpError(403)
        return self.repo.request(method,path,body)

class SetupTests(unittest.TestCase):
    def setUp(self):
        self.http=MockTransport()
        self.session=a.SetupSession(Signer(),transport=self.http,clock=lambda:self.http.now,
            authorization=a.USE_CONFIRMATION)
        self.addCleanup(self.session.close)
    def api(self):return p.GitHub(a.REPOSITORY,setup_session=self.session)

    def test_app_check_never_discovers_installation_or_mints_token(self):
        result=self.session.app_check()
        self.assertEqual(result['status'],'PASS');self.assertEqual(result['visibility'],'public')
        self.assertEqual([c[1] for c in self.http.calls],['/app','/apps/sphinxsistant-repository-setup'])
        self.assertEqual(result['installation_url'],app()['html_url']+'/installations/new')

    def test_app_identity_owner_permission_and_url_mismatches(self):
        changes=[{'id':1},{'name':'other'},{'owner':{'id':1,'login':a.APP_OWNER}},
                 {'permissions':{'administration':'write'}},{'html_url':'https://evil.invalid/apps/x'},
                 {'events':['push']}]
        for change in changes:
            with self.subTest(change=change),self.assertRaises(a.AuthError):a.check_app({**app(),**change})

    def test_explicit_installation_access_required_before_network(self):
        self.session.authorization=None
        with self.assertRaises(a.AuthError):self.session.discover()
        self.assertEqual(self.http.calls,[])

    def test_destination_specific_discovery_and_live_principal(self):
        principal=self.session.principal();self.assertEqual(principal['installation_id'],8001)
        self.assertEqual(principal['full_grant_repository_ids'],[a.REPOSITORY_ID])
        self.assertNotIn('/app/installations',[c[1] for c in self.http.calls])
        self.assertTrue(any(c[1]=='/repos/'+a.REPOSITORY+'/installation' for c in self.http.calls))
        self.assertEqual(self.http.calls[-1][:2],('DELETE','/installation/token'))

    def test_missing_installation_is_not_an_empty_repository(self):
        self.http.removed=True
        with self.assertRaisesRegex(a.AuthError,'UNAVAILABLE'):self.session.discover()
        self.assertFalse(any(c[0]=='POST' for c in self.http.calls))

    def test_wrong_installation_account_app_scope_and_suspension_rejected(self):
        changes=[{'id':8002},{'app_id':1},{'account':{'id':1,'login':'Xiangyu-Hu'}},
            {'repository_selection':'all'},{'suspended_at':'2026-01-01T00:00:00Z'},
            {'permissions':{'metadata':'read'}}]
        for change in changes:
            with self.subTest(change=change),self.assertRaises(a.AuthError):
                a.check_installation({**installation(),**change},8001)

    def test_missing_suspension_field_is_unknown_and_refused(self):
        value=installation();value.pop('suspended_at')
        with self.assertRaises(a.AuthError):a.check_installation(value)

    def test_full_scope_audit_rejects_extra_repo_before_admin_token(self):
        self.http.repositories.append({'id':9,'full_name':'synthetic/extra','owner':{'id':9}})
        with self.assertRaisesRegex(a.AuthError,'EXCESSIVE'):self.session.credential()
        minted=[c[2] for c in self.http.calls if c[0]=='POST']
        self.assertEqual(minted,[{'permissions':{'metadata':'read'}}])
        self.assertEqual(self.http.calls[-1][:2],('DELETE','/installation/token'))
        self.assertFalse(any('/repos/synthetic/' in c[1] for c in self.http.calls))

    def test_full_scope_audit_rejects_wrong_destination_repository(self):
        self.http.repositories[0]['id']=9
        with self.assertRaises(a.AuthError):self.session.credential()

    def test_restricted_token_body_and_reuse_before_expiry(self):
        first=self.session.credential();second=self.session.credential()
        self.assertEqual(first,second)
        body=[c[2] for c in self.http.calls if c[0]=='POST'][-1]
        self.assertEqual(body,{'repository_ids':[a.REPOSITORY_ID],'permissions':a.required_permissions('inspect')})

    def test_automatic_renewal_revokes_and_rechecks_installation(self):
        first=self.session.credential();self.http.now+=3550
        self.assertNotEqual(self.session.credential(),first)
        self.assertEqual(sum(c[1]=='/repos/'+a.REPOSITORY+'/installation' for c in self.http.calls),2)

    def test_suspension_prevents_renewal(self):
        self.session.credential();self.http.now+=3550;self.http.installation['suspended_at']='now'
        with self.assertRaises(a.AuthError):self.session.credential()
        self.assertIsNone(self.session._credential)

    def test_malformed_or_overbroad_token_response_revoked(self):
        original=self.http.request
        def changed(method,path,credential=None,body=None):
            raw=original(method,path,credential,body)
            if method=='POST' and body and 'repository_ids' in body:raw['repositories'].append({'id':1})
            return raw
        with patch.object(self.http,'request',side_effect=changed),self.assertRaises(a.AuthError):self.session.credential()
        self.assertIsNone(self.session._credential)
        self.assertEqual(self.http.calls[-1][:2],('DELETE','/installation/token'))

    def test_expired_token_response_is_rejected_and_revoked(self):
        original=self.http.request
        def changed(method,path,credential=None,body=None):
            raw=original(method,path,credential,body)
            if method=='POST' and body and 'repository_ids' in body:raw['expires_at']='2000-01-01T00:00:00Z'
            return raw
        with patch.object(self.http,'request',side_effect=changed),self.assertRaises(a.AuthError):self.session.credential()

    def test_close_revokes_and_discards_credentials(self):
        self.session.credential();self.session.close()
        self.assertIsNone(self.session._credential)
        with self.assertRaises(a.AuthError):self.session.credential()

    def test_revocation_failure_is_reported_without_credentials(self):
        self.session.credential();self.http.revocation_failure=True
        with self.assertRaisesRegex(a.AuthError,'REVOCATION_UNVERIFIED') as error:self.session.close()
        self.assertNotIn('SYNTHETIC_IAT',str(error.exception));self.assertIsNone(self.session._credential)
        self.http.revocation_failure=False

    def test_inspect_plan_apply_verify_and_idempotence_use_setup_principal(self):
        api=self.api();obs=p.inspect(api);self.assertEqual(obs['resources']['actor']['kind'],'setup_installation')
        self.assertNotIn('/user',[c[1] for c in self.http.calls])
        count=len(self.http.calls);plan=p.make_plan(obs,intent());self.assertEqual(len(self.http.calls),count)
        with tempfile.TemporaryDirectory() as tmp:
            journal=Path(tmp)/'journal'
            result=p.apply(api,plan,plan['sha256'],'CONFIGURE '+a.REPOSITORY,journal)
            self.assertEqual(result['status'],'CONFIGURATION_APPLIED')
            writes=sum(c[0] in ('POST','PATCH','PUT') and '/repos/' in c[1] for c in self.http.calls)
            p.apply(api,plan,plan['sha256'],'CONFIGURE '+a.REPOSITORY,journal)
            self.assertEqual(writes,sum(c[0] in ('POST','PATCH','PUT') and '/repos/' in c[1] for c in self.http.calls))
            verification=p.verify(api,plan);self.assertEqual(verification['status'],'PASS')
            self.assertTrue(all(self.http.repo.variables[n]=='false' for n in p.SWITCHES))
            evidence=json.dumps([obs,plan,result,verification])+journal.read_text()
            for secret in ('SYNTHETIC_IAT','SYNTHETIC_JWT','SYNTHETIC PRIVATE KEY'):self.assertNotIn(secret,evidence)

    def test_setup_does_not_bypass_plan_approval_or_stale_rejection(self):
        api=self.api();plan=p.make_plan(p.inspect(api),intent())
        with tempfile.TemporaryDirectory() as tmp:
            journal=Path(tmp)/'journal'
            with self.assertRaises(p.Refused):p.apply(api,plan,'wrong','CONFIGURE '+a.REPOSITORY,journal)
            self.http.repo.head='c'*40
            with self.assertRaises(p.Refused):p.apply(api,plan,plan['sha256'],'CONFIGURE '+a.REPOSITORY,journal)
        self.assertFalse(any(c[0]!='GET' for c in self.http.repo.calls))

    def test_setup_partial_journal_sanitizes_failure(self):
        api=self.api();plan=p.make_plan(p.inspect(api),intent());self.http.fail_write=True
        with tempfile.TemporaryDirectory() as tmp:
            journal=Path(tmp)/'journal'
            with self.assertRaisesRegex(p.Refused,'PARTIAL'):p.apply(api,plan,plan['sha256'],'CONFIGURE '+a.REPOSITORY,journal)
            self.assertIn('UNSUCCESSFUL_OR_UNCERTAIN',journal.read_text());self.assertNotIn('SYNTHETIC_IAT',journal.read_text())

    def test_other_repository_and_user_endpoints_rejected(self):
        for path in ('/repos/other/repo','/user'):
            with self.subTest(path=path),self.assertRaises(p.Refused):self.api().request('GET',path)

    def test_child_gh_receives_credential_only_in_environment(self):
        api=self.api();captured={}
        def run(args,**kwargs):
            captured.update(args=args,env=dict(kwargs['env']),stdin=kwargs['input'])
            return type('Result',(),{'returncode':0})()
        before=dict(os.environ)
        with patch.object(p.subprocess,'run',side_effect=run):api.secret(p.SECRET,'SYNTHETIC DISTINCT WRITER PRIVATE KEY')
        self.assertTrue(captured['env']['GH_TOKEN'].startswith('SYNTHETIC_IAT'))
        self.assertNotIn('SYNTHETIC_IAT',' '.join(captured['args']));self.assertEqual(before,dict(os.environ))

    def test_setup_key_cannot_become_writer_secret_or_observer(self):
        with self.assertRaises(p.Refused):self.api().secret(p.SECRET,Signer.key.decode())
        with self.assertRaises(p.Refused):p.app_observer(a.APP_ID,3)
        value=intent(True);value['writer']['app_id']=a.APP_ID
        with self.assertRaises(p.Refused):p.make_plan(p.inspect(Fake()),value)

    def test_uninstall_exact_confirmation_before_network(self):
        for confirmation in ('yes','UNINSTALL WRITER','UNINSTALL SETUP APP 5923576'):
            with self.subTest(confirmation=confirmation),self.assertRaises(a.AuthError):self.session.uninstall(8001,confirmation)
        self.assertEqual(self.http.calls,[])

    def test_uninstall_only_exact_setup_installation_and_verify_disappearance(self):
        self.session.credential()
        result=self.session.uninstall(8001,f'UNINSTALL SETUP APP {a.APP_ID} INSTALLATION 8001 FROM {a.REPOSITORY}')
        self.assertEqual(result['status'],'PASS');self.assertFalse(result['permanent_writer_modified'])
        self.assertEqual([c[1] for c in self.http.calls if c[0]=='DELETE' and c[1]!='/installation/token'],['/app/installations/8001'])
        self.assertEqual(self.http.repo.calls,[])

    def test_uninstall_refuses_unexpected_installation_id(self):
        with self.assertRaises(a.AuthError):self.session.uninstall(9,f'UNINSTALL SETUP APP {a.APP_ID} INSTALLATION 9 FROM {a.REPOSITORY}')
        self.assertFalse(self.http.removed)

    def test_transport_errors_never_echo_server_or_credentials(self):
        with patch.object(a,'build_opener',side_effect=Exception('SYNTHETIC_PRIVATE_MARKER')):
            with self.assertRaises(a.AuthError) as error:a.Transport().request('GET','/app','SYNTHETIC_IAT')
        self.assertNotIn('SYNTHETIC',str(error.exception))

    def test_app_check_cli_persists_allowlisted_metadata_only(self):
        self.http.app.update(pem='SYNTHETIC_SENSITIVE_PEM',client_secret='SYNTHETIC_SENSITIVE_CLIENT')
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'app.json';stdout=io.StringIO()
            argv=['provision','app-check','--setup-key-path','/private/synthetic.pem','--output',str(output)]
            with patch.object(p.sys,'argv',argv),patch.object(a,'KeySigner',return_value=Signer()),\
                 patch.object(a,'Transport',return_value=self.http),patch('sys.stdout',stdout):
                self.assertEqual(p.main(),0)
            combined=stdout.getvalue()+output.read_text()
            self.assertNotIn('SYNTHETIC_SENSITIVE',combined);self.assertNotIn('SYNTHETIC_JWT',combined)
            self.assertEqual(output.stat().st_mode & 0o777,0o600)
            self.assertEqual([c[0] for c in self.http.calls],['GET','GET'])

    def test_cli_inspection_requires_authorization_before_key_or_network(self):
        argv=['provision','inspect','--setup-key-path','/private/synthetic.pem','--output','/unused']
        with patch.object(p.sys,'argv',argv),patch.object(a,'KeySigner') as key,patch('sys.stdout',io.StringIO()):
            self.assertEqual(p.main(),1)
        key.assert_not_called();self.assertEqual(self.http.calls,[])

    def test_full_writer_configuration_stays_separate_under_setup_auth(self):
        api=self.api();api.observe_app=lambda:deepcopy(self.http.repo.app)
        plan=p.make_plan(p.inspect(api),intent(True,True));self.assertFalse(plan['conflicts'])
        def encrypted_write(args,**kwargs):
            self.assertNotEqual(kwargs['input'],Signer.key.decode())
            self.http.repo.secrets[p.SECRET]='synthetic-time'
            return type('Result',(),{'returncode':0})()
        with tempfile.TemporaryDirectory() as tmp,patch.object(p.subprocess,'run',side_effect=encrypted_write):
            result=p.apply(api,plan,plan['sha256'],'CONFIGURE '+a.REPOSITORY,Path(tmp)/'journal',
                lambda:'SYNTHETIC DISTINCT WRITER PRIVATE KEY')
            self.assertEqual(result['status'],'CONFIGURATION_APPLIED')
            self.assertEqual(p.verify(api,plan)['status'],'PASS')
        self.assertEqual(len(self.http.repo.rules),3);self.assertEqual(len(self.http.repo.envs),2)
        self.assertEqual(self.http.repo.app['app_id'],7001)

    def test_uninstall_verification_failure_never_claims_success(self):
        original=self.http.request
        def still_available(method,path,credential=None,body=None):
            if method=='DELETE' and path=='/app/installations/8001':return None
            return original(method,path,credential,body)
        with patch.object(self.http,'request',side_effect=still_available),self.assertRaises(a.AuthError):
            self.session.uninstall(8001,f'UNINSTALL SETUP APP {a.APP_ID} INSTALLATION 8001 FROM {a.REPOSITORY}')

class KeyTests(unittest.TestCase):
    def test_real_rs256_jwt_signature_with_disposable_synthetic_key(self):
        # Generated solely for this test in a disposable directory, not the real key.
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
            path=Path(tmp)/'fixture.pem'
            generated=subprocess.run(['openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:2048',
                '-out',str(path)],capture_output=True)
            self.assertEqual(generated.returncode,0);path.chmod(0o600)
            signer=a.KeySigner(path=str(path),clock=lambda:2000000000)
            try:
                jwt=signer.jwt();head,claims,signature=jwt.split('.')
                decode=lambda value:base64.urlsafe_b64decode(value+'='*(-len(value)%4))
                payload=json.loads(decode(claims));self.assertEqual(payload,{'iat':1999999940,'exp':2000000300,'iss':str(a.APP_ID)})
                signature_path=Path(tmp)/'signature';signature_path.write_bytes(decode(signature))
                verified=subprocess.run(['openssl','dgst','-sha256','-prverify',str(path),
                    '-signature',str(signature_path)],input=(head+'.'+claims).encode(),capture_output=True)
                self.assertEqual(verified.returncode,0)
                with path.open('rb') as stream:
                    inherited=a.KeySigner(fd=stream.fileno());self.assertTrue(inherited.jwt());inherited.close()
            finally:signer.close()
            self.assertFalse(signer.key)

    def test_unsafe_key_mode_workspace_path_and_ambiguous_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'fixture.pem';path.write_text('SYNTHETIC PRIVATE KEY ONLY');path.chmod(0o644)
            with self.assertRaises(a.AuthError):a.KeySigner(path=str(path))
        with self.assertRaises(a.AuthError):a.KeySigner(path=str(Path(__file__).resolve()))
        with self.assertRaises(a.AuthError):a.KeySigner(path='/private/unused',fd=3)

if __name__=='__main__':unittest.main()
