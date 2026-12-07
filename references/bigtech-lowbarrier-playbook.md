# 大厂低门槛现金赛 · 源族 Playbook

> 目标：少漏「大厂办、有现金、参与/前 N 名就有奖、门槛低」的赛事。
> 这类赛事不是传统黑客松，常出现在：活动中心、游戏官网、创作者社区、品牌 campaign。

## 一、识别特征（命中 2 条以上就入库）

- 有**参与奖 / 前 N 名 / 投稿瓜分 / 先到先得**
- 报名免费，个人可报
- 线上提交，≤ 8h 能出最小作品
- 大厂/品牌主办，有明确现金池
- 不要求企业主体、不要求全英文、不强制线下

## 二、固定官方源

| 厂商 | 源 | 入口 |
|---|---|---|
| 腾讯 | 游点灵 AI 游戏创作 | https://awards.craft.qq.com/ |
| 腾讯 | QQ 炫舞官方活动 | https://x5.qq.com/webplat/info/news_version3/146/35241/35242/35256/m20407/ |
| 腾讯 | 腾讯游戏创作大赛 | https://gameinstitute.qq.com/awards2026 |
| 腾讯 | 腾讯云开发者社区活动 | https://cloud.tencent.com/developer/salon/activities |
| 腾讯 | 腾讯设计 Ardot | https://ardot.tencent.com/ |
| 字节 | TRAE AI 创造力大赛 | https://www.trae.cn/ai-creativity |
| 字节 | 即梦 AI 活动 | https://jimeng.jianying.com/ |
| 字节 | 豆包 | https://www.doubao.com/ |
| 阿里 | 千问 AI 创造大赛 | https://www.qianwen.com/ |
| 阿里 | 天池 | https://tianchi.aliyun.com/competition |
| 百度 | 文心/文小言 | https://yiyan.baidu.com/ |
| 快手 | 可灵 AI | https://klingai.kuaishou.com/ |
| 小红书 | 创作活动/话题页 | https://www.xiaohongshu.com/ |
| B 站 | 创作活动 | https://www.bilibili.com/blackboard/activity-list.html |

## 三、固定检索式

```text
site:awards.craft.qq.com 2026 大赛
site:gameinstitute.qq.com 2026 大赛 现金
site:x5.qq.com 现金 创作 瓜分
site:cloud.tencent.com/developer 2026 大赛 现金
site:trae.cn 大赛 现金
site:jimeng.jianying.com 活动 现金
site:qianwen.com 大赛 现金
"前100名" "参与奖" 腾讯 2026
"投稿瓜分" 现金 2026
"先到先得" "参与奖" 大厂 2026
```

负词：`-学生 -校园 -招聘 -笔试`（降低噪音；但学生赛保留在库，只降权）

## 四、入库字段

每条新增建议带：

```json
{
  "award_mode": "participation | ranked | hybrid",
  "participation_award": {"amount": 1000, "slots": 100, "condition": "前100名符合要求"},
  "barrier_level": "easy | medium | hard",
  "entry_free": true,
  "onsite_required": false
}
```

## 五、扫源纪律

1. 先官方页，再聚合站；聚合站只能当线索（C 级）。
2. 每个源记录 `last_checked`、`found_last`；没有 adapter 的标 `manual`，不假装自动扫过。
3. 新赛事必须写 deadline / prize / eligibility 三条事实，带 source + checked_at。
4. 「参与奖」要写清：名额、金额、触发条件（前 N 名/点赞/投稿/先到先得）。
5. 不把积分、流量、代金券折成现金；只写现金部分。
