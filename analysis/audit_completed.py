"""Independent review of alignment, predictions, policy selection and OOF aggregates; no fits."""
import os
os.environ['OMP_NUM_THREADS']='4'
from pathlib import Path
import sys,json,hashlib
import numpy as np
import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from integrity import sha,check_completed

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/2026-12-02';AUD=ROOT/'audit/2026-12-03';AUD.mkdir(parents=True,exist_ok=True)
check_completed(OUT,ROOT/'analysis/config.json')
df=pd.read_csv(OUT/'features.csv',dtype={'client_id':str});held=pd.read_csv(OUT/'heldout_predictions.csv',dtype={'client_id':str})
split=pd.read_csv(OUT/'split.csv',dtype={'client_id':str});config=json.loads((ROOT/'analysis/config.json').read_text());seed=config['seed']
if not(df.client_id.is_unique and held.client_id.is_unique and split.client_id.is_unique):raise ValueError('Duplicate identity')
truth=df.set_index('client_id').loc[held.client_id]
np.testing.assert_array_equal(truth.target,held.y);np.testing.assert_array_equal(truth.treatment_flg,held.t)
dev,rest=train_test_split(np.arange(len(df)),test_size=.4,stratify=df.treatment_flg,random_state=seed)
val,test=train_test_split(rest,test_size=.5,stratify=df.treatment_flg.to_numpy()[rest],random_state=seed+1)
for idx,label in [(dev,'dev'),(val,'validation'),(test,'final')]:
    if set(df.client_id.iloc[idx])!=set(split.loc[split.split==label,'client_id']):raise ValueError('Split mismatch')
bundle=joblib.load(OUT/'models.joblib');models=bundle['models'];features=bundle['features']
if any(x in features for x in config['excluded']):raise ValueError('Excluded feature present')
X=truth[features].to_numpy(float)
errors={}
for name,model in models.items():
    actual=model.predict(X) if name=='dr' else model.predict_proba(X)[:,1]
    column='DR' if name=='dr' else name
    np.testing.assert_allclose(actual,held[column],rtol=1e-10,atol=1e-12)
    errors[column]=float(np.max(abs(actual-held[column])))
np.testing.assert_allclose(held.m1-held.m0,held['T'],atol=1e-12)
def top(s,ids,q):
    a=np.zeros(len(ids));a[np.lexsort((ids,-np.asarray(s)))[:int(np.floor(len(ids)*q))]]=1;return a
locked=json.loads((OUT/'selection_lock.json').read_text());rows=pd.read_csv(OUT/'validation_policies.csv');best=rows.loc[rows.low.idxmax()]
if best.model!=locked['chosen']['model'] or best.budget!=locked['chosen']['budget']:raise ValueError('Selection mismatch')
q=locked['chosen']['budget'];refs=rows[(rows.model.isin(['frequency','value']))&(rows.budget==q)]
if q and refs.loc[refs.low.idxmax(),'model']!=locked['reference']:raise ValueError('Reference mismatch')
np.testing.assert_array_equal(held.selected,top(held[best.model],held.client_id.to_numpy(),q) if q else np.zeros(len(held)))
np.testing.assert_array_equal(held.reference,top(held[locked['reference']],held.client_id.to_numpy(),q) if q else np.zeros(len(held)))
oof=np.load(OUT/'oof.npz');np.testing.assert_array_equal(oof['dev'],dev)
t=df.treatment_flg.to_numpy()[dev];y=df.target.to_numpy()[dev];reported=json.loads((OUT/'precision_comparison.json').read_text())
for kind,row in zip(['linear','hgb'],reported[1:]):
    m0,m1=oof[kind].T;score=m1-m0+2*t*(y-m1)-2*(1-t)*(y-m0)
    np.testing.assert_allclose([score.mean(),score.std(ddof=1)/np.sqrt(len(score))],[row['estimate'],row['se']],rtol=1e-12)
# The 500 saved resamples can be regenerated independently without any model work.
rng=np.random.default_rng(seed);boot=np.load(OUT/'bootstrap.npy');phi=held.phi.to_numpy();a=held.selected.to_numpy();b=held.reference.to_numpy()
for row in boot:
    ii=rng.integers(0,len(held),len(held));np.testing.assert_allclose(row,[(a*phi)[ii].mean(),((a-b)*phi)[ii].mean()],atol=1e-12)
hashes={name:sha(OUT/name) for name in ['features.csv','features.parquet','split.csv','models.joblib','oof.npz','validation_policies.csv','heldout_predictions.csv','bootstrap.npy','final_result.json']}
(OUT/'reviewed_input_hashes.json').write_text(json.dumps(hashes,indent=2),encoding='utf-8')
result={'status':'PASS','model_prediction_max_abs_error':errors,'original_rows_labels_and_split':'PASS','policy_and_reference_masks':'PASS','validation_selection':'PASS','crossfit_aggregate_recalculation':'PASS','all_500_bootstrap_draws':'PASS','new_model_fits':0,'note':'Fold models were not saved: historical fit exclusion supported by code/fit logs, not independently reconstructible from OOF predictions alone.'}
(AUD/'alignment_and_models.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
