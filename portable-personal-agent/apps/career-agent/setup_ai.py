"""Download portable local AI from official releases; verify both SHA-256 hashes."""
import hashlib
import urllib.request
import zipfile
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed

ROOT=Path(__file__).resolve().parent/'tools'/'local-ai'
ASSETS=[
 ('runtime.zip','https://github.com/ggml-org/llama.cpp/releases/download/b11865/llama-b11865-bin-win-cpu-x64.zip','06be7290f2e86aec5e86bdc8afda50c211163b30c89d3e01726bfb3fc32552a4'),
 ('model.gguf','https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf','6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e')]

def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for data in iter(lambda:f.read(1024*1024),b''):h.update(data)
 return h.hexdigest()

def download(asset):
 name,url,expected=asset;target=ROOT/name
 if target.exists() and digest(target)==expected:print(name,'already verified',flush=True);return
 partial=target.with_suffix(target.suffix+'.part')
 print('Downloading',name,'(resumable)',flush=True)
 if name=='model.gguf':
  total=1117320736;chunk_size=8*1024*1024;parts=ROOT/'chunks';parts.mkdir(exist_ok=True)
  url='https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf?download=true'
  def piece(i):
   start=i*chunk_size;end=min(total-1,start+chunk_size-1);dest=parts/f'{i:04d}.part'
   if dest.exists() and dest.stat().st_size==end-start+1:return dest
   subprocess.run(['curl.exe','--location','--fail','--silent','--show-error','--retry','2','--connect-timeout','20','--max-time','90','--range',f'{start}-{end}','--output',str(dest),url],check=True)
   if dest.stat().st_size!=end-start+1:raise ValueError('Incomplete model chunk '+str(i))
   return dest
  count=(total+chunk_size-1)//chunk_size
  with ThreadPoolExecutor(max_workers=6) as pool:
   futures=[pool.submit(piece,i) for i in range(count)]
   for done,_ in enumerate(as_completed(futures),1):
    _.result()
    if done%16==0:print(f'Model download: {done}/{count} chunks',flush=True)
  with partial.open('wb') as dst:
   for i in range(count):
    with (parts/f'{i:04d}.part').open('rb') as src:
     for data in iter(lambda:src.read(1024*1024),b''):dst.write(data)
 else:
  subprocess.run(['curl.exe','--location','--fail','--silent','--show-error','--retry','3','--connect-timeout','30','--max-time','900','--continue-at','-','--output',str(partial),url],check=True)
 if digest(partial)!=expected:raise ValueError(name+' checksum mismatch; refusing to install')
 partial.replace(target);print(name,'verified',flush=True)

def main():
 ROOT.mkdir(parents=True,exist_ok=True)
 with ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(download,ASSETS))
 target=(ROOT/'runtime').resolve()
 with zipfile.ZipFile(ROOT/'runtime.zip') as archive:
  for item in archive.infolist():
   if not (target/item.filename).resolve().is_relative_to(target):raise ValueError('Unsafe archive path')
  archive.extractall(target)
 print('Local AI ready. No cloud key or subscription required.',flush=True)

if __name__=='__main__':main()
