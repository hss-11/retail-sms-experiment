"""Bounded, resumable HTTP ranges; verify published digest before accepting archive."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import hashlib, json, os, time, urllib.request

ROOT=Path(__file__).resolve().parent
URL='https://sklift.s3.eu-west-2.amazonaws.com/purchases.csv.gz'
EXPECTED='48d2de13428e24e8b61d66fef02957a8'
CHUNK=8*1024*1024

def main():
    target=ROOT/'data/raw/purchases.csv.gz'
    if target.exists():
        with target.open('rb') as f: assert hashlib.file_digest(f,'md5').hexdigest()==EXPECTED
        print('Already verified');return
    with urllib.request.urlopen(urllib.request.Request(URL,method='HEAD'),timeout=40) as r:
        size=int(r.headers['Content-Length'])
    folder=ROOT/'data/download_parts';folder.mkdir(parents=True,exist_ok=True)
    def fetch(i):
        start=i*CHUNK;end=min(size,start+CHUNK)-1;dest=folder/f'{i:04d}.bin'
        if dest.exists() and dest.stat().st_size==end-start+1:return i
        for attempt in range(6):
            try:
                partial=dest.with_suffix('.part')
                offset=partial.stat().st_size if partial.exists() else 0
                if offset==end-start+1:
                    os.replace(partial,dest);return i
                assert offset<end-start+1
                req=urllib.request.Request(URL,headers={'Range':f'bytes={start+offset}-{end}'})
                with urllib.request.urlopen(req,timeout=90) as response:
                    assert response.status==206
                    assert response.headers['Content-Range']==f'bytes {start+offset}-{end}/{size}'
                    with partial.open('ab') as out:
                        while block:=response.read(64*1024):out.write(block)
                assert dest.with_suffix('.part').stat().st_size==end-start+1
                os.replace(dest.with_suffix('.part'),dest);return i
            except Exception:
                if attempt==5:raise
                time.sleep(attempt+1)
    count=(size+CHUNK-1)//CHUNK;print('Download bytes',size,'chunks',count,flush=True)
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures=[pool.submit(fetch,i) for i in range(count)]
        for done,_ in enumerate(as_completed(futures),1):
            _.result()
            if done%8==0 or done==count:print('Verified ranges',done,'/',count,flush=True)
    md5=hashlib.md5();sha=hashlib.sha256();assembled=target.with_suffix('.assembled')
    with assembled.open('wb') as out:
        for i in range(count):
            with (folder/f'{i:04d}.bin').open('rb') as part:
                while block:=part.read(1024*1024):out.write(block);md5.update(block);sha.update(block)
    assert assembled.stat().st_size==size and md5.hexdigest()==EXPECTED
    os.replace(assembled,target)
    record={'file':target.name,'url':URL,'bytes':size,'md5':md5.hexdigest(),'sha256':sha.hexdigest()}
    (ROOT/'data/purchases.csv.gz.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print('Full history verified',size,flush=True)

if __name__=='__main__':main()
