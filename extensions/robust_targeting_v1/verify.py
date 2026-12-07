"""Independent reconstruction of memberships, predictions, masks and paired effects."""
import os
os.environ['OMP_NUM_THREADS']='4'
from pathlib import Path
import sys,json
import numpy as np
import pandas as pd
import joblib

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];OLD=ROOT/'results/2026-12-02'
sys.path.insert(0,str(ROOT/'analysis'));from integrity import check_completed,sha
check_completed(OLD,ROOT/'analysis/config.json')
split=pd.read_csv(OLD/'split.csv',dtype={'client_id':str});ids=split.loc[split.split=='dev','client_id'];df=pd.read_csv(OLD/'features.csv',dtype={'client_id':str}).set_index('client_id').loc[ids].reset_index()
cols=json.loads((HERE/'input_manifest.json').read_text())['columns'];X=df[cols].to_numpy(float);t=df.treatment_flg.to_numpy();y=df.target.to_numpy();allids=df.client_id.to_numpy()
values=pd.read_csv(HERE/'values.csv');diffs=pd.read_csv(HERE/'paired_differences.csv');stability=pd.read_csv(HERE/'stability.csv');folds=[];max_error=0;diagnostics=[]
def top(s,client,q):
    order=pd.DataFrame({'value':s,'client':client}).sort_values(['value','client'],ascending=[False,True]).index
    out=np.zeros(len(client),dtype=np.int8);out[order[:int(np.floor(len(client)*q))]]=1;return out
for fold in range(3):
    directory=HERE/f'fold_{fold}';roles=np.load(directory/'roles.npz');tr,ev=roles['train'],roles['test'];folds.extend(ev.tolist())
    assert not set(tr)&set(ev);assert set(tr)|set(ev)==set(range(len(df)))
    p=np.load(directory/'predictions.npz');np.testing.assert_array_equal(p['client_id'],allids[ev]);np.testing.assert_array_equal(p['y'],y[ev]);np.testing.assert_array_equal(p['t'],t[ev])
    members=np.load(directory/'training_members.npz');models=joblib.load(directory/'models.joblib')
    predicted={}
    for label in members.files:
        indices=members[label];assert len(set(indices))==len(indices) and set(indices)<=set(tr)
        for arm in [0,1]:
            if label!='full':assert sum(t[indices]==arm)==int(np.floor(.8*sum(t[tr]==arm)))
            predicted[f'{label}_{arm}']=models[f'{label}_{arm}'].predict_proba(X[ev])[:,1]
    for arm in [0,1]:np.testing.assert_allclose(predicted[f'full_{arm}'],p[f'm{arm}'],atol=1e-12)
    for bank in ['A','B']:
        actual=np.column_stack([predicted[f'{bank}{j}_1']-predicted[f'{bank}{j}_0'] for j in range(3)])
        max_error=max(max_error,float(abs(actual-p[bank]).max()));np.testing.assert_allclose(actual,p[bank],atol=1e-12)
    phi=p['m1']-p['m0']+2*p['t']*(p['y']-p['m1'])-2*(1-p['t'])*(p['y']-p['m0']);np.testing.assert_allclose(phi,p['phi'])
    for q in [.5,.1,.3]:
        masks=np.load(directory/f'masks_{q}.npz');client=p['client_id']
        for name,s in [('full',p['full']),('frequency',p['frequency'])]:np.testing.assert_array_equal(masks[name],top(s,client,q))
        for bank in ['A','B']:
            votes=np.column_stack([top(s,client,q) for s in p[bank].T]).mean(axis=1)
            ranked=pd.DataFrame(p[bank]).rank(method='average',pct=True).mean(axis=1)
            sort=pd.DataFrame({'votes':votes,'rank':ranked,'mean':p[bank].mean(axis=1),'client':client}).sort_values(['votes','rank','mean','client'],ascending=[False,False,False,True]).index
            chosen=np.zeros(len(client),dtype=np.int8);chosen[sort[:int(q*len(client))]]=1
            np.testing.assert_array_equal(chosen,masks['consensus_'+bank]);np.testing.assert_array_equal(top(p[bank].mean(axis=1),client,q),masks['mean_'+bank])
        for row in values[(values.fold==fold)&(values.budget==q)].itertuples():
            z=masks[row.policy]*phi;np.testing.assert_allclose([z.mean(),z.std(ddof=1)/np.sqrt(len(z))],[row.estimate,row.se],atol=1e-12)
        for row in diffs[(diffs.fold==fold)&(diffs.budget==q)].itertuples():
            z=(masks[row.left]-masks[row.right])*phi;np.testing.assert_allclose([z.mean(),z.std(ddof=1)/np.sqrt(len(z))],[row.estimate,row.se],atol=1e-12)
        singles=[]
        for j in range(3):
            a,b=masks[f'single_A{j}'],masks[f'single_B{j}'];singles.append(float((a!=b).sum()/(2*a.sum())))
        for row in stability[(stability.fold==fold)&(stability.budget==q)].itertuples():
            a,b=masks[row.policy+'_A'],masks[row.policy+'_B'];jac=float(((a==1)&(b==1)).sum()/((a==1)|(b==1)).sum());np.testing.assert_allclose(jac,row.jaccard,atol=1e-12)
            diagnostics.append({'fold':fold,'budget':q,'policy':row.policy,'matched_single_replacement':np.mean(singles),'ensemble_replacement':row.fraction_selected_replaced,'replacement_reduction':np.mean(singles)-row.fraction_selected_replaced,'changed_contacts':int((a!=b).sum()/2),'selected_A_nonpositive_full_prediction':int(((a==1)&(p['full']<=0)).sum())})
assert len(folds)==len(df) and len(set(folds))==len(df)
pd.DataFrame(diagnostics).to_csv(HERE/'business_diagnostics.csv',index=False)
result={'status':'PASS','folds':3,'source_dev_ids':len(df),'models_replayed':42,'max_prediction_error':max_error,'values_checked':len(values),'paired_comparisons_checked':len(diffs),'stability_rows_checked':len(stability),'sample_membership':'PASS','original_final_excluded':'PASS','new_fits':0}
(HERE/'independent_review.json').write_text(json.dumps(result,indent=2))
check_completed(OLD,ROOT/'analysis/config.json');print(json.dumps(result))
