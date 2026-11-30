#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""contest-scout v5 · 画像与范围卡校验：--check / --show / --stale。

画像（profile）决定"偏好与红线"，范围卡（scope）决定"扫什么、收什么"。
两者缺一，报告都不可信。

用法：
  python scripts/intake_card.py data/profile.json --check
  python scripts/intake_card.py data/profile.json --check --scope data/scope.json
  python scripts/intake_card.py data/profile.json --show
  python scripts/intake_card.py data/profile.json --stale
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

UNSET = "__UNSET__"


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _get(d, path):
    cur = d
    for k in path.split("."):
        if not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur


PROFILE_VERSION_V6 = 6
ENTITY_TYPES = {"individual", "student", "individual_business", "opc", "ltd", "both", "team"}
LANG = {"zh", "en", "both"}
GEOS = {"city", "province", "national", "global"}
RED_LINES = {
    "student_only", "english_only", "entry_fee", "voting_ranked",
    "on_camera_required", "media_as_subject", "region_excluded",
    "invitation_only", "qualification_required", "age_limit", "sales_followup_required",
}
GOALS = {"cash", "portfolio", "credibility", "customers", "long_term"}
WEIGHT_KEYS = ("cash", "structure", "ev", "geo", "access", "effort", "time",
                 "evidence", "competition", "strategic")


def validate_profile_v6(p):
    """v6 是「开放工具」的画像：只校验结构与取值，不预设任何人的偏好。"""
    probs = []
    if p.get("version") != PROFILE_VERSION_V6:
        probs.append("version 应为 6（当前 %r）" % p.get("version"))
    ident = p.get("identity") or {}
    if ident.get("entity_type") not in ENTITY_TYPES:
        probs.append("identity.entity_type 应为 %s（当前 %r）"
                     % ("/".join(sorted(ENTITY_TYPES)), ident.get("entity_type")))
    cons = p.get("constraints") or {}
    if not (cons.get("geo_scope") or []):
        probs.append("constraints.geo_scope 为空")
    bad_geo = [g for g in cons.get("geo_scope") or [] if g not in GEOS]
    if bad_geo:
        probs.append("constraints.geo_scope 含未知值：%s" % "、".join(bad_geo))
    if cons.get("language") not in LANG:
        probs.append("constraints.language 应为 zh/en/both（当前 %r）" % cons.get("language"))
    bad_rl = [x for x in cons.get("exclude_red_lines") or [] if x not in RED_LINES]
    if bad_rl:
        probs.append("constraints.exclude_red_lines 含未知值：%s" % "、".join(bad_rl))
    if cons.get("max_onsite_hours") == 0 and not cons.get("remote_only"):
        probs.append("max_onsite_hours=0 时必须 remote_only=true")
    mc = cons.get("min_cash")
    if mc is not None and (not isinstance(mc, (int, float)) or mc < 0):
        probs.append("constraints.min_cash 必须为非负数或 null")
    cap = p.get("capacity") or {}
    hpw = cap.get("hours_per_week")
    if not isinstance(hpw, (int, float)) or hpw <= 0:
        probs.append("capacity.hours_per_week 必须是正数")
    goals = p.get("goals") or {}
    if not (goals.get("primary") or []):
        probs.append("goals.primary 不能为空")
    bad_goals = [g for g in (goals.get("primary") or []) + (goals.get("secondary") or [])
                 if g not in GOALS]
    if bad_goals:
        probs.append("goals 含未知值：%s" % "、".join(bad_goals))
    w = p.get("weights") or {}
    missing_w = [k for k in WEIGHT_KEYS if not isinstance(w.get(k), (int, float))]
    if missing_w:
        probs.append("weights 缺少数值：%s" % "、".join(missing_w))
    else:
        total = sum(w[k] for k in WEIGHT_KEYS)
        if not (0.99 <= total <= 1.01):
            probs.append("weights 之和应为 1.0（当前 %.3f）" % total)
    return probs


