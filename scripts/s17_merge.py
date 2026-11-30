#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S1.7 补源合并器：把 gov/extra/learn 三组 JSON 合并进 sources.json + coverage.json。

用法：
  python scripts/s17_merge.py --gov C:/Work/s17/gov.json --extra C:/Work/s17/extra.json --learn C:/Work/s17/learn-a.json --learn C:/Work/s17/learn-b.json
  python scripts/s17_merge.py ... --dry-run
  python scripts/s17_merge.py ... --accept          # 合并后跑验收
"""

import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

COV = os.path.join(ROOT, "data", "coverage.json")
REG = os.path.join(ROOT, "data", "sources.json")

TIER_BASE = {"S": 1.0, "A": 0.8, "B": 0.6, "C": 0.4}
YIELD_F = {"high": 1.0, "mid": 0.7, "low": 0.4, "dead": 0.1}
ACCESS_F = {"api": 1.0, "rss": 0.9, "html": 0.85, "search": 0.6, "manual": 0.4}


def weight(tier, yld, access, cadence):
    cf = 1.0 if cadence <= 3 else (0.95 if cadence <= 7 else (0.9 if cadence <= 14 else 0.85))
    return round(TIER_BASE.get(tier, 0.6) * YIELD_F.get(yld, 0.4)
                 * ACCESS_F.get(access, 0.6) * cf, 3)


def norm_url(u):
    if not u:
        return ""
    s = re.sub(r"^https?://", "", str(u).strip().lower())
    s = s.split("#")[0].split("?")[0]
    s = s.replace("www.", "")
    return s.rstrip("/")


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return s or "src"


def from_gov(path):
    data = json.load(io.open(path, encoding="utf-8"))
    out = []
    for s in data.get("sources") or []:
        out.append({
            "id": s.get("id") or slug(s.get("name")),
            "name": s.get("name"), "url": s.get("url"),
            "type": "gov", "kinds": ["race", "grant"], "tier": "A",
            "access_method": "html", "expected_yield": "low", "cadence_days": 14,
            "region": s.get("region"), "note": s.get("note") or s.get("access_note") or "",
        })
    return out


def from_extra(path):
    data = json.load(io.open(path, encoding="utf-8"))
    out = []
    for s in data.get("sources") or []:
        if not s.get("url") or not s.get("verified", True):
            continue
        cat = s.get("category") or "community"
        typ = {"bigtech": "bigtech", "overseas": "overseas"}.get(cat, "community")
        out.append({
            "id": s.get("id") or slug(s.get("name")),
            "name": s.get("name"), "url": s.get("url"), "type": typ,
            "kinds": s.get("kinds") or ["race"],
            "tier": s.get("tier") or "A",
            "access_method": s.get("access_method") or "html",
            "expected_yield": s.get("expected_yield") or "mid",
            "cadence_days": 7, "note": s.get("note") or "",
        })
    return out


def from_learn(path):
    data = json.load(io.open(path, encoding="utf-8"))
    out = []
    for proj in data.get("projects") or []:
        for s in proj.get("sources") or []:
            method = s.get("method") or "manual"
            if method == "unverified" or "unverified" in str(s.get("note") or "").lower():
                continue
            if not str(s.get("url") or "").startswith("http"):
                continue
            if method not in ("api", "html", "search", "manual", "rss"):
                method = "manual"
            out.append({
                "id": slug("learn-" + (s.get("name") or s.get("url"))),
                "name": s.get("name"), "url": s.get("url"),
                "type": "community", "kinds": ["race"], "tier": "B",
                "access_method": method, "expected_yield": "mid",
                "cadence_days": 14,
                "note": "学自 %s：%s" % (proj.get("repo"), s.get("note") or ""),
            })
    return out


def merge(records, cov, reg, dry=False):
    existing_ids = {s["id"] for s in cov["sources"]} | {s["id"] for s in reg["sources"]}
    existing_urls = {norm_url(s.get("url")) for s in cov["sources"]}
    existing_urls |= {norm_url(s.get("url")) for s in reg["sources"]}
    added, skipped = [], []
    for r in records:
        if not r.get("url"):
            skipped.append((r.get("name"), "无 url")); continue
        if r["id"] in existing_ids:
            skipped.append((r.get("name"), "id 重复")); continue
        nu = norm_url(r["url"])
        if nu and nu in existing_urls:
            skipped.append((r.get("name"), "URL 已存在")); continue
        existing_ids.add(r["id"]); existing_urls.add(nu)
        w = weight(r["tier"], r["expected_yield"], r["access_method"], r["cadence_days"])
        cov["sources"].append({
            "id": r["id"], "name": r["name"], "kinds": r["kinds"],
            "type": r["type"], "url": r["url"],
            "cadence_days": r["cadence_days"], "last_checked": None,
            "found_last": 0, "note": r.get("note") or "",
        })
        reg["sources"].append({
            "id": r["id"], "name": r["name"], "url": r["url"], "type": r["type"],
            "kinds": r["kinds"], "tier": r["tier"], "access_method": r["access_method"],
            "endpoint": "", "parser": "", "cadence_days": r["cadence_days"],
            "weight": w, "expected_yield": r["expected_yield"], "last_yield": 0,
            "enabled": True, "notes": r.get("note") or "",
        })
        added.append(r["id"])
    if not dry:
        cov["updated_at"] = "2026-11-30"
        reg["sources"].sort(key=lambda x: (-float(x.get("weight") or 0), x["id"]))
        json.dump(cov, io.open(COV, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        json.dump(reg, io.open(REG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return added, skipped


def accept(gov_path, learn_paths):
    cov = json.load(io.open(COV, encoding="utf-8"))
    reg = json.load(io.open(REG, encoding="utf-8"))
    srcs = cov["sources"]
    print("\n=== S1.7 验收 ===")
    print("覆盖源：%d ｜ 源配置：%d" % (len(srcs), len(reg["sources"])))
    # 省份覆盖
    prov = set()
    for s in srcs:
        if str(s.get("id", "")).startswith("gov-"):
            region = (s.get("note") or "")[:0]
    if gov_path and os.path.exists(gov_path):
        g = json.load(io.open(gov_path, encoding="utf-8"))
        for s in g.get("sources") or []:
            if s.get("region"):
                prov.add(s["region"])
        print("省份/地区覆盖：%d 个（%s）" % (len(prov), "、".join(sorted(prov)[:8]) + "…"))
    # 学习源覆盖率
    learn_domains, covered = set(), 0
    our_domains = {norm_url(s.get("url")).split("/")[0] for s in srcs}
    for p in learn_paths:
        if not p or not os.path.exists(p):
            continue
        d = json.load(io.open(p, encoding="utf-8"))
        for proj in d.get("projects") or []:
            for s in proj.get("sources") or []:
                host = norm_url(s.get("url")).split("/")[0]
                if host:
                    learn_domains.add(host)
    covered = sum(1 for h in learn_domains if h in our_domains)
    if learn_domains:
        print("学习源域名覆盖：%d/%d（%.0f%%）"
              % (covered, len(learn_domains), covered * 100.0 / len(learn_domains)))
    print("目标：源 ≥250；省份 31；学习源覆盖 ≥90%")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--gov")
    p.add_argument("--extra", action="append", default=[])
    p.add_argument("--learn", action="append", default=[])
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--accept", action="store_true")
    args = p.parse_args()
    cov = json.load(io.open(COV, encoding="utf-8"))
    reg = json.load(io.open(REG, encoding="utf-8"))
    records = []
    if args.gov and os.path.exists(args.gov):
        records += from_gov(args.gov)
    for path in args.extra:
        if os.path.exists(path):
            records += from_extra(path)
    for path in args.learn:
        if os.path.exists(path):
            records += from_learn(path)
    print("待合并记录：%d" % len(records))
    added, skipped = merge(records, cov, reg, dry=args.dry_run)
    print("新增 %d ｜ 跳过 %d" % (len(added), len(skipped)))
    from collections import Counter
    for reason, n in Counter(x[1] for x in skipped).most_common():
        print("  跳过原因 %-8s %d" % (reason, n))
    if args.accept and not args.dry_run:
        accept(args.gov, args.learn)
    return 0


if __name__ == "__main__":
    sys.exit(main())
