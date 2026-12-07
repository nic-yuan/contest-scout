# CHANGELOG

## v1.2.3 · 2026-12-07

- 新增大厂低门槛现金赛源族：Playbook + source-playbook.json + 10 个官方/活动源
- 固定检索式（参与奖/前100名/投稿瓜分）与负词
- 新增赛事结构化字段：award_mode / participation_award / barrier_level
- 发布流程同步 source-playbook；数据 346、源 295/覆盖 292
## v1.2.2 · 2026-12-07

- 补 5 个大厂活动源：腾讯游点灵、QQ炫舞、腾讯游戏创作大赛、千问 AI、TRAE
- 新增 2 条低门槛现金赛：游点灵（前100名参与奖1000，12-08 17:00）、QQ炫舞小红书10万（12-20）
- 数据 346 条 / 源 287；游点灵在 mine/OPC 画像为重点攻
## v1.2.1 · 2026-12-07

- 日报/新机会排除 pending/discovered/D 级：D 级不再进今日动作与决策表
- 当前时间运行：绿联今天 23:59 为唯一今日动作；WhiteCircle 等 D 级移出
## v1.2.0 · 2026-12-07

- 数据：周更 344 条、数据日期 12-07，站点倒计时归零；过期 68 条默认隐藏
- 体验：倒计时按今天、过期隐藏、数据新鲜度横幅、移动端筛选 2 列
- 推荐：重点攻只保留可投+现金+理由；fit 子分；详情评分明细
- 画像：我的条件（9h/2h、现金门槛、学生/英文/线下/视频红线）
- 交互：onboarding/收藏/分享/偏好恢复；筛选记忆与可复制链接
- 自动化：weekly 缺 --all、S2/S3/S4/S5 日期硬编码全部修复；周更成功
- 门禁：C 级金额清零 + 规范化去重（policy_fix）
## v1.1.9 · 2026-12-07

- 全量管线日期统一走 `CS_DATE`：s2_fix / s3_enrich / s4_score / s5_match
- 修复 weekly 在 12-07 的 S2/S3/S4 日期硬编码
## v1.1.8 · 2026-12-07

- 修复 `s2_fix.py` 日期硬编码（2026-11-30）；全量周更在 12-07 跑到 S2 修复时失败
- `run_all.py` 向 S2 修复传递 `--date`
## v1.1.7 · 2026-12-07

- 筛选条件可复制为链接并恢复；筛选本地持久化
- 补充「我的条件」分享/持久化交互
## v1.1.6 · 2026-12-07

- 修复 weekly-full-refresh 采集步骤：`run_all.py` 调用 `collect.py` 缺少 `--all`，立即退出
- 每周全量采集恢复可执行；后续在 Actions 用 workflow_dispatch 验证
## v1.1.5 · 2026-12-07

- 修复 `window.__cs` 未暴露：onboarding / 收藏 / 分享 / 偏好持久化恢复
- 新增「我的条件」自定义画像（9h/2h、现金门槛、学生/英文/线下/视频红线）
- 移动端筛选 2 列、详情评分明细、筛选条件记忆
- 详情页评分明细；首页重点攻仅现金+未截止+有理由
## v1.1.4 · 2026-12-07

- P0：倒计时按当前日期；默认隐藏已截止；重点攻只保留可投+理由
- P0：数据过期横幅；源口径改为「登记 282 / 已核 116 / blocked 21」
- P0：移动端筛选/首页/列表布局修复
- P1：fit 解释、评分明细、访问新变化提示
## v1.1.3 · 2026-12-07

- 数据清洗：20 条新增中 10 条 C 级金额置空、状态改 pending；合并 #407/#418 重复
- 根目录测试恢复 68 通过；发布仓库同步 268 条
- 产品评审：按「原始目标 / 需求满足 / 易用性 / 界面交互」四维重评
## v1.1.2 · 2026-12-07

