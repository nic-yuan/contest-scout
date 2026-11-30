#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""contest-scout v5 · 三段式赛事雷达：框定范围 → 全量/增量扫 → 偏好筛选与评级。

用法：
  python scripts/radar.py data/contests.json --scope                 # ① 打印范围卡
  python scripts/radar.py data/contests.json --today 2026-11-20     # ③ 每日一屏
  python scripts/radar.py data/contests.json --today 2026-11-20 --weekly   # ③ 每周全量
  python scripts/radar.py data/contests.json --digest                # 台账摘要（LOAD 用）
  python scripts/radar.py data/contests.json --table                # 只要决策表
  python scripts/radar.py data/contests.json --id 6                 # 单条分解
  python scripts/radar.py data/contests.json --json
  python scripts/radar.py data/contests.json --today 2026-11-20 --out outputs/2026-11-20.md

排序（依次比较，不设综合分）：
  现金优先 cash_first（默认）：
    1 现金档位 S>A>B>C>N（单笔最高纯现金，外币折人民币定档）
    2 期望现金状态：已按结构算出且>0 > =0 > 未核实
    3 期望现金（降序）
    4 窗口分桶（≤3天 … 常设）
    5 门槛成本（升序）
  作品集优先 portfolio_first：
    1 档位 2 确定性 3 期望现金 4 窗口 5 门槛成本

