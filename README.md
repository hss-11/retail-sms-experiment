# X5 短信营销实验分析

[English](README.en.md)

我用 X5 RetailHero 的公开样本复算了一次短信营销 A/B 实验。先核对客户、分组和购买标签，再算两组购买率相差多少。

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)](baseline.py)
[![X5 RetailHero](https://img.shields.io/badge/数据-X5%20RetailHero-29578A)](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data)
[![A/B](https://img.shields.io/badge/结果-A%2FB-217A59)](results/baseline.json)

## 结果与口径

| 组别 | 客户数 | 购买客户数 | 购买率 |
|---|---:|---:|---:|
| 对照 | 100,058 | 60,363 | 60.328% |
| 处理 | 99,981 | 63,639 | 63.651% |

处理组购买率高 **3.323 个百分点**，客户级近似 95% 区间为 **[2.898, 3.748] 个百分点**。以对照组购买率为基准，相对差约 **+5.51%**。分母是各组客户，每名客户计一次，购买标签记录是否购买。我用两独立样本购买率差的正态近似计算区间。

## 快速开始

在仓库目录使用 Python 3.11 或更新版本。脚本用标准库运行，会从 scikit-uplift 公开镜像下载压缩包并核验 SHA256。

```sh
python baseline.py --download
```

已有同一版本的压缩包时，运行 `python baseline.py --input PATH_TO_FILE`。终端输出可与[基准结果](results/baseline.json)核对。[镜像说明](https://www.uplift-modeling.com/en/latest/api/datasets/fetch_x5.html)记录了数据来源。

## 主分析｜同预算触达策略

我在验证集锁定使用原 31 项特征的 T-learner，预算为触达 50% 的适用客户。最终留出集有 40,008 名客户，两条规则各使用 20,004 个触达名额。

| 同预算比较 | 离线估计 | 区间 |
|---|---|---|
| T-learner 相对历史购买频次规则 | 每千名适用客户多 10.50 名购买客户 | 配对 Bootstrap 95% 区间 [4.15, 16.58] |

[执行结果](docs/05_执行结果与验收报告.md) · [数据审查](docs/03_数据审查与环境.md) · [方法参考](docs/02_参考方法与迁移说明.md) · [工作流程](docs/07_详细工作流程与注意事项.md) · [审核与修复](docs/08_成果审核与修复记录.md)

此节提供离线评价的[冻结结果](results/2026-12-02/final_result.json)和[验收摘要](results/2026-12-02/independent_acceptance.json)。上面的快速开始复算总体 A/B 结果。策略估计来自近期活跃的历史客户，实际触达成本和毛利需要另行验证。

主分析的特征加工和训练代码（`prepare.py`、`analyze.py`、`features.sql`）以及 `audit/` 审计明细仅保存在本地完整版。

## 已知限制

我以 1:1 为目标分流比例，检验观测到的两组客户人数是否偏离该比例。p≈0.863，样本人数没有提供偏离预期的证据。因果解释仍依赖实际分配机制。

公开样本缺少完整随机分配日志、短信送达和逐客户结果窗口。是否应扩大投放，还需要触达成本、增量毛利和退订数据。

我编写的代码和文档采用 MIT 许可证。X5 RetailHero 数据适用原发布方的条款。[仓库许可证](LICENSE) · [数据来源](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data)