- SSOT：工作区为唯一事实源，`scripts/sync_release.py` 生成发布仓库；本地/仓库统一 250 条
- 精确时刻：过期按 HH:MM 判断；perennial 忽略陈旧 deadline
- 统一日报引擎 `daily_brief.py`：s5_match 唯一引擎、≤60 行、no-change 模式、D 级不进表
- 示例画像 `opc-9h.json`（9h/周、2h/天，自用）
- 清理发布仓库一次性脚本
## v1.1.0 · 2026-12-01

Phase 1：数据新鲜 + 留存 UI。

- 站点显示动态「数据截至 / 构建日期」
- 收藏 / 标记已投 / 标记放弃（localStorage）
- 分享单条赛事链接（`?item=id` 直达详情）
- 首次访问 onboarding：30 秒选画像
- 只看收藏筛选
- 日报过滤：已截止不进「今天能开始」，现金未核实不进重点攻
- GitHub Actions 失败自动建 Issue
- KPI 脚本 `scripts/kpi.py`
- 版本管理：VERSION / release.py / versioning.md
- 测试：68 通过

已知遗留（P1.2 数据长尾，v1.1.1 继续）：
- 全库 114 条 URL 为首页/列表，3 条无 URL
- EV 仅 23/249 可算
- 55 源未扫

## v7.2 · 2026-11-30（S6.4 定时 + 发布包）

- 注册 Windows 计划任务 `ContestScout-Daily`（每日 08:30），实测通过。
- GitHub 发布包构建脚本：脱敏数据、示例画像、CI、README/LICENSE；包内 65 测试通过。
- 聚合站生成中，完成后并入 `site/` 并重建。

## v7.1 · 2026-11-30（S6.3 runbook）

- `scripts/run_all.py --mode daily` 一键：匹配→4 日报→工作台；实测通过。
- `--mode full` 采集→S2→S3→S4→S5；`--allow-write` 才写台账；`--dry-run` 可预演。
- 日志 `logs/run-*.log`，失败落 `outputs/FAILED.md`。

## v7.0 · 2026-11-30（S6.2 工作台）

- 静态工作台 `outputs/index.html`：全部 249 条、4 画像切换、筛选/排序/对比/CSV。
- 双击入口：`打开工作台.cmd`。
- 下一步 S6.3 一键 runbook。

## v6.9 · 2026-11-30（S6.1 日报）

- 4 画像日报生成；mine 今日 3 / 本周 3 / 新机会 5 / 别碰 228。
- 修跨节重复、学生识别、开放日期、已截止动作。
- 下一步 S6.2 工作台。

## v6.8 · 2026-11-30（S6.0 交接完成）

- 249 条台账 + 4 画像快照；推荐 25 条 URL 可用率 25/25。
- 5 号造化补官网/资格/奖档；top50 结构 50/50，EV 6/50（G2 部分）。
- 下一步 S6.1 日报。

## v6.7 · 2026-11-30（S5 收口 + S6 规划）

- S5 收口：4 画像、249 条匹配、重点攻均值 7.29/10。
- 遗留 G2（EV top50）、G3（URL）转 S6 并行。
- S6 规划六步：交接清理 / 日报 / 工作台 / runbook / 定时 / 打包验收。

## v6.6 · 2026-11-30（S5 盲测第 2 轮）

- 第 2 轮：重评分的重点攻均值 **7.29/10**（目标 7），S5.5 通过。
- 新增安全域/漫剧/资格/大规模降权规则；合并工业文化 OPC 重复条目。
- S5 遗留 G2/G3：EV top50、URL 详情化。

## v6.5 · 2026-11-30（S5 盲测第 1 轮 + 规则迭代）

- 盲测 9 条均值 3.78/10，暴露视频/设备/资格/过期/竞争强度 5 类漏洞。
- 加硬过滤 + 竞争度估计 + 拥挤惩罚；2/4/7 进重点攻，3/6/8/9/10 出局。
- 第 2 轮盲测待打分：`outputs/s5-blind-test-mine-2.md`。

## v6.4 · 2026-11-30（S5 进行中）

