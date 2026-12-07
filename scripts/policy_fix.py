#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发布前数据策略门禁：C 级金额清零、同 URL/同规范化名去重。"""

import argparse
import io
import json
import re
import sys
from collections import defaultdict


def norm_name(s):
    s = str(s or "").lower()
    s = re.sub(r"[\s\-—_·:：,，.。()（）\[\]【】/\\|]+", "", s)
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--date", default=None)
    a = ap.parse_args()
    d = json.load(io.open(a.file, encoding="utf-8"))
    items = d.get("items") or []
    if a.date:
        d["date"] = a.date
    changed_cash = 0
    for it in items:
        if it.get("evidence") == "C" and it.get("cash_max") is not None:
            old = it.get("cash_max")
            it["cash_max"] = None
            it["cash_pool"] = None
            it["status"] = "pending"
            it.setdefault("corrections", []).append({
                "field": "cash_max", "old": old, "new": None,
                "basis": "发布门禁：C 级证据不得设置 cash_max；回官网核实后升级",
                "tier": "A", "date": d.get("date") or "",
            })
            changed_cash += 1
    groups = defaultdict(list)
    for it in items:
        key = norm_name(it.get("name"))
        if not key:
            key = "url:" + str(it.get("url") or it.get("id"))
        groups[key].append(it)
    removed = []
    out = []
    for key, arr in groups.items():
        if len(arr) <= 1:
            out.extend(arr)
            continue
        arr.sort(key=lambda x: (-{"A": 3, "B": 2, "C": 1, "D": 0}.get(x.get("evidence"), 0),
                               -len(json.dumps(x, ensure_ascii=False))))
        keep = arr[0]
        for other in arr[1:]:
            keep.setdefault("corrections", []).append({
                "field": "duplicate", "old": other.get("name"), "new": keep.get("name"),
                "basis": "发布门禁：同规范化名/同 URL 去重", "tier": "A",
                "date": d.get("date") or "",
            })
            removed.append(other.get("id"))
        out.append(keep)
    d["items"] = out
    json.dump(d, io.open(a.file, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("policy_fix: items %d -> %d; C cash cleared %d; duplicates removed %s" %
          (len(items), len(out), changed_cash, removed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
