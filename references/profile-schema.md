# 偏好模型 v6（profile）· 用户运行时输入

> 这是「用户层」定义。工具是开放的：**默认不预设任何人的偏好**；用户在使用时填写，或由交互式 `intake_card` 生成。
> 你个人的画像（30h/周、≥5000、现金优先、24h 线下）只是 `assets/profiles/opc-demo.json` 示例，不是默认值。

---

## 1. 字段

### 身份（identity）
| 字段 | 说明 | 示例 |
|---|---|---|
| `entity_type` | individual / student / individual_business / opc / ltd / both / team | both |
| `registered_capital` | 注册资本（元，可空） | 100000 |
| `invoice` | 能否对公开票 | true |
| `location` | 城市（用于地区过滤） | 杭州余杭 |
| `timezone` | 时区 | Asia/Shanghai |

> 机器的 JSON Schema 校验见 `assets/profiles/schema.json`；`intake_card.py --check` 同时支持 v5 与 v6。

### 硬约束（constraints，一票否决）
| 字段 | 说明 |
|---|---|
| `geo_scope` | city / province / national / global（可多选） |
| `remote_only` | 只接受线上 |
| `max_onsite_hours` | 线下/出差可接受折算工时（0=不接受） |
| `language` | 仅中文 / 中英都可 / 仅英文（通常"仅中文"） |
| `exclude_red_lines` | 学生限定/英文提交/报名费/拉票/出镜/视频主体/… |
| `min_cash` | 单赛最低纯现金（null=不限） |
| `max_hours_per_deal` | 单个项目最多投入小时 |
| `deadline_window_days` | 只看多少天内截止（null=不限） |

### 产能（capacity）
| 字段 | 说明 |
|---|---|
| `hours_per_week` | 每周可投入 |
| `today_hours_left` | 今天剩余小时（用于"今天能开始"） |
| `budget` | 可接受的报名费/押金上限 |
| `team_size` | 可组队人数（1=单人） |

### 目标（goals）
`primary`: cash / portfolio / credibility / customers / long_term（可多选，排序）
`secondary`: 同上

### 权重（weights，模板建议值，用户必填/选择）
| 维度 | 层 | 默认 | 说明 |
|---|---|---|---|
| cash | B 规则 | 0.25 | 单队最高现金 |
| structure | B 规则 | 0.15 | 现金席位/占比/奖池（替代用概率猜） |
| geo | B 规则 | 0.05 | 地区/差旅/到场 |
| access | B 规则 | 0.15 | 资格冲突/材料负担 |
| effort | B 规则 | 0.15 | 交付工时（规则折算） |
| time | B 规则 | 0.05 | 剩余窗口 |
| evidence | B 规则 | 0.10 | 证据等级×完整度 |
| competition | B 规则 | 0.05 | 席位/报名人数（有才用） |
| strategic | C 估算 | 0.05 | 背书/客户/复用（人工 rubric） |
| ev | C 估算 | 0.00 | 期望值；**默认 0，不参与客观分**，用户想用才加权重 |

- 权重和必须为 1.0（intake_card 校验）；`ev` 可省略（默认 0）。
- **EV 降级说明**：v2 起 EV 属估算层，默认不参与排序；客观分只认可查证事实与确定性公式。

### 输出偏好（output）
语言、日报/周报、是否要 dashboard、提醒方式。

---

## 2. 预设模板（示例，不是默认值）

产品**没有默认人设**。`assets/profiles/examples/` 下只是平级的示例，用户可以从任一个开始改：

| 示例 | 适用用户 | 关键取值 |
|---|---|---|
| `student-en.json` | 想要英语赛的学生 | student / language=en / geo=global / 15h / 作品+现金 |
| `student-cn.json` | 国内学生 | student / zh / 全国 / 12h / 作品+背书 |
| `opc-cn-cash.json` | 一人公司/个体户，现金优先 | both / zh / 杭州余杭 / ≥5000 / 30h / cash 0.40 |
| `overseas-remote.json` | 只做远程的开发者 | individual / en / 全球 / remote_only / 20h |
| `low-effort.json` | 时间很少的人 | 5h/周 / 单项目 ≤10h / effort 0.45 |
| `opc-demo.json`（根目录） | 你当前的个人画像 | 30h / ≥5000 / 现金优先 |

产品发布时应提供"选模板 → 改字段"的流程，**不允许静默套用某个模板**。

## 3. 无偏好模式（必须支持）

用户还没填偏好时，不允许偷偷用"现金优先"排序。此时：

- 展示**全量库**，按"截止时间 + 客观分（现金/证据）"排序；
- 显式标注"未设置偏好，以下为全量列表"；
- 提示用户运行 `intake_card` 或选择模板；
- 匹配分列显示 `—`（不计算），避免误导。

---

## 4. 校验规则（intake_card）

- 必填：entity_type、location、language、hours_per_week、min_cash、goals。
- 权重和 ∈ [0.99, 1.01]。
- `max_onsite_hours=0` 时 `remote_only` 必须 true。
- 画像版本 `version: 6`；与 scope 版本解耦。
- 每次运行记录 `profile_hash`，推荐结果可复现。

---

## 5. 示例：交互式填写顺序（CLI/GUI 通用）

1. 你是谁：个人 / 个体户 / 一人公司 / 都有
2. 在哪：城市；能接受线上还是必须线下
3. 能投入多少：每周小时、单项目上限、今天剩多少
4. 红线：学生/英文/付费/拉票/出镜/视频主体
5. 现金门槛：最低多少；是否接受准现金/战略价值
6. 目标：现金/作品/背书/客户/长期
7. 输出：日报/周报/工作台
8. 权重：用默认或自定义

---

## 5. 与旧版的关系

- v5 的 `data/profile.json` 保留为个人画像；v6 增加 identity/capacity/goals/weights 字段，兼容旧字段名（`preferences.objective` 等）。
- 迁移：旧字段 `hours` → `hours_per_week`；`today_hours_left` 保留；`never_do` → `exclude_red_lines`。
