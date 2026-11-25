"""Run the actual Gradio app with explicitly synthetic references and optional fake LLM."""
import argparse
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deterministic-llm', action='store_true', help='Offline test double; no genuine model execution')
    parser.add_argument('--port', type=int, default=17865)
    parser.add_argument('--disable-expert-skill', action='store_true',
                        help='Compare ordinary RAG while retaining synthetic demonstration isolation')
    args = parser.parse_args()
    folder = ROOT / 'development/demo'
    if not (folder / 'expert-qa.synthetic.json').exists():
        raise SystemExit('Run python scripts/prepare_expert_demo.py first.')
    runtime = ROOT / 'development/runtime'
    runtime.mkdir(exist_ok=True)
    os.environ.update(SPHINX_CORPUS_PATH=str(folder / 'corpus.jsonl'),
                      SPHINX_EXPERT_ENABLED='0' if args.disable_expert_skill else '1',
                      SPHINX_EXPERT_MODE='synthetic-demo', SPHINX_EXPERT_QA_PATH=str(folder / 'expert-qa.synthetic.json'),
                      SPHINX_EXPERT_CORPUS_METADATA=str(folder / 'corpus-metadata.json'),
                      GRADIO_ANALYTICS_ENABLED='False', GRADIO_TEMP_DIR=str(runtime / 'gradio'))
    from apps.gradio_app_v1 import build_app
    import gradio as gr
    def create(**kwargs):
        prompt = kwargs['messages'][1]['content']
        used = 'Expert reference data (JSON):' in prompt
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=(
            '**Synthetic demonstration — deterministic LLM test double.**\n\n'
            f'Expert reference context supplied: {used}. '
            'This response verifies application wiring only; it is not a generated technical answer '
            'or scientific quality evaluation. Inspect Sources and Technical Details.')))])
    def run():
        app = build_app()
        # Keep a visible distinction even when a real provider is explicitly configured.
        with app:
            gr.Markdown('**SYNTHETIC DATA DEMONSTRATION. No genuine expert review.** '
                        + ('Deterministic LLM test double enabled.' if args.deterministic_llm else 'Configured LLM provider enabled.'))
        app.launch(server_name='127.0.0.1', server_port=args.port, share=False)
    if args.deterministic_llm:
        os.environ.update(LLM_API_KEY='synthetic-local-only', LLM_MODEL='deterministic-demo')
        with patch('src.grounded_answer_v1.OpenAI') as client:
            client.return_value.chat.completions.create.side_effect = create
            run()
    else:
        run()


if __name__ == '__main__':
    main()
