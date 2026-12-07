from pathlib import Path
import duckdb,json
ROOT=Path(__file__).resolve().parent
c=duckdb.connect()
for name in ['clients','uplift_train']:
    c.execute(f"CREATE VIEW {name} AS SELECT * FROM read_csv_auto('{(ROOT/'data/raw'/f'{name}.csv.gz').as_posix()}')")
checks={
 'clients': 'SELECT COUNT(*) AS "rows",COUNT(DISTINCT client_id) unique_clients,MIN(age) min_age,MAX(age) max_age,COUNT(*) FILTER(WHERE age<0 OR age>110) implausible_age FROM clients',
 'experiment': 'SELECT COUNT(*) AS "rows", COUNT(DISTINCT client_id) unique_clients,COUNT(*) FILTER(WHERE treatment_flg NOT IN (0,1) OR target NOT IN (0,1) OR treatment_flg IS NULL OR target IS NULL) invalid_labels FROM uplift_train',
 'arms':'SELECT treatment_flg,COUNT(*) clients FROM uplift_train GROUP BY 1 ORDER BY 1',
 'missing_clients':'SELECT COUNT(*) missing FROM uplift_train ANTI JOIN clients USING(client_id)',
 'client_dates':'SELECT MIN(first_issue_date) first_card, MAX(first_issue_date) last_card FROM clients',
}
results={}
for name,query in checks.items():
    cur=c.execute(query);results[name]=[dict(zip([x[0] for x in cur.description],row)) for row in cur.fetchall()]
assert results['experiment'][0]['rows']==results['experiment'][0]['unique_clients']==200039
assert results['experiment'][0]['invalid_labels']==results['missing_clients'][0]['missing']==0
results['purchases_status']='not_fully_downloaded' if not (ROOT/'data/raw/purchases.csv.gz').exists() else 'downloaded_not_audited'
(ROOT/'data/audit.json').write_text(json.dumps({'queries':checks,'results':results},indent=2,default=str),encoding='utf-8')
print(json.dumps(results,default=str))
