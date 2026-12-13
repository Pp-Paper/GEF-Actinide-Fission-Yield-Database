# 31 个锕系靶核的 GEF 独立裂变产额

本库提供 GEF 2025/1.3 的中子诱发裂变产额，来自 `act_20261212` 批次。31 个靶核各有 40 个中子入射能点，从 1 到 40 MeV，步长 1 MeV。1,240 次运行共记录 1,364,006,738 对完整碎片，每个能点的实际事件数为 1,099,847 至 1,100,282。

直接读取 [中子发射后独立产额主表](main/gef.csv.gz)。按靶核查找可用 [覆盖清单](coverage.csv)，按能量追溯可用 [运行索引](run_index.csv)。例如 [Th-232，14 MeV](runs/Th232/E14/) 有完整的输入卡、逐点产额和运行记录。

主表与逐能点文件取自同一批事件，请选择一种方式读取，避免重复计数。若与其他批次合并，请按运行编号区分。

## Data access

GEF 2025/1.3 simulations of neutron-induced fission for 31 actinide targets at 1–40 MeV in 1 MeV steps. These are unadjusted model outputs. Yields are given per fission and sum to two for each projection and stage. The reported errors describe Monte Carlo sampling.

- [Post-neutron independent yields](main/gef.csv.gz) and [pre-neutron yields](auxiliary/pre_ind/gef.csv.gz)
- [Excel index](run_summary.xlsx), [target coverage](coverage.csv) and [run metadata](run_index.csv)
- [GEF warnings](audit/warnings.csv) and [model notes](MODEL_NOTES.md). In 678 of 1,240 runs GEF reported a missing MAT number in NucTab. Only the first occurrence per run is logged. Its impact on yields has not been quantified.

Run `python verify.py --full` in this directory to verify the data. The aggregate and per-run files contain the same samples.

## 按靶核和能量查数

[下载 Excel 索引](run_summary.xlsx)。第一张工作表按靶核汇总事件数、产额行数和提示次数。第二张可按能量或种子筛选，第三张列出每个能点的平均中子数和各次机会份额。完整核素产额保存在下列 CSV 内。Excel 中的 `Am-242m1` 对应 CSV 的 `Am242m1`。

## 选表

| 表 | 行数 | 每行代表什么 |
| --- | ---: | --- |
| [main/gef.csv.gz](main/gef.csv.gz) | 851,550 | 中子发射后一个 (Z,A) 的独立产额 |
| [auxiliary/pre_ind/gef.csv.gz](auxiliary/pre_ind/gef.csv.gz) | 797,867 | 中子发射前一个 (Z,A) 的初始碎片产额 |
| [auxiliary/mass/gef.csv.gz](auxiliary/mass/gef.csv.gz) | 294,425 | 固定 A 的质量产额，按 pre 和 post 分开 |
| [auxiliary/charge/gef.csv.gz](auxiliary/charge/gef.csv.gz) | 117,432 | 固定 Z 的电荷产额，按 pre 和 post 分开 |
| [裂变前中子及鞍点通道](auxiliary/prefission_chances.csv) | 7,439 | 一个运行内的鞍点通道与计数 |
| [各次机会份额](auxiliary/chance_fractions.csv) | 5,380 | 一个有事件的纯中子机会或带电通道合计 |
| [平均中子数](auxiliary/neutron_balance.csv) | 1,240 | 每个能点的裂变前与碎片蒸发中子均值 |
| [种子](seeds.csv) | 1,240 | 实际使用的种子和事件数 |
| [日志提示](audit/warnings.csv) | 678 | 每次运行首次遇到的 NucTab 缺失 MAT 提示 |

## 读取示例

在本目录下按靶核和能量筛选。以 Th-232 在 14 MeV 的 Xe-140 为例，原始产额约为 0.024358 次⁻¹，数值乘 100 后约为每百次裂变 2.436 个。

```python
import pandas as pd

post = pd.read_csv("main/gef.csv.gz", dtype={"z": "Int64", "a": "Int64"})
one = post[(post.reaction == "Th232(n,f)") & (post.e_inc_mev == 14)]
print(one.loc[(one.z == 54) & (one.a == 140), ["dataset", "value", "err"]])
assert len(one) == 547 and abs(one.value.sum() - 2) < 1e-12

idx = pd.read_csv("run_index.csv")
meta = idx.merge(pd.read_csv("seeds.csv"), on="run_id", validate="one_to_one")
print(meta[meta.run_id == one.dataset.iloc[0]][["seed", "actual_fission_pairs"]])
```

## 统一 15 列

全部产额文件采用 UTF-8 无 BOM、逗号分隔、LF 换行，一行一个数值。主表保留原始小数位和 15 列顺序。物理选项、误差、机会定义和限制见 [模型说明](MODEL_NOTES.md)。

| 字段 | 定义 |
| --- | --- |
| corpus | gef |
| system | 初始复合核，例如 Th233 |
| reaction | 靶核和反应，例如 Th232(n,f) 或 Am242m1(n,f) |
| e_inc_mev | 实验室系入射中子能量，MeV |
| e_star_mev | 统一标注的初始复合核激发能，MeV |
| z | 产物原子序数。质量产额留空 |
| a | 产物质量数。电荷产额留空 |
| obs | ind 为独立产额，mass 为质量产额，charge 为电荷产额 |
| stage | pre 和 post 分别指碎片瞬发中子蒸发前后 |
| value | 产额原值 |
| err | 碎片对抽样标准误。未知值留空 |
| unit | per_fission，每次裂变 |
| dataset | 运行唯一编号，与 run_index.csv 的 run_id 一致 |
| route | model |
| note | 构建与误差定义 |

## 逐点文件和核验

- 每个 `runs/<target>/E##/` 目录包含 `yields.csv.gz`、`yields_pre.csv.gz`、`mass.csv.gz`、`charge.csv.gz`、`run_record.json` 及两个原始输入文件。运行记录内的文件路径相对于本目录。共享表按 run_id 定位。
- [表结构](schemas/tables.json)列出本库的四类标准数据表。[运行记录结构](schemas/run_record.schema.json)将原 Th-232 专用的入口核与反应扩展为本批 31 组。原始包中的位置标记只用于追溯，原始大文件和日志不在本仓库内。
- [原始哈希](audit/source_hashes.csv)和 [运行索引](run_index.csv)的产额哈希对应解压后的 CSV。[文件校验清单](audit/SHA256SUMS.csv)对应仓库内的实际文件，包含压缩文件本身。解压后主表的 SHA-256 为 `e78d0aa0334f793f019438317d5fa0f34e33dea50481408e5988c2ab0b032118`。
- 运行 `python verify.py --full` 可离线核对文件、运行编号、种子、通道份额、逐点与汇总表的一致性以及全部投影的归一。只需 Python 3.9 或更高版本的标准库。[核验记录](audit/validation.json)保留行数和哈希。
- GEF 2025/1.3 使用默认物理参数和独立种子记录构建。日志中有 678 个运行出现 MAT 编号缺项提示，影响尚未量化。所有产额未经调整。本批保留 `training_approved=false`。
