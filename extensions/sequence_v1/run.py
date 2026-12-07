"""Matched-fold F0/F1/F2 feature ablation. Uses F0 scores without refitting."""
import os
os.environ['OMP_NUM_THREADS']='4'
from pathlib import Path
import json,sys,time
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
import joblib

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]; BASE=HERE.parent/'robust_targeting_v1'; OLD=ROOT/'results/2026-12-02'
sys.path.insert(0,str(ROOT/'analysis'))
from integrity import sha,check_completed

def load(p):return json.loads(p.read_text(encoding='utf-8'))

def main():
    check_completed(OLD,ROOT/'analysis/config.json')
    base_input=load(BASE/'input_manifest.json')
    for name,field in [('features.csv','features_sha256'),('split.csv','split_sha256')]:
        assert sha(OLD/name)==base_input[field]
    for name,h in load(BASE/'closure.json')['hashes_recorded_at_close'].items():
        assert sha(BASE/name)==h,name
    if (HERE/'complete.json').exists():return
    roles=pd.read_csv(OLD/'split.csv',dtype={'client_id':str})
    ids=roles.loc[roles.split=='dev','client_id']
    frame=pd.read_csv(OLD/'features.csv',dtype={'client_id':str}).set_index('client_id').loc[ids]
    seq=pd.read_csv(HERE/'sequence_features.csv',dtype={'client_id':str}).set_index('client_id')
    frame=frame.join(seq,validate='one_to_one')
    x0=base_input['columns'];meta=load(HERE/'features.json')
    features={'F1':x0+meta['F1_added'],'F2':x0+meta['F1_added']+meta['F2_added']}
    t=frame.treatment_flg.to_numpy();y=frame.target.to_numpy()
    cfg=load(BASE/'protocol.json');assert cfg['hgb']==load(ROOT/'analysis/config.json')['hgb']
    rows=[];values=[];seen=[];fit_count=0;begin=time.monotonic()
    for fold in range(3):
        src=BASE/f'fold_{fold}';role=np.load(src/'roles.npz');tr,ev=role['train'],role['test']
        assert not np.intersect1d(tr,ev).size and len(np.union1d(tr,ev))==len(frame)
        seen.extend(ev);p=np.load(src/'predictions.npz')
        np.testing.assert_array_equal(frame.index[ev],p['client_id']);np.testing.assert_array_equal(t[ev],p['t']);np.testing.assert_array_equal(y[ev],p['y'])
        scores={'F0':p['full']};phi=p['phi'];ipw=(2*t[ev]-1)*2*y[ev]
        masks={}; models={}
        for name,cols in features.items():
            X=frame[cols].to_numpy(float);pred=[]
            for arm in [0,1]:
                idx=tr[t[tr]==arm];m=HistGradientBoostingClassifier(random_state=cfg['seed'],**cfg['hgb']).fit(X[idx],y[idx])
                models[f'{name}_{arm}']=m;fit_count+=1;pred.append(m.predict_proba(X[ev])[:,1])
            scores[name]=pred[1]-pred[0]
        joblib.dump(models,HERE/f'models_{fold}.joblib')
        for name,s in scores.items():
            rank=np.lexsort((p['client_id'],-s));a=np.zeros(len(ev),dtype=int);a[rank[:len(ev)//2]]=1;masks[name]=a
            short=frame.short_tail.to_numpy()[ev]==1
            values.append(dict(fold=fold,method=name,customers=len(ev),contacts=int(a.sum()),gain_per_1000=1000*np.mean(a*phi),ipw_per_1000=1000*np.mean(a*ipw),short_customers=int(short.sum()),short_contacts=int(a[short].sum()),short_coverage=a[short].mean()))
        np.testing.assert_array_equal(masks['F0'],np.load(src/'masks_0.5.npz')['full'])
        for left,right in [('F2','F1'),('F1','F0'),('F2','F0')]:
            change=masks[left]-masks[right];v=1000*change*phi;se=v.std(ddof=1)/np.sqrt(len(v));avg=v.mean()
            rows.append(dict(fold=fold,left=left,right=right,n=len(ev),estimate=avg,low=avg-1.96*se,high=avg+1.96*se,ipw=1000*np.mean(change*ipw),swapped_in=int((change>0).sum()),swapped_out=int((change<0).sum())))
        np.savez_compressed(HERE/f'eval_{fold}.npz',ids=p['client_id'],**scores)
    assert fit_count==12 and sorted(seen)==list(range(120023))
    pd.DataFrame(rows).to_csv(HERE/'comparisons.csv',index=False);pd.DataFrame(values).to_csv(HERE/'values.csv',index=False)
    (HERE/'complete.json').write_text(json.dumps(dict(fits=fit_count,seconds=time.monotonic()-begin,protocol_sha256=sha(HERE/'protocol.json'),feature_sha256=sha(HERE/'sequence_features.csv'),dimensions={k:len(v) for k,v in features.items()}),indent=2))
    print(pd.DataFrame(rows).round(3).to_string(index=False))

if __name__=='__main__':main()
