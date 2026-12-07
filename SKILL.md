---
name: contest-scout
description: 赛事与现金机会雷达（v5 合并版，个人/一人公司自用）。三段式：①框定范围（地区/资格/形态/时间窗/现金口径）②全量扫 + 增量扫（大厂/政府园区/聚合站/悬赏/揭榜/创作六层源，逐源记账，按形态分别报覆盖）③按偏好筛选与评级（纯现金入主榜，档位 S/A/B/C/N + 三种期望现金模型，门槛折算成本，另出「今天能开始」短名单）。当用户说「有什么比赛能参加」「哪里有奖金/悬赏/揭榜」「有没有能拿现金的机会」「赛事日报/周报」「值不值得投」时使用。不适用于已确定参赛后的作品打磨。
license: 个人自用；可自由修改
---

# Contest Scout v5 · 赛事与现金机会雷达（合并版）

## 只解决三个问题

1. **范围不清** → ① 范围卡 `data/scope.json`：地区/线上、资格、四种形态、时间窗、现金口径、工时预算、来源层。范围卡决定"扫什么、收什么"，不决定"哪个值得做"。
2. **怕漏** → ② 覆盖台账 `data/coverage.json`（282 源，按形态分账；数字由脚本生成）+ 检索式生成器：首次 `--plan full`，之后 `--plan incremental` 只列超期源；某类整类未扫时报告强制警告。
3. **分级不对** → ③ 偏好筛选：纯现金进主榜；档位 S/A/B/C/N 定级；期望现金按三种模型算；门槛折算成本；再给一张「今天能开始」短名单。

---

## 铁律

| # | 铁律 | 违反后果 |
|---|---|---|
| R1 | 先读 `profile.json` + `scope.json` + `radar.py --digest`，再检索。 | 每天重来、范围漂移 |
| R2 | **只认纯现金**：准现金（e 卡/代金券）单列，积分/资源不折算成钱。 | 按现金预期投入，拿到周边 |
| R3 | **覆盖先于结论**：按形态分别记账；某类整类未扫必须显式说「可能整类漏」；没台账不得宣称「搜全」。 | 漏一整类而不自知 |
| R4 | **EV 必须可复算**：比赛=Σ档位×概率；悬赏/创作=单价×件数×选中率；课题=经费×命中率。禁止「最高奖金×确定性」。 | 期望值虚高 10–20 倍 |
| R5 | **门槛折算成本**：需企业主体/线下/组队/资历 → 记小时成本并给化解路径；只有红线（报名费/拉票/出镜/设计主体/学生/英文/地区/定邀/资质/年龄）才出局，且仍保留在库。 | 把政府/大厂大额机会整类误杀 |
| R6 | **双截止分列**：报名/接单截止 与 交付/提交截止 分开；官方只给一个日期时写「单一截止日（未区分）」。 | 按错日期排期 |
| R7 | **多口径全列**：同一事实多个来源全部列出并标来源层级，不挑定论。 | 把猜测当事实 |
| R8 | **无官方来源写「未核实」**：12 项缺几项报几项，不留空、不推测。 | 编造机会 |
| R9 | **改口留痕**：推翻旧值用 `--correct` 追加记录，不覆盖、不静默改。 | 反复改口 |
| R10 | **聚合站只是线索层**：`competehub`/`赛氪`/`创赛网`/`V2EX汇总` 等为 C 级，必须回官方页才可升级为 A/B。 | 把聚合站的错译、过期日期当事实 |
| R11 | **不替用户下结论**：不写「建议放弃」，只给门槛、成本、风险；是否放弃由用户决定。 | 越权 |
| R12 | **正文一屏（≤60 行）**，明细折叠；每条排前面的必须给一句排序理由。 | 简报没人读 |

---

## 第一步 · 框定范围（`data/scope.json`）

```bash
python scripts/intake_card.py data/profile.json --check --scope data/scope.json   # 画像+范围卡校验
python scripts/radar.py data/contests.json --scope                               # 打印范围卡
```

范围卡字段：`geo`（常驻/线上/线下尺度）、`eligibility`（个人/一人公司/学生/英文/组队上限）、`kinds`（race/bounty/grant/creator）、`time_window_days`、`cash_policy`（纯现金/准现金/非现金怎么处理）、`budget`（每周工时/单场上限）、`source_layers`、`coverage_rules`。

