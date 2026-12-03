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
        return {'email':{'configured':bool(mail),'address':mail.get('address',''),'host':mail.get('host','')},'ai':{'configured':bool(ai),'provider':ai.get('provider',''),'model':ai.get('model','')}}
    def save(self,kind,p):
        if kind=='email':
            host=str(p.get('host','')).strip()
            if not re.fullmatch(r'[A-Za-z0-9.-]+',host) or '.' not in host:raise ValueError('Enter an SMTP hostname')
            port=int(p.get('port',465))
            if port not in (465,587):raise ValueError('Use TLS port 465 or STARTTLS port 587')
            entry={'address':email_address(p.get('address','')),'host':host,'port':port,'password':str(p.get('password',''))}
        elif kind=='ai':
            provider=p.get('provider')
            if provider not in ('openai','gemini'):raise ValueError('Choose OpenAI or Gemini')
            model=str(p.get('model','')).strip()
            if not re.fullmatch(r'[A-Za-z0-9._-]{1,100}',model):raise ValueError('Enter the provider model ID')
            entry={'provider':provider,'model':model,'password':str(p.get('password',''))}
        else:raise ValueError('Unknown connection')
        with self.lock:
            c=self.read()
            if not entry['password']:entry['password']=c.get(kind,{}).get('password','')
            if not entry['password'] or len(entry['password'])>5000:raise ValueError('A password or API key is required')
            c[kind]=entry;self.path.parent.mkdir(parents=True,exist_ok=True)
            temporary=self.path.with_suffix('.tmp');temporary.write_bytes(protect(json.dumps(c).encode()));temporary.replace(self.path)
        return self.status()
    def disconnect(self,kind):
        if kind not in ('email','ai'):raise ValueError('Unknown connection')
        with self.lock:
            c=self.read();c.pop(kind,None)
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
    def complete(self,messages,json_mode=False,max_tokens=450):
        c=self.read().get('ai')
        if not c:raise ValueError('Connect an AI provider in Connections')
        if c['provider']=='openai':
            url='https://api.openai.com/v1/chat/completions';headers={'Authorization':'Bearer '+c['password']}
            payload={'model':c['model'],'messages':messages,'max_completion_tokens':max_tokens}
            if json_mode:payload['response_format']={'type':'json_object'}
        else:
            url='https://generativelanguage.googleapis.com/v1beta/models/'+c['model']+':generateContent';headers={'x-goog-api-key':c['password']}
            payload={'systemInstruction':{'parts':[{'text':'\n'.join(m['content'] for m in messages if m['role']=='system')}]},'contents':[{'role':'model' if m['role']=='assistant' else 'user','parts':[{'text':m['content']}]} for m in messages if m['role']!='system'],'generationConfig':{'maxOutputTokens':max_tokens}}
            if json_mode:payload['generationConfig']['responseMimeType']='application/json'
        headers['Content-Type']='application/json'
        try:
            with urlopen(Request(url,json.dumps(payload).encode(),headers),timeout=90) as response:result=json.load(response)
            return result['choices'][0]['message']['content'] if c['provider']=='openai' else ''.join(p.get('text','') for p in result['candidates'][0]['content']['parts'])
        except Exception:raise ValueError('AI provider request failed. Check your model ID, API key, quota, and connection. No computer action was executed.') from None
