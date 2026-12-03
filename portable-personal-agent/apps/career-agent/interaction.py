"""Targeted accessibility controls. Never type blindly into the foreground window."""
import contextlib
import ctypes
import os
import re
import secrets
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlencode
from ctypes import wintypes
from windows_apps import resolve_window,windows,whatsapp_windows

VENDOR=Path(__file__).resolve().parent/'vendor'
for folder in (VENDOR,VENDOR/'win32',VENDOR/'win32/lib',VENDOR/'Pythonwin'):
    if str(folder) not in sys.path:sys.path.insert(0,str(folder))
DLL_DIRECTORY=os.add_dll_directory(str(VENDOR/'pywin32_system32')) if os.name=='nt' and (VENDOR/'pywin32_system32').exists() else None
BLOCKED=re.compile(r'(?:powershell|pwsh|cmd|windowsterminal|conhost|codex|chatgpt|keepass|1password|bitwarden|credential|securityhealth)',re.I)

def unicode_input(text,focused):
    """Literal Unicode events, with focus checked before every character; no key macros."""
    class Keyboard(ctypes.Structure):
        _fields_=[('vk',wintypes.WORD),('scan',wintypes.WORD),('flags',wintypes.DWORD),('time',wintypes.DWORD),('extra',ctypes.c_size_t)]
    class Mouse(ctypes.Structure):
        _fields_=[('dx',wintypes.LONG),('dy',wintypes.LONG),('data',wintypes.DWORD),('flags',wintypes.DWORD),('time',wintypes.DWORD),('extra',ctypes.c_size_t)]
    class Payload(ctypes.Union):_fields_=[('keyboard',Keyboard),('mouse',Mouse)]
    class Input(ctypes.Structure):_fields_=[('type',wintypes.DWORD),('payload',Payload)]
    send=ctypes.windll.user32.SendInput;send.argtypes=[wintypes.UINT,ctypes.POINTER(Input),ctypes.c_int];send.restype=wintypes.UINT
    encoded=text.encode('utf-16-le')
    for offset in range(0,len(encoded),2):
        if not focused():raise ValueError('Focus changed; typing stopped. Inspect the app before retrying.')
        unit=int.from_bytes(encoded[offset:offset+2],'little')
        events=(Input*2)(Input(1,Payload(keyboard=Keyboard(0,unit,4,0,0))),Input(1,Payload(keyboard=Keyboard(0,unit,6,0,0))))
        if send(2,events,ctypes.sizeof(Input))!=2:raise ValueError('Windows blocked some input. Inspect the app before retrying.')

