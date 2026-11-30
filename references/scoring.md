# 评分规范 v2（scoring）· 三层：事实 → 规则指标 → 估算

> v2 的核心修正：**EV 不再算"客观分"**。客观只认"可查证事实 + 确定性公式"；概率、工时、战略价值全部归入**估算层**，单独标注、单独置信度，绝不混进客观分。
> 公式公开、可复算、带版本；每月校准一次。

---

## 0. 三层结构

| 层 | 内容 | 判定 | 是否进 fit |
|---|---|---|---|
| **A 事实层** | 金额/席位/截止/地区/资格/交付物/IP/主办 | 可查证，有来源 | 否（供 B 计算） |
| **B 规则指标层** | 现金分、结构分、地区分、资格分、交付分、时间分、证据分、竞争分 | 确定性公式，无概率假设 | ✅ 默认 |
| **C 估算层** | EV、中奖概率、工时、战略价值 | 主观/估算，标 confidence | ❌ 默认不进；用户可显式启用 |

---

## 1. 流程

```
① 硬约束过滤（profile）：地区/语言/学生/付费/红线/现金门槛/工时上限
② 事实字段补齐（缺失=null，不估算）
③ B 层规则指标计算（每个维度带 confidence）
④ C 层估算（可选）：EV/工时/战略，标"估算"
⑤ fit = Σ 权重 × B 维度（缺失维度归一化；C 层默认权重 0）
⑥ 排序 + 分档 + 理由
```

---

## 2. B 层规则指标（0–1）

### 2.1 现金分 cash_score
```
cash_score = log10(1 + cash_max_cny) / log10(1 + 10,000,000)
```
- `cash_max` = 单队/单人最高可得 **pure_cash**（折人民币）；`cash_equiv`/`strategic` 不进。
- `null` → `null`。

### 2.2 结构分 structure_score（替代用"概率"猜）
```
structure_score = 0.5×slots_norm + 0.3×cash_ratio + 0.2×pool_norm
slots_norm  = log10(1 + winner_slots) / log10(1 + 50)
pool_norm   = log10(1 + cash_pool)   / log10(1 + 100,000,000)
cash_ratio  = 现金席位 / 总席位（无数据用 null）
```
- 逻辑：现金席位越多、现金占比越高、奖池越大 → 结构越好。
- 全部来自事实，**不需要猜概率**。

### 2.3 地区/到场分 geo_score
```
online 可参与            → 1.0
hybrid/onsite：
  travel_hours_est       → 1 - min(1, travel_hours_est / max_onsite_hours)
  无坐标/无法估算        → null（标"待核"）
```
- `travel_hours_est` 由用户位置与赛事城市估算（规则：高铁/飞机+市内，查表）；标"估算"。
- `onsite_days` 计入工时（见 2.5）。

### 2.4 资格分 access_score
```
conflict = item.red_lines ∩ profile.exclude_red_lines
access = max(0, 1 - 0.34×|conflict| - 0.1×unknown_gate_count - min(0.3, 0.05×|docs_required|))
```
- 红线是属性：学生赛对学生=1.0，对个体户扣分。
- 材料负担（公证/盖章/审计）按件扣分。

### 2.5 交付分 effort_score
```
est_hours = deliverable_cost(规则表) + gate_cost(门槛表) + onsite_days×8
effort_score = 1 - min(1, est_hours / max(hours_per_week×4, max_hours_per_deal))
```
- `deliverable_cost` 规则表：代码+部署 40h / 代码 24h / 论文 12h / 视频 16h / PPT 6h / 文本 4h；体量按页/分钟/字数加成。
- **标"规则折算"**：基础工时是规则估计，不是事实。

### 2.6 时间分 time_score
```
runway_days = deadline_submission 或 deadline_registration - today
time_score  = 1 - min(1, runway_days / 120)      # 越近越紧迫但可做
常设/滚动    = 0.7（不用抢窗口）
```
- 与 `est_hours` 组合判断"是否来得及"（见分档）。

### 2.7 证据分 evidence_score
```
evidence_score = tier(A1.0/B0.7/C0.4) × completeness
```

### 2.8 竞争分 competition_score
```
有 participants 和 winner_slots：
  competition_score = 1 - min(1, log10(1 + participants/winner_slots) / 3)
否则 → null（不拿主办名气当客观）
```

---

## 3. C 层估算（默认不进 fit）

| 指标 | 公式 | 标注 |
|---|---|---|
| EV | Σ(档位现金 × 落档概率) 或 单价×件数×概率；概率来自历史/经验 | **估算**，confidence 低 |
| win_prob | 1 / (1 + participants/winner_slots) | 估算 |
| hours_est | 见 2.5 | 规则折算 |
| strategic | 背书/客户/复用 rubric 0–1 | 人工 |

启用方式：profile.weights 里给对应权重（默认 0）；报告显示"含估算"标记。

---

## 4. 匹配分

```
fit = Σ w_i × B_i   （C 层默认权重 0）
```
默认权重（和=1）：

| cash | structure | geo | access | effort | time | evidence | competition | strategic |
|---|---|---|---|---|---|---|---|---|
| 0.25 | 0.15 | 0.05 | 0.15 | 0.15 | 0.05 | 0.10 | 0.05 | 0.05 |

- 缺失维度：分子分母同时剔除并归一化；输出 `missing[]` 与"信息不足"。
- 缺失 >40% → 不给"重点攻"，只给"待核实"。
- 预设：`cash_first`（cash .35/structure .15/effort .15/access .15/其他）、`balanced`（上表）、`portfolio`（strategic .25）、`low_effort`（effort .35）。

---

## 5. 无偏好模式

没有 profile 时：不算 fit，展示全量 + 客观分（现金/证据/截止），显式标"未设置偏好"，提示去设置。

---

## 6. 分档与理由

| 档 | 条件 |
|---|---|
| 重点攻 | 无 hard 冲突、fit 高、confidence≥0.6、时间够 |
| 可看 | 无 hard 冲突、fit 中 |
| 待核实 | 关键字段缺失或 confidence<0.5 |
| 别碰 | 命中 hard 冲突 / 已过期 |

理由 = 贡献最大的 2 个正向维度 + 1 个负向维度，最多 5 句人话。

---

## 7. 校准与版本

- 每月抽 10 条人工核对；偏差 >0.2 调公式。
- 公式版本写入 `score.formula_version`。
- 用户反馈（报名/放弃/中标）只调权重，不改公式。
- `scoring-samples.md` 是 v1 基准；**S4 按 v2 重算后替换**。

---

## 8. 反例（明确不做）

- 不把 EV 写进客观分（概率是估的）。
- 不把"奖池"当"单队可得"。
- 不把 `cash_equiv` 折成现金。
- 不拿主办名气替代竞争强度。
- 不在缺失 >40% 时给"重点攻"。
