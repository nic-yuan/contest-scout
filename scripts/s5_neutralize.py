#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S5.0 中性库恢复：把个人红线状态还原为中性状态，红线交给 profile。"""

import io
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LEDGER = os.path.join(ROOT, "data", "contests.json")
BACKUP = os.path.join(ROOT, "data", "contests.bak-20261130-s50.json")
PRECLOSE = os.path.join(ROOT, "data", "contests.bak-20261130-close.json")
REPORT = os.path.join(ROOT, "outputs", "s50-neutralize-report.md")


def key(it):
    return (it.get("id"), it.get("name"))


def main():
    led = json.load(io.open(LEDGER, encoding="utf-8"))
    old = {}
    if os.path.exists(PRECLOSE):
        for x in json.load(io.open(PRECLOSE, encoding="utf-8"))["items"]:
            old[key(x)] = x
    restored = 0
    for it in led["items"]:
        hard = [g for g in it.get("gates") or []
                if isinstance(g, dict) and g.get("severity") == "hard"]
        if not hard:
            continue
        if it.get("status") == "excluded":
            prev = old.get(key(it))
            it["status"] = (prev or {}).get("status") or "discovered"
            it["gate_flags"] = sorted({str(g.get("gate")) for g in hard})
            it["notes"] = (it.get("notes") or "").replace("硬门槛（", "硬门槛标签（", 1)
            restored += 1
    shutil.copyfile(LEDGER, BACKUP)
    json.dump(led, io.open(LEDGER, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    from collections import Counter
    text = "# S5.0 中性库恢复\n\n- 恢复硬门槛条目状态：%d 条\n- 状态分布：%s\n- 备份：`data/contests.bak-20261130-s50.json`\n" % (
        restored, dict(Counter(x.get("status") for x in led["items"])))
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
