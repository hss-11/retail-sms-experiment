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

处理组购买率高 **3.323 个百分点**，客户级近似 95% 区间为 **[2.898, 3.748] 个百分点**。以对照组购买率为基准，相对差约 **+5.51%**。分母是各组客户，每名客户计一次，购买标签记录是否购买。

## 快速开始

在仓库目录使用 Python 3.11 或更新版本。脚本用标准库运行，会从 scikit-uplift 公开镜像下载压缩包并核验 SHA256。

```sh
python baseline.py --download
```

已有同一版本的压缩包时，运行 `python baseline.py --input PATH_TO_FILE`。终端输出可与[基准结果](results/baseline.json)核对。[镜像说明](https://www.uplift-modeling.com/en/latest/api/datasets/fetch_x5.html)记录了数据来源。

## 已知限制

我用两独立样本均值差的正态近似计算区间。假设预定分流为 1:1，样本比例检验得到 p≈0.863。检验针对样本比例，因果解释还依赖实际分配机制。

公开样本缺少完整随机分配日志、短信送达和逐客户结果窗口。是否应扩大投放，还需要触达成本、增量毛利和退订数据。