"今天能开始"短名单：可用工时 ≥ 预估投入 × 0.6 的在窗项，按同一排序取前 5。
"""

import argparse
import json
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import dates
import schema

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

GRADE_RANK = {g: i for i, g in enumerate(schema.GRADES)}
NV = schema.NOT_VERIFIED


# ---------------------------------------------------------------- 加载
def load_json(path, default=None):
    if not path or not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _find(contests_path, name, explicit=None):
    cands = ([explicit] if explicit else []) + [
        os.path.join(os.path.dirname(os.path.abspath(contests_path)), name),
        os.path.join(HERE, "..", "data", name),
    ]
    for c in cands:
        if c and os.path.exists(c):
            return load_json(c, {})
    return {}


def load_scope(contests_path, explicit=None):
    scope = _find(contests_path, "scope.json", explicit)
    if scope:
        return scope
    return {
        "geo": {"base": "杭州", "online_ok": True, "onsite": "杭州/上海，或请假 1–2 天（仅 S/A 档）"},
        "eligibility": {"individual": True, "opc_company": True, "student_only": False,
                        "english_submission": False, "team_max": 3},
        "kinds": list(schema.KINDS),
        "time_window_days": 120,
        "cash_policy": {"main": "纯现金", "cash_equiv": "单列不折算", "noncash": "只备注"},
        "budget": {"hours_per_week": 9, "max_hours_per_deal": 40},
        "source_layers": ["bigtech", "gov", "aggregator", "overseas"],
    }


# ---------------------------------------------------------------- 格式化
def fmt_money(x, currency="CNY"):
    if x is None:
        return NV
    sym = schema.CURRENCY_SYMBOL.get((currency or "CNY").upper(), "?")
    x = float(x)
    if x == 0:
        return sym + "0"
    if abs(x) >= 10000:
        return sym + "%s万" % ("{:,.1f}".format(x / 10000).rstrip("0").rstrip("."))
    if abs(x) >= 1:
        return sym + "{:,.0f}".format(x)
    return sym + "%.2f" % x


def reward_str(r):
    if r["cash_max"] > 0:
        return "💰 " + fmt_money(r["cash_max"], r["currency"])
    if r["cash_equiv"]:
        return "🧾 " + str(r["cash_equiv"])[:18]
    return "—"


def ev_str(r):
    if r["ev"] is None:
        return "**EV 未核实**"
    if r["ev"] == 0:
        return "¥0"
    tag = {"legacy": "（迁移值）", "ladder": "", "unit": "", "fixed": ""}.get(r["ev_model"], "")
    return fmt_money(r["ev"], r["currency"]) + tag


def per_hour(r):
    if not r["ev"] or not r["hours"]:
        return "—"
    sym = schema.CURRENCY_SYMBOL.get((r["currency"] or "CNY").upper(), "?")
    return "%s{:,.0f}/h".format(r["ev"] / r["hours"]) % sym


def _brief(s, limit=60):
    s = str(s or "").strip()
    return s if len(s) <= limit else s[:limit].rstrip("，。；、") + "…"


# ---------------------------------------------------------------- 评估
def evaluate(item, today_dt, profile, scope):
    cons = profile.get("constraints") or {}
    scope_budget = (scope or {}).get("budget") or {}
    hpw = float(cons.get("hours_per_week") or scope_budget.get("hours_per_week") or 9)
    today_left = float(cons.get("today_hours_left") or 2)
    window_days = int((scope or {}).get("time_window_days") or 120)

    reg_dt, sub_dt, action_dt, action_type, note = dates.resolve_deadlines(item)
    days = dates.days_left(action_dt, today_dt)
    perennial = bool(item.get("perennial")) or action_dt is None or action_dt.year >= 2090
    window = dates.window_bucket(days, perennial)

    cash_max = float(item.get("cash_max") or item.get("prize_cash") or 0)
    currency = (item.get("currency") or "CNY").upper()
    grade = item.get("grade") or schema.grade_for_cash(cash_max, currency)

    ev, ev_model, ev_basis = schema.compute_ev(item)
    ev_rank = 0 if (ev is not None and ev > 0) else (1 if ev is not None else 2)

    gates = []
    for g in item.get("gates") or []:
        entry = schema.gate_entry(g)
        if not entry:
            continue
        base = schema.GATES.get(entry["gate"], {})
        gates.append({
            "gate": entry["gate"], "label": base.get("label", entry["gate"]),
            "severity": entry["severity"],
            "resolve": entry["resolve"],
            "cost_hours": float(entry["cost_hours"] or 0),
        })
    gate_cost = sum(g["cost_hours"] for g in gates if g["severity"] == "convertible")
    hard_gates = [g for g in gates if g["severity"] == "hard"]
    unknown_gates = [g for g in gates if g["severity"] == "unknown"]

    hours = item.get("hours")
    hours = float(hours) if hours not in (None, "") else None
    # 两个窗口：action（报名截止，管紧急度）与 done（提交截止，管能不能做完）
    sub_days = dates.days_left(sub_dt, today_dt)
    done_days = sub_days if sub_dt is not None else days
    avail = dates.available_hours(days, hpw, today_left)
    avail_done = 999.0 if perennial else dates.available_hours(done_days, hpw, today_left)
    feasible_action = bool(hours and hours > 0 and avail >= hours * 0.6)
    feasible_done = bool(perennial and hours and hours > 0) or \
        bool(hours and hours > 0 and done_days is not None and done_days >= 0
             and avail_done >= hours * 0.6)
    # 「今天能开始」= 提交窗口内做得完 + 任务不超每周预算的 6 倍 + 30 天内要动手（或常设）
    short_enough = bool(hours and hours <= hpw * 6)
    can_start = bool(feasible_done and short_enough
                     and (perennial or (days is not None and 0 <= days <= 30)))

    media_pen = schema.MEDIA_PENALTY.get(item.get("media_need") or "none", 0.0)
    certainty = item.get("certainty")
    certainty = float(certainty) if certainty not in (None, "") else None

    status = (item.get("status") or "discovered").lower()
    locked = item.get("decision_locked")
    expired = (not perennial) and days is not None and days < 0
    out_of_scope = bool(days is not None and days > window_days)
    dead_reason = ""
    if locked == "abandoned":
        dead_reason = "本人已放弃"
    elif hard_gates:
        dead_reason = "红线：" + "、".join(g["label"] for g in hard_gates)
    elif status in schema.DEAD_STATUSES:
        dead_reason = "状态：%s" % schema.STATUS_LABELS.get(status, status)
    elif expired:
        dead_reason = "已过行动截止"
    elif status == "pending":
        dead_reason = "待核实：关键事实未取到"
    dead = bool(dead_reason)

    if dead:
        decision = ("本人已放弃" if locked == "abandoned" else
                    ("待核实" if status == "pending" else
                     ("已截止" if expired and not hard_gates and status not in schema.DEAD_STATUSES
                      else ("红线" if hard_gates else "已排除"))))
    elif ev is None:
        decision = "先补现金结构"
    elif grade in ("S", "A"):
        decision = "重点攻"
    elif grade == "B":
        decision = "可做"
    else:
        decision = "顺手"
    if unknown_gates and not dead:
        decision = "待核门槛·" + decision
    if (not dead) and days is not None and 0 <= days <= 3:
        decision += "·窗口≤3天"

    missing = schema.missing_fields(item)
    basis = schema.basis_status(item)

    return {
        "id": item.get("id"),
        "name": item.get("name", ""),
        "organizer": item.get("organizer", ""),
        "organizer_type": item.get("organizer_type") or "other",
        "kind": item.get("kind") or "race",
        "kind_label": schema.KIND_LABELS.get(item.get("kind"), item.get("kind")),
        "url": item.get("url", ""),
        "status": status,
        "grade": grade,
        "currency": currency,
        "cash_max": cash_max,
        "cash_pool": float(item.get("cash_pool") or 0),
        "cash_equiv": item.get("cash_equiv", ""),
        "noncash": item.get("noncash", ""),
        "structure": item.get("cash_structure") or [],
        "structure_text": item.get("cash_structure_text", ""),
        "ev": ev,
        "ev_model": ev_model,
        "ev_basis": ev_basis,
        "ev_rank": ev_rank,
        "hours": hours,
        "gate_cost": gate_cost,
        "gates": gates,
        "hard_gates": hard_gates,
        "unknown_gates": unknown_gates,
        "days": days,
        "perennial": perennial,
        "window": window,
        "window_label": dates.WINDOW_LABELS[window],
        "deadline": action_dt.isoformat()[:16] if action_dt else "",
        "deadline_type": action_type,
        "deadline_note": note,
        "reg_dl": reg_dt.isoformat()[:10] if reg_dt else NV,
        "sub_dl": sub_dt.isoformat()[:10] if sub_dt else NV,
        "conflicts": item.get("deadline_conflicts") or [],
        "avail": round(avail, 1),
        "avail_done": round(avail_done, 1) if not perennial else 0.0,
        "days_done": done_days,
        "feasible_action": feasible_action,
        "feasible_done": feasible_done,
        "can_start": can_start,
        "payout": item.get("payout") or NV,
        "eligibility": item.get("eligibility") or NV,
        "evidence": item.get("evidence") or NV,
        "certainty": certainty,
        "certainty_basis": item.get("certainty_basis") or "",
        "media": item.get("media_need") or "none",
        "media_pen": media_pen,
        "missing_n": len(missing),
        "missing_labels": missing,
        "basis": basis,
        "basis_n": sum(1 for v in basis.values() if v),
        "decision": decision,
        "dead": dead,
        "dead_reason": dead_reason,
        "out_of_scope": out_of_scope,
        "notes": item.get("notes", ""),
        "facts_n": len(item.get("facts") or []),
        "corrections": item.get("corrections") or [],
        "added_at": item.get("added_at", ""),
        "added_days": _days_since(item.get("added_at"), today_dt),
        "last_checked_at": item.get("last_checked_at", ""),
        "raw": item,
    }


def _days_since(s, today_dt):
    dt = dates.parse_dt(s)
    if dt is None:
        return 9999
    return (today_dt.date() - dt.date()).days


# ---------------------------------------------------------------- 排序
def sort_key(r, objective="cash_first"):
    base = (GRADE_RANK.get(r["grade"], 9),)
    if objective == "portfolio_first":
        certainty = r["certainty"] if r["certainty"] is not None else -1
        return base + (-certainty, r["ev_rank"], -(r["ev"] or 0), r["window"], r["gate_cost"], r["id"] or 0)
    return base + (r["ev_rank"], -(r["ev"] or 0), r["window"], r["gate_cost"], r["id"] or 0)


def why(r):
    bits = ["%s 档（票面 %s）" % (r["grade"], fmt_money(r["cash_max"], r["currency"]))]
    if r["ev"] is None:
        bits.append("期望现金未核实，需先补现金结构")
    elif r["ev"] > 0:
        bits.append("期望 %s · %s" % (ev_str(r), per_hour(r)))
    else:
        bits.append("期望现金为 0")
    bits.append(dates.human_days(r["days"], r["perennial"]))
    if r["hours"] and not r["perennial"]:
        if not r["feasible_done"]:
            bits.append("⚠️ 到提交截止可用 %.1fh / 需 %gh（做不完）"
                        % (r["avail_done"], r["hours"]))
        elif not r["feasible_action"] and r["days"] is not None and 0 <= r["days"] <= 7:
            bits.append("报名只剩 %d 天（先占位），提交前可用 %.1fh / 需 %gh（覆盖 %.0f%%）"
                        % (r["days"], r["avail_done"], r["hours"],
                           min(100.0, r["avail_done"] / r["hours"] * 100) if r["hours"] else 0))
    if r["gate_cost"]:
        bits.append("门槛化解约 %.0fh" % r["gate_cost"])
    if r["evidence"] != NV:
        bits.append("%s 级证据" % r["evidence"])
    return "；".join(bits)


# ---------------------------------------------------------------- 覆盖
def coverage_line(cov, today_dt, scope):
    if not cov or not cov.get("sources"):
        return ("⚠️ **覆盖台账缺失**（data/coverage.json）：不能宣称搜全，先 `coverage.py --plan full`。"), [], "", []
    srcs = cov["sources"]
    stale, never = [], []
    for s in srcs:
        last = dates.parse_dt(s.get("last_checked") or "")
        age = (today_dt.date() - last.date()).days if last else 9999
        cad = int(s.get("cadence_days") or 7)
        if age >= 9999:
            never.append((s, age))
        elif age > cad:
            stale.append((s, age))
    scanned = len(srcs) - len(stale) - len(never)
    parts, empty_kinds = [], []
    for kind in schema.KINDS:
        group = [s for s in srcs if kind in (s.get("kinds") or [])]
        if not group:
            continue
        st = {id(s) for s in [x for x, _ in stale]} | {id(s) for s in [x for x, _ in never]}
        unscanned = sum(1 for s in group if id(s) in st)
        parts.append("%s %d/%d" % (schema.KIND_LABELS[kind], unscanned, len(group)))
        if unscanned == len(group):
            empty_kinds.append(schema.KIND_LABELS[kind])
    line = ("**覆盖**：源 %d ｜ 已扫 %d ｜ 超期 %d ｜ 从未扫 %d ｜ 分类未扫 "
            % (len(srcs), scanned, len(stale), len(never)))
    line += " · ".join(parts) if parts else "—"
    note = "、".join(empty_kinds) + " 整类未扫（可能整类漏）" if empty_kinds else ""
    return line, stale + never, note, empty_kinds


def _gap_lines(stale):
    if not stale:
        return ["- 无超期源。"]
    stale = sorted(stale, key=lambda x: -x[1])
    parts = []
    for s, age in stale[:3]:
        parts.append("%s（%s）" % (s.get("name"), "从未扫" if age >= 9999 else "%d 天未扫" % age))
    tail = ("，另有 %d 个" % (len(stale) - 3)) if len(stale) > 3 else ""
    return ["- " + "、".join(parts) + tail + "。下轮 `coverage.py --plan incremental` 会按优先级列出。"]


# ---------------------------------------------------------------- 渲染
def render_table(rows, limit=10):
    out = ["| 档位 | 形态 | 机会 | 截止（类型·剩余） | 票面 / 期望现金 | 门槛成本 | 缺项 | 证据 | 状态 |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in rows[:limit]:
        dl = ("常设" if r["perennial"] else
              "%s · %s / %s" % (r["deadline"][:10] if r["deadline"] else NV,
                                r["deadline_type"], dates.human_days(r["days"], r["perennial"])))
        out.append("| %s | %s | %s | %s | %s / %s | %s | %d/12 | %s | %s |" % (
            r["grade"], r["kind_label"], r["name"], dl, reward_str(r), ev_str(r),
            "%.0fh" % r["gate_cost"] if r["gate_cost"] else "—",
            r["missing_n"], r["evidence"], r["decision"]))
    return "\n".join(out)


def _scope_line(scope):
    geo = scope.get("geo") or {}
    kinds = scope.get("kinds") or schema.KINDS
    return ("**范围**：%s｜线上%s｜形态 %s｜窗口 ≤%s 天｜现金口径：%s"
            % (geo.get("base", "?"), "可" if geo.get("online_ok", True) else "否",
               "/".join(schema.KIND_LABELS.get(k, k) for k in kinds),
               scope.get("time_window_days", 120),
               (scope.get("cash_policy") or {}).get("main", "纯现金")))


def render_screen(rows, today, profile, meta, cov, scope, objective="cash_first"):
    max_rows = int((profile.get("output") or {}).get("max_decision_rows", 10))
    live = [r for r in rows if not r["dead"]]
    dead = [r for r in rows if r["dead"]]
    order = sorted(live, key=lambda r: sort_key(r, objective))
    startable = [r for r in order if r["can_start"]]
    urgent = [r for r in live if r["days"] is not None and 0 <= r["days"] <= 3]

    L = ["# 赛事雷达 · %s" % today,
         "> %s ｜ 检索时点：%s ｜ 候选 %d ｜ 在窗 %d ｜ 出局 %d"
         % (_scope_line(scope).replace("**", ""), meta.get("checked_at") or "未填写",
            len(rows), len(live), len(dead)), ""]
    covline, stale, kind_note, _ = coverage_line(cov, meta["today_dt"], scope)
    L += [covline]
    if kind_note:
        L.append("> ⚠️ " + kind_note)
    L.append("")

    L.append("## 今天做什么")
    if not order:
        L.append("**本轮没有在窗机会。** 先按 `coverage.py --plan full` 扫源。")
    else:
        b = order[0]
        L.append("**第一位：%s**（%s · %s 档 · 票面 %s · 期望 %s · %s）"
                 % (b["name"], b["kind_label"], b["grade"],
                    fmt_money(b["cash_max"], b["currency"]), ev_str(b),
                    dates.human_days(b["days"], b["perennial"])))
        L.append("排序理由：%s" % why(b))
        by_ev = sorted([r for r in live if r["ev"] is not None and r["ev"] > 0],
                       key=lambda r: -(r["ev"] or 0))
        if by_ev and by_ev[0]["id"] != b["id"]:
            L.append("另：**期望现金最高**的是 %s（%s，%s 档）——档位更低但中奖结构更好。"
                     % (by_ev[0]["name"], ev_str(by_ev[0]), by_ev[0]["grade"]))
        first_start = next((r for r in order if r["can_start"]), None)
        if first_start and first_start["id"] != b["id"]:
            L.append("🎯 **今天可动手**：%s（%s，%s，%s）——按可用工时和提交窗口它才是能做的那个。"
                     % (first_start["name"], first_start["grade"], ev_str(first_start),
                        dates.human_days(first_start["days"], first_start["perennial"])))
        if urgent:
            L.append("🔴 **3 天内窗口 %d 项**：%s" % (len(urgent), "、".join(
                "%s（%s，剩 %d 天）" % (r["name"], r["grade"], r["days"]) for r in urgent)))
            if not any(r["id"] in [x["id"] for x in order[:3]] for r in urgent):
                L.append("⚠️ 紧急项不在前三：排序按档位与期望现金，不按紧急度，要做请自行插队。")
        week = [r for r in live if r["days"] is not None and 0 <= r["days"] <= 7
                and r not in urgent]
        if week:
            L.append("🟠 **本周（4–7 天）另 %d 项**：%s" % (len(week), "、".join(
                "%s（%s，剩 %d 天）" % (r["name"], r["grade"], r["days"]) for r in week[:5])))
    L.append("")

    L.append("## 今天能开始（共 %d 项，列前 5）" % len(startable))
    L.append("")
    if startable:
        for r in startable[:5]:
            window = "常设（无窗口）" if r["perennial"] else \
                "需 %gh / 到提交可用 %.1fh ｜ %s" % (r["hours"] or 0, r["avail_done"],
                                                    dates.human_days(r["days_done"], False))
            L.append("- **%s** ｜ %s ｜ %s ｜ %s ｜ %s"
                     % (r["name"], r["kind_label"], r["grade"], ev_str(r), window))
    else:
        L.append("- _没有「工时够 + 已核实」的机会：要么补核实，要么本周先做长期项。_")
    L.append("")

    L.append("## 机会序列（前 3）")
    L.append("")
    for i, r in enumerate(order[:3], 1):
        L.append("**%d. %s** ｜ %s ｜ %s 档 ｜ %s ｜ %s ｜ %s ｜ 证据 %s"
                 % (i, r["name"], r["kind_label"], r["grade"], reward_str(r), ev_str(r),
                    dates.human_days(r["days"], r["perennial"]), r["evidence"]))
        L.append("   - 凭什么排这里：%s" % why(r))
        L.append("   - 现金结构：%s（模型 %s）" % (r["structure_text"] or _structure_brief(r), r["ev_model"]))
        if r["structure"]:
            L.append("   - 档位：%s" % "；".join(
                "%s %s×%s 名额·概率 %s" % (row.get("tier", "?"),
                                          fmt_money(row.get("amount"), r["currency"]),
                                          row.get("slots", "?"),
                                          row.get("prob") if row.get("prob") is not None else "未核实")
                for row in r["structure"][:4]))
        L.append("   - 双截止：报名 %s ｜ 交付 %s%s" % (
            r["reg_dl"], r["sub_dl"], ("（%s）" % r["deadline_note"]) if r["deadline_note"] else ""))
        if r["conflicts"]:
            L.append("   - ⚠️ 口径冲突（全列，不替你选）：%s" % "；".join(
                "%s〔%s，%s级〕" % (c.get("value"), c.get("source"), c.get("tier")) for c in r["conflicts"]))
        if r["gates"]:
            L.append("   - 门槛（%.0fh）：%s" % (r["gate_cost"], "；".join(
                "%s〔%s%s〕" % (g["label"], g["severity"],
                               "+%.0fh" % g["cost_hours"] if g["cost_hours"] else "") for g in r["gates"])))
        else:
            L.append("   - 门槛：未登记硬门槛（仍需自查细则）")
        L.append("   - 缺项 %d/12：%s ｜ 下一步：%s" % (
            r["missing_n"], "、".join(r["missing_labels"])[:60] or "无", _next_action(r)))
        if r["url"]:
            L.append("   - 入口：%s" % r["url"])
        if r["notes"]:
            L.append("   - 备注：%s" % _brief(r["notes"]))
        L.append("")

    L.append("## 决策表（按档位 → 期望现金）")
    L.append("")
    if live:
        L.append(render_table(order, max_rows))
        if len(live) > max_rows:
            L.append("")
            L.append("> 另有 %d 项在窗，见附录 A。" % (len(live) - max_rows))
    else:
        L.append("_无在窗机会。_")
    L.append("")

    todo = [r for r in live if r["grade"] in ("S", "A", "B")
            and (r["ev"] is None or r["ev_model"] == "legacy")]
    if todo:
        L.append("## 大额待补结构（%d 项：先算清现金，再谈做不做）" % len(todo))
        L.append("")
        bits = []
        for r in todo[:4]:
            why2 = "缺结构" if r["ev"] is None else "迁移值"
            bits.append("%s %s（%s）" % (r["grade"], r["name"], why2))
        tail = ("，另有 %d 项" % (len(todo) - 4)) if len(todo) > 4 else ""
        L.append("- " + "；".join(bits) + tail)
        L.append("- 下一步：官方奖励页 → `bank.py --ladder`（档位×概率）/`--unit-price`（单价×件数）/`--grant`（经费×命中率）。")
        L.append("")

    L.append("## 覆盖缺口（超期未扫，可能漏赛）")
    L.append("")
    L += _gap_lines(stale)
    if kind_note:
        L.append("- ⚠️ " + kind_note)
    L.append("")

    # ---- 附录
    L.append("<details>")
    L.append("<summary>附录 A · 在窗全量（%d 项）</summary>" % len(order))
    L.append("")
    if order:
        L.append("| 档位 | 形态 | 机会 | 票面 | 期望 | 投入 | 截止 | 门槛成本 | 证据 | 状态 |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for r in order:
            L.append("| %s | %s | %s | %s | %s | %sh | %s | %.0fh | %s | %s |" % (
                r["grade"], r["kind_label"], r["name"],
                fmt_money(r["cash_max"], r["currency"]), ev_str(r), r["hours"] or 0,
                dates.human_days(r["days"], r["perennial"]), r["gate_cost"],
                r["evidence"], r["decision"]))
    else:
        L.append("_无。_")
    L.append("")
    L.append("</details>")
    L.append("")

    L.append("<details>")
    L.append("<summary>附录 B · 期望现金榜（EV 降序）</summary>")
    L.append("")
    ev_rows = [r for r in live if r["ev"] is not None and r["ev"] > 0]
    if ev_rows:
        L.append("| 档位 | 形态 | 机会 | 票面现金 | 期望现金 | 模型 | 投入 | 每小时期望 | 状态 |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for r in sorted(ev_rows, key=lambda x: -x["ev"]):
            L.append("| %s | %s | %s | %s | %s | %s | %sh | %s | %s |" % (
                r["grade"], r["kind_label"], r["name"], fmt_money(r["cash_max"], r["currency"]),
                ev_str(r), r["ev_model"], r["hours"] or 0, per_hour(r), r["decision"]))
    else:
        L.append("_没有已算出 EV 的在窗项（先补现金结构）。_")
    L.append("")
    L.append("</details>")
    L.append("")

    L.append("<details>")
    L.append("<summary>附录 C · 门槛与化解路径</summary>")
    L.append("")
    if not any(r["gates"] for r in rows):
        L.append("_本轮没有登记门槛。_")
    for r in rows:
        if not r["gates"]:
            continue
        L.append("### %s（%s / %s）" % (r["name"], r["kind_label"], r["grade"]))
        L.append("")
        L.append("| 门槛 | 严重度 | 化解路径 | 成本 |")
        L.append("|---|---|---|---|")
        for g in r["gates"]:
            L.append("| %s | %s | %s | %s |" % (
                g["label"], g["severity"], g["resolve"].replace("|", "/"),
                "%.0fh" % g["cost_hours"] if g["cost_hours"] else "—"))
        L.append("")
    L.append("</details>")
    L.append("")

    L.append("<details>")
    L.append("<summary>附录 D · 12 项必填视图 + 改口记录（决策表内条目）</summary>")
    L.append("")
    for r in order[:max_rows]:
        L.append("### %s（%s / %s）" % (r["name"], r["kind_label"], r["grade"]))
        L.append("")
        L.append("| 字段 | 值 |")
        L.append("|---|---|")
        for key, label in schema.REQUIRED_FIELDS:
            v = r["raw"].get(key)
            if key == "cash_structure":
                v = r["structure_text"] or _structure_brief(r)
            if key == "evidence":
                v = r["evidence"]
            if v is None or v == NV or (isinstance(v, str) and not v.strip()):
                v = "**%s**" % NV
            elif key in ("deadline_registration", "deadline_submission"):
                v = str(v)[:16]
            else:
                v = str(v).replace("|", "/")[:120]
            L.append("| %s | %s |" % (label, v))
        L.append("| 评分依据 | EV:%s ｜ 兑现:%s ｜ 结构:%s ｜ 门槛:%s |" % tuple(
            "✓" if r["basis"][k] else "✗" for k in ("ev", "payout", "structure", "gates")))
        if r["conflicts"]:
            L.append("| **截止口径冲突** | %s |" % "；".join(
                "%s〔%s，%s级〕" % (c.get("value"), c.get("source"), c.get("tier")) for c in r["conflicts"]))
        if r["notes"]:
            L.append("")
            L.append("> 完整记录：%s" % r["notes"])
        if r["corrections"]:
            L.append("")
            L.append("> **改口记录**：%s" % "；".join(
                "%s〔%s，%s级〕" % (c.get("basis"), c.get("date"), c.get("tier")) for c in r["corrections"]))
        L.append("")
    L.append("</details>")
    L.append("")

    L.append("<details>")
    L.append("<summary>附录 E · 出局 / 范围外 / 待核实（事实清单，是否放弃由你决定）</summary>")
    L.append("")
    if dead:
        L.append("| 档位 | 形态 | 机会 | 截止 | 原因 | 缺项 |")
        L.append("|---|---|---|---|---|---|")
        for r in sorted(dead, key=lambda x: (GRADE_RANK.get(x["grade"], 9),
                                             x["days"] if x["days"] is not None else 9999)):
            L.append("| %s | %s | %s | %s | %s | %d/12 |" % (
                r["grade"], r["kind_label"], r["name"],
                r["deadline"][:10] if r["deadline"] else NV, r["dead_reason"], r["missing_n"]))
    else:
        L.append("_无。_")
    oos = [r for r in live if r["out_of_scope"]]
    if oos:
        L.append("")
        L.append("**超出范围卡时间窗（>%s 天）%d 项**：%s" % (
            (scope or {}).get("time_window_days", 120), len(oos),
            "、".join(r["name"] for r in oos[:8])))
    L.append("")
    L.append("</details>")
    L.append("")

    L.append("<details>")
    L.append("<summary>附录 F · 范围卡与假设</summary>")
    L.append("")
    L.append("- " + _scope_line(scope).replace("**", ""))
    L.append("- 偏好：%s ｜ 每周工时 %sh ｜ 单场上限 %sh"
             % (objective, (profile.get("constraints") or {}).get("hours_per_week", "?"),
                (profile.get("constraints") or {}).get("max_hours_per_deal", "?")))
    L.append("- 排序：档位 → EV 状态 → EV → 窗口 → 门槛成本；不设综合分、不按紧急度。")
    L.append("- 只认纯现金；准现金单列，不折算、不进主榜。")
    for a in (profile.get("assumptions") or []):
        L.append("- " + a)
    L.append("")
    L.append("</details>")
    L.append("")
    if (profile.get("output") or {}).get("dashboard", True):
        L.append("> 工作台版本：同目录 `index.html`（`radar.py --out-dir outputs --dashboard` 生成，可筛选/排序/看证据链）。")
    return "\n".join(L)


def render_weekly(rows, today, profile, meta, cov, scope, objective="cash_first"):
    live = sorted([r for r in rows if not r["dead"]], key=lambda r: sort_key(r, objective))
    dead = [r for r in rows if r["dead"]]
    L = ["# 赛事雷达周清单 · %s" % today,
         "> %s ｜ 检索时点：%s" % (_scope_line(scope).replace("**", ""), meta.get("checked_at") or "未填写"), ""]
    covline, stale, kind_note, _ = coverage_line(cov, meta["today_dt"], scope)
    L += [covline]
    if kind_note:
        L.append("> ⚠️ " + kind_note)
    L.append("")
    total_cash = sum(schema.cny_value(r["cash_max"], r["currency"]) for r in live)
    total_ev = sum((r["ev"] or 0) for r in live if r["ev"] is not None)
    from collections import Counter
    c = Counter(r["grade"] for r in live)
    L.append("**合计**：在窗 %d 项（%s）｜票面现金合计折人民币 %s ｜已算期望合计 %s ｜可今天开始 %d 项"
             % (len(live), " ｜ ".join("%s %d" % (g, c.get(g, 0)) for g in schema.GRADES),
                fmt_money(total_cash), fmt_money(total_ev),
                sum(1 for r in live if r["can_start"])))
    L.append("")
    for kind in schema.KINDS:
        group = [r for r in live if r["kind"] == kind]
        L.append("## %s（%d 项）" % (schema.KIND_LABELS[kind], len(group)))
        L.append("")
        if not group:
            L.append("_本周无。_")
            L.append("")
            continue
        L.append("| 档位 | 机会 | 票面/期望 | 现金结构 | 截止 | 门槛成本 | 证据 | 状态 |")
        L.append("|---|---|---|---|---|---|---|---|")
        for r in group:
            L.append("| %s | %s | %s / %s | %s | %s | %.0fh | %s | %s |" % (
                r["grade"], r["name"], reward_str(r), ev_str(r),
                (r["structure_text"] or _structure_brief(r))[:60],
                dates.human_days(r["days"], r["perennial"]), r["gate_cost"],
                r["evidence"], r["decision"]))
        L.append("")
    L.append("## 覆盖缺口")
    L.append("")
    L += _gap_lines(stale)
    L.append("")
    if dead:
        L.append("## 出局 / 待核实（%d 项）" % len(dead))
        L.append("")
        for r in sorted(dead, key=lambda x: GRADE_RANK.get(x["grade"], 9)):
            L.append("- [%s] %s · %s" % (r["grade"], r["name"], r["dead_reason"]))
        L.append("")
    L.append("<details><summary>附录 · 范围卡与假设</summary>")
    L.append("")
    L.append("- " + _scope_line(scope).replace("**", ""))
    for a in (profile.get("assumptions") or []):
        L.append("- " + a)
    L.append("")
    L.append("</details>")
    return "\n".join(L)


def render_digest(rows, today):
    live = sorted([r for r in rows if not r["dead"]], key=lambda r: sort_key(r))
    dead = [r for r in rows if r["dead"]]
    L = ["# 台账摘要 · %s ｜ 在窗 %d ｜ 出局 %d" % (today, len(live), len(dead)), ""]
    for r in live:
        L.append("- #%s [%s/%s] %s ｜ 票面 %s ｜ EV %s ｜ %s ｜ 门槛 %.0fh ｜ 证据 %s ｜ 缺%d ｜ %s"
                 % (r["id"], r["grade"], r["kind_label"], r["name"],
                    fmt_money(r["cash_max"], r["currency"]), ev_str(r),
                    dates.human_days(r["days"], r["perennial"]), r["gate_cost"],
                    r["evidence"], r["missing_n"], r["decision"]))
    if dead:
        L.append("")
        L.append("## 出局")
        for r in dead:
            L.append("- #%s [%s] %s ｜ %s" % (r["id"], r["grade"], r["name"], r["dead_reason"]))
    return "\n".join(L)


def render_scope(scope, profile):
    L = ["# 范围卡（第一步 · 框定范围）", ""]
    L.append("- 常驻：%s ｜ 线上：%s ｜ 线下：%s"
             % ((scope.get("geo") or {}).get("base", "?"),
                "可" if (scope.get("geo") or {}).get("online_ok", True) else "否",
                (scope.get("geo") or {}).get("onsite", "未填")))
    L.append("- 资格：%s" % (scope.get("eligibility") or {}))
    L.append("- 形态：%s" % "、".join(
        "%s（%s）" % (schema.KIND_LABELS[k], schema.KIND_NOTES[k]) for k in scope.get("kinds", schema.KINDS)))
    L.append("- 时间窗：%s 天内的截止，或常设" % scope.get("time_window_days", 120))
    L.append("- 现金口径：%s ｜ 准现金：%s ｜ 非现金：%s"
             % ((scope.get("cash_policy") or {}).get("main", "纯现金"),
                (scope.get("cash_policy") or {}).get("cash_equiv", "单列"),
                (scope.get("cash_policy") or {}).get("noncash", "备注")))
    L.append("- 工时：每周 %s ｜ 单场上限 %s"
             % ((scope.get("budget") or {}).get("hours_per_week", "?"),
                (scope.get("budget") or {}).get("max_hours_per_deal", "?")))
    L.append("- 来源层：%s" % "、".join(scope.get("source_layers", [])))
    L.append("- 偏好：%s（改 data/profile.json 的 preferences）"
             % ((profile.get("preferences") or {}).get("objective", "cash_first")))
    L.append("")
    L.append("> 范围卡决定「扫哪些源、收哪些形态、什么算现金」；不决定「哪个值得做」（那是第三步）。")
    return "\n".join(L)


def _structure_brief(r):
    if r["structure_text"]:
        return r["structure_text"]
    if r["structure"]:
        return "；".join("%s %s" % (row.get("tier"), fmt_money(row.get("amount"), r["currency"]))
                        for row in r["structure"][:3])
    return NV


def _next_action(r):
    if r["dead"]:
        return "无需动作（见附录 E）"
    if r["ev"] is None:
        return "先补现金结构"
    if r["missing_n"]:
        return "补 %d 项必填" % r["missing_n"]
    if r["days"] is not None and 0 <= r["days"] <= 3:
        return "今天就要报名/接单"
    return "确认资格 → 报名/接单"


# ---------------------------------------------------------------- CLI
def main():
    p = argparse.ArgumentParser(description="contest-scout v5 三段式赛事雷达")
    p.add_argument("file", nargs="?", default="data/contests.json")
    p.add_argument("--profile")
    p.add_argument("--coverage")
    p.add_argument("--scope-file", dest="scope_file")
    p.add_argument("--today")
    p.add_argument("--checked-at", dest="checked_at")
    p.add_argument("--objective", choices=["cash_first", "portfolio_first"],
                   help="筛选/评级偏好（默认取 profile.preferences.objective）")
    p.add_argument("--scope", action="store_true", help="① 打印范围卡")
    p.add_argument("--screen", action="store_true", help="③ 每日一屏（默认）")
    p.add_argument("--weekly", action="store_true", help="③ 每周全量清单")
    p.add_argument("--digest", action="store_true", help="台账摘要（LOAD 用）")
    p.add_argument("--table", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--id", type=int)
    p.add_argument("--kind", help="只看某形态：race/bounty/grant/creator，逗号分隔")
    p.add_argument("--within", type=int, help="只看 N 天内截止的在窗项（常设保留）")
    p.add_argument("--dashboard", action="store_true", help="同时生成 HTML 工作台")
    p.add_argument("--out-dir", dest="out_dir",
                   help="一次生成日报+周报(+工作台)到这个目录")
    p.add_argument("--out")
    args = p.parse_args()

    today_dt = dates.parse_dt(args.today) if args.today else datetime.now(dates.CST)
    if today_dt is None:
        print("[错误] 无法解析 --today：%s" % args.today, file=sys.stderr)
        return 1
    today = today_dt.strftime("%Y-%m-%d")
    checked_at = args.checked_at or datetime.now(dates.CST).strftime("%Y-%m-%d %H:%M GMT+8")

    profile = _find(args.file, "profile.json", args.profile)
    scope = load_scope(args.file, args.scope_file)
    if not profile:
        print("[警告] 未找到 profile.json，使用默认参数", file=sys.stderr)

    if args.scope:
        print(render_scope(scope, profile))
        return 0

    objective = args.objective or (profile.get("preferences") or {}).get("objective") or "cash_first"

    data = load_json(args.file, {"items": []}) or {"items": []}
    items = data.get("items") if isinstance(data, dict) else data
    cov = _find(args.file, "coverage.json", args.coverage)
    rows = [evaluate(it, today_dt, profile, scope) for it in items]

    kinds = [k.strip() for k in (args.kind or "").split(",") if k.strip()]
    if kinds:
        rows = [r for r in rows if r["kind"] in kinds]
    if args.within:
        rows = [r for r in rows if r["dead"] or r["perennial"]
                or (r["days"] is not None and r["days"] <= args.within)]

    if args.id is not None:
        sel = [r for r in rows if r["id"] == args.id]
        if not sel:
            print("未找到 id=%s" % args.id, file=sys.stderr)
            return 1
        r = sel[0]
        print("【%s】%s" % (r["id"], r["name"]))
        print("形态：%s ｜ 档位：%s（票面 %s）｜ 期望：%s（模型 %s）｜ 证据：%s"
              % (r["kind_label"], r["grade"], fmt_money(r["cash_max"], r["currency"]),
                 ev_str(r), r["ev_model"], r["evidence"]))
        print("截止：%s（%s，%s）｜报名 %s ｜交付 %s"
              % (r["deadline"][:10] or NV, r["deadline_type"],
                 dates.human_days(r["days"], r["perennial"]), r["reg_dl"], r["sub_dl"]))
        print("现金结构：%s" % (r["structure_text"] or _structure_brief(r)))
        for row in r["structure"]:
            print("  档位：%s %s ×%s 名额，概率 %s" % (
                row.get("tier"), fmt_money(row.get("amount"), r["currency"]),
                row.get("slots"), row.get("prob") if row.get("prob") is not None else "未核实"))
        print("EV 依据：%s" % r["ev_basis"])
        print("投入 %sh ｜ 门槛成本 %.0fh ｜ 可用 %.1fh ｜ 今天能开始：%s"
              % (r["hours"] or 0, r["gate_cost"], r["avail"], "是" if r["can_start"] else "否"))
        print("门槛：%s" % ("；".join("%s〔%s %.0fh〕" % (g["label"], g["severity"], g["cost_hours"])
                                    for g in r["gates"]) or "无"))
        print("缺项 %d/12：%s" % (r["missing_n"], "、".join(r["missing_labels"]) or "无"))
        print("状态：%s%s" % (r["decision"], ("（超范围窗口）" if r["out_of_scope"] else "")))
        if r["dead"]:
            print("出局原因：%s" % r["dead_reason"])
        if r["corrections"]:
            print("改口记录：%s" % "；".join("%s〔%s〕" % (c.get("basis"), c.get("date"))
                                            for c in r["corrections"]))
        return 0

    if args.out_dir:
        out = args.out_dir
        os.makedirs(out, exist_ok=True)
        meta = {"checked_at": checked_at, "today_dt": today_dt}
        screen = render_screen(rows, today, profile, meta, cov, scope, objective)
        with open(os.path.join(out, "%s.md" % today), "w", encoding="utf-8") as f:
            f.write(screen)
        weekly = render_weekly(rows, today, profile, meta, cov, scope, objective)
        with open(os.path.join(out, "weekly-%s.md" % today), "w", encoding="utf-8") as f:
            f.write(weekly)
        if args.dashboard:
            import dashboard
            live = [r for r in rows if not r["dead"]]
            dead = [r for r in rows if r["dead"]]
            html_text = dashboard.render_html(
                profile, scope, cov, rows, live, dead, objective, today,
                datetime.now(dates.CST).strftime("%Y-%m-%d %H:%M"))
            with open(os.path.join(out, "dashboard-%s.html" % today), "w", encoding="utf-8") as f:
                f.write(html_text)
            with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
                f.write(html_text)
            print("written: %s/%s.md + weekly + dashboard-%s.html + index.html"
                  % (out, today, today))
        else:
            print("written: %s/%s.md + weekly-%s.md" % (out, today, today))
        return 0

    if args.json:
        for r in rows:
            r.pop("raw", None)
        text = json.dumps({"today": today, "objective": objective, "rows": rows},
                          ensure_ascii=False, indent=2)
    elif args.digest:
        text = render_digest(rows, today)
    elif args.table:
        text = render_table(sorted([r for r in rows if not r["dead"]],
                                   key=lambda r: sort_key(r, objective)), 100)
    elif args.weekly:
        text = render_weekly(rows, today, profile,
                             {"checked_at": checked_at, "today_dt": today_dt}, cov, scope, objective)
    else:
        text = render_screen(rows, today, profile,
                             {"checked_at": checked_at, "today_dt": today_dt}, cov, scope, objective)

    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
        print("written: %s" % args.out)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
