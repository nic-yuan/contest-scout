#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S5.2–S5.4 偏好匹配：硬约束过滤 + fit 计算 + 三档推荐。"""

import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import schema  # noqa: E402
import dates  # noqa: E402
LEDGER = os.path.join(ROOT, "data", "contests.json")
OUT_JSON = os.path.join(ROOT, "data", "staging", "s5-ranked.json")
OUT_MD = os.path.join(ROOT, "outputs", "s5-recommendations.md")
BLIND = os.path.join(ROOT, "outputs", "s5-blind-test-mine.md")

DIMS = ("cash", "structure", "geo", "access", "effort", "time", "evidence", "competition")


def txt(it):
    parts = [it.get("name"), it.get("notes"), it.get("eligibility"),
             it.get("cash_structure_text")]
    for g in it.get("gates") or []:
        if isinstance(g, dict):
            parts.append(str(g.get("gate")))
    return " ".join(str(x) for x in parts if x)


def detect(it):
    t = txt(it)
    flags = {}
    flags["student_only"] = any(k in t for k in ("仅限学生", "只限学生", "仅限在校", "在校学生",
                                                 "大学生", "高校学生", "高校在校生", "在校生", "研究生")) and not any(
        k in t for k in ("学生、社会", "社会均可", "不限身份", "不限学生"))
    flags["english_only"] = any(k in t for k in ("英文", "English", "全英文"))
    flags["onsite"] = bool(it.get("mode") == "onsite") or any(
        k in t for k in ("线下", "现场", "决赛地点", "须到场"))
    flags["on_camera"] = any(k in t for k in ("露脸", "出镜", "直播", "真人出镜"))
    name = str(it.get("name") or "")
    flags["foreign"] = bool(re.search(r"[가-힣ぁ-んァ-ン]", name)) or (
        not re.search(r"[\u4e00-\u9fff]", name) and bool(re.search(r"[A-Za-z]{3,}", name)))
    flags["voting"] = any(k in t for k in ("拉票", "投票", "集赞"))
    flags["invitation"] = any(k in t for k in ("邀请制", "仅限受邀", "定向邀请"))
    flags["qualification"] = any(k in t for k in ("须为企业", "仅限企业", "营业执照", "公司主体",
                                                   "赛点推荐", "往届", "训练营", "推荐表",
                                                   "博士", "职称", "持股", "人才计划", "海外经历"))
    flags["video"] = any(k in t for k in ("影像", "视频", "短片", "摄影", "微电影", "短剧", "动画", "影视", "漫剧", "漫画"))
    flags["device"] = any(k in t for k in ("设备", "手机", "RDK", "指定端侧", "硬件", "整机"))
    flags["security"] = any(k in t for k in ("漏洞", "白帽", "SRC", "赏金", "渗透", "安全众测"))
    flags["region_foreign"] = any(k in t for k in ("仅限印度", "印度境内", "仅限美国", "US only",
                                                    "仅限港澳台", "仅限海外"))
    reg = dates.parse_dt(it.get("deadline_registration") or it.get("deadline"))
    flags["expired_reg"] = bool(reg and reg < dates.parse_dt(os.environ.get("CS_DATE", "2026-11-30")))
    m = re.search(r"(?:报名费|保证金|参赛费)[^0-9]{0,6}([0-9,]+)", t)
    flags["fee"] = float(m.group(1).replace(",", "")) if m else (0.0 if not any(
        k in t for k in ("报名费", "保证金", "参赛费")) else 1.0)
    m = re.search(r"(?:团队|每队)[^0-9]{0,8}([0-9]+)\s*人", t)
    flags["team_max"] = int(m.group(1)) if m else None
    return flags


def hard_fail(it, p, f):
    c = p["constraints"]
    rl = set(c.get("exclude_red_lines") or [])
    reasons = []
    if "student_only" in rl and f["student_only"]:
        reasons.append("student_only")
    if c.get("language") == "zh" and (f["english_only"] or f["foreign"]):
        reasons.append("english_only")
    if "on_camera_required" in rl and f["on_camera"]:
        reasons.append("on_camera")
    if (c.get("exclude_video") or "media_as_subject" in rl) and f["video"]:
        reasons.append("video")
    if c.get("exclude_device") and f["device"]:
        reasons.append("device")
    if c.get("exclude_security") and f["security"]:
        reasons.append("security")
    if c.get("avoid_mass_competitions") and crowd_level(it):
        reasons.append("mass_competition")
    if (c.get("exclude_qualification") or "qualification_required" in rl) and f["qualification"]:
        reasons.append("qualification")
    if f["region_foreign"]:
        reasons.append("region")
    if f["expired_reg"]:
        reasons.append("registration_closed")
    if "voting_ranked" in rl and f["voting"]:
        reasons.append("voting")
    if "invitation_only" in rl and f["invitation"]:
        reasons.append("invitation")
    if "qualification_required" in rl and f["qualification"]:
        reasons.append("qualification")
    if (c.get("remote_only") or (c.get("max_onsite_hours") == 0)) and f["onsite"]:
        reasons.append("onsite")
    fee_max = c.get("max_entry_fee")
    if fee_max is not None and f["fee"] and f["fee"] > fee_max:
        reasons.append("entry_fee")
    if f["team_max"] and f["team_max"] > (p.get("capacity", {}).get("team_size") or 1):
        reasons.append("team_size")
    raw = it.get("cash_max")
    cash = schema.cny_value(raw, it.get("currency") or "CNY") if raw is not None else None
    if c.get("min_cash") and "cash" in (p.get("goals", {}).get("primary") or []):
        if cash is not None and cash < c["min_cash"]:
            reasons.append("below_min_cash")
    return reasons


