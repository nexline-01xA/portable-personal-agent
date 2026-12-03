"""Offline Whisper recognition in an isolated dependency environment."""
import atexit
import base64
import json
import queue
import subprocess
import threading
from pathlib import Path

ROOT=Path(__file__).resolve().parent
class LocalSpeech:
    def __init__(self):
        self.lock=threading.Lock();self.process=None;self.log=None
        self.python=ROOT/'tools/speech-runtime/Scripts/python.exe'
        self.folder=ROOT/'tools/speech/whisper-small'
        atexit.register(self.close)
    def status(self):
        return {'installed':self.python.is_file() and all((self.folder/f).is_file() for f in ('model.bin','config.json','tokenizer.json')),'engine':'Whisper Small multilingual (CPU int8)','max_seconds':30}
    def close(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            try:self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:self.process.kill();self.process.wait()
        self.process=None
        if self.log:self.log.close();self.log=None
    def transcribe(self,body):
        if not isinstance(body,dict) or body.get('sample_rate')!=16000 or body.get('format')!='pcm_s16le':raise ValueError('Expected 16 kHz mono PCM16 audio')
        encoded=body.get('audio')
        if not isinstance(encoded,str) or len(encoded)>1_300_000:raise ValueError('Audio must be at most 30 seconds')
        try:pcm=base64.b64decode(encoded,validate=True)
        except Exception as exc:raise ValueError('Invalid audio encoding') from exc
        if len(pcm)<3200 or len(pcm)>960000 or len(pcm)%2:raise ValueError('Record between 0.1 and 30 seconds of audio')
        if not self.status()['installed']:raise ValueError('Run Setup-Voice.cmd to install Whisper recognition.')
        language=body.get('language')
        if language not in (None,'en','hi'):raise ValueError('Choose automatic, English, or Hindi recognition')
        with self.lock:
            if not self.process or self.process.poll() is not None:
                self.close();(ROOT/'data').mkdir(exist_ok=True)
                self.log=(ROOT/'data/speech-worker.log').open('a',encoding='utf-8')
                self.process=subprocess.Popen([str(self.python),'-u',str(ROOT/'speech_worker.py')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                self.process.stdin.write(json.dumps({'audio':encoded,'language':language})+'\n');self.process.stdin.flush()
                output=queue.Queue();stream=self.process.stdout
                threading.Thread(target=lambda:output.put(stream.readline()),daemon=True).start()
                raw=output.get(timeout=120)
                if not raw:raise ValueError('Speech engine stopped unexpectedly. Try again.')
                result=json.loads(raw)
                if result.get('error'):raise ValueError(result['error'])
                return result
            except queue.Empty:
                self.close();raise ValueError('Speech recognition timed out. Try a shorter recording.') from None
            except (OSError,json.JSONDecodeError):
                self.close();raise ValueError('Speech engine could not respond. Try again.') from None
