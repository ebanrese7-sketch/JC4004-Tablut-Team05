# 05 组成员 5　对局实验与发布验收

## 工具与范围

成员 5 维护对局、发布和独立验收三组交付物。`match.py` 用官方裁判 `original/Tablut.py` 跑完整对局，只由本组 `Player` 提供走法；每局记录胜负、终局原因、积分、回合数、双方累计用时、最慢单步、完成搜索深度、超时、异常和非法步，`--matchups` 可分别关闭攻方或守方的评分函数，用于攻守互换对照。`build_team.py` 把 `Team05.py` 和 `tablut_bot/` 复制到干净目录，用 AST 拒绝标准库以外的导入，在打包目录内执行导入与合法着法冒烟测试，并生成 `dist/Team05.zip`。`tests/test_acceptance.py` 不引用其他成员的测试夹具，独立复核规则与接口；`tests/test_match.py` 与 `tests/test_build.py` 覆盖原因分类、记录器计数、CSV 字段和打包检查。本工作包同时包含成员 4 的 `experiments/defense_benchmark.py` 与守方数据，守方实验可直接复现。

## 回归与接口结果

全量 `unittest` 共 110 项通过，其中 20 项是 E 的独立验收测试，覆盖移动、城堡穿越、普通与同时吃子、King 三种捕获、特殊 Defender 捕获、边缘获胜、仅剩一个 Attacker、重复局面、无合法移动，以及返回值格式、越界坐标、非法移动和超时兜底。开局 80 个攻方着法和 56 个守方着法全部被官方裁判接受，40 步完整对局与裁判逐局面一致。打包冒烟测试通过，发布包不含第三方依赖，`Player.TOTAL_SECONDS` 为 60 秒。深度数据在 `match.py` 中包裹 `search._root_search` 记录，不修改成员 2 的源码。

## 对局数据

积分规则为胜方 1 分、和棋双方各 0.5 分，每局合计 1 分。

| 实验 | 每方预算 | 局数 | 攻方胜／守方胜／和 | 积分 攻:守 | 平均步数 | 最慢单步 | 完成深度 | 超时／异常／非法 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `eval-vs-plain` | 5 秒 | 2 | 0／2／0 | 0 : 2 | 20.0 | 0.15 秒 | 2 | 0／0／0 |
| `plain-vs-eval` | 5 秒 | 2 | 0／2／0 | 0 : 2 | 14.0 | 0.15 秒 | 1 | 0／0／0 |
| `full-vs-full` | 60 秒 | 3 | 1／1／1 | 1.5 : 1.5 | 101.0 | 1.50 秒 | 3 | 0／0／0 |
| `eval-vs-plain` | 60 秒 | 2 | 0／2／0 | 0 : 2 | 16.0 | 1.50 秒 | 3 | 0／0／0 |
| `plain-vs-eval` | 60 秒 | 2 | 0／2／0 | 0 : 2 | 34.0 | 1.50 秒 | 3 | 0／0／0 |

11 局记录均无超时、异常或非法步。60 秒满预算下 `full-vs-full` 三局分别为攻方抓王、守方逃边和重复和棋，双方累计用时最高 57.3 秒，低于官方 60 秒上限；完成深度只有 2–3 层。

## 性能对比

`experiments/profile_search.py` 在开局和中局各用 1 秒预算比较六种配置，完成深度全部为 2，但根节点选择的走法不同，说明当前预算下深度不是由评分函数单独决定。1.5 秒 cProfile 样本共 2,174,671 次调用：`legal_moves` 5,829 次、0.399 秒（27%），`_move_order_key` 33,341 次、0.332 秒（22%），`evaluate_attack` 5,386 次、0.266 秒（18%），`_find_king` 33,341 次、0.166 秒（11%）。主要瓶颈是走法生成与排序，而不是评分；关闭排序没有换来更深搜索。

## 失败案例与修订

集成期发现的真实缺陷是实验配置而非规则：5 秒预算时每步只分到 0.15 秒，搜索停在深度 1–2，看不到六步以上的王行军，攻方 4 局全部因王逃边落败。修订方式是在 `match.py` 中对低于 10 秒的预算打印“仅供工具检查”的警告，并把正式结论建立在 60 秒数据上；用完全相同的 5 秒输入复测，结果逐局一致。提高到 60 秒后 `full-vs-full` 三局互有胜负，说明该失败由预算造成而非规则或接口错误。60 秒下单评分对照同样不稳定：`eval-vs-plain` 与 `plain-vs-eval` 均为守方 2 胜，`full-vs-full` 为 1 胜 1 负 1 和，因此不能据单局归因于评分质量。

## 复现命令

```bash
python -m unittest discover -s tests -v
python build_team.py
python probes/verify_legal_moves.py
python probes/verify_after_move.py
python match.py --matchups eval-vs-plain plain-vs-eval --games 2 --seconds 5
python match.py --matchups full-vs-full --games 3 --seconds 60
python experiments/profile_search.py
python experiments/weight_sweep.py
```

## 权重敏感性

`experiments/weight_sweep.py` 临时覆盖评分模块的权重常量，测量后恢复，不修改成员 3/4 的源码。1 秒预算、开局和中局各测一次，完成深度均为 2：

| 侧 | 改动 | 改变选步 |
|---|---|---:|
| 进攻 | `WEIGHT_RAY_OPEN` 设为 0 或 180 | 2 / 6 |
| 进攻 | 王到边缘距离、围攻威胁放大或归零 | 0 / 6 |
| 防守 | `EXPOSED_GUARD_PENALTY` 设为 0 或 60 | 3 / 4 |
| 防守 | `CAPTURE_PENALTY` 减半 | 0 / 2 |

进攻侧只有开放逃逸通道权重改变了选步，防守侧对暴露保护惩罚最敏感。权重主要改变评分数值，在深度 2 时对最终选步的影响有限。

## Conclusions（English draft, about 300 words）

All five modules are integrated in `Team05.py` and pass 110 unit tests, including 20 independent acceptance tests written by role E that re-derive every rule case from the public interface instead of reusing the other members' fixtures. On the 80 opening attacker moves and 56 defender moves the internal engine and the official referee agree completely, and a 40-ply replay matches the referee board by board. The package imports in a clean directory, uses only the Python standard library and stays inside the 60-second budget.

Eleven referee-controlled games were recorded with zero timeouts, exceptions or illegal moves. At 60 seconds per side the slowest side used 57.3 seconds and the search completed only two or three plies. Single-evaluator matches ended in defender wins in all four games across both attacker and defender orders, while the mirror match was balanced: one attacker win, one defender win and one draw, 1.5 points each. The five-second run lost all four attacker games at depth one or two, which identifies the time budget rather than the rules as the cause.

Profiling attributes 27% of cumulative time to move generation and 22% to move ordering, against 18% for the evaluation function; disabling ordering did not increase depth. A weight-sensitivity sweep changed the chosen move in only two of twelve attacker variants and three of six defender variants, so the current weights shape scores more than decisions at this depth.

The evidence supports three conclusions. The integrated program is rule-correct, stable and within the time limit. Playing strength is limited by shallow search rather than by evaluation quality. The sample of three or four games per configuration cannot establish a stable attacker or defender advantage, so larger samples remain the next step.
