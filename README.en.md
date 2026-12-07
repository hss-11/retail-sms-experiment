# X5 SMS experiment and targeting budget

[中文](README.md)

With the same **50%** contact budget, model-based ranking yielded an offline estimate of **10.50 additional buyers per 1,000 eligible customers** versus historical purchase frequency. The paired 95% bootstrap interval was **[4.15, 16.58]**.

The purchase history spans **2018-11-21 to 2019-03-18**. I used the historical sample to demonstrate how to compare targeting rules. The estimates apply to that sample.

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)](baseline.py)
[![X5 RetailHero](https://img.shields.io/badge/Data-X5%20RetailHero-29578A)](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data)
[![A/B](https://img.shields.io/badge/Results-A%2FB-217A59)](results/baseline.json)

![Contact budget and purchase uplift curves on the X5 holdout](docs/images/retailhero-budget.png)

## Targeting under a fixed budget

On the validation set, I compared candidate models and budgets using estimated uplift minus 1.96 standard errors. I selected the T-learner with the original 31 features and a 50% contact budget, then evaluated the locked rule once on the final holdout of 40,008 eligible customers. The frequency rule ranks customers by descending receipt count before the historical cutoff. Both rules use the top 20,004 slots. The table reports the locked T-learner's estimated uplift over each reference.

| Reference | Additional buyers per 1,000 eligible | Per 1,000 planned contacts | 95% bootstrap interval per 1,000 eligible |
|---|---:|---:|---|
| vs. historical purchase frequency (same budget) | +10.50 | +20.99 | Paired [4.15, 16.58] |
| vs. no contact | +21.96 | +43.93 | [15.43, 28.35] |

The eligible-customer denominator includes the half of the holdout that the rule did not select. Each curve is relative to no contact. At the point estimate, the locked rule has positive incremental contribution versus no contact when contact cost is below about **4.4%** of the contribution from an additional purchase. The break-even ratio is **0.0439**.

[Results](docs/05_执行结果与验收报告.md) · [Data audit](docs/03_数据审查与环境.md) · [References](docs/02_参考方法与迁移说明.md) · [Workflow](docs/07_详细工作流程与注意事项.md) · [Review](docs/08_成果审核与修复记录.md) · [Frozen results](results/2026-12-02/final_result.json) · [Verification summary](results/2026-12-02/independent_acceptance.json)

See the [development stability study](docs/09_业务探索与稳定性补充.md), [ensemble experiment](extensions/robust_targeting_v1/02_结果复核与业务闭环.md) and [sequence ablation](extensions/sequence_v1/结果与交接.md). Ensembling stabilized the contact list. Preservation of value at 50% coverage remains uncertain. All three paired estimates for order-sensitive versus recent-summary features were negative with intervals spanning zero. The original policy remains the pilot candidate.

## Overall purchase rate

| Group | Customers | Customers who purchased | Purchase rate |
|---|---:|---:|---:|
| Control | 100,058 | 60,363 | 60.328% |
| Treatment | 99,981 | 63,639 | 63.651% |

The treatment group was **3.323 percentage points** higher, with a **[2.898, 3.748] percentage-point** Wald 95% interval for two independent proportions. The relative difference from control was about **+5.51%**. I used the public treatment flag, counted one outcome per customer, and made no adjustment for compliance. This can be read as an intention-to-treat (ITT) comparison if the flag represents original randomized assignment. Full assignment logs are unavailable.

## Quick start

Use Python 3.11 or newer and run `python baseline.py --download`. The standard-library script downloads and verifies the file from the scikit-uplift mirror by SHA256. If you have the same file, run `python baseline.py --input PATH_TO_FILE` and compare the output with the [baseline results](results/baseline.json). [Mirror documentation](https://www.uplift-modeling.com/en/latest/api/datasets/fetch_x5.html)

Run `python analysis/public_snapshot.py` to verify the dashboard inputs. Install `requirements-dashboard.txt` and launch `python -m streamlit run dashboard/app.py`. See the [gallery](presentation/2026-12-04/gallery.html) and [reproduction guide](REPRODUCE.md).

## Limits

Under an assumed 1:1 allocation, the sample ratio test gave p≈0.863. The group counts provide no evidence of a departure from that split. The exact outcome window, delivery records, costs, and margins are unavailable. Wider targeting needs validation beyond the historically active customers in this sample.

My original code and documentation are licensed under MIT. The X5 RetailHero dataset is subject to the publisher's terms. [Repository license](LICENSE) · [Dataset source](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data)

[Release verification and retraining differences](docs/16_完整版本发布核验.md)
