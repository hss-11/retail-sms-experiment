"""Predeclared sensitivity entirely inside the original development pool."""
import os
os.environ['OMP_NUM_THREADS']='4';os.environ['OPENBLAS_NUM_THREADS']='4'
from pathlib import Path
import json,hashlib,time
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split,StratifiedKFold
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor

ROOT=Path(__file__).resolve().parents[1];OLD=ROOT/'results/2026-12-02';OUT=ROOT/'audit/finalization-2026-12-03/stability';OUT.mkdir(parents=True,exist_ok=True)
if (OUT/'completed.json').exists():print('Saved development sensitivity retained');raise SystemExit(0)
seed0=20261203;seeds=[seed0,seed0+1,seed0+2]
protocol={'date':'2026-12-03','pool':'original development only','inner_train_fraction':.75,'split_seeds':seeds,'model_seeds':seeds,'fixed_budget':.5,'models':['T','DR'],'fit_cap':45,'original_validation_used':False,'original_final_used':False,'ranking_selection':'none; report every predeclared run'}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2))
splits=pd.read_csv(OLD/'split.csv',dtype={'client_id':str});dev_ids=splits.loc[splits.split=='dev','client_id'];all_features=pd.read_csv(OLD/'features.csv',dtype={'client_id':str})
df=all_features.set_index('client_id').loc[dev_ids].reset_index();del all_features
assert len(df)==120023 and set(df.client_id)==set(dev_ids)
cfg=json.loads((ROOT/'analysis/config.json').read_text());cols=[x for x in df if x not in ['client_id','target','treatment_flg']];X=df[cols].to_numpy(float);y=df.target.to_numpy();t=df.treatment_flg.to_numpy();ids=df.client_id.to_numpy()
configs=[(s,seed0,'split') for s in seeds]+[(seed0,s,'seed') for s in seeds[1:]]
rows=[];fits=0;start=time.time()
def score(y,t,a,b):return b-a+2*t*(y-b)-2*(1-t)*(y-a)
for split_seed,model_seed,kind in configs:
 tr,va=train_test_split(np.arange(len(df)),test_size=.25,stratify=t,random_state=split_seed)
 assert not(set(tr)&set(va));pred=np.empty((len(tr),2));models=[]
 for i,(aa,bb) in enumerate(StratifiedKFold(3,shuffle=True,random_state=model_seed).split(tr,t[tr])):
  for arm in [0,1]:
   ix=tr[aa[t[tr[aa]]==arm]];m=HistGradientBoostingClassifier(random_state=model_seed,**cfg['hgb']).fit(X[ix],y[ix]);fits+=1;pred[bb,arm]=m.predict_proba(X[tr[bb]])[:,1]
 pseudo=score(y[tr],t[tr],pred[:,0],pred[:,1])
 for arm in [0,1]:
  ix=tr[t[tr]==arm];models.append(HistGradientBoostingClassifier(random_state=model_seed,**cfg['hgb']).fit(X[ix],y[ix]));fits+=1
 dr=HistGradientBoostingRegressor(random_state=model_seed,**cfg['hgb']).fit(X[tr],pseudo);fits+=1
 a=models[0].predict_proba(X[va])[:,1];b=models[1].predict_proba(X[va])[:,1];phi=score(y[va],t[va],a,b)
 def mask(s):
  out=np.zeros(len(va));out[np.lexsort((ids[va],-s))[:len(va)//2]]=1;return out
 reference=mask(df.receipts.to_numpy()[va])
 for name,s in [('T',b-a),('DR',dr.predict(X[va]))]:
  select=mask(s);value=select*phi;diff=(select-reference)*phi;se=diff.std(ddof=1)/np.sqrt(len(diff))
  rows.append({'variation':kind,'split_seed':split_seed,'model_seed':model_seed,'model':name,'n_train':len(tr),'n_eval':len(va),'gain':value.mean(),'difference_vs_frequency':diff.mean(),'difference_low':diff.mean()-1.96*se,'difference_high':diff.mean()+1.96*se,'selected_overlap_with_frequency':float((select*reference).sum()/select.sum())})
 pd.DataFrame(rows).to_csv(OUT/'runs.csv',index=False)
 print(split_seed,model_seed,'done',flush=True)
assert fits==45
(OUT/'completed.json').write_text(json.dumps({'status':'completed','fits':fits,'seconds':time.time()-start,'original_holdout_scored':False,'original_model_changed':False},indent=2))
