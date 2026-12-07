from pathlib import Path
import hashlib,json,time
import duckdb
from integrity import refuse_preparation

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/2026-12-02';OUT.mkdir(parents=True,exist_ok=True)
refuse_preparation(OUT)
def save(name,value): (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
start=time.time();checks={}
for item in json.loads((ROOT/'data/manifest.json').read_text()):
    with (ROOT/'data/raw'/item['file']).open('rb') as stream:
        assert hashlib.file_digest(stream,'sha256').hexdigest()==item['sha256']
checks['five_raw_hashes']='PASS'
c=duckdb.connect(str(ROOT/'data/profile/audit.duckdb'),read_only=True)
c.execute("SET memory_limit='6GB'");c.execute('SET threads=2')
c.execute('SET preserve_insertion_order=false')
c.execute(f"SET temp_directory='{(OUT/'spill').as_posix()}'")
assert c.execute('SELECT COUNT(*) FROM purchases').fetchone()[0]==45786568
assert c.execute('SELECT COUNT(*) FROM transactions WHERE receipt_min<>receipt_max OR ts_min<>ts_max OR stores<>1').fetchone()[0]==0
assert c.execute("SELECT MAX(ts_max)<TIMESTAMP '2019-03-19' FROM transactions").fetchone()[0]
checks['receipt_grain_and_cutoff']='PASS'
windows=[]
for days in [7,28,56]:
    condition=f"ts_min >= TIMESTAMP '2019-03-19' - INTERVAL {days} DAY"
    windows.extend([f"COUNT(*) FILTER(WHERE {condition}) receipts_{days}",f"COALESCE(SUM(receipt_max) FILTER(WHERE {condition}),0) amount_{days}",f"COUNT(DISTINCT CAST(ts_min AS DATE)) FILTER(WHERE {condition}) active_days_{days}"])
sql=f'''WITH base AS (
 SELECT client_id,COUNT(*) receipts,SUM(receipt_max) amount,AVG(receipt_max) mean_receipt,
 MEDIAN(receipt_max) median_receipt,MAX(receipt_max) max_receipt,
 COALESCE(STDDEV_SAMP(receipt_max),0) sd_receipt,
 date_diff('day',MAX(ts_min),TIMESTAMP '2019-03-19') recency_days,
 date_diff('day',MIN(ts_min),TIMESTAMP '2019-03-19') observed_days,
 COUNT(DISTINCT CAST(ts_min AS DATE)) active_days,
 {','.join(windows)}
 FROM transactions GROUP BY client_id
), diversity AS (
 SELECT p.client_id,COUNT(*) line_count,COUNT(DISTINCT p.product_id) unique_products,
 COUNT(DISTINCT p.store_id) unique_stores,COUNT(DISTINCT d.level_2) unique_categories,
 COUNT(DISTINCT CASE WHEN product_quantity>0 THEN p.product_id END) positive_qty_products,
 AVG(CASE WHEN product_quantity=0 THEN 1.0 ELSE 0 END) zero_quantity_share,
 AVG(CASE WHEN d.brand_id IS NULL THEN 1.0 ELSE 0 END) missing_brand_share,
 AVG(CAST(d.is_own_trademark AS DOUBLE)) own_brand_line_share,
 AVG(CAST(d.is_alcohol AS DOUBLE)) alcohol_line_share
 FROM purchases p JOIN uplift_train u USING(client_id) LEFT JOIN products d USING(product_id) GROUP BY p.client_id
)
SELECT b.*,d.* EXCLUDE(client_id),
 b.receipts_7/7.0-b.receipts_28/28.0 recent_frequency_change,
 b.amount_28/28.0-b.amount_56/56.0 recent_amount_change,
 b.active_days/b.observed_days::DOUBLE active_day_share,
 CAST(b.observed_days<56 AS INTEGER) short_history,
 t.treatment_flg,t.target
FROM base b JOIN diversity d USING(client_id) JOIN uplift_train t USING(client_id)
ORDER BY client_id'''
(OUT/'features.sql').write_text(sql,encoding='utf-8')
df=c.execute(sql).df();assert len(df)==200039 and df.client_id.is_unique
assert df.drop(columns=['client_id']).notna().all().all()
assert df.receipts.sum()<=8045229
df.to_parquet(OUT/'features.parquet',index=False)
df.to_csv(OUT/'features.csv',index=False)
features=[x for x in df if x not in ['client_id','treatment_flg','target']]
assert len(features)>=30
save('feature_dictionary.json',{'reference_day':'2019-03-19, NOT verified campaign date','columns':features,'line_share_note':'Line shares are basket descriptions, not quantities; zero-quantity rows retained','source_sql':'features.sql'})
df[features].describe(percentiles=[.01,.5,.99]).to_csv(OUT/'feature_summary.csv')
df.groupby('treatment_flg',sort=True).size().to_csv(OUT/'assignment_counts.csv')
checks.update(rows=len(df),features=len(features),elapsed_seconds=time.time()-start,status='PASS')
save('stage1_acceptance.json',checks);print(json.dumps(checks),flush=True)
