"""Verify the aggregate-only release using checksums over LF-normalized text."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]

def check_public_snapshot():
    manifest = json.loads((ROOT/'release_checksums.json').read_text(encoding='utf-8'))
    for name, expected in manifest.items():
        contents = (ROOT/name).read_bytes().replace(b'\r\n', b'\n')
        if hashlib.sha256(contents).hexdigest() != expected:
            raise ValueError(f'Published result has changed: {name}')

if __name__ == '__main__':
    check_public_snapshot()
    print('Published dashboard inputs verified.')
