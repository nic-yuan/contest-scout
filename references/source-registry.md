# 源表 v2（source registry）· 字段、权重、维护

> 两层分离：
> - `data/sources.json` = **静态策略层**：有哪些源、怎么采、值不值得扫、多久扫一次。
> - `data/coverage.json` = **运行状态层**：上次何时扫、发现几条、是否 blocked。
>
> 采集器只读 sources.json；扫完回写 coverage.json。不要把它们混成一个文件。

---

## 1. 字段

| 字段 | 取值 | 说明 |
|---|---|---|
| `id` | 短横线小写 | 唯一主键；与 coverage.json 对齐 |
| `name` | 文本 | 人读名称 |
| `url` | URL | 官方/入口地址 |
| `type` | bigtech / gov / community / overseas | 主体类型 |
| `kinds` | race / bounty / grant / creator 数组 | 覆盖形态 |
| `tier` | S / A / B / C | 源权威度：官方结构化 / 官方 HTML / 聚合 HUB / 订阅社区 |
| `access_method` | api / html / rss / search / manual | 怎么采 |
| `endpoint` | URL/模板 | api 源的接口；html 源可空 |
| `parser` | adapter id | 对应 `scripts/adapters/` 的实现 |
| `cadence_days` | 正整数 | 建议复扫间隔 |
| `weight` | 0–1 | 优先级；由公式算出，见下 |
| `expected_yield` | high / mid / low / dead | 预期产出（可随历史更新） |
| `last_yield` | 整数 | 上次发现条数（sync 自 coverage） |
| `enabled` | bool | 是否参与扫描 |
| `notes` | 文本 | 备注/限制/打不开原因 |

---

## 2. 权重公式

```
weight = tier_base × yield_factor × access_factor × cadence_factor
tier_base    : S=1.0 / A=0.8 / B=0.6 / C=0.4
yield_factor : high=1.0 / mid=0.7 / low=0.4 / dead=0.1
access_factor: api=1.0 / rss=0.9 / html=0.85 / search=0.6 / manual=0.4
cadence_factor: ≤3d=1.0 / ≤7d=0.95 / ≤14d=0.9 / 更久=0.85
```

- 目的：把"值得先扫"排序，避免 285 条源配置平均用力。
- `dead` 源降频/停用，而不是删除（保留可追溯）。
- 权重是相对优先级，不是绝对质量分。

---

## 3. 命令

```bash
python scripts/sources.py --validate          # 字段/枚举/权重/覆盖对齐
python scripts/sources.py --matrix            # tier × access × yield 分布 + dead 清单
python scripts/sources.py --top --limit 20    # 值得先扫的源
python scripts/sources.py --explain kczg      # 单源权重拆解
python scripts/sources.py --sync              # 把 coverage 新增源并入，回填 last_yield
```

---

## 4. 当前快照（2026-11-30）

- 总源 **122**（119 台账源 + 3 订阅/观察位）
- tier：S 13 / A 46 / B 44 / C 19
- 采集方式：api 10 / html 87 / search 12 / manual 13
- 预期产出：high 9 / mid 50 / low 60 / dead 3（atomgit、gitee、lablab）

Top 10：

| # | 权重 | tier | 采集 | 产出 | 源 |
|---|---|---|---|---|---|
| 1 | 1.000 | S | api | high | kaggle |
| 2 | 1.000 | S | api | high | kczg |
| 3 | 0.950 | S | api | high | cvmart |
| 4 | 0.950 | S | api | high | modelscope |
| 5 | 0.950 | S | api | high | tianchi |
| 6 | 0.950 | S | api | high | topcoder |
| 7 | 0.900 | S | api | high | openatom |
| 8 | 0.807 | S | html | high | devpost |
| 9 | 0.807 | S | html | high | zindi |
| 10 | 0.700 | S | api | mid | datafountain |

---

## 5. 新增/修改源的流程

1. 编辑 `data/sources.json`（或 `--sync` 先补 coverage 新增 id）
2. 填 tier / access_method / endpoint / parser / cadence / expected_yield
3. 跑 `--validate`，必须 0 问题
4. 首次采集后更新 `expected_yield` 与 `last_yield`（用实际产出校正）
5. 连续 8 周 `last_yield=0` → 降 `expected_yield` 或设 `enabled=false`

---

## 6. 纪律

- **不绕过登录/验证码**；打不开就标 `manual`/`blocked`，写 notes。
- **聚合站（B/C）只作线索**，金额/日期必须回官方。
- **不按用户偏好筛源**；源表是产品级配置，与 profile 无关。
- 密钥只走环境变量，不写进 sources.json。
- 每次改完跑 `--validate`，否则采集器会读到坏配置。
