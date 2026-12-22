"""Controlled restart with downtime. Not a blue/green DeploymentDriver."""
import hashlib
import http.cookiejar
import stat
import urllib.parse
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
from . import expert, provenance
from .common import Blocked,require,digest,read,atomic,clean_env,command,lock

APP_FILES=('apps/gradio_app_v1.py','src/grounded_answer_v1.py','src/retrieval_v1.py',
           'src/expert_grounded_skill.py','src/user_testing_origin.py','src/user_testing_logging_v1.py',
           'src/corpus_metadata.py','scripts/submit_user_testing_session.py')
PACKAGE=Path(__file__).resolve().parent.parent
CREDENTIAL_NAMES=('LLM_API_KEY','OPENAI_API_KEY')

def gradio_access(spec):
    """Native Gradio access settings; password bytes never enter launch specs."""
    access=spec.get('gradio_access') or {}
    require(isinstance(access,dict),'INVALID_GRADIO_ACCESS_SETTINGS')
    share=access.get('share',False)
    require(type(share) is bool,'INVALID_GRADIO_SHARE_SETTING')
    filename=access.get('auth_file')
    if not filename:
        require(not share,'SHARE_REQUIRES_ACCESS_AUTHENTICATION')
        return {'share':False,'auth':None}
    path=Path(filename)
    require(path.is_absolute() and not path.is_symlink(),'INVALID_ACCESS_CREDENTIAL_PATH')
    info=path.stat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid==os.getuid()
            and info.st_mode & 0o077==0,'ACCESS_CREDENTIAL_FILE_NOT_PRIVATE')
    users=read(path)
    require(isinstance(users,list) and bool(users)
            and all(isinstance(pair,list) and len(pair)==2
                    and all(isinstance(value,str) and bool(value) for value in pair)
                    and pair[0]==pair[0].strip() for pair in users),
            'INVALID_ACCESS_CREDENTIAL_FILE')
    return {'share':share,'auth':[tuple(pair) for pair in users]}

def startup_env(spec):
    gradio_access(spec)  # Validate access credentials before any old-worker stop.
    env=loading_env(spec)
    env.update(spec['startup_environment'])
    env.update(expert.environment(spec))
    env.update(provenance.environment(spec))
    for name in spec['credential_environment_names']:
        require(name in CREDENTIAL_NAMES and bool(os.environ.get(name)),'STARTUP_CREDENTIAL_UNAVAILABLE')
        env[name]=os.environ[name]
    return env

def runtime_env():
    env=clean_env();env['PYTHONPATH']=str(PACKAGE)
    return env

def loading_env(spec):
    env=runtime_env();env['PYTHONPATH']=spec.get('app_checkout',str(PACKAGE))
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
    # Reuse the Expert snapshot's existing corpus/upstreams input without
    # attributing any Strict Parent/Registry authority to a Lite Release.
    expert_selection=({'parent':selection['native']} if selection is not None
                      and selection.get('status')=='LITE_RELEASE_VERIFIED' else selection)
    return {'worker_protocol':1,'app_checkout':str(project),'app_python':config['app_python'],
            'app_pins':{name:digest(project/name) for name in APP_FILES},
            'runtime_directory':str(Path(config['state_root']).resolve()/'application-runtime'),
            'gradio_access':config.get('gradio_access'),
            'startup_environment':{name:os.environ[name] for name in ('LLM_BASE_URL','LLM_MODEL','SPHINX_SUBMISSION_CHECKOUT','SPHINX_FEEDBACK_ROOT') if name in os.environ},
            'credential_environment_names':[name for name in CREDENTIAL_NAMES if name in os.environ],
            'corpus_path':str(Path(corpus).resolve()),'corpus_sha256':sha,'record_count':count,
            'expert':expert.prepare(config,sha,expert_selection),
            'corpus_metadata':provenance.prepare(config,sha,selection),
            'queries':queries,'identity':identity,'bind':config.get('bind','127.0.0.1'),
            'port':config['port'],'health_port':config['health_port']}

def verify(spec,root):
    from .worker import verify_pins
    verify_pins(spec)
    p=Path(root)/('loading-'+secrets.token_hex(8)+'.json');atomic(p,spec)
    try:
        result=command([spec['app_python'],'-s','-B','-m','g2deploy.worker','verify',str(p)],
                       env=loading_env(spec),timeout=180,cwd=spec['app_checkout'])
        require(result['status']=='LOADING_VERIFIED' and result['corpus_sha256']==spec['corpus_sha256']
                and result['records']==spec['record_count'] and result['complete_records_equal'] is True,
                'INVALID_LOADING_PROOF')
        return result
    finally:p.unlink(missing_ok=True)

