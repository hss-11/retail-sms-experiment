"""Frozen retrospective analysis. Re-runs reuse a finished run, never reselect on test."""
import os
os.environ['OMP_NUM_THREADS']='4';os.environ['OPENBLAS_NUM_THREADS']='4'
from pathlib import Path
import json,hashlib,time,warnings
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.model_selection import train_test_split,StratifiedKFold
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import roc_auc_score,brier_score_loss

import joblib
from integrity import check_completed

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/2026-12-02'
CFG=json.loads((ROOT/'analysis/config.json').read_text());SEED=CFG['seed']
def save(name,x): (OUT/name).write_text(json.dumps(x,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
if (OUT/'completed.json').exists():
    check_completed(OUT,ROOT/'analysis/config.json')
    print('Completed run retained; no refit or test reselection.');raise SystemExit(0)
if (OUT/'final_evaluation_started.json').exists():raise RuntimeError('Final evaluation already started: inspect saved artifacts before recovery')
assert json.loads((OUT/'stage1_acceptance.json').read_text())['status']=='PASS'
start=time.time();df=pd.read_csv(OUT/'features.csv',dtype={'client_id':str});cols=[c for c in df if c not in ['client_id','target','treatment_flg']]
X=df[cols].to_numpy(float);T=df.treatment_flg.to_numpy(int);Y=df.target.to_numpy(int);ids=df.client_id.to_numpy()
dev,rest=train_test_split(np.arange(len(df)),test_size=.4,stratify=T,random_state=SEED)
val,test=train_test_split(rest,test_size=.5,stratify=T[rest],random_state=SEED+1)
assert not(set(dev)&set(val) or set(val)&set(test) or set(dev)&set(test))
split=np.empty(len(df),dtype=object);split[dev]='dev';split[val]='validation';split[test]='final'
pd.DataFrame({'client_id':ids,'split':split}).to_csv(OUT/'split.csv',index=False)
save('analysis_freeze.json',{'config':CFG,'config_sha256':digest(ROOT/'analysis/config.json'),'features_sha256':digest(OUT/'features.parquet'),'split_sha256':digest(OUT/'split.csv'),'sizes':{k:len(v) for k,v in [('dev',dev),('validation',val),('final',test)]},'test_role':'Labels previously included in global audit; no policy evaluation until locked selection'})

def difference(y,t):
    a=y[t==1];b=y[t==0];delta=float(a.mean()-b.mean());se=float(np.sqrt(a.var(ddof=1)/len(a)+b.var(ddof=1)/len(b)))
    return {'n0':len(b),'n1':len(a),'success0':int(b.sum()),'success1':int(a.sum()),'p0':float(b.mean()),'p1':float(a.mean()),'delta':delta,'relative_lift':delta/b.mean(),'se':se,'low':delta-1.96*se,'high':delta+1.96*se,'p':float(2*stats.norm.sf(abs(delta/se)))}
def summary(a):
    mean=float(np.mean(a));se=float(np.std(a,ddof=1)/np.sqrt(len(a)));return {'estimate':mean,'se':se,'low':mean-1.96*se,'high':mean+1.96*se}
def score(y,t,m0,m1,e=.5): return m1-m0+t*(y-m1)/e-(1-t)*(y-m0)/(1-e)
primary=difference(Y,T)
assert np.isclose(primary['delta'],np.cov(Y,T,ddof=0)[0,1]/np.var(T))
primary['srm_assuming_equal_allocation']=float(stats.chisquare(np.bincount(T),[len(T)/2]*2).pvalue)
primary['mde_80power_approx']=(stats.norm.ppf(.975)+stats.norm.ppf(.8))*primary['se']
primary['sample_size_per_arm_planning']={str(delta):int(np.ceil(2*primary['p0']*(1-primary['p0'])*(stats.norm.ppf(.975)+stats.norm.ppf(.8))**2/delta**2)) for delta in [.002,.005,.01]}
save('primary.json',primary)
balance=[]
for j,col in enumerate(cols):
    a=X[T==1,j];b=X[T==0,j];den=np.sqrt((a.var(ddof=1)+b.var(ddof=1))/2)
    balance.append({'feature':col,'mean0':b.mean(),'mean1':a.mean(),'smd':float((a.mean()-b.mean())/den) if den else 0})
pd.DataFrame(balance).to_csv(OUT/'balance.csv',index=False)
save('stage2_acceptance.json',{'status':'PASS_WITH_IDENTIFICATION_LIMITS','independent_primary_check':'PASS','srm_assumption':'.5/.5, not confirmed assignment logs','srm_p':primary['srm_assuming_equal_allocation'],'max_abs_smd':max(abs(x['smd']) for x in balance)})
print('Stage 2 PASS: primary and balance',flush=True)

fits=[]
def fit(model,x,y,label):
    tm=time.time()
    with warnings.catch_warnings(record=True) as ww:
        warnings.simplefilter('always');model.fit(x,y)
    fits.append({'label':label,'n':len(y),'seconds':time.time()-tm,'warnings':[str(w.message) for w in ww]});save('fits.json',fits)
    return model
def classifier(kind):
    if kind=='linear':return make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=2000,random_state=SEED))
    return HistGradientBoostingClassifier(random_state=SEED,**CFG['hgb'])