def validate_profile(p):
    probs = []
    if p.get("version") == PROFILE_VERSION_V6:
        return validate_profile_v6(p)
    if p.get("version") != schema.VERSION:
        probs.append("version=%r（应为 %s）" % (p.get("version"), schema.VERSION))
    if not str(p.get("updated_at") or "").strip():
        probs.append("缺 updated_at")
    for path, label in (("identity.city", "常驻城市"), ("identity.region", "国家/地区"),
                        ("identity.legal_status", "主体身份")):
        if _get(p, path) in (None, "", UNSET):
            probs.append("%s 未填（%s）" % (label, path))
    pref = p.get("preferences") or {}
    if pref.get("objective") not in ("cash_first", "portfolio_first"):
        probs.append("preferences.objective 应为 cash_first / portfolio_first（当前 %r）" % pref.get("objective"))
    hpw = _get(p, "constraints.hours_per_week")
    if not isinstance(hpw, (int, float)) or hpw <= 0:
        probs.append("constraints.hours_per_week 必须是正数")
    rank = p.get("ranking") or {}
    if rank.get("model") != "cash_tier_then_ev":
        probs.append("ranking.model 应为 cash_tier_then_ev")
    if not (rank.get("sort_keys_cash") or []):
        probs.append("ranking.sort_keys_cash 为空")
    gp = p.get("gates_policy") or {}
    for code in schema.GATE_CODES:
        if code not in gp:
            probs.append("gates_policy 缺 %s（%s）" % (code, schema.GATES[code]["label"]))
    if not p.get("assumptions"):
        probs.append("assumptions 为空：报告附录 F 会没有假设声明")
    cov = p.get("coverage") or {}
    if cov.get("require_before_report") and not cov.get("file"):
        probs.append("coverage.require_before_report=true 但没给 coverage.file")
    return probs


def validate_scope(s):
    probs = []
    if s.get("version") != 1:
        probs.append("scope.version 应为 1")
    if not (s.get("geo") or {}).get("base"):
        probs.append("scope.geo.base 未填")
    kinds = s.get("kinds") or []
    bad = [k for k in kinds if k not in schema.KINDS]
    if bad:
        probs.append("scope.kinds 含未知形态：%s" % "、".join(bad))
    if not kinds:
        probs.append("scope.kinds 为空：不知道该扫哪几类")
    if not (s.get("time_window_days") or 0) > 0:
        probs.append("scope.time_window_days 必须是正数")
    cp = s.get("cash_policy") or {}
    if not cp.get("main"):
        probs.append("scope.cash_policy.main 未填（什么算现金）")
    b = s.get("budget") or {}
    if not (b.get("hours_per_week") or 0) > 0:
        probs.append("scope.budget.hours_per_week 必须是正数")
    if not (s.get("source_layers") or []):
        probs.append("scope.source_layers 为空：不知道该扫哪些层")
    return probs


def cmd_check(args):
    p = load(args.file)
    probs = validate_profile(p)
    scope_probs = []
    if args.scope:
        if not os.path.exists(args.scope):
            probs.append("范围卡不存在：%s" % args.scope)
        else:
            scope_probs = validate_scope(load(args.scope))
    if p.get("version") == PROFILE_VERSION_V6:
        ident = p.get("identity") or {}
        cons = p.get("constraints") or {}
        cap = p.get("capacity") or {}
        print("画像：v6 ｜ 主体 %s ｜ 语言 %s ｜ 覆盖 %s ｜ 每周 %s 小时 ｜ min_cash %s"
              % (ident.get("entity_type"), cons.get("language"),
                 "/".join(cons.get("geo_scope") or []), cap.get("hours_per_week"),
                 cons.get("min_cash")))
    else:
        print("画像：v%s ｜ %s ｜ 偏好 %s ｜ 每周 %s 小时"
              % (p.get("version"), p.get("updated_at", "未标日期"),
                 (p.get("preferences") or {}).get("objective"),
                 _get(p, "constraints.hours_per_week")))
    if args.scope:
        print("范围卡：%s" % args.scope)
    if not probs and not scope_probs:
        print("✓ 画像与范围卡校验通过，可以进入第二步（扫源）。")
        return 0
    if probs:
        print("画像问题 %d 条：" % len(probs))
        for x in probs:
            print("  - " + x)
    if scope_probs:
        print("范围卡问题 %d 条：" % len(scope_probs))
        for x in scope_probs:
            print("  - " + x)
    return 2


