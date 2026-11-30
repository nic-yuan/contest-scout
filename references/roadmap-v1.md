# 路线图 v1（2026-11-30）· 赛事库 Skill 升级

> 定位：面向 OPC（一人公司/个体创业者）的「赛事标讯 + 匹配推荐」工具。
> 形态：先 skill（自用、每天跑），验证后再升级聚合站。
> 范围：纯现金（主榜）+ 准现金（单列）+ 战略价值（单列：背书/客户线索/资助）。
> 原则：recall 优先、事实与评分分离、未知标未知、证据可追溯。

---

## 总览：8 个阶段

| 阶段 | 目标 | 主要产出 | 进入下一阶段的硬门槛 | 预估 |
|---|---|---|---|---|
| S0 定义与冻结 | 口径统一 | universe.md、profile v6、scoring.md、源表 schema | 3 份文档定稿 + profile 校验通过 + 10 条评分样例 | 0.5–1 天 |
| S1 源表 v2 + 采集器 | 可持续采集 | data/sources.json、scripts/collect.py、≥7 adapters | 7 个源跑通、失败不崩、回写 coverage | 2–3 天 |
| S2 第一轮全量发现 | 把"所有赛事"捞出来 | data/raw/<date>/*.json、rejected 清单、覆盖报表 | 候选 ≥100、覆盖 100%、每源有 checked | 1–2 天 |
| S3 清洗合并 | 去重、补字段、建实体 | data/staging/contests.json、dedupe/quality report | 重复 ≤5%、A/B ≥60%、抽检误差 ≤10% | 2–3 天 |
| S4 评分 | 多维客观分 | 带 scores 的台账、评分卡 | 每条有分或 unknown、公式可复算、抽 10 条一致 | 1–2 天 |
| S5 偏好匹配 | 按 OPC 偏好推荐 | scripts/match.py、三档推荐报告 | 盲测 10 条 ≥7 分、红线 100% 过滤 | 1–2 天 |
| S6 产品化 | 每天能用 | 日报/周报/工作台 v2、runbook | 30 分钟内跑完、连续 3 天可用 | 2–3 天 |
| S7 运营与反馈 | 越用越准 | KPI 报表、反馈记录、源审计 | 4 周稳定 + KPI 达标 | 持续 |

---

## S0 定义与冻结（0.5–1 天）

**目标**：把"什么算赛事、OPC 是谁、怎么打分"写死，避免后面反复改口径。

步骤：
1. 写 `references/universe.md`：收录标准
   - 形态：比赛/黑客松、悬赏/众包、揭榜挂帅/课题、平台创作激励
   - 现金三档：pure_cash（可提现）/ cash_equiv（卡券/礼品，单列）/ strategic（资助、订单、背书，单列）
   - 时间窗：≤120 天或常设/滚动
   - 地区：杭州可参与（线上/可出差）
   - 排除：学生限定、全英文提交、付费参赛、拉票、出镜、作品主体为视频/图像/设计
2. 升级 `data/profile.json` → v6（OPC 画像）
   - entity：个体/一人有限公司、注册资本、成立时间、可开票、社保地
   - capability：技能栈、作品集、可复用资产
   - constraints：地区、资格、语言、时间、红线
   - capacity：每周小时、单项目上限、时区
   - goals：现金目标、复购/长期收入、背书、客户线索
   - weights：现金/概率/工时/战略/证据（默认权重，可调）
3. 写 `references/scoring.md`：维度、公式、缺失值规则、置信度、默认权重
4. 定义 `data/sources.json` 字段：id/name/tier/access_method/endpoint/cadence_days/weight/expected_yield/last_yield/notes

**产出物**：`references/universe.md`、`data/profile.json`(v6)、`references/scoring.md`、源表 schema 定义

**进入 S1 的门槛**：
- [ ] 三份文档定稿，你确认口径
- [ ] `intake_card.py --check` 通过
- [ ] 10 条评分样例手算与程序一致

---

## S1 源表 v2 + 采集器（2–3 天）

**目标**：把"扫源"从人工变成可重复执行。

步骤：
1. 把现有 119 源 + 新 HUB（TAIKAI/Unstop/HeroX/Hackathon Finder/Luma）+ GitHub 项目 + 订阅源，逐条打标进 `data/sources.json`：
   - tier：S 官方API / A 官方HTML / B 聚合HUB / C 订阅社区
   - access_method：api / html / rss / search / manual
   - weight：基础层分 × 时效 × 历史产出 × 可核验率
   - expected_yield：high/mid/low/dead
2. 写 `scripts/collect.py`：统一 adapter 接口
   - 输入：source id、日期
   - 输出：`data/raw/<date>/<group>.json`（items/sources_checked/rejected，复用现有 findings 格式）
   - 失败重试、超时、错误不崩、日志
3. 先接 5 个 S 类：天池、魔搭、开放原子、极市、kczg
4. 接 2 个订阅触发器：ai-contest-radar JSON、Hackathon Finder API（不可用则降级为 manual）
5. 单测：adapter 输出 schema 校验、网络失败降级、重复运行幂等

**产出物**：`data/sources.json`、`scripts/collect.py`、`scripts/adapters/*.py`、`data/raw/...`

**进入 S2 的门槛**：
- [ ] ≥7 个源能自动产出合法 findings
- [ ] 每次采集都带 `source_url + checked_at`
- [ ] 失败不影响其他源；覆盖台账自动回写
- [ ] 单测通过

---

## S2 第一轮全量发现（1–2 天）

**目标**：recall 最大化，先把候选池做厚。

步骤：
1. S 类自动跑；A 类抓列表；B 类用 `site:`/官方活动中心搜索；C 类人工周扫（公众号/月帖/订阅）
2. 输出 `data/raw/2026-12-xx/` 分组 JSON
3. 自动初筛：过期/地区排除/学生/英文/付费/视频主体 → `rejected`（附原因）
4. 统计报表：候选数、按形态、按源、按证据

**产出物**：raw JSON、rejected 清单、覆盖报表

**进入 S3 的门槛**：
- [ ] 候选 ≥100 条（去重前）
- [ ] 覆盖 100%（超期 0、从未扫 0）
- [ ] 每个源都有 checked 状态（含"打不开"）
- [ ] 初筛只做"能不能参与"，不按奖金淘汰

---

## S3 清洗合并（2–3 天）

**目标**：把 raw 变成"干净、可读、可评分"的赛事库。

步骤：
1. `scripts/clean.py`：normalize 12 字段 + 现金解析（币种/FX）+ 截止解析 + 门槛识别 + 证据标注
2. 实体归并：`entity_id = f(主办, 名称相似, URL域名, 赛季)`；同名/多版本合并；保留 facts 链
3. 现金分档：pure_cash / cash_equiv / strategic 三列；未知不填 0
4. 人工抽检 20 条，错则回修规则

**产出物**：`data/staging/contests.json`(v6)、dedupe report、data quality report

**进入 S4 的门槛**：
- [ ] 重复率 ≤5%
- [ ] A/B 级 ≥60%
- [ ] 每条 12 字段缺失可解释（有 missing 清单）
- [ ] 抽检误差 ≤10%

---

## S4 评分（1–2 天）

**目标**：给每条赛事一套"客观分 + 置信度"，可解释、可复算。

步骤：
1. `scripts/score.py`：维度分
   - cash（单队最高现金，log 归一）
   - ev（有结构才算，否则 unknown）
   - effort（工时 + 门槛成本）
   - access（资格/地区/语言/付费）
   - evidence（A/B/C + 字段完整度）
   - freshness（剩余天数/最近核实）
   - strategic（背书/客户/作品复用）
2. 置信度：证据 × 完整度 × 源权重
3. 生成评分卡（分数 + 理由），人工抽 10 条核对

**产出物**：带 scores 的台账、评分卡、scoring.md 更新

**进入 S5 的门槛**：
- [ ] 每条有分或显式 unknown
- [ ] 公式可复算
- [ ] 抽 10 条人工核对一致

---

## S5 偏好匹配（1–2 天）

**目标**：输入 OPC 偏好 → 输出"该投/可看/别碰"三档 + 解释 + 行动。

步骤：
1. `scripts/match.py`：硬约束一票否决（地区/资格/红线/时间窗）→ 软权重排序
2. 解释生成：为什么推荐/不推荐（现金、概率、工时、门槛、证据）
3. 行动建议：今天/本周/两周，含准备清单
4. 盲测：你给 3 组偏好，评相关性

**产出物**：`scripts/match.py`、推荐报告、工作台更新

**进入 S6 的门槛**：
- [ ] 盲测 10 条 ≥7/10 相关
- [ ] 红线 100% 过滤（学生/英文/付费/视频主体）
- [ ] 每条推荐有可读理由

---

## S6 产品化（2–3 天）

**目标**：每天 30 分钟内跑完，你能持续用。

步骤：
1. 日报/周报模板 v2（按偏好、按评分、按紧急度）
2. 工作台 v2：筛选（偏好/评分/类型/现金）、排序、对比、收藏
3. `run_daily` 一键脚本 + runbook
4. SKILL.md/README 更新到 v6

**产出物**：SKILL v6、工作台、日报/周报、runbook

**进入 S7 的门槛**：
- [ ] 每天 30 分钟内跑完
- [ ] 连续 3 天使用不崩
- [ ] 日报可读、可执行

---

## S7 运营与反馈（持续）

- 周增量（超期源 + 订阅触发）；月全量；季度源审计
- 反馈记录：applied / skipped / won / lost → 调权重
- KPI：覆盖率、时效、新增量、A/B 比例、重复率、盲测相关性、决策命中率
- 连续 8 周零产出源降频/归档

**进入聚合站阶段 B 的门槛**：4 周稳定 + KPI 达标 + 你确认值得投入。

---

## 数据模型（v6 核心表）

- `contest`：id、canonical_name、organizer、kind、geo、eligibility、url、status、first_seen、last_verified
- `edition`：contest_id、season、deadline_reg、deadline_sub、cash_max、cash_pool、currency、cash_kind、structure
- `source_fact`：contest_id、field、value、source_url、evidence、checked_at
- `score`：edition_id、dimension、value、confidence、formula_version
- `profile`：constraints、weights、goals
- `decision`：contest_id、action、reason、date（反馈）

MVP 用 JSON 文件；聚合站阶段迁 SQLite/Postgres。

---

## 评分公式（草案）

- `cash_score = log10(1 + cash_max_cny) / log10(1 + 1e7)`（封顶 S）
- `ev_score = log10(1+ev)/log10(1+1e5)`（unknown → null，不参与加权，权重转移）
- `effort_score = 1 - min(1, (hours + gate_cost) / 80)`
- `access_score = 1 - 0.34×硬门槛数`（0/1/2/3 个硬门槛 → 1/0.66/0.33/0）
- `evidence_score = A1.0 / B0.7 / C0.4`
- `freshness_score = 1 - min(1, days_since_checked/30)`
- `strategic_score`：人工 0–1（背书/客户/作品复用）
- `fit = Σ w_i × dim_i`（w 可调，默认现金 0.35、EV 0.2、工效 0.2、证据 0.1、时效 0.05、战略 0.1）
- 任何 unknown 维度不按 0 计：权重归一化到已知维度，并显示"信息不足"

---

## 风险与不做什么

- 不做：买票/刷票、绕过登录墙、批量抓公众号（验证码）、把聚合站当事实源
- 风险：反爬/API 变更 → 降级 manual；数据过期 → 生命周期治理；评分过拟合 → 反馈调权重、保留公式版本
- 不做全量聚合站，直到 skill 连续 4 周可用

---

## 现在的位置

- 已有：schema v5、bank/radar/dashboard/coverage、80 条台账、119 源、日报/周报/工作台
- 缺：源表权重、采集器、实体归并、评分层、偏好匹配、v6 画像
- 下一步：S0（写 universe.md / profile v6 / scoring.md），确认后进入 S1
