#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S4.0 数据清理：URL 详情化 + 从 S3 staging 回填缺失字段。"""

import io
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import schema  # noqa: E402

LEDGER = os.path.join(ROOT, "data", "contests.json")
AUD = os.path.join(ROOT, "data", "staging", "s3-audited.json")
ENR = os.path.join(ROOT, "data", "staging", "s3-enriched.json")
OUT = os.path.join(ROOT, "data", "staging", "s4-clean.json")
REPORT = os.path.join(ROOT, "outputs", "s40-clean-report.md")
BACKUP = os.path.join(ROOT, "data", "contests.bak-20261130-s40.json")


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"[（(].*?[）)]", "", s)
    s = re.sub(r"[\s\-_·—:：,，.。!！?？'\"“”‘’/\\|]+", "", s)
    return s


def is_home(u):
    s = str(u or "")
    return s.startswith("http") and s.rstrip("/").count("/") <= 2


def main():
    shutil.copyfile(LEDGER, BACKUP)
    led = json.load(io.open(LEDGER, encoding="utf-8"))
    items = led["items"]
    pool = {}
    for path in (AUD, ENR):
        if os.path.exists(path):
            for it in json.load(io.open(path, encoding="utf-8")).get("items") or []:
                pool.setdefault(norm(it.get("name")), it)
    url_fixed = url_missing = 0
    fill = 0
    for it in items:
        src = pool.get(norm(it.get("name"))) or {}
        # 1) URL 详情化
        u = str(it.get("url") or "")
        if not u.startswith("http") or is_home(u):
            cand = None
            for x in (src.get("url"), src.get("source_url"), it.get("source_url")):
                if x and str(x).startswith("http") and not is_home(x):
                    cand = x
                    break
            if not cand:
                for f in it.get("facts") or []:
                    if isinstance(f, dict) and str(f.get("value", "")).startswith("http") \
                            and not is_home(f.get("value")):
                        cand = f["value"]
                        break
            if cand:
                it["url"] = cand
                url_fixed += 1
            else:
                it["url_status"] = "待补"
                url_missing += 1
        # 2) 字段回填（只补缺失）
        changed = False
        for k in ("deadline_submission", "deadline_registration", "payout", "hours",
                  "eligibility", "cash_structure", "currency", "cash_structure_text"):
            v = it.get(k)
            if v in (None, "", "未核实", "未知", "待核") and src.get(k) not in (None, "", "未核实"):
                it[k] = src[k]
                changed = True
        if changed:
            fill += 1
    json.dump(led, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    sa = [x for x in items if x.get("grade") in ("S", "A")]
    sat = sum((12 - len(schema.missing_fields(x))) / 12 for x in sa)
    bad = sum(1 for x in items if not str(x.get("url") or "").startswith("http"))
    home = sum(1 for x in items if is_home(x.get("url")))
    text = """# S4.0 数据清理报告

- 台账：%d 条
- URL 替换为详情页：%d ｜ 仍无详情 URL：%d ｜ 无 URL：%d ｜ 首页 URL：%d
- 字段回填：%d 条
- S/A 完整度：**%.1f%%**（%d 条）
""" % (len(items), url_fixed, url_missing, bad, home, fill,
       sat / max(len(sa), 1) * 100, len(sa))
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
