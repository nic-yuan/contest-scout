# Phase 1 规划 + Git 版本管理

> 基线：当前产品 = **v1.0.0**
> 目标：2 周内把 Web 主产品做成"每天愿意打开、数据可信、可回滚"的 v1.1.0。

---

## 一、Git 版本管理

### 目录职责

| 路径 | 角色 | 是否公开 |
|---|---|---|
| `C:\Skill\contest-scout` | 工作区：raw/staging/个人画像/日志 | 否 |
| `C:\Skill\contest-scout\dist\contest-scout` | **发布仓库（canonical）** | 是，GitHub |
| GitHub `nic-yuan/contest-scout` | 远程主仓库 | 是 |
| `docs/` | GitHub Pages 部署目录 | 是 |
| `site/` | 站点源码/本地版 | 是 |

### 分支模型

```
main        稳定发布，只接受 release/hotfix 合并；每次发版打 tag
develop     日常集成分支
feat/*      功能分支（从 develop 切）
fix/*       修复分支
release/*   发版准备
hotfix/*    线上紧急修复（从 main 切）
```

### 版本号

`vMAJOR.MINOR.PATCH`

- **v1.0.0**：当前基线（249 条、4 画像、静态站、日报、工作台、GitHub Actions、68 测试）
- **v1.0.x**：线上紧急修复（hotfix）
- **v1.1.0**：Phase 1 完成（数据新鲜 + 留存 UI）
- **v2.0.0**：后端/账号/多端（有信号后）

### 发版流程

1. `develop` 通过测试（68+）
2. 更新 `CHANGELOG.md`、`VERSION`
3. 合并 `develop → main`
4. `git tag -a v1.1.0 -m "..."`，推送 `main` + tag
5. GitHub Release 写变更
6. 验证 Pages 200 / 数据日期 / 关键交互

### 回滚

| 场景 | 操作 |
|---|---|
| 代码回滚 | `git checkout v1.0.0` 本地验证；线上用 `git revert` 合并提交 |
| 数据回滚 | 从 tag 取 `data/contests.json`；另有 `data/contests.bak-*` |
| Pages 回滚 | revert `docs/` 提交 → push → Pages 自动重建 |
| 单条数据回滚 | 用备份 ledger 按 id 恢复 |

> 原则：**main 不 rewrite history、不 force push**；回滚用 revert/tag。

### 当前 Git 状态（需先处理）

- 本地 `main` 有 `60b5a47`（日报修复）尚未推送
- 远程 `main` = `3c55a4c`
- 第一步：推送 `60b5a47`，确认远程一致，再打 `v1.0.0`

---

## 二、Phase 1 任务分解

| 编号 | 任务 | 产出 | 验收 | 工期 |
|---|---|---|---|---|
| **P1.0** | 版本基线 | 推送本地、tag `v1.0.0`、`develop` 分支、`VERSION`、`CHANGELOG`、回滚文档 | tag 可 checkout；Pages 正常 | 0.5d |
| **P1.1** | 数据新鲜 | weekly full 跑通；失败告警；站点"数据截至/上次更新"；daily 可靠性 | 连续 7 天日期更新；失败有 Issue/邮件 | 2d |
| **P1.2** | 数据可信 | URL 详情化（top100+3 无 URL）；EV top50 结构；55 源补扫；verify 轻量版 | 坏 URL ≤10%；EV top50 结构 100%；55 源有排期 | 3d |
| **P1.3** | 留存 UI | 收藏/已投/放弃；分享单条/筛选；onboarding；移动端卡片；空/加载/错误 | 刷新不丢；分享可打开；手机无溢出 | 4d |
| **P1.4** | 反馈/KPI | Issues 入口；每周 KPI 一页；3–7 天自用记录 | ≥10 条反馈；KPI 可读 | 1d |
| **P1.5** | 发版 | 测试、CHANGELOG、tag `v1.1.0`、Release | 回滚演练通过 | 1d |

**总计约 11.5 天（2 周含缓冲）。**

---

## 三、我负责的工程工作

### 版本/发布
- 推送 pending、打 tag、建 `develop`
- 加 `VERSION`、`scripts/release.py`（bump/tag/校验/同步）
- 加 `scripts/sync_release.py`：把工作区脚本/站点/测试同步到发布仓库，避免漂移
- 维护 `CHANGELOG.md` / GitHub Release

### 数据
- 修 weekly full workflow，加失败告警
- URL 详情化脚本 + 人工清单
- EV top50 结构补齐（不估算概率）
- 55 源补扫排期 + 源 ROI
- verify_contests 轻量版

### 前端
- 数据日期 banner
- 收藏/已投/放弃（localStorage）
- 分享链接（URL 状态）
- Onboarding（画像选择）
- 移动端卡片
- 空/加载/错误状态
- 对比/导出保持可用

### 质量
- 新增回归测试（版本/数据策略/前端构建）
- 每次发版跑 68+ 测试
- Pages 200 + 关键交互验证

---

## 四、你需要做的

1. **确认 v1.0.0 基线**（我会先推送、打 tag）
2. 连续 3–7 天用工作台：记录"推荐准不准/为什么不用"
3. 提供 ≥10 条反馈（自己/朋友）
4. 决定是否要自定义域名（可选）
5. Phase 2 后端等有信号再拍板

---

## 五、Phase 1 完成标准

- 连续 7 天线上数据日期更新
- 全库坏 URL ≤10%；EV top50 有结构
- 收藏/分享/onboarding/移动端可用
- ≥10 条真实反馈
- 68+ 测试通过
- `v1.1.0` tag 可回滚

---

## 六、建议

**先做 P1.0 + P1.1（版本基线 + 数据新鲜），再做 P1.3（留存 UI），最后 P1.2 数据长尾。**  
因为"每天更新"和"收藏/分享"最直接决定用户是否回来；URL/EV 是信任补课，可并行。

## 执行状态（2026-12-01）

### P1.0 ✅
- 推送 `60b5a47`
- `v1.0.0` annotated tag 已推送；main = `2511a5e`
- `develop` 分支已建并推送
- `VERSION=1.0.0`、`scripts/release.py`、`references/versioning.md`、回滚文档

### P1.1 ✅（develop）
- 站点数据日期/构建日期改为动态：`数据截至 2026-11-30 · 构建 2026-12-01`
- daily/weekly workflow 加失败建 Issue（`issues: write` + github-script）
- `daily-site` 在 develop 手动触发 **success**，并自动提交 `8f3256e`
- 本地/远程 develop 同步

### 待做
- P1.3 留存 UI（收藏/已投/分享/onboarding/移动端）
- P1.2 URL/EV/55 源/verify
- P1.4 反馈/KPI
- P1.5 合并 main + v1.1.0

## 发布结果（2026-12-01）

- **v1.1.0 已合并 main 并推送 tag**（`62abd56`）
- 线上：https://nic-yuan.github.io/contest-scout/
- 已上线：动态数据/构建日期、收藏/已投/放弃、分享链接、onboarding、只看收藏、失败告警
- 测试：68 通过
- develop 保留，main 为 v1.1.0
- P1.2 数据长尾（URL 114/3、EV 23/249、55 源）未在本次完成，转 v1.1.1