> 改范围卡 = 改"要不要扫海外、要不要收需企业主体的赛、时间窗多长"。改完必须在报告附录 F 体现。

---

## 第二步 · 全量扫 + 增量扫

```bash
# 首次：生成全量扫描计划（逐源检索式 + 入口），建议 >=30 个重点源
python scripts/coverage.py data/coverage.json --plan full --deals data/contests.json --out outputs/plan-full.txt

# 之后每天/每周：只列超期源 + 待补结构
python scripts/coverage.py data/coverage.json --plan incremental --deals data/contests.json

# 扫完记账（可批量，带 --found 记产出）
python scripts/coverage.py data/coverage.json --touch tianchi,miit --found tianchi=2

# 检索员/自己产出的 findings JSON 入库，并自动回写覆盖台账
python scripts/bank.py data/contests.json --import-findings C:\Work\sweep --coverage data/coverage.json
```

**扫源纪律**：
- 大厂/政府官方页 = T1（A 级）；官方公告/公众号 = B；聚合站/媒体 = C（只作线索，必须回官方页）。
- SPA 抓不到列表（天池、CompeteHub、腾讯云活动页等）→ 用 `site:` 检索式 + 官方活动中心交叉找（如魔搭活动中心常能反查到原站）。
- 每条入库必须带 `evidence`（A/B/C/D）与至少一条 fact（来源 + 抓取日）。
- 全量扫最低标准：30 个重点源（`scope.coverage_rules.full_sweep_min_sources`）。

---

## 第三步 · 按偏好筛选与评级

```bash
python scripts/radar.py data/contests.json --today 2026-11-20        # 每日一屏
python scripts/radar.py data/contests.json --today 2026-11-20 --weekly
python scripts/radar.py data/contests.json --today 2026-11-20 --id 6 # 单条分解
python scripts/radar.py data/contests.json --today 2026-11-20 --out outputs/2026-11-20.md
```

**偏好**（`profile.preferences.objective`）：
- `cash_first`（默认）：档位 → EV 状态 → 期望现金 → 窗口 → 门槛成本。
- `portfolio_first`：档位 → 确定性 → 期望现金 → 窗口 → 门槛成本。

**评级**：S ≥10万 / A 3–10万 / B 1–3万 / C <1万 / N 无纯现金（单笔最高现金，外币折人民币定档、报告显示原币）。

**期望现金**：`race` 档位×概率；`bounty`/`creator` 单价×件数×选中率；`grant` 经费×命中率；缺参数就 `EV 未核实`，绝不用票面兜底。

**「今天能开始」**：可用工时 ≥ 预估投入 × 0.6 的在窗项，按同一排序取前 5——解决"40h 的活排第 2 但今天根本做不完"。

**红线**：报名费、拉票排名、出镜、作品主体即媒体、学生、英文提交、地区排除、定邀、资质、年龄。

**状态词**：`重点攻 / 可做 / 顺手 / 先补现金结构 / 待核门槛·X / 红线 / 已截止 / 已排除 / 本人已放弃`。

---

## 输出结构（脚本渲染，不手写）

**每日一屏**：范围卡摘要 → 覆盖矩阵（按形态）→ 今天做什么（档位/期望/窗口/理由 + EV 最高 + ≤3天通报）→ **今天能开始** → 机会序列前 3（现金结构/双截止/口径冲突/门槛/缺项/下一步/入口）→ 决策表（≤10，含证据）→ 大额待补结构 → 覆盖缺口 → 附录 A 全量 / B EV 榜 / C 门槛 / D 12 项视图+改口 / E 出局+范围外 / F 范围卡与假设。

**每周清单**：合计（档位分布/票面现金合计/EV 合计/可开始项）→ 按四类形态分组 → 覆盖缺口 → 出局清单。

**HTML 工作台（推荐日常看这个）**：单文件、离线可开、无外部依赖。

```bash
# 一次生成 日报 + 周报 + 工作台（含 index.html）
python scripts/radar.py data/contests.json --today 2026-11-20 --out-dir outputs --dashboard

# 或单独生成
python scripts/dashboard.py data/contests.json --today 2026-11-20 --out outputs/dashboard-2026-11-20.html
```

