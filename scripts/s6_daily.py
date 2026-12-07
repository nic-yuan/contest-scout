#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S6.1 日报：今天能开始 / 本周截止 / 新机会 / 别碰 + 一行总结。"""

import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import dates  # noqa: E402
import s5_match  # noqa: E402

LEDGER = os.path.join(ROOT, "data", "contests.json")
DIM_CN = {"cash": "现金", "structure": "结构", "geo": "地区", "access": "门槛",
          "effort": "工时", "time": "时效", "evidence": "证据", "competition": "竞争"}


def day(s):
    if not s or "起开放" in str(s) or "无单独" in str(s):
        return None
    return dates.parse_dt(str(s)[:10])


def money(it):
    c = it.get("cash_max")
    if c is None:
        return "金额待核"
    return "%s %s" % (round(float(c), 0), it.get("currency") or "CNY")


def why(it):
    sc = it.get("scores") or {}
    vals = [(k, v) for k, v in sc.items() if v is not None]
    vals.sort(key=lambda x: -x[1])
    return "、".join("%s %.2f" % (DIM_CN.get(k, k), v) for k, v in vals[:3]) or "数据不足"


def missing(it):
    sc = it.get("scores") or {}
    miss = [DIM_CN.get(k, k) for k, v in sc.items() if v is None]
    if not it.get("deadline_submission") and not it.get("deadline_registration") and not it.get("perennial"):
        miss.append("截止")
    return "、".join(miss)


def action(it, today):
    ds = [day(it.get(k)) for k in ("deadline_registration", "deadline_submission")]
    ds = [x for x in ds if x]
    d = min(ds) if ds else None
    if not d:
        return "先确认截止/报名方式"
    n = (d.date() - today.date()).days
    if n < 0:
        return "报名已截止，等下一届/找替代"
    if n == 0:
        return "今天截止：先确认是否还来得及"
    if n <= 2:
        return "今明两天截止：先花 20 分钟核对规则"
    if n <= 7:
        return "本周内动手，先做最小可提交版本"
    return "先确认投入产出，再排期"


def active(it, today):
    if it.get("perennial"):
        return True
    ds = [day(it.get(k)) for k in ("deadline_registration", "deadline_submission")]
    ds = [x for x in ds if x]
    return (not ds) or min(ds) >= today


def line(it, fit, today):
    ds = []
    for k, label in (("deadline_registration", "报名"), ("deadline_submission", "交付")):
        raw = str(it.get(k) or "")
        v = raw[:10]
        if v and v != "未核实":
            if "起开放" in raw or "无单独" in raw:
                ds.append("%s 起开放/无单独截止" % label)
            else:
                ds.append("%s %s" % (label, v))
    bits = ["- **%s** ｜ fit %.3f ｜ %s ｜ %s ｜ 工时 %s" % (
        it.get("name"), fit or 0, money(it),
        " / ".join(ds) if ds else "截止未核实",
        it.get("hours") or "?")]
    bits.append("  - 理由：%s" % why(it))
    if missing(it):
        bits.append("  - 缺：%s" % missing(it))
    bits.append("  - 行动：%s" % action(it, today))
    return "\n".join(bits)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", default="assets/profiles/personal/mine.json")
    ap.add_argument("--date", default="2026-11-30")
    a = ap.parse_args()
    today = dates.parse_dt(a.date)
    items = json.load(io.open(LEDGER, encoding="utf-8"))["items"]
    prof_path = os.path.join(ROOT, a.profile)
    if not os.path.exists(prof_path):
        prof_path = os.path.join(ROOT, "assets/profiles/examples/opc-cn-cash.json")
    p = json.load(io.open(prof_path, encoding="utf-8"))
    rows = s5_match.rank(items, p)
    by_id = {x.get("id"): x for x in items}
    bad_status = {"pending", "discovered", "excluded", "closed"}
    good = [r for r in rows if r["tier"] in ("重点攻", "可看")
            and by_id.get(r["id"], {}).get("status") not in bad_status
            and by_id.get(r["id"], {}).get("evidence") != "D"]
    # 今天能开始：重点攻，按 fit + 临近截止加权
    start = []
    for r in good:
        if r["tier"] != "重点攻":
            continue
        it = by_id.get(r["id"])
        if not active(it, today):
            continue
        d = day(it.get("deadline_registration") or it.get("deadline_submission"))
        urgency = 0.05 if d and (d.date() - today.date()).days <= 7 else 0
        start.append((r["fit"] + urgency, r, it))
    start.sort(key=lambda x: -x[0])
    start = start[:3]
    # 本周截止：7 天内，非别碰
    start_ids = {r["id"] for _, r, _ in start}
    week = []
    for r in good:
        if r["id"] in start_ids or r["tier"] != "重点攻":
            continue
        it = by_id.get(r["id"])
        if not active(it, today):
            continue
        d = day(it.get("deadline_registration") or it.get("deadline_submission"))
        if d and 0 <= (d.date() - today.date()).days <= 7:
            week.append((d, r, it))
    week.sort(key=lambda x: x[0])
    week = week[:5]
    used = start_ids | {r["id"] for _, r, _ in week}
    cash_primary = "cash" in (p.get("goals", {}).get("primary") or [])
    new = [r for r in good if r["id"] not in used and r["tier"] == "可看"
           and r["evidence"] in ("A", "B") and active(by_id.get(r["id"]), today)
           and (not cash_primary or r.get("cash") is not None)][:5]
    bad = [r for r in rows if r["tier"] == "别碰"]
    reasons = {}
    for r in bad:
        key = r["reason"]
        reasons[key] = reasons.get(key, 0) + 1
    top_reasons = sorted(reasons.items(), key=lambda x: -x[1])[:5]
    txt = ["# 赛事日报 · %s · %s" % (a.date, p.get("profile_id") or a.profile), "",
           "> 画像：%s ｜ 台账 %d 条 ｜ 重点攻 %d / 可看 %d / 别碰 %d" % (
               p.get("profile_id"), len(items),
               sum(1 for r in rows if r["tier"] == "重点攻"),
               sum(1 for r in rows if r["tier"] == "可看"),
               sum(1 for r in rows if r["tier"] == "别碰")), ""]
    txt += ["## 今天能开始（%d）" % len(start), ""]
    txt += [line(it, r["fit"], today) + "\n" for _, r, it in start]
    txt += ["## 本周截止（%d）" % len(week), ""]
    txt += [line(it, r["fit"], today) + "\n" for _, r, it in week]
    txt += ["## 新机会（%d）" % len(new), ""]
    txt += [line(it, r["fit"], today) + "\n" for r in new for it in [by_id.get(r["id"])]]
    txt += ["## 别碰（%d）" % len(bad), ""]
    for k, n in top_reasons:
        txt.append("- %s：%d 条" % (k, n))
    txt += ["", "> 想看完整列表：`outputs/s5-recommendations.md`；工作台在 S6.2。", ""]
    if start:
        _, r0, it0 = start[0]
        txt.append("**今天最值得做的一件事：%s（fit %.2f，%s）**" % (
            it0.get("name"), r0["fit"] or 0, money(it0)))
    out = os.path.join(ROOT, "outputs", "daily-%s-%s.md" % (a.date, p.get("profile_id") or "profile"))
    io.open(out, "w", encoding="utf-8", newline="\n").write("\n".join(txt))
    print("written", out)
    print("\n".join(txt[:20]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
