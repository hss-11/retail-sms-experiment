"""Replay the completed development experiment from its saved models."""
from pathlib import Path
import os
os.environ['OMP_NUM_THREADS'] = '4'
import json
import sys
import joblib
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = ROOT / 'results/2026-12-02'
BASE = HERE.parent / 'robust_targeting_v1'
sys.path.insert(0, str(ROOT / 'analysis'))
from integrity import check_completed, sha

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))

def read_customers(path):
    return pd.read_csv(path, dtype={'client_id': str}).set_index('client_id', verify_integrity=True)

def verify():
    check_completed(OLD, ROOT/'analysis/config.json')
    record = read_json(HERE/'complete.json')
    assert record['protocol_sha256'] == sha(HERE/'protocol.json')
    assert record['feature_sha256'] == sha(HERE/'sequence_features.csv')
    splits = read_customers(OLD/'split.csv')
    dev = splits.index[splits.split == 'dev']
    seq = read_customers(HERE/'sequence_features.csv')
    assert set(seq.index) == set(dev)
    frame = read_customers(OLD/'features.csv').loc[dev].join(seq, validate='one_to_one')
    raw = read_customers(ROOT/'data/raw/uplift_train.csv.gz').loc[dev]
    meta = read_json(HERE/'features.json')
    base_cols = read_json(BASE/'input_manifest.json')['columns']
    sets = {'F1':base_cols + meta['F1_added'], 'F2':base_cols + meta['F1_added'] + meta['F2_added']}
    estimates = pd.read_csv(HERE/'comparisons.csv').set_index(['fold','left','right'],verify_integrity=True)
    values = pd.read_csv(HERE/'values.csv').set_index(['fold','method'],verify_integrity=True)
    seen = set()
    for fold in range(3):
        original = BASE/f'fold_{fold}'
        p = np.load(original/'predictions.npz')
        evaluation = np.load(HERE/f'eval_{fold}.npz')
        ids = evaluation['ids']
        np.testing.assert_array_equal(ids, p['client_id'])
        roles = np.load(original/'roles.npz')
        np.testing.assert_array_equal(ids, dev[roles['test']].to_numpy())
        assert seen.isdisjoint(ids) and set(ids).isdisjoint(dev[roles['train']])
        seen.update(ids)
        x = frame.loc[ids]
        t, y = raw.loc[ids,'treatment_flg'].to_numpy(), raw.loc[ids,'target'].to_numpy()
        np.testing.assert_array_equal(t,p['t'])
        np.testing.assert_array_equal(y,p['y'])
        phi = p['m1']-p['m0'] + 2*np.where(t==1,y-p['m1'],p['m0']-y)
        ipw = 2*(2*t-1)*y
        scores = {'F0':p['m1']-p['m0']}
        models = joblib.load(HERE/f'models_{fold}.joblib')
        for name, cols in sets.items():
            z = x[cols].to_numpy(float)
            scores[name] = models[name+'_1'].predict_proba(z)[:,1]-models[name+'_0'].predict_proba(z)[:,1]
        selections = {}
        for name, score in scores.items():
            np.testing.assert_allclose(score,evaluation[name],atol=1e-12,rtol=0)
            table = pd.DataFrame({'id':ids,'score':score})
            chosen = table.sort_values(['score','id'],ascending=[False,True]).index[:len(ids)//2]
            mask = table.index.isin(chosen)
            selections[name] = mask.astype(int)
            row = values.loc[(fold,name)]
            assert mask.sum()==row.contacts and row.short_contacts==x.short_tail.to_numpy()[mask].sum()
            np.testing.assert_allclose([1000*np.mean(mask*phi),1000*np.mean(mask*ipw)],[row.gain_per_1000,row.ipw_per_1000],atol=1e-10)
        for left,right in [('F2','F1'),('F1','F0'),('F2','F0')]:
            change = selections[left]-selections[right]
            row = estimates.loc[(fold,left,right)]
            v=1000*change*phi
            radius=1.96*v.std(ddof=1)/np.sqrt(len(v))
            assert (change==1).sum()==row.swapped_in and (change==-1).sum()==row.swapped_out
            np.testing.assert_allclose([v.mean(),v.mean()-radius,v.mean()+radius,1000*np.mean(change*ipw)],
                                       [row.estimate,row.low,row.high,row.ipw],atol=1e-10)
    assert seen==set(dev) and len(values)==len(estimates)==9
    result = {'status':'PASS','development_customers':len(seen),'replayed_new_models':12,
              'policy_values_verified':9,'paired_intervals_verified':9,'new_fits_during_review':0,
              'protocol_sha256':record['protocol_sha256']}
    (HERE/'verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))

if __name__=='__main__':
    verify()
