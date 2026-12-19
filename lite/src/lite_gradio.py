"""Process-owned Lite Gradio lifecycle; no worker or credentials at import time."""
from contextlib import contextmanager
from dataclasses import dataclass,field
from pathlib import Path
from threading import Condition,RLock,Thread
import copy,json,os,socket,socketserver,struct,time
from uuid import uuid4
from .lite_git import require
from .lite_runtime import ExpertConfiguration
from .lite_update_manager import CorpusUpdateManager,ReleaseConsumer,readonly_transport
from .lite_runtime_storage import no_links
from .user_testing_logging_v1 import (append_successful_interaction,mark_interaction_helpful,
    save_needs_review_feedback,save_suggested_correction,FeedbackPersistenceError)


@dataclass(frozen=True)
class ApplicationConfiguration:
    runtime_root: Path
    feedback_root: Path
    bootstrap: Path|None=None
    polling: bool=True
    interval: float=900
    expert: ExpertConfiguration=ExpertConfiguration()
    synthetic: bool=False


@dataclass
class BrowserSession:
    lock: object=field(default_factory=RLock)
    history: list=field(default_factory=list)
    logging: dict|None=None
    answers: dict=field(default_factory=dict)


class RequestAssistant:
    """UI positional-call adapter; answering and prompt algorithms stay inherited."""
    def __init__(self,generation):
        self.generation=generation;self.retriever=generation.retrieval
        self.expert_skill=generation.answering.expert_skill
    def answer(self,query,top_k=5,**kwargs):
        require(int(top_k)==5,'Managed application Top-K must be 5')
        result=self.generation.answer(query,top_k=5,**kwargs)
        if result.get('error'):result['error']='Answer generation was unsuccessful. Please retry or contact the local administrator.'
        return result


class ManagedApplication:
    def __init__(self,configuration,*,consumer=None):
        started=time.perf_counter();self.config=configuration
        require(configuration.interval>=1,'Invalid polling interval')
        self.feedback_root=no_links(configuration.feedback_root)
        project=Path(__file__).resolve().parents[1]
        require(self.feedback_root.is_relative_to(project/'state/lite7') or
                self.feedback_root.is_relative_to(project/'state/lite-local-feedback') or
                (self.feedback_root != project/'state/lite10' and
                 self.feedback_root.is_relative_to(project/'state/lite10')),
                'Feedback requires dedicated local application storage')
        require(not self.feedback_root.is_relative_to(Path(configuration.runtime_root)) and
                not Path(configuration.runtime_root).is_relative_to(self.feedback_root),'Feedback/runtime overlap')
        self.feedback_root.mkdir(parents=True,exist_ok=True,mode=0o700)
        self._condition=Condition();self._closing=False;self._closed=False;self._requests=0
        self._sessions={};self._sessions_lock=RLock();self.blocks=None;self.admin=None
        self.manager=CorpusUpdateManager(configuration.runtime_root,
            consumer or ReleaseConsumer(readonly_transport()),expert=configuration.expert,polling_interval=configuration.interval)
        try:
            if self.manager.provider.metadata() is None:
                if configuration.bootstrap is not None:
                    # Explicit first-deployment initialization composes the accepted
                    # register/build/atomic activation interfaces, only while empty.
                    with self.manager._update,self.manager.storage.stage() as stage:
                        version=self.manager.storage.register(configuration.bootstrap,stage)
                        generation=self.manager._build(version)
                        self.manager._activate(generation,self.manager._epoch(),reason='EXPLICIT_LOCAL_BOOTSTRAP')
                else:
                    result=self.manager.check_once()
                    require(result['outcome']=='UPDATED','No verified runtime available for startup')
            require(self.manager.provider.metadata() is not None,'No valid runtime')
        except BaseException:
            self.manager.close();raise
        self.startup_seconds=time.perf_counter()-started

    def session(self,request):
        identity=getattr(request,'session_hash',None)
        require(isinstance(identity,str) and 0<len(identity)<=256,'Browser session required')
        with self._sessions_lock:return self._sessions.setdefault(identity,BrowserSession())

    @contextmanager
    def request(self,request):
        session=self.session(request)
        with self._condition:
            require(not self._closing,'Application stopping');self._requests+=1
        try:
            with session.lock,self.manager.provider.acquire() as generation:
                yield session,generation
        finally:
            with self._condition:self._requests-=1;self._condition.notify_all()

    def log_answer(self,session,generation,result,*,tester_id,question):
        answer_id=uuid4().hex;metadata=generation.feedback_metadata()
        metadata['expert_applicability']=copy.deepcopy(result.get('expert_skill'))
        state,path,interaction=append_successful_interaction(session_state=session.logging,
            tester_id=tester_id,query=question,raw_answer=result['answer'],sources=result['sources'],
            model=result.get('model'),base_url=result.get('base_url'),top_k=5,
            corpus_revisions=metadata['upstreams'],demonstration=self.config.synthetic,
            user_testing_root=self.feedback_root/'ordinary',demo_testing_root=self.feedback_root/'synthetic',
            answer_metadata={'answer_id':answer_id,'corpus_generation':metadata})
        session.logging=state;session.answers[answer_id]=(path,interaction['interaction_id'])
        return state,path,interaction,answer_id

    def feedback_choices(self,session):
        return [(f'Answer {i}',identity) for i,identity in enumerate(session.answers,1)]

    def feedback(self,request,answer_id,kind,**values):
        session=self.session(request)
        with session.lock:
            if not isinstance(answer_id,str) or answer_id not in session.answers:
                raise FeedbackPersistenceError('Select an answer from this browser session.')
            path,interaction_id=session.answers[answer_id]
            args=dict(session_file=path,interaction_id=interaction_id,user_testing_root=self.feedback_root)
            if kind=='helpful':return mark_interaction_helpful(**args)
            if kind=='review':return save_needs_review_feedback(**args,category=values.get('category',''),comment=values.get('comment',''))
            if kind=='correction':return save_suggested_correction(**args,correction=values.get('correction',''))
            raise FeedbackPersistenceError('Unsupported feedback operation.')

    def public_status(self):
        status=self.manager.status();active=status['active']
        if not active:return 'Corpus unavailable'
        last=status['last_update'] or {};remote=status['latest_discovered'] or {}
        return ('**Active corpus:** `'+active['native_version_id']+'` | '+str(active['record_count'])+' records | '+
            ('HOLD' if (status['hold'] or {}).get('enabled') else 'AUTO')+'\n\n'+
            ' | '.join(k+': `'+v[:12]+'`' for k,v in active['upstreams'].items())+'\n\n'+
            '**Producer:** '+active['quality_decision']+' | **Previous available:** '+str(status['previous'] is not None)+
            ' | **Last result:** '+str(last.get('outcome','LOCAL_RECOVERY'))+' | **Last operation:** '+str(last.get('timestamp','not recorded'))+
            '\n\n**Latest discovered (not necessarily active):** `'+str(remote.get('native_version_id','not checked'))+'`')

    def launch(self,*,port=7861,host='127.0.0.1',admin=True):
        require(host in ('127.0.0.1','localhost'),'Local Lite launcher binds localhost only')
        require(self.blocks is None and not self._closing,'Application already launched or closing')
        from apps.gradio_app_v1 import build_app
        try:
            self.blocks=build_app(managed=self)
            self.blocks.queue(default_concurrency_limit=4)
            result=self.blocks.launch(server_name=host,server_port=port,share=False,prevent_thread_lock=True,
                show_error=False,quiet=True,blocked_paths=[str(self.feedback_root),str(self.manager.storage.root)],
                enable_monitoring=False)
            if admin:self.admin=LocalAdmin(self,self.manager.storage.root.parent/'admin.sock')
            if self.config.polling:self.manager.start()
            return result
        except BaseException:
            self.close();raise

    def close(self,timeout=150):
        if self._closed:return
        deadline=time.monotonic()+timeout
        with self._condition:self._closing=True
        require(self.manager.stop(timeout=min(timeout,5)),'Updater still stopping; retry shutdown')
        with self._condition:
            while self._requests:
                remaining=deadline-time.monotonic()
                if remaining<=0:raise TimeoutError('Requests still draining; storage ownership retained')
                self._condition.wait(min(remaining,0.2))
        if self.admin:self.admin.close();self.admin=None
        if self.blocks:self.blocks.close();self.blocks=None
        self.manager.close();self._closed=True
        self._sessions.clear()


