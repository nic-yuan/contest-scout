#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「大厂低门槛现金赛」每周人工扫描计划。"""

import argparse
import io
import json
import os
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PB = os.path.join(ROOT, "data", "source-playbook.json")
SRC = os.path.join(ROOT, "data", "sources.json")
COV = os.path.join(ROOT, "data", "coverage.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    pb = json.load(io.open(PB, encoding="utf-8"))
    reg = {x["id"]: x for x in json.load(io.open(SRC, encoding="utf-8"))["sources"]}
    cov = {x["id"]: x for x in json.load(io.open(COV, encoding="utf-8"))["sources"]}
    lines = ["# 大厂低门槛现金赛 · 扫描计划 %s" % a.date, "",
             "> 这些源多为人工页，`collect.py` 没有 adapter；按此计划逐源扫。", ""]
    for fam in pb.get("families", []):
        lines.append("## %s" % fam.get("label", fam["id"]))
        lines.append("")
        lines.append("| 源 | 入口 | 最近核实 | 上次产出 | 方式 |")
        lines.append("|---|---|---|---|---|")
        for sid in fam.get("sources", []):
            s = reg.get(sid) or {}
            c = cov.get(sid) or {}
            lines.append("| %s | %s | %s | %s | %s |" % (
                s.get("name", sid), s.get("url", ""), c.get("last_checked", "—"),
                c.get("found_last", "—"), s.get("access_method", "manual")))
        lines += ["", "### 检索式", ""]
        for q in fam.get("queries", []):
            lines.append("- `%s`" % q)
        lines += ["", "负词：`%s`" % " ".join(fam.get("negative", [])), ""]
    text = "\n".join(lines) + "\n"
    out = a.out or os.path.join(ROOT, "outputs", "playbook-plan-%s.md" % a.date)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    io.open(out, "w", encoding="utf-8", newline="\n").write(text)
    print("written", out, "lines", len(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