MASS_STRICT = ("金种子杯", "中国国际大学生创新大赛", "互联网+", "挑战杯", "创青春",
               "中国创翼", "创客中国", "中国创新创业大赛", "大学生创业大赛", "职业技能大赛")
MASS_GENERIC = ("创新创业大赛", "创业大赛", "创客大赛", "创新大赛")
GOV_WORDS = ("教育厅", "人社厅", "科技厅", "共青团", "政府", "委员会", "人社局", "科技局")


def crowd_level(it):
    """判断是否“报名极多、拿奖概率低”的政府大众赛。"""
    t = txt(it)
    org = str(it.get("organizer") or "")
    strict = any(k in t for k in MASS_STRICT)
    generic = any(k in t for k in MASS_GENERIC)
    gov = any(k in org for k in GOV_WORDS) or any(k in t for k in GOV_WORDS)
    broad = any(k in t for k in ("不限地域", "不限户籍", "不限国籍", "全国", "全省", "全球"))
    import re as _re
    m = _re.search(r"(?:参赛|报名|项目|团队)[^。；;]{0,24}?(\d{4,})", t)
    big = bool(m and int(m.group(1)) >= 5000)
    if strict or big:
        return "very_high"
    if generic and gov and broad:
        return "high"
    return None


def competition_est(it):
    c = crowd_level(it)
    if c == "very_high":
        return 0.03
    if c == "high":
        return 0.1
    t = txt(it)
    try:
        parts = int(it.get("participants") or 0)
    except (TypeError, ValueError):
        parts = 0
    if parts > 200:
        return 0.2
    cash = it.get("cash_max") or 0
    if any(k in t for k in ("区", "市", "省", "地方", "本地", "县域")):
        return 0.8
    if cash > 1_000_000:
        return 0.1
    if cash > 100_000:
        return 0.2
    if any(k in t for k in ("全国", "全球", "国际", "世界")):
        return 0.2
    return 0.5


def fit_of(it, p):
    w = p.get("weights") or {}
    num = den = 0.0
    known = []
    for k in DIMS:
        v = (it.get("scores") or {}).get(k)
        if v is None and k == "competition":
            v = competition_est(it)
        if v is None:
            continue
        wk = float(w.get(k) or 0)
        num += wk * v
        den += wk
        known.append(k)
    if den == 0:
        return None, []
    fit = num / den
    if p.get("profile_id") == "mine" and ("OPC" in txt(it) or "一人公司" in txt(it)):
        fit += 0.05
    if p.get("profile_id") == "mine" and (it.get("kind") == "bounty" or any(
            k in txt(it) for k in ("滚动", "任务悬赏", "平台", "接单"))):
        fit += 0.03
    org = str(it.get("organizer") or "")
    if p.get("profile_id") == "mine" and any(k in org for k in ("政府", "委", "局", "宣传部", "管委会")):
        fit += 0.03
    if it.get("evidence") == "C" and not any(k in org for k in ("政府", "委", "局", "宣传部", "管委会")):
        fit -= 0.03
    pm = re.search(r"参赛规模\s*(\d+)", txt(it))
    if pm and int(pm.group(1)) > 200:
        fit -= 0.12
    cash = it.get("cash_max") or 0
    if cash > 1_000_000 and competition_est(it) <= 0.1:
        fit -= 0.12
    if any(k in txt(it) for k in ("支付宝", "腾讯", "阿里", "字节", "百度", "华为", "美团", "京东")):
        fit -= 0.03
    return round(max(0.0, min(1.0, fit)), 3), known


def feasible(it, p):
    c = p["constraints"]
    h = it.get("hours")
    if h and c.get("max_hours_per_deal") and h > c["max_hours_per_deal"]:
        return False, "hours"
    return True, None


