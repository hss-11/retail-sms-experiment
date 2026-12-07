"""Deterministic evidence and scenario layer. No LLM and no policy optimization."""
from pathlib import Path
import json,hashlib,math
from public_snapshot import check_public_snapshot

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/2026-12-02'

def evidence():
    check_public_snapshot()
    p=json.loads((OUT/'primary.json').read_text());f=json.loads((OUT/'final_result.json').read_text())
    return {'schema_version':1,'implementation':'deterministic evidence cards, not an LLM agent',
      'purchase_difference':{'value':100*p['delta'],'unit':'percentage_points','ci':[100*p['low'],100*p['high']],'population':'200039 public labelled historical customers','source':'primary.json','interpretation':'Observed difference; causal interpretation conditional on random assignment and no interference.'},
      'locked_policy':{'model':f['selection']['model'],'coverage':f['coverage'],'value_per_1000':1000*f['gain']['estimate'],'bootstrap_ci_per_1000':[1000*x for x in f['bootstrap_gain_ci']],'population':'40008 heldout eligible customers','source':'final_result.json','interpretation':'Fixed T/50% choice from validation, not best model chosen on heldout.'},
      'limitations':['assignment logs and outcome window incomplete','historical active sample; not dormant-customer recovery','no measured cost, contribution, refunds, complaints or opt-outs','split stability does not show significant superiority on every split'],
      'source_hashes':{n:hashlib.sha256((OUT/n).read_bytes()).hexdigest() for n in ['primary.json','final_result.json']}}

def cost_scenario(cost_ratio):
    if not isinstance(cost_ratio,(int,float)) or isinstance(cost_ratio,bool) or not math.isfinite(cost_ratio) or cost_ratio<0:
        raise ValueError('Cost ratio must be finite and nonnegative')
    check_public_snapshot()
    f=json.loads((OUT/'final_result.json').read_text());q=f['coverage'];lo,hi=f['bootstrap_gain_ci']
    estimate=1000*(f['gain']['estimate']-cost_ratio*q);low=1000*(lo-cost_ratio*q);high=1000*(hi-cost_ratio*q)
    return {'assumed_cost_ratio':cost_ratio,'locked_coverage':q,'normalized_net_per_1000':estimate,'interval':[low,high],
      'reading':'假设下区间整体为正' if low>0 else ('假设下区间整体为负' if high<0 else '假设下区间跨零'),
      'not_measured_profit':True,'unit':'incremental contribution divided by m, per 1000 eligible customers',
      'condition':'m must be positive; interval conditional on fixed c/m and existing causal assumptions'}

if __name__=='__main__':
    out=ROOT/'presentation/2026-12-04';out.mkdir(parents=True,exist_ok=True)
    cards=evidence();(out/'evidence_catalog.json').write_text(json.dumps(cards,ensure_ascii=False,indent=2),encoding='utf-8')
    assert cost_scenario(0)['normalized_net_per_1000']==cards['locked_policy']['value_per_1000']
    assert abs(cost_scenario(.04)['normalized_net_per_1000']-(cards['locked_policy']['value_per_1000']-20))<1e-12
    for bad in [-1,float('nan'),float('inf'),'0.02',True]:
        try:cost_scenario(bad)
        except ValueError:pass
        else:raise AssertionError('Invalid input accepted')
    (out/'decision_checks.json').write_text(json.dumps({'status':'PASS','tests':['source hashes and units','zero cost identity','per-1000 denominator','invalid inputs'],'llm_called':False,'new_fits':0},indent=2))
    print('Evidence cards and scenario checks PASS; no LLM call or refit')
