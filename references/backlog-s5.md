# S1–S4 缺口 backlog（2026-11-30 记录）

> 来源：`references/retro-s1-s4.md`。按优先级排，S5/S6/S7 逐步消化。

| ID | 缺口 | 优先级 | 处理阶段 | 验收 |
|---|---|---|---|---|
| G1 | 正式台账是个人口径（83 条硬门槛 excluded），非中性库 | P0 | S5.0 | 台账恢复中性；红线只在 profile 层 |
| G2 | EV 91% 缺失（227/250） | P0 | S5.0/S5.2 | top 50 S/A 有结构；其余标 unknown |
| G3 | URL 119 条非详情、5 条无 URL | P0 | S5.0 | 可跳转详情 ≥95%；无 URL 标待补 |
| G4 | 无自动调度/增量 | P0 | S5 并行/S6 | 每日增量 + 每周全量跑通 |
| G5 | 无 edition/稳定 UID/content_hash | P1 | S5 后/S6 | 同赛事多源可并；重复导入不重写 |
| G6 | 无 verify_contests/SANITY/45d 陈旧治理 | P1 | S6 | 每周自动核死链/漂移/陈旧 |
| G7 | structure 207、competition 250 null | P1 | S5.2/S6 | 关键维度有值或显式 unknown |
| G8 | 抽检 drift 误报高 | P1 | S5.0 | 审计改为"URL 可达 + 字段一致" |
| G9 | 54 条重复跳过仅回填 10 条 | P1 | S5.0 | 重点核同名不同届 |
| G10 | 发布 diff/CHANGELOG 靠手写 | P2 | S6 | 自动 Added/Updated/Removed |
| G11 | 无工作台/日报/订阅 | P2 | S6 | 每日 30 分钟可用 |
| G12 | 评分未校准 | P2 | S7 | 用报名/放弃/中标回灌 |

## S5 开始前必须做

- G1（中性库）、G2（top50 EV）、G3（URL）
- G4 可与 S5 并行
- G8/G9 顺手做

其余留 S6/S7。
