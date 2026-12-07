#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SSOT 同步：工作区（canonical）→ 发布仓库。

工作区是唯一事实源；dist/contest-scout 只由本脚本生成，禁止手改 dist 数据。
"""

import argparse
import io
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DIST = os.path.join(ROOT, "dist", "contest-scout")


def sanitize_item(it):
    drop = {"decision_locked", "veto", "hard_flags", "added_at", "last_checked_at", "verified_at"}
    out = {}
    for k, v in it.items():
        if k in drop:
            continue
        if isinstance(v, str):
            out[k] = v.replace("用户", "内部")
        else:
            out[k] = v
    return out


def copy(src, dst, ignore=None):
    if not os.path.exists(src):
        return
    if os.path.isdir(src):
        shutil.copytree(src, dst, dirs_exist_ok=True, ignore=ignore)
    else:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-site", action="store_true")
    a = ap.parse_args()
    if not os.path.isdir(DIST):
        print("dist not found", DIST); return 1
    os.makedirs(os.path.join(DIST, "data"), exist_ok=True)
    # 1) 台账脱敏
    led = json.load(io.open(os.path.join(ROOT, "data", "contests.json"), encoding="utf-8"))
    led["items"] = [sanitize_item(x) for x in led["items"]]
    json.dump(led, io.open(os.path.join(DIST, "data", "contests.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for fn in ("sources.json", "coverage.json", "scope.json", "source-playbook.json"):
        copy(os.path.join(ROOT, "data", fn), os.path.join(DIST, "data", fn))
    # 2) 脚本/测试
    copy(os.path.join(ROOT, "scripts"), os.path.join(DIST, "scripts"),
         ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "run_daily.ps1.bat",
                                                 "_daily*", "_patch*", "_cleanup*"))
    copy(os.path.join(ROOT, "tests"), os.path.join(DIST, "tests"),
         ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    # 3) 画像（排除 personal）
    copy(os.path.join(ROOT, "assets", "profiles", "schema.json"),
         os.path.join(DIST, "assets", "profiles", "schema.json"))
    copy(os.path.join(ROOT, "assets", "profiles", "examples"),
         os.path.join(DIST, "assets", "profiles", "examples"),
         ignore=shutil.ignore_patterns("__pycache__"))
    # 4) 文档/SKILL
    copy(os.path.join(ROOT, "SKILL.md"), os.path.join(DIST, "SKILL.md"))
    copy(os.path.join(ROOT, "references"), os.path.join(DIST, "references"),
         ignore=shutil.ignore_patterns("__pycache__"))
    # 5) 站点
    if not a.no_site:
        for fn in ("index.html", "template.html", "build.mjs"):
            copy(os.path.join(ROOT, "site", fn), os.path.join(DIST, "site", fn))
            if fn != "build.mjs":
                copy(os.path.join(ROOT, "site", fn), os.path.join(DIST, "docs", fn))
        # README/preview 等只保留已有
    # 6) 工作流/反馈模板
    for fn in ("daily-site.yml", "weekly-full-refresh.yml"):
        copy(os.path.join(ROOT, ".github", "workflows", fn),
             os.path.join(DIST, ".github", "workflows", fn))
    copy(os.path.join(ROOT, ".github", "ISSUE_TEMPLATE", "feedback.md"),
         os.path.join(DIST, ".github", "ISSUE_TEMPLATE", "feedback.md"))
    print("synced canonical ->", DIST)
    print("ledger", len(led["items"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
