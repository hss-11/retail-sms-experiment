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

The treatment group was **3.323 percentage points** higher. The approximate customer-level 95% interval was **[2.898, 3.748] percentage points**. The relative difference from the control rate was about **+5.51%**. Each customer contributes one binary purchase outcome to their group. I used a normal approximation for the difference between two independent proportions.

## Quick start

Use Python 3.11 or newer. Run the script from the repository root. It uses the standard library and verifies the SHA256 of the compressed file from the scikit-uplift mirror.

```sh
python baseline.py --download
```

If you already have the same compressed file, use `python baseline.py --input PATH_TO_FILE`. Compare the output with the [baseline results](results/baseline.json). See the [mirror documentation](https://www.uplift-modeling.com/en/latest/api/datasets/fetch_x5.html) for the source.

## Main analysis under a fixed contact budget

I locked a T-learner with the original 31 features and a 50% contact budget on the validation set. The final holdout had 40,008 eligible customers. Each rule used 20,004 contact slots.

| Same-budget comparison | Offline estimate | Interval |
|---|---|---|
| T-learner versus historical purchase frequency | 10.50 additional buyers per 1,000 eligible customers | Paired 95% bootstrap interval [4.15, 16.58] |

Project notes in Chinese are available for the [results](docs/05_执行结果与验收报告.md), [data audit](docs/03_数据审查与环境.md), [references](docs/02_参考方法与迁移说明.md), [workflow](docs/07_详细工作流程与注意事项.md), and [review](docs/08_成果审核与修复记录.md).

See the [frozen results](results/2026-12-02/final_result.json) and [verification summary](results/2026-12-02/independent_acceptance.json). The quick start reproduces the overall A/B comparison. The strategy estimate applies to the recent active customers in this historical sample. Contact costs and incremental margins require separate validation.

The main analysis code (`prepare.py`, `analyze.py`, and `features.sql`) and detailed audit files (`audit/`) remain in the local project.

## Limits

I checked whether the observed group sizes departed from an assumed 1:1 allocation. The sample ratio test gave p≈0.863, so the counts provide no evidence of a departure from that split. Causal interpretation still depends on how customers were assigned.

The public sample lacks full assignment logs, delivery records, and the exact customer-level outcome window. A decision to expand targeting would also need contact cost, incremental margin, and opt-out data.

My original code and documentation are licensed under MIT. The X5 RetailHero dataset is subject to the publisher's terms. [Repository license](LICENSE) · [Dataset source](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data)
