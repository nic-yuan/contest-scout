# S4 验收报告（评分）

## 结果

| 项 | 结果 | 门槛 |
|---|---|---|
| 台账 | 250 条 | — |
| 有评分 | 250 条（缺 0） | 全部 |
| 评分范围 0–1 | 异常 0 | 0 |
| 公式复算（10 条） | 10/10 一致 | 10/10 |
| S/A 现金结构 | 70/70（100%） | ≥80% |
| EV 已知 / legacy / missing | 23 / 0 / 227 | legacy=0 |
| 公式版本 | s4-v1 | — |

## 维度缺失（正常：无数据的维度标 unknown）

- cash：144 条
- structure：207 条
- competition：250 条
- time：1 条

## 已知缺口

- URL：119 条仍为首页/无详情（S4.0 未完全解决）
- EV：missing 227 条（无概率/结构，按 unknown 处理）
- competition：全部 null（无报名人数）
- structure：207 条 null（单档无席位数）

## 判定

S4 评分**完成**：每条有评分或显式 unknown；legacy=0；公式可复算；抽检通过。
数据缺口（URL/EV/结构）留 S5 前优化或持续运营。

## 分步执行记录

| 步 | 结果 |
|---|---|
| S4.0 数据清理 | URL 替换 0（无更优候选）、标记待补 119；字段回填 8；S/A 完整度 **96.9%** |
| S4.1 现金结构 | S/A 有结构 **70/70（100%）**；整体 110 条（含单档兜底） |
| S4.2 EV 重算 | 已知 23；legacy **0**；missing 227（无概率/结构，按 unknown） |
| S4.3 客观评分 | 250 条有评分；8 维（cash/structure/geo/access/effort/time/evidence/competition） |
| S4.4 写回 | 250/250 写入正式台账；备份 `contests.bak-20261130-s44.json` |
| S4.5 验收 | 复算 10/10；范围异常 0；测试 **65 个通过** |

## 迭代记录

1. 第一轮：cash 分未封顶、structure 全 null、geo 全 0.5 → 加 clamp、单档/多档结构分、geo 文本推断
2. 第二轮：写回后复算 9/10（#19 截止/完整度来自 staging 与台账不一致）→ 写回时用台账自身数据重算 → 10/10
3. 第三轮：补 `tests/test_s4_score.py`（cash/geo/access/EV/time），65 测试通过

## 仍留数据缺口（不影响评分完成，S5 前可优化）

- URL：119 条首页/无详情
- EV：missing 227（无概率，不估算）
- competition：250 条 null（无报名人数）
- structure：207 条 null（单档无席位数）

## 判定

**S4 最终完成**：每条有评分或显式 unknown；公式可复算；legacy=0；测试通过。
