"""Pre-plan data profiling only: no treatment effect estimation or model training."""
from pathlib import Path
import duckdb, json, hashlib, time

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'data/profile';OUT.mkdir(parents=True,exist_ok=True)
c=duckdb.connect(str(OUT/'audit.duckdb'))
c.execute("SET memory_limit='4GB'");c.execute('SET threads=4')
c.execute(f"SET temp_directory='{(OUT/'spill').as_posix()}'")
c.execute('SET preserve_insertion_order=false')
results={}

def query(name,sql):
    t=time.monotonic();cur=c.execute(sql)
    results[name]={'sql':sql,'seconds':round(time.monotonic()-t,2),'data':[dict(zip([x[0] for x in cur.description],r)) for r in cur.fetchall()]}
    (OUT/'profile.json').write_text(json.dumps(results,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    print(name,'done',flush=True)

for name in ['clients','uplift_train','uplift_test','products']:
    path=ROOT/'data/raw'/f'{name}.csv.gz'
    c.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM read_csv_auto('{path.as_posix()}')")
    schema=c.execute(f'DESCRIBE {name}').fetchall()
    query(name+'_schema',f'DESCRIBE {name}')
    query(name+'_missing','SELECT COUNT(*) AS n,'+','.join(f'COUNT(*) FILTER(WHERE "{x[0]}" IS NULL) AS "{x[0]}"' for x in schema)+f' FROM {name}')
query('clients_age',"SELECT min(age) min_age,max(age) max_age,quantile_cont(age,[.01,.25,.5,.75,.99]) percentiles,count(*) FILTER(WHERE age<0 OR age>110) broad_anomalies FROM clients")
query('clients_gender','SELECT gender,COUNT(*) n FROM clients GROUP BY 1')
query('clients_dates',"SELECT MIN(first_issue_date) min_issue,MAX(first_issue_date) max_issue,MIN(first_redeem_date) min_redeem,MAX(first_redeem_date) max_redeem,COUNT(*) FILTER(WHERE first_redeem_date<first_issue_date) reversed_dates FROM clients")
query('experiment_integrity','SELECT COUNT(*) n,COUNT(DISTINCT client_id) unique_clients,COUNT(*) FILTER(WHERE target NOT IN (0,1) OR treatment_flg NOT IN (0,1) OR target IS NULL OR treatment_flg IS NULL) invalid FROM uplift_train')
query('assignment','SELECT treatment_flg,COUNT(*) n FROM uplift_train GROUP BY 1')
query('test_integrity','SELECT COUNT(*) n,COUNT(DISTINCT client_id) unique_clients FROM uplift_test')
query('train_test_overlap','SELECT COUNT(*) n FROM uplift_train JOIN uplift_test USING(client_id)')
query('unassigned_clients','SELECT COUNT(*) n FROM clients ANTI JOIN (SELECT client_id FROM uplift_train UNION ALL SELECT client_id FROM uplift_test) a USING(client_id)')
query('products_ranges','SELECT COUNT(DISTINCT product_id) unique_products,MIN(netto) min_netto,MAX(netto) max_netto,COUNT(*) FILTER(WHERE netto<0) negative_netto FROM products')
path=ROOT/'data/raw/purchases.csv.gz'
if not path.exists():
    print('Core profile complete; full history not available. No full-history claims.');raise SystemExit(0)
with path.open('rb') as f:assert hashlib.file_digest(f,'md5').hexdigest()=='48d2de13428e24e8b61d66fef02957a8'
if not c.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_name='purchases'").fetchone()[0]:
    c.execute(f"CREATE TABLE purchases AS SELECT * FROM read_csv_auto('{path.as_posix()}')")
schema=c.execute('DESCRIBE purchases').fetchall()
query('purchase_schema','DESCRIBE purchases')
query('purchase_missing','SELECT COUNT(*) n,'+','.join(f'COUNT(*) FILTER(WHERE "{x[0]}" IS NULL) AS "{x[0]}"' for x in schema)+' FROM purchases')
query('purchase_coverage','SELECT MIN(transaction_datetime) first_purchase,MAX(transaction_datetime) last_purchase,COUNT(DISTINCT client_id) clients,COUNT(DISTINCT product_id) products,COUNT(DISTINCT store_id) stores FROM purchases')
query('purchase_invalid','SELECT COUNT(*) FILTER(WHERE purchase_sum<0) negative_sum,COUNT(*) FILTER(WHERE purchase_sum=0) zero_sum_rows,COUNT(*) FILTER(WHERE product_quantity<0) negative_quantity,COUNT(*) FILTER(WHERE product_quantity=0) zero_quantity,COUNT(*) FILTER(WHERE trn_sum_from_iss<0) negative_item_amount FROM purchases')
query('monthly_volume',"SELECT strftime(transaction_datetime,'%Y-%m') AS year_month,COUNT(*) rows_n,COUNT(DISTINCT client_id) clients FROM purchases GROUP BY 1 ORDER BY 1")
query('purchase_client_orphans','SELECT COUNT(*) n FROM (SELECT DISTINCT client_id FROM purchases) p ANTI JOIN clients USING(client_id)')
query('product_orphans','SELECT COUNT(*) rows_n,COUNT(DISTINCT p.product_id) products FROM purchases p ANTI JOIN products USING(product_id)')
query('train_without_history','SELECT COUNT(*) n FROM uplift_train ANTI JOIN (SELECT DISTINCT client_id FROM purchases) p USING(client_id)')
query('future_client_dates','SELECT COUNT(*) FILTER(WHERE first_issue_date>cutoff) issue_after_history,COUNT(*) FILTER(WHERE first_redeem_date>cutoff) redeem_after_history FROM clients CROSS JOIN (SELECT MAX(transaction_datetime) cutoff FROM purchases)')
c.execute('''CREATE OR REPLACE TABLE transactions AS SELECT client_id,transaction_id,
 COUNT(*) rows_n,MIN(transaction_datetime) ts_min,MAX(transaction_datetime) ts_max,
 MIN(purchase_sum) receipt_min,MAX(purchase_sum) receipt_max,
 COUNT(DISTINCT store_id) stores, SUM(trn_sum_from_iss) item_sum
 FROM purchases GROUP BY 1,2''')
query('transaction_quality','SELECT COUNT(*) n,COUNT(*) FILTER(WHERE rows_n>1) multirow,COUNT(*) FILTER(WHERE ts_min<>ts_max) conflicting_time,COUNT(*) FILTER(WHERE receipt_min<>receipt_max) conflicting_amount,COUNT(*) FILTER(WHERE stores>1) multiple_stores,COUNT(*) FILTER(WHERE ABS(receipt_max-item_sum)>0.01) amount_mismatch FROM transactions')
query('transaction_key_collisions','SELECT COUNT(*) n FROM (SELECT transaction_id,COUNT(*) n FROM transactions GROUP BY 1 HAVING COUNT(*)>1)')
query('receipt_distribution','SELECT MIN(receipt_max) min_amount,MAX(receipt_max) max_amount,approx_quantile(receipt_max,[.5,.9,.99,.999]) quantiles FROM transactions')
query('client_frequency','SELECT MIN(n) min_receipts,MAX(n) max_receipts,approx_quantile(n,[.5,.9,.99]) quantiles FROM (SELECT client_id,COUNT(*) n FROM transactions GROUP BY 1)')
query('amount_difference_diagnostic','SELECT COUNT(*) FILTER(WHERE ABS(receipt_max-item_sum)<=0.01) within_cent,COUNT(*) FILTER(WHERE ABS(receipt_max-item_sum)<=1) within_one,COUNT(*) FILTER(WHERE ABS(receipt_max-item_sum)<=10) within_ten,approx_quantile(ABS(receipt_max-item_sum),[.5,.9,.99]) absolute_difference_quantiles,MIN(receipt_max-item_sum) min_difference,MAX(receipt_max-item_sum) max_difference FROM transactions')
query('zero_quantity_amounts','SELECT COUNT(*) zero_quantity_rows,COUNT(*) FILTER(WHERE trn_sum_from_iss>0) positive_line_amount,COUNT(*) FILTER(WHERE purchase_sum>0) positive_receipt_amount FROM purchases WHERE product_quantity=0')
query('future_dates_in_experiment','SELECT COUNT(*) n FROM clients JOIN uplift_train USING(client_id) WHERE first_redeem_date>(SELECT MAX(transaction_datetime) FROM purchases)')
query('duplicate_product_keys','SELECT COUNT(*) keys_n,SUM(n-1) extra_rows FROM (SELECT client_id,transaction_id,product_id,COUNT(*) n FROM purchases GROUP BY 1,2,3 HAVING COUNT(*)>1)')
c.close()
print('Full data profile complete; no ATE, policy fitting or holdout evaluation.',flush=True)
