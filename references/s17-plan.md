# S1.7 计划：先学同类项目，再补源清单

> 目标：**我们的源要比所有参考项目都全**。
> 方法：逐个学习 GitHub 同类项目 → 提取"源清单 + 扫描方法 + 可借鉴机制" → 按我们的品类矩阵补源 → 验收 250–300 源。

---

## 阶段 L：逐个学习（2–3 小时）

### L0 准备（10 分钟）
- 建 `references/github-projects-study.md`（每个项目一张卡片）
- 建 `data/learned-sources.json`（所有项目源清单的并集，去重前）
- 建 `references/adoption-backlog.md`（可借鉴机制，P0/P1/P2）

### 学习清单（逐个来，每个 20–30 分钟）

| # | 项目 | 重点学什么 |
|---|---|---|
| L1 | `ye4wzp/ai-contest-radar` | 9 源清单、每源一 fetch 脚本、GitHub Actions 日报、飞书提醒、CompeteHub 反爬方案 |
| L2 | `hhduskhh/cn-contest-radar` | 9 crawler、增量模式（已知 ID + 空闲页停）、反爬守卫、HttpClient 限速/429、源健康状态、届次时间线 |
| L3 | `TerexitariusStomp/hackathons-ics` | 海外平台源、**0xarchit/hackathon-api 一个接口覆盖 9 平台**、ICS 输出 |
| L4 | `jackroc/aigc-opportunity-radar` | 人工策展 + 按地区分片（cn-national/cn-local/global）+ JSON Schema + 匹配器 |
| L5 | `ProbiusOfficial/Hello-CTFtime` | CTF 赛事聚合的源与历史数据维护方式 |
| L6 | `Hackathon-Radar/hackathons` | 海外 hackathon 列表的更新与组织方式 |
| L7 | `0xarchit/hackathon-api` | 聚合 API 覆盖哪些平台、字段、是否可自建 |
| L8 | 其他高相关（openerai/ai-contest-radar、dev261004/HackRadar 等） | 只扫源清单，有增量就记 |

### 每个项目的卡片模板
1. 项目地址 / stars / 最近更新
2. **源清单**：数量、名称、URL、采集方式（API/HTML/搜索/人工）、能否复用
3. **扫描架构**：adapter 组织、HTTP 层、重试/限速、反爬守卫、增量策略、调度
4. **数据模型/去重**：字段、ID、去重键、证据
5. **自动化/提醒**：cron、Actions、飞书/邮件
6. **可借鉴 3–5 点**（进 adoption backlog）
7. **可加入我们的源**（进 learned-sources.json）
8. 风险/不可复用点

### L 阶段产出
- `references/github-projects-study.md`（8 张卡）
- `data/learned-sources.json`（源并集，带来源项目）
- `references/adoption-backlog.md`（机制改进清单，分 P0/P1/P2）

### L 阶段验收
- [ ] 8 个项目都有卡片
- [ ] learned-sources.json 至少覆盖每个项目的"源清单"
- [ ] 每个项目给出"我们缺的源"清单
- [ ] adoption backlog 至少 8 条，带优先级

---

## 阶段 G：按品类补源（2–3 小时）

### G0 合并学习到的源（20 分钟）
- 把 learned-sources.json 与现有 140 条源去重（按域名/id）
- 补进 `sources.json` + `coverage.json`，打 tier/access/yield
- 验收：`sources.py --validate` 通过；learned 源的复用率 ≥80%

### G1 省级行政区（约 50–60 个）
- 31 省/直辖市/自治区：人社厅 + 科技厅（工信厅按需）
- 重点城市：杭州、苏州、深圳、广州、成都、武汉、南京、合肥、西安、长沙等
- 来源：政府官网/人才办/园区
- 验收：31/31 省份至少 1 个源；直辖市 + 重点城市覆盖

### G2 大厂缺口（约 25 个）
- 拼多多、网易、快手、滴滴、携程、美团（已有 tech）、京东（已有云）
- 车企：理想、小鹏、蔚来、比亚迪
- 视觉/大模型：旷视、云从、依图、第四范式、月之暗面、百川、零一万物、阶跃
- 芯片：寒武纪、地平线、摩尔线程
- 大厂海外赛区

### G3 海外挑战平台（约 10 个）
- XPRIZE、Challenge.gov、InnoCentive/Wazoku、Dev Hackathons、Hackathon.com 已收
- Kaggle 类已收；补 Codabench、AIcrowd 已收、Codalab
- 验收：英文红线标签齐全

### G4 行业垂直 + 会议 challenge（约 20 个）
- 医疗、金融、制造、能源、农业、交通
- 顶会 challenge（CVPR/ICCV/NeurIPS/ACL/KDD 等 workshop challenge）
- 展会/峰会附带赛

### G5 创作平台活动中心（约 15 个）
- 微信/头条/百家/小红书/B站/知乎/掘金/CSDN/InfoQ/腾讯云/阿里云/视频号/开源中国
- 每个平台的"活动中心"单独建源，而不是只列平台

### G6 验收
- [ ] 源总数 ≥250（目标 250–300）
- [ ] 31/31 省份覆盖
- [ ] 每个参考项目的源，我们能覆盖 ≥90%（不可用的写明理由）
- [ ] `sources.py --validate` 通过
- [ ] 覆盖矩阵输出：品类 × 地区 × 采集方式
- [ ] 输出 `references/source-map-v2.md`

---

## 阶段 A：机制改进（可与 G 并行，S2 前完成）

从学习中提炼，按优先级：

| 优先级 | 改进 | 来源项目 |
|---|---|---|
| P0 | 增量模式（已知 ID + 连续空闲页停止） | cn-contest-radar |
| P0 | 反爬守卫（期望 JSON 返回 HTML 时报警） | cn-contest-radar |
| P0 | 限速/429/Retry-After | cn-contest-radar |
| P1 | 源健康状态（上次成功/连续失败/最近错误） | cn-contest-radar |
| P1 | GitHub Actions 每日定时 | ai-contest-radar |
| P1 | 聚合 API adapter（hackathon-api 覆盖 9 平台） | hackathons-ics |
| P2 | 按地区分片数据 + Schema 校验 | aigc-opportunity-radar |
| P2 | ICS/日历输出、飞书提醒 | ai-contest-radar |

---

## 执行顺序与对齐点

1. **L1–L8**：每个项目一张卡，做完给 3 句话总结（源数/方法/可借鉴）
2. **L 汇总**：给源并集 + 缺口清单 + adoption backlog
3. **G0**：合并学习源 → 报增量
4. **G1–G5**：每批补完报"新增多少、覆盖哪类"
5. **G6**：源表 v2 验收报告
6. 全绿后进 S2 全量扫

每步做完对齐一次，不一次推到底。
