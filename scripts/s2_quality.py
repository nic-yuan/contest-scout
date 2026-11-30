#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S2 质量体检：状态标准化、真实覆盖率、重复估计、C 级金额审计、新增 vs 已知。

只读，不改数据；输出 outputs/s2-quality-report.md。
"""

import glob
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "data", "raw", "2026-11-30")
STAGING = os.path.join(ROOT, "data", "staging", "s2-ledger.json")
BASE = os.path.join(ROOT, "data", "contests.json")
SOURCES = os.path.join(ROOT, "data", "sources.json")

STATUS_MAP = {
    "scanned": "searched_found", "checked": "searched_found", "checked_found": "searched_found",
    "open_found": "searched_found", "checked_no_contest": "searched_empty",
    "checked_closed": "searched_empty", "checked_no_cash_contest": "searched_empty",
    "no_active": "searched_empty", "no_cash": "searched_empty",
    "partial": "partial", "blocked": "blocked", "manual": "manual", "js_only": "manual",
}


def norm_name(s):
    s = str(s or "").lower()
    s = re.sub(r"[（(].*?[）)]", "", s)
    s = re.sub(r"[\s\-_·—:：,，.。!！?？'\"“”‘’/\\|]+", "", s)
    s = re.sub(r"(第二|第三|第四|第五届|第\d+届)", "", s)
    return s


def bucket(sc):
    raw = str(sc.get("status") or "")
    if raw in STATUS_MAP:
        return STATUS_MAP[raw]
    if raw.startswith("deferred"):
        r = raw.lower()
        if any(k in raw for k in ("已结束", "结束", "截止", "过期")):
            return "deferred_season"
        if any(k in raw for k in ("登录", "公众号", "订阅", "微信")):
            return "deferred_manual"
        if any(k in raw for k in ("JS", "渲染", "壳")):
            return "deferred_js"
        if any(k in raw for k in ("超时", "打不开", "fetch failed")):
            return "deferred_blocked"
        return "deferred_other"
    if raw.startswith("打开"):
        return "searched_found"
    if "打不开" in raw or "TypeError" in raw:
        return "deferred_blocked"
    return "other"


def main():
    files = sorted(glob.glob(os.path.join(RAW, "*.json")))
    status = Counter()
    sc_total = 0
    name_to_id = {}
    if os.path.exists(SOURCES):
        reg = json.load(io.open(SOURCES, encoding="utf-8"))
        for s in reg["sources"]:
            name_to_id[norm_name(s.get("name"))] = s["id"]
    matched, unmatched = set(), []
    for f in files:
        d = json.load(io.open(f, encoding="utf-8"))
        for sc in d.get("sources_checked") or []:
            sc_total += 1
            status[bucket(sc)] += 1
            sid = name_to_id.get(norm_name(sc.get("name")))
            if sid:
                matched.add(sid)
            elif sc.get("name"):
                unmatched.append(sc.get("name"))

    # 重复估计
    ledger = json.load(io.open(STAGING, encoding="utf-8"))["items"]
    groups = defaultdict(list)
    for it in ledger:
        groups[norm_name(it.get("name"))].append(it)
    dup_groups = {k: v for k, v in groups.items() if len(v) > 1}
    dup_items = sum(len(v) - 1 for v in dup_groups.values())
    # C 级金额
    c_cash = [it for it in ledger if it.get("evidence") == "C" and it.get("cash_max")]
    # 新增 vs 已知
    base = json.load(io.open(BASE, encoding="utf-8"))["items"]
    base_names = {norm_name(x.get("name")) for x in base}
    new_items = [it for it in ledger if norm_name(it.get("name")) not in base_names]
    today = datetime(2026, 11, 30)
    def active(it):
        for k in ("deadline_submission", "deadline_registration", "deadline"):
            v = it.get(k)
            if v and str(v)[:10] >= "2026-11-30":
                return True
        return bool(it.get("perennial"))
    new_active_cash = [it for it in new_items if active(it) and (it.get("cash_max") or 0) > 0]
    new_active_ab = [it for it in new_active_cash if it.get("evidence") in ("A", "B")]

    lines = ["# S2 质量体检报告 · 2026-11-30", "",
             "## 1. 源状态标准化（300 条 → 真实覆盖）", "",
             "| 标准状态 | 数量 |", "|---|---|"]
    for k, v in status.most_common():
        lines.append("| %s | %d |" % (k, v))
    searched = status["searched_found"] + status["searched_empty"]
    lines += ["", "- 实际检索：%d / %d = **%.0f%%**" % (searched, sc_total, searched * 100.0 / max(sc_total, 1)),
              "- 能匹配到源 id 的状态记录：%d 个源（名称匹配）" % len(matched),
              "- 未匹配名称：%d 条（需补 source_id）" % len(unmatched), "",
              "## 2. 重复估计（变体未合并）", "",
              "- 归一化名称重复组：**%d 组**，涉及 %d 条（多出 **%d** 条，约 %.1f%%）"
              % (len(dup_groups), sum(len(v) for v in dup_groups.values()), dup_items,
                 dup_items * 100.0 / max(len(ledger), 1)),
              "", "| 名称（归一化） | 条数 | 变体 |", "|---|---|---|"]
    for k, v in sorted(dup_groups.items(), key=lambda x: -len(x[1]))[:10]:
        lines.append("| %s | %d | %s |" % (k[:30], len(v),
                                          "；".join(x.get("name", "")[:28] for x in v[:3])))
    lines += ["", "## 3. C 级金额审计", "",
              "- C 级且 cash_max 非空：**%d 条**（违反“C 级不作金额依据”）" % len(c_cash),
              "- 涉及金额合计（折人民币）：**%s**" % round(sum(x.get("cash_max") or 0 for x in c_cash), 0),
              "", "## 4. 新增 vs 已知", "",
              "- staging 628+ 条中，新增（不在原 80 条）：**%d 条**" % len(new_items),
              "- 新增且在窗且有现金：**%d 条**；其中 A/B 级：**%d 条**" % (len(new_active_cash), len(new_active_ab)),
              "", "## 5. 优化建议", "",
              "1. 状态统一枚举 + `source_id`（当前名称匹配 %d 个源）" % len(matched),
              "2. 实体归并（%d 组变体重复，S3 必做）" % len(dup_groups),
              "3. C 级 %d 条金额改为文本/待核" % len(c_cash),
              "4. deferred 分类（赛季结束进 watchlist / JS登录转人工 / 未扫下轮）",
              "5. 回写 sources.json 的 last_yield / expected_yield",
              "6. 批次去重：源→唯一批次，已扫源跳过"]
    text = "\n".join(lines) + "\n"
    os.makedirs(os.path.join(ROOT, "outputs"), exist_ok=True)
    io.open(os.path.join(ROOT, "outputs", "s2-quality-report.md"), "w",
            encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
