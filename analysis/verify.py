"""Independent arithmetic checks of saved predictions, without refitting."""
from pathlib import Path
import json,hashlib
import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/2026-12-02'
df=pd.read_parquet(OUT/'features.parquet');p=json.loads((OUT/'primary.json').read_text())
g=df.groupby('treatment_flg').target.agg(['sum','count','mean','var'])
delta=g.loc[1,'mean']-g.loc[0,'mean'];se=np.sqrt((g['var']/g['count']).sum())
assert abs(delta-p['delta'])<1e-12 and abs(se-p['se'])<1e-12
held=pd.read_csv(OUT/'heldout_predictions.csv',dtype={'client_id':str});final=json.loads((OUT/'final_result.json').read_text())
phi=held.m1-held.m0+2*held.t*(held.y-held.m1)-2*(1-held.t)*(held.y-held.m0)
assert np.allclose(phi,held.phi)
v=held.selected*phi;d=(held.selected-held.reference)*phi
assert abs(v.mean()-final['gain']['estimate'])<1e-12
assert abs(d.mean()-final['difference_vs_rule']['estimate'])<1e-12
boot=np.load(OUT/'bootstrap.npy');assert boot.shape==(500,2)
assert np.allclose(np.quantile(boot[:,1],[.025,.975]),final['bootstrap_paired_ci'])
split=pd.read_csv(OUT/'split.csv',dtype={'client_id':str});assert split.client_id.is_unique
assert set(held.client_id)==set(split.loc[split.split=='final','client_id'])
locked=json.loads((OUT/'selection_lock.json').read_text())
assert hashlib.sha256((OUT/'models.joblib').read_bytes()).hexdigest()==locked['model_sha256']
actual=held.selected.sum();assert actual==int(np.floor(final['selection']['budget']*len(held)))
policies=pd.read_csv(OUT/'heldout_policies.csv')
for row in policies.itertuples():
    order=np.lexsort((held.client_id.to_numpy(),-held[row.model].to_numpy()))
    mask=np.zeros(len(held));mask[order[:int(np.floor(row.budget*len(held)))]]=1
    assert abs((mask*phi).mean()-row.estimate)<1e-12
result={'status':'PASS','checks':['primary counts and uncertainty','AIPW independently reconstructed','paired policy difference','bootstrap quantiles','split isolation','locked model digest','exact budget coverage','all 24 heldout policy values'],'no_refit':True}
(OUT/'independent_acceptance.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
