# X5 SMS marketing experiment

[中文](README.md)

I used the public X5 RetailHero sample to estimate the purchase-rate difference between the SMS treatment and control groups. I checked customer identifiers, group assignments, and purchase labels before calculating the rates.

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)](baseline.py)
[![X5 RetailHero](https://img.shields.io/badge/Data-X5%20RetailHero-29578A)](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data)
[![A/B](https://img.shields.io/badge/Results-A%2FB-217A59)](results/baseline.json)

## Results

| Group | Customers | Customers who purchased | Purchase rate |
|---|---:|---:|---:|
| Control | 100,058 | 60,363 | 60.328% |
| Treatment | 99,981 | 63,639 | 63.651% |

The treatment group was **3.323 percentage points** higher. The approximate customer-level 95% interval was **[2.898, 3.748] percentage points**. The relative difference from the control rate was about **+5.51%**. Each customer contributes one binary purchase outcome to their group.

## Quick start

Use Python 3.11 or newer. Run the script from the repository root. It uses the standard library and verifies the SHA256 of the compressed file from the scikit-uplift mirror.

```sh
python baseline.py --download
```

If you already have the same compressed file, use `python baseline.py --input PATH_TO_FILE`. Compare the output with the [baseline results](results/baseline.json). See the [mirror documentation](https://www.uplift-modeling.com/en/latest/api/datasets/fetch_x5.html) for the source.

## Limits

I used a normal approximation for the difference between two independent proportions. Under a planned 1:1 split, the sample ratio check gave p≈0.863. Causal interpretation still depends on how customers were assigned.

The public sample lacks full assignment logs, delivery records, and the exact customer-level outcome window. A decision to expand targeting would also need contact cost, incremental margin, and opt-out data.
