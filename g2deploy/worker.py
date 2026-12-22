"""Owned unprivileged Gradio process and identity-only loopback health endpoint."""
import contextlib
import http.server
import io
import inspect
import json
import os
from pathlib import Path
import signal
import sys
import threading
import time
from .common import digest, read, require
from .application import bind
from . import expert, provenance
from .controller import gradio_access

def verify_pins(spec):
    if spec.get('application_source'):
        from .maintenance import verify_source
        verify_source(spec['application_source'], spec['app_checkout'])
    for name,pin in spec['app_pins'].items():
        require(digest(Path(spec['app_checkout'])/name)==pin,'APPLICATION_SOURCE_CHANGED')

def main():
    spec=read(sys.argv[2]);verify_pins(spec)
    verify=sys.argv[1]=='verify'
    if verify:
        # Defense in depth only: this is not OS isolation or a Python sandbox.
        def guard(event,args):
            if event in ('socket.connect','socket.getaddrinfo'):
                raise RuntimeError('NETWORK_DISABLED_DURING_LOADING')
        sys.addaudithook(guard)
    app,retriever,proof=bind(spec)
    if verify:
        with contextlib.redirect_stdout(io.StringIO()):app.close()
        print(json.dumps({'status':'LOADING_VERIFIED',**proof}));return
    require(sys.argv[1]=='serve','UNKNOWN_WORKER_MODE')
    class Health(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def do_GET(self):
            if self.path!='/identity' or self.headers.get('X-G2-Nonce')!=spec['nonce']:
                self.send_error(404);return
            try:
                callbacks=[inspect.unwrap(v.fn) for v in app.fns.values() if v.fn is not None and getattr(inspect.unwrap(v.fn),'__name__','')=='ask']
                require(callbacks and all(inspect.getclosurevars(f).nonlocals['assistant'].retriever is retriever for f in callbacks),'RUNNING_CALLBACK_CHANGED')
                require(digest(spec['corpus_path'])==spec['corpus_sha256'],'RUNNING_CORPUS_CHANGED')
                rows=[json.loads(line) for line in Path(spec['corpus_path']).read_bytes().splitlines() if line]
                require(retriever.records==rows and str(retriever.corpus_path)==spec['corpus_path'],
                        'RUNNING_RETRIEVER_CHANGED')
                hits=retriever.search(spec['queries'][0]['query'],top_k=5)
                probe=spec['queries'][0]
                require((probe['expected_chunk_id'] in [h.record['chunk_id'] for h in hits]) if 'expected_chunk_id' in probe else
                        any(h.record['source_path']==probe['expected_source_path'] for h in hits),'RUNNING_RETRIEVAL_MISMATCH')
                assistant=inspect.getclosurevars(callbacks[0]).nonlocals['assistant']
                verify_pins(spec)
                require(provenance.binding(assistant,spec)==proof['metadata'],'RUNNING_METADATA_CHANGED')
                require(expert.binding(assistant,spec)==proof['expert'],'RUNNING_EXPERT_CHANGED')
                value={'pid':os.getpid(),'nonce':spec['nonce'],'identity':spec['identity'],**proof,
                       'share_url':getattr(app,'share_url',None),
                       'access_authentication_enabled':bool(app.auth)}
                raw=json.dumps(value).encode();self.send_response(200)
                self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)))
                self.end_headers();self.wfile.write(raw)
            except Exception:self.send_error(503)
    server=http.server.ThreadingHTTPServer(('127.0.0.1',spec['health_port']),Health)
    server.daemon_threads=True
    stopped=threading.Event()
    def terminate(*_):stopped.set()
    signal.signal(signal.SIGTERM,terminate);signal.signal(signal.SIGINT,terminate)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            app.launch(server_name=spec['bind'],server_port=spec['port'],
                       **gradio_access(spec),
                       inbrowser=False,prevent_thread_lock=True,quiet=True)
        while not stopped.wait(.2):pass
    finally:
        server.shutdown();server.server_close()
        with contextlib.redirect_stdout(io.StringIO()):app.close()

if __name__=='__main__':
    try:main()
    except Exception as error:
        from .common import Blocked
        reason=str(error) if isinstance(error,Blocked) else 'APPLICATION_WORKER_FAILED'
        print(json.dumps({'status':'BLOCKED','reason':reason}));sys.exit(1)
