"""Fetch the five published compressed inputs and match the recorded SHA256."""
from pathlib import Path
import hashlib
import json
import shutil
import urllib.request

ROOT = Path(__file__).resolve().parent

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    dest = ROOT/'data/raw'
    dest.mkdir(parents=True,exist_ok=True)
    for entry in json.loads((ROOT/'data/manifest.json').read_text(encoding='utf-8')):
        path = dest/entry['file']
        if path.exists():
            if digest(path) != entry['sha256']:
                raise ValueError(f'Existing file differs: {path}')
        else:
            partial = path.with_suffix(path.suffix+'.part')
            with urllib.request.urlopen(entry['url'],timeout=90) as response, partial.open('wb') as out:
                shutil.copyfileobj(response,out,length=1024*1024)
            if partial.stat().st_size != entry['bytes'] or digest(partial) != entry['sha256']:
                raise ValueError(f'Download checksum mismatch: {path.name}')
            partial.replace(path)
        print(path.name,'verified',flush=True)

if __name__=='__main__':
    main()
