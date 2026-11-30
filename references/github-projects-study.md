# GitHub 同类项目学习卡片

> 逐个学习，记录：源清单、扫描方式、数据模型、可借鉴机制、我们缺的源。
> 状态：L1 进行中（learn-a 待回）；L2–L8 已回。

---

## L2 · ye4wzp/ai-contest-radar

- **stars**：1 ｜ 每日更新（GitHub Actions ~07:17）
- **架构**：每源一个 `scripts/fetch_<源>.py` + `data/sources/<源>.json`；`build_data.py` 合并去重；零后端静态页。
- **源（9）**：天池（v3 proxy API）、DataFountain（API）、ModelScope（API）、腾讯云黑客松（HTML）、AIBetas 日历（HTML）、Devpost（API）、MLH（HTML）、mlcontests（聚合）、CompeteHub（Patchright + cf_clearance）。
- **数据模型**：id/name/organizer/official_url/type/tags/city/prize/start/deadline/end/signup/description/sources。
- **可借鉴**：每源一脚本一文件；每日 cron；合并去重；飞书 7/3/1/0 天提醒；CompeteHub 用浏览器过 CF。
- **我们缺的源**：AIBetas、mlcontests、腾讯云黑客松独立页 —— 已补。

## L3 · hhduskhh/cn-contest-radar

- **stars**：1 ｜ 每周爬取 + 手动触发
- **架构**：9 个 crawler（蓝桥杯/CCPC/ICPC/天池/讯飞/飞桨/DataFountain/和鲸/睿抗），`BaseCrawler` + 统一 `HttpClient`（限速/重试/429）、`guards.py` 反爬检测、增量模式（已知 ID + 连续空闲页停）、届次时间线、源健康状态。
- **数据模型**：EditionDraft（届次级），结构化接口与新闻通知统一产出。
- **可借鉴**：增量、守卫、限速/429、健康状态、届次、人工种子。
- **我们缺的源**：蓝桥杯、CCPC、ICPC、和鲸、睿抗 —— 已补。

## L4 · TerexitariusStomp/hackathons-ics

- **架构**：每平台一个 `sources/<平台>.py`，生成 ICS；核心用 `0xarchit/hackathon-api` 聚合 API。
- **源**：Devfolio/Unstop/Devpost/MLH/HackerEarth/Hack2Skill/ReSkill/WhereUElevate/Devnovate（聚合 API）+ Colosseum/DoraHacks/EncodeClub/ETHGlobal/ETHStars/lablab/manual。
- **可借鉴**：一个聚合 API 覆盖 9 平台；每平台模块化；ICS 订阅。
- **我们缺的源**：Hack2Skill/ReSkill/WhereUElevate/Devnovate/DoraHacks/Colosseum/EncodeClub/ETHGlobal/ETHStars —— 已补。

## L5 · jackroc/aigc-opportunity-radar

- **架构**：人工策展 + 分片数据集（`cn-national` / `cn-local` / `global`）+ JSON Schema + 匹配器 + 上游同步。
- **可借鉴**：按地区分片；Schema 校验；策展层与匹配器分离；`manifest` 描述数据集。
- **我们缺的源**：无直接源（策展型），但数据组织方式已借鉴（universe/profile schema）。

## L6 · ProbiusOfficial/Hello-CTFtime

- **stars**：182 ｜ 每日更新
- **架构**：国际赛事 100% 来自 CTFtime 三条 RSS（upcoming/running/archive）；国内赛事靠 GitHub Issue 模板 + Kimi K2 抽取 → 自动 PR → 人工审核。产物 JSON/.ics/.md/.b64。
- **注意**：实测 `CN.json` 为 `{"total": 0}`，国内通道实际没有产出。
- **可借鉴**：RSS 源、Issue+LLM 抽取、状态按当前时间派生、多格式产物。
- **我们缺的源**：CTFtime RSS —— 已排期（P1）。

## L7 · Hackathon-Radar/hackathons

