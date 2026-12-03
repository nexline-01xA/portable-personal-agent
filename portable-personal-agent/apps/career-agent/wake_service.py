"""Lifecycle of the explicitly enabled native microphone listener."""
import atexit,json,subprocess,threading,sys
from pathlib import Path
from voice_flow import clean_command,outcome
ROOT=Path(__file__).resolve().parent
class WakeService:
    def __init__(self,desktop):
        self.overlay=None;self.desktop=desktop;self.process=None;self.state='Off';self.enabled=False
        self.flag=ROOT/'data/wake-enabled';atexit.register(self.stop)
    def indicator(self,state,message=None):
        try:
            if not self.overlay or self.overlay.poll() is not None:
                self.overlay=subprocess.Popen([sys.executable,'-u',str(ROOT/'listening_overlay.py')],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self.overlay.stdin.write(json.dumps({'state':state,'message':message})+'\n');self.overlay.stdin.flush()
        except OSError:pass
    def speak(self,message):
        try:
            subprocess.run([sys.executable,str(ROOT/'spoken_reply.py')],input=message[:600],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',timeout=25,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except (OSError,subprocess.TimeoutExpired):pass
    def start(self):
        if self.process and self.process.poll() is None:return
        self.flag.parent.mkdir(exist_ok=True);self.flag.write_text('enabled')
        self.enabled=True;self.state='Starting microphone'
        self.process=subprocess.Popen([str(ROOT/'tools/speech-runtime/Scripts/python.exe'),'-u',str(ROOT/'wake_listener.py')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        process=self.process
        def listen():
            for line in process.stdout:
                if process is not self.process:return
                if line.strip()=='READY':self.state='Listening for Hey Waypoint or Hey Computer';continue
                try:
                    payload=json.loads(line)
                    if payload.get('event')=='listening':
                        self.state='Listening to your command';self.indicator('listening');continue
                    if payload.get('event')=='idle':
                        if self.state=='Listening to your command':self.indicator('idle');self.state='Listening for Hey Waypoint or Hey Computer'
                        continue
                    self.indicator('processing')
                    self.state='Recognizing your command'
                    result=self.desktop.speech.transcribe(payload);text=clean_command(result.get('text',''))
                    if text.lower() in ('stop listening','stop voice assistant'):
                        self.disable();return
                    if not text:
                        self.state='Say the wake phrase followed by a command';self.indicator('unclear',self.state);self.speak('I heard the wake phrase. Please say it with your command.')
                    elif result.get('needs_review'):
                        self.state='Uncertain: '+text
                        self.desktop.remember('This computer','Voice input',{'result':{'message':'Please repeat or type: '+text}})
                        self.indicator('unclear',self.state);self.speak('I am not sure I heard that correctly. Please repeat your command.')
                    else:
                        self.indicator('processing','Heard: '+text)
                        response=self.desktop.command(text)
                        kind,message=outcome(response);self.state=message
                        self.indicator(kind,message);self.speak(message)
                    process.stdin.write('ready\n');process.stdin.flush()
                except Exception as exc:
                    self.state='Voice error: '+str(exc);self.indicator('error',self.state)
                    try:process.stdin.write('ready\n');process.stdin.flush()
                    except OSError:break
            if self.enabled and process is self.process:
                self.state='Listener stopped. Check microphone access and restart listening.'
                if process.poll() is None:process.terminate()
        threading.Thread(target=listen,daemon=True).start()
    def stop(self):
        self.enabled=False
        if self.overlay:
            try:self.overlay.stdin.close()
            except OSError:pass
            self.overlay=None
        if self.process and self.process.poll() is None:self.process.terminate()
        self.process=None;self.state='Off'
    def disable(self):
        self.stop();self.flag.unlink(missing_ok=True)
