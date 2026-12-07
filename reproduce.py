"""Run the published experiment code in a fresh local directory (Python 3.11+)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, required=True, help='directory containing the five original gzip files')
    parser.add_argument('--work', type=Path, required=True, help='new directory, created by this command')
    parser.add_argument('--ml-python', default=sys.executable, help='Python with the model dependencies')
    parser.add_argument('--extensions', action='store_true', help='also run development stability and both ablations')
    args = parser.parse_args()
    work = args.work.resolve()
    manifest = json.loads((ROOT/'data/manifest.json').read_text(encoding='utf-8'))
    for entry in manifest:
        if digest(args.raw/entry['file']) != entry['sha256']:
            raise ValueError(f"Input digest mismatch: {entry['file']}")
    work.mkdir(parents=True, exist_ok=False)
    raw = work/'data/raw'
    raw.mkdir(parents=True)
    for entry in manifest:
        source = (args.raw/entry['file']).resolve()
        try:
            os.link(source, raw/source.name)
        except OSError:
            shutil.copyfile(source, raw/source.name)
    inputs = [ROOT/'profile_full.py', ROOT/'data/manifest.json', ROOT/'analysis/config.json',
              *(ROOT/'analysis').glob('*.py')]
    if args.extensions:
        inputs.extend((ROOT/'extensions').glob('*/*.py'))
        inputs.extend((ROOT/'extensions').glob('*/protocol.json'))
    for p in inputs:
        dest = work/p.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p,dest)
    def run(script, python=sys.executable):
        subprocess.run([python,str(work/script)], cwd=work, check=True)
    run('profile_full.py')
    run('analysis/prepare.py')
    run('analysis/analyze.py', args.ml_python)
    run('analysis/verify.py')
    out = work/'results/2026-12-02'
    names = ['analysis_freeze.json','primary.json','selection_lock.json','final_result.json',
             'heldout_predictions.csv','bootstrap.npy','independent_acceptance.json']
    (out/'artifact_hashes.json').write_text(json.dumps({n:digest(out/n) for n in names},indent=2))
    run('analysis/audit_completed.py', args.ml_python)
    run('analysis/audit_raw_lineage.py')
    if args.extensions:
        run('analysis/development_stability.py', args.ml_python)
        run('analysis/business_eda.py')
        base = work/'extensions/robust_targeting_v1'
        run('extensions/robust_targeting_v1/run.py', args.ml_python)
        run('extensions/robust_targeting_v1/verify.py', args.ml_python)
        hashes={p.relative_to(base).as_posix():digest(p) for p in base.rglob('*')
                if p.is_file() and p.suffix in {'.py','.json','.npz','.csv','.joblib'}}
        (base/'closure.json').write_text(json.dumps({'hashes_recorded_at_close':hashes},indent=2))
        run('extensions/sequence_v1/prepare.py')
        run('extensions/sequence_v1/run.py', args.ml_python)
        run('extensions/sequence_v1/verify.py', args.ml_python)
    print(f'Local replay artifacts: {work}')

if __name__ == '__main__':
    main()