def cmd_show(args):
    p = load(args.file)
    print("# 画像卡 v%s" % p.get("version"))
    print("")
    print("| 维度 | 取值 |")
    print("|---|---|")
    rows = [
        ("城市/地区", "%s / %s" % (_get(p, "identity.city"), _get(p, "identity.region"))),
        ("主体身份", _get(p, "identity.legal_status")),
        ("组队偏好", _get(p, "identity.team")),
        ("偏好目标", _get(p, "preferences.objective")),
        ("每周工时", _get(p, "constraints.hours_per_week")),
        ("当天可用", _get(p, "constraints.today_hours_left")),
        ("单场上限", _get(p, "constraints.max_hours_per_deal")),
        ("排序", (p.get("ranking") or {}).get("model")),
        ("覆盖台账", _get(p, "coverage.file")),
    ]
    for k, v in rows:
        print("| %s | %s |" % (k, v))
    print("")
    print("## 门槛策略")
    gp = p.get("gates_policy") or {}
    for code in schema.GATE_CODES:
        g = schema.GATES[code]
        sev = (gp.get(code) or {}).get("severity", g["severity"])
        cost = (gp.get(code) or {}).get("cost_hours", g["cost_hours"])
        print("- %-30s %-11s %sh ｜ %s" % (g["label"], sev, cost, g["resolve"]))
    print("")
    print("## 假设")
    for a in p.get("assumptions") or ["（无）"]:
        print("- " + a)
    if args.scope and os.path.exists(args.scope):
        s = load(args.scope)
        print("")
        print("## 范围卡")
        print("- 常驻：%s ｜ 线上：%s" % ((s.get("geo") or {}).get("base"),
                                        (s.get("geo") or {}).get("online_ok")))
        print("- 形态：%s" % "、".join(schema.KIND_LABELS.get(k, k) for k in s.get("kinds", [])))
        print("- 时间窗：%s 天" % s.get("time_window_days"))
        print("- 现金口径：%s" % (s.get("cash_policy") or {}).get("main"))
        print("- 来源层：%s" % "、".join(s.get("source_layers") or []))
    return 0


def cmd_stale(args):
    p = load(args.file)
    up = dates.parse_dt(p.get("updated_at"))
    if not up:
        print("[警告] 画像没有 updated_at，无法判断（视为已过期）")
        return 2
    today = dates.parse_dt(args.today) if args.today else datetime.now(dates.CST)
    age = (today.date() - up.date()).days
    print("画像更新：%s（%d 天前）｜阈值 90 天 → %s"
          % (p.get("updated_at"), age, "未过期" if age <= 90 else "**已过期，需重新校准**"))
    return 0 if age <= 90 else 2


def main():
    p = argparse.ArgumentParser(description="contest-scout v5 画像/范围卡校验")
    p.add_argument("file", nargs="?", default="data/profile.json")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--show", action="store_true")
    g.add_argument("--stale", action="store_true")
    p.add_argument("--scope", default="data/scope.json")
    p.add_argument("--today")
    args = p.parse_args()
    if not os.path.exists(args.file):
        print("[错误] 文件不存在：%s" % args.file, file=sys.stderr)
        return 1
    if args.check:
        return cmd_check(args)
    if args.show:
        return cmd_show(args)
    return cmd_stale(args)


if __name__ == "__main__":
    sys.exit(main())
