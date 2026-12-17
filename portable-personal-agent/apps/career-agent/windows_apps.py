"""Windows app discovery, native activation and observable window controls.

Only discovered app IDs/paths can be launched. User text is never executable code.
"""
from __future__ import annotations
import ctypes
import difflib
import hashlib
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

ALIASES={'chrome':'google chrome','google':'google chrome','whats app':'whatsapp','edge':'microsoft edge','vscode':'visual studio code','vs code':'visual studio code','code':'visual studio code','explorer':'file explorer','files':'file explorer','calc':'calculator','word':'word','power point':'powerpoint','teams':'microsoft teams','settings':'settings','cmd':'command prompt','docker':'docker desktop'}
RISKY=re.compile(r'\b(uninstall|installer|install additional|reset|recovery|cleanup|format|security policy)\b',re.I)

def powershell(script,timeout=20):
    exe=Path(os.environ.get('WINDIR','C:/Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
    r=subprocess.run([str(exe),'-NoProfile','-NonInteractive','-Command',"[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new();"+script],capture_output=True,text=True,encoding='utf-8-sig',errors='replace',timeout=timeout,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if r.returncode:raise RuntimeError(r.stderr.strip()[:300] or 'Windows discovery failed')
    return json.loads(r.stdout.strip() or '[]')

def normalize(name):return re.sub(r'[^a-z0-9]+',' ',name.lower()).strip()

class AppCatalog:
    def __init__(self):self.apps=[];self.loaded=0;self.lock=threading.RLock();self.error=''
    def refresh(self):
        if os.name!='nt':return []
        with self.lock:
            entries=powershell('Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress')
            if isinstance(entries,dict):entries=[entries]
            registry={}
            import winreg
            for hive in [winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE]:
                for view in [winreg.KEY_WOW64_64KEY,winreg.KEY_WOW64_32KEY]:
                    try:
                        with winreg.OpenKey(hive,r'Software\Microsoft\Windows\CurrentVersion\App Paths',0,winreg.KEY_READ|view) as parent:
                            for i in range(winreg.QueryInfoKey(parent)[0]):
                                keyname=winreg.EnumKey(parent,i)
                                try:
                                    with winreg.OpenKey(parent,keyname) as child:
                                        path=os.path.expandvars(winreg.QueryValueEx(child,None)[0]).strip('"')
                                        if Path(path).is_file():registry[Path(keyname).stem.lower()]=path
                                except OSError:pass
                    except OSError:pass
            apps=[]
            preferred={'google chrome':'chrome','microsoft edge':'msedge','visual studio code':'code','word':'winword','powerpoint':'powerpnt','file explorer':'explorer','outlook classic':'outlook','adobe reader xi':'acrord32'}
            for entry in entries:
                name=entry.get('Name','');appid=entry.get('AppID','')
                if not name or not appid or RISKY.search(name):continue
                if appid.lower().startswith(('http:','https:','file:')) or appid.lower().endswith(('.html','.htm','.txt','.chm')):continue
                key=normalize(name);regkey=preferred.get(key,key.replace(' ',''));path=registry.get(regkey)
                if Path(appid).is_absolute() and Path(appid).is_file() and appid.lower().endswith('.exe'):path=appid
                if key=='file explorer':path=str(Path(os.environ.get('WINDIR','C:/Windows'))/'explorer.exe')
                apps.append({'id':hashlib.sha256(appid.encode()).hexdigest()[:20],'name':name,'app_id':appid,'path':path,'kind':'desktop' if path else 'store' if '!' in appid else 'registered','aliases':[k for k,v in ALIASES.items() if v==key]})
            self.apps=sorted(apps,key=lambda a:a['name'].lower());self.loaded=time.time();self.error=''
            return self.public()
    def public(self):return [{k:v for k,v in app.items() if k not in {'path','app_id'}} for app in self.apps]
    def ensure(self):
        if not self.loaded:self.refresh()
    def resolve(self,query):
        self.ensure()
        if not isinstance(query,str) or len(query)>150:raise ValueError('Use an installed app name')
        query=re.sub(r'\s+(please|for me|on my (?:pc|computer|laptop))\s*$','',query,flags=re.I).strip()
        key=normalize(query);key=ALIASES.get(key,key)
        exact=[a for a in self.apps if a['id']==query or normalize(a['name'])==key]
        if len(exact)==1:return dict(exact[0])
        candidates=[a for a in self.apps if key and key in normalize(a['name'])]
        if len(candidates)==1:return dict(candidates[0])
        if len(candidates)>1:raise ValueError('Choose an exact app: '+', '.join(a['name'] for a in candidates[:8]))
        guesses=difflib.get_close_matches(key,[normalize(a['name']) for a in self.apps],n=3,cutoff=.5)
        raise ValueError('App not found: '+query+('. Possible matches: '+', '.join(guesses) if guesses else '. Refresh the installed-app catalogue.'))
    def launch(self,query):
        app=self.resolve(query)
        matching=app_windows(app,windows())
        # A minimized Store WhatsApp may expose only its empty wrapper. Its
        # foreground status does not mean the WebView chat window is restored.
        if normalize(app['name'])=='whatsapp' and matching and all(w['process'].lower()=='whatsapp.root.exe' for w in matching) and app.get('app_id'):
            os.startfile('shell:AppsFolder\\'+app['app_id'])
            for _ in range(40):
                time.sleep(.25)
                matching=app_windows(app,windows())
                if any(w['process'].lower()=='msedgewebview2.exe' for w in matching):break
        pid=None
        if not matching and app['path']:
            process=subprocess.Popen([app['path']],shell=False)
            pid=process.pid
        elif not matching:
            # shell:AppsFolder activates Store apps and registered Start-menu entries with their actual AUMID.
            os.startfile('shell:AppsFolder\\'+app['app_id'])
            pid=None
        for _ in range(10):
            matching=app_windows(app,windows(),pid)
            if matching:break
            time.sleep(.3)
        if matching:
            focused=focus_window(matching[0]['id'])
            if not focused and app.get('app_id') and not app.get('path'):
                # Store apps may require their activation broker even when a window exists.
                os.startfile('shell:AppsFolder\\'+app['app_id'])
                for _ in range(10):
                    time.sleep(.2)
                    fresh=app_windows(app,windows())
                    if fresh:matching=fresh;focused=focus_window(matching[0]['id'])
                    if focused:break
            message=app['name']+' is now in front.' if focused else app['name']+' is running, but Windows did not let it come to the front. Select its taskbar icon.'
            return {'message':message,'app':app['name'],'verified':True,'focused':focused,'windows':matching,'pid':matching[0]['pid']}
        return {'message':'Windows accepted the launch for '+app['name']+', but its window has not appeared yet.','app':app['name'],'verified':False,'pid':pid}

def process_parents():
    """Read Windows process ancestry to bind embedded UI to its owning app."""
    if os.name!='nt':return {}
    from ctypes import wintypes
    class Entry(ctypes.Structure):
        _fields_=[('dwSize',wintypes.DWORD),('cntUsage',wintypes.DWORD),('th32ProcessID',wintypes.DWORD),('th32DefaultHeapID',ctypes.c_size_t),('th32ModuleID',wintypes.DWORD),('cntThreads',wintypes.DWORD),('th32ParentProcessID',wintypes.DWORD),('pcPriClassBase',wintypes.LONG),('dwFlags',wintypes.DWORD),('szExeFile',wintypes.WCHAR*260)]
    k=ctypes.windll.kernel32
    k.CreateToolhelp32Snapshot.argtypes=[wintypes.DWORD,wintypes.DWORD];k.CreateToolhelp32Snapshot.restype=wintypes.HANDLE
    for name in ('Process32FirstW','Process32NextW'):
        getattr(k,name).argtypes=[wintypes.HANDLE,ctypes.POINTER(Entry)]
    k.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=k.CreateToolhelp32Snapshot(2,0)
    if handle in (None,ctypes.c_void_p(-1).value):return {}
    result={};entry=Entry();entry.dwSize=ctypes.sizeof(entry)
    try:
        more=k.Process32FirstW(handle,ctypes.byref(entry))
        while more:
            result[entry.th32ProcessID]=entry.th32ParentProcessID
            more=k.Process32NextW(handle,ctypes.byref(entry))
    finally:k.CloseHandle(handle)
    return result

def whatsapp_windows(live,parents=None):
    native=[w for w in live if w['process'].lower() in {'whatsapp.exe','whatsapp.root.exe'}]
    owners={w['pid'] for w in native}
    parents=process_parents() if parents is None else parents
    def owned(pid):
        seen=set()
        while pid and pid not in seen:
            if pid in owners:return True
            seen.add(pid);pid=parents.get(pid)
        return False
    embedded=[w for w in live if w['process'].lower()=='msedgewebview2.exe' and owned(w['pid']) and re.fullmatch(r'(?:\(\d+\) )?WhatsApp',w['title'],re.I)]
    return embedded or native

def app_windows(app,live,pid=None):
    key=normalize(app['name'])
    if key=='whatsapp':return whatsapp_windows(live)
    expected={'whatsapp':{'whatsapp.exe','whatsapp.root.exe'},'google chrome':{'chrome.exe'},'microsoft edge':{'msedge.exe'}}.get(key,set())
    if app.get('path'):expected=expected|{Path(app['path']).name.lower()}
    if expected:return [w for w in live if w['process'].lower() in expected]
    by_pid=[w for w in live if pid and w['pid']==pid]
    if by_pid:return by_pid
    return [w for w in live if normalize(w['title'])==key or normalize(Path(w['process']).stem)==key]

def windows():
    if os.name!='nt':return []
    from ctypes import wintypes
    user32=ctypes.windll.user32;kernel32=ctypes.windll.kernel32
    user32.GetWindowTextLengthW.argtypes=[wintypes.HWND];user32.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    user32.IsWindowVisible.argtypes=[wintypes.HWND];user32.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    kernel32.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel32.OpenProcess.restype=wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)];kernel32.CloseHandle.argtypes=[wintypes.HANDLE]
    result=[]
    @ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def callback(hwnd,_):
        if not user32.IsWindowVisible(hwnd):return True
        length=user32.GetWindowTextLengthW(hwnd)
        if not length:return True
        text=ctypes.create_unicode_buffer(length+1);user32.GetWindowTextW(hwnd,text,length+1)
        pid=wintypes.DWORD();user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid));name=''
        handle=kernel32.OpenProcess(0x1000,False,pid.value)
        if handle:
            size=wintypes.DWORD(32768);buf=ctypes.create_unicode_buffer(size.value)
            if kernel32.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(size)):name=Path(buf.value).name
            kernel32.CloseHandle(handle)
        if text.value not in {'Program Manager'}:result.append({'id':str(hwnd),'title':text.value,'pid':pid.value,'process':name})
        return True
    user32.EnumWindows(callback,0)
    return result

