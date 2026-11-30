# S3 规划 · 清洗、补齐、核实、合并

> 目标：s3-ledger（668 条）→ 可信、字段完整、去重、可合并的正式赛事库。
> 原则：只做清洗/核实/合并，不重新采集（S2 已冻结）；不评分（S4）；不确定就标"待核"，不编造。
> 周期：3–4 天。

---

## S3 七步

| 步 | 做什么 | 产出 | 进入下一步的门槛 |
|---|---|---|---|
| **S3.0 输入冻结**（已完成） | 冻结 s2-deduped 683 条；记录 S2 遗留（55 未扫、10 blocked、8 登录） | 冻结清单 | 输入可复现 |
| **S3.1 实体归并 v2**（已完成） | 同 URL（名称相似才并）、同 host 近似名、届次归一 | `s3-ledger.json` 668 条 | 已合并 15 条；残留交 S3.5 |
| **S3.2 字段补齐**（1–1.5 天） | 补 12 个必填字段，优先级：现金结构 > 双截止 > 资格 > 兑现方式 > 工时 > 官方入口 | `s3-enriched.json` + 完整度报告 | 必填完整度 ≥70%（S/A ≥90%）；未知标 null |
| **S3.3 币种/档位/日期归一**（0.5 天） | KRW/INR/TWD 汇率、>1 亿 sanity、截止时区、过期→closed、档位重算 | 归一后的台账 | 无异常金额；档位可复算；过期不再算在窗 |
| **S3.4 质量抽检 20 条**（0.5 天） | 按档位/证据分层抽样，核对名称/金额/截止/入口/证据；记录 corrections | 抽检报告 + 修正记录 | 抽检错误率 ≤10% |
| **S3.5 残留重复清理**（0.5 天） | 名称模糊 + host + 截止日 + 主办；同一赛事多源合并 | 最终去重台账 | 剩余重复 ≤2% |
| **S3.6 合并决策与执行**（0.5 天） | 新条目 vs 现有 80 条：add/update/keep；ID 分配；备份；写入正式台账 | `data/contests.json`（新版本）+ 合并报告 | 0 错误、雷达可跑、可回滚 |
| **S3.7 验收与 S4 交接**（0.5 天） | 指标：完整度、A/B 比例、重复率、过期率、在窗现金数 | S3 验收报告 | 全部达标 |

---

## S3.2 字段补齐怎么做（核心）

优先级与来源：
1. **现金结构**：从 `cash_structure_text`/notes 提取档位、名额、金额；能算 EV 的写 `cash_structure`，不能算留 `missing`
2. **双截止**：adapter 已有字段直接用；笔记/官方页里提日期则抽取；未知 null
3. **资格**：从 eligibility/notes 提取学生/企业/地区/语言/团队
4. **兑现方式**：现金/准现金/资助；官方原文有才写
5. **工时**：交付物类型 + 体量规则折算；标"估算"
6. **官方入口**：url 为空时补主办页/赛事页

方法：规则抽取优先 → 按源 adapter 结构化 → 人工/LLM 读官方页只提事实。**任何字段没有依据就留 null 并标待核。**

---

## S3 不做

- 不重新采集（新源/未扫源在 watchlist，12-15 再扫）
- 不评分、不排序（S4/S5）
- 不把 C 级金额当事实
- 不合并到正式台账，直到 S3.4 抽检通过

---

## 验收指标（S3.7）

| 指标 | 目标 |
|---|---|
| 必填字段完整度 | ≥70%（S/A ≥90%） |
| 证据 A/B 占比 | ≥60% |
| 剩余重复率 | ≤2% |
| 过期项 | 全部标 closed，不混在窗 |
| 异常金额 | 0 |
| 合并后 | 雷达可跑、0 解析错误、可回滚 |

---

## 可借鉴机制（来自已学习的同类项目）

| S3 步 | 项目 | 机制 | 怎么用 |
|---|---|---|---|
| S3.1 / S3.5 归并 | openerai/ai-contest-radar | `same_contest` 三重判重：名称归一 + 包含关系 + 截止日差 ≤3 天 + 相似度 0.90 兜底 + `alsoFrom` 回填 | 替换我们"同 host 相似就并"的粗规则；避免误并同名不同届 |
| S3.1 / S3.5 归并 | cn-contest-radar | `v_edition_best`：manual > crawl、confidence 仲裁；`region` 不被 `online` 冲掉 | 同一赛事多源冲突时保留人工/高置信字段 |
| S3.2 字段补齐 | Hello-CTFtime | GitHub Issue + LLM 抽取 → PR → 人工审核 | 用 LLM 从官方页抽 12 字段，人工审；事实必须带 source_url |
| S3.2 字段补齐 | openerai/ai-contest-radar | 三层分工：自动采集 / 厂商监控 / 人工复核 | 字段补齐分三档：规则、adapter、人工 |
| S3.2 / S3.3 | aigc-opportunity-radar | 内嵌 JSON Schema 校验 + `record_count` 对账 | 每批必过 schema；条数对不上就停 |
| S3.3 归一 | cn-contest-radar | `status.py` 读时派生状态（不写死） | 过期/进行中按当前时间派生，避免数据腐烂 |
| S3.3 / S3.7 | openerai/ai-contest-radar | `SANITY_RATIO=0.5` 熔断 + 45 天陈旧治理 | 单批条数骤降 >50% 就熔断；45 天未核标 stale |
| S3.4 抽检 | openerai/ai-contest-radar | `verify_contests.py`：dead/ended/drift/unknown 四类复核 | 抽检按这四类查，不只查金额 |
| S3.6 合并 | aigc-opportunity-radar | `.tmp-<pid>` → rename 原子替换；失败保留旧快照 | 合并正式台账用原子写 + 备份，坏数据不落盘 |
| S3.6 合并 | cn-contest-radar | `content_hash` 短路；confidence 只升不降 | 重复导入不重写；新证据置信度更高才覆盖 |
| S3.7 验收 | hackathons-ics | 稳定 UID + CHANGELOG 分 Added/Removed/Rescheduled/FAIL/EMPTY | 每次合并出变更清单，可追溯 |
| 反例 | 0xarchit/hackathon-api | 只按 `lower(title)` 去重 | 不采用；会误并不同届同名赛 |

### 最该在 S3 立刻用的 3 个

1. **`same_contest` 三重判重**（S3.5）——解决我们"近似名+同 host"的误并风险
2. **JSON Schema + record_count + 原子替换**（S3.3/S3.6）——保证合并坏数据不落盘
3. **`verify_contests` 四类复核 + CHANGELOG**（S3.4/S3.7）——抽检不是抽查金额，是查 dead/drift/unknown