cal=dev[:20000];fit(classifier('hgb'),X[cal],Y[cal],'calibration_only')
oof={};methods=[]
folds=list(StratifiedKFold(3,shuffle=True,random_state=SEED).split(dev,T[dev]))
for kind in ['linear','hgb']:
    preds=np.full((len(dev),2),np.nan)
    for f,(tr,va) in enumerate(folds):
        for arm in [0,1]:
            tridx=dev[tr[T[dev[tr]]==arm]]
            model=fit(classifier(kind),X[tridx],Y[tridx],f'{kind}_fold{f}_arm{arm}')
            preds[va,arm]=model.predict_proba(X[dev[va]])[:,1]
    assert np.isfinite(preds).all();oof[kind]=preds
    methods.append({'method':kind+'_crossfit_AIPW',**summary(score(Y[dev],T[dev],preds[:,0],preds[:,1]))})
methods.insert(0,{'method':'unadjusted_same_development_sample',**{k:v for k,v in difference(Y[dev],T[dev]).items() if k in ['delta','se','low','high']}})
save('precision_comparison.json',methods)
np.savez_compressed(OUT/'oof.npz',dev=dev,linear=oof['linear'],hgb=oof['hgb'])
phi=score(Y[dev],T[dev],oof['hgb'][:,0],oof['hgb'][:,1])
models={}
for arm in [0,1]:models[f'm{arm}']=fit(classifier('hgb'),X[dev[T[dev]==arm]],Y[dev[T[dev]==arm]],f'full_m{arm}')
models['dr']=fit(HistGradientBoostingRegressor(random_state=SEED,**CFG['hgb']),X[dev],phi,'DR_learner')
models['response']=fit(classifier('hgb'),X[dev],Y[dev],'pooled_response')
joblib.dump({'models':models,'features':cols},OUT/'models.joblib')

def predictions(idx):
    z=X[idx];m0=models['m0'].predict_proba(z)[:,1];m1=models['m1'].predict_proba(z)[:,1]
    random=np.array([int(hashlib.sha256((str(i)+str(SEED)).encode()).hexdigest()[:12],16)/16**12 for i in ids[idx]])
    return {'random':random,'frequency':df.receipts.to_numpy()[idx],'value':df.amount.to_numpy()[idx],'response':models['response'].predict_proba(z)[:,1],'T':m1-m0,'DR':models['dr'].predict(z)},m0,m1
def mask(scores,idx,q):
    out=np.zeros(len(idx));order=np.lexsort((ids[idx],-scores));out[order[:int(np.floor(q*len(idx)))]]=1;return out
vscores,v0,v1=predictions(val);vphi=score(Y[val],T[val],v0,v1)
rows=[{'model':'none','budget':0.,**summary(np.zeros(len(val)))}]
for name,s in vscores.items():
    for q in CFG['budgets']:rows.append({'model':name,'budget':q,**summary(mask(s,val,q)*vphi)})
pd.DataFrame(rows).to_csv(OUT/'validation_policies.csv',index=False)
chosen=max(rows,key=lambda r:r['low']);q=chosen['budget']
reference=max([r for r in rows if r['model'] in ['frequency','value'] and r['budget']==q],key=lambda r:r['low'])['model'] if q else 'none'
save('selection_lock.json',{'chosen':chosen,'reference':reference,'criterion':CFG['selection'],'model_sha256':digest(OUT/'models.joblib'),'config_sha256':digest(ROOT/'analysis/config.json'),'final_not_evaluated_yet':True})
print('Stage 3/4 PASS; validation selection locked:',chosen['model'],q,flush=True)

# Predeclared validation-only feature sensitivity; never used to change locked selection.
ablation=[]
for name,keep in [('without_amount',[j for j,c in enumerate(cols) if not any(k in c for k in ['amount','mean_receipt','median_receipt','max_receipt','sd_receipt'])]),('without_diversity',[j for j,c in enumerate(cols) if not any(k in c for k in ['unique_','products','line_','brand','alcohol','quantity'])])]:
    pp=[]
    for arm in [0,1]:
        ii=dev[T[dev]==arm];mm=fit(classifier('hgb'),X[ii][:,keep],Y[ii],name+str(arm));pp.append(mm.predict_proba(X[val][:,keep])[:,1])
    for budget in CFG['budgets']:ablation.append({'ablation':name,'budget':budget,**summary(mask(pp[1]-pp[0],val,budget)*vphi)})
