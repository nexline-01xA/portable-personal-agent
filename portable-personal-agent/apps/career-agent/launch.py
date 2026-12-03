"""Idempotent desktop launcher; a second launch reopens the running assistant."""
import json
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT=Path(__file__).resolve().parent
URL='http://127.0.0.1:8765'
def running():
    try:
        with urllib.request.urlopen(URL+'/health',timeout=1) as response:return json.load(response).get('application')=='waypoint'
    except Exception:return False
def main():
    if not running():
        (ROOT/'data').mkdir(exist_ok=True)
        executable=Path(sys.executable)
        with (ROOT/'data/server.log').open('a',encoding='utf-8') as out,(ROOT/'data/server-error.log').open('a',encoding='utf-8') as err:
            subprocess.Popen([str(executable),str(ROOT/'server.py'),'--no-browser'],cwd=ROOT,stdout=out,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        for _ in range(100):
            if running():break
            time.sleep(.2)
        else:
            if os.name=='nt':
                import ctypes
                ctypes.windll.user32.MessageBoxW(None,'Waypoint could not start. See apps/career-agent/data/server-error.log.','Waypoint',16)
            return
    webbrowser.open(URL+'/#assistant')
if __name__=='__main__':main()
