#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cash-races · 日期工具：解析、双截止、窗口分桶、可用工时。纯函数。
时区固定 GMT+8（常驻杭州），不随机器漂移。
"""

import re
from datetime import datetime, timedelta, timezone

CST = timezone(timedelta(hours=8))
NOT_VERIFIED = "未核实"


def parse_dt(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s or s == NOT_VERIFIED:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00").replace(" ", "T"))
    except ValueError:
        m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
        if not m:
            return None
        try:
            dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=CST)


def days_left(dt, today):
    if dt is None or today is None:
        return None
    return (dt.date() - today.date()).days


def resolve_deadlines(item):
    """(报名截止, 交付截止, 行动截止, 类型, 说明)。单一日期不擅自认定是报名还是交付。"""
    reg = parse_dt(item.get("deadline_registration"))
    sub = parse_dt(item.get("deadline_submission"))
    legacy = parse_dt(item.get("deadline"))
    note = item.get("deadline_note", "")
    if reg and sub:
        if reg.date() == sub.date():
            return reg, sub, reg, "报名与交付同日", note
        return reg, sub, (reg if reg < sub else sub), \
            ("报名/接单截止" if reg < sub else "交付/提交截止"), note
    if sub:
        return None, sub, sub, "交付/提交截止", note
    if reg:
        return reg, None, reg, "报名/接单截止", note
    if legacy:
        return None, None, legacy, "单一截止日（未区分报名/交付）", note
    return None, None, None, "未核实", note


def window_bucket(days, perennial=False):
    if perennial:
        return 7
    if days is None:
        return 5
    if days < 0:
        return 6
    if days <= 3:
        return 0
    if days <= 7:
        return 1
    if days <= 14:
        return 2
    if days <= 30:
        return 3
    return 4


WINDOW_LABELS = {0: "≤3天", 1: "≤7天", 2: "≤14天", 3: "≤30天",
                 4: ">30天", 5: "未核实", 6: "已过期", 7: "常设"}


def urgency(days, perennial=False):
    if perennial:
        return "♾"
    if days is None:
        return "⬜"
    if days < 0:
        return "⛔"
    if days <= 3:
        return "🔴"
    if days <= 7:
        return "🟠"
    if days <= 14:
        return "🟡"
    return "⚪"


def available_hours(days, hours_per_week, today_hours_left=2.0):
    if days is None or days < 0:
        return 0.0
    return max(float(today_hours_left or 0), (days / 7.0) * float(hours_per_week or 0))


def human_days(days, perennial=False):
    if perennial:
        return "常设"
    if days is None:
        return "未核实"
    if days < 0:
        return "已过期 %d 天" % (-days)
    return "剩 %d 天" % days
