#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cash-races · 单一事实源：机会形态、状态、现金档位、门槛目录、字段清单、校验。

目标只有一个：找「能拿到现金」的机会。
- 纯现金进主榜；准现金（e卡/代金券）单列，不折算、不进主榜；
- 其他非现金（场地/算力/股权/曝光）只做备注，不参与排序；
- 门槛全部折算成本，除非命中用户明确不接受的红线。

所有脚本只 import 本文件，禁止在别处重复定义。
"""

import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

VERSION = 5
NOT_VERIFIED = "未核实"

# ---------------------------------------------------------------- 机会形态
KINDS = ["race", "bounty", "grant", "creator"]
KIND_LABELS = {
    "race": "比赛/黑客松",
    "bounty": "悬赏/众包",
    "grant": "揭榜挂帅/课题",
    "creator": "平台创作激励",
}
KIND_NOTES = {
    "race": "名次奖/赛道奖；现金结构看奖项档位",
    "bounty": "按件计酬；现金 = 单价 × 可接件数",
    "grant": "经费制/攻关课题；现金 = 经费 × 命中概率",
    "creator": "按篇/按量结算；现金 = 单价 × 可交付量",
}

# ---------------------------------------------------------------- 主办方层级
ORGANIZER_TYPES = ["bigtech", "gov", "community", "overseas", "other"]
ORGANIZER_LABELS = {
    "bigtech": "大厂/平台", "gov": "政府·园区·事业单位",
    "community": "社区/媒体/聚合", "overseas": "海外", "other": "其他",
}

# ---------------------------------------------------------------- 状态
STATUSES = ["discovered", "watching", "verified", "pending", "registered",
            "submitted", "closed", "excluded"]
STATUS_LABELS = {
    "discovered": "待核实", "watching": "观察中", "verified": "已核实",
    "pending": "待核实（关键事实未取到）", "registered": "已报名/已接单",
    "submitted": "已提交/已交付", "closed": "已结束", "excluded": "已排除",
}
DEAD_STATUSES = {"closed", "excluded"}

# ---------------------------------------------------------------- 现金档位（票面）
GRADES = ["S", "A", "B", "C", "N"]
GRADE_BOUNDS = {"S": 100000, "A": 30000, "B": 10000, "C": 1}
GRADE_LABELS = {"S": "S ≥10万", "A": "A 3–10万", "B": "B 1–3万", "C": "C <1万", "N": "N 无现金"}
GRADE_HINT = {
    "S": "大厂主赛道 / 国家级赛事 / 大额课题",
    "A": "分赛道 / 地方赛事 / 行业专项",
    "B": "社区征集 / 平台激励 / 区级赛",
    "C": "小额悬赏 / 单点任务",
    "N": "无纯现金（准现金/资源/荣誉）",
}

FX_CNY = {"CNY": 1.0, "USD": 7.1, "EUR": 7.7, "HKD": 0.92, "JPY": 0.048, "GBP": 9.0,
          "KRW": 0.0052, "INR": 0.085, "TWD": 0.22}
CURRENCIES = list(FX_CNY)
CURRENCY_SYMBOL = {"CNY": "¥", "USD": "$", "EUR": "€", "HKD": "HK$", "JPY": "JP¥", "GBP": "£"}


def cny_value(amount, currency="CNY"):
    cur = (currency or "CNY").upper()
    try:
        return float(amount or 0) * float(FX_CNY.get(cur, 1.0))
    except (TypeError, ValueError):
        return 0.0


def grade_for_cash(cash, currency="CNY"):
    c = cny_value(cash, currency)
    if c >= GRADE_BOUNDS["S"]:
        return "S"
    if c >= GRADE_BOUNDS["A"]:
        return "A"
    if c >= GRADE_BOUNDS["B"]:
        return "B"
    if c >= GRADE_BOUNDS["C"]:
        return "C"
    return "N"


# ---------------------------------------------------------------- 期望现金模型
# ladder  : race  —— Σ(档位现金 × 落档概率)
# unit    : bounty/creator —— 单价 × 可交付量 × 被选中概率
# fixed   : grant —— 经费 × 命中概率
# legacy  : 从旧台账迁移，未按结构复算（必须复核）
EV_MODELS = ["ladder", "unit", "fixed", "legacy", "missing"]


def _num(v):
    try:
        f = float(v)
        return f
    except (TypeError, ValueError):
        return None


def compute_ev(item):
    """返回 (ev|None, model, 依据说明)。绝不使用「最高奖金 × 确定性」兜底。"""
    model = (item.get("ev_model") or "").lower()
    if model == "ladder":
        rows = item.get("cash_structure") or []
        if not rows:
            return None, "missing", "标为按档位估算，但 cash_structure 为空"
        total = 0.0
        for row in rows:
            amount = _num(row.get("amount"))
            prob = _num(row.get("prob"))
            if amount and prob is None:
                return None, "missing", "档位「%s」缺落档概率，不能算 EV" % row.get("tier", "?")
            total += (amount or 0) * (prob or 0)
        return round(total, 2), "ladder", item.get("ev_basis") or "Σ(档位现金 × 落档概率)"
    if model == "unit":
        price = _num(item.get("unit_price"))
        units = _num(item.get("units"))
        prob = _num(item.get("accept_prob")) or 1.0
        if price is None or units is None:
            return None, "missing", "按件计酬需 unit_price 与 units"
        return round(price * units * prob, 2), "unit", \
            item.get("ev_basis") or "单价 × 可交付量 × 被选中概率"
    if model == "fixed":
        amount = _num(item.get("grant_amount"))
        prob = _num(item.get("accept_prob"))
        if amount is None or prob is None:
            return None, "missing", "经费制需 grant_amount 与 accept_prob"
        return round(amount * prob, 2), "fixed", \
            item.get("ev_basis") or "经费 × 命中概率"
    if model == "legacy":
        if item.get("ev") is not None:
            return float(item.get("ev")), "legacy", item.get("ev_basis") or "旧台账迁移值，未按结构复算"
        return None, "missing", "legacy 但无值"
    return None, "missing", item.get("ev_basis") or "未登记现金结构"


# ---------------------------------------------------------------- 门槛
# 红线（用户明确不接受）：命中即出局，但保留在库
# 可化解：折算小时成本，进排序
GATES = {
    "entry_fee": {"label": "需缴报名费/参赛费", "severity": "hard", "cost_hours": 0,
                  "resolve": "付费参赛一律不做"},
    "voting_ranked": {"label": "纯拉票/点赞排名", "severity": "hard", "cost_hours": 0,
                      "resolve": "结果由传播渠道决定，投入不可控"},
    "on_camera_required": {"label": "要求出镜拍视频", "severity": "hard", "cost_hours": 0,
                           "resolve": "用户不出镜；附演示录屏只是扣分项，不在此列"},
    "sales_followup_required": {"label": "要求销售跟进/客户拓展", "severity": "hard", "cost_hours": 0,
                                "resolve": "用户不做销售"},
    "media_as_subject": {"label": "作品主体即视频/图像/设计", "severity": "hard", "cost_hours": 0,
                         "resolve": "评审对象是创意而非工程实现"},
    "student_only": {"label": "限在校生/教师", "severity": "hard", "cost_hours": 0,
                     "resolve": "非在校生，无合规路径"},
    "english_only": {"label": "需全英文提交", "severity": "hard", "cost_hours": 0,
                     "resolve": "不做英文提交；仅 S 档可另议翻译成本"},
    "region_excluded": {"label": "地区排除（不含中国大陆）", "severity": "hard", "cost_hours": 0,
                        "resolve": "无路径"},
    "invitation_only": {"label": "定邀制/需申请举办", "severity": "hard", "cost_hours": 0,
                        "resolve": "个人无法直接报名"},
    "qualification_required": {"label": "需行业资质/客户案例", "severity": "hard", "cost_hours": 0,
                               "resolve": "无资质无案例，短期无法达成"},
    "age_limit": {"label": "有年龄限制", "severity": "hard", "cost_hours": 0,
                  "resolve": "核门槛年龄"},
    "team_mandatory_multi": {"label": "强制多人组队", "severity": "convertible", "cost_hours": 12,
                             "resolve": "2–3 人临时组队（找人+分工）；>3 人视为硬阻"},
    "onsite_required": {"label": "需线下决赛/路演", "severity": "convertible", "cost_hours": 24,
                        "resolve": "按 2 天脱产 + 差旅计；S/A 档列「成本待你拍板」，其余默认不做"},
    "business_license": {"label": "需企业主体", "severity": "convertible", "cost_hours": 2,
                         "resolve": "用现有公司主体（注册资本 10 万）；核注册时间/行业/对公账户"},
    "registered_capital": {"label": "有注册资金门槛", "severity": "convertible", "cost_hours": 4,
                           "resolve": "≤10 万可行；超过视为硬阻"},
    "deposit_required": {"label": "需缴保证金", "severity": "convertible", "cost_hours": 2,
                         "resolve": "核金额/退还条件/占用周期"},
    "proprietary_stack": {"label": "绑定指定技术栈/平台", "severity": "convertible", "cost_hours": 16,
                          "resolve": "迁移/学习成本"},
    "open_source_required": {"label": "要求开源", "severity": "convertible", "cost_hours": 2,
                             "resolve": "脱敏开源外壳"},
    "ip_assignment": {"label": "获奖 IP 归主办方", "severity": "unknown", "cost_hours": 0,
                      "resolve": "读细则确认是否只授使用权"},
    "delivery_penalty": {"label": "交付延期有罚则", "severity": "unknown", "cost_hours": 0,
                         "resolve": "悬赏/课题常见；确认违约条款"},
}
GATE_CODES = list(GATES.keys())
HARD_GATES = {k for k, v in GATES.items() if v["severity"] == "hard"}
CONVERTIBLE_GATES = {k for k, v in GATES.items() if v["severity"] == "convertible"}
# 用户红线：导入/登记时不允许被降级成可化解
HARD_LINE_GATES = {
    "entry_fee", "voting_ranked", "on_camera_required", "media_as_subject",
    "sales_followup_required", "student_only", "english_only", "region_excluded",
    "invitation_only", "age_limit",
}

# ---------------------------------------------------------------- 必填字段（12 项）
REQUIRED_FIELDS = [
    ("name", "机会全称"),
    ("organizer", "主办方/发布方"),
    ("kind", "机会形态"),
    ("cash_max", "单笔最高现金"),
    ("cash_structure", "现金结构"),
    ("payout", "兑现方式"),
    ("deadline_registration", "报名/接单截止"),
    ("deadline_submission", "交付/提交截止"),
    ("eligibility", "资格门槛原文摘要"),
    ("hours", "预估投入小时"),
    ("url", "官方入口"),
    ("evidence", "证据等级（A/B/C/D）"),
]
BASIS_FIELDS = [
    ("ev", "期望现金有结构依据"),
    ("payout", "兑现方式写明"),
    ("structure", "现金结构写明"),
    ("gates", "门槛已核（无 unknown）"),
]
EVIDENCE_TIERS = ["A", "B", "C", "D"]
KIND_ALIASES = {
    "review": "grant", "subsidy": "grant", "funding": "grant",
    "hackathon": "race", "competition": "race", "contest": "race",
    "essay": "creator", "writing": "creator", "article": "creator",
    "bugbounty": "bounty", "crowd": "bounty",
}
SEVERITIES = ("hard", "convertible", "unknown")


def canonical_kind(kind):
    k = (kind or "race").strip().lower()
    return KIND_ALIASES.get(k, k if k in KINDS else "race")


def normalize_severity(sev, gate_code):
    base = GATES.get(canonical_gate(gate_code) or "", {})
    s = (sev or "").strip().lower()
    if s in SEVERITIES:
        return s
    return base.get("severity", "unknown")


EVERGREEN_HINTS = ("长期", "滚动", "常设", "常年", "全年", "随时", "常态化", "长期受理",
                   "rolling", "每月", "每期", "perpetual")


def looks_evergreen(text):
    t = str(text or "")
    return any(h in t for h in EVERGREEN_HINTS)


GATE_ALIASES = {
    "org_qualification": "qualification_required",
    "english_only_submission": "english_only",
    "deposit_required": "deposit_required",
}


def canonical_gate(code):
    code = GATE_ALIASES.get(code, code)
    return code if code in GATES else None


def gate_entry(g):
    """把 dict 或字符串统一成门槛对象；未知码返回 None。

    字符串支持：code / code:severity / code:severity:cost / code(24h) / code:convertible(24h)
    """
    resolve = None
    if isinstance(g, dict):
        code = canonical_gate(g.get("gate"))
        sev, cost = g.get("severity"), g.get("cost_hours")
        resolve = g.get("resolve")
    else:
        s = str(g).strip()
        m = re.search(r"\(([\d.]+)\s*h?\)", s)
        paren_cost = float(m.group(1)) if m else None
        main = s.split("(")[0]
        bits = [b.strip() for b in main.split(":")]
        code = canonical_gate(bits[0]) if bits and bits[0] else None
        sev = bits[1] if len(bits) > 1 and bits[1] else None
        try:
            cost = float(bits[2]) if len(bits) > 2 and bits[2] else paren_cost
        except ValueError:
            cost = paren_cost
    if not code:
        return None
    base = GATES[code]
    return {"gate": code, "severity": normalize_severity(sev, code),
            "resolve": resolve or base["resolve"],
            "cost_hours": base["cost_hours"] if cost is None else cost}

MEDIA_PENALTY = {"none": 0.0, "video": 8.0, "image": 4.0}
MEDIA_NEEDS = list(MEDIA_PENALTY.keys())


def _missing(v):
    return v is None or v == NOT_VERIFIED or (isinstance(v, str) and not v.strip())


def missing_fields(item):
    return [label for key, label in REQUIRED_FIELDS if _missing(item.get(key))]


def basis_status(item):
    ev = item.get("ev")
    return {
        "ev": ev is not None and (item.get("ev_model") or "") in ("ladder", "unit", "fixed"),
        "payout": not _missing(item.get("payout")),
        "structure": bool(item.get("cash_structure") or item.get("unit_price") is not None
                          or item.get("grant_amount") is not None),
        "gates": not any(g.get("severity") == "unknown" for g in (item.get("gates") or [])),
    }


def validate_item(item, idx=None):
    probs = []

    def err(m):
        probs.append(("E", m))

    def warn(m):
        probs.append(("W", m))

    tag = "#%s %s" % (item.get("id", idx), str(item.get("name", ""))[:24])
    if not isinstance(item.get("id"), int):
        err("%s：缺少数值 id" % tag)
    for k in ("name", "organizer"):
        v = item.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            err("%s：%s 为空（写「未核实」，不要留空）" % (tag, k))
        elif k == "name" and v == NOT_VERIFIED:
            err("%s：机会全称不能是「未核实」" % tag)
    if item.get("kind") not in KINDS:
        err("%s：非法 kind=%r（可选 %s）" % (tag, item.get("kind"), "、".join(KINDS)))
    if item.get("organizer_type") not in ORGANIZER_TYPES:
        err("%s：非法 organizer_type=%r（可选 %s）"
            % (tag, item.get("organizer_type"), "、".join(ORGANIZER_TYPES)))
    if item.get("status") not in STATUSES:
        err("%s：非法 status=%r" % (tag, item.get("status")))
    if item.get("currency") not in CURRENCIES:
        err("%s：非法 currency=%r" % (tag, item.get("currency")))
    if item.get("grade") not in GRADES:
        err("%s：非法 grade=%r" % (tag, item.get("grade")))
    elif item.get("grade") != grade_for_cash(item.get("cash_max"), item.get("currency", "CNY")):
        err("%s：grade=%s 与 cash_max=%s %s 推导的 %s 不一致"
            % (tag, item.get("grade"), item.get("cash_max"), item.get("currency", "CNY"),
               grade_for_cash(item.get("cash_max"), item.get("currency", "CNY"))))
    if item.get("ev_model") not in EV_MODELS:
        err("%s：非法 ev_model=%r" % (tag, item.get("ev_model")))
    if item.get("evidence") not in EVIDENCE_TIERS and item.get("evidence") != NOT_VERIFIED:
        err("%s：非法 evidence=%r（A/B/C/D 或未核实）" % (tag, item.get("evidence")))
    for row in item.get("cash_structure") or []:
        if "amount" not in row:
            err("%s：cash_structure 条目缺 amount：%r" % (tag, row))
    for g in item.get("gates") or []:
        if not gate_entry(g):
            err("%s：未知门槛码 %r（见 scripts/schema.py；别名已支持）" % (tag, g))
    if item.get("media_need") not in MEDIA_NEEDS:
        err("%s：非法 media_need=%r" % (tag, item.get("media_need")))
    detail = str(item.get("cash_structure_text") or "")
    if item.get("currency", "CNY") == "CNY" and ("$" in detail or "USD" in detail.upper()):
        warn("%s：现金结构出现美元但 currency=CNY，核对币种" % tag)
    if item.get("ev_model") == "legacy":
        warn("%s：EV 为迁移值，需按现金结构复核后改 ev_model=ladder/unit/fixed" % tag)
    if item.get("kind") in ("bounty", "creator") and item.get("ev_model") == "missing":
        warn("%s：%s 类机会应登记 unit_price/units 才能算 EV" % (
            tag, KIND_LABELS.get(item.get("kind"), item.get("kind"))))
    return probs


def validate_library(data):
    items = data.get("items") if isinstance(data, dict) else data
    errs, warns, ids = [], [], {}
    for i, it in enumerate(items):
        for level, msg in validate_item(it, i):
            (errs if level == "E" else warns).append(msg)
        ids[it.get("id")] = ids.get(it.get("id"), 0) + 1
    for idv, n in ids.items():
        if n > 1:
            errs.append("重复 id=%r 出现 %d 次" % (idv, n))
    return errs, warns


def main():
    import argparse
    import json
    import os

    p = argparse.ArgumentParser(description="cash-races schema 校验")
    p.add_argument("file", nargs="?", default="data/deals.json")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args()
    if not os.path.exists(args.file):
        print("[错误] 文件不存在：%s" % args.file, file=sys.stderr)
        return 1
    with open(args.file, "r", encoding="utf-8") as f:
        data = json.load(f)
    errs, warns = validate_library(data)
    items = data.get("items") if isinstance(data, dict) else data
    print("schema v%s ｜ 条目 %d ｜ 错误 %d ｜ 警告 %d"
          % (data.get("version", "?"), len(items), len(errs), len(warns)))
    for m in errs:
        print("  [E] " + m)
    if not args.quiet:
        for m in warns:
            print("  [W] " + m)
    return 0 if not errs else 2


if __name__ == "__main__":
    sys.exit(main())
