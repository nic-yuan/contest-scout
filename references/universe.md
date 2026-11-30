# 赛事宇宙 v2（universe）· 收录什么、怎么描述

> 这是「数据库层」的定义，**不绑定任何用户偏好**。
> 用户偏好（地区/资格/现金门槛/工时/目标）在 `profile` 里运行时输入，由匹配层过滤。
> v2 变化：4 大类不变；新增 **subkind 小类字典**、**procurement/award 标签**、**事实/规则/估算三层字段**。

---

## 1. 大类（4 个，按"现金机制"分，稳定不变）

| kind | 现金机制 | 例子 |
|---|---|---|
| `race` | 评奖/排名发奖金 | 天池、Devpost、开放原子、极市 |
| `bounty` | 按件/按漏洞/按任务计价 | 补天、IssueHunt、Bugcrowd |
| `grant` | 资助/课题/需求方预算 | 唐山色选、科创中国、宁波揭榜 |
| `creator` | 按篇/按量稿费 | 华为码道、CSDN 征文 |

**不算赛事**：招聘、课程、纯广告、无奖励路演、已结束且无下届信息（归档不推荐）。

---

## 2. 小类 subkind（18 个，按"参与形式"分，可多选 1 个主类）

| kind | subkind | 含义 | 现有台账例子 |
|---|---|---|---|
| race | `hackathon` | 限时黑客松/创客马拉松 | Codegeist、地瓜机器人 |
| race | `algorithm` | 算法/建模赛 | 华为 Code Craft、OpenLET |
| race | `data_science` | 数据科学竞赛 | 天池、Zindi、DrivenData |
| race | `startup_pitch` | 创业赛/商业计划赛 | 珠海 OPC、泰州、中国创新创业大赛 |
| race | `leaderboard` | 打榜/榜单/评测榜 | 极市打榜、CCL25-Eval |
| race | `oss_contribution` | 开源贡献赛/PR 赛 | 开放原子 4 项、GSoC 类 |
| race | `conference` | 会议/峰会附带挑战 | 顶会 challenge |
| race | `design` | 设计/影像/内容赛（通常红线，仅存标签） | B站 AI 创造公开赛 |
| bounty | `bug_bounty` | 漏洞赏金/SRC | 补天、漏洞盒子、Bugcrowd |
| bounty | `dev_bounty` | 开发悬赏/开源赏金 | IssueHunt、Algora |
| bounty | `content_task` | 内容/测评/翻译任务 | SoduWork 测评 |
| bounty | `microtask` | 微任务/数据标注 | 众包平台 |
| grant | `talent_program` | 人才计划/人才评审 | 余杭海创未来 |
| grant | `tech_demand` | 揭榜挂帅/企业技术需求 | 唐山色选、宁波揭榜 |
| grant | `research_fund` | 科研经费/课题资助 | 国家/省基金类 |
| grant | `subsidy` | 后补助/贴息/产业化资助 | 余杭研发补助 |
| grant | `accelerator` | 加速器/孵化/训练营 | 各类加速营 |
| creator | `writing` | 征文/技术博文 | 华为码道创作季 |
| creator | `review` | 测评/体验报告 | SodoWork |
| creator | `template` | 模板/插件/技能征集 | 龙蜥 SkillHub |

> 设计类、奖项评选类不新增大类：`design` 归 race、`award` 作为标签；`procurement`（招标/采购）也作为标签归 grant/strategic，不单列。

---

## 3. 标签 tags（横切属性）

`award`（评选/案例征集）、`procurement`（招标/采购）、`design`（设计主体）、`student`、`english`、`remote`、`perennial`、`first_edition`、`gov_backed`、`bigtech`、`open_source`、`hardware`、`onsite`、`team`、`individual_ok`。

---

## 4. 标准字段（40 个，分 8 组）

> 核心 7 字段（借鉴黑客松.com）：name / organizer / first_source / registration_deadline / type / start / entry_url
> 再加：现金结构、资格、交付、竞争、证据——这些是 v2 新增的重点。

