# 复现与核查

## 直接使用公开结果

Python 3.11 环境中运行以下命令。基础 A/B 分析从带标签的客户表计算两组购买人数、分母、购买率差和区间。看板使用仓库随附的汇总结果，启动前按 LF 规范化校验输入文件的 SHA256，从而兼容 Windows 和 Linux 的文本换行。

```sh
python baseline.py --download
python analysis/public_snapshot.py
python -m pip install -r requirements-dashboard.txt
python -m streamlit run dashboard/app.py
```

四页看板覆盖数据质量、总体实验、触达预算与成本情景。证据卡的来源哈希对应当前文件字节。图册可在本地打开 [gallery.html](presentation/2026-12-04/gallery.html)。

## 在独立目录运行研究代码

运行 `python download_data.py` 将五个原始 gzip 文件下载至 `data/raw/`，也可使用已有的同版本文件。每个文件的来源、大小和 SHA256 均列在 [下载清单](data/manifest.json)。下载由读者按原发布方的数据使用条件进行。[竞赛说明](https://ods.ai/competitions/x5-retailhero-uplift-modeling/data)

源研究使用 Python 3.11 和两套环境。数据环境安装 DuckDB 1.5.5、pandas 3.0.6、NumPy 2.4.6、SciPy 1.17.1、PyArrow 25.0.1。模型环境安装 [requirements-ml.txt](analysis/requirements-ml.txt)。分开安装可以复现历史版本的模型库。Windows 参考资源为约 16 GB 内存，预留约 20–30 GB 磁盘。

从数据环境调用入口，将下例中的三个路径替换为自己的路径。程序先校验五个文件，再在一个新目录里加工和训练。原始路径应指向只读输入。程序优先用硬链接节省空间，遇到跨盘等情况会复制原文件。

```sh
python reproduce.py --raw PATH_TO_RAW_GZIP_FILES --work NEW_WORK_DIRECTORY --ml-python PATH_TO_ML_PYTHON --extensions
```

省略 `--extensions` 只运行主分析与独立复核。完整顺序为数据审查 → 小票与客户特征 → 总体 A/B 与模型训练 → 验证集选择 → 一次开发流程内的最终评价 → 冻结文件复核 → 开发侧稳健性、稳健名单与序列特征实验。重现同一批历史客户的结论属于计算复现。若依据旧留出评价再挑选方法，需要另行取得验证数据。

## 结果导航

| 问题 | 入口 |
|---|---|
| 总体 A/B、协变量调整与同预算策略 | [主结果](results/2026-12-02/final_result.json)、[代码](analysis/analyze.py)、[逐步说明](docs/07_详细工作流程与注意事项.md) |
| 历史购买的数据质量、商品与门店 | [审查查询与汇总](data/profile/profile.json)、[业务探索](docs/09_业务探索与稳定性补充.md) |
| 同样的客户名单会有多大变动 | [稳健人群结果](extensions/robust_targeting_v1/02_结果复核与业务闭环.md) |
| 最近八次购物的方向和顺序有无额外价值 | [序列对照](extensions/sequence_v1/结果与交接.md)、[三折配对差](extensions/sequence_v1/comparisons.csv) |
| 可复现范围与限制 | [验收报告](docs/10_四项收尾验收报告.md)、[结果说明](docs/05_执行结果与验收报告.md) |

仓库中的协议、选择记录、报告和图表对应历史实验版本。各文档的“待审核”“本地”及日期描述保留当时阶段含义，当前公开内容以本页和 README 为准。输入明细、逐客预测、名单、模型与环境安装包由各自的本地复现产生。外部教程的原始 Notebook 请通过文献链接访问。

[本轮端到端实测及重训数值差异](docs/16_完整版本发布核验.md)
