# S3 规划 v2 · 清洗—补齐—核实—合并

> 输入：`data/staging/s3-ledger.json`（668 条，S3.1 初版归并后）
> 输出：可合并、可评分、可追溯的正式赛事库
> 周期：4–5 天 ｜ 原则：不确定标"待核"，不编造；坏数据不落盘。

---

## 完成定义（DoD）

- 必填 12 字段完整度 ≥70%（S/A 档 ≥90%）
- 剩余重复 ≤2%
- 异常金额 = 0；过期项全部 closed
- 抽检 20 条错误率 ≤10%
- 合并后 `data/contests.json` 可跑雷达、0 解析错误、可回滚
- 每次变更都有 CHANGELOG（Added/Updated/Skipped/FAIL）

---

## 七步

### S3.0 输入冻结（已完成）
- 冻结 s2-deduped 683 条；记录 S2 遗留（55 未扫、10 blocked、8 登录）
- watchlist：`data/staging/s2-watchlist.json`（12-15 / 01-05 复扫）

### S3.1 归并增强 v2（0.5 天，当前进行中）
- 用 `same_contest` 规则替换"同 host 相似就并"的粗规则：
  1. 名称归一 + 包含关系
  2. 截止日差 ≤3 天
  3. 相似度 ≥0.90 兜底
  4. 合并后 `alsoFrom` 回填来源
- 保留人工/高置信字段（manual > crawl；region 不被 online 覆盖）
- 产出：`data/staging/s3-merged.json` + 归并日志
- 门槛：抽 10 组人工核对无误并；重复残留 ≤3%

### S3.2 字段补齐（1.5 天，核心）
- 字段优先级：现金结构 > 双截止 > 资格 > 兑现方式 > 工时 > 官方入口
- 三档：
  1. **规则抽取**：从 facts/notes/description 提金额、日期、资格
  2. **adapter 结构化**：开放原子/天池/Devpost 等已有字段直接用
  3. **人工/LLM 官方页**：只提事实，必带 `source_url + checked_at`；无依据留 null
- 先补 S/A 且在窗的条目，再补其余
- 产出：`data/staging/s3-enriched.json` + 完整度矩阵
- 门槛：整体 ≥70%，S/A ≥90%；抽 10 条无编造

### S3.3 归一 + 校验（0.5 天）
- 币种：KRW/INR/TWD 汇率；>1 亿自动置空待核
- 日期：统一 CST；状态按当前时间派生（过期→closed）
- 档位：按 `grade_for_cash` 重算
- 校验：JSON Schema + `record_count` 对账（与输入条数一致）
- 原子写：`.tmp` → rename，失败保留旧快照
- 门槛：schema 错误 0；异常金额 0；过期不混在窗

### S3.4 质量抽检 20 条（0.5 天）
- 分层抽样：S/A/B/C × 在窗/常设/海外/政府
- 按 `verify_contests` 四类查：
  - `dead`（页面 404/域名失效）
  - `ended`（已截止）
  - `drift`（金额/日期与原文不一致）
  - `unknown`（无法核实）
- 记录 corrections；错则回填
- 门槛：错误率 ≤10%

### S3.5 残留去重（0.5 天）
- 在 S3.1 基础上再跑 same_contest + URL host + 截止日
- 同一赛事多源合并；`alsoFrom` 保留来源
- 门槛：剩余重复 ≤2%；抽 10 组无误并

### S3.6 合并决策与执行（0.5 天）
- 规则：现有 80 条命中 → update（置信度只升不降）；未命中 → add；冲突 → 记 corrections
- `content_hash` 短路：内容没变不重写
- 原子替换 + 备份 `contests.bak-<date>.json`
- 变更清单：Added/Updated/Skipped/FAIL
- 跑雷达 + 测试；确认可回滚
- 门槛：0 解析错误、雷达可跑、变更清单完整

### S3.7 验收与 S4 交接（0.5 天）
- 指标：完整度、A/B 比例、重复率、过期率、在窗现金数、EV 可算数
- 产出：`references/s3-acceptance.md`
- 交接：S4 输入 = 正式台账 + 完整度/置信度字段

---

## 风险与兜底

| 风险 | 兜底 |
|---|---|
| LLM 抽取编造 | 必须带 source_url；抽检 10 条；无源不写 |
| 归并误并 | same_contest 三条件；抽 10 组人工核对 |
| 字段补不齐 | 允许 null + 待核，不硬填 |
| 合并坏数据 | 原子替换 + 备份 + record_count 对账 |
| 与正式台账冲突 | 只 update 置信度更高者，其余记 corrections |

---

## 与 S2 的边界

- S2 已冻结：不重新采集；55 未扫源走 watchlist
- S3 只做清洗/核实/合并
- S4 才做评分（EV/工效/证据/匹配权重）
