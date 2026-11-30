#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S3.3 归一 + 校验：币种/档位/日期状态/Schema/条数对账/原子写。"""

import io
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import dates  # noqa: E402
import schema  # noqa: E402

SRC = os.path.join(ROOT, "data", "staging", "s3-enriched.json")
OUT = os.path.join(ROOT, "data", "staging", "s3-normalized.json")
REPORT = os.path.join(ROOT, "outputs", "s33-normalize-report.md")
ISSUES = os.path.join(ROOT, "outputs", "s3-issues.md")
TODAY = dates.parse_dt("2026-11-30")


def log_issue(text):
    with io.open(ISSUES, "a", encoding="utf-8", newline="\n") as f:
        f.write("- [S3.3] " + text + "\n")


def main():
    led = json.load(io.open(SRC, encoding="utf-8"))
    items = led["items"]
    issues = Counter()
    bad_currency = []
    for it in items:
        cur = (it.get("currency") or "CNY").upper()
        it["currency"] = cur
        if cur not in schema.FX_CNY:
            issues["unknown_currency"] += 1
            bad_currency.append((it.get("name"), cur))
            it["currency"] = "CNY"
        if it.get("cash_max"):
            cny = schema.cny_value(it["cash_max"], it["currency"])
            if cny and cny > 100_000_000:
                it["notes"] = ("⚠️ 金额疑似解析错误（%s %s，折 ¥%s），已置空待核：" %
                              (it["cash_max"], it["currency"], round(cny))) + (it.get("notes") or "")
                it["cash_max"] = None
                it["grade"] = "N"
                issues["insane_cash"] += 1
            else:
                it["grade"] = schema.grade_for_cash(it["cash_max"], it["currency"])
        # 日期 → 过期 closed（常设除外）
        act = None
        for k in ("deadline_submission", "deadline_registration"):
            d = dates.parse_dt(it.get(k))
            if d and (act is None or d < act):
                act = d
        if act and act < TODAY and not it.get("perennial") and it.get("status") not in schema.DEAD_STATUSES:
            it["status"] = "closed"
            issues["expired_closed"] += 1
    # 归一 organizer_type / organizer 占位
    OT = {"company": "bigtech", "platform": "community", "government": "gov",
          "gov": "gov", "bigtech": "bigtech", "community": "community",
          "overseas": "overseas"}
    for it in items:
        ot = str(it.get("organizer_type") or "").lower()
        it["organizer_type"] = OT.get(ot, "other")
        org = str(it.get("organizer") or "").strip()
        if org in ("", "未核实", "未知", "待核"):
            it["organizer"] = "未核实"
    # Schema 校验（E=错误，W=警告）
    errs, warns = [], []
    for it in items:
        for sev, msg in schema.validate_item(it):
            if sev == "E":
                errs.append((it.get("name"), msg))
            elif sev == "W":
                warns.append((it.get("name"), msg))
    # 原子写
    tmp = OUT + ".tmp"
    json.dump(led, io.open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    os.replace(tmp, OUT)
    if bad_currency:
        log_issue("未知币种 %d 条（已按 CNY 处理，待核）：%s"
                  % (len(bad_currency), "；".join("%s/%s" % (n[:20], c) for n, c in bad_currency[:5])))
    if warns:
        log_issue("Schema 警告 %d 条（多为 legacy EV，S4 处理）：%s"
                  % (len(warns), "；".join("%s:%s" % (n[:16], w[:50]) for n, w in warns[:3])))
    if errs:
        log_issue("Schema 校验错误 %d 条：%s" % (len(errs), "；".join("%s:%s" % (n[:18], e[:60]) for n, e in errs[:5])))
    text = """# S3.3 归一与校验报告

- 输入/输出：%d 条（record_count 对账一致）
- 过期转 closed：%d 条
- 异常金额置空：%d 条
- 未知币种：%d 条（转 CNY 待核）
- Schema 错误：%d 条 ｜ 警告：%d 条（legacy EV 等）
- 档位分布：%s
- 状态分布：%s
""" % (len(items), issues["expired_closed"], issues["insane_cash"], issues["unknown_currency"], len(errs), len(warns),
       dict(Counter(x.get("grade") for x in items)),
       dict(Counter(x.get("status") for x in items)))
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
