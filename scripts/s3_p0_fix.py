#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S3 P0 修复：审计误报标注、无截止旧条目归类、重复跳过审计、统计口径说明。"""

import io
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LEDGER = os.path.join(ROOT, "data", "contests.json")
BACKUP = os.path.join(ROOT, "data", "contests.bak-20261130-p0.json")
REPORT = os.path.join(ROOT, "outputs", "s3-p0-report.md")
ISSUES = os.path.join(ROOT, "outputs", "s3-issues.md")
SEL = os.path.join(ROOT, "data", "staging", "_s3_merge_input.json")


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"[（(].*?[）)]", "", s)
    s = re.sub(r"[\s\-_·—:：,，.。!！?？'\"“”‘’/\\|]+", "", s)
    return s


def main():
    shutil.copyfile(LEDGER, BACKUP)
    d = json.load(io.open(LEDGER, encoding="utf-8"))
    items = d["items"]
    notes = []
    updated = 0
    # 1) 审计误报/WAF 标注（链接有效，标题是通用壳或被反爬）
    waf = {"Codegeist": "WAF 403", "Learn AR": "WAF 403", "魔擎": "HTTP 418"}
    marked = 0
    for it in items:
        for k, reason in waf.items():
            if k in str(it.get("name")):
                it["notes"] = ("2026-11-30 URL 核查：%s（链接本身有效，人工复核）｜" % reason) + (it.get("notes") or "")
                marked += 1
                break
    # 2) 无截止旧条目（id>80 新增）→ watching
    old = 0
    for it in items:
        if it.get("id") is None or it["id"] <= 80:
            continue
        if it.get("perennial"):
            continue
        dates = [it.get("deadline_submission"), it.get("deadline_registration")]
        if not any(x for x in dates):
            if it.get("grade") in ("S", "A"):
                it["status"] = "watching"
                it["notes"] = "无截止/历史条目，2026-11-30 复核后转观察｜" + (it.get("notes") or "")
                old += 1
    # 3) 重复跳过审计：selected 里与既有台账同名的条目，检查截止/金额是否不同
    dup_diff = 0
    if os.path.exists(SEL):
        sel = json.load(io.open(SEL, encoding="utf-8")).get("items") or []
        existing = {norm(x.get("name")): x for x in items if (x.get("id") or 0) <= 80}
        for it in sel:
            key = norm(it.get("name"))
            base = existing.get(key)
            if base:
                a = str(base.get("deadline_submission") or base.get("deadline_registration") or "")
                b = str(it.get("deadline_submission") or it.get("deadline_registration") or "")
                if a[:10] != b[:10] and (a or b):
                    dup_diff += 1
    # 4) 同名跳过条目：把缺失字段回填到既有台账（置信度只升不降）
    updated = 0
    if os.path.exists(SEL):
        sel = json.load(io.open(SEL, encoding="utf-8")).get("items") or []
        existing = {norm(x.get("name")): x for x in items if (x.get("id") or 0) <= 80}
        rank = {"A": 3, "B": 2, "C": 1}
        for new in sel:
            prev = existing.get(norm(new.get("name")))
            if not prev:
                continue
            changed = False
            for k in ("deadline_submission", "deadline_registration", "cash_max", "currency",
                      "payout", "hours", "eligibility", "url"):
                if (prev.get(k) in (None, "", "未核实", "未知", "待核")) and new.get(k) not in (None, "", "未核实"):
                    prev[k] = new[k]; changed = True
            if changed:
                prev["notes"] = (prev.get("notes") or "") + "｜2026-11-30 由 S3 回填缺失字段"
                if rank.get(new.get("evidence"), 0) > rank.get(prev.get("evidence"), 0):
                    prev["evidence"] = new["evidence"]
                updated += 1
    # 5) 统计口径说明写进报告
    json.dump(d, io.open(LEDGER, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    text = """# S3 P0 修复报告

- 审计误报/WAF 标注：%d 条（链接有效，标题为通用壳/反爬）
- 无截止旧 S/A 条目转 watching：%d 条
- 重复跳过中截止不同的疑似误判：%d 条（已把缺失字段回填既有台账 %d 条）
- 备份：`data/contests.bak-20261130-p0.json`

## 口径说明

- `bank --stats` 的"在窗"是**日期口径**（未扣红线/门槛），会大于 radar 的"在窗"（已扣门槛/状态）
- 以后看"能投多少"以 `radar --digest` 为准；看"台账规模"用 bank stats
""" % (marked, old, dup_diff, updated)
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    with io.open(ISSUES, "a", encoding="utf-8", newline="\n") as f:
        f.write("\n## P0 处理结果（2026-11-30）\n")
        f.write("- 审计 drift 多为误报：URL 是详情页，页面标题为通用壳/SPA；不修改数据\n")
        f.write("- WAF 403/418 标注 %d 条（链接有效）\n" % marked)
        f.write("- 无截止旧 S/A 转 watching：%d 条\n" % old)
        f.write("- 重复跳过中截止不同：%d 条，需人工抽检\n" % dup_diff)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
