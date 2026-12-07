"""Fail closed if a completed run's preserved evidence changes."""
from pathlib import Path
import hashlib,json

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def check_completed(out,config):
    out=Path(out)
    meta=json.loads((out/'completed.json').read_text(encoding='utf-8'))
    if sha(config)!=meta['config_sha256']:raise RuntimeError('Frozen configuration changed')
    freeze=json.loads((out/'analysis_freeze.json').read_text(encoding='utf-8'))
    expected={'features.parquet':freeze['features_sha256'],'split.csv':freeze['split_sha256']}
    expected.update(json.loads((out/'artifact_hashes.json').read_text(encoding='utf-8')))
    if (out/'reviewed_input_hashes.json').exists():
        expected.update(json.loads((out/'reviewed_input_hashes.json').read_text(encoding='utf-8')))
    for name,value in expected.items():
        if sha(out/name)!=value:raise RuntimeError(f'Completed artifact changed: {name}')

def refuse_preparation(out):
    if any((Path(out)/name).exists() for name in ['selection_lock.json','final_evaluation_started.json','completed.json']):
        raise RuntimeError('Run is locked: refusing to overwrite features. Use a new explicitly versioned run for corrections.')
