# Adoption Backlog · 从同类项目吸收的机制

> 状态：✅ 已吸收（本阶段已落地）｜🕒 已排期（明确在后续阶段）｜➖ 不采用（说明理由）
> 对应路线：S2 全量扫、S3 清洗、S4 评分、S5 匹配。

| # | 来源项目 | 机制 | 优先级 | 状态 | 落地位置 |
|---|---|---|---|---|---|
| 1 | ai-contest-radar | 每源一个 fetch 脚本 + 每源一个数据文件 | P0 | ✅ 已吸收 | `scripts/adapters/` + `data/raw/<date>/` |
| 2 | ai-contest-radar | 每日定时（GitHub Actions cron） | P1 | 🕒 已排期 | S2 运营：定时采集（本机 scheduled task 或 CI） |
| 3 | ai-contest-radar | 合并去重 + 静态页 | P1 | ✅ 部分吸收 | `bank --import-findings` 去重；工作台已静态 |
| 4 | ai-contest-radar | 飞书截止提醒（7/3/1/0 天） | P2 | 🕒 已排期 | S2 通知层（可复用现有机器人） |
| 5 | ai-contest-radar | CompeteHub 用 Patchright + cf_clearance 过 CF | P2 | 🕒 已排期 | S2 可选：浏览器采集器（仅对高价值 SPA） |
| 6 | cn-contest-radar | 增量模式（已知 ID + 连续空闲页停） | P0 | 🕒 已排期 | S2 采集器：`--incremental` |
| 7 | cn-contest-radar | 反爬守卫（期望 JSON 返回 HTML 报警） | P0 | 🕒 已排期 | S2 `adapters/base.py` 增加 guard |
| 8 | cn-contest-radar | 限速/429/Retry-After | P0 | 🕒 已排期 | S2 `HttpClient` 增强 |
| 9 | cn-contest-radar | 源健康状态（上次成功/连续失败/最近错误） | P1 | 🕒 已排期 | S2 `coverage --kpi` 增列 + 采集日志 |
| 10 | cn-contest-radar | 届次（edition）时间线 | P2 | 🕒 已排期 | S3 实体归并：contest/edition 两层 |
| 11 | cn-contest-radar | 人工种子补历史（seeds） | P2 | 🕒 已排期 | S3 历史赛事回填 |
| 12 | hackathons-ics | 一个聚合 API 覆盖 9 个海外平台（hackathon-api） | P1 | 🕒 已排期 | S2 adapter（自建 Go 服务或静态导出） |
| 13 | hackathons-ics | ICS/日历输出 | P2 | 🕒 已排期 | S6 产品化（订阅式日历） |
| 14 | hackathons-ics | 每平台一个 source 模块 | P0 | ✅ 已吸收 | 已新增 DoraHacks/ETHGlobal 等 8 个源 |
| 15 | aigc-opportunity-radar | 按地区分片（cn-national/cn-local/global） | P2 | 🕒 已排期 | S3 数据分片 + 覆盖矩阵 |
| 16 | aigc-opportunity-radar | JSON Schema 校验 | P1 | ✅ 已吸收 | `assets/profiles/schema.json` + 字段校验 |
| 17 | aigc-opportunity-radar | 策展层（人工编辑机会） | P2 | 🕒 已排期 | S3 人工补录通道（bank --add） |
| 18 | aigc-opportunity-radar | 匹配器（偏好→推荐） | P0 | 🕒 已排期 | S5 `match.py` |
| 19 | Hello-CTFtime | 垂直赛（CTF）聚合 | P2 | 🕒 已排期 | S2 补 CTF 类源（如需要） |
| 20 | Hackathon-Radar | 海外列表维护 | P2 | 🕒 已排期 | S2 海外订阅轮换 |
| 21 | Hello-CTFtime | CTFtime 三条 RSS（upcoming/running/archive） | P1 | 🕒 已排期 | S2 加 CTFtime RSS adapter |
| 22 | Hello-CTFtime | GitHub Issue 模板 + LLM 抽取 → PR → 人工审核 | P2 | 🕒 已排期 | S3 人工补录通道（比纯手工快） |
| 23 | Hello-CTFtime | 状态不入库，按当前时间派生（UTC+8） | P2 | 🕒 已排期 | S3 生命周期派生 |
| 24 | openerai/ai-contest-radar | `SANITY_RATIO=0.5` 熔断（异常时宁可不出数） | P0 | 🕒 已排期 | S2 采集器增加 sanity 检查 |
| 25 | openerai/ai-contest-radar | `same_contest` 三重去重（norm_title + 包含关系 + deadline 差≤3天 + 相似度0.90 + alsoFrom 回填） | P0 | 🕒 已排期 | S3 去重引擎 |
| 26 | openerai/ai-contest-radar | 三层分工：自动采集 / 厂商监控（sitemap+新闻）/ 人工复核 | P1 | 🕒 已排期 | S2/S3 分层 |
| 27 | 0xarchit/hackathon-api | 可插拔 Fetcher + 每源独立超时 + 错误隔离；先挖内部 JSON，HTML 兜底 | P0 | ✅ 已吸收（错误隔离） | `adapters/base.py` 已有隔离；超时/优先级 S2 增强 |
| 28 | AlgoRadar（参考） | 用 clist.by 当元聚合器（10min 缓存） | P2 | 🕒 已排期 | S2 可加 clist.by 源 |
| 29 | Hackathon-Radar | 每日 curl 自家 API → 覆盖 README → 有 diff 才 commit → 自动 enable workflow | P2 | 🕒 已排期 | S6 自动化（GitHub Actions 保活） |
| 30 | learn-a 深读 | 原始响应永久留 `raw_json` + `content_hash`（抓取与解析解耦、可回放重解析） | P0 | 🕒 已排期 | S2 采集落盘 + S3 重解析 |
| 31 | learn-a 深读 | 首页空即抛错（源健康度落库、连续失败标红） | P0 | 🕒 已排期 | S2 guards + S2.5 健康状态 |
| 32 | learn-a 深读 | 校验不通过保留上一份快照 + 条数对账 + `.tmp`→rename 原子替换 | P0 | 🕒 已排期 | S3 写盘策略 |
| 33 | learn-a 深读 | content_hash 短路、置信度只升不降、region 不被 online 冲掉 | P1 | 🕒 已排期 | S3 持久化 |
| 34 | learn-a 深读 | 视图 `v_edition_best` 按 manual>crawl、confidence 仲裁 | P1 | 🕒 已排期 | S3 实体归并 |
| 35 | learn-a 深读 | ICS UID 稳定 + CHANGELOG 分 Added/Removed/Rescheduled/FAIL/EMPTY | P2 | 🕒 已排期 | S6 订阅输出 |
| 36 | learn-a 深读 | Turnstile/`cf_clearance` + Next.js RSC 分片解析 | P2 | 🕒 已排期 | S2 可选浏览器采集 |
| 37 | learn-a 深读 | 内嵌迷你 JSON Schema + record_count 对账 | P1 | 🕒 已排期 | S3 校验层 |

## 明确不采用

| 机制 | 原因 |
|---|---|
| 直接搬运他人聚合数据作为事实 | 违反"回官方页"纪律；只作 C 级线索 |
| 登录墙/验证码硬抓 | 合规风险；标 manual |
| 把学生/英文赛直接剔除 | 产品中性：只打标签，由 profile 过滤 |
