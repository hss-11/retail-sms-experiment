"""Frozen, development-only targeting experiment. Every bank and budget is retained."""
import os
os.environ['OMP_NUM_THREADS']='4';os.environ['OPENBLAS_NUM_THREADS']='4'
from pathlib import Path
import sys,json,time,hashlib,warnings
import numpy as np
import pandas as pd
import joblib
from scipy.stats import rankdata,spearmanr
from sklearn.model_selection import StratifiedKFold
from sklearn.ensemble import HistGradientBoostingClassifier

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];OLD=ROOT/'results/2026-12-02'
sys.path.insert(0,str(ROOT/'analysis'));from integrity import check_completed,sha
def save(name,data): (HERE/name).write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
def top(scores,ids,q):
    out=np.zeros(len(ids),dtype=np.int8);out[np.lexsort((ids,-np.asarray(scores)))[:int(np.floor(q*len(ids)))]]=1;return out
def consensus(scores,ids,q):
    votes=np.column_stack([top(s,ids,q) for s in scores.T]).mean(axis=1)
    ranks=np.column_stack([rankdata(s,method='average')/len(ids) for s in scores.T]).mean(axis=1)
    mean=scores.mean(axis=1);order=np.lexsort((ids,-mean,-ranks,-votes));mask=np.zeros(len(ids),dtype=np.int8);mask[order[:int(np.floor(q*len(ids)))]]=1
    return mask,votes
def overlap(a,b):
    intersection=int((a&b).sum());union=int((a|b).sum());return intersection/union if union else 1.
def summary(values):
    estimate=float(values.mean());se=float(values.std(ddof=1)/np.sqrt(len(values)));return {'estimate':estimate,'se':se,'low':estimate-1.96*se,'high':estimate+1.96*se}
def aipw(y,t,m0,m1,e):return m1-m0+t*(y-m1)/e-(1-t)*(y-m0)/(1-e)

