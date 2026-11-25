"""Origin isolation on actual existing logging, consumer and Gradio interfaces."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from scripts import aggregate_user_testing_feedback as aggregate
from scripts import export_user_testing_session_md as export
from scripts import submit_user_testing_session as submit
from src import user_testing_logging_v1 as logging
from src.user_testing_origin import (DEMO_ORIGIN, USER_TESTING_ORIGIN,
                                     excluded_from_normal_review, LEGACY_DEMO_SESSION_IDS)

ROOT = Path(__file__).resolve().parents[1]


class IsolationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / 'development/runtime/tmp')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.normal = self.root / 'data/user_testing'
        self.demo = self.root / 'demo_sessions'
        self.record = dict(interaction_id='reviewer_session_test_0001', session_id='session_test',
            tester_id='reviewer', timestamp='2026-11-25T10:00:00Z', query='How to configure?',
            raw_answer='Unreviewed test answer', status='successful', review_status='unreviewed',
            sources=[dict(repository='SPHinXsim', source_path='repos/SPHinXsim/example.cpp',
                          source_role='core_library', symbol_or_section_title='configure', start_line=1, end_line=1)],
            rating='needs_review', suggested_correction='Unreviewed correction',
            feedback_category='unclear', feedback_comment='Test', model='provider-model', top_k=5,
            sphinxsys_commit='a' * 40, sphinxsim_commit='b' * 40)

    def session(self, rows=None, *, name='reviewer', root=None):
        rows = [deepcopy(self.record)] if rows is None else deepcopy(rows)
        folder = (root or self.normal) / name
        folder.mkdir(parents=True, exist_ok=True)
        for i, row in enumerate(rows, 1):
            row.update(tester_id=name, interaction_id=f'{name}_{row["session_id"]}_{i:04d}')
        path = folder / f'{rows[0]["session_id"]}.jsonl'
        path.write_text(''.join(json.dumps(r) + '\n' for r in rows))
        return path

    def write_demo(self, **kw):
        return logging.append_successful_interaction(session_state=kw.pop('session_state', None),
            tester_id=kw.pop('tester_id', 'reviewer'), query='Question', raw_answer='Provider response',
            sources=self.record['sources'], model=kw.pop('model', 'user-selected-model'),
            base_url=None, top_k=5, corpus_revisions={'SPHinXsim': 'b' * 40},
            user_testing_root=self.normal, demo_testing_root=self.demo, **kw)

    def test_logger_runtime_origin_is_independent_of_tester_and_model(self):
        with patch.dict(os.environ, SPHINX_EXPERT_MODE='synthetic-demo'):
            state, path, row = self.write_demo(tester_id='ordinary_person', model='real-provider-model')
        self.assertTrue(path.is_relative_to(self.demo))
        self.assertFalse(self.normal.exists())
        self.assertEqual(row['session_origin'], DEMO_ORIGIN)
        self.assertEqual(state['session_origin'], DEMO_ORIGIN)

    def test_ordinary_logger_and_legacy_session_state(self):
        with patch.dict(os.environ, SPHINX_EXPERT_MODE=''):
            state, path, row = self.write_demo()
            legacy_state = dict(state); legacy_state.pop('session_origin')
            next_state, next_path, _ = self.write_demo(session_state=legacy_state)
        self.assertTrue(path.is_relative_to(self.normal)); self.assertEqual(path, next_path)
        self.assertEqual(row['session_origin'], USER_TESTING_ORIGIN)
        self.assertEqual(next_state['sequence'], 2)

    def test_mode_switch_starts_new_session_and_cannot_mix_origins(self):
        state, normal_path, _ = self.write_demo(demonstration=False)
        next_state, demo_path, _ = self.write_demo(session_state=state, demonstration=True)
        self.assertNotEqual(state['session_id'], next_state['session_id'])
        self.assertTrue(normal_path.is_relative_to(self.normal)); self.assertTrue(demo_path.is_relative_to(self.demo))

    def test_demo_root_cannot_point_to_ordinary_storage(self):
        with self.assertRaisesRegex(ValueError, 'Demonstration storage'):
            logging.append_successful_interaction(session_state=None, tester_id='x', query='q',
                raw_answer='a', sources=[], model='m', base_url=None, top_k=5, demonstration=True,
                corpus_revisions={}, user_testing_root=self.normal, demo_testing_root=self.normal / 'nested')
        self.assertFalse(self.normal.exists())

    def test_feedback_preserves_origin_and_sources(self):
        _, path, original = self.write_demo(demonstration=True)
        logging.mark_interaction_helpful(session_file=path, interaction_id=original['interaction_id'], user_testing_root=self.demo)
        logging.save_suggested_correction(session_file=path, interaction_id=original['interaction_id'],
                                          correction='Unreviewed', user_testing_root=self.demo)
        row = json.loads(path.read_text())
        self.assertEqual(row['session_origin'], DEMO_ORIGIN)
        self.assertEqual(row['sources'], original['sources']); self.assertEqual(row['review_status'], 'unreviewed')
        self.assertTrue(excluded_from_normal_review(row))

    def test_actual_feedback_path_boundary_includes_demo_root(self):
        _, path, _ = self.write_demo(demonstration=True)
        with patch.object(logging, 'DEFAULT_USER_TESTING_ROOT', self.normal), \
             patch.object(logging, 'DEFAULT_DEMO_TESTING_ROOT', self.demo):
            self.assertEqual(logging._validate_session_file(path, self.normal), path.resolve())
            with self.assertRaises(logging.FeedbackPersistenceError):
                logging._validate_session_file(self.root / 'outside.jsonl', self.normal)

    def test_synthetic_needs_review_and_suggestion_excluded(self):
        for rating, correction in [('needs_review', None), (None, 'User suggestion'), ('helpful', 'User suggestion')]:
            row = dict(self.record, session_origin=DEMO_ORIGIN, rating=rating, suggested_correction=correction)
            self.session([row])
            records, _ = aggregate.load_interactions(self.normal)
            self.assertEqual(records, [])
            self.assertEqual(aggregate.select_records([(row, self.normal)], True), [])

    def test_mixed_aggregation_keeps_only_ordinary_record(self):
        path = self.session([dict(self.record, session_origin=USER_TESTING_ORIGIN),
                             dict(self.record, session_origin=DEMO_ORIGIN)])
        records, count = aggregate.load_interactions(self.normal)
        self.assertEqual(count, 1); self.assertEqual(len(records), 1)
        self.assertTrue(records[0][0]['interaction_id'].endswith('0001'))
        self.assertEqual(len(aggregate.select_records(records, True)), 1)

    def test_ordinary_aggregation_and_markdown_batch_preserve_provenance(self):
        path = self.session()
        before = path.read_bytes()
        jsonl_path, md_path, count = aggregate.aggregate(user_testing_root=self.normal, only_unreviewed=True,
                                                         timestamp_suffix='20261125T100000Z')
        out = json.loads(jsonl_path.read_text()); md = md_path.read_text()
        self.assertEqual(count, 1); self.assertEqual(out['interaction_id'], self.record['interaction_id'])
        self.assertEqual(out['sources'], self.record['sources'])
        self.assertEqual(out['sphinxsim_commit'], 'b' * 40)
        self.assertIn('Unreviewed correction', md); self.assertIn(self.record['interaction_id'], md)
        self.assertEqual(path.read_bytes(), before)

    def test_ordinary_legacy_markdown_export(self):
        path = self.session()
        before = path.read_bytes()
        output = export.export_session(path, user_testing_root=self.normal)
        md = output.read_text()
        for text in ['# User Testing Session', '## Needs Review', 'Unreviewed correction', self.record['interaction_id']]:
            self.assertIn(text, md)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(export.discover_all_sessions(user_testing_root=self.normal)[0], [path])

    def test_export_discovery_excludes_misplaced_demo(self):
        ordinary = self.session(name='ordinary')
        demo = self.session([dict(self.record, session_origin=DEMO_ORIGIN)], name='another_person')
        self.assertEqual(export.discover_all_sessions(user_testing_root=self.normal)[0], [ordinary])
        self.assertEqual(export.discover_sessions_for_input_dir(demo.parent, user_testing_root=self.normal), [])
        outputs = export.export_batch(export.discover_all_sessions(user_testing_root=self.normal)[0], user_testing_root=self.normal)
        self.assertEqual(len(outputs), 1)

    def test_explicit_and_mixed_export_rejected_without_output(self):
        for rows in [[dict(self.record, session_origin=DEMO_ORIGIN)],
                     [self.record, dict(self.record, session_origin=DEMO_ORIGIN)]]:
            path = self.session(rows)
            with self.assertRaisesRegex(export.ExportError, 'Synthetic demonstration'):
                export.export_session(path, user_testing_root=self.normal)
            with self.assertRaises(export.ExportError):
                export.export_batch([path], user_testing_root=self.normal)
        self.assertFalse((self.normal / 'markdown_exports').exists())

    def test_submit_demo_and_mixed_sessions_rejected_before_git_all_modes(self):
        for rows in [[dict(self.record, session_origin=DEMO_ORIGIN)],
                     [self.record, dict(self.record, session_origin=DEMO_ORIGIN)]]:
            path = self.session(rows)
            for flags in [dict(dry_run=True), dict(no_push=True), {}]:
                with patch.object(submit, '_git', side_effect=AssertionError('Git must not run')) as git:
                    with self.assertRaisesRegex(submit.SubmissionError, 'Synthetic demonstration'):
                        submit.submit_session(session_argument=path, remote='test', project_root=self.root, **flags)
                    git.assert_not_called()

    def test_ordinary_legacy_submission_validation_and_dry_run(self):
        path = self.session()
        info = submit.validate_session(path, project_root=self.root)
        self.assertEqual(info.interaction_count, 1)
        with patch.object(submit, '_validate_git_repository', return_value='test'), \
             patch.object(submit, '_validate_index'), patch.object(submit, '_is_ignored', return_value=False), \
             patch.object(submit, '_already_committed', return_value=False), patch.object(submit, '_git') as git:
            result = submit.submit_session(session_argument=path, remote='test', dry_run=True, project_root=self.root)
        self.assertTrue(result.dry_run); git.assert_not_called()

    def test_ordinary_no_push_and_push_modes_use_existing_git_sequence_with_mocks(self):
        path = self.session()
        relative = path.relative_to(self.root).as_posix()
        for flags in [dict(no_push=True), {}]:
            with patch.object(submit, '_validate_git_repository', return_value='test-branch'), \
                 patch.object(submit, '_validate_index'), patch.object(submit, '_verify_exact_staging'), \
                 patch.object(submit, '_is_ignored', return_value=False), \
                 patch.object(submit, '_already_committed', return_value=False), \
                 patch.object(submit, '_commit_files', return_value=[relative]), \
                 patch.object(submit, '_git', return_value=SimpleNamespace(stdout='c' * 40, returncode=0)) as git:
                result = submit.submit_session(session_argument=path, remote='test-remote', project_root=self.root, **flags)
                calls = [call.args[1] for call in git.call_args_list]
            self.assertEqual(calls[0], ['add', '--', relative])
            self.assertEqual(calls[1][0], 'commit')
            self.assertEqual(any(args[0] == 'push' for args in calls), not flags.get('no_push', False))
            self.assertEqual(result.push_status, 'not requested' if flags else 'pushed')

    def test_ordinary_helpful_and_unrated_export_and_filtering_remain_compatible(self):
        rows = [dict(self.record, rating='helpful', suggested_correction=None),
                dict(self.record, rating=None, suggested_correction=None)]
        path = self.session(rows)
        records, _ = aggregate.load_interactions(self.normal)
        self.assertEqual(aggregate.select_records(records, False), [])
        md = export.render_session_markdown(export.load_session(path, user_testing_root=self.normal))
        self.assertIn('## Helpful', md); self.assertIn('## Unrated', md)

    def test_demo_tester_symlink_cannot_redirect_into_ordinary_storage(self):
        self.normal.mkdir(parents=True); self.demo.mkdir()
        (self.demo / 'reviewer').symlink_to(self.normal, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'escaped isolated storage'):
            self.write_demo(demonstration=True)
        self.assertEqual(list(self.normal.iterdir()), [])

    def _check_launcher(self, disabled):
        from scripts import run_expert_demo
        from unittest.mock import MagicMock
        import sys
        from src.user_testing_origin import runtime_is_demo
        for deterministic in [True, False]:
            arguments = ['run_expert_demo.py']
            if deterministic: arguments.append('--deterministic-llm')
            if disabled: arguments.append('--disable-expert-skill')
            app = MagicMock()
            with patch.dict(os.environ, {}), patch.object(sys, 'argv', arguments), \
                 patch('apps.gradio_app_v1.build_app', return_value=app), patch('gradio.Markdown'):
                run_expert_demo.main()
                self.assertEqual(os.environ['SPHINX_EXPERT_ENABLED'], '0' if disabled else '1')
                self.assertTrue(runtime_is_demo())
                app.launch.assert_called_once_with(server_name='127.0.0.1', server_port=17865, share=False)

    def test_demo_launcher_supports_disabled_skill_without_losing_isolation(self):
        self._check_launcher(True)

    def test_demo_launcher_defaults_to_enabled_skill_in_both_provider_modes(self):
        self._check_launcher(False)

    def test_missing_marker_does_not_mean_approved(self):
        self.assertFalse(excluded_from_normal_review(self.record))
        self.assertEqual(self.record['review_status'], 'unreviewed')
        for value in [None, '', True, 'unknown-origin']:
            self.assertTrue(excluded_from_normal_review(dict(self.record, session_origin=value)))

    def test_historical_archives_and_copy_back_protection(self):
        manifest = json.loads((ROOT / 'development/evidence/synthetic-session-relocation.json').read_text())
        self.assertEqual(manifest['sessions'], 8); self.assertEqual(manifest['interactions'], 13)
        self.assertEqual({r['session_id'] for r in manifest['files']}, LEGACY_DEMO_SESSION_IDS)
        for item in manifest['files']:
            archive = ROOT / item['archive']; isolated = ROOT / item['isolated_copy']
            self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), item['original_sha256'])
            self.assertEqual(hashlib.sha256(isolated.read_bytes()).hexdigest(), item['isolated_sha256'])
            self.assertFalse((ROOT / item['original_location']).exists())
            originals = [json.loads(l) for l in archive.read_text().splitlines()]
            annotated = [json.loads(l) for l in isolated.read_text().splitlines()]
            for a, b in zip(originals, annotated):
                self.assertEqual(dict(a, session_origin=DEMO_ORIGIN), b)
                a.update(rating='needs_review', suggested_correction='Later feedback')
                self.assertTrue(excluded_from_normal_review(a))
                self.assertTrue(excluded_from_normal_review(dict(a, session_origin=USER_TESTING_ORIGIN)))
            # Copy each byte-identical unmarked archive into a disposable normal root.
            destination = self.normal / originals[0]['tester_id'] / archive.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(archive, destination)
            self.assertEqual(aggregate.load_interactions(self.normal)[0], [])
            self.assertEqual(export.discover_all_sessions(user_testing_root=self.normal)[0], [])
            with self.assertRaises(submit.SubmissionError): submit.validate_session(destination, project_root=self.root)

    def test_gradio_actual_matching_and_fallback_origin_for_both_provider_modes(self):
        from apps import gradio_app_v1 as appmodule
        corpus = self.root / 'corpus.jsonl'
        record = dict(repository='SPHinXsim', source_path='repos/SPHinXsim/example.cpp', chunk_id='one',
                      content='void configure() {}', symbol='configure', source_role='core_library', start_line=1, end_line=1)
        corpus.write_text(json.dumps(record) + '\n')
        entry = json.loads((ROOT / 'development/demo/expert-qa.synthetic.json').read_text())['entries'][0]
        entry.update(question='How do I configure SPHinXsim?', variants=[], reviewed_revisions={'SPHinXsim': 'b' * 40},
                     evidence=[dict(repository=record['repository'], source_path=record['source_path'], chunk_id='one',
                                    content_sha256=hashlib.sha256(record['content'].encode()).hexdigest())])
        qa = self.root / 'qa.json'; qa.write_text(json.dumps(dict(schema_version=1, entries=[entry])))
        meta = self.root / 'metadata.json'; meta.write_text(json.dumps(dict(
            corpus_sha256=hashlib.sha256(corpus.read_bytes()).hexdigest(), upstreams={'SPHinXsim': 'b' * 40})))
        append = logging.append_successful_interaction
        def local_append(**kw): return append(**kw, user_testing_root=self.normal, demo_testing_root=self.demo)
        response = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='Controlled test response'))])
        for demonstration, model in [(False, 'ordinary-model'), (True, 'deterministic-demo'), (True, 'configured-provider')]:
            with self.subTest(demonstration=demonstration, model=model), patch.dict(os.environ, dict(
                SPHINX_EXPERT_MODE='synthetic-demo' if demonstration else '', SPHINX_EXPERT_ENABLED='1',
                SPHINX_EXPERT_QA_PATH=str(qa), SPHINX_EXPERT_CORPUS_METADATA=str(meta),
                LLM_MODEL=model, LLM_API_KEY='test-only')), \
                patch.object(appmodule, 'CORPUS_PATH', corpus), \
                patch.object(appmodule, 'append_successful_interaction', side_effect=local_append), \
                patch('src.grounded_answer_v1.OpenAI') as client:
                client.return_value.chat.completions.create.return_value = response
                app = appmodule.build_app()
                try:
                    callbacks = {f.fn.__name__: f.fn for f in app.fns.values() if f.fn}
                    # A running app keeps its captured origin even if process settings later change.
                    os.environ['SPHINX_EXPERT_MODE'] = '' if demonstration else 'synthetic-demo'
                    for query in [entry['question'], 'What is the configure signature?']:
                        # UI model labels and tester names do not determine origin.
                        out = callbacks['ask'](query, 'user-overridden-label', '', 5, [], 'ordinary_person', None, None, None)
                        path = Path(out[12]['session_file']); row = json.loads(path.read_text())
                        self.assertTrue(path.is_relative_to(self.demo if demonstration else self.normal))
                        self.assertEqual(row['session_origin'], DEMO_ORIGIN if demonstration else USER_TESTING_ORIGIN)
                        self.assertEqual(row['model'], 'user-overridden-label')
                        self.assertIn(f'context used: {demonstration and query == entry["question"]}', out[4])
                        with patch.object(appmodule, 'submit_session') as submission:
                            if demonstration:
                                for mode in ['dry-run', 'no-push', 'push']:
                                    result = callbacks['submit_current_session'](out[12], 'test-remote', mode)
                                    self.assertIn('Synthetic demonstration', result[0])
                                submission.assert_not_called()
                        if not demonstration:
                            misplaced = self.session([dict(self.record, session_origin=DEMO_ORIGIN)])
                            def local_submit(**kw): return submit.submit_session(project_root=self.root, **kw)
                            with patch.object(appmodule, 'submit_session', side_effect=local_submit), \
                                 patch.object(submit, '_git', side_effect=AssertionError('No Git before origin check')) as git:
                                result = callbacks['submit_current_session']({'session_file': str(misplaced)}, 'test-remote', 'push')
                                self.assertIn('Synthetic demonstration', result[0]); git.assert_not_called()
                finally:
                    app.close()


if __name__ == '__main__':
    unittest.main()
