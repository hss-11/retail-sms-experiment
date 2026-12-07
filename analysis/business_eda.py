"""Descriptive EDA from audited historical data; no treatment outcomes or fitting."""
from pathlib import Path
import duckdb,json

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'audit/finalization-2026-12-03/eda';OUT.mkdir(parents=True,exist_ok=True)
c=duckdb.connect(str(ROOT/'data/profile/audit.duckdb'),read_only=True);c.execute("SET memory_limit='4GB'");c.execute('SET threads=2')
queries={
'calendar':"SELECT MIN(ts_min) first_time,MAX(ts_min) last_time,COUNT(DISTINCT CAST(ts_min AS DATE)) observed_calendar_days,date_diff('day',MIN(ts_min),MAX(ts_min))+1 calendar_span FROM transactions",
'monthly':"SELECT strftime(ts_min,'%Y-%m') AS period,MIN(CAST(ts_min AS DATE)) first_date,MAX(CAST(ts_min AS DATE)) last_date,COUNT(DISTINCT CAST(ts_min AS DATE)) calendar_days,COUNT(*) receipts,COUNT(DISTINCT client_id) customers,SUM(receipt_max) receipt_amount FROM transactions GROUP BY 1 ORDER BY 1",
'stores':"WITH receipts AS (SELECT client_id,transaction_id,MIN(store_id) store_id,MAX(purchase_sum) amount FROM purchases GROUP BY 1,2) SELECT store_id,COUNT(*) receipts,COUNT(DISTINCT client_id) customers,SUM(amount) receipt_amount FROM receipts GROUP BY 1 ORDER BY receipt_amount DESC LIMIT 20",
'categories':"SELECT COALESCE(level_2,'UNKNOWN') category,COUNT(*) line_count,COUNT(DISTINCT p.client_id) customers,COUNT(DISTINCT (client_id,transaction_id)) receipts,COUNT(DISTINCT p.product_id) products,AVG(CASE WHEN product_quantity=0 THEN 1.0 ELSE 0 END) zero_quantity_line_share FROM purchases p LEFT JOIN products d USING(product_id) GROUP BY 1 ORDER BY line_count DESC LIMIT 20",
'basket_size':"SELECT COUNT(*) receipts,MEDIAN(rows_n) median_lines,quantile_cont(rows_n,.9) p90_lines,MAX(rows_n) max_lines,AVG(receipt_max) mean_amount,MEDIAN(receipt_max) median_amount FROM transactions",
'store_customer_overlap':"SELECT MIN(n) min_stores,MEDIAN(n) median_stores,quantile_cont(n,.9) p90_stores,MAX(n) max_stores FROM (SELECT client_id,COUNT(DISTINCT store_id) n FROM purchases GROUP BY 1)"
}
report={}
for name,sql in queries.items():
 result=c.execute(sql).df();result.to_csv(OUT/f'{name}.csv',index=False,encoding='utf-8-sig');report[name]=result.to_dict('records');print(name,'done',flush=True)
(OUT/'queries.json').write_text(json.dumps(queries,indent=2));(OUT/'summary.json').write_text(json.dumps(report,indent=2,default=str))