class Interaction:
    def __init__(self):self.snapshots={};self.lock=threading.RLock()
    @contextlib.contextmanager
    def desktop(self):
        try:
            import pythoncom
            pythoncom.CoInitialize()
            from pywinauto import Desktop
            yield Desktop(backend='uia')
        except ImportError:raise ValueError('Run Setup-Desktop-Control.cmd to install desktop control') from None
        finally:
            if 'pythoncom' in locals():pythoncom.CoUninitialize()
    def target(self,query):
        if str(query).lower()=='whatsapp':
            candidates=whatsapp_windows(windows())
            if len(candidates)!=1:raise ValueError('Open one WhatsApp desktop window, then inspect again')
            w=candidates[0]
        else:w=resolve_window(query)
        if BLOCKED.search(w['process']+' '+w['title']):raise ValueError('This window is excluded from desktop input')
        return w
    def fingerprint(self,e):
        i=e.element_info
        return {'runtime':list(i.runtime_id or []),'automation_id':i.automation_id,'name':i.name,'type':i.control_type,'process':i.process_id}
    def controls(self,root):
        return [e for e in root.descendants()[:1500] if e.is_visible() and e.is_enabled() and e.element_info.control_type in {'Edit','Document','Button','Hyperlink','ComboBox'}]
    def inspect(self,query):
        w=self.target(query)
        with self.lock,self.desktop() as d:
            root=d.window(handle=int(w['id'])).wrapper_object();items=[];stored={}
            for e in self.controls(root):
                if bool(e.element_info.element.CurrentIsPassword):continue
                f=self.fingerprint(e)
                if not f['runtime']:continue
                key=secrets.token_hex(12);stored[key]=f
                items.append({'id':key,'name':f['name'][:200],'type':f['type'],'editable':f['type']=='Edit' or (f['type']=='Document' and bool(e.element_info.element.CurrentIsKeyboardFocusable))})
            now=time.time();self.snapshots={k:v for k,v in self.snapshots.items() if v['expires']>now}
            sid=secrets.token_hex(16);self.snapshots[sid]={'window':w,'controls':stored,'expires':now+180}
            return {'message':'Choose an exact editable control or button. The snapshot expires in 3 minutes.' if items else 'This app exposes no supported accessible controls. No blind typing or clicking was attempted.','snapshot':sid,'window':w,'controls':items}
    def validate(self,p,typing=False):
        with self.lock:
            s=self.snapshots.get(p.get('snapshot'))
            if not s or s['expires']<time.time():raise ValueError('Inspect the app again; this control snapshot expired')
            f=s['controls'].get(p.get('control'))
            if not f:raise ValueError('Choose a control from the current inspection')
            expected={'Edit','Document'} if typing else {'Button','Hyperlink'}
            if f['type'] not in expected:raise ValueError('That control does not support this action')
            result={'snapshot':p['snapshot'],'control':p['control'],'window':s['window']['title'],'label':f['name'][:200]}
            if typing:
                text=p.get('text')
                if not isinstance(text,str) or not text or len(text)>10000:raise ValueError('Enter 1–10,000 characters')
                result['text']=text
            return result
    def execute(self,p,typing=False):
        with self.lock,self.desktop() as d:
            self.validate(p,typing);s=self.snapshots[p['snapshot']];w=self.target(s['window']['id'])
            if w!=s['window']:raise ValueError('The window changed; inspect it again')
            root=d.window(handle=int(w['id'])).wrapper_object();f=s['controls'][p['control']]
            matches=[e for e in self.controls(root) if self.fingerprint(e)==f]
            if len(matches)!=1:raise ValueError('The control changed; inspect the app again')
            e=matches[0]
            # Consume before mutation, including uncertain outcomes. Never auto-retry sends.
            self.snapshots.pop(p['snapshot'],None)
            if typing:
                if bool(e.element_info.element.CurrentIsPassword):raise ValueError('Password inputs are excluded')
                try:
                    value=e.iface_value
                except Exception:value=None
                try:
                    if value is None:
                        if any(ord(c)<32 for c in p['text']):raise ValueError('This editor only supports single-line literal typing through the fallback')
                        pattern=e.iface_text
                        if pattern.DocumentRange.GetText(-1).strip():raise ValueError('The field already contains text. Clear it in the app first.')
                        root.set_focus();e.set_focus()
                        from pywinauto.uia_defines import IUIA
                        def focused():
                            current=IUIA().iuia.GetFocusedElement()
                            return list(current.GetRuntimeId())==f['runtime'] and current.CurrentProcessId==f['process']
                        unicode_input(p['text'],focused)
                        if pattern.DocumentRange.GetText(-1).rstrip('\r\n')!=p['text']:raise ValueError('Inserted text was not verified. Inspect the app before retrying.')
                        return {'message':'Literal text entered and verified in '+w['title']+'. No Enter or Send action was performed.'}
                    if value.CurrentIsReadOnly:raise ValueError('This field is read-only')
                    if value.CurrentValue:raise ValueError('The field already contains text. Clear it in the app before using targeted typing.')
                    value.SetValue(p['text'])
                    if value.CurrentValue!=p['text']:raise ValueError('Text could not be verified. Inspect the app before retrying.')
                except ValueError:raise
                except Exception:raise ValueError('This control does not expose verified text entry. Nothing was sent.') from None
                return {'message':'Text entered and verified in '+w['title']+'. No Enter key or Send button was pressed.'}
            try:e.iface_invoke.Invoke()
            except Exception:raise ValueError('Button invocation failed or its outcome is unknown. Inspect the app before retrying.') from None
            return {'message':'Invoked '+f['name']+'. The app has not provided delivery or call-connection confirmation.','invoked':True}
    def whatsapp(self,number,text=''):
        # Dedicated deep link prepares the exact phone number. Sending is a separate reviewed action.
        os.startfile('whatsapp://send?'+urlencode({'phone':number,'text':text}))
        return {'message':'Requested WhatsApp chat for +'+number+'. Check the recipient and draft in WhatsApp. No message was sent. Inspect WhatsApp to review its Send or call control.','recipient':'+'+number,'draft':True}
    def whatsapp_action(self,number,text=None):
        self.whatsapp(number,text or '')
        # Wait for the deep link to resolve. Refuse guessed coordinates or a different chat.
        for attempt in range(12):
            time.sleep(.5)
            try:
                w=self.target('WhatsApp')
                with self.desktop() as d:
                    root=d.window(handle=int(w['id'])).wrapper_object();elements=root.descendants()[:1500]
                    headers=[e for e in elements if e.is_visible() and e.element_info.control_type in {'Button','Text'} and re.sub(r'[ +()\-]','',e.window_text())==number]
                    if not headers:continue
                    names={'send','send message'} if text is not None else {'voice call','audio call','start voice call'}
                    buttons=[e for e in elements if e.is_visible() and e.is_enabled() and e.element_info.control_type=='Button' and e.window_text().strip().lower() in names]
                    if len(buttons)!=1:continue
                    if text is not None:
                        editors=[e for e in elements if e.is_visible() and e.element_info.control_type=='Edit']
                        matching=[]
                        for e in editors:
                            try:
                                if e.iface_value.CurrentValue==text:matching.append(e)
                            except Exception:pass
                        if len(matching)!=1:continue
                    # Recheck recipient and content immediately before the side effect.
                    if not headers[0].is_visible() or re.sub(r'[ +()\-]','',headers[0].window_text())!=number:raise ValueError('Recipient changed; action stopped')
                    if text is not None and matching[0].iface_value.CurrentValue!=text:raise ValueError('Draft changed; action stopped')
                    try:buttons[0].iface_invoke.Invoke()
                    except Exception:raise ValueError('Invocation outcome unknown. Check WhatsApp before retrying.') from None
                    return {'message':('Send' if text is not None else 'Voice call')+' invoked for +'+number+'. Delivery or connection is not confirmed.','recipient':'+'+number,'invoked':True,'delivery_confirmed':False}
            except ValueError as exc:
                if 'No open window matches' not in str(exc):raise
        raise ValueError('WhatsApp opened, but the exact phone-number header and action could not be verified through accessibility. Nothing was sent or called. Complete the action in WhatsApp or inspect its controls. Saved contact names and unsupported app versions may require manual completion.')