- S5.0 中性库：73 条硬门槛状态恢复；红线移回 profile。
- S5.1 画像：`personal/mine.json` + `university-student-cn` / `enterprise-only-cn` / `opc-cn-cash`（均通过校验）。
- S5.2–S5.4：硬约束 + fit + 三档推荐；mine 重点攻 9 / 可看 40 / 别碰 201。
- S5.5：盲测 10 条已生成，待打分。
- 遗留：EV top50、URL 详情化（G2/G3）。

## v6.3 · 2026-11-30（S4 完成）

- S4.0–S4.5 全部完成：250 条评分台账；S/A 结构 100%；EV legacy=0；复算 10/10；65 测试通过。
- 迭代：clamp/structure/geo 改进；写回用台账数据重算；补评分测试。
- 数据缺口：URL 119、EV missing 227、competition/结构 null，留 S5 前优化。
- 验收：`references/s4-acceptance.md`。

## v6.2 · 2026-11-30（S3 收口）

- 按 A 决策收口：硬门槛 83 条标 excluded；过期/历史 145 条归档；正式台账 250 条。
- 雷达在窗 172、出局 78；备份 `contests.bak-20261130-close.json`。
- S4.0 待做：URL 详情化、EV 重算、S/A 缺口补。

## v6.1 · 2026-11-30（S3 完成）

- S3.1–S3.7 全部完成：680 条清洗 → 正式台账 396 条（新增 316、重复 54、0 解析错误）。
- 字段完整度 92.2%（S/A 93.7%）；过期 closed 296；异常金额置空 1；schema 错误 0。
- 抽检 20 条异常 10 条（dead/blocked/drift/unknown），已记录待处理；备份 `contests.bak-20261130-s3.json`。
- 验收：`references/s3-acceptance.md`、`outputs/s3-issues.md`。

## v6.0 · 2026-11-30（S3.2 字段补齐验收）

- 680 条字段补齐：现金 13、兑现方式 363、工时 555、交付截止 31、报名截止 252。
- 完整度：整体 **92.2%**、S/A **93.7%**（门槛 70%/90%）。
- 截止抽取改为「明确字段 + 关键词上下文」，修复误抓成立日期/2030 占位问题。
- 抽检 10 条无编造；136 条 S/A 进人工/LLM 队列。
- 输出 `data/staging/s3-enriched.json`、`outputs/s32-enrich-report.md`。

## v5.9 · 2026-11-30（S3.1 验收通过）

- same_contest 三重判重：683 → 680（3 组合并，均人工核对为真重复；2 对疑似为不同高校/赛道，故意不并）。
- 加届次/年份/主办相似度冲突保护；输出 `s3-merged.json`、`outputs/s31-merge-report.md`。
- 下一步 S3.2 字段补齐（12 字段，S/A 优先）。

## v5.8 · 2026-11-30（S3.1 实体归并）

- S3.1：s2-deduped 683 → s3-ledger **668**（同 URL 合并 9、同 host 近似合并 6；修正了按 URL 误并 295 条的问题）。
- 输出 `data/staging/s3-ledger.json`、`outputs/s3-report.md`。
- 下一步：字段补齐、抽检 20 条、合并决策。

## v5.7 · 2026-11-30（S2 补扫 + P0 修复）

- 补扫 5 批、126 个未检索源；raw 704、staging 722、去重后 683。
- 源级实际检索率 43%→60.7%（173/285）；未扫 56、blocked 11。
- P0 修复：source_id 285/285、C 级带金额 0（移除 ¥333 万未核）、重复合并 38 条、deferred 分类、KRW/INR/TWD 汇率与 >1 亿金额 sanity。
- 验收：`references/s2-acceptance.md`（v2）。

## v5.6 · 2026-11-30（S2 全量发现）

- S2 完成：8 批（auto/gov/bigtech/community/overseas/creator）跑完；raw 670 条、staging 688 条、0 解析失败、重复率 9.3%。
- 新增 CTFtime adapter（20 条）；8 个 adapter 中 7 真采 + 极市 blocked。
- 源状态 300 条：实际检索 138、deferred 127、manual 14、blocked 5。
- 验收：`references/s2-acceptance.md`；staging 可跑雷达（在窗 157）。
- 下阶段：S3 去重/实体归并/字段补齐/抽检合并。