- **架构**：只是发布管道：每天 03:17 UTC `curl` 自家闭源 API → 覆盖 README → 有 diff 才 commit → 自动 enable workflow 防 60 天停用。
- **注意**：README 声称 34+ 平台，但只点名 6 个（Devpost/MLH/Devfolio/ETHGlobal/DoraHacks/Luma），仓库内无采集代码 —— 标 unverified。
- **可借鉴**：自动化保活、diff 发布。
- **我们缺的源**：仅未具名平台（不追）。

## L8 · 0xarchit/hackathon-api

- **stars**：11 ｜ Go 服务
- **架构**：9 个 Fetcher + 并发 fan-out（每源 45s 超时、错误静默丢弃）+ go-cache（代码 15min）；6 个源直接请求内部 JSON API；Devfolio 从 `__NEXT_DATA__` 的 `dehydratedState` 解析；去重只按 `lower(title)`（缺陷）。
- **可借鉴**：可插拔 Fetcher、每源超时、错误隔离、先挖内部 JSON、HTML 兜底；去重需加强。
- **我们缺的源**：已通过其清单补齐 9 平台。

## 参考项目

- **openerai/ai-contest-radar**：三层采集分工（自动/厂商监控/人工复核）、`SANITY_RATIO=0.5` 熔断、`same_contest` 三重去重、45 天陈旧治理、`?v=` 缓存破坏。
- **AlgoRadar**：把 `clist.by` 当元聚合器，10min 缓存。
- **eventio**：7 个抓取器（README 写 70+，实际不符）。
- **hack-finder**：X 搜索 + Groq 抽取，依赖本地 cookie（不采用）。

---


## L1 深读补充（learn-a 组，读实现文件而非 README）

### ai-contest-radar（实现细节）
- `scripts/common.py`：Cloudflare Turnstile 过挑战后复用 `cf_clearance`（patchright + 有头 Chrome + xvfb）；Next.js RSC `self.__next_f` 分片拼接 + 平衡括号扫描。
- `build_data.py`：三重判重，且「同源内不按 URL 合并」是明确例外。
- 结论：它不只是"抓 API"，对 SPA/CF 站点有一套可复用的浏览器方案。

### cn-contest-radar（实现细节）
- `crawlers/guards.py`：**首页空即抛错**（把"跑通但 0 条"变成可见失败）。
- `pipeline/persist.py`：`content_hash` 短路（内容没变不重写）、置信度只升不降、`region` 不被 `online` 冲掉。
- `schema.sql`：视图 `v_edition_best` 按 manual > crawl、confidence 仲裁。
- `pipeline/status.py`：读出时纠正冻结状态（状态派生而非写死）。

### hackathons-ics（实现细节）
- `sources/*` 一源一 `fetch()`；ICS UID 稳定 `hack-<slug>-<kind>@`；CHANGELOG 分 Added/Removed/Rescheduled/FAIL/EMPTY；workflow 现场 `go build 0xarchit/hackathon-api` 当二手源。

### aigc-opportunity-radar（实现细节）
- `scripts/sync-upstream.mjs`：内嵌迷你 JSON Schema 校验器 + `record_count` 对账 + `.tmp-<pid>` → rename 原子替换，失败保留旧快照。
- `packages/dedupe`（eventio）：双轨哈希 + 模糊去重。

### 读到的坑（可直接省我们时间）
| 坑 | 处理 |
|---|---|
| 讯飞 `1999-09-09` 哨兵值 | 视为无截止 |
| 讯飞路径必须含 `/contests/` | 过滤非赛事页 |
| DataFountain 同页 UTC 与 +08:00 混用 | 统一转 CST，避免偏一天 |
| 天池平台型源不用比赛名当 sub_event | 否则 576 场压成 17 行 |
| 蓝桥接口在 `guoxinlanqiao.com` | 已收录（http 可达） |
| DoraHacks 有 AWS WAF、Luma 列表接口 404 | 标 search/manual，不硬抓 |

