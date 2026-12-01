#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成当日 KPI 一页（数据/覆盖/质量/EV/URL/反馈占位）。"""

import io
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import schema  # noqa: E402


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else "2026-12-01"
    items = json.load(io.open(os.path.join(ROOT, "data", "contests.json"), encoding="utf-8"))["items"]
    sources = json.load(io.open(os.path.join(ROOT, "data", "sources.json"), encoding="utf-8"))["sources"]
    comp = sum((12 - len(schema.missing_fields(x))) / 12 for x in items)
    sa = [x for x in items if x.get("grade") in ("S", "A")]

    def home(u):
        return str(u or "").startswith("http") and str(u).rstrip("/").count("/") <= 2

    lines = ["# KPI · %s" % date, "",
             "| 指标 | 数值 |", "|---|---|",
             "| 正式台账 | %d |" % len(items),
             "| 档位 | %s |" % dict(Counter(x.get("grade") for x in items)),
             "| 整体完整度 | %.1f%% |" % (comp / len(items) * 100),
             "| S/A 完整度 | %.1f%%（%d 条） |" % (
                 sum((12 - len(schema.missing_fields(x))) / 12 for x in sa) / max(len(sa), 1) * 100, len(sa)),
             "| EV 可算 | %d / %d |" % (sum(1 for x in items if x.get("ev") is not None), len(items)),
             "| 无 URL | %d |" % sum(1 for x in items if not str(x.get("url") or "").startswith("http")),
             "| 首页/列表 URL | %d |" % sum(1 for x in items if home(x.get("url"))),
             "| C 级带金额 | %d |" % sum(1 for x in items if x.get("evidence") == "C" and x.get("cash_max")),
             "| 源配置 | %d |" % len(sources),
             "| 反馈（待填） | — |", "",
             "> 反馈：记录本周收到的 Issues/私信/使用反馈条数，人工填。"]
    out = os.path.join(ROOT, "outputs", "kpi-%s.md" % date)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    io.open(out, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
    print("written", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
