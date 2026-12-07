"""Read source CSVs independently of the cached audit database; no models."""
from pathlib import Path
import json,hashlib
import pandas as pd
import numpy as np
import duckdb

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/2026-12-02';AUD=ROOT/'audit/2026-12-03'
df=pd.read_parquet(OUT/'features.parquet');c=duckdb.connect();c.execute("SET memory_limit='4GB'");c.execute('SET threads=2')
raw=ROOT/'data/raw'
source=c.execute(f"SELECT * FROM read_csv_auto('{(raw/'uplift_train.csv.gz').as_posix()}') ORDER BY client_id").df()
saved=df[['client_id','treatment_flg','target']].sort_values('client_id').reset_index(drop=True)
pd.testing.assert_frame_equal(source,saved,check_dtype=False)
ids=sorted(df.client_id,key=lambda x:hashlib.sha256(x.encode()).hexdigest())[:256]
c.register('wanted',pd.DataFrame({'client_id':ids}))
sql=f'''WITH receipts AS (
 SELECT p.client_id,transaction_id,MAX(purchase_sum) amount,MIN(transaction_datetime) ts,
 MIN(purchase_sum)=MAX(purchase_sum) consistent
 FROM read_csv_auto('{(raw/'purchases.csv.gz').as_posix()}') p JOIN wanted USING(client_id)
 GROUP BY p.client_id,transaction_id)
SELECT client_id,COUNT(*) receipts,SUM(amount) amount,
 date_diff('day',MAX(ts),TIMESTAMP '2019-03-19') recency_days,
 date_diff('day',MIN(ts),TIMESTAMP '2019-03-19') observed_days,
 COUNT(*) FILTER(WHERE ts>=TIMESTAMP '2019-03-12') receipts_7,
 SUM(CASE WHEN consistent THEN 0 ELSE 1 END) conflicts
FROM receipts GROUP BY client_id ORDER BY client_id'''
actual=c.execute(sql).df();expected=df.set_index('client_id').loc[actual.client_id]
if len(actual)!=256 or actual.conflicts.sum()!=0:raise ValueError('Source receipt issue')
for col in ['receipts','amount','recency_days','observed_days','receipts_7']:
    np.testing.assert_allclose(actual[col],expected[col],rtol=1e-12,atol=.00001)
(AUD/'raw_lineage.json').write_text(json.dumps({'status':'PASS','raw_labels_all_customers':len(source),'raw_history_hashed_sample':256,'columns_checked':['receipts','amount','recency_days','observed_days','receipts_7'],'note':'Raw history audit is a 256-customer feature cross-check, not a full recalculation of all 31 features.'},indent=2))
(AUD/'raw_lineage.sql').write_text(sql,encoding='utf-8')
print('PASS: all labels match source; 256 fixed customers independently reconciled to raw history')
