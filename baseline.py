"""Reproduce the public sample's purchase-rate comparison with Python 3.11+."""
import argparse
import csv
import gzip
import hashlib
import json
import math
import shutil
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
URL = 'https://sklift.s3.eu-west-2.amazonaws.com/uplift_train.csv.gz'
SHA256 = '0a218e864a1ec1dfe26e980a082b81d5f46d199c4a6ae32abbaa95265af1c2c7'

def check_file(path):
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != SHA256:
            raise ValueError('Expected the original compressed RetailHero training file. SHA256 mismatch.')

def analyze(path):
    check_file(path)
    counts, buyers, customers = Counter(), Counter(), set()
    with gzip.open(path, 'rt', encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            customer = row['client_id']
            if not customer or customer in customers:
                raise ValueError('Missing or repeated customer ID')
            if row['treatment_flg'] not in ('0', '1') or row['target'] not in ('0', '1'):
                raise ValueError('Invalid group or outcome')
            customers.add(customer)
            arm = int(row['treatment_flg'])
            counts[arm] += 1
            buyers[arm] += int(row['target'])
    rates = [buyers[i] / counts[i] for i in (0, 1)]
    delta = rates[1] - rates[0]
    se = math.sqrt(sum(p * (1 - p) / (counts[i] - 1) for i, p in enumerate(rates)))
    return {'customers':len(customers), 'groups':[
        {'treatment_flg':i,'customers':counts[i],'buyers':buyers[i],'purchase_rate':rates[i]} for i in (0,1)],
        'difference_percentage_points':100*delta,
        'wald_95_percentage_points':[100*(delta-1.96*se),100*(delta+1.96*se)],
        'relative_lift_percent':100*delta/rates[0],
        'srm_p_if_equal_allocation':math.erfc(abs(counts[1]-counts[0])/math.sqrt(2*len(customers))),
        'input_sha256':SHA256}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT/'data/uplift_train.csv.gz')
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    if args.download and not args.input.exists():
        args.input.parent.mkdir(parents=True, exist_ok=True)
        partial = args.input.with_suffix('.part')
        with urlopen(URL, timeout=60) as source, partial.open('wb') as dest:
            shutil.copyfileobj(source, dest)
        check_file(partial)
        partial.replace(args.input)
    print(json.dumps(analyze(args.input),indent=2))