| 组 | 字段 |
|---|---|
| 标识 | `id`、`entity_id`、`season`、`edition`、`aliases` |
| 描述 | `name`、`organizer`、`organizer_type`、`kind`、`subkind`、`tags[]` |
| 地区 | `country`、`province`、`city`、`mode`（online/onsite/hybrid）、`onsite_days` |
| 资格 | `entity_types[]`、`student_allowed`、`team_size_min/max`、`language`、`age_limit`、`docs_required[]`、`registered_capital_min`、`local_presence_required` |
| 现金 | `currency`、`cash_max`、`cash_pool`、`winner_slots`、`cash_slots`、`cash_ratio`、`cash_per_winner`、`payment_form`、`payout_lag_days`、`tax_withholding` |
| 时间 | `deadline_registration`、`deadline_submission`、`event_start`、`event_end`、`runway_days`、`perennial` |
| 成本/约束 | `entry_fee`、`deposit`、`ip_assignment`、`exclusivity`、`stack_binding`、`onsite_required` |
| 交付 | `deliverable_type`、`deliverable_size`、`demo_required`、`repo_required`、`deploy_required`、`review_rounds` |
| 竞争/主办 | `participants`、`win_ratio`、`organizer_editions`、`track_record` |
| 证据/状态 | `url`、`source_urls[]`、`evidence`、`completeness`、`status`、`first_seen`、`last_verified` |

**缺失规则**：任何字段可为 `null`；`completeness = 已填关键字段/关键字段总数`；**不许用 0 或估值冒充未知**。

---

## 5. 证据等级与来源

| 级 | 含义 | 用法 |
|---|---|---|
| A | 官方页面/官方 API 原文 | 可直接入库 |
| B | 官方公告/公众号/邮件 | 可入库，标 B |
| C | 聚合站/媒体/第三方 | 只作线索，必须回官方 |

源权重：`层级分(S1.0/A0.8/B0.6/C0.4) × 时效 × 历史产出率 × 可核验率`。

---

## 6. 实体归并与去重

- `entity_id = f(主办规范化, 名称规范化, URL 域名, season)`；同赛事多版本合并，保留各 edition。
- 冲突：保留最早 A 级事实，其他来源全列 `facts[]`，标"待核"。
- 去重指标 ≤5%。

---

## 7. 生命周期

```
discovered → pending → verified → closed
                        ↘ excluded（红线/放弃，保留原因）
```
- 过期自动 `closed`；常设 `perennial=true` 每轮复检；不删除。

---

## 8. kind 判定规则（避免再挂错）

1. 先看**现金机制**：评奖 → race；按件 → bounty；预算/资助 → grant；稿费 → creator。
2. 再看**参与形式**定 subkind（见第 2 节）。
3. 一个活动只归一个 kind + 一个主 subkind；跨形态的用 tags 补充。
4. 例：#55 余杭海创未来 = grant/talent_program（不是 race）；#42 华为难题揭榜 = grant/tech_demand；极市打榜 = race/leaderboard。

---

## 9. 属性字典（产品中性）

| 属性 | 取值 |
|---|---|
| 语言 | zh / en / both |
| 主体 | individual / student / individual_business / opc / ltd / both / team |
| 地区 | global / national / province / city / remote_only |
| 现金档 | pure_cash / cash_equiv / strategic |
| 红线标签 | student_only / english_only / entry_fee / voting_ranked / on_camera_required / media_as_subject / region_excluded / invitation_only / qualification_required / age_limit / sales_followup_required |
| 目标 | cash / portfolio / credibility / customers / long_term |

**唯一固定的是字段和取值；偏好全部由 profile 运行时决定。**

---

## 10. 不做什么

- 不把聚合站当事实源；不绕过登录墙/验证码；不批量抓公众号。
- 不提前剔除学生/英文/付费/视频主体——入库打标签，由 profile 决定过滤。
- 不在 S0 重分类现有台账（S3 清洗时统一重排，避免与采集冲突）。
