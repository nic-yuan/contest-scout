#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S2 P0 修复：状态标准化/source_id、C 级金额归零、实体归并 v1、deferred 分类、回写 yield。"""

import glob
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE2 = os.path.dirname(os.path.abspath(__file__))
if HERE2 not in sys.path:
    sys.path.insert(0, HERE2)
import schema  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "data", "raw", "2026-11-30")
DATE = "2026-11-30"
STAGING = os.path.join(ROOT, "data", "staging", "s2-ledger.json")
SOURCES = os.path.join(ROOT, "data", "sources.json")
OUT_STATUS = os.path.join(RAW, "_status.json")
OUT_DEFER = os.path.join(RAW, "_deferred.json")
OUT_FIXED = os.path.join(ROOT, "data", "staging", "s2-fixed.json")
OUT_DEDUP = os.path.join(ROOT, "data", "staging", "s2-deduped.json")
REPORT = os.path.join(ROOT, "outputs", "s2-fix-report.md")

STATUS_MAP = {
    "scanned": "searched_found", "checked": "searched_found", "checked_found": "searched_found",
    "open_found": "searched_found", "checked_no_contest": "searched_empty",
    "checked_closed": "searched_empty", "checked_no_cash_contest": "searched_empty",
    "no_active": "searched_empty", "no_cash": "searched_empty",
    "partial": "partial", "blocked": "blocked", "manual": "manual", "js_only": "manual",
}
RANK = {"A": 3, "B": 2, "C": 1}
PREC = {"searched_found": 6, "searched_empty": 5, "partial": 4, "blocked": 3,
        "manual": 2, "deferred_season": 1, "deferred_no_cash": 1, "deferred_js": 1,
        "deferred_login": 1, "deferred_not_scanned": 0}


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"[（(].*?[）)]", "", s)
    s = re.sub(r"[\s\-_·—:：,，.。!！?？'\"“”‘’/\\|]+", "", s)
    return s


def host(u):
    s = re.sub(r"^https?://", "", str(u or "")).split("/")[0].lower().replace("www.", "")
    return s


def bucket(sc):
    raw = str(sc.get("status") or "")
    note = str(sc.get("note") or "")
    if raw in STATUS_MAP:
        return STATUS_MAP[raw]
    if raw.startswith("deferred") or "deferred" in note.lower():
        r = (raw + " " + note).lower()
        if any(k in r for k in ("已结束", "结束", "截止", "过期", "closed", "ended")):
            return "deferred_season"
        if any(k in r for k in ("无现金", "非现金", "no_cash", "not cash")):
            return "deferred_no_cash"
        if any(k in r for k in ("登录", "公众号", "订阅", "微信", "manual")):
            return "deferred_login"
        if any(k in r for k in ("js", "渲染", "壳", "客户端", "spa")):
            return "deferred_js"
        return "deferred_not_scanned"
    if raw.startswith("打开") or raw in ("searched",):
        return "searched_found"
    if "打不开" in raw or "typeerror" in str(sc).lower() or "fetch failed" in str(sc).lower():
        return "blocked"
    if "无" in raw and ("赛事" in raw or "现金" in raw):
        return "searched_empty"
    return "deferred_not_scanned"


