from pathlib import Path
import json,subprocess,sys
from integrity import check_completed,refuse_preparation,sha

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/2026-12-02';AUD=ROOT/'audit/2026-12-03'
before={n:sha(OUT/n) for n in ['features.csv','features.parquet','models.joblib','final_result.json']}
run=subprocess.run([sys.executable,str(ROOT/'analysis/prepare.py')],capture_output=True)
assert run.returncode!=0 and b'Run is locked' in run.stderr
assert before=={n:sha(OUT/n) for n in before}
fixture=AUD/'guard_fixture';fixture.mkdir(exist_ok=True)
config=fixture/'config.json';config.write_text('{}')
for n in ['features.parquet','split.csv']:(fixture/n).write_text('original')
(fixture/'completed.json').write_text(json.dumps({'config_sha256':sha(config)}))
(fixture/'analysis_freeze.json').write_text(json.dumps({'features_sha256':sha(fixture/'features.parquet'),'split_sha256':sha(fixture/'split.csv')}))
(fixture/'artifact_hashes.json').write_text('{}')
check_completed(fixture,config)
(fixture/'features.parquet').write_text('tampered')
try:check_completed(fixture,config)
except RuntimeError:pass
else:raise AssertionError('Corruption went undetected')
(AUD/'guard_tests.json').write_text(json.dumps({'prepare_refuses_locked_run':'PASS','real_inputs_unchanged':'PASS','tamper_detection_fixture':'PASS'},indent=2))
print('PASS: locked preparation refused, original data unchanged, tampered fixture rejected')
