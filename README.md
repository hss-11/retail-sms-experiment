# X5 短信营销实验与预算决策

[English](README.en.md)

在同样只触达 **50%** 客户的预算下，模型排序相对历史购买频次规则，离线估计每千名适用客户多 **10.50 名购买客户**，配对 Bootstrap 95% 区间为 **[4.15, 16.58]**。

历史购买明细覆盖 **2018-11-21 至 2019-03-18**。我用这批历史样本演示如何比较触达策略，效果估计限于当时的样本。

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB)](baseline.py)
[![X5 RetailHero](https://img.shields.io/badge/数据-X5%20RetailHero-29578A)](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data)
[![A/B](https://img.shields.io/badge/结果-A%2FB-217A59)](results/baseline.json)

![X5 最终留出集的触达预算与购买增量曲线](docs/images/retailhero-budget.png)

## 同预算策略

我在验证集上从候选模型和预算中，按「估计增量减去 1.96 个标准误」选定原 31 项特征的 T-learner 和 50% 预算。锁定后仅在最终留出集评价一次，该留出集有 40,008 名适用客户。频次规则按参考日前的历史小票次数降序排序，与模型各取前 20,004 个名额。下表均为锁定 T-learner 相对各参照基准的估计增量。

| 参照基准 | 每千名适用客户估计新增购买人数 | 每千次计划触达 | 95% Bootstrap 区间（每千名适用客户） |
|---|---:|---:|---|
| 相对历史购买频次规则（同预算） | +10.50 | +20.99 | 配对区间 [4.15, 16.58] |
| 相对完全不触达 | +21.96 | +43.93 | [15.43, 28.35] |

每千名适用客户的分母包含全部留出客户，包括未被规则选中的一半。图中两条曲线各自以完全不触达为参照。相对不触达，按点估计，单次触达成本低于一次新增购买贡献的 **4.4%**（盈亏平衡比 **0.0439**）时，锁定策略的预期净贡献为正。

[执行结果](docs/05_执行结果与验收报告.md) · [数据审查](docs/03_数据审查与环境.md) · [方法参考](docs/02_参考方法与迁移说明.md) · [工作流程](docs/07_详细工作流程与注意事项.md) · [审核与修复](docs/08_成果审核与修复记录.md) · [冻结结果](results/2026-12-02/final_result.json) · [验收摘要](results/2026-12-02/independent_acceptance.json)

完整实验包括 [开发侧稳定性](docs/09_业务探索与稳定性补充.md)、[稳健人群名单](extensions/robust_targeting_v1/02_结果复核与业务闭环.md) 和 [近期购物序列对照](extensions/sequence_v1/结果与交接.md)。在 50% 预算下，集成提高了名单稳定性；收益保持的证据仍不足。顺序特征相对近期汇总的三折点差均为负，区间均跨零。因此保留原策略。

## 总体购买率

| 组别 | 客户数 | 购买客户数 | 购买率 |
|---|---:|---:|---:|
| 对照 | 100,058 | 60,363 | 60.328% |
| 处理 | 99,981 | 63,639 | 63.651% |

处理组购买率高 **3.323 个百分点**，两独立样本比例差的 Wald 95% 区间为 **[2.898, 3.748] 个百分点**，相对对照组高约 **+5.51%**。我按公开处理标记分组，每名客户计一次，未做依从性调整。如果标记确实代表原始随机分配，差值可按处理意向（ITT）解释。完整分流日志尚未公开。

## 快速开始

用 Python 3.11 或更新版本运行 `python baseline.py --download`。脚本用标准库，从 scikit-uplift 公开镜像获取压缩包并核验 SHA256。已有同一文件时运行 `python baseline.py --input PATH_TO_FILE`，输出可与[基准结果](results/baseline.json)核对。[镜像说明](https://www.uplift-modeling.com/en/latest/api/datasets/fetch_x5.html)

运行 `python analysis/public_snapshot.py` 核验看板输入。安装 `pip install -r requirements-dashboard.txt` 后，运行 `python -m streamlit run dashboard/app.py` 浏览结果。六组 PNG/SVG 见 [图册](presentation/2026-12-04/gallery.html)。完整分析步骤见 [复现指南](REPRODUCE.md)。

## 已知限制

在假设目标分流为 1:1 时，样本比例检验 p≈0.863，组别人数没有提供偏离该比例的证据。精确结果窗口、短信送达、真实成本和毛利仍缺。离线结果来自近期活跃的历史客户，扩大投放需要新的业务验证。

我编写的代码和文档采用 MIT 许可证。X5 RetailHero 数据适用原发布方的条款。[仓库许可证](LICENSE) · [数据来源](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data)

[发布核验与重训误差](docs/16_完整版本发布核验.md)
