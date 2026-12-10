"""Separate phone gateway: never serves the privileged desktop token or APIs."""
from __future__ import annotations
import hashlib
import json
import re
import secrets
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parent

class PhoneGateway:
    def __init__(self,desktop):
        self.desktop=desktop;self.lock=threading.RLock();self.code=None;self.code_expires=0;self.attempts=0
        self.sessions={};self.results={};self.origin='';self.tunnel=None;self.tunnel_error='';self.port=8768
        self.trusted_pairing=False
    def pairing_code(self,trusted=False):
        with self.lock:
            if not isinstance(trusted,bool):raise ValueError('trusted must be a boolean')
            self.trusted_pairing=trusted
            self.code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(8))
            self.code_expires=time.time()+300;self.attempts=0
            return {'code':self.code,'expires':self.code_expires,'url':self.origin,'trusted':trusted,'scope':'This phone may review and approve its own bounded actions.' if trusted else 'Computer status and filenames in enabled folders. File previews, writes, and launches require approval on this computer.'}
    def pair(self,code,name):
        with self.lock:
            self.attempts+=1
            if self.attempts>8 or time.time()>self.code_expires or not self.code or not isinstance(code,str) or not secrets.compare_digest(code.upper().replace(' ',''),self.code):raise ValueError('Invalid or expired code. Generate a fresh code on the computer.')
            if not isinstance(name,str) or not name.strip() or len(name)>80:raise ValueError('Use a device name of 1–80 characters')
            token=secrets.token_urlsafe(32);sid=secrets.token_hex(12)
            self.sessions[hashlib.sha256(token.encode()).hexdigest()]={'id':sid,'name':name.strip(),'expires':time.time()+86400,'created':time.time(),'requests':[],'trusted':self.trusted_pairing}
            self.code=None
            return {'token':token,'device_id':sid,'expires':time.time()+86400}
    def authenticate(self,token):
        if not isinstance(token,str) or len(token)>200:return None
        with self.lock:
            s=self.sessions.get(hashlib.sha256(token.encode()).hexdigest())
            if not s or s['expires']<time.time():return None
            s['requests']=[t for t in s['requests'] if t>time.time()-60]
            if len(s['requests'])>=90:return None
            s['requests'].append(time.time());return dict(s)
    def devices(self):
        with self.lock:return [{k:v for k,v in s.items() if k!='requests'} for s in self.sessions.values() if s['expires']>time.time()]
    def revoke(self,sid):
        with self.lock:
            self.sessions={k:v for k,v in self.sessions.items() if v['id']!=sid}
            self.results={k:v for k,v in self.results.items() if v['device_id']!=sid}
        # Cancel queued actions as well as credentials, so revoked devices cannot leave executable requests behind.
        with self.desktop.lock:
            for aid,a in list(self.desktop.pending.items()):
                if a.get('device_id')==sid:self.desktop.decide(aid,False)
    def request(self,session,body):
        if not isinstance(body,dict):raise ValueError('Expected a JSON object')
        with self.desktop.lock:
            actor='phone:'+session['id']+' ('+session['name']+')'
            if 'command' in body:result=self.desktop.command(body['command'],actor,True)
            else:result=self.desktop.request(body.get('tool'),body.get('params',{}),actor,True)
            if result['status']=='pending':
                aid=result['action']['id'];self.desktop.pending[aid]['device_id']=session['id']
                with self.lock:
                    self.prune_results()
                    self.results[aid]={'device_id':session['id'],'expires':time.time()+900,'response':result}
            return result
    def prune_results(self):
        self.results={k:v for k,v in self.results.items() if v['expires']>time.time()}
        while len(self.results)>100:del self.results[next(iter(self.results))]
    def deliver(self,aid,result):
        with self.lock:
            if aid in self.results:self.results[aid]['response']=result
    def result(self,session,aid):
        with self.lock:
            self.prune_results();r=self.results.get(aid)
            if not r or r['device_id']!=session['id']:raise ValueError('No action with that ID belongs to this device')
            if r['response']['status']=='pending' and r['response']['action']['expires']<time.time():r['response']={'status':'expired','message':'Request expired. Nothing ran.'}
            return r['response']
    def approve(self,session,aid,approve):
        if not session.get('trusted'):raise ValueError('This phone requires desktop approval. Pair again with trusted phone access to review actions here.')
        if not isinstance(approve,bool):raise ValueError('approve must be a boolean')
        # Ownership and permission are checked before touching the desktop queue.
        self.result(session,aid)
        with self.desktop.lock:
            action=self.desktop.pending.get(aid)
            if not action or action.get('device_id')!=session['id']:raise ValueError('This action is not pending for your device')
            result=self.desktop.decide(aid,approve);self.deliver(aid,result);return result
    def start_tunnel(self):
        with self.lock:
            if self.tunnel and self.tunnel.poll() is None:return {'status':'running','url':self.origin}
            binary=ROOT/'tools'/'cloudflared.exe'
            if not binary.is_file():raise ValueError('Run Setup-Phone-Access.ps1 once to download the official Cloudflare relay client')
            self.origin='';self.tunnel_error=''
            self.tunnel=subprocess.Popen([str(binary),'tunnel','--no-autoupdate','--protocol','http2','--url',f'http://127.0.0.1:{self.port}'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            process=self.tunnel
            def monitor():
                last_line=''
                for line in process.stdout:
                    last_line=line.strip()
                    match=re.search(r'https://[a-z0-9-]+\.trycloudflare\.com',line)
                    if match:
                        with self.lock:
                            if self.tunnel is process:self.origin=match[0]
                    if 'ERR' in line:
                        with self.lock:self.tunnel_error=line.strip()[-400:]
                process.stdout.close()
                code=process.wait()
                with self.lock:
                    if self.tunnel is process:
                        self.origin=''
                        self.tunnel_error=f'Relay exited ({code}). '+last_line[-300:]
            threading.Thread(target=monitor,daemon=True).start()
            return {'status':'starting','url':''}
    def stop_tunnel(self):
        with self.lock:
            if self.tunnel and self.tunnel.poll() is None:
                self.tunnel.terminate()
                try:self.tunnel.wait(timeout=5)
                except subprocess.TimeoutExpired:self.tunnel.kill();self.tunnel.wait(timeout=5)
            self.tunnel=None;self.origin='';self.code=None
            ids=[s['id'] for s in self.sessions.values()]
        for sid in ids:self.revoke(sid)
        return {'status':'stopped'}
    def snapshot(self):return {'url':self.origin,'running':bool(self.tunnel and self.tunnel.poll() is None),'error':self.tunnel_error,'devices':self.devices()}

def phone_handler(gateway):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send(self,status,body,ctype='application/json',extra_headers=None):
            raw=json.dumps(body).encode() if ctype=='application/json' else body
            self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(raw)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            for name,value in (extra_headers or {}).items():self.send_header(name,value)
            self.end_headers();self.wfile.write(raw)
        def allowed(self):
            local=f'127.0.0.1:{self.server.server_port}'
            hosts={local}
            if gateway.origin:hosts.add(urlparse(gateway.origin).netloc)
            if self.headers.get('Host') not in hosts:self.send(403,{'error':'Invalid host'});return False
            origin=self.headers.get('Origin')
            if origin and origin not in {'http://'+local,gateway.origin}:self.send(403,{'error':'Invalid origin'});return False
            return True
        def do_GET(self):
            if not self.allowed():return
            path=urlparse(self.path).path
            assets={'/':'phone.html','/phone.js':'phone.js','/speech.js':'speech.js','/style.css':'style.css','/waypoint.svg':'waypoint.svg','/apple-touch-icon.png':'apple-touch-icon.png'}
            if path in assets:
                name=assets[path];ctype='text/html; charset=utf-8' if name.endswith('.html') else 'text/javascript; charset=utf-8' if name.endswith('.js') else 'text/css; charset=utf-8' if name.endswith('.css') else 'image/svg+xml' if name.endswith('.svg') else 'image/png'
                self.send(200,(ROOT/'static'/name).read_bytes(),ctype)
            elif path=='/manifest.webmanifest':self.send(200,(ROOT/'static'/'manifest.webmanifest').read_bytes(),'application/manifest+json; charset=utf-8')
            elif path=='/service-worker.js':self.send(200,(ROOT/'static'/'service-worker.js').read_bytes(),'text/javascript; charset=utf-8',{'Service-Worker-Allowed':'/'})
            elif path=='/health':self.send(200,{'service':'Waypoint phone gateway','pairing_required':True})
            else:self.send(404,{'error':'Not found'})
        def do_POST(self):
            if not self.allowed():return
            try:
                size=int(self.headers.get('Content-Length','0'))
                limit=1_500_000 if self.path=='/transcribe' else 30000
                if not 0<size<limit or not self.headers.get('Content-Type','').startswith('application/json'):raise ValueError('JSON request exceeds the size limit')
                b=json.loads(self.rfile.read(size))
                if not isinstance(b,dict):raise ValueError('Expected a JSON object')
                if self.path=='/pair':self.send(200,gateway.pair(b.get('code'),b.get('name')));return
                session=gateway.authenticate(self.headers.get('X-Device-Token',''))
                if not session:self.send(401,{'error':'Pair this browser again. Sessions expire after 24 hours and on server restart.'});return
                if self.path=='/command':self.send(200,gateway.request(session,b))
                elif self.path=='/transcribe':self.send(200,gateway.desktop.speech.transcribe(b))
                elif self.path=='/result':self.send(200,gateway.result(session,b.get('id')))
                elif self.path=='/session':self.send(200,{'name':session['name'],'computer':gateway.desktop.snapshot()['computer'],'expires':session['expires'],'trusted':session['trusted']})
                elif self.path=='/approve':self.send(200,gateway.approve(session,b.get('id'),b.get('approve')))
                else:self.send(404,{'error':'This operation is not available to phones'})
            except (ValueError,TypeError,KeyError) as exc:self.send(400,{'error':str(exc)})
            except Exception:self.send(500,{'error':'Phone request failed'})
    return Handler
