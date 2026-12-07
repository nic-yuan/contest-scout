# DSH 工作台 / 分发 / UI 强化方案

## 一、能不能做成 DSH 工作台？

能，但 DSH 是**Agent 工作台**，不是通用 Dashboard 框架。三种做法：

| 方案 | 做法 | 优点 | 缺点 |
|---|---|---|---|
| **A 原生插件面板（推荐）** | Host 注册工具（搜索/榜单/详情/匹配），Client 用 React 注册面板/卡片到 slot | 和 DSH 主题/语言/布局一致；可被 Agent 调用 | 开发量最大，不能用 iframe |
| **B 只做工具/Skill** | 把 contest-scout 作为 skill + tools；用户在对话里问 | 1 天可跑；复用现有脚本 | 没有"工作台"视觉 |
| **C iframe 嵌网页** | 插件里 iframe 现有站点 | 最快 | 官方实践明确不建议：拿不到主题 token/locale，交互割裂 |

### A 的最小可行架构

```
dsh-contest-scout/
  package.json          # dsh.client + dsh.bundle
  cordis.patch.yml      # 插入 Host/Client 行
  index.js              # Host: 注册 tools
  client.js             # Client: React 面板/卡片
  locale/               # 中英文
  docs/DETAIL.md
```

Host 工具（先做 4 个）：
- `contest.search(query, filters)` → 列表
- `contest.top(profile, limit)` → 重点攻/可看
- `contest.detail(id)` → 金额/截止/资格/证据
- `contest.match(profile)` → fit + 理由

Client 面板：
- 一个「赛事」侧栏/面板：搜索框 + 3 档 tab + 卡片列表 + 详情
- 用 `--dsw-alias-*` 主题 token；不要复制自己的 CSS
- 数据从 GitHub Pages 的 JSON 拉，或 Host 读工作区文件

**工作量**：工具 1–2 天；原生面板 3–5 天；打包/安装 1 天。

### 怎么找别人的工作台 / 市场

- DSH 当前 profile 的 **Plugins / Discover** 页（`dsh-plugin-market`，实验性）可浏览配置的插件索引
- `plugin_manager list_bundles/list_plugins` 可看已安装/可安装 bundle
- 官方包目录：`dsh-client-ui-*` 就是各种 UI 能力的参考实现
- GitHub 搜索：`dsh-plugin`、`cordis.patch.yml`、`dsh.client`
- **没有统一的“工作台标准市场”**：DSH 市场是配置化的插件索引；Coze/WorkBuddy/钉钉各有自己的商店

---

## 二、还能发布在哪里

| 渠道 | 类型 | 适合 | 成本 |
|---|---|---|---|
| GitHub Pages（已上线） | Web | 主站/演示/SEO | 0 |
| Vercel / Cloudflare Pages | Web | 自定义域名/更快/分析 | 0–低 |
| **DSH 插件市场/索引** | 插件 | Agent 用户 | 开发+上架 |
| **WorkBuddy**（若有应用/插件市场） | 平台 | 它的用户 | 按平台规范适配 |
| Coze / 扣子 | Bot/App 商店 | 中文 AI 用户 | 中 |
| 钉钉/飞书工作台 | 企业应用 | B 端/团队 | 中高 |
| 微信小程序 | 小程序 | 移动端/分享 | 高（审核/主体） |
| Chrome 扩展 | 浏览器 | 快速查看 | 中 |
| Product Hunt / HN / V2EX / 即刻 / 小红书 / 知乎 / 少数派 | 内容分发 | 冷启动 | 低 |
| GitHub Topics / Awesome lists | 开发者 | 开源曝光 | 低 |

**策略**：**Web 站是唯一主产品**；DSH/WorkBuddy/Coze 做“薄壳”，只嵌数据与核心交互，不做第二套完整 UI。否则维护成本会翻倍。

---

## 三、UI 是不是太弱？要做前两个，必须先加强吗？

**是。** 现在 UI 是“能看”，还不是“好用”：

### 必须先补（V2.0）
1. **数据新鲜度**：顶部显示“数据截至/上次更新”，比任何动画都重要
2. **收藏/已投/放弃**：现在只有画像/对比本地保存
3. **分享链接**：单条赛事、筛选状态可复制
4. **Onboarding**：第一次访问 30 秒选画像，而不是直接丢表格
5. **空/加载/错误状态**：现在数据内嵌，未来接 API 必须有
6. **移动端**：表格在手机上是硬伤，改卡片
7. **可访问性**：键盘、对比度、aria

### 如果做 DSH 原生面板
- 不要搬 419KB 的整页；做**紧凑卡片列表 + 详情抽屉**
- 用 DSH host 组件/主题，不复制自己的 CSS
- 表格只保留 4 列：赛事/现金/截止/fit；其余进详情
- 工具返回结构化 JSON，面板只负责展示

### 如果做 WorkBuddy/Coze
- 用平台自带 UI 组件；我们只提供数据和工具
- 不做第二套筛选器

---

## 四、推荐顺序

1. **V2.0 Web 工作台强化**（1–2 周）：日期/收藏/分享/onboarding/移动端
2. **DSH 轻插件 MVP**（3–5 天）：4 个工具 + 一个紧凑面板
3. **分发**：GitHub/自定义域名 → DSH 索引 → WorkBuddy/Coze → 内容平台
4. **后端**：等有 30–50 周活/10 个提醒请求再做

**一句话：先把 Web 工作台做成“每天愿意打开”的产品，再把它塞进 DSH/WorkBuddy 做入口；不要反过来。**
