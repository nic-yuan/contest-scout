# S6 规划 · 产品化（日报/工作台/调度/打包）

> 输入：S5 输出（249 条评分 + 4 画像 + 三档推荐）
> 目标：从"能跑脚本"变成"每天 30 分钟可用的产品"
> 周期：3–4 天 ｜ 原则：先能用，再好看；不引入服务器依赖。

---

## S6 六步

| 步 | 做什么 | 产出 | 验收 |
|---|---|---|---|
| **S6.0 交接清理** | 固化 S5 输入；补 G2 top50 EV、G3 URL（可并行）；5 号造化补查 | `s6-input.json` + 缺口清单 | 输入可复现；URL 可跳转 ≥95% |
| **S6.1 日报/周报 v2** | 今日可开始 / 本周截止 / 新机会 / 别碰；按 profile 生成 | `outputs/daily-YYYY-MM-DD.md`、`weekly.md` | 每日 30 秒读完；含行动建议 |
| **S6.2 工作台 v2** | HTML dashboard：评分排序、三档筛选、画像切换、对比、CSV | `outputs/index.html` | 本地打开可用；4 画像可切 |
| **S6.3 一键 runbook** | 一条命令跑：采集→清洗→评分→匹配→报告 | `scripts/run_all.py` / `runbook.md` | 一条命令端到端；失败可定位 |
| **S6.4 定时任务** | 每日增量、每周全量（Windows 计划任务/脚本） | 任务配置 + 日志 | 连续 3 天自动跑；失败告警 |
| **S6.5 打包与验收** | skill 文档/示例/回滚/测试；3 天试用 | 可复用 skill 包 | 新机器按 README 能跑通 |

---

## S6.1 日报结构（核心）

1. **今天能开始**（≤3 条）：fit 最高 + 截止最近 + 可立即动手
2. **本周截止**（≤5 条）：按截止排序
3. **新机会**（≤5 条）：24h 新增/新匹配
4. **别碰**（折叠）：硬约束/低匹配原因
5. **一行总结**：今天最值得做的一件事

每条带：现金、截止、工时、fit、top3 理由、缺数据提示、行动建议。

## S6.2 工作台

- 顶部：画像切换（mine / 学生 / 企业 / OPC）
- 筛选：档位、现金、截止、工时、来源
- 列表：评分、证据、状态、跳转
- 对比：勾选 2–3 条并排
- 导出：CSV
- 无后端，纯静态 HTML + JSON

## S6.3 runbook

```
python scripts/run_all.py --date 2026-11-30 --profile assets/profiles/personal/mine.json
```
步骤：
1. collect（增量/全量可切）
2. s2 fix / s3 clean / s4 score
3. s5 match
4. 生成日报/工作台
5. 写运行日志 + 失败摘要

## S6.4 调度

- Windows 计划任务：每日 08:30 增量；周日 20:00 全量
- 日志：`logs/run-YYYYMMDD.log`
- 失败：写 `outputs/FAILED.md`，不弹窗
- 先不做邮件/IM 推送（S7）

## S6.5 验收

- 日报：连续 3 天自动生成，30 秒能读完
- 工作台：4 画像可切，筛选/对比/导出可用
- 一键：新目录按 README 跑通
- 测试：全量测试通过；关键脚本有 fixture
- 回滚：数据备份 + 脚本可回退

---

## S6 之后（预告）

- **S7 运营**：反馈回灌、权重校准、源审计、KPI、周报自动
- **Phase B 聚合站**：多用户/订阅/API/Web（S7 稳定 4 周后评估）
- **持续**：G2/G3、55 未扫源、10 blocked 源、2027 赛季

## S6.0 完成（2026-11-30）

- 5 号造化已补官网/资格/奖档（腾讯光子·造化工坊，零基础，个人/团队≤10 人）
- 推荐 25 条 URL 可用率 **25/25**；4 条官方主页已标 `url_status=official_home`
- top50 现金结构 50/50；EV 可算仅 6/50（缺概率，不估算，G2 部分完成）
- 快照：`data/snapshots/s6-input-20261130/`，清单 `data/s6-input.json`
- 交接报告：`outputs/s60-handoff.md`

## S6.1 完成（2026-11-30）

- 日报生成器 `scripts/s6_daily.py`：今天能开始 / 本周截止 / 新机会 / 别碰 + 一行总结
- 4 个画像各生成一份：`outputs/daily-2026-11-30-*.md`
- 修正：跨 section 去重、学生限定识别（TRAE）、"起开放/无截止"日期、已截止动作
- 测试：65 个通过

## S6.2 完成（2026-11-30）

- 工作台：`outputs/index.html`（自包含，双击可开）
- 入口：根目录 `打开工作台.cmd` 或 `outputs/打开工作台.cmd`
- 全部 249 条赛事 + 4 画像 fit/档位；筛选、排序、对比 3 条、CSV 导出
- 另有 `outputs/contests.json`、`outputs/contests.csv`
- 数据快照：2026-11-30

## S6.3 完成（2026-11-30）

- 一键脚本 `scripts/run_all.py`
- 日常：`python scripts/run_all.py --mode daily --date 2026-11-30`
  - S5 匹配 → 4 画像日报 → 工作台
- 全量：`python scripts/run_all.py --mode full --allow-write`
  - 采集 → S2 → S3 → S4 → S5 → 工作台；`--allow-write` 才写正式台账
- `--dry-run` 只列步骤；日志 `logs/run-*.log`；失败写 `outputs/FAILED.md`
- 实测 daily 通过（2026-11-30）

## S6.4 完成（2026-11-30）

- `scripts/install_schedule.ps1` 已注册 `ContestScout-Daily`，每天 08:30 跑日常模式
- `scripts/run_daily.ps1` 实测通过；日志 `logs/scheduled-*.log`
- `uninstall_schedule.ps1` 可移除

## S6.5 发布包（进行中）

- `scripts/build_github_release.py` 生成 `dist/contest-scout` 干净仓库
- 已脱敏：不含个人画像/日志/raw/staging；含 README/LICENSE/CI/data/profiles
- 发布包内 65 测试通过（1 skip）
- 待聚合站 `site/` 生成后并入并重建

## S6.5 完成（2026-11-30）

- 发布包：`dist/contest-scout`（git 仓库，branch main，干净工作区）
- 内容：249 条台账、4 示例画像、脚本/文档/测试、静态站 `site/`、MIT LICENSE、GitHub Actions
- 脱敏：不含个人画像 `mine.json`、raw/staging/logs/snapshots
- 验收：包内 65 测试通过；包内 `run_all.py --mode daily` 通过；site 38/38 交互测试
- 推送：`git remote add origin ... && git push -u origin main`

## 发布上线（2026-11-30）

- GitHub：`https://github.com/nic-yuan/contest-scout`（public，main）
- Pages：`https://nic-yuan.github.io/contest-scout/`（来源 main /docs）
- 站点已 200 验证；标题/249 条统计正常
- 本机 Git Credential Manager 已有 GitHub 凭据；未读取/输出任何密钥
