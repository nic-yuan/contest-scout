# S1 规划 · 源表 v2 + 采集器（2026-11-30）

> 目标：把"扫源"从人工动作变成**可重复执行的流水线**。
> 产出：源表 v2、采集框架、7 个 adapter、2 个订阅触发器、覆盖回写、KPI。
> 周期：2–3 天（分 6 个子步，每步有验收门槛）。

---

## 现状与依赖

- 已有：`coverage.json`（119 源，9 字段）、`bank --import-findings`（items/sources_checked/rejected 格式）、`coverage.py`（seed/status/touch/plan/add-source）、`tests` 53 个。
- 缺口：源表无 tier/access/weight、无采集器、无 raw 层、无订阅入口、无 KPI。
- 原则：**采集不按偏好筛**；只采事实 + 打标签；失败不编造。

---

## S1.1 源表 v2（0.5 天）

**做什么**
1. 新建 `data/sources.json`（v1），字段：
   `id, name, url, type, kinds[], tier(S/A/B/C), access_method(api/html/rss/search/manual), endpoint, parser, cadence_days, weight, expected_yield(high/mid/low/dead), last_yield, enabled, notes`
2. 从 `coverage.json` 迁移 119 源；补 5 个新 HUB（TAIKAI/Unstop/HeroX/Hackathon Finder/Luma）+ 订阅源（CompeteHub 周报、AI 赛事雷达、V2EX 月帖、Hackathon Finder API）。
3. 权重公式：`weight = tier_base(1.0/0.8/0.6/0.4) × freshness × yield_factor × verifiability`，归一化 0–1。
4. 写 `scripts/sources.py`：`--validate` / `--sync`（与 coverage 对齐 id）/ `--top N` / `--matrix`。

**产出**：`data/sources.json`、`references/source-registry.md`、`scripts/sources.py`

**门槛**
- [ ] coverage 的 119 个 id 100% 在 sources.json 里
- [ ] 每条都有 tier/access_method/expected_yield/cadence
- [ ] `--validate` 通过；`--top 20` 输出"值得先扫"的排序表

---

## S1.2 采集框架（1 天）

**做什么**
1. `scripts/collect.py`：
   - CLI：`--source ID`、`--group S|A|B|C`、`--all`、`--date`、`--out data/raw/YYYY-MM-DD`、`--dry-run`
   - 输出：与 `bank --import-findings` 完全兼容的 findings JSON（items/sources_checked/rejected）
2. `scripts/adapters/`：`base.py` 统一接口 `fetch(source) -> dict`；`registry.py` 注册表。
3. 健壮性：超时/重试/UA/限速；单源失败不影响其他；日志 `data/raw/logs/`；幂等（同日期覆盖）。
4. 测试：mock adapter、输出 schema 校验、失败降级。

**产出**：`scripts/collect.py`、`scripts/adapters/base.py`、`registry.py`、`tests` 新增

**门槛**
- [ ] `--dry-run` 能列出将扫的源
- [ ] 2 个 mock/真实 adapter 产出合法 findings
- [ ] 一个源抛错时其余源照常完成
- [ ] 单测通过

---

## S1.3 首批 7 个 adapter（1 天）

| # | 源 | 类型 | 入口（待 S1.3 验证） |
|---|---|---|---|
| 1 | 开放原子大赛 | S API | `competition.openatom.tech` API list/detail |
| 2 | 科创中国需求库 | S/A | `kczg.org.cn` 列表/详情 |
| 3 | 阿里云天池 | S API | tianchi JSON 接口 |
| 4 | 魔搭 ModelScope | S API | events/list 接口 |
| 5 | 极市打榜 | S API | cvmart 打榜列表接口 |
| 6 | DataFountain | S/A | datafountain 列表 JSON |
| 7 | Devpost | A | 黑客松列表（HTML/JSON） |

- 每接一个：先验证 endpoint（curl/浏览器），再写 parser，再跑通。
- 每个 adapter 必须写 `sources_checked`（scanned/empty/blocked/error），**打不开就标 blocked，不编造**。
- 上限：单源每轮最多 50 条，分页可配。

**产出**：7 个 adapter 文件 + 7 条 sources_checked 记录

**门槛**
- [ ] 7 个源至少各有 1 条 finding 或明确的 empty/blocked
- [ ] 抓到的条目带 `source_url + checked_at`
- [ ] 无编造金额/日期（抽检 10 条）
- [ ] coverage 自动回写

---

## S1.4 订阅触发器（0.5 天）

| 触发器 | 方式 | 降级 |
|---|---|---|
| AI 赛事雷达（GitHub） | 拉每日 JSON/data | 手动下载文件 |
| Hackathon Finder（Apify） | 公开 dataset API（若需 token 则标 manual） | 手动导出 |
| CompeteHub 周报 | 邮件/网页人工转存到 `data/subscriptions/` | 纯人工 |
| V2EX 月帖 | 帖子列表抓取 | 手动 |

**产出**：`scripts/ingest_subscription.py` + `data/subscriptions/` 模板

**门槛**
- [ ] 至少 2 个触发器能产出 findings，其余有明确 manual 操作说明
- [ ] 不绕过登录/验证码

---

## S1.5 覆盖回写 + KPI（0.5 天）

- 采集后自动更新 `coverage.json`：`last_checked/found_last/note`。
- `coverage.py --kpi`：覆盖率、超期、按源产出、零产出清单、按 tier 覆盖。
- 产出 `outputs/kpi-YYYY-MM-DD.md`。

**门槛**
- [ ] collect → coverage 变化可验证
- [ ] KPI 报表生成
- [ ] 零产出源清单可直接用于降频

---

## S1.6 端到端验收 + 文档（0.5 天）

1. 跑一次：collect（7 源）→ import → radar 日报 → coverage/KPI。
2. 更新 README/SKILL、写 `references/runbook.md`（怎么加源/改 cadence/排障）。
3. 记录失败源与手工兜底。

**S1 总验收（全绿才进 S2）**
- [ ] sources.json 覆盖 119+ 新源，validate 通过
- [ ] 7 adapter 跑通，失败隔离
- [ ] 2 订阅触发器或 manual 兜底
- [ ] coverage 自动回写
- [ ] KPI 报表
- [ ] 单测全过
- [ ] 端到端一次成功（collect→import→radar）

---

## 风险与兜底

| 风险 | 兜底 |
|---|---|
| API 变更/封禁 | adapter 标 blocked + 搜索式检索 + 人工 |
| 登录/验证码/反爬 | 不绕过；转 manual |
| 限流 | 逐源延迟、单源上限、夜间跑 |
| 数据量过大 | 每源 cap 50 条，分页可配 |
| 密钥泄露 | 只用环境变量，不写仓库 |
| 与并发编辑冲突 | 采集写 raw/，import 才写台账；导入去重 |

---

## 交付顺序

S1.1（源表）→ S1.2（框架）→ S1.3（7 adapter）→ S1.4（订阅）→ S1.5（回写/KPI）→ S1.6（验收）。

每步完成给一次"门槛报告"，不达标不进下一步。
