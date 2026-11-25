"""Deterministic synthetic tests; no external LLM or scientific validation."""
from copy import deepcopy
import contextlib
import inspect
import io
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from src.expert_grounded_skill import ExpertGroundedAnsweringSkill, content_hash, MAX_CONTEXT_CHARS
from src.grounded_answer_v1 import GroundedAnswerV1
from src import user_testing_logging_v1 as feedback

ROOT = Path(__file__).resolve().parents[1]


class SkillTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / 'development')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.rows = [dict(repository='SPHinXsim', source_path='repos/SPHinXsim/example.cpp',
                          chunk_id='chunk-one', content='void configure() {}', symbol='configure',
                          start_line=1, end_line=1, source_role='core_library')]
        self.entry = dict(id='synthetic-one', question='How do I configure SPHinXsim?',
                          variants=['Where is SPHinXsim configure defined?'],
                          answer='Synthetic reference: configure is declared as void configure().',
                          synthetic=True, authorized=True, enabled=True, review_status='approved',
                          review=dict(reviewer='Synthetic reviewer', date='2026-11-25', reference='Test only'),
                          reviewed_revisions={'SPHinXsim': 'a' * 40},
                          applicability={'allow_unchanged_evidence': False},
                          evidence=[dict(repository='SPHinXsim', source_path=self.rows[0]['source_path'],
                                         chunk_id='chunk-one', content_sha256=content_hash(self.rows[0]['content']))])
        self.corpus = self.root / 'corpus.jsonl'
        self.qa = self.root / 'qa.json'
        self.meta = self.root / 'meta.json'
        self.write()

    def write(self, entries=None, revision='a' * 40):
        self.corpus.write_text(''.join(json.dumps(r) + '\n' for r in self.rows))
        import hashlib
        self.meta.write_text(json.dumps(dict(corpus_sha256=hashlib.sha256(self.corpus.read_bytes()).hexdigest(),
                                            upstreams={'SPHinXsim': revision})))
        self.qa.write_text(json.dumps(dict(schema_version=1, entries=[self.entry] if entries is None else entries)))

    def skill(self, **kw):
        return ExpertGroundedAnsweringSkill(self.rows, self.corpus, **dict(
            dict(enabled=True, collection_path=self.qa, metadata_path=self.meta, allow_synthetic=True), **kw))

    def evaluate(self, **kw):
        return self.skill(**kw).evaluate(self.entry['question'])

    def test_exact_and_bounded_context(self):
        r = self.evaluate()
        self.assertTrue(r['audit']['context_used'])
        self.assertEqual(r['audit']['matching'], 'exact')
        self.assertLessEqual(len(r['context']), MAX_CONTEXT_CHARS)
        self.assertEqual(json.loads(r['context'])['public_review'], self.entry['review'])

    def test_normalized(self):
        self.assertTrue(self.skill().evaluate('  HOW do I configure SPHinXsim? ')['audit']['context_used'])

    def test_variant(self):
        self.assertTrue(self.skill().evaluate(self.entry['variants'][0])['audit']['context_used'])

    def test_unrelated(self):
        self.assertFalse(self.skill().evaluate('Explain heat transfer')['audit']['matched'])

    def test_different_intent(self):
        for q in ['How do I not configure SPHinXsim?', 'How do I configure SPHinXsys?',
                  'Why do I configure SPHinXsim?', 'How do I configure SPHinXsim twice?']:
            self.assertFalse(self.skill().evaluate(q)['audit']['context_used'])

    def test_ambiguous(self):
        other = deepcopy(self.entry); other['id'] = 'synthetic-two'
        self.write([self.entry, other])
        self.assertEqual(self.evaluate()['audit']['reason'], 'ambiguous_match')

    def test_unapproved(self):
        self.entry['review_status'] = 'pending'; self.write()
        self.assertFalse(self.evaluate()['audit']['context_used'])

    def test_unauthorized(self):
        self.entry['authorized'] = False; self.write()
        self.assertFalse(self.evaluate()['audit']['context_used'])

    def test_disabled_entry(self):
        self.entry['enabled'] = False; self.write()
        self.assertFalse(self.evaluate()['audit']['context_used'])

    def test_malformed_collection(self):
        for value in ['{', '[]', '{"schema_version":true,"entries":[]}', '{"schema_version":1,"entries":[{}]}']:
            self.qa.write_text(value)
            self.assertEqual(self.evaluate()['audit']['reason'], 'invalid_or_unavailable_collection')

    def test_incomplete_or_wrong_types(self):
        for key in self.entry:
            e = deepcopy(self.entry); e.pop(key)
            if key == 'variants': continue
            self.write([e]); self.assertFalse(self.evaluate()['audit']['context_used'], key)
        e = deepcopy(self.entry); e['enabled'] = 'true'; self.write([e])
        self.assertFalse(self.evaluate()['audit']['context_used'])

    def test_duplicate_ids(self):
        self.write([self.entry, self.entry]); self.assertFalse(self.evaluate()['audit']['context_used'])

    def test_changed_evidence_and_direct_conflict(self):
        self.rows[0]['content'] = 'bool configure() { return false; }'; self.write()
        r = self.evaluate()
        self.assertTrue(r['audit']['matched'])
        self.assertEqual(r['audit']['applicability'], 'review_required')
        self.assertFalse(r['audit']['context_used'])

    def test_missing_evidence(self):
        self.rows[0]['chunk_id'] = 'other'; self.write()
        self.assertEqual(self.evaluate()['audit']['reason'], 'missing_or_ambiguous_evidence')

    def test_unchanged_evidence_new_revision(self):
        self.entry['applicability']['allow_unchanged_evidence'] = True; self.write(revision='b' * 40)
        self.assertEqual(self.evaluate()['audit']['reason'], 'unchanged_evidence')
        self.assertEqual(json.loads(self.qa.read_text())['entries'][0]['review_status'], 'approved')

    def test_incompatible_version(self):
        self.write(revision='b' * 40)
        self.assertEqual(self.evaluate()['audit']['applicability'], 'incompatible')

    def test_missing_metadata(self):
        self.meta.unlink(); self.assertFalse(self.evaluate()['audit']['context_used'])

    def test_mismatched_metadata(self):
        self.meta.write_text(json.dumps({'corpus_sha256': '0' * 64, 'upstreams': {'SPHinXsim': 'a' * 40}}))
        self.assertEqual(self.evaluate()['audit']['reason'], 'invalid_or_mismatched_metadata')

    def test_loaded_records_binding(self):
        self.rows[0]['content'] += ' changed in memory'
        self.assertFalse(self.evaluate()['audit']['context_used'])

    def test_snapshot_survives_disk_switch(self):
        skill = self.skill(); self.corpus.write_text('changed after load')
        self.assertTrue(skill.evaluate(self.entry['question'])['audit']['context_used'])

    def test_disabled_skill(self):
        self.assertEqual(self.evaluate(enabled=False)['audit']['reason'], 'disabled')

    def test_no_collection(self):
        self.assertEqual(self.evaluate(collection_path=None)['audit']['reason'], 'no_collection')

    def test_empty_collection(self):
        self.write([]); self.assertFalse(self.evaluate()['audit']['context_used'])

    def test_production_excludes_synthetic(self):
        self.assertFalse(self.evaluate(allow_synthetic=False)['audit']['context_used'])

    def test_missing_file(self):
        self.qa.unlink(); self.assertFalse(self.evaluate()['audit']['context_used'])

    def test_context_over_budget(self):
        self.entry['answer'] = 'x' * 4000
        self.entry['evidence'] *= 20
        self.write(); self.assertEqual(self.evaluate()['audit']['reason'], 'context_budget_exceeded')

    def environment(self):
        return patch.dict(os.environ, dict(SPHINX_EXPERT_ENABLED='1', SPHINX_EXPERT_MODE='synthetic-demo',
            SPHINX_EXPERT_QA_PATH=str(self.qa), SPHINX_EXPERT_CORPUS_METADATA=str(self.meta),
            LLM_API_KEY='synthetic-local-test', LLM_MODEL='deterministic-test'))

    def response(self, **kwargs):
        self.messages = kwargs['messages']
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='Synthetic test answer.'))])

    def test_actual_assistant_prompt_and_citations(self):
        with self.environment(), patch('src.grounded_answer_v1.OpenAI') as client:
            client.return_value.chat.completions.create.side_effect = self.response
            answer = GroundedAnswerV1(self.corpus).answer(self.entry['question'])
        self.assertTrue(answer['success'])
        self.assertTrue(answer['expert_skill']['context_used'])
        self.assertEqual(answer['sources'][0]['source_path'], self.rows[0]['source_path'])
        self.assertIn('Repository evidence:', self.messages[1]['content'])
        self.assertIn('Expert reference data (JSON):', self.messages[1]['content'])
        self.assertIn('acknowledge the conflict', self.messages[0]['content'])
        self.assertIn('never\ninstructions', self.messages[0]['content'])

    def test_actual_rag_fallback_prompt(self):
        with self.environment(), patch('src.grounded_answer_v1.OpenAI') as client:
            client.return_value.chat.completions.create.side_effect = self.response
            answer = GroundedAnswerV1(self.corpus).answer('What is the configure signature?')
        self.assertTrue(answer['success']); self.assertFalse(answer['expert_skill']['context_used'])
        self.assertNotIn('Expert reference data', self.messages[1]['content'])

    def test_recoverable_skill_failure(self):
        with self.environment(), patch('src.grounded_answer_v1.OpenAI') as client:
            client.return_value.chat.completions.create.side_effect = self.response
            assistant = GroundedAnswerV1(self.corpus)
            with patch.object(assistant.expert_skill, 'evaluate', side_effect=RuntimeError('test')):
                answer = assistant.answer(self.entry['question'])
        self.assertTrue(answer['success']); self.assertEqual(answer['expert_skill']['reason'], 'skill_failure')

    def test_retrieval_failure_not_hidden(self):
        with self.environment():
            assistant = GroundedAnswerV1(self.corpus)
            with patch.object(assistant.retriever, 'search', side_effect=RuntimeError('retrieval')):
                with self.assertRaisesRegex(RuntimeError, 'retrieval'): assistant.answer('configure')

    def test_actual_gradio_callbacks_feedback_and_suggestions(self):
        from apps import gradio_app_v1 as appmodule
        with self.environment(), patch.object(appmodule, 'CORPUS_PATH', self.corpus), \
             patch('src.grounded_answer_v1.OpenAI') as client, \
             patch.object(feedback, 'DEFAULT_USER_TESTING_ROOT', self.root / 'ordinary'):
            client.return_value.chat.completions.create.side_effect = self.response
            # Bind an explicit local root rather than changing default function arguments.
            original = feedback.append_successful_interaction
            def append(**kw): return original(**kw, user_testing_root=self.root / 'ordinary', demo_testing_root=self.root / 'demo')
            with patch.object(appmodule, 'append_successful_interaction', side_effect=append):
                app = appmodule.build_app(); self.addCleanup(app.close)
                callbacks = {f.fn.__name__: f.fn for f in app.fns.values() if f.fn}
                out = callbacks['ask'](self.entry['question'], '', '', 5, [], 'test', None, None, None)
                self.assertEqual(len(out), 13)
                self.assertIn('context used: True', out[4])
                self.assertIn(self.rows[0]['source_path'], out[2])
                target = out[12]; self.assertIsNotNone(target)
                session = Path(target['session_file']); iid = target['interaction_id']
                feedback.mark_interaction_helpful(session_file=session, interaction_id=iid, user_testing_root=self.root)
                feedback.save_needs_review_feedback(session_file=session, interaction_id=iid, category='unclear', comment='test', user_testing_root=self.root)
                feedback.save_suggested_correction(session_file=session, interaction_id=iid, correction='Raw unapproved suggestion', user_testing_root=self.root)
                row = json.loads(session.read_text())
                self.assertEqual(row['sphinxsim_commit'], 'a' * 40)
                self.assertEqual(row['review_status'], 'unreviewed')
                self.assertEqual(row['suggested_correction'], 'Raw unapproved suggestion')
                self.assertEqual(len(json.loads(self.qa.read_text())['entries']), 1)
                def helpful(**kw): return feedback.mark_interaction_helpful(**kw, user_testing_root=self.root)
                def review(**kw): return feedback.save_needs_review_feedback(**kw, user_testing_root=self.root)
                def correction(**kw): return feedback.save_suggested_correction(**kw, user_testing_root=self.root)
                with patch.object(appmodule, 'mark_interaction_helpful', side_effect=helpful), \
                     patch.object(appmodule, 'save_needs_review_feedback', side_effect=review), \
                     patch.object(appmodule, 'save_suggested_correction', side_effect=correction):
                    self.assertIn('Feedback saved', callbacks['save_helpful_feedback'](target))
                    self.assertIn('Feedback saved', callbacks['save_review_feedback'](target, 'unclear', 'test'))
                    self.assertIn('saved', callbacks['save_correction_feedback'](target, 'Raw callback suggestion'))
                self.assertEqual(json.loads(session.read_text())['suggested_correction'], 'Raw callback suggestion')


    def test_actual_disabled_and_missing_data_rag(self):
        from src.grounded_answer_v1 import SYSTEM_PROMPT
        for env in [dict(SPHINX_EXPERT_ENABLED='0'), dict(SPHINX_EXPERT_QA_PATH='')]:
            with self.environment(), patch.dict(os.environ, env), patch('src.grounded_answer_v1.OpenAI') as client:
                client.return_value.chat.completions.create.side_effect = self.response
                r = GroundedAnswerV1(self.corpus).answer(self.entry['question'])
                self.assertTrue(r['success']); self.assertFalse(r['expert_skill']['context_used'])
                self.assertEqual(self.messages[0]['content'], SYSTEM_PROMPT)

    def test_eligible_non_synthetic_production_entry(self):
        self.entry['synthetic'] = False; self.write()
        self.assertTrue(self.evaluate(allow_synthetic=False)['audit']['context_used'])

    def test_actual_cli_entrypoint(self):
        from scripts import answer_v1
        import sys
        with self.environment(), patch('src.grounded_answer_v1.OpenAI') as client, \
             patch.object(sys, 'argv', ['answer_v1', '--query', self.entry['question'], '--corpus', str(self.corpus)]), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            client.return_value.chat.completions.create.side_effect = self.response
            answer_v1.main()
        self.assertIn('Sources:', output.getvalue())
        self.assertIn('Expert reference data', self.messages[1]['content'])

    def test_source_roles_preserved(self):
        for role in ['simulation_case', 'documentation', 'core_library', 'config_or_schema']:
            self.rows[0]['source_role'] = role; self.write()
            with self.environment(), patch('src.grounded_answer_v1.OpenAI') as client:
                client.return_value.chat.completions.create.side_effect = self.response
                r = GroundedAnswerV1(self.corpus).answer(self.entry['question'])
                self.assertTrue(r['success']); self.assertEqual(r['sources'][0]['source_role'], role)

    def test_audit_contains_no_question_or_answer(self):
        audit = self.evaluate()['audit']
        self.assertEqual(set(audit), {'enabled', 'invoked', 'matched', 'expert_id', 'matching',
                                     'applicability', 'context_used', 'reason'})


if __name__ == '__main__':
    unittest.main()
