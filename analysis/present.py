"""Read saved outputs only; no fitting or strategy selection."""
from pathlib import Path
import json
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score,brier_score_loss

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/2026-12-02';FIG=OUT/'figures';FIG.mkdir(exist_ok=True)
primary=json.loads((OUT/'primary.json').read_text());final=json.loads((OUT/'final_result.json').read_text())
p=pd.read_csv(OUT/'heldout_policies.csv');held=pd.read_csv(OUT/'heldout_predictions.csv',dtype={'client_id':str})
def finish(name):
    plt.tight_layout();plt.savefig(FIG/f'{name}.png',dpi=160);plt.savefig(FIG/f'{name}.svg');plt.close()
plt.figure(figsize=(7,4));plt.bar(['Control','Treatment'],[100*primary['p0'],100*primary['p1']],color=['#64748b','#2563eb']);plt.ylabel('Observed purchase rate (%)');plt.title('Historical public sample: 200,039 customers');finish('01_purchase_rates')
plt.figure(figsize=(8,4))
for name,g in p.groupby('model'):plt.plot(g.budget*100,g.incremental_per_1000,marker='o',label=name)
plt.xlabel('Contact budget (%)');plt.ylabel('Incremental purchases / 1,000 eligible customers');plt.title('Heldout supplementary curves; primary policy locked on validation');plt.legend(ncol=3);finish('02_budget_curves')
g=p[p.budget==.5].reset_index(drop=True);plt.figure(figsize=(8,4));plt.errorbar(g.model,1000*g.estimate,yerr=[1000*(g.estimate-g.low),1000*(g.high-g.estimate)],fmt='o',capsize=4);plt.axhline(0,color='gray');plt.ylabel('Incremental purchases / 1,000 eligible customers');plt.title('50% budget, heldout AIPW estimates and pointwise 95% CIs');finish('03_policy_intervals')
b=pd.read_csv(OUT/'balance.csv');b=b.assign(abs_smd=b.smd.abs()).nlargest(12,'abs_smd').sort_values('smd');plt.figure(figsize=(8,5));plt.barh(b.feature,b.smd);plt.xlabel('Standardized mean difference');plt.title('Largest baseline imbalances; no randomization proof');finish('04_balance')
plt.figure(figsize=(7,4));cost=np.linspace(0,.08,100)
plt.plot(cost,final['gain']['estimate']-cost*final['coverage'],label='Locked policy')
plt.axhline(0,color='gray');plt.xlabel('Assumed contact cost / contribution per extra purchase');plt.ylabel('Normalized incremental value per eligible customer');plt.title('Scenario only: no real cost or margin supplied');plt.legend();finish('05_break_even_scenario')
metrics={'pooled_response_auc':roc_auc_score(held.y,held.response),'pooled_response_brier':brier_score_loss(held.y,held.response),'nuisance_factual_brier':brier_score_loss(held.y,np.where(held.t==1,held.m1,held.m0))}
(OUT/'prediction_diagnostics.json').write_text(json.dumps(metrics,indent=2))
held['bin']=pd.qcut(held['T'],10,labels=False,duplicates='drop');rows=[]
for key,g in held.groupby('bin'):
    y1=g.loc[g.t==1,'y'];y0=g.loc[g.t==0,'y'];delta=y1.mean()-y0.mean();se=np.sqrt(y1.var()/len(y1)+y0.var()/len(y0))
    rows.append({'score_bin':int(key),'n':len(g),'predicted_tau':g['T'].mean(),'observed_difference':delta,'low':delta-1.96*se,'high':delta+1.96*se})
pd.DataFrame(rows).to_csv(OUT/'calibration_bins.csv',index=False)
print('Five PNG/SVG figures and read-only diagnostics created')
