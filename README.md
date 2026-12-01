# 赛事雷达 Contest Scout

一个面向个人/小团队的**现金赛事发现 + 匹配工具**：从 280+ 个来源采集赛事，清洗、去重、评分，再按你的偏好（地区/语言/资格/产能/现金门槛）给出「重点攻 / 可看 / 别碰」。

> 数据日期：2026-11-30 ｜ 249 条正式台账 ｜ 285 个源 ｜ 4 个画像示例
> 非官方项目；报名前请以主办方页面为准。

## 特性

- **源覆盖**：285 个源、31 个省级行政区；tier/权重/采集方式登记
- **四层数据**：sources（策略）→ raw（证据）→ staging（清洗）→ 正式台账
- **清洗规则**：实体归并、C 级金额不入账、过期 closed、金额 sanity、币种折算
- **客观评分**：现金/结构/地区/门槛/工时/时效/证据/竞争 8 维，可复算
- **偏好匹配**：硬约束先过滤，软偏好加权；三档推荐 + 理由 + 缺数据提示
- **日报**：今天能开始 / 本周截止 / 新机会 / 别碰 + 一行总结
- **工作台**：静态 HTML，全部赛事可自行筛选、排序、对比、导出 CSV
- **可复现**：一条命令跑通；日志/失败落盘；数据备份

## V1.1 新增

- 收藏 / 已投 / 放弃（本地保存）
- 单条赛事分享链接
- 首次访问画像 onboarding
- 站点显示数据截至/构建日期
- Actions 失败自动建 Issue

## 快速开始

```bash
python -m unittest discover -s tests      # 65+ 测试
python scripts/run_all.py --mode daily --date 2026-11-30
```

打开 `outputs/index.html`（本地工作台）。

## 目录

```
scripts/            采集/清洗/评分/匹配/日报/工作台
references/         方法论文档（universe/scoring/source/s2/s3/s4/s5/s6）
assets/profiles/    v6 画像 schema + 示例画像
data/               赛事台账、源表、覆盖状态
site/               静态聚合站（可部署 GitHub Pages）
examples/           示例日报
```

## 数据流水线

```
采集 collect.py
  → S2 组装/修复
  → S3 归并/补齐/归一/抽检/合并
  → S4 结构解析/EV/8 维评分
  → S5 硬约束 + fit + 三档
  → S6 日报 + 工作台
```

日常（安全，不写台账）：

```bash
python scripts/run_all.py --mode daily
```

全量（需 `--allow-write` 才合并正式台账）：

```bash
python scripts/run_all.py --mode full --allow-write
```

## 画像

`assets/profiles/schema.json` 定义 v6 画像；示例：

- `examples/university-student-cn.json` 大学生创业者
- `examples/enterprise-only-cn.json` 企业主体
- `examples/opc-cn-cash.json` 典型 OPC / 一人公司
- `examples/student-cn.json`、`student-en.json`、`overseas-remote.json`、`low-effort.json`

**产品本身无默认画像**；偏好是运行时输入，不写进赛事数据。


## 自动更新（GitHub Actions）

- `.github/workflows/daily-site.yml`：每天 08:30（北京时间）重建匹配/日报/站点并提交 `site/` + `docs/`
- `.github/workflows/weekly-full-refresh.yml`：每周日 20:00 全量采集→清洗→评分→重建站点
- 两个 workflow 都支持 `workflow_dispatch` 手动触发；失败不会提交
- 站点偏好（画像/对比）保存在浏览器 `localStorage`，可导出/导入 JSON，不上传服务器

## 数据更新频率

- 线上站点：由 daily-site workflow 每天重建
- 正式台账：由 weekly-full-refresh workflow 每周全量刷新（需 Actions 网络可访问源站）
- 本地：`scripts/install_schedule.ps1` 可注册 Windows 每日任务

## 已知局限

- EV 仅少量条目可算（缺概率/名额），其余标 unknown，不估算
- 部分 URL 为官方主页/列表页；推荐条目已优先详情化
- 竞争度部分为估计值（参赛规模/地区/奖池），非官方报名人数
- 不是官方报名入口；请以主办方页面为准
- 当前为静态站 MVP，暂无多用户账号/订阅后端

## 上传到 GitHub

```bash
cd dist/contest-scout
git remote add origin https://github.com/nic-yuan/contest-scout.git
git push -u origin main
```

GitHub Pages：Settings → Pages → Source 选 `main` / `/docs`。

## 部署聚合站

`site/` 是纯静态站：

1. 推到 GitHub
2. Settings → Pages → Source 选 `main` / `/docs`
3. 或本地直接打开 `site/index.html`

## 定时任务（Windows）

```powershell
powershell -ExecutionPolicy Bypass -File scripts/install_schedule.ps1
```

每日 08:30 跑日常模式；日志在 `logs/`。

## License

MIT（见 LICENSE）。
