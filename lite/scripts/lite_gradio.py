#!/usr/bin/env python3
"""Local managed Lite Gradio launcher and same-process Unix-socket admin client."""
import argparse,json,os,signal,sys,threading
from contextlib import ExitStack
from pathlib import Path
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P))

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root',type=Path,default=P/'state/lite-runtime/runtime-data')
    parser.add_argument('--feedback-root',type=Path,default=P/'state/lite-local-feedback')
    parser.add_argument('--bootstrap',type=Path)
    parser.add_argument('--port',type=int,default=7861)
    parser.add_argument('--polling-interval',type=float,default=900)
    parser.add_argument('--no-poll',action='store_true')
    parser.add_argument('--expert-collection',type=Path)
    parser.add_argument('--deterministic-llm',action='store_true',help='Explicit synthetic local test only; never calls a provider')
    parser.add_argument('--admin',choices=('status','check','rollback','resume'))
    parser.add_argument('--reason',default='')
    args=parser.parse_args(argv)
    os.environ['GRADIO_ANALYTICS_ENABLED']='False'
    from src.lite_gradio import ApplicationConfiguration,ManagedApplication,admin_request
    from src.lite_runtime import ExpertConfiguration
    if args.admin:
        print(json.dumps(admin_request(args.runtime_root.parent/'admin.sock',args.admin,args.reason)));return
    with ExitStack() as stack:
        if args.deterministic_llm:
            from unittest.mock import patch
            from types import SimpleNamespace
            class Deterministic:
                def __init__(self,**kwargs):self.chat=SimpleNamespace(completions=self)
                def create(self,**kwargs):
                    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='**Synthetic local test answer.** Use the displayed repository sources.\n\n```cpp\n// deterministic test\n```'))])
            stack.enter_context(patch('src.grounded_answer_v1.OpenAI',Deterministic))
            stack.enter_context(patch.dict(os.environ,LLM_API_KEY='synthetic-test-only',LLM_MODEL='synthetic-local-test'))
        config=ApplicationConfiguration(args.runtime_root,args.feedback_root,args.bootstrap,not args.no_poll,
            args.polling_interval,ExpertConfiguration(bool(args.expert_collection),args.expert_collection,args.deterministic_llm),args.deterministic_llm)
        application=ManagedApplication(config)
        stack.callback(application.close)
        try:application.launch(port=args.port)
        except Exception as error:raise SystemExit('Managed application startup failed; inspect local configuration and verified package.') from None
        stop=threading.Event()
        for sig in (signal.SIGINT,signal.SIGTERM):signal.signal(sig,lambda *unused:stop.set())
        while not stop.wait(1):pass

if __name__=='__main__':main()
