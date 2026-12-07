"""Changed delivery boundaries; all model/network publication calls are doubles."""
from copy import deepcopy
import importlib,inspect,json,os,subprocess,tempfile,threading
from pathlib import Path
import unittest
from unittest.mock import patch,MagicMock
from test_expert_grounded_skill import SkillTests
from g2deploy import controller,cli
from g2deploy.common import atomic,read,Blocked,lock
from scripts import submit_user_testing_session as submission

class CancellationTests(unittest.TestCase):
    setUp=SkillTests.setUp
    write=SkillTests.write
    environment=SkillTests.environment

    def app(self):
        with self.environment():
            import apps.gradio_app_v1 as module
            with patch.object(module,'CORPUS_PATH',self.corpus):app=module.build_app()
        self.addCleanup(app.close)
        return {v.fn.__name__:v.fn for v in app.fns.values() if v.fn is not None}

    def args(self,control):
        return ('configure','synthetic','',5,[],'synthetic_tester',None,control,None)

    def test_normal_exception_and_empty_completion_release_markers(self):
        f=self.app();assistant=inspect.getclosurevars(f['ask']).nonlocals['assistant']
        for question in ('configure',''):
            control=f['request_received'](question)[3]
            with patch.object(assistant,'answer',side_effect=RuntimeError('synthetic provider failure')):
                if question:
                    with self.assertRaises(RuntimeError):f['ask'](*self.args(control))
                else:f['ask']('',*self.args(control)[1:])
            self.assertEqual(inspect.getclosurevars(f['request_received']).nonlocals['cancelled_requests'],{})

    def test_queued_cancel_is_cleaned_and_never_calls_provider_or_logger(self):
        f=self.app();control=f['request_received']('configure')[3];f['stop_request'](control)
        assistant=inspect.getclosurevars(f['ask']).nonlocals['assistant']
        with patch.object(assistant,'answer') as answer,patch('apps.gradio_app_v1.append_successful_interaction') as log:
            f['ask'](*self.args(control));answer.assert_not_called();log.assert_not_called()
        self.assertEqual(inspect.getclosurevars(f['request_received']).nonlocals['cancelled_requests'],{})

    def test_successful_completion_logs_once_and_releases_marker(self):
        f=self.app();control=f['request_received']('configure')[3]
        assistant=inspect.getclosurevars(f['ask']).nonlocals['assistant']
        result={'query':'configure','answer':'synthetic completed answer','success':True,
                'sources':[],'model':'synthetic','base_url':None,'error':None}
        with patch.object(assistant,'answer',return_value=result),\
             patch('apps.gradio_app_v1.append_successful_interaction',return_value=({},self.root/'synthetic.jsonl',{'interaction_id':'one'})) as log:
            output=f['ask'](*self.args(control));log.assert_called_once()
        self.assertIn('synthetic completed answer',str(output))
        self.assertEqual(inspect.getclosurevars(f['request_received']).nonlocals['cancelled_requests'],{})

    def test_external_ordinary_feedback_survives_without_submission_remote(self):
        import apps.gradio_app_v1 as module
        feedback=self.root/'persistent-feedback'
        with self.environment(),patch.dict(os.environ,{'SPHINX_EXPERT_MODE':'','SPHINX_EXPERT_ENABLED':'0',
             'SPHINX_FEEDBACK_ROOT':str(feedback),'SPHINX_SUBMISSION_CHECKOUT':str(self.root/'unavailable')}),\
             patch.object(module,'CORPUS_PATH',self.corpus):app=module.build_app()
        self.addCleanup(app.close)
        f={v.fn.__name__:v.fn for v in app.fns.values() if v.fn is not None}
        assistant=inspect.getclosurevars(f['ask']).nonlocals['assistant']
        result={'query':'configure','answer':'synthetic ordinary-path test','success':True,
                'sources':[],'model':'synthetic','base_url':None,'error':None}
        with patch.object(assistant,'answer',return_value=result):out=f['ask'](*self.args(None))
        path=Path(out[12]['session_file']);self.assertTrue(path.is_relative_to(feedback))
        self.assertIn('Feedback saved',f['save_helpful_feedback'](out[12]))
        self.assertIn('Feedback saved',f['save_review_feedback'](out[12],'unclear','Synthetic test'))
        self.assertIn('Feedback saved',f['save_correction_feedback'](out[12],'Unreviewed synthetic suggestion'))
        self.assertEqual(json.loads(path.read_text())['review_status'],'unreviewed')
        from scripts.export_user_testing_session_md import export_session
        exported=export_session(path,user_testing_root=feedback)
        self.assertIn('synthetic ordinary-path test',exported.read_text())

    def test_cancel_during_provider_cannot_log_or_display_late_answer(self):
        f=self.app();control=f['request_received']('configure')[3]
        assistant=inspect.getclosurevars(f['ask']).nonlocals['assistant']
        entered=threading.Event();release=threading.Event();results=[]
        def provider(*a,**k):
            entered.set();self.assertTrue(release.wait(5));return {'answer':'late answer must not appear','success':True}
        with patch.object(assistant,'answer',side_effect=provider),patch('apps.gradio_app_v1.append_successful_interaction') as log:
            t=threading.Thread(target=lambda:results.append(f['ask'](*self.args(control))))
            t.start();self.assertTrue(entered.wait(5));f['stop_request'](control);release.set();t.join(5)
            self.assertFalse(t.is_alive());log.assert_not_called()
        self.assertTrue(results);self.assertNotIn('late answer must not appear',str(results))
        self.assertEqual(inspect.getclosurevars(f['request_received']).nonlocals['cancelled_requests'],{})

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.control=controller.RestartController(self.root)
        self.spec={'identity':{'parent_id':'already-accepted'},'corpus_sha256':'a'*64}
        self.path=self.root/'saved.json';atomic(self.path,self.spec)
        self.old={'pid':991234,'birth':'old','spec_file':str(self.path)}
        self.previous={'identity':'previous-verified-corpus'}
        atomic(self.control.state,{'phase':'VERIFIED','active':self.old,'previous':self.previous})

    def test_cli_recovery_preserves_previous_without_discovery_or_fresh_policy(self):
        new={**self.old,'pid':991235}
        settings={'state_root':str(self.root),'storage_root':str(self.root/'corpora'),
                  'ci_checkout':str(self.root/'ci'),'execution_enabled':True}
        # Recovery uses the same lock but never a live selection or policy bypass.
        with patch.object(cli,'_freshness',side_effect=AssertionError('no new selection')) as fresh,\
             patch.object(cli,'discover',side_effect=AssertionError('no discovery')),\
             patch.object(controller,'process_birth',return_value=None),\
             patch.object(controller,'verify'),patch.object(controller,'startup_env'),\
             patch.object(controller.RestartController,'start',return_value=new),\
             patch.object(controller.RestartController,'health'):
            # Production requires persistent state outside /tmp; test the Controller
            # under its real transaction lock rather than changing the CLI guard.
            with lock(self.root):r=self.control.recover()
        self.assertTrue(r['recovered']);self.assertEqual(read(self.control.state)['previous'],self.previous)
        self.assertEqual(read(self.control.state)['active'],new);fresh.assert_not_called()

    def test_live_owned_instance_is_not_duplicated(self):
        with patch.object(self.control,'owned',return_value=True),patch.object(self.control,'health'),patch.object(self.control,'start') as start:
            self.assertFalse(self.control.recover()['recovered']);start.assert_not_called()

    def test_interrupted_transaction_and_corruption_fail_without_start(self):
        with patch.object(self.control,'start') as start:
            atomic(self.control.state,{'phase':'RESTARTING','active':self.old})
            with self.assertRaisesRegex(Blocked,'RECONCILIATION'):self.control.recover()
            start.assert_not_called()

    def test_failed_loading_retains_original_state(self):
        before=self.control.state.read_bytes()
        with patch.object(self.control,'owned',return_value=False),patch.object(controller,'process_birth',return_value=None),\
             patch.object(controller,'verify',side_effect=Blocked('CORPUS_DIGEST_MISMATCH')),patch.object(self.control,'start') as start:
            with self.assertRaises(Blocked):self.control.recover()
            start.assert_not_called()
        self.assertEqual(before,self.control.state.read_bytes())

class SubmissionContextTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.source=self.root/'source';self.dest=self.root/'submission'
        self.source.mkdir();self.dest.mkdir()
        subprocess.run(['git','init','-q',str(self.dest)],check=True)
        subprocess.run(['git','-C',str(self.dest),'remote','add','origin','https://example.invalid/review.git'],check=True)
        self.path=self.source/'data/user_testing/tester/session_test.jsonl';self.path.parent.mkdir(parents=True)
        row={k:None for k in submission.REQUIRED_FIELDS}
        row.update(interaction_id='one',tester_id='tester',session_id='session_test',session_origin='user_testing')
        self.path.write_text(json.dumps(row)+'\n')

    def call(self,**kw):
        with patch.dict(os.environ,{'SPHINX_SUBMISSION_CHECKOUT':str(self.dest)}):
            return submission.submit_configured_session(session_argument=self.path,remote='origin',project_root=self.source,**kw)

    def test_dry_run_does_not_copy_commit_or_push(self):
        r=self.call(dry_run=True);self.assertTrue(r.dry_run)
        self.assertFalse((self.dest/'data').exists())

    def test_explicit_no_push_copies_only_validated_session(self):
        with patch.object(submission,'submit_session',return_value='synthetic local submission') as submit:
            self.assertEqual(self.call(no_push=True),'synthetic local submission')
            self.assertTrue(submit.call_args.kwargs['no_push'])
            self.assertEqual((self.dest/self.path.relative_to(self.source)).read_bytes(),self.path.read_bytes())

    def test_conflict_and_synthetic_sessions_are_rejected(self):
        target=self.dest/self.path.relative_to(self.source);target.parent.mkdir(parents=True);target.write_text('existing')
        with self.assertRaises(submission.SubmissionError):self.call(no_push=True)
        self.assertEqual(target.read_text(),'existing')
        row=json.loads(self.path.read_text());row['session_origin']='synthetic_demo';self.path.write_text(json.dumps(row))
        with self.assertRaises(submission.SubmissionError):self.call(dry_run=True)

    def test_missing_remote_keeps_original_feedback(self):
        before=self.path.read_bytes()
        with self.assertRaises(submission.SubmissionError):
            with patch.dict(os.environ,{'SPHINX_SUBMISSION_CHECKOUT':str(self.dest)}):
                submission.submit_configured_session(session_argument=self.path,remote='missing',project_root=self.source,no_push=True)
        self.assertEqual(before,self.path.read_bytes())

    def test_real_separate_checkout_no_push_commits_exactly_one_session(self):
        for key,value in [('user.name','Local synthetic test'),('user.email','synthetic@localhost')]:
            subprocess.run(['git','-C',str(self.dest),'config',key,value],check=True)
        (self.dest/'README').write_text('Synthetic local fixture only\n')
        subprocess.run(['git','-C',str(self.dest),'add','README'],check=True)
        subprocess.run(['git','-C',str(self.dest),'commit','-qm','Initial synthetic fixture'],check=True)
        result=self.call(no_push=True)
        self.assertIsNotNone(result.commit)
        changed=subprocess.check_output(['git','-C',str(self.dest),'diff-tree','--no-commit-id','--name-only','-r',result.commit],text=True).splitlines()
        self.assertEqual(changed,[self.path.relative_to(self.source).as_posix()])
        self.assertEqual(self.path.read_bytes(),(self.dest/changed[0]).read_bytes())

    def test_explicit_external_feedback_root_uses_same_validator(self):
        external=self.root/'persistent-feedback';external.mkdir()
        path=external/'tester/session_test.jsonl';path.parent.mkdir();path.write_bytes(self.path.read_bytes())
        with patch.dict(os.environ,{'SPHINX_SUBMISSION_CHECKOUT':str(self.dest)}):
            result=submission.submit_configured_session(session_argument=path,remote='origin',
                dry_run=True,project_root=self.source,source_user_testing_root=external)
        self.assertEqual(result.session.relative_path,Path('data/user_testing/tester/session_test.jsonl'))
        self.assertFalse((self.dest/'data').exists())
