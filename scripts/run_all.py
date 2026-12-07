#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S6.3 一键 runbook：日常 / 全量两条流水线，带日志与失败落盘。"""

import argparse
import io
import os
import subprocess
import sys
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOG_DIR = os.path.join(ROOT, "logs")
PY = sys.executable
PROFILES = [
    "assets/profiles/personal/mine.json",
    "assets/profiles/examples/university-student-cn.json",
    "assets/profiles/examples/enterprise-only-cn.json",
    "assets/profiles/examples/opc-cn-cash.json",
]


def run(name, args, log, timeout=1800):
    t0 = time.time()
    log.write("\n### %s\n$ %s\n" % (name, " ".join([PY] + args)))
    log.flush()
    try:
        r = subprocess.run([PY] + args, cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", timeout=timeout)
    except subprocess.TimeoutExpired:
        log.write("[TIMEOUT] %s\n" % name)
        return False, "timeout"
    out = (r.stdout or "") + (r.stderr or "")
    log.write(out[-6000:])
    log.flush()
    if r.returncode != 0:
        return False, out[-800:]
    return True, out[-200:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["daily", "full"], default="daily")
    ap.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--allow-write", action="store_true", help="full 模式下允许合并正式台账")
    a = ap.parse_args()
    os.environ["CS_DATE"] = a.date
    os.makedirs(LOG_DIR, exist_ok=True)
    os.makedirs(os.path.join(ROOT, "outputs"), exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    log_path = os.path.join(LOG_DIR, "run-%s.log" % stamp)
    log = io.open(log_path, "w", encoding="utf-8")
    log.write("runbook mode=%s date=%s start=%s\n" % (a.mode, a.date, stamp))

    if a.mode == "daily":
        steps = [("S5 匹配", ["scripts/s5_match.py"]),
                 ("今日简报(统一)", ["scripts/daily_brief.py", "--date", a.date])]
        steps += [("日报 %s" % os.path.basename(p), ["scripts/s6_daily.py", "--profile", p, "--date", a.date])
                  for p in PROFILES if os.path.exists(os.path.join(ROOT, p)) or "mine" not in p]
        steps += [("工作台", ["scripts/s6_dashboard.py"])]
    else:
        steps = [
            ("低门槛源计划", ["scripts/playbook_plan.py", "--date", a.date]),
            ("采集", ["scripts/collect.py", "--date", a.date, "--all"]),
            ("S2 组装", ["scripts/s2_assemble.py", "--date", a.date]),
            ("S2 修复", ["scripts/s2_fix.py", "--date", a.date]),
            ("S3 归并", ["scripts/s3_merge_v2.py"]),
            ("S3 补齐", ["scripts/s3_enrich.py"]),
            ("S3 归一", ["scripts/s3_normalize.py"]),
            ("S3 抽检", ["scripts/s3_audit.py"]),
        ]
        if a.allow_write:
            steps += [("S3 合并入台账", ["scripts/s3_merge_to_ledger.py"]),
                      ("S4 清理", ["scripts/s4_clean.py"]),
                      ("S4 评分", ["scripts/s4_score.py"]),
                      ("S4 写回", ["scripts/s4_apply.py"]),
                      ("S5 匹配", ["scripts/s5_match.py"]),
                      ("发布门禁", ["scripts/policy_fix.py", "data/contests.json", "--date", a.date]),
                      ("工作台", ["scripts/s6_dashboard.py"])]
    ok_all = True
    for name, args in steps:
        if a.dry_run:
            print("[dry-run]", name, " ".join(args))
            continue
        ok, msg = run(name, args, log)
        print(("✓ " if ok else "✗ ") + name)
        if not ok:
            ok_all = False
            io.open(os.path.join(ROOT, "outputs", "FAILED.md"), "w", encoding="utf-8", newline="\n").write(
                "# 运行失败\n\n- 步骤：%s\n- 时间：%s\n- 日志：%s\n- 输出尾部：\n\n```\n%s\n```\n" %
                (name, stamp, log_path, msg))
            break
    log.write("\nend ok=%s\n" % ok_all)
    log.close()
    print("日志：", log_path)
    if ok_all:
        print("全部完成。")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
