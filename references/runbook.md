# S1 Runbook · 采集流水线与日常运行

> S1 已落地的四件事：源表 v2、采集器、7 个 adapter、订阅触发器。
> 日常只需按下面顺序跑；打不开的源标 blocked，不编造。

---

## 1. 日常采集（约 1–2 分钟）

```bash
# 1) 采集：按源表分派 adapter（API 200 条/源，其他 50）
python scripts/collect.py --source openatom,datafountain,devpost,modelscope,kczg,tianchi,cvmart --date 2026-11-30

# 或按层级
python scripts/collect.py --group S --date 2026-11-30

# 2) 订阅触发（AI 赛事雷达数据层）
python scripts/ingest_subscription.py --source ai-radar --date 2026-11-30
python scripts/ingest_subscription.py --source manual --date 2026-11-30

# 3) 回写覆盖 + KPI
python scripts/coverage.py data/coverage.json --kpi --today 2026-11-30 --out outputs/kpi-2026-11-30.md

# 4) 导入台账（正式或 staging）
python scripts/bank.py data/staging/ledger.json --import-findings data/raw/2026-11-30
```

输出：`data/raw/<date>/<源>.json`（与 `bank --import-findings` 兼容）。

---

## 2. 每天检查什么

| 检查 | 命令 |
|---|---|
| 有没有 error/blocked | 看 collect 输出的表格；`data/raw/_last_run.json` |
| 覆盖是否按时 | `coverage.py --status` / `--kpi` |
| 新机会 | `bank --import-findings` 后跑 `radar --digest` |
| 零产出源 | `sources.py --matrix` |

---

## 3. 打不开/半全的源（已知）

| 源 | 状态 | 处理 |
|---|---|---|
| 天池 | blocked（前端渲染） | 搜索式/人工；等官方接口 |
| 极市 | blocked（SPA） | 搜索/人工 |
| DataFountain | partial（首页 10 条） | 找全量接口前按 10 条记 |
| ModelScope | partial（列表 10 条） | 同上 |
| 科创中国 | 列表 50 条/轮 | 可翻页到 199（`--limit`） |
| Devpost | 50 条/轮 | `--limit` 调大 |
| 5 个新 HUB（TAIKAI/Unstop/HeroX/Apify/Luma） | 未接 | S1.3 之后按需接 |

---

## 4. 新增一个 adapter

1. `scripts/adapters/<id>.py` 写 `class XAdapter(Adapter)`，实现 `fetch()`；
2. 在 `scripts/adapters/__init__.py` 注册；
3. `sources.json` 把该源 `parser` 设为 `<id>`；
4. `collect.py --source <id> --dry-run` 能列出；
5. 加 fixture 测试后跑 `python -m unittest discover -s tests`。

---

## 5. 纪律

- 采集只写 `data/raw/`；**不要直接改正式台账**。先在 staging 验证。
- 任何金额/日期必须有 `source_url + facts`；订阅源一律 C 级。
- blocked 不算失败，但要记录原因；连续 blocked 的源降频。
- 不绕过登录/验证码，不抓公众号。