pd.DataFrame(ablation).to_csv(OUT/'validation_sensitivity.csv',index=False)
assert len(fits)<=30

# Three fixed median-based business interactions; test differences, not significance labels.
sub=[]
for col in CFG['subgroups']:
    j=cols.index(col);cut=float(np.median(X[dev,j]));g=X[dev,j]>cut
    lo=summary(phi[~g]);hi=summary(phi[g]);se=np.sqrt(lo['se']**2+hi['se']**2);delta=hi['estimate']-lo['estimate']
    sub.append({'feature':col,'cut_dev_median':cut,'low_group':lo,'high_group':hi,'difference':delta,'p':float(2*stats.norm.sf(abs(delta/se)))})
raw_p=np.array([r['p'] for r in sub]);order=np.argsort(raw_p);adj=np.empty(len(sub));adj[order]=np.minimum(1,np.maximum.accumulate(raw_p[order]*(len(sub)-np.arange(len(sub)))))
for r,p in zip(sub,adj):r['holm_p']=float(p)
save('subgroups.json',sub)

save('final_evaluation_started.json',{'selection_sha256':digest(OUT/'selection_lock.json'),'time':time.time()})
ss,m0,m1=predictions(test);t=T[test];y=Y[test];testphi=score(y,t,m0,m1)
selected=np.zeros(len(test)) if not q else mask(ss[chosen['model']],test,q)
ref=np.zeros(len(test)) if not q else mask(ss[reference],test,q)
policy=[]
for name,s in ss.items():
    for budget in CFG['budgets']:
        a=mask(s,test,budget);v=a*testphi;ipw=a*(t*y/.5-(1-t)*y/.5)
        policy.append({'model':name,'budget':budget,'actual_coverage':a.mean(),'incremental_per_1000':1000*v.mean(),'ipw_gain':ipw.mean(),**summary(v)})
pd.DataFrame(policy).to_csv(OUT/'heldout_policies.csv',index=False)
gain=selected*testphi;paired=(selected-ref)*testphi
rng=np.random.default_rng(SEED);boot=np.empty((CFG['bootstrap'],2))
for b in range(len(boot)):
    ii=rng.integers(0,len(test),len(test));boot[b]=[gain[ii].mean(),paired[ii].mean()]
np.save(OUT/'bootstrap.npy',boot)
final={'selection':chosen,'reference':reference,'n':len(test),'coverage':float(selected.mean()),'gain':summary(gain),'difference_vs_rule':summary(paired),'bootstrap_gain_ci':np.quantile(boot[:,0],[.025,.975]).tolist(),'bootstrap_paired_ci':np.quantile(boot[:,1],[.025,.975]).tolist(),'e_sensitivity':{str(e):summary(selected*score(y,t,m0,m1,e)) for e in [.48,.5,.52]},'conditional_inference':'fixed learned policy and nuisance functions; not full selection/retraining uncertainty'}
final['break_even_cost_per_incremental_value']=final['gain']['estimate']/final['coverage'] if final['coverage'] else None
save('final_result.json',final)
pd.DataFrame({'client_id':ids[test],'t':t,'y':y,'m0':m0,'m1':m1,'phi':testphi,'selected':selected,'reference':ref,**ss}).to_csv(OUT/'heldout_predictions.csv',index=False)
# Ranking diagnostic: integrated cumulative IPW gain and random-baseline subtraction.
curves=[]
for name,s in ss.items():
    order=np.lexsort((ids[test],-s));gain_curve=np.r_[0,np.cumsum((t*y/.5-(1-t)*y/.5)[order])/len(test)]
    x=np.arange(len(gain_curve))/len(test)
    curves.append({'model':name,'auuc_ipw':float(np.trapz(gain_curve,x)),'qini_area':float(np.trapz(gain_curve-x*gain_curve[-1],x))})
save('ranking_diagnostics.json',curves)
save('stage3_4_acceptance.json',{'status':'PASS_WITH_IDENTIFICATION_LIMITS','fits':len(fits),'oof_coverage':len(dev),'selection_locked_before_final':True,'one_final_evaluation':True,'bootstrap_replicates':len(boot),'warnings':[x for x in fits if x['warnings']]})
save('completed.json',{'status':'analysis_complete_pending_independent_review','config_sha256':digest(ROOT/'analysis/config.json'),'fits':len(fits),'elapsed_seconds':time.time()-start,'no_github_push':True})
print('Analysis complete',len(fits),'fits',round(time.time()-start,1),'seconds',flush=True)