def resolve_window(query):
    live=windows();text=str(query).lower()
    exact=[w for w in live if w['id']==text]
    matches=exact if text.isdecimal() else exact or [w for w in live if text in w['title'].lower() or text in w['process'].lower()]
    if not matches:raise ValueError('That window has closed or changed. Refresh the Windows panel, or open the app again.' if text.isdecimal() else 'No open window matches '+str(query))
    if len(matches)>1:raise ValueError('Multiple windows match; select one from the Windows panel')
    return matches[0]

def focus_window(handle):
    from ctypes import wintypes
    hwnd=int(handle);u=ctypes.windll.user32
    u.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int];u.SetForegroundWindow.argtypes=[wintypes.HWND]
    u.GetForegroundWindow.restype=wintypes.HWND
    u.IsIconic.argtypes=[wintypes.HWND]
    u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];u.GetAncestor.restype=wintypes.HWND
    hwnd=u.GetAncestor(hwnd,3) or hwnd
    def foreground():
        current=u.GetForegroundWindow()
        return bool(current) and (u.GetAncestor(current,3) or current)==(u.GetAncestor(hwnd,3) or hwnd)
    # Restoring a maximized WebView changes its control coordinates. Preserve
    # its current size unless the window is actually minimized.
    if u.IsIconic(hwnd):u.ShowWindow(hwnd,9)
    if foreground():return True
    u.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    u.AttachThreadInput.argtypes=[wintypes.DWORD,wintypes.DWORD,wintypes.BOOL]
    u.BringWindowToTop.argtypes=[wintypes.HWND]
    u.SetForegroundWindow(hwnd)
    if foreground():return True
    current=ctypes.windll.kernel32.GetCurrentThreadId()
    foreground=u.GetWindowThreadProcessId(u.GetForegroundWindow(),None)
    target=u.GetWindowThreadProcessId(hwnd,None)
    attached=[]
    try:
        for thread in dict.fromkeys([foreground,target]):
            if thread and thread!=current and u.AttachThreadInput(current,thread,True):attached.append(thread)
        u.BringWindowToTop(hwnd)
        u.SetForegroundWindow(hwnd)
    finally:
        for thread in reversed(attached):u.AttachThreadInput(current,thread,False)
    return foreground()

def control_window(query,operation,expected_pid=None,expected_process=None):
    from ctypes import wintypes
    w=resolve_window(query);hwnd=int(w['id']);u=ctypes.windll.user32
    if expected_pid is not None and (w['pid']!=expected_pid or w['process']!=expected_process):raise ValueError('This window belongs to a different app now. Refresh the Windows panel.')
    u.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int];u.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
    if operation=='focus':ok=focus_window(hwnd)
    elif operation in {'minimize','maximize','restore'}:u.ShowWindow(hwnd,{'minimize':6,'maximize':3,'restore':9}[operation]);ok=True
    elif operation=='close':ok=bool(u.PostMessageW(hwnd,0x0010,0,0))
    else:raise ValueError('Unknown window operation')
    return {'message':f'{operation.capitalize()} requested for {w["title"]}' if ok else 'Windows prevented changing foreground focus. Select the app from the taskbar.','window':w,'accepted':ok}
