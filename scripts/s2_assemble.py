#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S2 汇总：raw → staging 台账 → 雷达 → 质量报告。不碰正式台账。"""

import argparse
import glob
import io
import json
import os
import shutil
import subprocess
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default="2026-11-30")
    p.add_argument("--raw", default=None)
    p.add_argument("--ledger", default="data/staging/s2-ledger.json")
    args = p.parse_args()
    raw = args.raw or os.path.join("data", "raw", args.date)
    if not os.path.isdir(raw):
        print("[错误] raw 目录不存在：%s" % raw); return 1

    os.makedirs(os.path.dirname(args.ledger), exist_ok=True)
    shutil.copyfile(os.path.join("data", "contests.json"), args.ledger)
    code, out = run([sys.executable, os.path.join(ROOT, "scripts", "bank.py"),
                     args.ledger, "--import-findings", raw])
    print(out[-1200:])
    if code != 0:
        return 2

    code2, out2 = run([sys.executable, os.path.join(ROOT, "scripts", "radar.py"),
                       args.ledger, "--today", args.date,
                       "--out-dir", os.path.join("outputs", "s2-staging"), "--dashboard"])
    print(out2[-500:])

    # 统计
    files = sorted(glob.glob(os.path.join(raw, "*.json")))
    status = Counter(); items = 0; per_file = []
    for f in files:
        try:
            d = json.load(io.open(f, encoding="utf-8"))
        except Exception:
            continue
        n = len(d.get("items") or [])
        items += n
        for sc in d.get("sources_checked") or []:
            status[sc.get("status") or "?"] += 1
        per_file.append((os.path.basename(f), n, len(d.get("sources_checked") or [])))
    ledger = json.load(io.open(args.ledger, encoding="utf-8"))
    lines = ["# S2 汇总报告 · %s" % args.date, "",
             "## 数量", "",
             "- raw 文件：%d ｜ raw 条目：%d" % (len(files), items),
             "- staging 台账：%d 条（正式台账 %d 条 + 本轮导入）"
             % (len(ledger["items"]), len(json.load(io.open("data/contests.json", encoding="utf-8"))["items"])),
             "- 源状态：%s" % dict(status), "",
             "## raw 文件明细", "", "| 文件 | 条目 | sources_checked |", "|---|---|---|"]
    for name, n, s in per_file:
        lines.append("| %s | %d | %d |" % (name, n, s))
    lines += ["", "## 下一步", "",
              "- 跑 `radar --digest` 抽查 staging 排序",
              "- S3 清洗：去重、实体归并、字段补齐",
              "- 抽检 20 条后再决定合并正式台账"]
    text = "\n".join(lines) + "\n"
    os.makedirs("outputs", exist_ok=True)
    io.open(os.path.join("outputs", "s2-report.md"), "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
