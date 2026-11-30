# 学习验收矩阵（S1.7）

> 目标：参考项目优点「已吸收」或「已排期」，且源覆盖 100%。

| 项目 | 源数 | 我们覆盖 | 学到的机制 | 状态 |
|---|---|---|---|---|
| ye4wzp/ai-contest-radar | 10 | 100% | 每源一脚本一文件；每日 cron；合并去重；飞书提醒；CF 浏览器 | 已吸收 3 / 已排期 2 |
| hhduskhh/cn-contest-radar | 10 | 100% | 增量模式；反爬守卫；限速/429；健康状态；届次时间线 | 已排期 6 |
| TerexitariusStomp/hackathons-ics | 6 | 100% | 一平台一模块；聚合 API 覆盖 9 平台；ICS | 已吸收 1 / 已排期 2 |
| jackroc/aigc-opportunity-radar | 4 | 100% | 地区分片；JSON Schema；策展层；匹配器 | 已吸收 1 / 已排期 2 |
| ProbiusOfficial/Hello-CTFtime | 4 | 100% | CTFtime RSS；Issue+LLM 抽取；状态派生 | 已排期 3 |
| Hackathon-Radar/hackathons | 7 | 100% | API→README 发布；diff commit；workflow 保活 | 已排期 1 |
| 0xarchit/hackathon-api | 9 | 100% | 可插拔 Fetcher；每源超时；错误隔离；内部 JSON 优先 | 已吸收 1 / 已排期 1 |
| openerai/ai-contest-radar | 12 | 100% | 三层分工；SANITY 熔断；same_contest 去重；45 天治理 | 已排期 3 |

## 结论

- 8/8 项目源覆盖 **100%**（未具名/内部端点已排除或映射）。
- 37 条机制：已吸收（本阶段落地）/ 已排期（S2–S6）/ 不采用（合规原因）。
- 源总数 **294**，超过任一参考项目；31/31 省份。
