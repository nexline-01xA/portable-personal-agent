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
SAMPLE_RATE=16000
WAKE_PHRASES=('okay waypoint','ok waypoint')
recognizer=KaldiRecognizer(model,16000,json.dumps([*WAKE_PHRASES,'[unk]']))
validator=KaldiRecognizer(model,16000)
validator.SetWords(True)
audio=queue.Queue(maxsize=100)
capture_rate=SAMPLE_RATE
capture_channels=1
def normalize(text):
    return ' '.join(re.findall(r'[a-z0-9]+',text.casefold()))
def has_wake_phrase(text):
    words=normalize(text)
    return any(words==phrase or words.startswith(phrase+' ') for phrase in WAKE_PHRASES)
def confirms_wake(frames,candidate=False):
    # Confirm the complete phrase with normal English recognition. The grammar
    # can miss the phrase when its trailing [unk] token wins, so it is only a
    # candidate detector; neither "W" nor bare "Waypoint" can activate it.
    validator.Reset()
    for frame in frames:validator.AcceptWaveform(frame)
    result=json.loads(validator.FinalResult())
    words=normalize(result.get('text','')).split()
    if len(words)<2 or words[0] not in {'okay','ok'}:return False,''
    if words[1]=='waypoint':return True,' '.join(words)
    # The small English model sometimes spells the name as two words. Accept
    # that spelling only when the constrained recognizer also heard the full
    # two-word wake phrase.
    if candidate and len(words)>2 and words[1:3]==['way','point']:return True,' '.join(words)
    return False,''
def receive(data,frames,timing,status):
    try:
        samples=np.frombuffer(data,dtype='<i2')
        if capture_channels>1 and samples.size:
            channels=samples.reshape(-1,capture_channels)
            energy=np.mean(channels.astype(np.float32)**2,axis=0)
            samples=channels[:,int(np.argmax(energy))]
        if capture_rate!=SAMPLE_RATE and samples.size:
            count=max(1,round(samples.size*SAMPLE_RATE/capture_rate))
            samples=np.interp(np.linspace(0,samples.size-1,count),np.arange(samples.size),samples).astype('<i2')
        audio.put_nowait(samples.tobytes())
    except queue.Full:pass
device=sd.query_devices(kind='input')
capture_rate=int(round(device['default_samplerate'])) if device else SAMPLE_RATE
capture_channels=2 if device and int(device['max_input_channels'])>=2 else 1
if capture_rate<8000 or capture_rate>192000:capture_rate=SAMPLE_RATE
print(f'Opening {capture_channels}-channel microphone at {capture_rate} Hz; resampling locally to {SAMPLE_RATE} Hz.',file=__import__('sys').stderr,flush=True)
with sd.RawInputStream(samplerate=capture_rate,blocksize=max(1,capture_rate//10),channels=capture_channels,dtype='int16',callback=receive):
    print('READY',flush=True)
    preroll=deque(maxlen=30)
    utterance=deque(maxlen=120)
    noise_floor=0.0005
    while True:
        data=audio.get()
        preroll.append(data)
        utterance.append(data)
        final=recognizer.AcceptWaveform(data)
        result=json.loads(recognizer.Result() if final else recognizer.PartialResult())
        text=result.get('text',result.get('partial',''))
        if not final and not text:
            level=float(np.sqrt(np.mean((np.frombuffer(data,dtype='<i2').astype(float)/32768)**2)))
            noise_floor=max(0.0002,min(0.04,noise_floor*.97+level*.03))
        # Partial Vosk hypotheses can briefly guess the wake word from a
        # single initial sound. Trigger only after a finalized utterance.
        if not final:continue
        candidate_audio=list(utterance);utterance.clear()
        confirmed,confirmed_text=confirms_wake(candidate_audio,has_wake_phrase(text))
        if not confirmed:continue
        print(json.dumps({'event':'listening'}),flush=True)
        winsound.Beep(880,150)
        # Keep audio captured with the wake phrase so a command spoken in the
        # same breath is not clipped. Whisper removes the phrase before routing.
        chunks=candidate_audio;preroll.clear();started=time.monotonic();last=started;heard=len(confirmed_text.split())>2
        command_threshold=max(.0015,min(.012,noise_floor*2.2))
        max_capture=max(4,30-len(candidate_audio)*.1)
        while time.monotonic()-started<max_capture:
            data=audio.get(timeout=5);chunks.append(data)
            rms=float(np.sqrt(np.mean((np.frombuffer(data,dtype='<i2').astype(float)/32768)**2)))
            if rms>command_threshold:heard=True;last=time.monotonic()
            if heard and time.monotonic()-last>1.8:break
            if not heard and time.monotonic()-started>15:break
        print(json.dumps({'audio':base64.b64encode(b''.join(chunks)).decode(),'sample_rate':16000,'format':'pcm_s16le','language':'en'}),flush=True)
        sys_reply=__import__('sys').stdin.readline()
        if not sys_reply:break
        print(json.dumps({'event':'idle'}),flush=True)
        preroll.clear()
        recognizer.Reset()
        while not audio.empty():audio.get_nowait()
