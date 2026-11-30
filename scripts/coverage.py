#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cash-races · 覆盖台账：按「机会形态」分别记账，防止某一类整类漏掉。

用法：
  python scripts/coverage.py data/coverage.json --seed
  python scripts/coverage.py data/coverage.json --status
  python scripts/coverage.py data/coverage.json --status --kind bounty
  python scripts/coverage.py data/coverage.json --gaps
  python scripts/coverage.py data/coverage.json --touch tianchi,butian --found tianchi=2
  python scripts/coverage.py data/coverage.json --add-source --id x --name "源" --kind race --type gov --url https://...
"""

import argparse
import json
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import dates
import schema

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# (id, 名称, 形态, 类型, 主域名, 复查间隔天)
DEFAULT_SOURCES = [
    # ---------- race · 大厂/平台
    ("tianchi", "阿里云天池（赛事）", "race", "bigtech", "https://tianchi.aliyun.com", 7),
    ("aliyun-dev", "阿里云开发者社区（大赛/活动）", "race", "bigtech", "https://developer.aliyun.com", 7),
    ("tencent-cloud", "腾讯云开发者社区（大赛）", "race", "bigtech", "https://cloud.tencent.com/developer", 7),
    ("huawei-dev", "华为云开发者大赛", "race", "bigtech", "https://developer.huaweicloud.com", 7),
    ("volcengine", "火山引擎（活动/大赛）", "race", "bigtech", "https://www.volcengine.com", 7),
    ("coze-cn", "扣子 Coze（生态/大赛）", "race", "bigtech", "https://www.coze.cn", 7),
    ("baidu-aistudio", "百度飞桨 AI Studio 大赛", "race", "bigtech", "https://aistudio.baidu.com", 7),
    ("alipay-tbox", "支付宝百宝箱 / 蚂蚁生态", "race", "bigtech", "https://tbox.alipay.com", 14),
    ("jd-cloud", "京东云 / 言犀", "race", "bigtech", "https://developer.jdcloud.com", 14),
    ("xfyun", "科大讯飞开放平台（iFlytek 大赛）", "race", "bigtech", "https://challenge.xfyun.cn", 7),
    ("zhipu", "智谱开放平台", "race", "bigtech", "https://www.zhipuai.cn", 14),
    ("moonshot", "月之暗面 Kimi 开放平台", "race", "bigtech", "https://www.moonshot.cn", 14),
    ("minimax", "MiniMax 开放平台", "race", "bigtech", "https://www.minimaxi.com", 14),
    ("sensetime", "商汤科技", "race", "bigtech", "https://www.sensetime.com", 30),
    ("nvidia-dev", "NVIDIA 开发者计划", "race", "bigtech", "https://developer.nvidia.com", 14),
    ("modelscope", "魔搭 ModelScope", "race", "bigtech", "https://modelscope.cn", 7),
    ("openanolis", "龙蜥社区 OpenAnolis", "race", "bigtech", "https://openanolis.cn", 7),
    ("cvmart", "极市平台（视觉赛事）", "race", "bigtech", "https://www.cvmart.net", 7),
    ("wechat-dev", "微信开放社区（活动）", "race", "bigtech", "https://developers.weixin.qq.com", 14),
    # ---------- race · 社区/内容平台
    ("xhs", "小红书（官方活动/品牌赛）", "race", "community", "https://www.xiaohongshu.com", 7),
    ("bilibili", "哔哩哔哩（创作/技术活动）", "race", "community", "https://www.bilibili.com", 14),
    ("juejin", "掘金（技术活动/征文）", "race", "community", "https://juejin.cn", 14),
    # ---------- race · 政府/园区
    ("cxcyds", "中国创新创业大赛", "race", "gov", "https://www.cxcyds.com", 7),
    ("mohrss", "人社部（中国创翼）", "race", "gov", "https://www.mohrss.gov.cn", 14),
    ("chinatorch", "科技部火炬中心", "race", "gov", "https://www.chinatorch.gov.cn", 14),
    ("miit", "工信部（工业文化/赛事）", "race", "gov", "https://www.miit.gov.cn", 14),
    ("nda", "国家数据局（数据要素大赛）", "race", "gov", "https://www.nda.gov.cn", 14),
    ("zj-rlsbt", "浙江省人社厅", "race", "gov", "https://rlsbt.zj.gov.cn", 7),
    ("zj-kjt", "浙江省科技厅", "race", "gov", "https://kjt.zj.gov.cn", 14),
    ("hz-hrss", "杭州市人社局", "race", "gov", "https://hrss.hangzhou.gov.cn", 7),
    ("hz-kjj", "杭州市科技局", "race", "gov", "https://kj.hangzhou.gov.cn", 14),
    ("yuhang", "余杭区政府（人才/产业）", "race", "gov", "https://www.yuhang.gov.cn", 7),
    # ---------- race · 聚合器/海外
    ("hackertrip", "HackerTrip 赛事聚合", "race", "community", "https://hackertrip.space/explore", 3),
    ("huodongxing", "活动行", "race", "community", "https://www.huodongxing.com", 7),
    ("jiqizhixin", "机器之心", "race", "community", "https://www.jiqizhixin.com", 3),
    ("qbitai", "量子位", "race", "community", "https://www.qbitai.com", 3),
    ("36kr", "36 氪（创投/大赛）", "race", "community", "https://36kr.com", 7),
    ("cyzone", "创业邦", "race", "community", "https://www.cyzone.cn", 7),
    ("devpost", "Devpost（海外，现金奖金）", "race", "overseas", "https://devpost.com", 7),
    ("devfolio", "Devfolio（海外）", "race", "overseas", "https://devfolio.co", 14),
    ("lablab", "lablab.ai（海外 AI 黑客松）", "race", "overseas", "https://lablab.ai", 7),
    # ---------- bounty · 悬赏/众包/漏洞
    ("butian", "补天漏洞响应平台", "bounty", "community", "https://www.butian.net", 3),
    ("vulbox", "漏洞盒子", "bounty", "community", "https://www.vulbox.com", 3),
    ("hackerone", "HackerOne（海外漏洞赏金）", "bounty", "overseas", "https://www.hackerone.com", 7),
    ("bugcrowd", "Bugcrowd（海外漏洞赏金）", "bounty", "overseas", "https://www.bugcrowd.com", 7),
    ("algora", "Algora（开源 bounty）", "bounty", "overseas", "https://algora.io", 3),
    ("issuehunt", "IssueHunt（开源 bounty）", "bounty", "overseas", "https://issuehunt.io", 7),
    ("gitcoin", "Gitcoin（开源赏金/资助）", "bounty", "overseas", "https://www.gitcoin.co", 14),
    ("ospp", "开源之夏（带津贴项目）", "bounty", "community", "https://summer-ospp.ac.cn", 30),
    ("proginn", "程序员客栈（技术众包）", "bounty", "community", "https://www.proginn.com", 7),
    # ---------- grant · 揭榜挂帅/课题
    ("chinachallenge", "中国创新挑战赛（科技部火炬）", "grant", "gov", "https://www.chinatorch.gov.cn", 14),
    ("chinatorch-ts", "火炬中心「揭榜挂帅」专栏", "grant", "gov", "https://www.chinatorch.gov.cn", 14),
    ("miit-ts", "工信部「揭榜挂帅」", "grant", "gov", "https://www.miit.gov.cn", 14),
    ("zj-kjt-ts", "浙江省科技厅（揭榜挂帅）", "grant", "gov", "https://kjt.zj.gov.cn", 7),
    ("gd-kjt", "广东省科技厅（揭榜挂帅）", "grant", "gov", "https://gdstc.gd.gov.cn", 14),
    ("js-kjt", "江苏省科技厅（揭榜挂帅）", "grant", "gov", "https://kxjst.jiangsu.gov.cn", 14),
    ("sh-kjj", "上海市科委（揭榜挂帅）", "grant", "gov", "https://stcsm.sh.gov.cn", 14),
    ("bj-kw", "北京市科委（揭榜挂帅）", "grant", "gov", "https://kw.beijing.gov.cn", 14),
    ("cast-kc", "中国科协「科创中国」", "grant", "gov", "https://www.cast.org.cn", 14),
    ("kczg", "科创中国·技术需求库（企业需求揭榜，逐条标价）", "grant", "gov",
     "https://kczg.org.cn", 3),
    ("huawei-challenge", "华为难题揭榜（黄大年茶思屋）", "grant", "bigtech", "https://www.chaspark.com", 14),
    # ---------- creator · 平台创作激励
    ("wechat-mp", "微信公众号（原创/流量主/征集）", "creator", "bigtech", "https://mp.weixin.qq.com", 7),
    ("toutiao", "今日头条号（创作激励）", "creator", "bigtech", "https://mp.toutiao.com", 14),
    ("baijiahao", "百家号（创作激励）", "creator", "bigtech", "https://baijiahao.baidu.com", 14),
    ("xhs-creator", "小红书创作者激励", "creator", "community", "https://creator.xiaohongshu.com", 14),
    ("bilibili-creator", "B 站创作激励", "creator", "community", "https://member.bilibili.com", 14),
    ("zhihu", "知乎（盐选/征稿）", "creator", "community", "https://www.zhihu.com", 14),
    ("juejin-camp", "掘金征文/创作者激励", "creator", "community", "https://juejin.cn", 7),
    ("csdn-blog", "CSDN 征文/付费专栏", "creator", "community", "https://www.csdn.net", 14),
    ("infoq-write", "InfoQ 写作/征文", "creator", "community", "https://www.infoq.cn", 14),
    ("tencent-cloud-write", "腾讯云社区征文", "creator", "bigtech", "https://cloud.tencent.com/developer", 7),
    ("aliyun-write", "阿里云社区征文", "creator", "bigtech", "https://developer.aliyun.com", 7),
    ("shipinhao", "微信视频号创作激励", "creator", "bigtech", "https://channels.weixin.qq.com", 14),
    # ---------- 聚合站（T2 线索层：列表常为 SPA，用 site: 检索 + 回官方页核实）
    ("competehub", "CompeteHub / AI赛事通（全球 AI 竞赛聚合，含中国区）", "race", "community",
     "https://competehub.dev/zh/regions/China/All", 3),
    ("ai-contest-radar", "AI 赛事雷达（GitHub 每日自动聚合）", "race", "community",
     "https://github.com/ye4wzp/ai-contest-radar", 3),
    ("v2ex-ai-contest", "V2EX「AI 赛事通」月汇总帖", "race", "community",
     "https://global.v2ex.co", 7),
    ("saikr", "赛氪（大学生竞赛/奖金公告）", "race", "community", "https://www.saikr.com", 7),
    ("cnchuangsai", "创赛网（大学生双创竞赛）", "race", "community", "https://www.cnchuangsai.com", 7),
    ("cchccc", "创成汇（创新创业大赛报名聚合）", "race", "community", "https://www.cchccc.com", 7),
    ("supermatch", "SuperMatch（网安比赛聚合，微信搜一搜可达）", "race", "community", "", 7),
    ("nowcoder", "牛客竞赛（技术/算法赛）", "race", "community", "https://www.nowcoder.com", 14),
    ("oschina", "开源中国（活动/征文）", "creator", "community", "https://www.oschina.net", 14),
    ("mlh", "Major League Hacking（海外学生黑客松）", "race", "overseas", "https://mlh.io", 14),
    # ---------- 大厂补充（v4 台账里用过、便于交叉核对）
    ("aliyun-tongyi", "阿里通义 / 百炼生态活动", "race", "bigtech", "https://tongyi.aliyun.com", 14),
    ("tencent-hunyuan", "腾讯混元 / 元器", "race", "bigtech", "https://hunyuan.tencent.com", 14),
    ("huawei-community", "华为云社区 / 博客公告", "race", "bigtech", "https://bbs.huaweicloud.com", 7),
    ("hiascend", "华为昇腾社区", "race", "bigtech", "https://www.hiascend.com", 14),
    ("doubao", "豆包 / 火山方舟", "race", "bigtech", "https://www.doubao.com", 14),
    ("meituan-tech", "美团技术团队（技术赛）", "race", "bigtech", "https://tech.meituan.com", 30),
    ("xiaomi-dev", "小米开发者平台", "race", "bigtech", "https://dev.mi.com", 30),
    ("oppo-dev", "OPPO 开放平台", "race", "bigtech", "https://open.oppomobile.com", 30),
    ("vivo-dev", "vivo 开放平台", "race", "bigtech", "https://dev.vivo.com.cn", 30),
    ("honor-dev", "荣耀开发者", "race", "bigtech", "https://developer.honor.com", 30),
    ("openatom", "开放原子开源基金会", "race", "bigtech", "https://www.openatom.org", 14),
    ("atlassian", "Atlassian 开发者社区（Codegeist 等）", "race", "bigtech", "https://community.atlassian.com", 14),
    # ---------- 赛事/活动 HUB 站（2026-11-28 补充：线索层，必须回官方页）
    ("cnmaker", "创客中国（工信部中小企业创新创业大赛 HUB）", "race", "gov",
     "https://www.cnmaker.org.cn", 3),
    ("52jingsai", "我爱竞赛网（大学生竞赛聚合）", "race", "community",
     "https://www.52jingsai.com", 7),
    ("huodongjia", "活动家（活动/峰会/赛事聚合）", "race", "community",
     "https://www.huodongjia.com", 7),
    ("bagevent", "百格活动（活动发布/报名平台）", "race", "community",
     "https://www.bagevent.com", 7),
    ("hdb", "互动吧（本地活动/赛事，域名 hudongba.com）", "race", "community",
     "https://www.hudongba.com", 7),
    ("datafountain", "DataFountain（数据竞赛 HUB，现金奖池）", "race", "community",
     "https://www.datafountain.cn", 3),
    ("datacastle", "DataCastle（数据竞赛 HUB，现金奖池）", "race", "community",
     "https://www.datacastle.cn", 7),
    ("biendata", "Biendata（AI 数据竞赛 HUB）", "race", "community",
     "https://www.biendata.com", 7),
    ("segmentfault", "SegmentFault 活动（技术赛事/黑客松）", "race", "community",
     "https://segmentfault.com", 7),
    ("gitee", "Gitee 活动（开源赛事/悬赏）", "race", "community",
     "https://gitee.com", 7),
    ("atomgit", "AtomGit 活动（开源赛事/悬赏）", "race", "community",
     "https://atomgit.com", 7),
    ("gitcode", "GitCode 赛事中心（开源/算法赛）", "race", "community",
     "https://competition.gitcode.com", 7),
    ("aicrowd", "AIcrowd（海外 AI 竞赛 HUB，现金奖池）", "race", "overseas",
     "https://www.aicrowd.com", 7),
    ("kaggle", "Kaggle Competitions（海外数据竞赛，现金奖池）", "race", "overseas",
     "https://www.kaggle.com/competitions", 3),
    ("topcoder", "Topcoder Challenges（海外，现金奖池）", "race", "overseas",
     "https://www.topcoder.com/challenges", 7),
    ("hackerearth", "HackerEarth Challenges（海外，现金奖池）", "race", "overseas",
     "https://www.hackerearth.com/challenges", 7),
    ("zindi", "Zindi（海外数据竞赛，现金奖池）", "race", "overseas",
     "https://zindi.africa", 7),
    ("drivendata", "DrivenData（海外社会公益数据竞赛）", "race", "overseas",
     "https://www.drivendata.org", 7),
    ("hackathoncom", "Hackathon.com（海外黑客松 HUB）", "race", "overseas",
     "https://www.hackathon.com", 7),
    ("taikai", "TAIKAI（海外黑客松平台，现金奖池）", "race", "overseas",
     "https://taikai.network", 7),
    ("unstop", "Unstop（印度/全球竞赛与黑客松）", "race", "overseas",
     "https://unstop.com", 7),
    ("herox", "HeroX（海外众包挑战/奖金赛）", "race", "overseas",
     "https://www.herox.com", 7),
    ("apify-hackathon", "Hackathon Finder（Apify 聚合 Devpost/Devfolio/Unstop/MLH）", "race", "overseas",
     "https://apify.com/alabaster_estate_eo8/hackathon-finder", 7),
    ("luma", "Luma（同城/线上活动与黑客松）", "race", "overseas",
     "https://lu.ma", 7),
]


def now_date():
    return datetime.now(dates.CST).strftime("%Y-%m-%d")


def load(path):
    if not os.path.exists(path):
        return {"version": schema.VERSION, "updated_at": "", "sources": []}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("sources", [])
    return data


def save(path, data):
    data["version"] = schema.VERSION
    data["updated_at"] = now_date()
    d = os.path.dirname(os.path.abspath(path))
    if d:
        os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    print("已保存：%s（%d 源）" % (path, len(data["sources"])))


def age_days(src, today=None):
    last = dates.parse_dt(src.get("last_checked") or "")
    if not last:
        return 9999
    t = today or datetime.now(dates.CST)
    return (t.date() - last.date()).days


def cmd_seed(args):
    data = load(args.file)
    have = {s.get("id") for s in data["sources"]}
    added = 0
    for sid, name, kind, typ, url, cad in DEFAULT_SOURCES:
        if sid in have:
            continue
        data["sources"].append({"id": sid, "name": name, "kinds": [kind], "type": typ,
                                "url": url, "cadence_days": cad,
                                "last_checked": "", "found_last": 0, "note": ""})
        added += 1
    save(args.file, data)
    print("新增 %d 个源，当前 %d 个" % (added, len(data["sources"])))


def cmd_status(args):
    data = load(args.file)
    srcs = data["sources"]
    if not srcs:
        print("覆盖台账为空：先 --seed")
        return 1
    today = dates.parse_dt(args.today) if args.today else datetime.now(dates.CST)
    rows = []
    for s in srcs:
        age = age_days(s, today)
        cad = int(s.get("cadence_days") or 7)
        state = "OK" if age <= cad else ("超期" if age < 9999 else "未扫")
        rows.append((s, age, cad, state))
    print("覆盖台账：%s ｜ 源 %d ｜ 按期 %d ｜ 超期 %d ｜ 从未扫 %d"
          % (data.get("updated_at") or "-", len(rows),
             sum(1 for r in rows if r[3] == "OK"),
             sum(1 for r in rows if r[3] == "超期"),
             sum(1 for r in rows if r[3] == "未扫")))
    print("")
    for kind in schema.KINDS:
        group = [r for r in rows if kind in (r[0].get("kinds") or [])]
        if not group:
            continue
        ok = sum(1 for r in group if r[3] == "OK")
        stale = sum(1 for r in group if r[3] == "超期")
        never = sum(1 for r in group if r[3] == "未扫")
        print("%-12s 源 %2d ｜ 按期 %2d ｜ 超期 %2d ｜ 未扫 %2d %s"
              % (schema.KIND_LABELS[kind], len(group), ok, stale, never,
                 "← 这一类完全没扫" if ok == 0 else ""))
    print("")
    if args.kind:
        rows = [r for r in rows if args.kind in (r[0].get("kinds") or [])]
    rows.sort(key=lambda r: (-r[1], r[0].get("id")))
    print("%-18s %-16s %-8s %-6s %-6s %s" % ("ID", "形态", "距今", "间隔", "状态", "名称"))
    print("-" * 96)
    for s, age, cad, state in rows:
        print("%-18s %-16s %-8s %-6s %-6s %s" % (
            s.get("id"), "/".join(schema.KIND_LABELS.get(k, k) for k in (s.get("kinds") or [])),
            "从未" if age >= 9999 else "%d天" % age, "%d天" % cad, state, s.get("name")))
    return 0


def cmd_gaps(args):
    data = load(args.file)
    today = dates.parse_dt(args.today) if args.today else datetime.now(dates.CST)
    stale = [s for s in data["sources"] if age_days(s, today) > int(s.get("cadence_days") or 7)]
    if args.kind:
        stale = [s for s in stale if args.kind in (s.get("kinds") or [])]
    stale.sort(key=lambda s: -age_days(s, today))
    if not stale:
        print("无缺口。")
        return 0
    print("缺口 %d 个：" % len(stale))
    for s in stale:
        age = age_days(s, today)
        print("- [%s] %s ｜ %s ｜ %s" % (
            "/".join(schema.KIND_LABELS.get(k, k) for k in (s.get("kinds") or [])),
            s.get("name"), "从未扫" if age >= 9999 else "%d 天未扫" % age, s.get("url") or ""))
    return 0


def cmd_touch(args):
    data = load(args.file)
    ids = [x.strip() for x in (args.touch or "").split(",") if x.strip()]
    found = {}
    for spec in args.found or []:
        bits = spec.split("=")
        if len(bits) == 2:
            found[bits[0]] = int(bits[1])
    hit = 0
    for s in data["sources"]:
        if s.get("id") in ids:
            s["last_checked"] = args.date or now_date()
            if s["id"] in found:
                s["found_last"] = found[s["id"]]
            hit += 1
            print("[已扫] %s（%s）" % (s.get("name"), s["last_checked"]))
    if hit:
        save(args.file, data)
    missing = [i for i in ids if i not in {s.get("id") for s in data["sources"]}]
    if missing:
        print("[提醒] 台账没有这些 id：%s" % "、".join(missing))
    return 0


def cmd_add_source(args):
    data = load(args.file)
    if not (args.id and args.name and args.kind):
        print("[错误] --add-source 需要 --id --name --kind", file=sys.stderr)
        return 1
    kinds = [k.strip() for k in args.kind.split(",")]
    for k in kinds:
        if k not in schema.KINDS:
            print("[错误] --kind 只能是 %s" % "、".join(schema.KINDS), file=sys.stderr)
            return 1
    if any(s.get("id") == args.id for s in data["sources"]):
        print("[错误] 已存在 id=%s" % args.id, file=sys.stderr)
        return 1
    data["sources"].append({"id": args.id, "name": args.name, "kinds": kinds,
                            "type": args.type or "other", "url": args.url or "",
                            "cadence_days": args.cadence or 7, "last_checked": "",
                            "found_last": 0, "note": args.note or ""})
    save(args.file, data)
    return 0


QUERY_TEMPLATES = {
    "race": ["{name} 2026 大赛 奖金 报名 截止", "{name} 2026 挑战赛 一等奖 现金 官网"],
    "bounty": ["{name} 悬赏 任务 现金 2026", "{name} bounty 单价 开放任务"],
    "grant": ["{name} 揭榜挂帅 2026 经费 申报", "{name} 技术攻关 课题 揭榜"],
    "creator": ["{name} 征文 稿费 2026", "{name} 创作者激励 现金 结算"],
}


def cmd_plan(args):
    """生成本轮扫描计划：逐源检索式 + 待补结构清单。full=全部源，incremental=超期源。"""
    data = load(args.file)
    srcs = data["sources"]
    today = dates.parse_dt(args.today) if args.today else datetime.now(dates.CST)
    rows = []
    for s in srcs:
        age = age_days(s, today)
        cad = int(s.get("cadence_days") or 7)
        due = age > cad or age >= 9999
        if args.plan == "incremental" and not due:
            continue
        rows.append((s, age, cad, due))
    rows.sort(key=lambda r: (-r[1], r[0].get("id")))
    L = ["# 扫描计划（%s）· %s" % (args.plan, today.strftime("%Y-%m-%d")), ""]
    L.append("源 %d 个（%s）｜ 到期 %d 个｜ 用法：按列表逐源跑，扫完 `--touch id,id --found id=N` 记账。"
             % (len(rows), args.plan, sum(1 for r in rows if r[3])))
    L.append("")
    if args.top:
        pri = {"bigtech": 0, "gov": 1, "community": 2, "overseas": 3, "other": 4}
        top = sorted(rows, key=lambda r: (pri.get(r[0].get("type"), 4), -r[1]))[:args.top]
        L.append("## 本轮先扫这 %d 个（大厂/政府优先，其次超期最久）" % len(top))
        L.append("")
        for s, age, cad, due in top:
            kinds0 = s.get("kinds") or ["race"]
            templ = QUERY_TEMPLATES.get(kinds0[0], ["{name} 2026 奖金 报名"])
            L.append("- [%s] %s → `%s`" % (
                s.get("id"), s.get("name"), templ[0].format(name=s.get("name"))))
        L.append("")
    for kind in schema.KINDS:
        group = [r for r in rows if kind in (r[0].get("kinds") or [])]
        if not group:
            continue
        L.append("## %s（%d 源）" % (schema.KIND_LABELS[kind], len(group)))
        L.append("")
        for s, age, cad, due in group:
            templ = QUERY_TEMPLATES.get(kind, ["{name} 2026 奖金 报名"])
            q = " ｜ ".join(t.format(name=s.get("name")) for t in templ[:2])
            L.append("- [%s] %s（%s，%s%s）" % (
                s.get("id"), s.get("name"), s.get("type"),
                "从未扫" if age >= 9999 else "%d天前" % age,
                "，到期" if due else ""))
            L.append("  - 检索式：%s" % q)
            if s.get("url"):
                L.append("  - 官方/入口：%s" % s["url"])
        L.append("")
    if args.deals and os.path.exists(args.deals):
        with open(args.deals, "r", encoding="utf-8") as f:
            deals = json.load(f).get("items") or []
        need = [d for d in deals
                if d.get("status") not in schema.DEAD_STATUSES
                and (d.get("ev_model") == "missing" or schema.missing_fields(d))]
        if need:
            L.append("## 待补结构 / 待核实（%d 条，扫源时顺手补）" % len(need))
            L.append("")
            for d in need[:20]:
                L.append("- #%s %s（%s，缺 %d 项）" % (
                    d.get("id"), d.get("name"), schema.KIND_LABELS.get(d.get("kind"), "?"),
                    len(schema.missing_fields(d))))
            L.append("")
    text = "\n".join(L)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("written: %s" % args.out)
    else:
        print(text)
    return 0



def cmd_kpi(args):
    cov = load(args.file)
    srcs = cov.get("sources") or []
    today = dates.parse_dt(args.today) if getattr(args, "today", None) else datetime.now(dates.CST)
    scanned, overdue, never = [], [], []
    for s in srcs:
        last = dates.parse_dt(s.get("last_checked") or "")
        if last is None:
            never.append(s)
            continue
        age = (today.date() - last.date()).days
        (scanned if age <= int(s.get("cadence_days") or 7) else overdue).append(s)
    found = sum(int(s.get("found_last") or 0) for s in srcs)
    lines = ["# 覆盖 KPI · %s" % today.strftime("%Y-%m-%d"), "",
             "- 源总数：%d ｜ 已扫（未超期）：%d ｜ 超期：%d ｜ 从未扫：%d"
             % (len(srcs), len(scanned), len(overdue), len(never)),
             "- 上次产出合计：%d 条 ｜ 有产出的源：%d"
             % (found, sum(1 for s in srcs if int(s.get("found_last") or 0) > 0))]
    if os.path.exists("data/sources.json"):
        reg = load("data/sources.json").get("sources") or []
        from collections import Counter
        tier = Counter(s.get("tier") for s in reg)
        acc = Counter(s.get("access_method") for s in reg)
        yld = Counter(s.get("expected_yield") for s in reg)
        lines += ["", "## 源表结构", "- tier：%s" % dict(sorted(tier.items())),
                  "- 采集：%s" % dict(sorted(acc.items())),
                  "- 预期产出：%s" % dict(sorted(yld.items()))]
        cov_by_id = {x.get("id"): x for x in srcs}
        zero = [s["id"] for s in reg if int((cov_by_id.get(s["id"]) or {}).get("found_last") or 0) == 0
                and s.get("expected_yield") in ("high", "mid")]
        if zero:
            lines += ["- 高/中预期但零产出（待校正）：%s" % "、".join(zero[:15])]
    if overdue:
        lines += ["", "## 超期源（优先补扫）", "- " + "、".join(s["id"] for s in overdue[:15])]
    if never:
        lines += ["", "## 从未扫", "- " + "、".join(s["id"] for s in never[:15])]
    top = sorted(srcs, key=lambda s: -int(s.get("found_last") or 0))[:10]
    lines += ["", "## 产出 Top10", "| 源 | 上次发现 |", "|---|---|"]
    lines += ["| %s | %s |" % (s["id"], s.get("found_last")) for s in top]
    text = "\n".join(lines) + "\n"
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print("已写入：%s" % args.out)
    return 0


def main():
    p = argparse.ArgumentParser(description="contest-scout v5 覆盖台账")
    p.add_argument("file", nargs="?", default="data/coverage.json")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--seed", action="store_true")
    g.add_argument("--status", action="store_true")
    g.add_argument("--gaps", action="store_true")
    g.add_argument("--touch")
    g.add_argument("--add-source", action="store_true")
    g.add_argument("--kpi", action="store_true")
    g.add_argument("--plan", choices=["full", "incremental"],
                   help="生成扫描计划（full=全部源 / incremental=仅超期源）")
    p.add_argument("--deals", help="--plan 时附带待补结构清单（台账路径）")
    p.add_argument("--top", type=int, help="--plan 时先列出本轮建议扫的 N 个源")
    p.add_argument("--out", help="--plan 输出文件")
    p.add_argument("--kind")
    p.add_argument("--found", action="append")
    p.add_argument("--date")
    p.add_argument("--today")
    p.add_argument("--id")
    p.add_argument("--name")
    p.add_argument("--type")
    p.add_argument("--url")
    p.add_argument("--cadence", type=int)
    p.add_argument("--note")
    args = p.parse_args()
    if args.seed:
        return cmd_seed(args)
    if args.status:
        return cmd_status(args)
    if args.gaps:
        return cmd_gaps(args)
    if args.touch:
        return cmd_touch(args)
    if args.add_source:
        return cmd_add_source(args)
    if args.kpi:
        return cmd_kpi(args)
    if args.plan:
        return cmd_plan(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
