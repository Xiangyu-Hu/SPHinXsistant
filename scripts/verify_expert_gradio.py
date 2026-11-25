"""Verify actual Gradio HTTP answering; real-provider execution is explicit only."""
import argparse
from contextlib import nullcontext
import inspect
import json
import os
import re
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlparse
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def session_inventory(root):
    return {str(p): p.read_bytes() for p in root.glob('*/session_*.jsonl')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--real-llm', action='store_true', help='Requires independently authorized LLM environment')
    parser.add_argument('--port', type=int, default=17865)
    parser.add_argument('--output', type=Path, default=ROOT / 'development/runtime/gradio-verification.json')
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit('Output already exists; choose a new evidence path.')
    from src import grounded_answer_v1 as grounded
    if args.real_llm:
        # Validate without logging credentials, environment values or response bodies.
        configuration = grounded.LLMConfiguration.from_environment()
        if configuration.model != 'nvidia/nemotron-3-ultra-550b-a55b' or (configuration.base_url or '').rstrip('/') != 'https://integrate.api.nvidia.com/v1':
            raise SystemExit('This acceptance run requires the specified NVIDIA model and base URL.')
        if 'xiangyullm' in (urlparse(configuration.base_url or '').hostname or '').lower():
            raise SystemExit('Forbidden provider host.')
    else:
        os.environ.update(LLM_API_KEY='synthetic-local-only', LLM_MODEL='deterministic-test')
    folder = ROOT / 'development/demo'
    runtime = ROOT / 'development/runtime'
    runtime.mkdir(exist_ok=True)
    os.environ.update(SPHINX_EXPERT_ENABLED='1', SPHINX_EXPERT_MODE='synthetic-demo',
        SPHINX_EXPERT_QA_PATH=str(folder / 'expert-qa.synthetic.json'),
        SPHINX_EXPERT_CORPUS_METADATA=str(folder / 'corpus-metadata.json'),
        GRADIO_ANALYTICS_ENABLED='False', GRADIO_TEMP_DIR=str(runtime / 'gradio'))
    from g2deploy.application import bind
    import gradio as gr
    from gradio_client import Client
    from scripts import aggregate_user_testing_feedback as aggregation
    from scripts import export_user_testing_session_md as exporter
    from scripts import submit_user_testing_session as submission
    metadata = json.loads((folder / 'corpus-metadata.json').read_text())
    qa = json.loads((folder / 'expert-qa.synthetic.json').read_text())['entries']
    normal_root = ROOT / 'data/user_testing'
    demo_root = runtime / 'demo_sessions'
    before_normal = session_inventory(normal_root)
    before_demo = set(session_inventory(demo_root))
    app, _, proof = bind(dict(app_checkout=str(ROOT), corpus_path=str(folder / 'corpus.jsonl'),
        corpus_sha256=metadata['corpus_sha256'], record_count=11637,
        queries=[dict(query=qa[0]['question'], expected_source_path=qa[0]['evidence'][0]['source_path'])]))
    app.close()
    # Production binding intentionally clears demo mode. Restore it only here,
    # in the explicitly synthetic, isolated HTTP verification launcher.
    os.environ.update(SPHINX_EXPERT_MODE='synthetic-demo',
        SPHINX_EXPERT_QA_PATH=str(folder / 'expert-qa.synthetic.json'),
        SPHINX_EXPERT_CORPUS_METADATA=str(folder / 'corpus-metadata.json'))
    from apps import gradio_app_v1 as application
    scenarios = [
        (qa[0]['question'], 'reviewed_revision', qa[0]['id'], True),
        (qa[0]['variants'][0], 'reviewed_revision', qa[0]['id'], True),
        (qa[1]['question'], 'revision_constraint', qa[1]['id'], False),
        ('Where is the SPHinXsys 2D dam break simulation case implemented?', 'no_match', None, False),
        ('How is SPHinXsim configured?', 'no_match', None, False),
    ]
    captures = []
    checks = []
    def create(**kwargs):
        used = 'Expert reference data (JSON):' in kwargs['messages'][1]['content']
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=(
            '**Synthetic deterministic HTTP verification.** '
            f'Expert reference context supplied: {used}. No scientific answer-quality claim.')))])
    client_patch = nullcontext() if args.real_llm else patch.object(grounded, 'OpenAI')
    for enabled in [True, False]:
        os.environ['SPHINX_EXPERT_ENABLED'] = '1' if enabled else '0'
        app = application.build_app()
        callbacks = [v.fn for v in app.fns.values() if v.fn and v.fn.__name__ == 'ask']
        assistant = inspect.getclosurevars(callbacks[0]).nonlocals['assistant']
        original_evaluate = assistant.expert_skill.evaluate
        def observe(query):
            result = original_evaluate(query)
            captures.append(dict(result['audit']))
            return result
        with app:
            gr.Markdown('**SYNTHETIC DATA VERIFICATION. No genuine expert review.**')
        try:
            app.launch(server_name='127.0.0.1', server_port=args.port, share=False, prevent_thread_lock=True)
            with urlopen(f'http://127.0.0.1:{args.port}/config') as response:
                assert json.load(response)['components']
            with client_patch as client, patch.object(assistant.expert_skill, 'evaluate', side_effect=observe):
                if not args.real_llm:
                    client.return_value.chat.completions.create.side_effect = create
                http_client = Client(f'http://127.0.0.1:{args.port}', verbose=False)
                current = scenarios if enabled else [(qa[0]['question'], 'disabled', None, False)]
                for query, reason, identity, used in current:
                    result = http_client.predict(query, '', configuration.base_url or '' if args.real_llm else '',
                                                 5, 'final_http_demo', api_name='/ask')
                    assert reason in result[4] and '- **Status:** successful' in result[4], result[4]
                    audit = captures[-1]
                    assert audit['reason'] == reason and audit['expert_id'] == identity
                    assert audit['context_used'] == used and audit['enabled'] == enabled
                    assert result[2] and 'repos/' in result[2], 'Repository sources must remain visible'
                    if not args.real_llm:
                        assert f'context supplied: {used}' in result[1]
                    checks.append(dict(query=query, enabled=enabled, audit=audit,
                        source_panel_verified=True, technical_details_verified=True,
                        answer_nonempty=bool(result[1]), answer_contains_repository_path='repos/' in result[1],
                        cites_retrieved_path=any(path in result[1] for path in
                            re.findall(r'repos/[A-Za-z0-9_./-]+', result[2])),
                        answer_length=len(result[1])))
        finally:
            app.close()
    assert session_inventory(normal_root) == before_normal, 'Ordinary sessions changed'
    created = [Path(p) for p in set(session_inventory(demo_root)) - before_demo]
    rows = [json.loads(line) for p in created for line in p.read_text().splitlines() if line]
    assert len(rows) == len(checks) == 6 and all(r['session_origin'] == 'synthetic_demo' for r in rows)
    assert not aggregation.select_records([(dict(r, rating='needs_review',
        suggested_correction='Synthetic verification only'), Path('demo')) for r in rows], False)
    # A mixed normal-review render is forbidden even if supplied directly.
    try:
        exporter.render_session_markdown(exporter.SessionData(Path('demo'), 'demo', 'demo', rows))
    except exporter.SyntheticSessionExportError:
        pass
    else:
        raise AssertionError('Demo Markdown unexpectedly allowed')
    for path in created:
        try:
            submission.validate_session(path)
        except submission.SubmissionError:
            pass
        else:
            raise AssertionError('Demo submission unexpectedly allowed')
    citations_verified = all(check['cites_retrieved_path'] for check in checks)
    status = 'PARTIAL' if args.real_llm and not citations_verified else 'PASS'
    report = dict(status=status, answer_citations_verified=citations_verified,
        llm='real configured provider' if args.real_llm else 'deterministic test double',
        real_llm_executed=args.real_llm, manual_browser_verified=False, http_requests=len(checks),
        checks=checks, accepted_adapter_binding=proof, ordinary_sessions_unchanged=True,
        isolated_demo_records=len(rows), normal_consumer_rejection_verified=True,
        real_answer_quality_scientifically_evaluated=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as handle:
        json.dump(report, handle, indent=2); handle.write('\n')
    print(json.dumps(dict(status=status, http_requests=len(checks), real_llm_executed=args.real_llm)))
    if status != 'PASS':
        raise SystemExit('Provider responses completed, but retrieved-path citations require review; see retained report.')


if __name__ == '__main__':
    main()