工作台功能：KPI（在窗/可开始/待补/票面合计/EV 合计/覆盖）→ 覆盖矩阵 → 截止分布 → 标签页（全部 / 今天能开始 / 待补结构 / 本周截止 / 出局）→ 搜索 + 形态/档位/EV 筛选 + 排序 → 点行展开 12 项字段、现金结构、门槛化解、事实/改口、**下一步命令**（可复制到终端）→ 导出 CSV。

**筛选视图**：`radar.py --kind bounty`（只看悬赏）、`--within 7`（只看本周截止）、`--out-dir`（一次出全部）。

**补结构入口**：`python scripts/bank.py data/contests.json --needs-structure` 列出所有 S/A/B 档缺 EV 的条目和可复制的补录命令。
**数据卫生**：`python scripts/bank.py data/contests.json --dupes` 查疑似重复；`--stats --today YYYY-MM-DD` 区分「状态在窗 / 已过截止 / 有效在窗」。
**口径铁律**：准现金只看官方「现金结构原文」（备注提到代金券不算）；红线（报名费/拉票/出镜/主体即媒体/学生/英文/地区/定邀/年龄/销售）导入时强制 hard，不允许被降级。

---

## 常见失败模式

| 失败 | 表现 | 对策 |
|---|---|---|
| 只搜一个聚合站 | 报告只有几类，赛事类全无 | R3 按形态记账 + 整类警告 |
| 聚合站翻译错/过期 | 日期、地点与实际不符 | R10 必须回官方页 |
| 漏大额 | 高现金长窗口被排在后面 | 档位优先 + EV 榜 + 大额待补结构 |
| 做不完的排前面 | 40h/剩4天排第 2 | 「今天能开始」短名单 + 做不完警告 |
| EV 虚高 | 30 万×中奖率 | R4 三种模型按结构算 |
| 政府赛误杀 | 需企业主体直接出局 | R5 折成本 |
| 反复改口 | 奖金改三次 | R9 correction |
| 手改 JSON | 状态被写坏 | 一律走 `bank.py` |

---

## 资源索引

