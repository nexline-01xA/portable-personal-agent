"""Install the isolated speech runtime and a pretrained multilingual model."""
import subprocess
import sys
import venv
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    runtime=ROOT/'tools/speech-runtime'
    executable=runtime/'Scripts/python.exe'
    if not executable.exists():venv.EnvBuilder(with_pip=True).create(runtime)
    subprocess.run([str(executable),'-m','pip','install','-r',str(ROOT/'speech-requirements.txt')],check=True)
    subprocess.run([str(executable),'-c',"from huggingface_hub import snapshot_download; snapshot_download(repo_id='Systran/faster-whisper-small',revision='536b0662742c02347bc0e980a01041f333bce120',allow_patterns=['model.bin','config.json','tokenizer.json','vocabulary.txt'],local_dir="+repr(str(ROOT/'tools/speech/whisper-small'))+")"],check=True)
    import urllib.request,zipfile
    folder=ROOT/'tools/speech'
    if not (folder/'vosk-model-small-en-us-0.15/am/final.mdl').exists():
        archive=folder/'wake-model.zip'
        urllib.request.urlretrieve('https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip',archive)
        with zipfile.ZipFile(archive) as z:
            if any(not (folder/n).resolve().is_relative_to(folder.resolve()) for n in z.namelist()):raise ValueError('Invalid model archive')
            z.extractall(folder)
    print('Whisper Small multilingual is ready. Restart Waypoint.')
if __name__=='__main__':main()
