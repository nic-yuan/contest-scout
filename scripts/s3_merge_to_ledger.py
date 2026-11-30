#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S3.6 合并：把 S3 清洗后的在窗/常设条目导入正式台账（带备份/回滚）。"""

import io
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "data", "staging", "s3-audited.json")
LEDGER = os.path.join(ROOT, "data", "contests.json")
BACKUP = os.path.join(ROOT, "data", "contests.bak-20261130-s3.json")
TMP = os.path.join(ROOT, "data", "staging", "_s3_merge_input.json")
REPORT = os.path.join(ROOT, "outputs", "s36-merge-report.md")
ISSUES = os.path.join(ROOT, "outputs", "s3-issues.md")


def log_issue(text):
    with io.open(ISSUES, "a", encoding="utf-8", newline="\n") as f:
        f.write("- [S3.6] " + text + "\n")


def main():
    led = json.load(io.open(SRC, encoding="utf-8"))
    items = led["items"]
    selected = []
    for it in items:
        if it.get("status") in ("closed", "excluded"):
            continue
        if it.get("perennial"):
            selected.append(it); continue
        dates = [it.get("deadline_submission"), it.get("deadline_registration")]
        if any(str(x)[:10] >= "2026-11-30" for x in dates if x):
            selected.append(it)
        elif it.get("grade") in ("S", "A"):
            selected.append(it)
    # 规整 facts/gates，避免字符串条目导致导入器崩溃
    for it in selected:
        fs = []
        for f in it.get("facts") or []:
            if isinstance(f, dict):
                fs.append(f)
            elif f:
                fs.append({"field": "note", "value": str(f)[:200],
                           "tier": it.get("evidence") or "C", "source": "s3", "checked_at": "2026-11-30"})
        it["facts"] = fs
        it["gates"] = [g for g in it.get("gates") or [] if isinstance(g, dict)]
    shutil.copyfile(LEDGER, BACKUP)
    payload = {"group": "s3-merge", "swept_at": "2026-11-30", "items": selected,
               "sources_checked": [{"name": "S3 清洗合并", "url": "", "status": "scanned",
                                    "found": len(selected), "checked_at": "2026-11-30"}],
               "rejected": []}
    json.dump(payload, io.open(TMP, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "bank.py"), LEDGER,
                        "--import-findings", TMP],
                       capture_output=True, text=True, encoding="utf-8")
    out = (r.stdout or "") + (r.stderr or "")
    print(out[-800:])
    if r.returncode != 0:
        shutil.copyfile(BACKUP, LEDGER)
        log_issue("合并失败，已回滚：%s" % out[-300:])
        print("合并失败，已回滚")
        return 2
    after = json.load(io.open(LEDGER, encoding="utf-8"))
    added = len(after["items"]) - len(json.load(io.open(BACKUP, encoding="utf-8"))["items"])
    text = """# S3.6 合并报告

- 选中条目：%d（在窗/常设/S/A）
- 导入：新增 %d 条；正式台账 %d 条
- 备份：`data/contests.bak-20261130-s3.json`
- 输出：%s
""" % (len(selected), added, len(after["items"]), out.strip().splitlines()[-1] if out.strip() else "")
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    if added == 0:
        log_issue("合并新增 0 条（可能全部被去重/字段不合法），需检查")
    return 0


if __name__ == "__main__":
    sys.exit(main())