| 文件 | 何时读 |
|---|---|
| `data/scope.json` | 第一步：范围卡（地区/资格/形态/窗口/现金口径/来源层） |
| `data/profile.json` | 每次开始必读（偏好、红线、排序、假设） |
| `data/contests.json` | 台账；LOAD 先 `--digest`，细节再 `--id` |
| `data/coverage.json` | 282 源覆盖台账（按形态，含 18 个 HUB 线索层） |
| `references/sources.md` | 第二步：六层源清单 + 四类形态找法 + 检索语法 |
| `references/universe.md` | 赛事宇宙 v1：收录标准、现金三档、26 字段、实体归并、来源分层 |
| `references/profile-schema.md` | 偏好模型 v6：开放工具，偏好运行时输入；JSON Schema 在 `assets/profiles/schema.json`，5 类用户示例在 `examples/` |
| `references/scoring.md` | 评分规范 v1：客观分公式、匹配分权重、置信度、分档理由 |
| `references/scoring-samples.md` | 10 条评分校准样例（公式可复算，S4 验收基准） |
| `references/runbook.md` | S1 运行手册：采集/订阅/回写/KPI/排障/新增 adapter |
| `references/source-registry.md` | 源表 v2：字段、权重公式、命令、维护流程、当前快照 |
| `references/source-map-v2.md` | 源地图 v2 验收：282 源、31/31 省、学习源覆盖 100% |
| `references/learn-acceptance.md` | 8 个参考项目「源覆盖 100% + 优点吸收/排期」验收矩阵 |
| `references/github-projects-study.md` | GitHub 同类项目学习卡片（源、扫描方式、可借鉴机制） |
| `references/adoption-backlog.md` | 37 条机制：已吸收/已排期/不采用 |
| `references/backlog-s5.md` | S1–S4 缺口 backlog（按优先级/阶段） |
| `references/s5-acceptance.md` | S5 验收：画像/匹配/盲测校准 |
| `references/bigtech-lowbarrier-playbook.md` | 大厂低门槛现金赛源族/检索式/字段 |
| `references/roadmap-v1.2-2026-12.md` | 2026-12 优化方向与 4 周排期 |
| `references/phase1-plan.md` | Phase 1 规划 + Git 版本管理/回滚 |
| `references/dsh-distribution-ui.md` | DSH 工作台插件/分发渠道/UI 强化方案 |
| `references/v2-plan.md` | V2 规划：数据新鲜/可信/留存/后端触发条件 |
| `references/s6-plan.md` | S6 产品化六步规划 |
| `references/s5-plan.md` | S5 偏好匹配五步规划 |
| `references/retro-s1-s4.md` | S1–S4 复盘：自评、缺口、与参考项目对比 |
| `references/s4-plan.md` | S4 评分规划 + S5/S6/S7/聚合站后续路线 |
| `references/s3-plan-v2.md` | S3 规划 v2（当前执行版）：归并增强/补齐/归一/抽检/去重/合并/验收 |
| `references/s3-plan.md` | S3 七步：归并/字段补齐/归一/抽检/残留去重/合并/验收 |
| `references/s2-optimization.md` | S2 优化清单：状态标准化、去重、C 级金额、deferred 分类、yield 回写 |
| `references/s2-acceptance.md` | S2 验收：670 raw / 688 staging / 0 错误 / 重复 9.3% / 源状态 300 |
| `references/s2-plan.md` | S2 全量发现：7 步（冻结/扩 adapter/自动/搜索/人工/清洗/验收），4–6 天 |
| `references/s17-plan.md` | S1.7 计划：先逐个学 GitHub 同类项目，再按品类补源到 250–300 |
| `references/s1-plan.md` | S1 规划：源表 v2、采集框架、7 adapter、订阅触发器、覆盖回写、验收门槛 |
| `references/roadmap-v1.md` | S0–S7 路线图：每阶段产出与进入下一阶段的门槛 |
| `references/source-strategy.md` | 第一步全量筛选方案：源分层、订阅清单、Pipeline、KPI、分阶段计划 |
| `references/aggregators.md` | 国内赛事聚合站调研：CompeteHub/赛氪/创赛网/创成汇/V2EX 等，怎么用、怎么防错 |
| `references/verification.md` | 第三步前：现金结构怎么查、门槛目录、兑现与坑 |
| `references/scoring.md` | 第三步：档位、三种 EV 模型、排序键、今天能开始 |
| `references/output.md` | 输出：一屏/周报结构、措辞禁令、反例 |
| `scripts/radar.py` | 评估/排序/一屏/周报/digest/范围卡/筛选 |
| `scripts/dashboard.py` | 单文件 HTML 工作台（筛选/排序/展开/导出 CSV） |
| `scripts/bank.py` | 台账：增改/事实/改口/导入 v4/导入 findings/待补结构清单 |
| `scripts/coverage.py` | 覆盖台账：seed/status/gaps/plan(full,incr)/touch |
| `scripts/schema.py` | 单一事实源：形态/档位/EV 模型/门槛/字段/校验 |
| `scripts/dates.py` | 双截止/窗口/可用工时 |
| `scripts/intake_card.py` | 画像与范围卡校验/展示/过期 |
| `tests/` | `python -m unittest discover -s tests -v` |

## 统一日报（v1.1.2 起）

```bash
python scripts/playbook_plan.py --date 2026-12-07
python scripts/daily_brief.py --date 2026-12-07 --profile assets/profiles/examples/opc-9h.json
```

- 唯一排序引擎：`scripts/s5_match.py`
- 唯一日报：`scripts/daily_brief.py`（≤60 行、no-change、精确时刻、D 级不进表）
- `scripts/brief.py` / `radar.py` / `dashboard.py` 标记 legacy，不再作为默认入口
- 工作区是唯一数据源；`dist/contest-scout` 由 `python scripts/sync_release.py` 生成

## 版本与回滚

- 当前唯一在用版本：`C:\Skill\contest-scout`（skill v5.4 / 产品 v1.1.2）。
- 历史版本统一在 `C:\Skill\_历史版本\`：`v3-20261120\`、`v4-20261120\`、`cash-races-v1\`、`数据快照\`、`旧报告\`、`zip\`。
- 回滚：用 git tag/分支（`dist/contest-scout`）；工作区 `C:\Skill\contest-scout` 是唯一数据源，发布仓库由 `scripts/sync_release.py` 生成。