def fix_status():
    reg = json.load(io.open(SOURCES, encoding="utf-8"))["sources"]
    by_host = {}
    by_name = {}
    for s in reg:
        if s.get("url"):
            by_host[host(s["url"])] = s["id"]
        by_name[norm(s.get("name"))] = s["id"]
    records, agg, defer = [], {}, {"watchlist_2027": [], "no_cash": [], "js_login": [],
                                    "not_scanned": [], "blocked": []}
    sc_total = 0
    for f in sorted(glob.glob(os.path.join(RAW, "*.json"))):
        base = os.path.basename(f)
        if base.startswith("_"):
            continue
        d = json.load(io.open(f, encoding="utf-8"))
        for sc in d.get("sources_checked") or []:
            sc_total += 1
            st = bucket(sc)
            sid = by_host.get(host(sc.get("url"))) or by_name.get(norm(sc.get("name")))
            rec = {"source_id": sid, "name": sc.get("name"), "url": sc.get("url"),
                   "status": st, "found": sc.get("found"), "note": sc.get("note", ""),
                   "file": base}
            records.append(rec)
            if sid:
                old = agg.get(sid)
                if old is None or PREC.get(st, 0) > PREC.get(old["status"], 0):
                    agg[sid] = {"source_id": sid, "status": st,
                                "found": sc.get("found"), "file": base}
            # deferred 分类
            if st == "deferred_season":
                defer["watchlist_2027"].append(sid or sc.get("name"))
            elif st == "deferred_no_cash":
                defer["no_cash"].append(sid or sc.get("name"))
            elif st in ("deferred_js", "deferred_login"):
                defer["js_login"].append(sid or sc.get("name"))
            elif st == "deferred_not_scanned":
                defer["not_scanned"].append(sid or sc.get("name"))
            elif st == "blocked":
                defer["blocked"].append(sid or sc.get("name"))
    # 给没有任何状态记录的源补一条 not_scanned，保证 294/294 有状态
    all_ids = {s["id"] for s in reg}
    missing = sorted(all_ids - set(agg))
    for sid in missing:
        agg[sid] = {"source_id": sid, "status": "deferred_not_scanned",
                    "found": 0, "file": "_synthetic"}
        defer["not_scanned"].append(sid)
    data = {"date": DATE, "records_total": sc_total,
            "unique_sources": len(agg), "missing_added": len(missing), "records": records}
    json.dump(data, io.open(OUT_STATUS, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(defer, io.open(OUT_DEFER, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    searched = sum(1 for r in agg.values() if r["status"] in ("searched_found", "searched_empty"))
    # 回写 yield
    reg_data = json.load(io.open(SOURCES, encoding="utf-8"))
    for s in reg_data["sources"]:
        if s["id"] in agg:
            s["last_yield"] = int(agg[s["id"]].get("found") or 0)
    json.dump(reg_data, io.open(SOURCES, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return {"records": sc_total, "matched": len(agg), "searched": searched,
            "ratio": searched * 100.0 / max(sc_total, 1), "defer": {k: len(v) for k, v in defer.items()}}


def fix_cash():
    led = json.load(io.open(STAGING, encoding="utf-8"))
    changed = 0
    total = 0
    for it in led["items"]:
        if it.get("evidence") == "C" and it.get("cash_max"):
            amount = it["cash_max"]
            total += amount
            changed += 1
            it["notes"] = ("C 级金额未核（原 %s %s，已从票面移除）：" %
                           (amount, it.get("currency"))) + (it.get("notes") or "")
            it["cash_max"] = None
            it["ev"] = None
            it["ev_model"] = "missing"
            it["grade"] = "N"
    # 金额 sanity + 币种换算后重算档位
    insane = 0
    for it in led["items"]:
        cash = it.get("cash_max")
        if cash is None:
            continue
        if float(cash) > 100_000_000:  # 超过 1 亿：极可能解析错误
            it["notes"] = ("⚠️ 金额疑似解析错误（%s %s，>1亿），已置空待核：" %
                          (cash, it.get("currency"))) + (it.get("notes") or "")
            it["cash_max"] = None
            it["grade"] = "N"
            it["ev"] = None
            it["ev_model"] = "missing"
            insane += 1
        else:
            it["grade"] = schema.grade_for_cash(cash, it.get("currency") or "CNY")
    json.dump(led, io.open(OUT_FIXED, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return {"changed": changed, "amount": total, "items": len(led["items"]), "insane": insane}


def dedupe():
    led = json.load(io.open(OUT_FIXED, encoding="utf-8"))
    groups = defaultdict(list)
    for it in led["items"]:
        groups[norm(it.get("name"))].append(it)
    out, merged, dup_groups = [], 0, 0
    for key, arr in groups.items():
        if len(arr) == 1:
            out.append(arr[0])
            continue
        dup_groups += 1
        arr.sort(key=lambda x: (-RANK.get(x.get("evidence"), 0),
                                -len(json.dumps(x, ensure_ascii=False)), x.get("id") or 0))
        keep = arr[0]
        facts = {json.dumps(f, ensure_ascii=False) for f in keep.get("facts") or []}
        for other in arr[1:]:
            merged += 1
            for f in other.get("facts") or []:
                k = json.dumps(f, ensure_ascii=False)
                if k not in facts:
                    keep.setdefault("facts", []).append(f)
                    facts.add(k)
            if not keep.get("cash_max") and other.get("cash_max"):
                keep["cash_max"] = other["cash_max"]
                keep["currency"] = other.get("currency")
            keep["notes"] = (keep.get("notes") or "") + "｜合并重复：" + (other.get("name") or "")
        out.append(keep)
    led["items"] = out
    json.dump(led, io.open(OUT_DEDUP, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return {"before": sum(len(v) for v in groups.values()), "after": len(out),
            "groups": dup_groups, "removed": merged}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2026-11-30")
    a = ap.parse_args()
    global RAW, OUT_STATUS, OUT_DEFER, REPORT, DATE
    RAW = os.path.join(ROOT, "data", "raw", a.date)
    OUT_STATUS = os.path.join(RAW, "_status.json")
    OUT_DEFER = os.path.join(RAW, "_deferred.json")
    REPORT = os.path.join(ROOT, "outputs", "s2-fix-report-%s.md" % a.date)
    DATE = a.date
    st = fix_status()
    cash = fix_cash()
    dd = dedupe()
    lines = ["# S2 P0 修复报告", "",
             "## 1. 状态标准化 + source_id", "",
             "- 状态记录：%d ｜ 匹配到 source_id 的源：%d ｜ 实际检索源：%d（%.0f%%）"
             % (st["records"], st["matched"], st["searched"], st["ratio"]),
             "- deferred 分类：%s" % st["defer"], "",
             "## 2. C 级金额", "",
             "- 修正 %d 条，移除未核金额合计 %s" % (cash["changed"], round(cash["amount"], 0)), "",
             "## 3. 实体归并", "",
             "- 合并前 %d → 合并后 %d（重复组 %d，移除 %d）"
             % (dd["before"], dd["after"], dd["groups"], dd["removed"]), "",
             "产出：`data/staging/s2-fixed.json`（C 级归零）、`data/staging/s2-deduped.json`（去重）、"
             "`data/raw/%s/_status.json`" % DATE + "、`_deferred.json`"]
    text = "\n".join(lines) + "\n"
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