## v5.5 · 2026-11-30（S1.7 源清单补全）

- 学习 8 个 GitHub 同类项目（ai-contest-radar / cn-contest-radar / hackathons-ics / aigc-opportunity-radar / Hello-CTFtime / Hackathon-Radar / hackathon-api / openerai-ai-contest-radar），产出 `references/github-projects-study.md`、`references/adoption-backlog.md`（37 条机制，已吸收/已排期/不采用）。
- 源表从 122 → **297 条配置（294 个覆盖源）**：省级 31/31、重点城市 15、大厂缺口 28、海外挑战/平台 5、垂直/会议 16、创作活动中心 13。
- 参考项目源覆盖率 **100%**（8/8 项目）；`sources.py --validate` 通过。
- 修好天池 adapter（v3 proxy API，9 条）；新增 `check_sources.py`、`s17_merge.py`、`s17_report.py`。
- 验收：`references/source-map-v2.md`；已知 25 个 URL 异常为 WAF/JS/no-url（非编造），已记录。

## v5.4 · 2026-11-30（S1 采集流水线）

- 源表 v2：`data/sources.json` 122 源，带 tier / access_method / weight / expected_yield；`scripts/sources.py` 校验/排序/矩阵。
- 采集器：`scripts/collect.py` + `scripts/adapters/`（base + 7 个 adapter），输出与 `bank --import-findings` 兼容。
- 7 个 adapter：开放原子（159）、DataFountain（10）、Devpost（50）、ModelScope（10）、科创中国（50）、天池（blocked）、极市（blocked）。
- 订阅触发：`scripts/ingest_subscription.py`（AI 赛事雷达 data.js 200 条 + manual.json 3 条；Hackathon Finder/CompeteHub 走人工）。
- 覆盖回写：采集后自动写 `coverage.json`；新增 `coverage.py --kpi`。
- 端到端：staging 台账导入 446 条（36 重复、0 解析失败），526 条可跑雷达。
- 测试 58 个；新增 `references/runbook.md`、`references/source-registry.md`。

## v5.3 · 2026-11-28（HUB 扩充 + 补扫）

- 新增 18 个「赛事/活动 HUB」作为线索层（源总数 94 → **112**）：创客中国、我爱竞赛网、活动家、百格活动、互动吧、DataFountain、DataCastle、Biendata、SegmentFault、Gitee、AtomGit、AIcrowd、Kaggle、Topcoder、HackerEarth、Zindi、DrivenData、Hackathon.com。
- `references/aggregators.md` 补齐 HUB 清单与使用纪律（只作线索、必须回官方页）。
- 两轮共 9 组并行补扫（大厂/国内 HUB/政府/揭榜+悬赏/创作/海外 + 大厂二轮/媒体/开源与揭榜）：台账 47→77（净 +30，去重 4 条）；EV 结构化 14 条；覆盖 114/114 源全部已扫（超期 0、从未扫 0）。
- 原则不变：HUB 站 = C 级线索；金额/日期只有回到官方页才升级为 A/B。

## v5.2 · 2026-11-26（数据卫生版）

- **修准现金误判**：付款形态只按「官方现金结构原文」判定，不再看备注；官方结构里明确有现金的，不会因备注出现"代金券"被归零（#44 回归测试）。
- **红线不可降级**：导入时 `entry_fee/投票/出镜/主体即媒体/学生/英文/地区/定邀/年龄/销售` 一律强制 hard，防止把视频类 AI 剧计划当可投机会（#46）。
- **统计与雷达口径对齐**：`bank.py --stats --today` 区分「台账状态在窗 / 已过截止 / 有效在窗」，并列出已过截止条目供你决定是否关闭。
- **覆盖行拆分**：报告改为「已扫 / 超期 / 从未扫 / 分类未扫」，不再把"从未扫"混进"超期"。
- **默认检索时点**：不填 `--checked-at` 时自动写当前时间（GMT+8），报告不再出现"未填写"。
- **日报新增本周提示**：3 天内之外，再给一行「本周（4–7 天）另 N 项」。
- **工作台**：新增「近 7 天新增」标签页、准现金徽标、详情显示入库/核实时间。
- **新命令**：`bank.py --dupes` 疑似重复检测（相似度 0.82 / 同主办 0.6）。
- 清理：把误放入 `scripts/` 的 v3 遗留 `brief.py` 移入历史版本。
- 测试 49 个全通过。

