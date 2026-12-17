"""Application-owned portable Ollama process and imported local GGUF model."""
import json
import os
import socket
import subprocess
import threading
import time
from pathlib import Path
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parent
class OllamaRuntime:
    def __init__(self):
        self.binary=ROOT/'tools/ollama/runtime/ollama.exe';self.model=ROOT/'tools/local-ai/model.gguf'
        self.process=None;self.log=None;self.base=None;self.lock=threading.RLock();self.error='';self.busy=False
    def installed(self):return self.binary.is_file() and self.model.is_file()
    def status(self):return {'installed':self.installed(),'running':bool(self.process and self.process.poll() is None),'busy':self.busy,'error':self.error,'model':'Qwen2.5 1.5B · local Ollama CPU'}
    def request(self,path,payload=None,timeout=120):
        request=Request(self.base+path,json.dumps(payload).encode() if payload is not None else None,{'Content-Type':'application/json'})
        with urlopen(request,timeout=timeout) as response:return json.load(response)
    def start(self):
        with self.lock:
            if self.process and self.process.poll() is None:return
            if not self.installed():raise ValueError('Run setup_ollama.py and setup_ai.py to install the local AI files')
            with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
            self.base='http://127.0.0.1:'+str(port)
            env=os.environ.copy();env.update(OLLAMA_HOST='127.0.0.1:'+str(port),OLLAMA_MODELS=str(ROOT/'tools/ollama/models'),OLLAMA_NO_CLOUD='1',OLLAMA_NUM_PARALLEL='1',OLLAMA_MAX_LOADED_MODELS='1',OLLAMA_CONTEXT_LENGTH='2048',OLLAMA_KEEP_ALIVE='30s',OLLAMA_ORIGINS='http://127.0.0.1:8765')
            (ROOT/'data').mkdir(exist_ok=True);self.log=(ROOT/'data/ollama.log').open('a',encoding='utf-8')
            self.process=subprocess.Popen([str(self.binary),'serve'],env=env,cwd=self.binary.parent,stdout=self.log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                for _ in range(100):
                    if self.process.poll() is not None:raise ValueError('Ollama stopped during startup. See data/ollama.log.')
                    try:self.request('/api/version',timeout=1);break
                    except OSError:time.sleep(.2)
                else:raise ValueError('Local AI server did not start')
                models=self.request('/api/tags')
                if not any(m['name'].split(':')[0]=='waypoint-local' for m in models.get('models',[])):
                    modelfile=ROOT/'tools/ollama/Modelfile';modelfile.write_text('FROM "'+self.model.as_posix()+'"\nPARAMETER num_ctx 4096\nPARAMETER num_thread 2\nPARAMETER temperature 0.2\n',encoding='utf-8')
                    result=subprocess.run([str(self.binary),'create','waypoint-local','-f',str(modelfile)],env=env,stdout=self.log,stderr=subprocess.STDOUT,timeout=180,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    if result.returncode:raise ValueError('Could not import the local model. See data/ollama.log.')
                self.error=''
            except Exception as exc:
                self.error=str(exc);self.stop();raise
    def complete(self,messages,json_mode=False,max_tokens=450):
        with self.lock:
            self.busy=True
            try:
                self.start();payload={'model':'waypoint-local','messages':messages,'stream':False,'keep_alive':'30s','options':{'num_predict':max_tokens,'num_thread':2,'num_ctx':2048,'num_batch':16,'use_mmap':True,'temperature':.15,'num_gpu':0}}
                if json_mode:payload['format']='json'
                result=self.request('/api/chat',payload,timeout=180)
                content=result['message']['content']
                if not isinstance(content,str) or not content.strip():raise ValueError('Local model returned an empty answer')
                self.error='';return content
            except Exception as exc:
                self.error=str(exc);raise ValueError('Local AI request failed: '+str(exc)) from exc
            finally:self.busy=False
    def stop(self):
        with self.lock:
            if self.process and self.process.poll() is None:
                try:self.request('/api/generate',{'model':'waypoint-local','keep_alive':0},timeout=5)
                except Exception:pass
                self.process.terminate()
                try:self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:self.process.kill();self.process.wait(timeout=5)
            self.process=None
            if self.log:self.log.close();self.log=None
