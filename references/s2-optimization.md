# S2 优化清单（2026-11-30）

> 基于 `s2-quality-report.md` 的实测：实际检索 46%、源 id 匹配 157/294、变体重复 29 组、C 级带金额 25 条。
> 目标：把 S2 从"跑通"提升到"可核对、可复用"，再进 S3。

---

## P0（S3 前必须做，约 0.5–1 天）

### 1. 状态标准化 + source_id
- 现状：300 条状态记录 30+ 种自由文本；仅 157 个源能按名称匹配到 id
- 做法：采集器输出统一枚举 + `source_id`
  `searched_found / searched_empty / deferred_season / deferred_no_cash / deferred_js / deferred_login / deferred_not_scanned / blocked / manual / partial`
- 产出：`scripts/standards.py` + 重算 `data/raw/<date>/_status.json`
- 验收：source_id 覆盖率 ≥95%；真实检索率可算（当前 46%）

### 2. 实体归并 v1
- 现状：29 组变体重复（Qoder×4、OpenLET×4、QNX×3、Codegeist×2、石油化工×2…），多出 37 条（5.4%）
- 做法：`scripts/dedupe.py`
  - 名称归一化（去括号/空格/标点/届次）
  - 主办 + URL host + 截止日相近
  - 相似度 ≥0.9 或包含关系合并，保留 A 级事实
- 产出：`data/staging/s2-deduped.json` + 重复组报告
- 验收：变体重复率 ≤2%；不误合并不同赛事

### 3. C 级金额规范
- 现状：25 条 C 级有 `cash_max`，合计 ¥3,332,700
- 做法：C 级金额只写 `cash_structure_text`，`cash_max=null`，notes 标"待核"
- 验收：C 级带 cash_max = 0 条

### 4. deferred 分类
- 现状：123 条 `deferred_other`（原因没归类）
- 做法：从 note 里分四类：
  - 赛季结束 → `watchlist_2027`（12 月–1 月复扫）
  - 无现金 → 降 `expected_yield`
  - JS/登录墙 → 人工队列
  - 未扫 → 下一轮
- 验收：deferred 100% 有类别；watchlist 可导出

---

## P1（S3 期间并行，约 1 天）

### 5. 源产出回写
- `sources.json` 的 `last_yield` / `expected_yield` 按本轮实际产出更新
- 连续 0 产出 → 降频/停用
- 验收：KPI 零产出清单与实际一致

### 6. 新增 vs 已知 KPI
- 现状：只报 raw 总数（670），没区分新增
- 实测：新增 579 条、在窗有现金 338 条、A/B 319 条
- 做法：S2 报告固定四列：raw / 新增 / 在窗现金 / A+B

### 7. 批次去重
- 天池同时在 auto 和 community 批；同源重复检索
- 做法：源→唯一批次；已扫源写 `scanned_ids`，下批跳过
- 验收：同源重复检索 0

### 8. 补 adapter（S2.1 目标未达成）
- 现 8 个（7 真采 + 极市 blocked）
- P0 补：AIBetas、mlcontests、hackathon-api（自建/静态导出）
- 验收：10–12 个 adapter

### 9. blocked/manual 处理
- 4–5 个 blocked（Kaggle/Topcoder/DoraHacks/ETHGlobal/AIcrowd）+ 14 manual
- 做法：blocked 换搜索/替代 API；manual 出"人工周扫清单"
- 验收：每个都有结论（修复/降频/人工）

---

## P2（S3 后，持续）

10. 增量采集（只扫超期/新源）+ 定时任务
11. 过期预筛（进 staging 前先剔除已截止）
12. 源清单瘦身（180 个 low 预期，降频/停用）
13. raw 保留策略（按月归档，避免膨胀）

---

## 建议执行顺序

1. 状态标准化 + source_id（0.3 天）
2. C 级金额规范（0.1 天）
3. 实体归并 v1（0.3 天）
4. deferred 分类（0.2 天）
5. 回写 yield + 新 KPI（0.2 天）
6. 批次去重 + adapter 补充（0.5 天）

全部完成后重跑 `s2_quality.py`，四项指标达标再进 S3：
- source_id ≥95%
- 变体重复 ≤2%
- C 级带金额 = 0
- deferred 分类 100%
