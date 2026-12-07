"""Small user-owned durable state and bounded subprocess helpers."""
import contextlib
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile

class Blocked(ValueError):
    pass

def require(value, code):
    if not value:
        raise Blocked(code)

def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def read(path):
    return json.loads(Path(path).read_text())

def atomic(path, value):
    path=Path(path)
    fd,name=tempfile.mkstemp(prefix='.'+path.name, dir=path.parent)
    try:
        os.fchmod(fd,0o600)
        with os.fdopen(fd,'w') as f:
            json.dump(value,f,sort_keys=True,allow_nan=False)
            f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(name,path)
        d=os.open(path.parent,os.O_DIRECTORY)
        try: os.fsync(d)
        finally: os.close(d)
    finally:
        if os.path.exists(name): os.unlink(name)

@contextlib.contextmanager
def lock(root):
    root=Path(root).resolve();root.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (root/'update.lock').open('a') as f:
        try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise Blocked('UPDATE_ALREADY_RUNNING') from None
        yield root

def clean_env():
    return {'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','PYTHONHASHSEED':'0',
            'PYTHONDONTWRITEBYTECODE':'1','PYTHONNOUSERSITE':'1',
            'GRADIO_ANALYTICS_ENABLED':'False','HF_HUB_OFFLINE':'1',
            'HF_HUB_DISABLE_TELEMETRY':'1'}

def command(argv, *, env, timeout, cwd=None):
    # Raw process output may contain application/transport details; never echo it.
    try:
        result=subprocess.run(argv,env=env,capture_output=True,text=True,timeout=timeout,
                              stdin=subprocess.DEVNULL,cwd=cwd)
    except subprocess.TimeoutExpired: raise Blocked('CHILD_TIMEOUT') from None
    if result.returncode!=0:
        try: code=json.loads(result.stdout).get('reason','CHILD_VERIFICATION_FAILED')
        except (ValueError,TypeError):code='CHILD_VERIFICATION_FAILED'
        raise Blocked(code if isinstance(code,str) and re.fullmatch('[A-Z][A-Z0-9_]{0,99}',code) else 'CHILD_VERIFICATION_FAILED')
    require(len(result.stdout)<1024*1024,'CHILD_OUTPUT_LIMIT')
    try: return json.loads(result.stdout)
    except (ValueError,TypeError): raise Blocked('INVALID_CHILD_RECEIPT') from None
