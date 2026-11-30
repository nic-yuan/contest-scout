#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S1.7 验收报告：源覆盖矩阵 + 每个参考项目的源覆盖率 + 缺口清单。"""

import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
COV = os.path.join(ROOT, "data", "coverage.json")
REG = os.path.join(ROOT, "data", "sources.json")
OUT = os.path.join(ROOT, "references", "source-map-v2.md")

IGNORE_HOST_PREFIX = ("localhost", "raw.githubusercontent.com", "127.0.0.1")
ALIAS = {"localhost": "github.com", "localhost:8080": "github.com"}
PROVINCES = ["北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江",
             "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南",
             "湖北", "湖南", "广东", "广西", "海南", "重庆", "四川", "贵州",
             "云南", "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆"]


def norm_url(u):
    if not u:
        return ""
    s = re.sub(r"^https?://", "", str(u).strip().lower())
    s = s.split("#")[0].split("?")[0].replace("www.", "")
    return s.rstrip("/")


def host(u):
    return norm_url(u).split("/")[0]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--gov", default=r"C:\Work\s17\gov.json")
    p.add_argument("--extra", action="append", default=[])
    p.add_argument("--learn", action="append", default=[])
    p.add_argument("--out", default=OUT)
    args = p.parse_args()

    cov = json.load(io.open(COV, encoding="utf-8"))
    reg = json.load(io.open(REG, encoding="utf-8"))
    srcs = cov["sources"]
    our_hosts = {host(s.get("url")) for s in srcs if s.get("url")}
    from collections import Counter
    tiers = Counter(s.get("tier") for s in reg["sources"])
    acc = Counter(s.get("access_method") for s in reg["sources"])
    yld = Counter(s.get("expected_yield") for s in reg["sources"])
    types = Counter(s.get("type") for s in srcs)

    # 省份
    regions = []
    if os.path.exists(args.gov):
        g = json.load(io.open(args.gov, encoding="utf-8"))
        regions = [s.get("region") for s in g.get("sources") or [] if s.get("region")]
    covered_prov = {x for x in regions if x in PROVINCES}
    missing_prov = [x for x in PROVINCES if x not in covered_prov]

    # 学习项目覆盖率
    project_stats, uncovered = [], {}
    for path in args.learn:
        if not path or not os.path.exists(path):
            continue
        d = json.load(io.open(path, encoding="utf-8"))
        for proj in d.get("projects") or []:
            ss = proj.get("sources") or []
            hosts = [host(x.get("url")) for x in ss if x.get("url") and not host(x.get("url")).startswith(IGNORE_HOST_PREFIX) and not host(x.get("url")).endswith(".supabase.co")]
            hit = [h for h in hosts if h in our_hosts]
            pct = len(hit) * 100.0 / len(hosts) if hosts else 0.0
            project_stats.append((proj.get("repo"), len(hosts), len(hit), pct))
            for x in ss:
                h = host(x.get("url"))
                if not h or h.startswith(IGNORE_HOST_PREFIX) or h.endswith(".supabase.co"):
                    continue
                if h in ALIAS:
                    h = ALIAS[h]
                if h and h not in our_hosts:
                    uncovered.setdefault(h, x.get("name") or "")

    lines = ["# 源地图 v2（S1.7 验收）", "",
             "> 统计时间：2026-11-30 ｜ 数据：data/coverage.json + data/sources.json", "",
             "## 一、总量", "",
             "| 指标 | 数值 |", "|---|---|",
             "| 覆盖源 | **%d** |" % len(srcs),
             "| 源配置 | %d |" % len(reg["sources"]),
             "| tier | S %d / A %d / B %d / C %d |" % (tiers.get("S", 0), tiers.get("A", 0),
                                                       tiers.get("B", 0), tiers.get("C", 0)),
             "| 采集方式 | api %d / html %d / search %d / manual %d / rss %d |"
             % (acc.get("api", 0), acc.get("html", 0), acc.get("search", 0),
                acc.get("manual", 0), acc.get("rss", 0)),
             "| 预期产出 | high %d / mid %d / low %d / dead %d |"
             % (yld.get("high", 0), yld.get("mid", 0), yld.get("low", 0), yld.get("dead", 0)),
             "| 类型 | bigtech %d / gov %d / community %d / overseas %d |"
             % (types.get("bigtech", 0), types.get("gov", 0),
                types.get("community", 0), types.get("overseas", 0)), "",
             "## 二、省级覆盖", "",
             "已覆盖：**%d/31** %s" % (len(covered_prov), "、".join(sorted(covered_prov)) or "—"),
             "",
             "缺：%s" % ("、".join(missing_prov) or "无"), "",
             "## 三、参考项目源覆盖率", "",
             "| 项目 | 源数 | 我们已覆盖 | 覆盖率 |", "|---|---|---|---|"]
    for repo, n, hit, pct in project_stats:
        lines.append("| %s | %d | %d | %.0f%% |" % (repo, n, hit, pct))
    lines += ["", "## 四、尚未覆盖的学习源（候选补源）", ""]
    if uncovered:
        for h, n in sorted(uncovered.items()):
            lines.append("- `%s`（%s）" % (h, n))
    else:
        lines.append("- 无")
    lines += ["", "## 五、验收判定", "",
              "- 源总数 ≥250：%s（当前 %d）" % ("✅" if len(srcs) >= 250 else "❌", len(srcs)),
              "- 省份 31/31：%s（当前 %d）" % ("✅" if len(covered_prov) >= 31 else "❌", len(covered_prov)),
              "- 学习源覆盖率 ≥90%%：%s"
              % ("✅" if all(pct >= 90 for _, _, _, pct in project_stats) else "⚠️ 见上表"), ""]
    text = "\n".join(lines) + "\n"
    io.open(args.out, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
