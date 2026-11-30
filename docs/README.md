# 赛事雷达 · 现金赛事聚合（静态站 MVP）

![首页预览](preview.png)

面向 GitHub Pages 的纯静态聚合站：把 `outputs/contests.json` 里的 249 条赛事，整理成一份可搜索、可筛选、可对比的清单。无后端、无 CDN、无框架；数据已内联进 `index.html`，双击即可在 `file://` 下使用。

## 文件说明

| 文件 | 说明 |
| --- | --- |
| `index.html` | **自包含站点**（HTML / CSS / JS + 内联数据），部署必需的唯一文件 |
| `template.html` | 页面模板，含 `@@INLINE_DATA@@` 数据占位标记，供 `build.mjs` 注入 |
| `build.mjs` | 维护用构建脚本，读取 `outputs/contests.json` 与 `data/sources.json` 重新生成 `index.html` |
| `preview.png` | 首页预览图 |
| `README.md` | 本文件 |

> `index.html` 已包含全部数据与样式。部署时只上传 `index.html` 也能正常运行；`template.html` 与 `build.mjs` 仅用于后续数据更新。

## 本地打开

- 直接双击 `index.html`（数据内联，不依赖 fetch，`file://` 可用）。
- 或在本目录启动任意静态服务器：

```bash
python -m http.server 8000
# 打开 http://localhost:8000/
```

## 部署 GitHub Pages

1. 把本目录（或其所在的 `site/` 子目录）推到 GitHub 仓库。
2. 仓库 **Settings → Pages → Build and deployment**，Source 选 **Deploy from a branch**。
3. Branch 选 `main`，目录按仓库结构选择：
   - 站点放在仓库根：目录选 `/ (root)`；
   - 站点在本仓库 `site/` 子目录：目录选 `/docs`。
4. 保存后等待 1–2 分钟，访问 `https://<用户名>.github.io/<仓库名>/`。

无需构建步骤，也无需 GitHub Actions；静态文件即可。

## 数据更新方式

```bash
# 1) 先按原有采集 / 清洗流程产出数据
python scripts/run_all.py --mode daily

# 2) 重新生成静态站（在仓库根目录执行；或 cd site && node build.mjs）
node site/build.mjs
```

- `build.mjs` 会重新计算页面统计（赛事总数、现金标的数、来源分层、证据/状态/缺失分布等）并内联到 `index.html`。
- 快照日期取自 `outputs/contests.json` 的 `date` 字段，页脚与统计随之更新（当前快照为 **2026-11-30**）。
- 页面运行不依赖 Node；Node 只用于构建。
- 所有文件均为 UTF-8（无 BOM）。

## 页面功能

- **首页**：Hero 标题与价值说明；统计卡（249 条赛事 / 4 个画像 / 282 个信息源 / 31 个省级地区）；「现金优先画像 · 重点攻」Top 6；四个画像的三档结论分布；数据来源分层；使用步骤。
- **全部赛事**：249 条全量表格；搜索（名称 / 主办 / 资格 / 说明）；按档位、画像口径、证据、形态、截止筛选；最低现金、最长工时；表头排序（默认档位优先，同档按 fit 降序）；点击行查看详情；勾选最多 3 条并排对比；导出当前筛选结果为 CSV（UTF-8 BOM，Excel 可直接打开）。
- **画像匹配**：切换 4 个画像（现金优先 / 大学生创业者 / 企业 / 典型 OPC），按 fit 降序展示重点攻、可看、别碰三组；支持「隐藏别碰 / 显示全部」。
- **数据说明**：数据来源分层、评分口径（fit 公式与权重）、缺失值策略、已知局限、免责声明。
- **响应式**：手机端保留档位、赛事名、现金、截止四列，其余信息进入详情；无任何外网依赖，可离线打开。

## 数据口径与免责声明

- 4 个画像均为示例（现金优先、大学生、企业、典型 OPC），不是真实用户偏好；**fit 是画像匹配度，不是中奖概率，也不代表赛事质量**。
- 缺失字段保持 `null` / 「待核实」，不按 0 或估值冒充事实；EV 默认权重为 0，不参与排序。
- 数据为 2026-11-30 快照，主办方可能延期或修改规则；**非官方聚合站，报名前以主办方页面为准**。本站不代报名、不收费、不保证信息实时完整。

## 验证方式

```bash
# 提取内联 <script> 做语法检查，并核对数据条数 / 占位符 / 外链依赖
node -e "const fs=require('fs');const h=fs.readFileSync('site/index.html','utf8');const s=[...h.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1])[0];new Function(s);const line=h.split(/\r?\n/).find(l=>l.startsWith('const DATA = '));const d=JSON.parse(line.slice(13).replace(/;\s*$/,''));console.log('items',d.items.length,'profiles',d.profiles.length,'sources',d.meta.sourceTotal,'placeholder',/__DATA__|@@INLINE_DATA@@/.test(h));"
```

预期输出：`items 249 profiles 4 sources 282 placeholder false`。

## 已知限制

- EV 覆盖仅 23 / 249 条，多数赛事无期望值或中奖概率；不做 EV 排序。
- 116 / 249 条入口指向官网首页或列表页，需要站内二次检索；3 条暂无可打开入口。
- 多数赛事缺少报名人数、获奖席位与历史中签率，竞争维度多为空值。
- 折人民币按快照汇率计算，未扣税、未计非现金权益；「单赛最高现金」不等于奖池总额。
- 6 条截止日已过，为保留记录仍展示；4 条截止为未核实 / 滚动开放。
