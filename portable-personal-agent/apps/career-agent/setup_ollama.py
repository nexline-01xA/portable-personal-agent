"""Pinned official portable runtime. No installer or Windows security changes."""
import hashlib
import shutil
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path

ROOT=Path(__file__).resolve().parent/'tools/ollama'
URL='https://github.com/ollama/ollama/releases/download/v0.40.19/ollama-windows-amd64.zip'
SHA='0114b9f103d783b96f14390cf7f11d0fa360040b3ee9941f370fdee503cca308'
SIZE=1718318809

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    ROOT.mkdir(parents=True,exist_ok=True);archive=ROOT/'runtime.zip';parts=ROOT/'parts';parts.mkdir(exist_ok=True)
    if not archive.exists() or digest(archive)!=SHA:
        chunk=16*1024*1024;count=(SIZE+chunk-1)//chunk
        def fetch(i):
            start=i*chunk;end=min(SIZE-1,start+chunk-1);p=parts/f'{i:04d}'
            if p.exists() and p.stat().st_size==end-start+1:return
            subprocess.run(['curl.exe','-L','--fail','--silent','--show-error','--retry','3','--connect-timeout','20','--max-time','180','--range',f'{start}-{end}','-o',str(p),URL],check=True)
            if p.stat().st_size!=end-start+1:raise ValueError('Incomplete runtime download')
        with ThreadPoolExecutor(max_workers=4) as pool:
            for n,f in enumerate(as_completed([pool.submit(fetch,i) for i in range(count)]),1):
                f.result()
                if n%8==0:print(f'Runtime: {n}/{count} chunks',flush=True)
        with archive.open('wb') as dst:
            for i in range(count):
                with (parts/f'{i:04d}').open('rb') as src:shutil.copyfileobj(src,dst)
        if digest(archive)!=SHA:raise ValueError('Runtime checksum mismatch; nothing extracted')
    target=(ROOT/'runtime').resolve()
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            p=(target/entry.filename).resolve()
            if not p.is_relative_to(target):raise ValueError('Unsafe archive')
            # CPU-only deployment keeps GPU libraries out of this 8 GB laptop installation.
            if any(x in entry.filename.lower() for x in ['cuda','rocm','vulkan','mlx']):continue
            z.extract(entry,target)
    print('Official runtime checksum verified; CPU files extracted.',flush=True)

if __name__=='__main__':main()