def rank(items, p):
    rows = []
    for it in items:
        f = detect(it)
        fails = hard_fail(it, p, f)
        fit, known = fit_of(it, p)
        ok, why = feasible(it, p)
        if fails:
            tier, reason = "别碰", "硬约束：" + "、".join(fails)
        elif fit is None:
            tier, reason = "可看", "可评维度不足"
        elif not ok:
            tier, reason = "可看", "超出单赛产能"
        elif fit >= 0.60:
            tier, reason = "重点攻", "匹配度高"
        elif fit >= 0.55:
            tier, reason = "可看", "匹配度中等"
        else:
            tier, reason = "别碰", "匹配度低"
        if tier == "重点攻" and it.get("evidence") == "C":
            cash0 = it.get("cash_max")
            if cash0 is None or cash0 < 10000:
                tier, reason = "可看", "C 级/金额低，降为可看"
        if tier == "重点攻" and it.get("cash_max") is None and "cash" in (p.get("goals", {}).get("primary") or []):
            tier, reason = "可看", "现金未核实，降为可看"
        rows.append({"id": it.get("id"), "name": it.get("name"), "cash": it.get("cash_max"),
                     "currency": it.get("currency"), "deadline": it.get("deadline_submission") or it.get("deadline_registration"),
                     "hours": it.get("hours"), "evidence": it.get("evidence"),
                     "fit": fit, "known": known, "tier": tier, "reason": reason})
    rows.sort(key=lambda r: (r["fit"] is None, -(r["fit"] or 0)))
    # 每日重点攻上限 30，其余降为可看
    n = 0
    for r in rows:
        if r["tier"] == "重点攻":
            n += 1
            if n > 12:
                r["tier"] = "可看"
                r["reason"] = "匹配度高（超每日名额，转可看）"
    return rows


def render(profile_id, rows):
    groups = {"重点攻": [], "可看": [], "别碰": []}
    for r in rows:
        groups[r["tier"]].append(r)
    lines = ["## %s" % profile_id, "",
             "- 重点攻 %d ｜ 可看 %d ｜ 别碰 %d" % (len(groups["重点攻"]), len(groups["可看"]), len(groups["别碰"])), ""]
    for g in ("重点攻", "可看"):
        lines.append("### %s（前 10）" % g)
        lines.append("| fit | 名称 | 现金 | 截止 | 工时 | 理由 |")
        lines.append("|---|---|---|---|---|---|")
        for r in groups[g][:10]:
            lines.append("| %s | %s | %s %s | %s | %s | %s |" % (
                r["fit"], str(r["name"])[:28], r["cash"], r["currency"],
                str(r["deadline"] or "")[:10], r["hours"], r["reason"]))
        lines.append("")
    return "\n".join(lines)


def main():
    items = json.load(io.open(LEDGER, encoding="utf-8"))["items"]
    profiles = {
        "mine": "assets/profiles/personal/mine.json",
        "university-student-cn": "assets/profiles/examples/university-student-cn.json",
        "enterprise-only-cn": "assets/profiles/examples/enterprise-only-cn.json",
        "opc-cn-cash": "assets/profiles/examples/opc-cn-cash.json",
    }
    out = {}
    md = ["# S5 推荐结果（按画像）", ""]
    for pid, path in profiles.items():
        if not os.path.exists(path):
            path = "assets/profiles/examples/opc-cn-cash.json"
        p = json.load(io.open(path, encoding="utf-8"))
        rows = rank(items, p)
        out[pid] = rows
        md.append(render(pid, rows))
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    json.dump(out, io.open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    io.open(OUT_MD, "w", encoding="utf-8", newline="\n").write("\n".join(md))
    # 盲测：mine 的重点攻/可看里抽 10 条，隐藏 fit/tier
    mine = out["mine"]
    sample = [r for r in mine if r["tier"] in ("重点攻", "可看")][:10]
    lines = ["# S5 盲测（mine 画像）", "", "请按 1–10 分给每条打相关性（10=非常值得投）：", "",
             "| # | 名称 | 现金 | 截止 | 评分(1-10) |", "|---|---|---|---|---|"]
    for i, r in enumerate(sample, 1):
        lines.append("| %d | %s | %s %s | %s | |" % (
            i, str(r["name"])[:36], r["cash"], r["currency"], str(r["deadline"] or "")[:10]))
    lines += ["", "（只填分数，不看 fit/档位；回我 10 个数字即可）"]
    io.open(BLIND, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    print("S5 ranked:", {k: {t: sum(1 for r in v if r["tier"] == t) for t in ("重点攻", "可看", "别碰")}
                          for k, v in out.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main())
