#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S4.1–S4.4：现金结构解析 → EV 重算 → 8 维客观评分。"""

import io
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import dates  # noqa: E402
import schema  # noqa: E402

SRC = os.path.join(ROOT, "data", "staging", "s4-clean.json")
OUT = os.path.join(ROOT, "data", "staging", "s4-scored.json")
REPORT = os.path.join(ROOT, "outputs", "s4-score-report.md")
TIER_WORDS = ("一等奖", "二等奖", "三等奖", "金奖", "银奖", "铜奖", "冠军", "亚军", "季军",
              "最佳", "专项", "优胜奖", "入围奖", "特等奖", "最高奖")


def norm_cash(v):
    return v


def parse_structure(it):
    text = " ".join(str(it.get(k) or "") for k in ("cash_structure_text", "notes"))
    rows = []
    for m in re.finditer(r"(%s)[^0-9¥￥]{0,24}(?:[¥￥]\s*)?([0-9][0-9,.]*)\s*(万|元)"
                         % "|".join(TIER_WORDS), text):
        tier, num, unit = m.group(1), float(m.group(2).replace(",", "")), m.group(3)
        amount = num * (10000 if unit == "万" else 1)
        seg = text[m.end():m.end() + 18]
        sm = re.search(r"(\d+)\s*(名|个|支|队|位)", seg)
        slots = int(sm.group(1)) if sm else None
        rows.append({"tier": tier, "amount": amount, "slots": slots, "prob": None})
    return rows


def compute_ev(it):
    model = (it.get("ev_model") or "").lower()
    rows = it.get("cash_structure") or []
    if model in ("ladder", "legacy", "") and rows:
        nums = [(r.get("amount"), r.get("prob")) for r in rows]
        if nums and all(isinstance(a, (int, float)) for a, _ in nums) and any(p is not None for _, p in nums):
            if all(isinstance(p, (int, float)) for _, p in nums):
                return round(sum(a * p for a, p in nums), 2), "ladder", "Σ(档位×概率)"
    if model == "unit" and it.get("unit_price") and it.get("units"):
        return round(float(it["unit_price"]) * float(it["units"])
                     * float(it.get("accept_prob") or 1), 2), "unit", "单价×量×概率"
    if model == "fixed" and it.get("grant_amount") and it.get("accept_prob"):
        return round(float(it["grant_amount"]) * float(it["accept_prob"]), 2), "fixed", "经费×命中率"
    return None, "missing", "无可用现金结构/概率"


def score(it):
    comp = (12 - len(schema.missing_fields(it))) / 12.0
    cash = schema.cny_value(it.get("cash_max") or 0, it.get("currency") or "CNY") if it.get("cash_max") else None
    s = {}
    s["cash"] = round(min(1.0, math.log10(1 + cash) / math.log10(1 + 1e7)), 3) if cash else None
    rows = it.get("cash_structure") or []
    def num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None
    slots = sum(int(num(r.get("slots")) or 0) for r in rows) or None
    if slots:
        s["structure"] = round(min(1.0, math.log10(1 + slots) / math.log10(51)), 3)
    elif rows and len(rows) > 1:
        s["structure"] = 0.5
    elif it.get("cash_pool"):
        s["structure"] = round(min(1.0, math.log10(1 + float(it["cash_pool"])) / math.log10(1e8)), 3)
    else:
        s["structure"] = None
    txt = " ".join(str(it.get(k) or "") for k in ("notes", "eligibility", "mode", "cash_structure_text"))
    online = any(k in txt for k in ("线上", "在线", "远程", "online"))
    onsite = any(k in txt for k in ("线下", "现场", "决赛", "onsite"))
    if online and onsite:
        s["geo"] = 0.7
    elif online:
        s["geo"] = 1.0
    elif onsite:
        s["geo"] = 0.4
    else:
        s["geo"] = 0.5
    hard = sum(1 for g in it.get("gates") or [] if isinstance(g, dict) and g.get("severity") == "hard")
    unk = sum(1 for g in it.get("gates") or [] if isinstance(g, dict) and g.get("severity") == "unknown")
    s["access"] = round(max(0.0, 1 - 0.34 * hard - 0.1 * unk), 3)
    hours = it.get("hours")
    gate_cost = sum(float(g.get("cost_hours") or 0) for g in it.get("gates") or [] if isinstance(g, dict))
    s["effort"] = round(1 - min(1, (float(hours or 0) + gate_cost) / 80.0), 3) if hours else None
    today = dates.parse_dt(os.environ.get("CS_DATE", "2026-11-30"))
    ds = [dates.parse_dt(it.get(k)) for k in ("deadline_submission", "deadline_registration")]
    ds = [x for x in ds if x]
    if it.get("perennial"):
        s["time"] = 0.7
    elif ds:
        runway = max(0, (min(ds) - today).days)
        s["time"] = round(1 - min(1, runway / 120.0), 3)
    else:
        s["time"] = None
    tier = {"A": 1.0, "B": 0.7, "C": 0.4}.get(it.get("evidence"), 0.4)
    s["evidence"] = round(tier * comp, 3)
    parts = num(it.get("participants")), slots
    if parts[0] and parts[1]:
        s["competition"] = round(max(0.0, 1 - min(1, math.log10(1 + parts[0] / parts[1]) / 3)), 3)
    else:
        s["competition"] = None
    known = [v for v in s.values() if v is not None]
    it["scores"] = s
    it["score_confidence"] = round(tier * comp, 3)
    it["formula_version"] = "s4-v1"
    it["score_known"] = len(known)
    return it


def main():
    led = json.load(io.open(SRC, encoding="utf-8"))
    items = led["items"]
    parsed = 0
    for it in items:
        if not it.get("cash_structure") or not any((r or {}).get("prob") is not None
                                                   for r in it.get("cash_structure") or []):
            rows = parse_structure(it)
            if rows:
                rows.sort(key=lambda r: -r["amount"])
                it["cash_structure"] = rows
                it["cash_max"] = max(it.get("cash_max") or 0, rows[0]["amount"])
                parsed += 1
        if it.get("cash_max") and not it.get("cash_structure"):
            it["cash_structure"] = [{"tier": "最高奖（单档）", "amount": it["cash_max"],
                                     "slots": None, "prob": None}]
        ev, model, basis = compute_ev(it)
        it["ev"], it["ev_model"], it["ev_basis"] = ev, model, basis
        score(it)
    json.dump(led, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    sa = [x for x in items if x.get("grade") in ("S", "A")]
    with_struct = sum(1 for x in sa if x.get("cash_structure"))
    ev_known = sum(1 for x in items if x.get("ev") is not None)
    scored = sum(1 for x in items if x.get("score_known", 0) >= 3)
    text = """# S4 评分报告（v1）

- 台账：%d 条
- 现金结构：整体 %d 条 ｜ S/A 有结构 **%d/%d（%.0f%%）**
- EV 已知：%d 条（legacy=%d、missing=%d）
- 评分（≥3 维已知）：%d 条
- 公式版本：s4-v1
""" % (len(items), sum(1 for x in items if x.get("cash_structure")), with_struct, len(sa),
       with_struct * 100.0 / max(len(sa), 1), ev_known,
       sum(1 for x in items if x.get("ev_model") == "legacy"),
       sum(1 for x in items if x.get("ev_model") == "missing"), scored)
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
