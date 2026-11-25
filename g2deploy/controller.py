"""Controlled restart with downtime. Not a blue/green DeploymentDriver."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import time
import urllib.request
from .application import corpus_env
from . import expert
from .common import Blocked,require,digest,read,atomic,clean_env,command,lock

APP_FILES=('apps/gradio_app_v1.py','src/grounded_answer_v1.py','src/retrieval_v1.py',
           'src/expert_grounded_skill.py','src/user_testing_origin.py','src/user_testing_logging_v1.py')
PACKAGE=Path(__file__).resolve().parent.parent
CREDENTIAL_NAMES=('LLM_API_KEY','OPENAI_API_KEY')

def startup_env(spec):
    env=loading_env(spec)
    env.update(spec['startup_environment'])
    env.update(expert.environment(spec))
    for name in spec['credential_environment_names']:
        require(name in CREDENTIAL_NAMES and bool(os.environ.get(name)),'STARTUP_CREDENTIAL_UNAVAILABLE')
        env[name]=os.environ[name]
    return env

def runtime_env():
    env=clean_env();env['PYTHONPATH']=str(PACKAGE)
    return env

def loading_env(spec):
    env=runtime_env()
    if spec.get('runtime_directory'):
        root=Path(spec['runtime_directory']).resolve()
        for name,relative in (('TMPDIR','tmp'),('GRADIO_TEMP_DIR','gradio'),
                              ('XDG_CACHE_HOME','cache'),('HF_HOME','cache/huggingface')):
            path=root/relative;path.mkdir(mode=0o700,parents=True,exist_ok=True)
            env[name]=str(path)
    return env

def spec_for(config,corpus,sha,count,queries,identity,selection=None):
    project=Path(config['app_checkout']).resolve();corpus_env(project)
    require(config.get('bind','127.0.0.1') in ('127.0.0.1','0.0.0.0'),'UNSUPPORTED_BIND_ADDRESS')
    require(all(type(config[k]) is int and 1024<=config[k]<=65535 for k in ('port','health_port'))
            and config['port']!=config['health_port'],'INVALID_PORTS')
    return {'app_checkout':str(project),'app_python':config['app_python'],
            'app_pins':{name:digest(project/name) for name in APP_FILES},
            'runtime_directory':str(Path(config['state_root']).resolve()/'application-runtime'),
            'startup_environment':{name:os.environ[name] for name in ('LLM_BASE_URL','LLM_MODEL') if name in os.environ},
            'credential_environment_names':[name for name in CREDENTIAL_NAMES if name in os.environ],
            'corpus_path':str(Path(corpus).resolve()),'corpus_sha256':sha,'record_count':count,
            'expert':expert.prepare(config,sha,selection),
            'queries':queries,'identity':identity,'bind':config.get('bind','127.0.0.1'),
            'port':config['port'],'health_port':config['health_port']}

def verify(spec,root):
    from .worker import verify_pins
    verify_pins(spec)
    p=Path(root)/('loading-'+secrets.token_hex(8)+'.json');atomic(p,spec)
    try:
        result=command([spec['app_python'],'-s','-B','-m','g2deploy.worker','verify',str(p)],
                       env=loading_env(spec),timeout=180)
        require(result['status']=='LOADING_VERIFIED' and result['corpus_sha256']==spec['corpus_sha256']
                and result['records']==spec['record_count'] and result['complete_records_equal'] is True,
                'INVALID_LOADING_PROOF')
        return result
    finally:p.unlink(missing_ok=True)

def process_birth(pid):
    try:
        raw=Path('/proc/'+str(pid)+'/stat').read_text().rsplit(')',1)[1].split()
        if raw[0]=='Z':return None
        return raw[19]  # Field22 starttime, after fields1/2.
    except (FileNotFoundError,ProcessLookupError):return None

class RestartController:
    def __init__(self,root):
        self.root=Path(root).resolve();self.state=self.root/'service-state.json';self.children={}
    def load(self):
        require(self.state.exists(),'NO_OWNED_PREVIOUS_INSTANCE')
        state=read(self.state);require(state['phase']=='VERIFIED','RECONCILIATION_REQUIRED')
        return state
    def owned(self,handle):
        if process_birth(handle['pid'])!=handle['birth']:return False
        try:
            argv=Path('/proc/'+str(handle['pid'])+'/cmdline').read_bytes().split(b'\0')
            return b'g2deploy.worker' in argv and os.fsencode(handle['spec_file']) in argv
        except FileNotFoundError:return False
    def health(self,handle):
        require(self.owned(handle),'OWNED_PROCESS_NOT_RUNNING')
        spec=read(handle['spec_file'])
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req=urllib.request.Request('http://127.0.0.1:'+str(spec['health_port'])+'/identity',
                                   headers={'X-G2-Nonce':spec['nonce']})
        with opener.open(req,timeout=5) as response:proof=json.loads(response.read(1024*1024))
        require(proof['pid']==handle['pid'] and proof['nonce']==spec['nonce']
                and proof['identity']==spec['identity'] and proof['corpus_sha256']==spec['corpus_sha256']
                and proof['corpus_path']==spec['corpus_path'] and proof['complete_records_equal'] is True
                and proof.get('expert',{}).get('configuration_fingerprint')==spec.get('expert',{}).get('fingerprint'),
                'RUNNING_IDENTITY_MISMATCH')
        with opener.open('http://127.0.0.1:'+str(spec['port'])+'/config',timeout=5) as response:
            config=json.loads(response.read(4*1024*1024))
        require(isinstance(config.get('dependencies'),list) and config.get('app_id')==proof['app_id'],'GRADIO_HEALTH_FAILED')
        return proof
    def start(self,spec):
        from .worker import verify_pins
        verify_pins(spec)
        # Do not terminate any unrelated listener, or bind a second service to its port.
        for address,port in ((spec['bind'],spec['port']),('127.0.0.1',spec['health_port'])):
            with socket.socket() as s:
                s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                try:s.bind((address,port))
                except OSError:raise Blocked('APPLICATION_PORT_UNAVAILABLE') from None
        spec={**spec,'nonce':secrets.token_hex(32)}
        path=self.root/('launch-'+secrets.token_hex(8)+'.json');atomic(path,spec)
        env=startup_env(spec)
        # Secret values are inherited only by the app process, never serialized.
        child=subprocess.Popen([spec['app_python'],'-s','-B','-m','g2deploy.worker','serve',str(path)],
                               env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL,start_new_session=True)
        self.children[child.pid]=child
        birth=process_birth(child.pid)
        handle={'pid':child.pid,'birth':birth,'spec_file':str(path)}
        atomic(path.with_suffix('.process.json'),handle)
        deadline=time.monotonic()+60
        while time.monotonic()<deadline:
            if child.poll() is not None:
                self.children.pop(child.pid,None)
                raise Blocked('REPLACEMENT_EXITED')
            try:self.health(handle);return handle
            except Exception:time.sleep(.2)
        self.stop(handle);raise Blocked('STARTUP_HEALTH_TIMEOUT')
    def stop(self,handle):
        if process_birth(handle['pid']) is None:
            child=self.children.pop(handle['pid'],None)
            if child is not None:child.wait(timeout=1)
            return
        require(self.owned(handle),'REFUSE_UNOWNED_PROCESS_STOP')
        # pidfd avoids signalling a recycled PID. Linux capability, no sudo required.
        fd=os.pidfd_open(handle['pid'])
        try:
            require(self.owned(handle),'PROCESS_IDENTITY_CHANGED')
            signal.pidfd_send_signal(fd,signal.SIGTERM)
            end=time.monotonic()+8
            while process_birth(handle['pid']) is not None and time.monotonic()<end:time.sleep(.1)
            if process_birth(handle['pid']) is not None:
                signal.pidfd_send_signal(fd,signal.SIGKILL)
                end=time.monotonic()+5
                while process_birth(handle['pid']) is not None and time.monotonic()<end:time.sleep(.1)
            require(process_birth(handle['pid']) is None,'OWNED_STOP_FAILED')
            child=self.children.pop(handle['pid'],None)
            if child is not None:child.wait(timeout=1)
            try:os.waitpid(handle['pid'],os.WNOHANG)
            except ChildProcessError:pass
        finally:os.close(fd)
    def initialize(self,spec):
        # Explicit first app-owned launch, not adoption of an arbitrary existing server.
        require(hasattr(os,'pidfd_open') and hasattr(signal,'pidfd_send_signal'),'LINUX_PIDFD_REQUIRED')
        require(not self.state.exists(),'ALREADY_INITIALIZED')
        startup_env(spec)
        verify(spec,self.root);handle=self.start(spec)
        atomic(self.state,{'phase':'VERIFIED','active':handle,'previous':None})
        return {'status':'INITIAL_APPLICATION_STARTED','identity':spec['identity']}
    def activate(self,spec):
        require(hasattr(os,'pidfd_open') and hasattr(signal,'pidfd_send_signal'),'LINUX_PIDFD_REQUIRED')
        state=self.load();old=state['active'];old_spec=read(old['spec_file'])
        self.health(old)
        if old_spec['corpus_sha256']==spec['corpus_sha256'] and expert.same_configuration(old_spec,spec):
            return {'status':'NO_CHANGE','identity':old_spec['identity'],'restart':False}
        # Both new and rollback startup configurations must work before stopping the service.
        startup_env(spec);startup_env(old_spec)
        verify(spec,self.root);verify(old_spec,self.root)
        atomic(self.state,{**state,'phase':'RESTARTING','requested':spec})
        self.stop(old)
        new=None
        try:
            new=self.start(spec);self.health(new)
            atomic(self.state,{'phase':'VERIFIED','active':new,'previous':old_spec})
            return {'status':'ACTIVATED_VERIFIED','identity':spec['identity'],'restart':True}
        except Exception as activation_error:
            if new is not None:self.stop(new)
            try:
                restored=self.start(old_spec);self.health(restored)
                atomic(self.state,{'phase':'VERIFIED','active':restored,'previous':state.get('previous')})
                return {'status':'ACTIVATION_FAILED_ROLLBACK_VERIFIED','identity':old_spec['identity']}
            except Exception as rollback_error:
                code=lambda error: str(error) if isinstance(error,Blocked) else type(error).__name__
                atomic(self.state,{**state,'phase':'STATE_UNCERTAIN','requested':spec,
                                   'activation_error':code(activation_error),'rollback_error':code(rollback_error)})
                raise Blocked('ROLLBACK_NOT_VERIFIED') from None

    def rollback(self):
        state=self.load()
        require(state.get('previous') is not None,'NO_VERIFIED_PREVIOUS_VERSION')
        result=self.activate(state['previous'])
        return {**result,'operation':'EXPLICIT_PREVIOUS_VERSION_ROLLBACK'}
