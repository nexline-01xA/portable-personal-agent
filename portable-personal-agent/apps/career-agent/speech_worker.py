"""Isolated Whisper worker: JSON lines in/out; no network during recognition."""
import base64
import json
import sys
from pathlib import Path
import numpy as np
from faster_whisper import WhisperModel

ROOT=Path(__file__).resolve().parent
model=None
for line in sys.stdin:
    try:
        body=json.loads(line)
        pcm=base64.b64decode(body['audio'],validate=True)
        samples=np.frombuffer(pcm,dtype='<i2').astype(np.float32)/32768.0
        if np.sqrt(np.mean(samples*samples))<0.003:
            print(json.dumps({'text':'','confidence':None,'needs_review':True,'message':'No clear speech detected. Move closer to the microphone.'}),flush=True)
            continue
        if model is None:
            model=WhisperModel(str(ROOT/'tools/speech/whisper-small'),device='cpu',compute_type='int8',cpu_threads=4,local_files_only=True)
        segments,info=model.transcribe(samples,beam_size=5,temperature=0,condition_on_previous_text=False,word_timestamps=True,vad_filter=True,vad_parameters={'min_silence_duration_ms':500},language=body.get('language'),initial_prompt='Waypoint, Chrome, WhatsApp, Notepad, Google, interview, resume.')
        segments=list(segments)
        text=' '.join(s.text.strip() for s in segments).strip()
        words=[w for s in segments for w in (s.words or [])]
        confidence=sum(w.probability for w in words)/len(words) if words else None
        uncertain=not words or confidence<.65 or any(s.avg_logprob < -1 or s.no_speech_prob>.6 for s in segments)
        print(json.dumps({'text':text,'confidence':round(float(confidence),3) if confidence is not None else None,'needs_review':bool(uncertain),'language':info.language,'engine':'Whisper Small multilingual (CPU int8)','seconds':len(pcm)/32000,'message':'Review the transcript before sending.' if text else 'No speech detected. Try again.'}),flush=True)
    except Exception as exc:
        print(json.dumps({'error':'Speech recognition failed: '+str(exc)}),flush=True)