## v5.1 · 2026-11-20（可用性版）

- 新增 **HTML 工作台** `scripts/dashboard.py`：单文件、离线、无 CDN；KPI / 覆盖矩阵 / 截止分布 / 标签页 / 搜索 / 形态·档位·EV 筛选 / 排序 / 行展开（12 项 + 现金结构 + 门槛 + 事实改口 + 下一步命令）/ 导出 CSV。
- `radar.py` 新增 `--out-dir`（一次出日报+周报+工作台）、`--dashboard`、`--kind`、`--within` 筛选。
- `coverage.py --plan` 新增 `--top N`：按「大厂 → 政府 → 聚合 → 海外」优先级 + 超期时长给出本轮建议扫的 N 个源。
- `bank.py --needs-structure`：列出 S/A/B 档缺 EV 的条目并直接给出可复制的 `--ladder/--unit-price/--grant` 命令。
- 修：环境字段补齐（`ORGANIZER_LABELS`）、门槛字符串解析更宽容、准现金/常设识别、覆盖台账按别名匹配（已扫源 8 → 26）。
- 测试 42 个全通过（新增工作台、筛选、扫描计划、待补结构）。

## v5 · 2026-11-20（合并版：contest-scout + cash-races）

**三段式流程**（用户口径）：

1. **框定范围**：新增 `data/scope.json` 范围卡（地区/线上、资格、四种形态、时间窗、现金口径、工时、来源层）；`radar.py --scope` 打印；`intake_card.py --check --scope` 校验。
2. **全量扫 + 增量扫**：新增 `coverage.py --plan full|incremental`（逐源检索式 + 到期判断 + 待补结构清单）；`bank.py --import-findings` 导入检索员 JSON 并自动回写覆盖台账；覆盖源 94 个，分六层（大厂/政府/悬赏/揭榜/创作/聚合）。
3. **按偏好筛选与评级**：`preferences.objective = cash_first | portfolio_first`；纯现金档位 S/A/B/C/N；三种 EV 模型（ladder/unit/fixed）；门槛折算成本；新增**「今天能开始」短名单**（可用工时 ≥ 需求×0.6）；12 项必填含证据等级；删除综合分。

**合并内容**：
- 从 v4 继承：覆盖台账、事实/改口、双截止与口径冲突、12 项字段视图、证据分级、digest、门槛目录。
- 从 cash-races 继承：四类机会形态（比赛/悬赏/揭榜/创作）、纯现金/准现金/非现金三分、三种 EV 模型、无综合分排序、红线机制、每日一屏 + 周清单。
- 新增：范围卡、扫描计划生成器、`--import-findings`、`--import-v4`（全量导入，含无现金项）、今天能开始、证据等级进主表、国内聚合站清单与使用纪律（`references/aggregators.md`）。

**数据**：
- v4 台账 30 条全量合并（EV 标 `legacy` 待复核；facts 135 条、改口 9 条保留）。
- 覆盖台账 94 源（比赛 62 / 悬赏 9 / 揭榜 10 / 创作 13）。
- 5 个检索员真扫 30 个重点源，findings 入库（详见 `outputs/`）。

**测试**：`python -m unittest discover -s tests -v`。

## v4 · 2026-11-20

现金档位优先 + 覆盖台账 + 门槛折算成本（contest-scout v4）。

## v3 · 2026-11-11

确定性优先 + 事实登记 + 双截止 + 一屏输出。

## v1–v2 · 2026-10

MVP：日期/奖金/匹配分 → 持久画像 + 台账 + 证据分级。
