#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""源表 v2 工具：--validate / --sync / --top / --matrix / --explain。

data/sources.json 是「静态策略层」：哪些源、怎么采、值不值得扫。
data/coverage.json 是「运行状态层」：上次何时扫、发现几条。
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

TIERS = {"S", "A", "B", "C"}
ACCESS = {"api", "html", "rss", "search", "manual"}
YIELDS = {"high", "mid", "low", "dead"}
REQUIRED = ("id", "name", "url", "type", "kinds", "tier", "access_method",
            "cadence_days", "weight", "expected_yield", "enabled")


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def validate(data, coverage_path):
    probs = []
    srcs = data.get("sources") or []
    if data.get("version") != 1:
        probs.append("version 应为 1")
    ids = [s.get("id") for s in srcs]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        probs.append("重复 id：%s" % "、".join(dup))
    for s in srcs:
        sid = s.get("id") or "?"
        for k in REQUIRED:
            if k not in s:
                probs.append("%s 缺字段 %s" % (sid, k))
        if s.get("tier") not in TIERS:
            probs.append("%s tier 非法：%r" % (sid, s.get("tier")))
        if s.get("access_method") not in ACCESS:
            probs.append("%s access_method 非法：%r" % (sid, s.get("access_method")))
        if s.get("expected_yield") not in YIELDS:
            probs.append("%s expected_yield 非法：%r" % (sid, s.get("expected_yield")))
        w = s.get("weight")
        if not isinstance(w, (int, float)) or not (0 <= w <= 1):
            probs.append("%s weight 应在 0–1：%r" % (sid, w))
        c = s.get("cadence_days")
        if not isinstance(c, int) or c <= 0:
            probs.append("%s cadence_days 应为正整数：%r" % (sid, c))
        if not s.get("kinds"):
            probs.append("%s kinds 为空" % sid)
    if coverage_path and os.path.exists(coverage_path):
        cov_ids = {x.get("id") for x in load(coverage_path).get("sources") or []}
        missing = sorted(cov_ids - set(ids))
        if missing:
            probs.append("coverage 中有 %d 个源未进 sources.json：%s"
                         % (len(missing), "、".join(missing[:10])))
    return probs


def cmd_validate(args):
    data = load(args.file)
    probs = validate(data, args.coverage)
    print("源表：%d 源 ｜ 文件 %s" % (len(data.get("sources") or []), args.file))
    if probs:
        print("问题 %d 条：" % len(probs))
        for p in probs:
            print("  - " + p)
        return 2
    print("✓ 源表校验通过（字段/枚举/权重/覆盖对齐）。")
    return 0


def cmd_sync(args):
    data = load(args.file)
    by_id = {s["id"]: s for s in data.get("sources") or []}
    added = 0
    if args.coverage and os.path.exists(args.coverage):
        for s in load(args.coverage).get("sources") or []:
            if s["id"] in by_id:
                by_id[s["id"]]["last_yield"] = int(s.get("found_last") or 0)
                continue
            by_id[s["id"]] = {
                "id": s["id"], "name": s.get("name", ""), "url": s.get("url", ""),
                "type": s.get("type", ""), "kinds": s.get("kinds") or [],
                "tier": "B", "access_method": "html", "endpoint": "", "parser": "",
                "cadence_days": int(s.get("cadence_days") or 7), "weight": 0.3,
                "expected_yield": "low", "last_yield": int(s.get("found_last") or 0),
                "enabled": True, "notes": s.get("note") or "",
            }
            added += 1
    data["sources"] = sorted(by_id.values(), key=lambda x: (-x["weight"], x["id"]))
    save(args.file, data)
    print("同步完成：新增 %d，更新 last_yield，现共 %d 源" % (added, len(data["sources"])))
    return 0


def cmd_top(args):
    data = load(args.file)
    srcs = [s for s in data.get("sources") or [] if s.get("enabled", True)]
    srcs.sort(key=lambda s: -float(s.get("weight") or 0))
    n = args.limit or 20
    print("| # | 权重 | tier | 采集 | 预期产出 | 间隔 | 源 | 名称 |")
    print("|---|---|---|---|---|---|---|---|")
    for i, s in enumerate(srcs[:n], 1):
        print("| %d | %.3f | %s | %s | %s | %dd | %s | %s |"
              % (i, s["weight"], s["tier"], s["access_method"], s["expected_yield"],
                 s["cadence_days"], s["id"], s["name"]))
    return 0


def cmd_matrix(args):
    data = load(args.file)
    srcs = data.get("sources") or []
    from collections import Counter
    tier = Counter(s["tier"] for s in srcs)
    acc = Counter(s["access_method"] for s in srcs)
    yld = Counter(s["expected_yield"] for s in srcs)
    print("总源 %d" % len(srcs))
    print("tier：%s" % dict(sorted(tier.items())))
    print("采集方式：%s" % dict(sorted(acc.items())))
    print("预期产出：%s" % dict(sorted(yld.items())))
    dead = [s["id"] for s in srcs if s["expected_yield"] == "dead"]
    if dead:
        print("dead 源（建议降频/停用）：%s" % "、".join(dead))
    return 0


def cmd_explain(args):
    data = load(args.file)
    for s in data.get("sources") or []:
        if s["id"] == args.explain:
            print("id=%s ｜ %s" % (s["id"], s["name"]))
            print("tier=%s × 预期产出=%s × 采集=%s × 间隔=%dd → weight=%.3f"
                  % (s["tier"], s["expected_yield"], s["access_method"],
                     s["cadence_days"], s["weight"]))
            print("权重公式：tier(1/.8/.6/.4) × yield(1/.7/.4/.1) × access(1/.9/.85/.6/.4) × cadence 系数")
            print("notes: %s" % (s.get("notes") or ""))
            return 0
    print("未找到 id=%s" % args.explain)
    return 1


def main():
    p = argparse.ArgumentParser(description="contest-scout 源表 v2 工具")
    p.add_argument("file", nargs="?", default=os.path.join("data", "sources.json"))
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--validate", action="store_true")
    g.add_argument("--sync", action="store_true")
    g.add_argument("--top", action="store_true")
    g.add_argument("--matrix", action="store_true")
    g.add_argument("--explain", metavar="ID")
    p.add_argument("--coverage", default=os.path.join("data", "coverage.json"))
    p.add_argument("--limit", type=int, default=20)
    args = p.parse_args()
    if not os.path.exists(args.file):
        print("[错误] 源表不存在：%s（先运行生成/同步）" % args.file, file=sys.stderr)
        return 1
    if args.validate:
        return cmd_validate(args)
    if args.sync:
        return cmd_sync(args)
    if args.top:
        return cmd_top(args)
    if args.matrix:
        return cmd_matrix(args)
    return cmd_explain(args)


if __name__ == "__main__":
    sys.exit(main())