def same_application(left, right):
    # Legacy six-file specs remain comparable; maintenance upgrades the old
    # identity from an independently approved full binding before activation.
    def key(spec, peer):
        source=spec.get('application_source')
        if source is None and peer.get('application_source'):
            expected=peer['application_source']
            try:
                from .maintenance import verify_source
                verify_source(expected,spec['app_checkout'])
                require(all(expected['files'].get(n,{}).get('sha256')==pin
                            for n,pin in spec['app_pins'].items()),'APPLICATION_SOURCE_CHANGED')
                source=expected
            except (Blocked,OSError,KeyError,TypeError):
                pass
        return ((source['identity'] if source else spec['app_pins']),
                spec['app_python'],spec['bind'],spec['port'],spec['health_port'],
                spec.get('gradio_access'),spec['startup_environment'],spec['credential_environment_names'])
    return key(left,right)==key(right,left)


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
        from .worker import verify_pins
        verify_pins(spec)
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req=urllib.request.Request('http://127.0.0.1:'+str(spec['health_port'])+'/identity',
                                   headers={'X-G2-Nonce':spec['nonce']})
        with opener.open(req,timeout=5) as response:proof=json.loads(response.read(1024*1024))
        require(proof['pid']==handle['pid'] and proof['nonce']==spec['nonce']
                and proof['identity']==spec['identity'] and proof['corpus_sha256']==spec['corpus_sha256']
                and proof['corpus_path']==spec['corpus_path'] and proof['complete_records_equal'] is True
                and proof.get('expert',{}).get('configuration_fingerprint')==spec.get('expert',{}).get('fingerprint')
                and (spec.get('worker_protocol',0)==0 or
                     proof.get('application_identity')==spec.get('application_source',{}).get('identity')),
                'RUNNING_IDENTITY_MISMATCH')
        access=gradio_access(spec)
        web='http://127.0.0.1:'+str(spec['port'])
        if access['auth']:
            # Gradio's native cookie login, strictly over the local loopback.
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),
                       urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            username,password=access['auth'][0]
            data=urllib.parse.urlencode({'username':username,'password':password}).encode()
            login=urllib.request.Request(web+'/login',data=data,
                       headers={'Content-Type':'application/x-www-form-urlencoded'})
            with opener.open(login,timeout=5) as response:
                require(json.loads(response.read(65536)).get('success') is True,
                        'GRADIO_HEALTH_AUTHENTICATION_FAILED')
        with opener.open(web+'/config',timeout=5) as response:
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
                               stderr=subprocess.DEVNULL,start_new_session=True,cwd=spec['app_checkout'])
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
    def recover(self):
        """Restore only the saved verified specification, never discover a corpus.

        The CLI holds the same transaction lock used by activation/rollback.
        Interrupted transactions remain explicit reconciliation cases.
        """
        state=self.load();handle=state['active']
        path=Path(handle['spec_file'])
        require(path.is_file() and not path.is_symlink()
                and path.resolve().is_relative_to(self.root),'UNSAFE_SAVED_SPEC')
        spec=read(path)
        if self.owned(handle):
            self.health(handle)
            return {'status':'RUNNING_VERIFIED','recovered':False}
        birth=process_birth(handle['pid'])
        require(birth is None or birth!=handle['birth'],'REFUSE_UNOWNED_RECOVERY')
        # A recycled PID is never signalled. start() also rejects occupied ports.
        verify(spec,self.root);startup_env(spec)
        restored=None
        try:
            restored=self.start(spec);self.health(restored)
            atomic(self.state,{**state,'active':restored})
        except BaseException:
            if restored is not None and self.owned(restored):self.stop(restored)
            raise
        return {'status':'SAVED_APPLICATION_RECOVERED','recovered':True,'identity':spec['identity']}
    def activate(self,spec, *, source_previous=None, before_stop=None):
        require(hasattr(os,'pidfd_open') and hasattr(signal,'pidfd_send_signal'),'LINUX_PIDFD_REQUIRED')
        state=self.load();old=state['active'];old_spec=read(old['spec_file'])
        self.health(old)
        if source_previous is not None:
            old_spec={**old_spec,'application_source':source_previous}
        from .worker import verify_pins
        verify_pins(spec)  # NO_CHANGE cannot bypass new candidate byte verification.
        if (old_spec['corpus_sha256']==spec['corpus_sha256'] and old_spec['identity']==spec['identity']
                and old_spec.get('corpus_metadata')==spec.get('corpus_metadata')
                and expert.same_configuration(old_spec,spec) and same_application(old_spec,spec)):
            return {'status':'NO_CHANGE','identity':old_spec['identity'],'restart':False}
        # Both new and rollback startup configurations must work before stopping the service.
        startup_env(spec);startup_env(old_spec)
        verify(spec,self.root);verify(old_spec,self.root)
        if before_stop is not None:before_stop()
        atomic(self.state,{**state,'phase':'RESTARTING','requested':spec})
        new=None
        try:
            self.stop(old)
            new=self.start(spec);self.health(new)
            atomic(self.state,{'phase':'VERIFIED','active':new,'previous':old_spec})
            return {'status':'ACTIVATED_VERIFIED','identity':spec['identity'],'restart':True}
        except Exception as activation_error:
            try:
                if new is not None:self.stop(new)
                if self.owned(old):
                    self.health(old);restored=old
                else:
                    require(process_birth(old['pid']) is None,'REFUSE_UNOWNED_RECOVERY')
                    restored=self.start(old_spec);self.health(restored)
                atomic(self.state,{'phase':'VERIFIED','active':restored,'previous':state.get('previous')})
                return {'status':'ACTIVATION_FAILED_ROLLBACK_VERIFIED','identity':old_spec['identity'],
                        'activation_error':str(activation_error) if isinstance(activation_error,Blocked) else type(activation_error).__name__}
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
