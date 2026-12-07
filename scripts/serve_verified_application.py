#!/usr/bin/env python3
"""Foreground supervision of an already initialized Controller specification.

No selection, model request, remote write or policy renewal occurs here.
Run under the host's approved service manager; updates use the existing CLI.
"""
import argparse
import json
from pathlib import Path
import signal
import sys
import threading
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g2deploy import cli, controller
from g2deploy.common import Blocked, read, lock

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True)
    args=parser.parse_args()
    settings=read(args.config);settings['_config_path']=str(args.config.resolve())
    stopped=threading.Event()
    for sig in (signal.SIGTERM,signal.SIGINT):
        signal.signal(sig,lambda *unused:stopped.set())
    try:
        while not stopped.is_set():
            try:cli.execute(settings,'recover')
            except Blocked as error:
                if str(error)!='UPDATE_ALREADY_RUNNING':raise
            stopped.wait(5)
    finally:
        # Never kill a foreign process or erase saved recovery/rollback state.
        with lock(Path(settings['state_root'])):
            control=controller.RestartController(settings['state_root'])
            state=control.load()
            if control.owned(state['active']):control.stop(state['active'])

if __name__=='__main__':
    try:main()
    except Exception as error:
        code=str(error) if isinstance(error,Blocked) else 'SUPERVISOR_FAILED'
        print(json.dumps({'status':'BLOCKED','reason':code}));sys.exit(1)
