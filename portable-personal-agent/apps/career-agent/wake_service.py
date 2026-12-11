"""Lifecycle of the explicitly enabled native microphone listener."""
import atexit,json,subprocess,threading,sys
from pathlib import Path
from voice_flow import clean_command,outcome,VoiceSession
ROOT=Path(__file__).resolve().parent
ARMED_LABEL='Listening only for “Okay Waypoint” · Press 9 to hide'
class WakeService:
    def __init__(self,desktop):
        self.overlay=None;self.desktop=desktop;self.session=VoiceSession(desktop);self.process=None;self.listener_log=None;self.state='Off';self.enabled=False
        self.overlay_lock=threading.RLock();self.overlay_dismissed=False
        self.overlay_state='idle';self.overlay_message=''
        self.flag=ROOT/'data/wake-enabled';atexit.register(self.stop)
    def indicator(self,state,message=None):
        with self.overlay_lock:
            if state=='listening' and message!= 'Speak your command now' and self.overlay_dismissed:return
            if state!='listening' or message=='Speak your command now':self.overlay_dismissed=False
            try:
                if not self.overlay or self.overlay.poll() is not None:
                    self.overlay=subprocess.Popen([sys.executable,'-u',str(ROOT/'listening_overlay.py')],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                self.overlay_state=state;self.overlay_message=message or ''
                self.overlay.stdin.write(json.dumps({'state':state,'message':message})+'\n');self.overlay.stdin.flush()
            except OSError:pass
    def dismiss_indicator(self):
        with self.overlay_lock:
            if self.overlay_state!='listening' or self.overlay_message!=ARMED_LABEL:return
            self.overlay_dismissed=True;self.overlay_state='idle';self.overlay_message=''
            try:
                if self.overlay and self.overlay.poll() is None:
                    self.overlay.stdin.write('{"state":"hide"}\n');self.overlay.stdin.flush()
            except OSError:pass
    def speak(self,message):
        try:
            subprocess.run([sys.executable,str(ROOT/'spoken_reply.py')],input=message[:600],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',timeout=25,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except (OSError,subprocess.TimeoutExpired):pass
    def start(self):
        if self.process and self.process.poll() is None:return
        self.flag.parent.mkdir(exist_ok=True);self.flag.write_text('enabled')
        self.enabled=True;self.state='Starting microphone'
        self.listener_log=(ROOT/'data/wake-listener.log').open('a',encoding='utf-8')
        self.process=subprocess.Popen([str(ROOT/'tools/speech-runtime/Scripts/python.exe'),'-u',str(ROOT/'wake_listener.py')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.listener_log,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        process=self.process
        def listen():
            for line in process.stdout:
                if process is not self.process:return
                if line.strip()=='READY':
                    self.state='Listening only for Okay Waypoint'
                    self.indicator('listening',ARMED_LABEL)
                    continue
                try:
                    payload=json.loads(line)
                    if payload.get('event')=='listening':
                        self.state='Listening to your command';self.indicator('listening','Speak your command now');continue
                    if payload.get('event')=='idle':
                        if self.state=='Listening to your command':
                            self.state='Listening only for Okay Waypoint'
                            self.indicator('listening',ARMED_LABEL)
                        continue
                    self.indicator('processing')
                    self.state='Recognizing your command'
                    result=self.desktop.speech.transcribe(payload);text=clean_command(result.get('text',''))
                    if text.lower() in ('stop listening','stop voice assistant'):
                        self.disable();return
                    if not text:
                        self.state='Say the wake phrase followed by a command';self.indicator('unclear',self.state);self.speak('I heard Okay Waypoint. Please say your command after the chime.')
                    else:
                        self.indicator('processing','Heard: '+text)
                        response=self.session.dispatch(result)
                        kind,message=outcome(response);self.state=message
                        self.indicator(kind,message);self.speak(message)
                    process.stdin.write('ready\n');process.stdin.flush()
                except Exception as exc:
                    self.state='Voice error: '+str(exc);self.indicator('error',self.state)
                    try:process.stdin.write('ready\n');process.stdin.flush()
                    except OSError:break
            if self.enabled and process is self.process:
                self.state='Listener stopped. Check the Windows microphone permission, then restart listening.'
                self.indicator('error',self.state)
                if process.poll() is None:process.terminate()
            if self.listener_log:
                try:self.listener_log.flush();self.listener_log.close()
                except OSError:pass
                self.listener_log=None
        threading.Thread(target=listen,daemon=True).start()
    def stop(self):
        self.enabled=False
        with self.overlay_lock:
            if self.overlay:
                try:self.overlay.stdin.close()
                except OSError:pass
                self.overlay=None
            self.overlay_state='idle';self.overlay_message=''
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:self.process.kill()
        self.process=None;self.state='Off'
        if self.listener_log:
            try:self.listener_log.close()
            except OSError:pass
            self.listener_log=None
    def disable(self):
        self.stop();self.flag.unlink(missing_ok=True)
