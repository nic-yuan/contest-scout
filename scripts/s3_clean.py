#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S3.1 实体归并 v2 + 币种/档位归一 + 字段完整度统计。

输入：data/staging/s2-deduped.json
输出：data/staging/s3-ledger.json、outputs/s3-report.md
"""

import difflib
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import schema  # noqa: E402

SRC = os.path.join(ROOT, "data", "staging", "s2-deduped.json")
OUT = os.path.join(ROOT, "data", "staging", "s3-ledger.json")
REPORT = os.path.join(ROOT, "outputs", "s3-report.md")


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"[（(].*?[）)]", "", s)
    s = re.sub(r"[\s\-_·—:：,，.。!！?？'\"“”‘’/\\|]+", "", s)
    s = re.sub(r"第[一二三四五六七八九十\d]+届", "", s)
    return s


def host(u):
    return re.sub(r"^https?://", "", str(u or "")).split("/")[0].lower().replace("www.", "")


def main():
    led = json.load(io.open(SRC, encoding="utf-8"))
    items = led["items"]
    # 1) 币种/档位归一 + 金额 sanity
    fixed = 0
    for it in items:
        cash = it.get("cash_max")
        if cash is not None and float(cash) > 100_000_000:
            it["notes"] = "⚠️ 金额疑似解析错误，已置空待核：" + (it.get("notes") or "")
            it["cash_max"] = None
            it["grade"] = "N"
            fixed += 1
        elif cash:
            g = schema.grade_for_cash(cash, it.get("currency") or "CNY")
            if g != it.get("grade"):
                it["grade"] = g
                fixed += 1

    # 2) URL 去重（同 host+path）
    by_url = {}
    merged = 0
    out = []
    for it in items:
        u = re.sub(r"[?#].*$", "", str(it.get("url") or "")).lower().rstrip("/")
        if u and u in by_url:
            keep = by_url[u]
            na, nb = norm(keep.get("name")), norm(it.get("name"))
            ratio = difflib.SequenceMatcher(None, na, nb).ratio() if na and nb else 0
            if ratio >= 0.85 or (na and nb and (na in nb or nb in na)):
                merged += 1
                keep["notes"] = (keep.get("notes") or "") + "｜合并同 URL：" + (it.get("name") or "")
                continue
        if u and u not in by_url:
            by_url[u] = it
        out.append(it)
    items = out
    # 3) 同 host + 名称相似/包含 → 合并
    by_host = defaultdict(list)
    for it in items:
        by_host[host(it.get("url"))].append(it)
    union_merge = 0
    for h, arr in by_host.items():
        if len(arr) < 2:
            continue
        for i in range(len(arr)):
            for j in range(i + 1, len(arr)):
                a, b = arr[i], arr[j]
                if a.get("_dead"):
                    continue
                na, nb = norm(a.get("name")), norm(b.get("name"))
                if not na or not nb:
                    continue
                ratio = difflib.SequenceMatcher(None, na, nb).ratio()
                contain = (na in nb or nb in na) and abs(len(na) - len(nb)) <= 8
                if ratio >= 0.92 or (contain and ratio >= 0.75):
                    keep, drop = (a, b) if len(json.dumps(a, ensure_ascii=False)) >= len(
                        json.dumps(b, ensure_ascii=False)) else (b, a)
                    keep["notes"] = (keep.get("notes") or "") + "｜合并近似：" + (drop.get("name") or "")
                    for f in drop.get("facts") or []:
                        if f not in (keep.get("facts") or []):
                            keep.setdefault("facts", []).append(f)
                    if not keep.get("cash_max") and drop.get("cash_max"):
                        keep["cash_max"] = drop["cash_max"]
                        keep["currency"] = drop.get("currency")
                    drop["_dead"] = True
                    union_merge += 1
    items = [x for x in items if not x.get("_dead")]
    led["items"] = items
    json.dump(led, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # 4) 统计
    ev = Counter(x.get("evidence") for x in items)
    grades = Counter(x.get("grade") for x in items)
    missing = Counter()
    for it in items:
        for f in schema.missing_fields(it):
            missing[f] += 1
    lines = ["# S3 报告 · 实体归并与归一（2026-11-30）", "",
             "- 输入 %d 条 → 输出 **%d 条**" % (len(led["items"]) + merged + union_merge, len(items)),
             "- 同 URL 合并 %d ｜ 同 host 近似合并 %d ｜ 档位/金额修正 %d" % (merged, union_merge, fixed),
             "- 证据：A %d / B %d / C %d" % (ev.get("A", 0), ev.get("B", 0), ev.get("C", 0)),
             "- 档位：%s" % dict(grades), "",
             "## 必填字段缺失 Top", ""]
    for f, n in missing.most_common(12):
        lines.append("- %s：%d 条" % (f, n))
    lines += ["", "## 下一步", "",
              "1. S3.2 字段补齐（现金结构、资格、门槛）",
              "2. S3.3 质量抽检 20 条",
              "3. S3.4 决定是否合并正式台账"]
    text = "\n".join(lines) + "\n"
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
