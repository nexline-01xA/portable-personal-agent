"""Lifecycle of the explicitly enabled native microphone listener."""
import atexit,json,subprocess,threading,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
class WakeService:
    def __init__(self,desktop):
        self.overlay=None;self.desktop=desktop;self.process=None;self.state='Off';self.enabled=False
        self.flag=ROOT/'data/wake-enabled';atexit.register(self.stop)
    def indicator(self,state):
        try:
            if not self.overlay or self.overlay.poll() is not None:
                self.overlay=subprocess.Popen([sys.executable,'-u',str(ROOT/'listening_overlay.py')],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self.overlay.stdin.write(json.dumps({'state':state})+'\n');self.overlay.stdin.flush()
        except OSError:pass
    def start(self):
        if self.process and self.process.poll() is None:return
        self.flag.parent.mkdir(exist_ok=True);self.flag.write_text('enabled')
        self.enabled=True;self.state='Starting microphone'
        self.process=subprocess.Popen([str(ROOT/'tools/speech-runtime/Scripts/python.exe'),'-u',str(ROOT/'wake_listener.py')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        process=self.process
        def listen():
            for line in process.stdout:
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
                    result=self.desktop.speech.transcribe(payload);text=result.get('text','').strip()
                    if text.lower().rstrip('.!?') in ('stop listening','stop voice assistant'):
                        self.disable();return
                    if text and not result.get('needs_review'):
                        response=self.desktop.command(text.rstrip('.!?'));self.state='Waiting for review in Waypoint' if response.get('status')=='pending' else 'Listening for Hey Waypoint or Hey Computer'
                    else:
                        self.desktop.remember('This computer','Voice input',{'result':{'message':'Please repeat or type this uncertain transcript: '+text}});self.state='Unclear speech; say the wake phrase and repeat'
                    self.indicator('review' if self.state.startswith('Waiting') else 'unclear' if self.state.startswith('Unclear') else 'idle')
                    process.stdin.write('ready\n');process.stdin.flush()
                except Exception as exc:self.state='Voice error: '+str(exc);self.indicator('error');break
            if self.enabled:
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
