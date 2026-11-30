#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S4.4 写回：把评分/结构/EV 写入正式台账（按名称匹配，带备份）。"""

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
import s4_score  # noqa: E402
SRC = os.path.join(ROOT, "data", "staging", "s4-scored.json")
LEDGER = os.path.join(ROOT, "data", "contests.json")
BACKUP = os.path.join(ROOT, "data", "contests.bak-20261130-s44.json")
REPORT = os.path.join(ROOT, "outputs", "s44-apply-report.md")


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"[（(].*?[）)]", "", s)
    s = re.sub(r"[\s\-_·—:：,，.。!！?？'\"“”‘’/\\|]+", "", s)
    return s


def main():
    scored = json.load(io.open(SRC, encoding="utf-8"))["items"]
    led = json.load(io.open(LEDGER, encoding="utf-8"))
    idx = {}
    for it in led["items"]:
        idx.setdefault(norm(it.get("name")), it)
    matched = 0
    for s in scored:
        t = idx.get(norm(s.get("name")))
        if not t:
            continue
        for k in ("cash_structure", "cash_max", "ev", "ev_model", "ev_basis"):
            t[k] = s.get(k)
        # 截止/工时等缺失时从 S3 结果补，再用台账自身数据重算评分
        for k in ("deadline_submission", "deadline_registration", "payout", "hours"):
            if t.get(k) in (None, "", "未核实", "未知", "待核") and s.get(k) not in (None, "", "未核实"):
                t[k] = s[k]
        s4_score.score(t)
        matched += 1
    shutil.copyfile(LEDGER, BACKUP)
    json.dump(led, io.open(LEDGER, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    text = "# S4.4 写回报告\n\n- 匹配并写入：%d 条 ｜ 台账 %d 条\n- 备份：`data/contests.bak-20261130-s44.json`\n" % (matched, len(led["items"]))
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