def main():
    config=json.loads((HERE/'protocol.json').read_text());check_completed(OLD,ROOT/'analysis/config.json')
    if (HERE/'completed.json').exists():
        if json.loads((HERE/'completed.json').read_text())['protocol_sha256']!=sha(HERE/'protocol.json'):raise RuntimeError('Protocol changed')
        print('Completed run retained; no refits');return
    if (HERE/'started.json').exists():raise RuntimeError('Inspect partial run before recovery; do not overwrite')
    save('started.json',{'protocol_sha256':sha(HERE/'protocol.json'),'time':time.time()})
    split=pd.read_csv(OLD/'split.csv',dtype={'client_id':str});dev_ids=split.loc[split.split=='dev','client_id']
    # Filter each input chunk before accessing its outcomes.
    parts=[];wanted=set(dev_ids)
    for chunk in pd.read_csv(OLD/'features.csv',dtype={'client_id':str},chunksize=20000):parts.append(chunk.loc[chunk.client_id.isin(wanted)])
    df=pd.concat(parts).set_index('client_id').loc[dev_ids].reset_index();assert len(df)==120023 and df.client_id.is_unique
    cols=[c for c in df if c not in ['client_id','target','treatment_flg']];assert len(cols)==31
    X=df[cols].to_numpy(float);y=df.target.to_numpy(int);t=df.treatment_flg.to_numpy(int);ids=df.client_id.to_numpy();freq=df.receipts.to_numpy()
    save('input_manifest.json',{'features_sha256':sha(OLD/'features.csv'),'split_sha256':sha(OLD/'split.csv'),'columns':cols,'customers':len(df),'old_final_used':False})
    results=[];stability=[];comparisons=[];fits=[];risk=[];start=time.time()
    for fold,(train,test) in enumerate(StratifiedKFold(3,shuffle=True,random_state=config['seed']).split(X,t)):
        directory=HERE/f'fold_{fold}';directory.mkdir();np.savez_compressed(directory/'roles.npz',train=train,test=test)
        pd.DataFrame({'client_id':ids[train]}).to_csv(directory/'training_ids.csv',index=False)
        z=X[test];yt=y[test];tt=t[test];ii=ids[test];rng=np.random.default_rng(config['seed']+100*fold)
        models={};sample_ids={};pred={}
        for label in ['full']+[b+str(j) for b in config['banks'] for j in range(3)]:
            sample=train if label=='full' else np.concatenate([rng.choice(train[t[train]==arm],int(np.floor(config['subsample_fraction']*sum(t[train]==arm))),replace=False) for arm in [0,1]])
            assert not set(sample)&set(test);sample_ids[label]=sample
            for arm in [0,1]:
                use=sample[t[sample]==arm];tm=time.time();model=HistGradientBoostingClassifier(random_state=config['seed'],**config['hgb'])
                with warnings.catch_warnings(record=True) as warn:model.fit(X[use],y[use])
                key=f'{label}_{arm}';models[key]=model;pred[key]=model.predict_proba(z)[:,1]
                fits.append({'fold':fold,'label':key,'n':len(use),'seconds':time.time()-tm,'warnings':[str(w.message) for w in warn]})
        np.savez_compressed(directory/'training_members.npz',**sample_ids);joblib.dump(models,directory/'models.joblib')
        full=pred['full_1']-pred['full_0'];banks={b:np.column_stack([pred[f'{b}{j}_1']-pred[f'{b}{j}_0'] for j in range(3)]) for b in config['banks']}
        phi=aipw(yt,tt,pred['full_0'],pred['full_1'],.5);ipw=tt*yt/.5-(1-tt)*yt/.5
        np.savez_compressed(directory/'predictions.npz',client_id=ii.astype(str),y=yt,t=tt,m0=pred['full_0'],m1=pred['full_1'],full=full,A=banks['A'],B=banks['B'],phi=phi,frequency=freq[test])
        for q in config['budgets']:
            masks={'none':np.zeros(len(test),dtype=np.int8),'frequency':top(freq[test],ii,q),'full':top(full,ii,q)};votes={}
            for bank in config['banks']:
                masks['mean_'+bank]=top(banks[bank].mean(axis=1),ii,q)
                masks['consensus_'+bank],votes[bank]=consensus(banks[bank],ii,q)
                for j in range(3):masks[f'single_{bank}{j}']=top(banks[bank][:,j],ii,q)
            for name,mask in masks.items():
                assert mask.sum()==(0 if name=='none' else int(np.floor(q*len(test))))
                results.append({'fold':fold,'budget':q,'policy':name,'n':len(test),'contacts':int(mask.sum()),'ipw_gain':float((mask*ipw).mean()),**summary(mask*phi)})
                for e in config['e_sensitivity']:
                    risk.append({'fold':fold,'budget':q,'policy':name,'kind':'e_assumption','parameter':e,'estimate':float((mask*aipw(yt,tt,pred['full_0'],pred['full_1'],e)).mean())})
                for cost in config['cost_ratio_scenarios']:
                    risk.append({'fold':fold,'budget':q,'policy':name,'kind':'hypothetical_cost_ratio','parameter':cost,'estimate':float((mask*(phi-cost)).mean())})
            pairs=[('mean_A','full'),('consensus_A','full'),('consensus_A','mean_A'),('mean_A','frequency'),('consensus_A','frequency'),('mean_B','full'),('consensus_B','full')]
            for left,right in pairs:comparisons.append({'fold':fold,'budget':q,'left':left,'right':right,'ipw_difference':float(((masks[left]-masks[right])*ipw).mean()),**summary((masks[left]-masks[right])*phi)})
            single=np.mean([overlap(masks[f'single_A{j}'],masks[f'single_B{j}']) for j in range(3)])
            for kind in ['mean','consensus']:
                a=masks[kind+'_A'];b=masks[kind+'_B'];j=overlap(a,b)
                stability.append({'fold':fold,'budget':q,'policy':kind,'jaccard':j,'matched_single_jaccard':single,'jaccard_change':j-single,'fraction_selected_replaced':float((a!=b).sum()/(2*a.sum())),'rank_spearman_means':float(spearmanr(banks['A'].mean(axis=1),banks['B'].mean(axis=1)).statistic),'partial_vote_share_A':float(((votes['A']>0)&(votes['A']<1)).mean()),'conditional_random_jaccard_reference':q/(2-q)})
            np.savez_compressed(directory/f'masks_{q}.npz',**masks)
        print('fold',fold,'complete',len(fits),'fits',flush=True)
        for name,data in [('values.csv',results),('paired_differences.csv',comparisons),('stability.csv',stability),('scenarios.csv',risk)]:pd.DataFrame(data).to_csv(HERE/name,index=False)
        save('fits.json',fits)
    assert len(fits)==42
    check_completed(OLD,ROOT/'analysis/config.json')
    save('completed.json',{'status':'computed_pending_independent_review','fits':len(fits),'seconds':time.time()-start,'protocol_sha256':sha(HERE/'protocol.json'),'old_final_used':False,'old_main_model_changed':False,'sequence_route_executed':False})
    print('All folds completed',flush=True)

if __name__=='__main__':main()
