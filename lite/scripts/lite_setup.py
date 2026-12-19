#!/usr/bin/env python3
"""Provision the accepted construction runtime in a fresh Lite checkout only."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import venv

P=Path(__file__).resolve().parents[1]
CHUNKER='fb70922076c773d1865176329a03f67ff893fd90'

def main():
    if sys.version.split()[0]!='3.12.3':raise ValueError('Python 3.12.3 required')
    (P/'state/tmp').mkdir(parents=True,exist_ok=True)
    env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME','GITHUB_TOKEN','GH_TOKEN')}
    env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='0',TMPDIR=str(P/'state/tmp'),PIP_CACHE_DIR=str(P/'.cache/pip'))
    runtime=P/'.venv';venv.EnvBuilder(with_pip=True,symlinks=False).create(runtime)
    python=runtime/'bin/python'
    subprocess.run([str(python),'-m','pip','install','-r',str(P/'configs/lite_construction_requirements.txt')],check=True,env=env)
    source=P/'tools/treesitter-chunker';source.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run(['git','clone','--filter=blob:none','--no-checkout','https://github.com/ViperJuice/treesitter-chunker.git',str(source)],check=True,env=env)
    subprocess.run(['git','-C',str(source),'sparse-checkout','set','--no-cone','/*','!/.pubenv/','!/.toxenv/','!/.pypirc'],check=True,env=env)
    subprocess.run(['git','-C',str(source),'checkout','--detach',CHUNKER],check=True,env=env)
    build=P/'state/chunker-build';build.mkdir()
    for name in ('pyproject.toml','README.md','LICENSE','MANIFEST.in','chunker','cli'):
        path=source/name
        if path.is_dir():shutil.copytree(path,build/name)
        elif path.is_file():shutil.copy2(path,build/name)
    subprocess.run([str(python),'-m','pip','install','--no-deps','--no-build-isolation',str(build)],check=True,env=env)
    subprocess.run([str(python),'-m','pip','check'],check=True,env=env)
    subprocess.run([str(python),'-B','-c','from src.incremental_corpus import current_contract; from src.corpus_snapshot import digest; from pathlib import Path; assert digest(current_contract(Path.cwd())) == "7f66fe80e92d7263d5147d4fea551855184af75829f5b62993eb162acceb0cd8"'],cwd=P,env=env,check=True)

if __name__=='__main__':main()
