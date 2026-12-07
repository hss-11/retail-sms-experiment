"""Build label-free sequence features on the original development identities."""
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CUTOFF = '2019-03-19'
con = duckdb.connect(str(ROOT/'data/profile/audit.duckdb'),read_only=True)
con.execute("SET memory_limit='4GB'")
con.execute("SET threads=2")
split = pd.read_csv(ROOT/'results/2026-12-02/split.csv',dtype={'client_id':str})
population = split.loc[split.split=='dev',['client_id']]
con.register('population',population)

def query(source):
    return f"""WITH events AS (
      SELECT t.client_id, ts_min AS ts, ln(1+sum(receipt_max)) AS x
      FROM {source} t JOIN population USING(client_id)
      WHERE ts_min < DATE '{CUTOFF}' GROUP BY 1,2
    ), recent AS (
      SELECT *, row_number() OVER (PARTITION BY client_id ORDER BY ts DESC) AS back
      FROM events QUALIFY back<=8
    ), pairs AS (
      SELECT *, lag(x) OVER w AS prev_x, epoch(ts-lag(ts) OVER w)/86400 AS gap
      FROM recent WINDOW w AS (PARTITION BY client_id ORDER BY ts)
    )
    SELECT client_id, count(*) AS n_tail, (count(*)<8)::INT AS short_tail,
      avg(x) AS mean_x, stddev_pop(x) AS sd_x,min(x) AS min_x,max(x) AS max_x,
      avg(gap) AS mean_gap,stddev_pop(gap) AS sd_gap,
      epoch(max(ts)-min(ts))/86400 AS span_days,(count(*)=1)::INT AS no_gap,
      CASE WHEN count(*)>=2 THEN max(x) FILTER(WHERE back=1)-avg(x) END AS last_deviation,
      CASE WHEN count(*)=8 THEN avg(x) FILTER(WHERE back<=4)-avg(x) FILTER(WHERE back>4) END AS half_change,
      CASE WHEN count(*)>=3 THEN regr_slope(x,-back) END AS amount_slope,
      avg(abs(x-prev_x)) AS neighbor_change,
      CASE WHEN count(*)=8 THEN avg(gap) FILTER(WHERE back<=3)-avg(gap) FILTER(WHERE back>3) END AS gap_change,
      CASE WHEN count(gap)>=3 THEN regr_slope(gap,-back) END AS gap_slope
    FROM pairs GROUP BY client_id ORDER BY client_id"""

# Verify time tie consolidation, cutoff, short windows and trend direction.
toy_id=population.iloc[0,0]
toy=pd.DataFrame({'client_id':[toy_id]*4,'ts_min':pd.to_datetime(['2019-03-15','2019-03-15','2019-03-17',CUTOFF]),'receipt_max':[2.,2.,9.,100.]})
con.register('toy',toy)
example=con.execute(query('toy')).df().iloc[0]
assert example.n_tail==2 and example.mean_gap==2 and pd.isna(example.half_change)
np.testing.assert_allclose(example.last_deviation,(np.log(10)-np.log(5))/2)
toy=toy.iloc[[2]].copy();con.unregister('toy');con.register('toy',toy)
one=con.execute(query('toy')).df().iloc[0]
assert one.no_gap==1 and pd.isna(one.last_deviation) and one.sd_x==0
toy=pd.DataFrame({'client_id':[toy_id]*9,'ts_min':pd.date_range('2019-03-01',periods=9),'receipt_max':np.expm1(np.arange(9,dtype=float))})
con.unregister('toy');con.register('toy',toy)
eight=con.execute(query('toy')).df().iloc[0]
np.testing.assert_allclose([eight.n_tail,eight.mean_x,eight.half_change,eight.amount_slope,eight.neighbor_change,eight.gap_change,eight.gap_slope],[8,4.5,4,1,1,0,0],atol=1e-9)
sql=query('transactions');features=con.execute(sql).df()
assert len(features)==120023 and set(features.client_id)==set(population.client_id)
assert features.n_tail.between(1,8).all() and features.client_id.is_unique
direction=list(features.columns[-6:])
for col in direction:features[col+'_undefined']=features[col].isna().astype(int)
assert np.isfinite(features.drop(columns='client_id').fillna(0)).all().all()
(HERE/'features.sql').write_text(sql,encoding='utf-8')
features.to_csv(HERE/'sequence_features.csv',index=False)
meta={'customers':len(features),'moments':int(features.n_tail.sum()),'short8':int(features.short_tail.sum()),'single':int(features.no_gap.sum()),'F1_added':list(features.columns[1:11]),'F2_added':direction+[s+'_undefined' for s in direction],'toy_checks':'PASS'}
(HERE/'features.json').write_text(json.dumps(meta,indent=2));print(meta)
