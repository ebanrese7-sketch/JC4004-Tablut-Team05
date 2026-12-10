# 对局与性能实验记录（成员 5 / E）

本目录保存 E 负责的对局数据与性能实验，以及成员 3/4 的攻防实验脚本。
所有对局均由官方裁判 `original/Tablut.py` 执裁，本组代码只负责提供走法。

## 数据文件

| 文件 | 生成命令 | 配置 | 结果 |
|---|---|---|---|
| `matches.csv` | `python match.py --matchups eval-vs-plain plain-vs-eval --games 2 --seconds 5` | 每方 5 秒，4 局 | 攻方 0 胜 4 负，深度 1–2；只用于工具校验 |
| `matches_60s.csv` | `python match.py --matchups eval-vs-plain plain-vs-eval --games 2 --seconds 60` | 每方 60 秒，4 局 | `eval-vs-plain` 与 `plain-vs-eval` 均为守方 2 胜 |
| `matches_full_3.csv` | `python match.py --matchups full-vs-full --games 3 --seconds 60` | 每方 60 秒，3 局 | 攻方 1 胜、守方 1 胜、和棋 1；积分 1.5 : 1.5 |
| `profile_search.csv` | `python experiments/profile_search.py` | 每配置 1 秒，6 配置 × 2 局面 | 六种配置均完成深度 2 |
| `profile_search.txt` | 同上 | cProfile，1.5 秒 | 走法生成与排序是主要热点 |
| `weight_sweep.csv` | `python experiments/weight_sweep.py` | 1 秒，11 种权重 × 2 局面 | 进攻 2/12、防守 3/6 的改动改变了选步 |

本目录不保留单局版本，`matches_full_3.csv` 是正式对局数据。

## 积分规则

每局胜方 1 分，和棋双方各 0.5 分，因此每局合计 1 分。CSV 中的
`attacker_points` / `defender_points` 按此规则生成，汇总时会打印双方平均积分。

## 性能对比

`profile_search.py` 在开局和中局各用 1 秒预算比较六种配置，完成深度全部为 2，
但选择的走法不同。cProfile 的 1.5 秒样本共 2,174,671 次函数调用，主要开销为：

| 函数 | 调用次数 | 累计耗时 | 占比 |
|---|---:|---:|---:|
| `legal_moves` | 5,829 | 0.399 秒 | 27% |
| `_move_order_key` | 33,341 | 0.332 秒 | 22% |
| `evaluate_attack` | 5,386 | 0.266 秒 | 18% |
| `_find_king` | 33,341 | 0.166 秒 | 11% |

结论：在当前时间预算下，限制深度的是走法生成与排序，而不是评分函数本身；
`_find_king` 被排序键重复调用三万多次，是最明显的可优化点。关闭走法排序
并没有换来更深搜索，只改变了根节点的选择。

## 权重敏感性

`weight_sweep.py` 只临时覆盖评分模块的权重常量，测量后立即恢复，不修改成员
3/4 的源码。每种配置在开局和中局各用 1 秒预算，深度均为 2。

| 侧 | 改动 | 改变选步 |
|---|---|---:|
| 进攻 | `WEIGHT_RAY_OPEN` 设为 0 或 180 | 2 / 6 |
| 进攻 | `WEIGHT_KING_EDGE_DISTANCE`、`WEIGHT_SIEGE_THREAT` 放大或归零 | 0 / 6 |
| 防守 | `EXPOSED_GUARD_PENALTY` 设为 0 或 60 | 3 / 4 |
| 防守 | `CAPTURE_PENALTY` 减半 | 0 / 2 |

进攻侧只有“开放逃逸通道”权重改变了选步；王到边缘距离和围攻威胁只改变评分
数值。防守侧对暴露保护惩罚最敏感。说明当前深度下权重大小对评分影响明显，
但对最终选步的影响有限。

## 交接索引

- 给 A：`tests/test_acceptance.py` 的 20 项独立验收可直接作为规则交叉复核，
  包括开局 80 / 56 着法、城堡穿越、普通与同时吃子、King 三种捕获、
  特殊 Defender、边缘获胜、仅剩一个 Attacker、重复和无合法移动。
- 给 B：`matches_60s.csv` 与 `matches_full_3.csv` 提供耗时和深度；
  `profile_search.txt` 显示走法生成占 27%，排序占 22%，`_find_king` 调用 33,341 次。
- 给 C：5 秒预算下攻方 4 局全负的失败案例；60 秒 `eval-vs-plain` 守方 2 胜；
  `weight_sweep.csv` 显示开放逃逸权重改变 2/6 次选步。
- 给 D：60 秒 `plain-vs-eval` 守方 2 胜的对打结果；守方实验可用
  `defense_benchmark.py` 复现，历史数据在 `defense_upgrade_v1.csv`、
  `defense_upgrade_v2.csv` 和 `defense_comparison.csv`；暴露保护惩罚改变 3/4 次选步。

## 复现与局限

`python -m unittest discover -s tests -v` 应通过全部 110 项测试。
对局结果依赖实际可用时间，只有 60 秒数据可用于结论；3–4 局样本仍偏小，
深度只有 2–3 层，不能据此断言攻守双方存在稳定强弱。
