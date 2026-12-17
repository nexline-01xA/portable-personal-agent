"""On-demand, loopback-only local model. Outputs are proposals, never shell code."""
import json
import ctypes
import secrets
import os
import subprocess
import threading
import time
from pathlib import Path
from urllib.request import Request,urlopen
from ollama_runtime import OllamaRuntime
from tool_catalog import planner_instructions,parse_plan,check_intent

ROOT=Path(__file__).resolve().parent

def available_memory():
    if os.name!='nt':return None
    class MemoryStatus(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong),
                  ('physical',ctypes.c_ulonglong),('available_physical',ctypes.c_ulonglong),
                  ('page',ctypes.c_ulonglong),('available_page',ctypes.c_ulonglong),
                  ('virtual',ctypes.c_ulonglong),('available_virtual',ctypes.c_ulonglong),
                  ('extended',ctypes.c_ulonglong)]
    status=MemoryStatus();status.length=ctypes.sizeof(status)
    return min(status.available_page,status.available_physical) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None

class LocalBrain:
    def __init__(self):
        self.ollama=OllamaRuntime()
        self.process=None;self.lock=threading.RLock();self.token=secrets.token_urlsafe(32);self.error='';self.busy=False
        self.base='http://127.0.0.1:8767';self.model=ROOT/'tools/local-ai/model.gguf';self.log=None
    def installed(self):return self.ollama.installed() or self.model.is_file() and bool(list((ROOT/'tools/local-ai/runtime').glob('**/llama-server.exe')))
    def status(self):
        if self.ollama.installed():return self.ollama.status()
        return {'installed':self.installed(),'running':bool(self.process and self.process.poll() is None),'busy':self.busy,'error':self.error,'model':'Qwen2.5 1.5B · local CPU'}
    def start(self):
        if self.ollama.installed():return self.ollama.start()
        with self.lock:
            if self.process and self.process.poll() is None:return
            if not self.installed():raise ValueError('Local model is not installed yet. Run python setup_ai.py in apps/career-agent.')
            binary=next((ROOT/'tools/local-ai/runtime').glob('**/llama-server.exe'))
            (ROOT/'data').mkdir(exist_ok=True);self.log=(ROOT/'data/local-ai.log').open('a',encoding='utf-8')
            env=os.environ.copy();env['LLAMA_API_KEY']=self.token
            self.process=subprocess.Popen([str(binary),'-m',str(self.model),'--host','127.0.0.1','--port','8767','-c','4096','-t','2','-b','128','--parallel','1'],stdout=self.log,stderr=subprocess.STDOUT,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            deadline=time.monotonic()+45
            while time.monotonic()<deadline:
                if self.process.poll() is not None:
                    code=self.process.returncode
                    if code & 0xffffffff == 0xc0e90002:
                        raise ValueError('Windows Smart App Control blocked the local AI runtime. Computer commands and microphone transcription still work; local AI is unavailable on this PC.')
                    raise ValueError('Local model stopped during startup (exit '+str(code)+'). See data/local-ai.log.')
                try:
                    with urlopen(Request(self.base+'/health',headers={'Authorization':'Bearer '+self.token}),timeout=1) as r:
                        if r.status==200:return
                except OSError:pass
                time.sleep(.3)
            raise ValueError('Local model startup timed out; the computer may be low on memory.')
    def complete(self,messages,json_mode=False,max_tokens=450):
        if getattr(self,'connections',None) and self.connections.status()['ai']['configured']:
            return self.connections.complete(messages,json_mode,max_tokens)
        available=available_memory()
        if available is not None and available<1800*1024*1024:
            raise ValueError('Local AI has insufficient available memory. Close memory-heavy apps or connect a cloud provider.')
        if self.ollama.installed():return self.ollama.complete(messages,json_mode,max_tokens)
        with self.lock:
            self.busy=True
            try:
                self.start()
                payload={'messages':messages,'temperature':0.15,'max_tokens':max_tokens,'stream':False}
                if json_mode:payload['response_format']={'type':'json_object'}
                req=Request(self.base+'/v1/chat/completions',json.dumps(payload).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+self.token})
                with urlopen(req,timeout=120) as r:content=json.load(r)['choices'][0]['message']['content']
                self.error='';return content
            except Exception as exc:self.error=str(exc);raise ValueError('Local AI could not answer: '+str(exc)) from exc
            finally:self.busy=False
    def plan(self,message,apps,roots,history):
        # Keep the context within the local model's context window.
        names=[a['name'] for a in apps]
        words=set(message.casefold().split())
        relevant=[n for n in names if any(w in n.casefold() for w in words if len(w)>2)]
        context='Relevant installed apps '+json.dumps(relevant[:35])+'\nEnabled folders '+json.dumps(roots)
        messages=[{'role':'system','content':planner_instructions()+'\n'+context}]+history[-4:]+[{'role':'user','content':message}]
        raw=self.complete(messages,True,600)
        try:return check_intent(message,parse_plan(raw))
        except ValueError:
            # A single format repair stays within the model. No action has run.
            repair=messages+[{'role':'assistant','content':raw[:2000]},
                {'role':'user','content':'Return only the required JSON object. Ask for missing details if an action cannot be determined.'}]
            return check_intent(message,parse_plan(self.complete(repair,True,600)))
    def stop(self):
        self.ollama.stop()
        with self.lock:
            if self.process and self.process.poll() is None:
                self.process.terminate()
                try:self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:self.process.kill();self.process.wait(timeout=5)
            self.process=None
            if self.log:self.log.close();self.log=None