class LocalAdmin:
    """POSIX filesystem permission + peer UID; no Gradio admin routes."""
    def __init__(self,application,path):
        self.path=no_links(path);require(not self.path.exists(),'Admin socket already exists')
        require(len(os.fsencode(self.path))<104,'Admin socket path too long')
        app=application
        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                try:
                    _,uid,_=struct.unpack('3i',self.request.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                    require(uid==os.getuid(),'Wrong administrator UID')
                    value=json.loads(self.rfile.readline(4097));require(isinstance(value,dict) and set(value)<= {'operation','reason'},'Invalid admin request')
                    operation=value.get('operation');manager=app.manager
                    if operation=='status':result=manager.status()
                    elif operation=='check':result=manager.check_once()
                    elif operation=='rollback':result=manager.rollback(reason=value.get('reason',''))
                    elif operation=='resume':result=manager.resume(reason=value.get('reason',''))
                    else:raise ValueError('Invalid admin operation')
                    response={'ok':True,'result':result}
                except Exception:response={'ok':False,'error':'Administrative operation rejected; active runtime retained.'}
                self.wfile.write(json.dumps(response).encode()+b'\n')
        self.server=socketserver.UnixStreamServer(str(self.path),Handler,bind_and_activate=False)
        try:
            self.server.server_bind();os.chmod(self.path,0o600);self.server.server_activate()
            self.thread=Thread(target=self.server.serve_forever,name='lite-local-admin',daemon=True);self.thread.start()
        except BaseException:self.server.server_close();self.path.unlink(missing_ok=True);raise
    def close(self):
        self.server.shutdown();self.server.server_close();self.thread.join(5);self.path.unlink(missing_ok=True)


def admin_request(path,operation,reason=''):
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as connection:
        connection.settimeout(150);connection.connect(str(path))
        connection.sendall(json.dumps({'operation':operation,'reason':reason}).encode()+b'\n')
        with connection.makefile('rb') as stream:return json.loads(stream.readline(65537))
