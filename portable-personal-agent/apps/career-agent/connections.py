"""Explicitly configured connections; credentials use Windows user-bound DPAPI."""
import ctypes
import json
import os
import re
import smtplib
import ssl
import threading
from ctypes import wintypes
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path
from urllib.request import Request, urlopen

class Blob(ctypes.Structure):
    _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]

def protect(data, decrypt=False):
    if os.name!='nt':raise ValueError('Credential storage requires Windows DPAPI')
    buf=ctypes.create_string_buffer(data);src=Blob(len(data),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte)));out=Blob()
    fn=ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
    if not fn(ctypes.byref(src),None,None,None,None,1,ctypes.byref(out)):raise ValueError('Windows credential encryption failed')
    try:return ctypes.string_at(out.data,out.size)
    finally:
        ctypes.windll.kernel32.LocalFree.argtypes=[ctypes.c_void_p]
        ctypes.windll.kernel32.LocalFree(out.data)

def email_address(value):
    if not isinstance(value,str) or len(value)>254 or not re.fullmatch(r'[A-Za-z0-9.!#$%&\x27*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+',value):raise ValueError('Enter one email address, without a display name')
    return value

class Connections:
    def __init__(self,folder):
        self.path=Path(folder)/'connections.dpapi';self.lock=threading.RLock()
    def read(self):
        with self.lock:
            return json.loads(protect(self.path.read_bytes(),True)) if self.path.exists() else {}
    def status(self):
        c=self.read();mail=c.get('email',{});ai=c.get('ai',{})
        return {'providers':list(c.get('ai_providers',{})) or ([ai['provider']] if ai else []),'email':{'configured':bool(mail),'address':mail.get('address',''),'host':mail.get('host','')},'ai':{'configured':bool(ai),'provider':ai.get('provider',''),'model':ai.get('model','')}}
    def save(self,kind,p):
        if kind=='email':
            host=str(p.get('host','')).strip()
            if not re.fullmatch(r'[A-Za-z0-9.-]+',host) or '.' not in host:raise ValueError('Enter an SMTP hostname')
            port=int(p.get('port',465))
            if port not in (465,587):raise ValueError('Use TLS port 465 or STARTTLS port 587')
            entry={'address':email_address(p.get('address','')),'host':host,'port':port,'password':str(p.get('password',''))}
        elif kind=='ai':
            provider=p.get('provider')
            if provider not in ('openai','gemini','claude','grok'):raise ValueError('Choose OpenAI, Gemini, Claude or Grok')
            model=str(p.get('model','')).strip()
            if not re.fullmatch(r'[A-Za-z0-9._-]{1,100}',model):raise ValueError('Enter the provider model ID')
            entry={'provider':provider,'model':model,'password':str(p.get('password',''))}
        else:raise ValueError('Unknown connection')
        with self.lock:
            c=self.read()
            if kind=='ai':
                providers=c.setdefault('ai_providers',{})
                if c.get('ai'):providers.setdefault(c['ai']['provider'],c['ai'])
                if not entry['password']:entry['password']=providers.get(entry['provider'],{}).get('password','')
            elif not entry['password']:entry['password']=c.get(kind,{}).get('password','')
            if not entry['password'] or len(entry['password'])>5000:raise ValueError('A password or API key is required')
            if kind=='ai':c['ai_providers'][entry['provider']]=entry
            c[kind]=entry;self.path.parent.mkdir(parents=True,exist_ok=True)
            temporary=self.path.with_suffix('.tmp');temporary.write_bytes(protect(json.dumps(c).encode()));temporary.replace(self.path)
        return self.status()
    def disconnect(self,kind):
        if kind not in ('email','ai'):raise ValueError('Unknown connection')
        with self.lock:
            c=self.read();c.pop(kind,None)
            if kind=='ai':c.pop('ai_providers',None)
            if self.path.exists():self.path.write_bytes(protect(json.dumps(c).encode()))
        return self.status()
    def email(self,to,subject,body):
        c=self.read().get('email')
        if not c:raise ValueError('Connect your email account in Connections first')
        message=EmailMessage();message['From']=c['address'];message['To']=email_address(to);message['Subject']=subject;message['Message-ID']=make_msgid();message.set_content(body)
        context=ssl.create_default_context()
        connection=smtplib.SMTP_SSL(c['host'],c['port'],timeout=30,context=context) if c['port']==465 else smtplib.SMTP(c['host'],c['port'],timeout=30)
        try:
            with connection as smtp:
                if c['port']==587:smtp.ehlo();smtp.starttls(context=context);smtp.ehlo()
                smtp.login(c['address'],c['password'])
                refused=smtp.send_message(message)
                if refused:raise ValueError('Mail server rejected the recipient')
        except smtplib.SMTPAuthenticationError:raise ValueError('Email login failed. Use your provider app password or SMTP credentials.') from None
        except (OSError,smtplib.SMTPException):raise ValueError('Email submission failed or its outcome is unknown. Check Sent/mail logs before retrying; the assistant will not retry automatically.') from None
        return {'message':'Mail server accepted the email for '+to+'. Delivery/read status is not available.','recipient':to,'submission':'accepted','message_id':message['Message-ID']}
    def web_answer(self,question):
        c=self.read().get('ai',{})
        name=c.get('provider')
        if name in ('openai','grok'):
            url={'openai':'https://api.openai.com/v1/responses','grok':'https://api.x.ai/v1/responses'}[name]
            payload={'model':c['model'],'input':question,'tools':[{'type':'web_search'}],
                     'instructions':'Answer directly using web research. Cite sources and distinguish uncertainty from confirmed facts.',
                     'max_output_tokens':1200}
            headers={'Authorization':'Bearer '+c['password']}
        elif name=='claude':
            url='https://api.anthropic.com/v1/messages'
            headers={'x-api-key':c['password'],'anthropic-version':'2023-06-01'}
            payload={'model':c['model'],'max_tokens':1200,'messages':[{'role':'user','content':question}],
                     'tools':[{'type':'web_search_20250305','name':'web_search','max_uses':3}]}
        elif name=='gemini':
            url='https://generativelanguage.googleapis.com/v1beta/models/'+c['model']+':generateContent'
            headers={'x-goog-api-key':c['password']}
            payload={'contents':[{'role':'user','parts':[{'text':question}]}],
                     'tools':[{'google_search':{}}],'generationConfig':{'maxOutputTokens':1200}}
        else:return None
        headers['Content-Type']='application/json'
        try:
            with urlopen(Request(url,json.dumps(payload).encode(),headers),timeout=90) as response:result=json.load(response)
            texts=[];sources=[]
            def add(url,title):
                if isinstance(url,str) and url.startswith(('https://','http://')):
                    source={'title':title or url,'url':url}
                    if source not in sources:sources.append(source)
            if name in ('openai','grok'):
                for item in result.get('output',[]):
                    for part in item.get('content',[]):
                        if part.get('type')!='output_text':continue
                        texts.append(part.get('text',''))
                        for a in part.get('annotations',[]):
                            if a.get('type')=='url_citation':add(a.get('url'),a.get('title'))
            elif name=='claude':
                for part in result.get('content',[]):
                    if part.get('type')=='text':
                        texts.append(part.get('text',''))
                        for citation in part.get('citations',[]):add(citation.get('url'),citation.get('title'))
            else:
                for candidate in result.get('candidates',[])[:1]:
                    texts.extend(p.get('text','') for p in candidate.get('content',{}).get('parts',[]) if not p.get('thought'))
                    for chunk in candidate.get('groundingMetadata',{}).get('groundingChunks',[]):
                        web=chunk.get('web',{});add(web.get('uri'),web.get('title'))
            if not texts or not sources:return None
            return {'message':'\n'.join(texts),'sources':sources}
        except Exception:return None

    def complete(self,messages,json_mode=False,max_tokens=450,provider=None):
        stored=self.read()
        c=stored.get('ai') if provider is None else stored.get('ai_providers',{}).get(provider) or (stored.get('ai') if stored.get('ai',{}).get('provider')==provider else None)
        if not c:raise ValueError('Connect this AI provider in Settings first')
        name=c['provider']
        if name in ('openai','grok'):
            url={'openai':'https://api.openai.com/v1/chat/completions','grok':'https://api.x.ai/v1/chat/completions'}[name]
            headers={'Authorization':'Bearer '+c['password']}
            payload={'model':c['model'],'messages':messages,'max_completion_tokens':max_tokens}
            if json_mode:payload['response_format']={'type':'json_object'}
        elif name=='claude':
            url='https://api.anthropic.com/v1/messages';headers={'x-api-key':c['password'],'anthropic-version':'2023-06-01'}
            payload={'model':c['model'],'max_tokens':max_tokens,'system':'\n'.join(m['content'] for m in messages if m['role']=='system'),
                'messages':[m for m in messages if m['role']!='system']}
            if json_mode:payload['system']+='\nReturn only valid JSON.'
        else:
            url='https://generativelanguage.googleapis.com/v1beta/models/'+c['model']+':generateContent';headers={'x-goog-api-key':c['password']}
            payload={'systemInstruction':{'parts':[{'text':'\n'.join(m['content'] for m in messages if m['role']=='system')}]},'contents':[{'role':'model' if m['role']=='assistant' else 'user','parts':[{'text':m['content']}]} for m in messages if m['role']!='system'],'generationConfig':{'maxOutputTokens':max_tokens}}
            if json_mode:payload['generationConfig']['responseMimeType']='application/json'
        headers['Content-Type']='application/json'
        try:
            with urlopen(Request(url,json.dumps(payload).encode(),headers),timeout=90) as response:result=json.load(response)
            if name in ('openai','grok'):content=result['choices'][0]['message']['content']
            elif name=='claude':content=''.join(p.get('text','') for p in result['content'] if p.get('type')=='text')
            else:content=''.join(p.get('text','') for p in result['candidates'][0]['content']['parts'])
            if not isinstance(content,str) or not content.strip():raise ValueError('Empty provider response')
            return content
        except Exception:raise ValueError('AI provider request failed. Check the model ID, API key, quota and connection.') from None
