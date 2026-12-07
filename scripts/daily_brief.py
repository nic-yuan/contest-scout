#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一日报：s5_match 唯一引擎 + 精确时刻 + 60 行一屏。"""

import argparse
import io
import json
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import dates  # noqa: E402
import s5_match  # noqa: E402

LEDGER = os.path.join(ROOT, "data", "contests.json")
OUTDIR = os.path.join(ROOT, "outputs", "daily-brief")
STATE = os.path.join(OUTDIR, "state.json")


def fmt_cash(it, v):
    if v is None:
        return "金额待核"
    c = it.get("currency") or "CNY"
    sym = {"CNY": "¥", "USD": "$", "EUR": "€", "INR": "₹", "KRW": "₩", "JPY": "¥", "GBP": "£"}.get(c, c + " ")
    return sym + format(int(v), ",")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="2026-12-07")
    ap.add_argument("--profile", default="assets/profiles/examples/opc-9h.json")
    ap.add_argument("--now", default=None, help="ISO 时刻，默认当前")
    a = ap.parse_args()
    now = dates.parse_dt(a.now) if a.now else datetime.now(dates.CST)
    items = json.load(io.open(LEDGER, encoding="utf-8"))["items"]
    p = json.load(io.open(os.path.join(ROOT, a.profile), encoding="utf-8"))
    rows = s5_match.rank(items, p)
    by = {x.get("id"): x for x in items}
    enriched = []
    for r in rows:
        it = by.get(r["id"])
        reg, sub, action, kind, _ = dates.resolve_deadlines(it)
        exact = None if it.get("perennial") else action
        expired = bool(exact and exact < now)
        cash = it.get("cash_max")
        cur = it.get("currency") or "CNY"
        if expired:
            r["tier"], r["reason"] = "别碰", "已截止（精确时刻 %s）" % exact.strftime("%m-%d %H:%M")
        elif p.get("goals", {}).get("primary", []) and "cash" in p["goals"]["primary"] and not cash:
            if r["tier"] == "重点攻":
                r["tier"], r["reason"] = "可看", "现金未核实"
        r["_item"], r["_cash"], r["_cur"] = it, cash, cur
        r["_expired"] = expired
        r["_days"] = (exact.date() - now.date()).days if exact else None
        enriched.append(r)
    active = [r for r in enriched if r["tier"] != "别碰" and not r.get("_expired")]
    bad_status = {"pending", "discovered", "excluded", "closed"}
    cash = [r for r in active if r["_cash"]
            and r["_item"].get("status") not in bad_status
            and r["_item"].get("evidence") != "D"]
    cash.sort(key=lambda r: (r["_days"] if r["_days"] is not None else 999, -(r["fit"] or 0)))
    # 状态快照对比
    state = {"ids": sorted([x.get("id") for x in items if x.get("id") is not None]),
             "status": {str(x.get("id")): x.get("status") for x in items},
             "deadline": {str(x.get("id")): (x.get("deadline_submission") or x.get("deadline_registration") or "") for x in items}}
    os.makedirs(OUTDIR, exist_ok=True)
    prev = None
    if os.path.exists(STATE):
        try: prev = json.load(io.open(STATE, encoding="utf-8"))
        except Exception: prev = None
    new_ids, changed = [], []
    if prev:
        prev_ids = set(prev.get("ids") or [])
        new_ids = [i for i in state["ids"] if i not in prev_ids]
        for i in state["status"]:
            if str(prev.get("status", {}).get(i)) != str(state["status"][i]):
                changed.append(i)
    L = []
    L.append("# 赛事雷达 · %s" % a.date)
    L.append("")
    L.append("> 检索时点：%s｜画像：%s｜台账 %d 条" % (now.strftime("%Y-%m-%d %H:%M GMT+8"), p.get("profile_id"), len(items)))
    L.append("")
    if prev and not new_ids and not changed:
        L.append("## 今日无新增")
        L.append("")
        L.append("- 与上次快照相比无新赛事/状态变化；只保留存量临期项。")
    else:
        L.append("## 今日变化")
        L.append("")
        L.append("- 新增 %d 条；状态/截止变化 %d 条。" % (len(new_ids), len(changed)))
    L.append("")
    L.append("## 一句话结论")
    L.append("")
    L.append("**%s**：%s；今天仅剩 %s，下一步按窗口处理。" % (
        cash[0]["name"] if cash else "无",
        (cash[0]["reason"] if cash else "无在窗现金"),
        ("%d 天" % cash[0]["_days"]) if cash and cash[0]["_days"] is not None else "常设/未核实"))
    L.append("")
    L.append("## 今日动作（≤3）")
    L.append("")
    for i, r in enumerate([x for x in cash if x["_days"] is not None and x["_days"] <= 3][:3], 1):
        L.append("%d. **%s**：%s，%s，%sh；%s。" % (
            i, r["name"][:32], fmt_cash(r["_item"], r["_cash"]),
            ("剩 %d 天" % r["_days"]) if r["_days"] is not None else "常设",
            r["_item"].get("hours") or "?",
            "今天截止，先确认是否来得及" if r["_days"] == 0 else "本周动手"))
    if not any(r["_days"] is not None and r["_days"] <= 3 for r in cash):
        L.append("无 ≤3 天现金项。")
    L.append("")
    L.append("## 决策表（≤7）")
    L.append("")
    L.append("| 截止 | 赛事 | 现金 | fit | 工时 |")
    L.append("|---|---|---|---|---|")
    for r in [x for x in cash if x["_days"] is None or x["_days"] <= 30][:7]:
        L.append("| %s | %s | %s | %.3f | %sh |" % (
            (str(r["_item"].get("deadline_submission") or r["_item"].get("deadline_registration"))[:16]),
            r["name"][:28], fmt_cash(r["_item"], r["_cash"]), r["fit"] or 0, r["_item"].get("hours") or "?"))
    L.append("")
    L.append("## 已出局 / 待核实")
    L.append("")
    hard = [r for r in enriched if r["tier"] == "别碰"]
    L.append("- 出局 %d 条；示例：%s。" % (len(hard), "；".join(r["name"][:20] for r in hard[:3])))
    pend = [r for r in enriched if r["_item"].get("status") == "pending"]
    L.append("- 待核实（D）：%s。" % ("；".join(r["name"][:22] for r in pend[:4]) or "无"))
    L.append("")
    L.append("---")
    L.append("")
    L.append("## 附录 A · 评分明细")
    L.append("")
    L.append("| 赛事 | fit | 已知维度 |")
    L.append("|---|---|---|")
    for r in cash[:5]:
        L.append("| %s | %.3f | %s |" % (r["name"][:24], r["fit"] or 0, "、".join(r["known"])))
    L.append("")
    L.append("## 附录 B · 假设")
    L.append("")
    L.append("- 画像：9h/周、2h/天、纯现金优先、确定性优先；红线=线下/英文/学生/出镜/媒体/付费/拉票/资质。")
    L.append("- 精确时刻按截止时间判断；现金/非现金分列；EV/缺口由 s5_match 输出。")
    L.append("")
    text = "\n".join(L)
    out = os.path.join(OUTDIR, "%s.md" % a.date)
    io.open(out, "w", encoding="utf-8", newline="\n").write(text)
    json.dump(state, io.open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("written", out, "lines", len(text.splitlines()))
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
