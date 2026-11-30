# 第三步前 · 核实：现金结构、门槛、兑现

> 目的：把"看起来有钱"变成"能算清多少钱、要花多少成本拿"。
> 铁律：**现金结构只认官方原文；算不出来写「未核实」；门槛折成本，红线才出局。**

---

## 一、证据分级（进 `evidence` 字段）

| 级别 | 定义 | 可写内容 |
|---|---|---|
| **A** | 主办方官方赛事页 / 规则页 / 奖励页 / 课题榜单原文 | 金额、名额、资格、截止全部可写 |
| **B** | 官方页面快照、官方公众号/社群公告、官方邮件 | 可写；日期类尽量回查 A |
| **C** | 聚合站（CompeteHub/赛氪/创赛网…）、转载、媒体报道、博主教程 | **只作线索**，不得作为金额/日期依据 |
| **D** | 推断或用户转述 | 标「未核实」，需本人确认 |

> 聚合站错译、过期是常态（例：某"广州"黑客松实际在加州）。凡 C 级，必须回官方页。

---

## 二、现金结构（决定 EV 模型）

### 比赛/黑客松 → `ladder`（Σ 档位×概率）

```bash
python scripts/bank.py data/contests.json --update --id 6 \
  --ladder "一等奖:80000:2:0.01,二等奖:30000:6:0.03" \
  --payout "赛后 30 个工作日发放，无抽成"
```
- 概率 = 名额 ÷ 预估参赛数（宁保守）。只有"参与即得"才可固定金额，不给概率。
- 官方写"总奖池 30 万"只进 `cash_pool`，不进档位。

### 悬赏/众包/创作 → `unit`（单价×件数×选中率）

```bash
python scripts/bank.py data/contests.json --update --id 8 \
  --unit-price 800 --units 5 --accept-prob 0.6
```
- 单价取**中位**，不是标题"最高单价"。
- 漏洞类先读 scope/授权范围；英文平台打 `english_only` 红线。

### 揭榜挂帅/课题 → `fixed`（经费×命中率）

```bash
python scripts/bank.py data/contests.json --update --id 9 --grant 300000 --accept-prob 0.1
```
- 记录是否分期（立项 30% / 验收 70%）、揭榜方资格（多数要企业主体）。

---

## 三、双截止规程

1. 报名/接单截止 与 交付/提交截止 分两个字段。
2. 官方只给一个日期 → 写「单一截止日（未区分报名/交付）」，**不擅自认定**。
3. 多来源日期不同 → 全部写 `deadline_conflicts`（value/source/tier/checked_at），报告原样并列。
4. 动态渲染页抓不到 → 用官方公告 B 级替代或标「未能核实」，不编日期。

---

## 四、门槛目录（唯一来源 `scripts/schema.py`）

| 门槛 | 默认严重度 | 成本 | 处理 |
|---|---|---:|---|
| entry_fee 报名费 | hard | — | 红线 |
| voting_ranked 拉票排名 | hard | — | 红线 |
| on_camera_required 出镜 | hard | — | 红线（附演示录屏只扣分） |
| media_as_subject 主体即媒体 | hard | — | 红线 |
| sales_followup_required 销售跟进 | hard | — | 红线 |
| student_only 限学生 | hard | — | 红线 |
| english_only 英文提交 | hard | — | 红线（S 档可另议翻译成本） |
| region_excluded 地区排除 | hard | — | 红线 |
| invitation_only 定邀 | hard | — | 红线 |
| qualification_required 资质/案例 | hard | — | 红线 |
| age_limit 年龄 | hard | — | 红线 |
| onsite_required 线下决赛 | convertible | 24h | S/A 档列"成本待拍板"，其余默认不做 |
| business_license 需企业主体 | convertible | 2h | 用现有公司，核注册时间/行业/对公账户 |
| registered_capital 注册资金 | convertible | 4h | ≤10 万可行，超过硬阻 |
| deposit_required 保证金 | convertible | 2h | 核金额/退还条件 |
| team_mandatory_multi 强制组队 | convertible | 12h | 2–3 人可；>3 人硬阻 |
| proprietary_stack 绑定技术栈 | convertible | 16h | 迁移/学习成本 |
| open_source_required 要求开源 | convertible | 2h | 脱敏外壳 |
| ip_assignment IP 归属 | unknown | — | 读细则 |
| delivery_penalty 交付罚则 | unknown | — | 悬赏/课题常见 |

登记：`--gate onsite_required:convertible:24`（可覆盖严重度与成本）。出局的仍保留在库。

---

## 五、兑现实务

| 项 | 要确认 |
|---|---|
| 发放时间 | 赛后多久、是否分期、是否"落地后发第二期" |
| 付款形态 | 转账/对公/平台余额/**礼品卡/代金券**（后者不算纯现金） |
| 扣税/抽成 | 是否代扣、平台抽成比例、跨境税 |
| 领取条件 | 是否要求注册公司、本地落地、独家授权 |
| 时效 | 奖金有效期、是否需期限内领 |

兑现写不清 → 标「兑现未写清」，仍进榜但不进「重点攻」第一位。

---

## 六、常见坑

1. 总奖池 ≠ 单队可得（30 万分 20 档）。
2. 最高单价 ≠ 中位单价（悬赏标题党）。
3. 积分/礼品卡伪装现金（"价值 ¥5000 等值积分"）。
4. 课题分期，验收不过等于零。
5. 海外奖金预扣税 + 汇款合规。
6. 聚合站日期滞后/地点错译。
7. 币种：$120,000 与 ¥120,000 差 7 倍，必填 `currency`。
8. "礼品价值"措辞：品牌测评类常这么写，必须进创作群/官方客服确认是否现金。
