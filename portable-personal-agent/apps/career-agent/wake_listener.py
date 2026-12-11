"""Visible Windows wake listener. Audio stays local and is discarded after processing."""
import base64,json,queue,time,winsound
from collections import deque
from pathlib import Path
import numpy as np
import sounddevice as sd
from vosk import Model,KaldiRecognizer,SetLogLevel
import os,ctypes,threading
import re
from ctypes import wintypes
def watch_parent():
    kernel=ctypes.windll.kernel32
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    handle=kernel.OpenProcess(0x100000,False,os.getppid())
    if handle:kernel.WaitForSingleObject(handle,0xffffffff);os._exit(0)
threading.Thread(target=watch_parent,daemon=True).start()
ROOT=Path(__file__).resolve().parent
SetLogLevel(-1)
model=Model(str(ROOT/'tools/speech/vosk-model-small-en-us-0.15'))
WAKE_PHRASES=('waypoint',)
recognizer=KaldiRecognizer(model,16000,json.dumps([*WAKE_PHRASES,'[unk]']))
validator=KaldiRecognizer(model,16000)
validator.SetWords(True)
audio=queue.Queue(maxsize=100)
def has_wake_phrase(text):
    words=' '.join(re.findall(r'[a-z0-9]+',text.casefold()))
    return any(words==phrase or words.startswith(phrase+' ') for phrase in WAKE_PHRASES)
def confirms_wake(frames):
    # The constrained recognizer is a fast candidate detector. Confirm with
    # Vosk's normal English model so a short sound forced into "waypoint"
    # by the wake-word grammar cannot arm the assistant.
    validator.Reset()
    for frame in frames:validator.AcceptWaveform(frame)
    result=json.loads(validator.FinalResult())
    text=' '.join(re.findall(r'[a-z0-9]+',result.get('text','').casefold()))
    if not any(text==phrase or text.startswith(phrase+' ') for phrase in WAKE_PHRASES):return False
    first=next((item for item in result.get('result',[]) if item.get('word')) ,None)
    if not first or first.get('word','').casefold()!='waypoint':return False
    return float(first.get('conf',0))>=0.65
def receive(data,frames,timing,status):
    try:audio.put_nowait(bytes(data))
    except queue.Full:pass
with sd.RawInputStream(samplerate=16000,blocksize=1600,channels=1,dtype='int16',callback=receive):
    print('READY',flush=True)
    preroll=deque(maxlen=30)
    utterance=deque(maxlen=120)
    while True:
        data=audio.get()
        preroll.append(data)
        utterance.append(data)
        final=recognizer.AcceptWaveform(data)
        result=json.loads(recognizer.Result() if final else recognizer.PartialResult())
        text=result.get('text',result.get('partial',''))
        # Partial Vosk hypotheses can briefly guess the wake word from a
        # single initial sound. Trigger only after a finalized utterance.
        if not final:continue
        candidate_audio=list(utterance);utterance.clear()
        if not has_wake_phrase(text) or not confirms_wake(candidate_audio):continue
        print(json.dumps({'event':'listening'}),flush=True)
        winsound.Beep(880,150)
        chunks=list(preroll);preroll.clear();started=time.monotonic();last=started;heard=True
        while time.monotonic()-started<25:
            data=audio.get(timeout=5);chunks.append(data)
            rms=float(np.sqrt(np.mean((np.frombuffer(data,dtype='<i2').astype(float)/32768)**2)))
            if rms>.008:heard=True;last=time.monotonic()
            if heard and time.monotonic()-last>1.8:break
            if not heard and time.monotonic()-started>8:break
        if heard:
            print(json.dumps({'audio':base64.b64encode(b''.join(chunks)).decode(),'sample_rate':16000,'format':'pcm_s16le','language':'en'}),flush=True)
            sys_reply=__import__('sys').stdin.readline()
            if not sys_reply:break
        print(json.dumps({'event':'idle'}),flush=True)
        preroll.clear()
        recognizer.Reset()
        while not audio.empty():audio.get_nowait()
