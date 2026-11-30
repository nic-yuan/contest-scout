#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""确定性优先评分器 + 一屏简报渲染器。

用法：
  python brief.py data/contests.json --today 2026-11-11
  python brief.py data/contests.json --table-only
  python brief.py data/contests.json --json
  python brief.py data/contests.json --id 3 --explain

设计原则：
  1. 排序键是「确定性 × 单位时间回报」，不是奖金。奖金高但靠拉票的赛事必须排后。
  2. 每一分都可复算，且必须能回答「为什么这条排在前面」。
  3. 硬排除（线下到场 / 全英文提交）一票出局，但仍写入附录，避免下轮重复检索。
  4. 正文一屏，明细进附录。

只依赖标准库。
"""

import argparse
import json
import math
import os
import sys
from datetime import datetime, timedelta, timezone

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

CST = timezone(timedelta(hours=8))

# 兜底默认值（与 data/profile.json 保持一致；profile 缺失时使用）
FALLBACK_WEIGHTS = {"certainty": 0.35, "time": 0.25, "reuse": 0.20, "cash": 0.10, "strategic": 0.10}
FALLBACK_THRESHOLDS = {"act_now": 70, "easy_apply": 50, "watch": 30}
# 媒体只惩罚「附属说明材料」；主体即媒体的情况走 media_as_subject 硬排除。
MEDIA_PENALTY = {
    "none": 0.0,
    "image": 4.0,           # 需附说明图/截图
    "video": 8.0,           # 需附说明视频（录屏 Demo）
    "image_subject": 0.0,   # 主体即图片 → 由 media_as_subject 一票否决
    "video_subject": 0.0,   # 主体即视频 → 同上
}
MEDIA_SUBJECT = {"image_subject", "video_subject"}
DEAD_STATUSES = {"excluded", "closed", "awarded"}

NOT_VERIFIED = "未核实"

FLAG_LABELS = {
    "offline_required": "需线下到场",
    "english_only_submission": "需全英文提交",
    "region_excluded": "地区排除",
    "media_as_subject": "作品主体即媒体（视频/图像/设计）",
    "video_required": "需附演示视频",
    "image_creation_required": "需附图片/截图",
    "business_license_required": "需营业执照/企业主体",
    "registered_capital_required": "有注册资金门槛",
    "deposit_required": "需缴保证金",
    "org_qualification_required": "需行业资质/客户案例",
    "on_camera_required": "要求连续出镜拍摄",
    "sales_followup_required": "要求销售跟进",
    "team_mandatory_multi": "强制 3 人以上组队",
    "student_only": "限在校生",
}

# 12 项必填字段：(key, 展示名)
REQUIRED_FIELDS = [
    ("name", "赛事全称"),
    ("organizer", "主办方"),
    ("track", "组别"),
    ("topic", "赛题方向"),
    ("prize_detail", "奖金与名额"),
    ("deadline_registration", "报名截止"),
    ("deadline_submission", "作品提交截止"),
    ("real_name_required", "是否需实名"),
    ("team_requirement", "组队要求"),
    ("platform_required", "指定开发平台"),
    ("threshold", "粉丝/资质门槛"),
    ("url", "官方链接"),
]


# ---------------------------------------------------------------- 基础工具

def clamp(x, lo=0.0, hi=100.0):
    return max(lo, min(hi, x))


def parse_dt(s):
    if not s:
        return None
    s = str(s).strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
            try:
                dt = datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
        else:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=CST)
    return dt


def days_left(deadline_dt, today_dt):
    if deadline_dt is None:
        return None
    return (deadline_dt.date() - today_dt.date()).days


def urgency_icon(d):
    if d is None:
        return "⬜"
    if d < 0:
        return "⛔"
    if d <= 3:
        return "🔴"
    if d <= 7:
        return "🟠"
    if d <= 14:
        return "🟡"
    return "⚪"


def load_json(path, default=None):
    if not path or not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def find_profile(contests_path):
    """先找同目录 profile.json，再找 ../data/profile.json，再找脚本同级 data/。"""
    here = os.path.dirname(os.path.abspath(__file__))
    cands = [
        os.path.join(os.path.dirname(os.path.abspath(contests_path)), "profile.json"),
        os.path.join(here, "..", "data", "profile.json"),
        os.path.join(here, "profile.json"),
    ]
    for c in cands:
        if os.path.exists(c):
            return load_json(c, {})
    return {}


# ---------------------------------------------------------------- 评分

def score_time(days, hours_needed, hours_per_week):
    """时间可行性 0-100。剩余可用工时 ÷ 预估投入。"""
    if days is None:
        return 0.0, 0.0, 0.0
    if days < 0:
        return 0.0, 0.0, 0.0
    avail = max((days / 7.0) * hours_per_week, 8.0 if days == 0 else 0.0)
    if hours_needed <= 0:
        return 100.0, avail, float("inf")
    ratio = avail / hours_needed
    if ratio >= 1.5:
        s = 100.0
    elif ratio >= 1.0:
        s = 70.0 + (ratio - 1.0) / 0.5 * 30.0
    elif ratio >= 0.8:
        s = 40.0 + (ratio - 0.8) / 0.2 * 30.0
    elif ratio >= 0.5:
        s = (ratio - 0.5) / 0.3 * 40.0
    else:
        s = 0.0
    return clamp(s), avail, ratio


def score_cash(expected_cash, hours_needed):
    """现金密度 0-100（对数刻度）。20 元/小时 → 30 分，200 元/小时 → 60 分。"""
    if not expected_cash or expected_cash <= 0:
        return 0.0, 0.0
    h = hours_needed if hours_needed and hours_needed > 0 else 1.0
    cph = expected_cash / h
    s = 30.0 * math.log10(max(cph, 1e-6) / 20.0) + 30.0
    return clamp(s), cph


def decide(total, thresholds, vetoed=False, locked=None):
    """措辞铁律：不写「放弃」类结论。是否放弃由用户决定，脚本只呈现门槛与状态。"""
    if vetoed:
        return "门槛未过"
    if locked == "abandoned":
        return "本人已放弃"
    if total >= thresholds.get("act_now", 70):
        return "可立即做"
    if total >= thresholds.get("easy_apply", 50):
        return "可顺手做"
    if total >= thresholds.get("watch", 30):
        return "观察"
    return "低优先"


def resolve_deadlines(item):
    """解析报名截止与作品提交截止，返回 (reg_dt, sub_dt, action_dt, action_type, note)。

    铁律：不把单一截止日擅自认定为「报名」或「提交」。官方只给一个日期时，
    action_type 记为「单一截止日」，note 注明未区分；有冲突口径时全部保留在
    deadline_conflicts，不做取舍。
    """
    def _val(key):
        v = item.get(key)
        if not v or v == NOT_VERIFIED:
            return None
        return parse_dt(v)

    reg, sub = _val("deadline_registration"), _val("deadline_submission")
    legacy = parse_dt(item.get("deadline"))

    if reg and sub:
        if reg.date() == sub.date():
            return reg, sub, reg, "报名与提交同日", item.get("deadline_note", "")
        if reg < sub:
            return reg, sub, reg, "报名截止", item.get("deadline_note", "")
        return reg, sub, sub, "作品提交截止", item.get("deadline_note", "")
    if sub:
        return None, sub, sub, "作品提交截止", item.get("deadline_note", "")
    if reg:
        return reg, None, reg, "报名截止", item.get("deadline_note", "")
    if legacy:
        return None, None, legacy, "单一截止日（未区分报名/提交）", item.get("deadline_note", "")
    return None, None, None, "未核实", item.get("deadline_note", "")


def count_missing(item):
    """统计 12 项必填里还标着「未核实」的项数与具体标签。"""
    miss = []
    for key, label in REQUIRED_FIELDS:
        v = item.get(key)
        if v is None or v == NOT_VERIFIED or (isinstance(v, str) and not v.strip()):
            miss.append(label)
    return len(miss), miss


def evaluate(item, today_dt, profile):
    w = (profile.get("ranking") or {}).get("weights") or FALLBACK_WEIGHTS
    th = (profile.get("ranking") or {}).get("thresholds") or FALLBACK_THRESHOLDS
    hpw = float((profile.get("constraints") or {}).get("hours_per_week") or 9)

    reg_dt, sub_dt, dl, dl_type, dl_note = resolve_deadlines(item)
    d = days_left(dl, today_dt)
    reg_days = days_left(reg_dt, today_dt)
    sub_days = days_left(sub_dt, today_dt)
    hours = float(item.get("hours") or 8.0)
    # 常设项（2099 占位 / 无截止）：不参与"剩余天数"与"可用工时"计算，否则会算出天文数字
    perennial = dl is None or dl.year >= 2090
    miss_n, miss_labels = count_missing(item)

    certainty = clamp(float(item.get("certainty") if item.get("certainty") is not None else 40))
    if perennial:
        t_score, avail, ratio = 100.0, 999.0, 99.0
    else:
        t_score, avail, ratio = score_time(d, hours, hpw)
    r_score = clamp(float(item.get("reuse") if item.get("reuse") is not None else 45))
    s_score = clamp(float(item.get("strategic") if item.get("strategic") is not None else 40))
    friction = clamp(float(item.get("friction") or 0), 0.0, 20.0)
    media = (item.get("media_need") or "none").lower()
    media_pen = MEDIA_PENALTY.get(media, 0.0)

    # 期望现金：优先用显式 prize_ev（agent 按奖项结构估算的期望奖金）；
    # 缺省时退化为「最高奖金 × 确定性」，但该退化值会高估多档奖项赛事，故仅作兜底。
    prize_cash = float(item.get("prize_cash") or 0)
    prize_ev = item.get("prize_ev")
    if prize_ev is not None:
        expected_cash = float(prize_ev)
        ev_basis = "prize_ev"
    else:
        expected_cash = prize_cash * certainty / 100.0
        ev_basis = "cash×certainty(兜底)"
    c_score, cph = score_cash(expected_cash, hours)

    total = (w["certainty"] * certainty + w["time"] * t_score + w["reuse"] * r_score
             + w["cash"] * c_score + w["strategic"] * s_score - friction - media_pen)

    hard = list(item.get("hard_flags") or [])
    # 主体即媒体的赛事（创作类）自动一票否决；附属说明材料只扣分，不在此列
    if media in MEDIA_SUBJECT and "media_as_subject" not in hard:
        hard.append("media_as_subject")
    veto = item.get("veto") or []
    status = (item.get("status") or "discovered").lower()
    expired = d is not None and d < 0
    # status=pending 表示「待核实」：无官方截止日或关键条款未取到，不入决策表
    pending = status == "pending"
    vetoed = bool(hard) or bool(veto) or status in DEAD_STATUSES or expired or pending
    if vetoed:
        total = 0.0

    locked = item.get("decision_locked")
    return {
        "id": item.get("id"),
        "name": item.get("name", ""),
        "organizer": item.get("organizer", ""),
        "url": item.get("url", ""),
        "deadline": (dl.isoformat()[:16] if dl else ""),
        "deadline_type": dl_type,
        "deadline_note": dl_note,
        "reg_dl": (reg_dt.isoformat()[:10] if reg_dt else NOT_VERIFIED),
        "sub_dl": (sub_dt.isoformat()[:10] if sub_dt else NOT_VERIFIED),
        "reg_days": reg_days,
        "sub_days": sub_days,
        "conflicts": item.get("deadline_conflicts") or [],
        "missing_n": miss_n,
        "missing_labels": miss_labels,
        "payout_known": bool(item.get("payout_mechanism")) and item.get("payout_mechanism") != NOT_VERIFIED,
        "payout": item.get("payout_mechanism") or NOT_VERIFIED,
        "track": item.get("track") or NOT_VERIFIED,
        "topic": item.get("topic") or NOT_VERIFIED,
        "threshold": item.get("threshold") or NOT_VERIFIED,
        "raw": item,
        "days": d,
        "perennial": perennial,
        "hours": hours,
        "avail": round(avail, 1) if not perennial else 0.0,
        "ratio": round(ratio, 2) if ratio != float("inf") else 99.0,
        "certainty": round(certainty, 1),
        "certainty_basis": item.get("certainty_basis", ""),
        "t": round(t_score, 1),
        "c": round(c_score, 1),
        "cph": round(cph, 2),
        "r": round(r_score, 1),
        "s": round(s_score, 1),
        "friction": friction,
        "media": media,
        "media_pen": media_pen,
        "expected_cash": round(expected_cash, 1),
        "total": round(clamp(total), 1),
        "decision": decide(total, th, vetoed, locked),
        "vetoed": vetoed,
        "veto_reason": " / ".join([FLAG_LABELS.get(f, f) for f in hard] + list(veto)) or
                       ("待核实（D级）：官方页未披露截止日或关键条款" if pending else
                        ("已过截止" if expired else ("状态 " + status if status in DEAD_STATUSES else ""))),
        "status": status,
        "locked": locked,
        "prize_cash": prize_cash,
        "prize_kind": item.get("prize_kind", ""),
        "notes": item.get("notes", ""),
    }


# ---------------------------------------------------------------- 渲染

def fmt_money(x):
    return "¥{:,.0f}".format(x) if x and x >= 10 else ("¥%.2f" % x if x else "—")


def reward_str(row):
    if row["prize_cash"] > 0:
        return "💰 " + fmt_money(row["prize_cash"])
    if row["prize_kind"]:
        kind = row["prize_kind"]
        return "🎁 " + (kind if len(kind) <= 18 else kind[:17] + "…")
    return "—"


def render_table(rows):
    out = ["| 紧急 | 赛事 | 行动截止（类型·剩余） | 回报 / 兑现 | 确定性 | 投入 | 字段未核实 | 分 | 状态 |",
           "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        d = r["days"]
        if r["perennial"]:
            left, dl_show = "常设", "常设"
        else:
            left = "已过期" if (d is not None and d < 0) else ("%d 天" % d if d is not None else "未核实")
            dl_show = "%s · %s" % (r["deadline"][:10] if r["deadline"] else NOT_VERIFIED, r["deadline_type"])
        pay = "兑现明确" if r["payout_known"] else "兑现未写清"
        out.append("| %s | %s | %s / %s | %s ｜%s | %s | %gh | %d/12 | **%g** | %s |" % (
            "♾" if r["perennial"] else urgency_icon(d), r["name"], dl_show, left, reward_str(r), pay,
            _certainty_tag(r["certainty"]), r["hours"], r["missing_n"], r["total"], r["decision"]))
    return "\n".join(out)


def _certainty_tag(c):
    if c >= 85:
        return "高 %g" % c
    if c >= 60:
        return "中 %g" % c
    if c >= 40:
        return "偏低 %g" % c
    return "低 %g" % c


def order_bucket(r):
    """第一排序键：剩余天数分桶。过期与常设排最后，不参与窗口竞争。"""
    if r["perennial"]:
        return 9
    d = r["days"]
    if d is None:
        return 8
    if d < 0:
        return 7
    if d <= 3:
        return 0
    if d <= 7:
        return 1
    if d <= 14:
        return 2
    if d <= 30:
        return 3
    return 4


def money_bucket(r):
    """第二排序键：实际能不能拿到钱。0=兑现方式已写明且有金额；1=写明但无现金；2=未写清。"""
    if r["payout_known"] and r["expected_cash"] > 0:
        return 0
    if r["payout_known"]:
        return 1
    return 2


def feasible(r):
    """时间上能不能做完。做不完 = 实际拿不到钱，这是「能否拿到钱」的一部分。

    阈值 0.6：可用工时要能覆盖预估投入的 60%，低于此视为窗口内完不成。
    """
    if r["perennial"]:
        return True
    if r["days"] is None or r["days"] < 0:
        return False
    return r["avail"] >= r["hours"] * 0.6


def sort_key(r):
    # 第一键：时间可行性（做不完的先降级，否则会排出「剩 5 天但需 12h、只剩 6.4h」在首位这种荒谬结论）
    # 第二键：剩余天数分桶
    # 第三键：能否拿到钱
    # 第四键：综合分
    return (0 if feasible(r) else 1, order_bucket(r), money_bucket(r), -r["total"])


def why_ranked(r):
    """生成一句排序理由：说明这条凭哪一项排在前面，以及排不前的硬约束。"""
    bits = []
    # 可行性优先说明
    if not feasible(r):
        if r["perennial"]:
            bits.append("常设")
        elif r["days"] is None:
            bits.append("截止未核实，无法判断窗口")
        elif r["days"] < 0:
            bits.append("已过截止")
        else:
            bits.append("⚠️ 时间上做不完：剩 %d 天可用约 %gh，预估需 %gh（覆盖 %.0f%%）"
                        % (r["days"], r["avail"], r["hours"],
                           (r["avail"] / r["hours"] * 100) if r["hours"] else 0))
    else:
        if r["perennial"]:
            bits.append("常设，无窗口压力")
        elif r["days"] <= 3:
            bits.append("剩 %d 天，过期即永久损失" % r["days"])
        elif r["days"] <= 7:
            bits.append("剩 %d 天，本周内须动手" % r["days"])
        else:
            bits.append("剩 %d 天，可用 %gh 覆盖预估 %gh" % (r["days"], r["avail"], r["hours"]))

    if r["payout_known"] and r["expected_cash"] > 0:
        bits.append("兑现方式已写明，期望现金约 %s" % fmt_money(r["expected_cash"]))
    elif r["payout_known"]:
        bits.append("兑现方式已写明但无现金")
    else:
        bits.append("兑现方式未写清（钱怎么给/何时给/抽成多少缺项）")

    bits.append("综合分 %g（确定性 %s）" % (r["total"], _certainty_tag(r["certainty"])))
    return "；".join(bits)


def brief_note(r, limit=70):
    """正文里只放一句风险提示，完整记录进附录。"""
    n = (r["notes"] or "").strip()
    if not n:
        return ""
    if len(n) <= limit:
        return n
    return n[:limit].rstrip("，、。；") + "…（完整记录见附录 D）"


def render_brief(rows, today, profile, meta=None):
    meta = meta or {}
    th = (profile.get("ranking") or {}).get("thresholds") or FALLBACK_THRESHOLDS
    live = [r for r in rows if not r["vetoed"]]
    dead = [r for r in rows if r["vetoed"]]

    # 排序铁律：先按剩余天数，再按能否拿到钱，最后看综合分。不按总分排。
    table_order = sorted(live, key=sort_key)
    urgent = sorted([r for r in live if r["days"] is not None and 0 <= r["days"] <= 3],
                    key=lambda r: r["days"])
    best = table_order[0] if table_order else None
    top = [r for r in live if r["total"] >= th.get("easy_apply", 50)]

    L = []
    L.append("# 赛事雷达 · %s" % today)
    if meta.get("checked_at"):
        L.append("> 检索时点：%s｜候选 %d 项｜在窗 %d 项｜出局 %d 项"
                 % (meta["checked_at"], len(rows), len(live), len(dead)))
    L.append("")

    # L0
    L.append("## 一句话结论")
    if best is None:
        L.append("**今日无在窗赛事。**")
    else:
        when = "常设" if best["perennial"] else (
            "剩 %d 天" % best["days"] if best["days"] is not None else "截止未核实")
        L.append("**按「剩余天数 × 能否拿到钱」排序，第一位：%s**（%s，综合分 %g，预估 %gh）。"
                 % (best["name"], when, best["total"], best["hours"]))
        L.append("")
        L.append("排序理由：%s" % why_ranked(best))
        # 最高综合分若不是它，单独点出，避免"分数最高的被窗口排序挤掉"这一信息丢失
        by_score = sorted(live, key=lambda r: -r["total"])
        if by_score and by_score[0]["id"] != best["id"]:
            L.append("")
            L.append("另：综合分最高的是 **%s**（%g 分，%s），它在分数上更强但窗口更宽。"
                     % (by_score[0]["name"], by_score[0]["total"],
                        "常设" if by_score[0]["perennial"] else
                        "剩 %d 天" % by_score[0]["days"] if by_score[0]["days"] is not None else "截止未核实"))
    if urgent:
        L.append("")
        L.append("🔴 **3 天内窗口 %d 项**：%s" % (len(urgent), "、".join(
            "%s（剩 %d 天）" % (r["name"], r["days"]) for r in urgent)))
    L.append("")

    # 今日动作序列（按排序键取前 3，逐条给出凭什么排在这里）
    seq = table_order[:3]
    if seq:
        L.append("## 动作序列（按排序键，非按分数）")
        L.append("")
        for i, r in enumerate(seq, 1):
            when = "常设" if r["perennial"] else (
                "剩 %d 天" % r["days"] if r["days"] is not None else "截止未核实")
            L.append("**%d. %s** ｜ %s ｜ %s ｜ 预估 %gh ｜ 分 %g"
                     % (i, r["name"], reward_str(r), when, r["hours"], r["total"]))
            L.append("   - 凭什么排这里：%s" % why_ranked(r))
            L.append("   - 报名截止：%s ｜ 作品提交截止：%s%s"
                     % (r["reg_dl"], r["sub_dl"],
                        "（%s）" % r["deadline_note"] if r["deadline_note"] else ""))
            if r["conflicts"]:
                L.append("   - ⚠️ 截止口径冲突（全部列出，未替你选）：%s"
                         % "；".join("%s〔%s，%s 级〕" % (c.get("value"), c.get("source"), c.get("tier"))
                                    for c in r["conflicts"]))
            L.append("   - 兑现：%s" % r["payout"])
            if r["missing_n"]:
                L.append("   - 未核实字段 %d/12：%s" % (r["missing_n"], "、".join(r["missing_labels"])))
            if r["url"]:
                L.append("   - 官方入口：%s" % r["url"])
            if r["notes"]:
                L.append("   - 风险：%s" % brief_note(r))
            L.append("")
        L.append("")

    # L1
    L.append("## 决策表（按剩余天数 × 兑现确定性排序，非按分数）")
    L.append("")
    if live:
        L.append(render_table(table_order[: int((profile.get("output") or {}).get("max_decision_rows", 7))]))
        if len(live) > 7:
            L.append("")
            L.append("> 另有 %d 项在窗但未进表，见附录 A。" % (len(live) - 7))
    else:
        L.append("_无在窗赛事。_")
    L.append("")

    # 门槛未过清单（只陈述事实，不给放弃建议）
    if dead:
        L.append("## 门槛未过 / 待核实（事实清单，是否放弃由你决定）")
        L.append("")
        L.append("| 赛事 | 行动截止 | 卡在哪 | 字段未核实 |")
        L.append("|---|---|---|---|")
        for r in sorted(dead, key=lambda x: (x["days"] if x["days"] is not None else 9999)):
            L.append("| %s | %s | %s | %d/12 |" % (
                r["name"], r["deadline"][:10] if r["deadline"] else NOT_VERIFIED,
                r["veto_reason"] or "—", r["missing_n"]))
        L.append("")

    # 附录
    L.append("<details>")
    L.append("<summary>附录 A · 评分明细（点击展开）</summary>")
    L.append("")
    L.append("| 赛事 | 确定性 | 时间 | 复用 | 现金 | 战略 | 摩擦 | 媒体扣分 | 总分 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in sorted(rows, key=lambda x: -x["total"]):
        L.append("| %s | %g | %g | %g | %g | %g | -%g | -%g | %g |" % (
            r["name"], r["certainty"], r["t"], r["r"], r["c"], r["s"],
            r["friction"], r["media_pen"], r["total"]))
    L.append("")
    L.append("</details>")
    L.append("")
    L.append("<details>")
    L.append("<summary>附录 B · 期望值榜（按 EV/小时，防止高奖金长窗口被确定性优先低估）</summary>")
    L.append("")
    L.append("> 确定性优先是一把尺子，不是唯一一把。下面按「期望现金 ÷ 投入小时」排序，")
    L.append("> 只要 EV/小时 ≥ 300 元且未出局，即使总分不到 50 也应进入排期区。")
    L.append("")
    L.append("| 赛事 | 期望现金 | 投入 | EV/小时 | 总分 | 判定 |")
    L.append("|---|---|---|---|---|---|")
    ev_rows = [r for r in rows if not r["vetoed"] and r["expected_cash"] > 0]
    for r in sorted(ev_rows, key=lambda x: -(x["expected_cash"] / max(x["hours"], 0.1))):
        evh = r["expected_cash"] / max(r["hours"], 0.1)
        flag = "排期" if evh >= 300 else ("—" if evh >= 100 else "低优先")
        L.append("| %s | %s | %gh | **¥%s/h** | %g | %s |" % (
            r["name"], fmt_money(r["expected_cash"]), r["hours"], "{:,.0f}".format(evh), r["total"], flag))
    if not ev_rows:
        L.append("| _无含现金回报的在窗项_ | — | — | — | — | — |")
    L.append("")
    L.append("</details>")
    L.append("")
    L.append("<details>")
    L.append("<summary>附录 D · 12 项必填字段门槛视图（决策表内条目）</summary>")
    L.append("")
    for r in table_order[: int((profile.get("output") or {}).get("max_decision_rows", 7))]:
        L.append("### %s" % r["name"])
        L.append("")
        L.append("| 字段 | 值 |")
        L.append("|---|---|")
        for key, label in REQUIRED_FIELDS:
            v = r["raw"].get(key)
            if v is None or v == NOT_VERIFIED or (isinstance(v, str) and not v.strip()):
                v = "**%s**" % NOT_VERIFIED
            elif key in ("deadline_registration", "deadline_submission"):
                v = str(v)[:16]
            else:
                v = str(v).replace("|", "/")
            L.append("| %s | %s |" % (label, v))
        if r["conflicts"]:
            L.append("| **截止口径冲突** | %s |" % "；".join(
                "%s〔%s，%s 级〕" % (c.get("value"), c.get("source"), c.get("tier")) for c in r["conflicts"]))
        L.append("| 兑现机制 | %s |" % str(r["payout"]).replace("|", "/"))
        if r["notes"]:
            L.append("")
            L.append("> 完整记录：%s" % r["notes"])
        L.append("")
    L.append("</details>")
    L.append("")
    L.append("<details>")
    L.append("<summary>附录 C · 假设声明</summary>")
    L.append("")
    for a in (profile.get("assumptions") or ["（无）"]):
        L.append("- " + a)
    soft = (profile.get("constraints") or {}).get("soft_penalty_note")
    if soft:
        L.append("- " + soft)
    L.append("")
    L.append("</details>")
    return "\n".join(L)


# ---------------------------------------------------------------- main

def main():
    p = argparse.ArgumentParser(description="确定性优先赛事评分与一屏简报")
    p.add_argument("file", help="contests.json 路径")
    p.add_argument("--today", help="基准日期 YYYY-MM-DD，默认今天")
    p.add_argument("--table-only", action="store_true", help="只输出决策表")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    p.add_argument("--id", type=int, help="只看某一条并给分解")
    p.add_argument("--explain", action="store_true", help="打印子分分解")
    p.add_argument("--out", help="写入文件")
    p.add_argument("--checked-at", help="检索时点文本，写入简报头")
    args = p.parse_args()

    today_dt = parse_dt(args.today) if args.today else datetime.now(CST)
    today = today_dt.strftime("%Y-%m-%d")

    data = load_json(args.file, {"items": []}) or {"items": []}
    items = data.get("items") if isinstance(data, dict) else data
    if not items:
        print("赛事库为空：%s" % args.file, file=sys.stderr)
        return 1

    profile = find_profile(args.file)
    rows = [evaluate(it, today_dt, profile) for it in items]

    if args.id is not None:
        sel = [r for r in rows if r["id"] == args.id]
        if not sel:
            print("未找到 id=%d" % args.id, file=sys.stderr)
            return 1
        r = sel[0]
        print("【%s】%s" % (r["id"], r["name"]))
        print("报名截止：%s ｜ 作品提交截止：%s ｜ 行动截止：%s（%s，剩 %s 天）"
              % (r["reg_dl"], r["sub_dl"], r["deadline"][:10] if r["deadline"] else NOT_VERIFIED,
                 r["deadline_type"], r["days"]))
        if r["deadline_note"]:
            print("截止说明：%s" % r["deadline_note"])
        for c in r["conflicts"]:
            print("  口径冲突：%s〔%s，%s 级〕" % (c.get("value"), c.get("source"), c.get("tier")))
        print("投入 %gh｜可用 %gh（%sx）｜排序桶 天数=%s 兑现=%s"
              % (r["hours"], r["avail"], r["ratio"], order_bucket(r), money_bucket(r)))
        print("确定性 %g —— %s" % (r["certainty"], r["certainty_basis"] or "未填写"))
        print("子分：时间 %g / 复用 %g / 现金 %g（期望现金 %s）/ 战略 %g"
              % (r["t"], r["r"], r["c"], fmt_money(r["expected_cash"]), r["s"]))
        print("扣分：摩擦 -%g / 媒体 -%g" % (r["friction"], r["media_pen"]))
        print("总分 %g → %s" % (r["total"], r["decision"]))
        print("排序理由：%s" % why_ranked(r))
        print("兑现机制：%s" % r["payout"])
        if r["missing_n"]:
            print("未核实字段 %d/12：%s" % (r["missing_n"], "、".join(r["missing_labels"])))
        if r["vetoed"]:
            print("门槛未过原因：%s" % r["veto_reason"])
        return 0

    if args.json:
        payload = {"today": today, "rows": rows}
        text = json.dumps(payload, ensure_ascii=False, indent=2)
    elif args.table_only:
        live = sorted([r for r in rows if not r["vetoed"]], key=sort_key)
        text = render_table(live)
    else:
        text = render_brief(rows, today, profile, {"checked_at": args.checked_at})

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
