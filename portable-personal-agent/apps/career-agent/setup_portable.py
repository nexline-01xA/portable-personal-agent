"""Install optional runtime dependencies into this portable folder."""
import subprocess
import sys
from pathlib import Path
import setup_ai
import setup_ollama
import setup_voice

ROOT=Path(__file__).resolve().parent
def main():
    subprocess.run([sys.executable,'-m','pip','install','--target',str(ROOT/'vendor'),'pywinauto==0.6.9','comtypes==1.5.0','pypdf==6.21.4','yt-dlp==2026.12.6'],check=True)
    setup_voice.main()
    setup_ai.ROOT.mkdir(parents=True,exist_ok=True);setup_ai.download(setup_ai.ASSETS[1])
    setup_ollama.main()
    print('Setup complete. Start-Personal-Agent.cmd opens the assistant.')
if __name__=='__main__':main()