def phone_number(value):
    if not isinstance(value,str):raise ValueError('Enter a full international phone number')
    number=re.sub(r'[ +()\-]','',value)
    if not re.fullmatch(r'[1-9][0-9]{7,14}',number):raise ValueError('Use a full international number, including country code')
    return number


def normalize_recipient(value,country_code='91'):
    if not isinstance(value,str):raise ValueError('Enter a contact name or phone number')
    value=re.sub(r'^(?:(?:voice|video)\s+)?(?:call|phone)\s+','',value.strip(),flags=re.I)
    value=re.sub(r'\s+(?:on|in|using|via)\s+(?:whatsapp|wapp)$','',value,flags=re.I).strip().strip('"\'')
    if re.fullmatch(r'[+0-9 ()-]+',value):
        digits=re.sub(r'\D','',value)
        if not value.startswith('+'):
            if digits.startswith('00'):digits=digits[2:]
            elif len(digits)==10:
                code=str(country_code).lstrip('+')
                if not re.fullmatch(r'[1-9][0-9]{0,2}',code):raise ValueError('Choose a country calling code')
                digits=code+digits
        return phone_number(digits)
    if len(value)<2 or len(value)>100 or any(ord(c)<32 for c in value) or ':' in value:raise ValueError('Enter an exact contact name or international number')
    return value
