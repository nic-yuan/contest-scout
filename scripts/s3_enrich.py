#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S3.2 字段补齐（规则档 v2）：现金/兑现/工时/截止/入口。

截止日期只从「明确字段」或「关键词上下文」抽取，避免误抓成立日期等。
"""

import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATE = os.environ.get("CS_DATE", "2026-11-30")
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import dates  # noqa: E402
import schema  # noqa: E402

SRC = os.path.join(ROOT, "data", "staging", "s3-merged.json")
OUT = os.path.join(ROOT, "data", "staging", "s3-enriched.json")
QUEUE = os.path.join(ROOT, "data", "staging", "s3-enrich-queue.json")
REPORT = os.path.join(ROOT, "outputs", "s32-enrich-report.md")

MISSING = {None, "", "未核实", "未知", "待核", "N/A", "-"}
DATE_RE = re.compile(r"(20\d{2})[-/年](\d{1,2})[-/月](\d{1,2})")
REG_KW = ("报名", "申请", "接单", "注册", "截至", "截止")
SUB_KW = ("提交", "交付", "作品", "截止", "截至", "结束", "开放至")


def empty(v):
    return v in MISSING or (isinstance(v, str) and v.strip() in MISSING)


def valid_date(s):
    d = dates.parse_dt(str(s) if s is not None else "")
    if d and 2026 <= d.year <= 2028:
        return d.strftime("%Y-%m-%dT%H:%M")
    return None


def money(text):
    if not text:
        return None
    s = str(text).replace(",", "")
    vals = []
    for m in re.finditer(r"([0-9.]+)\s*(亿|万|元)", s):
        vals.append(float(m.group(1)) * {"亿": 1e8, "万": 1e4, "元": 1}[m.group(2)])
    return max(vals) if vals else None


def text_of(it):
    parts = [it.get("cash_structure_text"), it.get("notes"), it.get("eligibility"),
             it.get("description")]
    return " ".join(str(x) for x in parts if x)


def context_dates(text, kws):
    out = []
    for m in DATE_RE.finditer(text):
        ctx = text[max(0, m.start() - 25):m.end() + 25]
        if any(k in ctx for k in kws):
            out.append(valid_date(m.group(0)))
    return [x for x in out if x]


def fact_date(it, fields):
    for f in it.get("facts") or []:
        if not isinstance(f, dict):
            continue
        if str(f.get("field")) in fields:
            v = valid_date(f.get("value"))
            if v:
                return v
    return None


def guess_hours(it):
    t = text_of(it)
    if any(k in t for k in ("部署", "可运行", "原型", "整机", "硬件", "现场")):
        return 40
    if any(k in t for k in ("论文", "报告", "方案", "计划书")):
        return 12
    if any(k in t for k in ("视频", "短剧", "影像", "剧本", "动画")):
        return 16
    return {"race": 20, "grant": 30, "bounty": 8, "creator": 4}.get(it.get("kind"), 20)


def main():
    led = json.load(io.open(SRC, encoding="utf-8"))
    items = led["items"]
    stats = {"cash": 0, "payout": 0, "hours": 0, "reg": 0, "sub": 0, "url": 0}
    queue = []
    for it in items:
        t = text_of(it)
        # 只清理明显占位（>2028），保留历史截止（S3.3 再判 closed）
        for k in ("deadline_submission", "deadline_registration"):
            v = it.get(k)
            if v:
                d0 = dates.parse_dt(str(v))
                if d0 and d0.year > 2028:
                    it[k] = None
                    it["notes"] = (it.get("notes") or "") + "｜截止日期疑似占位，已置空待核"
        # 现金
        if empty(it.get("cash_max")):
            v = money(it.get("cash_structure_text")) or money(t)
            if v:
                it["cash_max"] = v
                it["currency"] = it.get("currency") or "CNY"
                it["grade"] = schema.grade_for_cash(v, it.get("currency") or "CNY")
                stats["cash"] += 1
        # 兑现方式（按纯现金定义推定，标"推定"）
        if empty(it.get("payout")) and (it.get("cash_max") or 0) > 0:
            it["payout"] = "现金（可提现/转账；税前与发放节奏待核）"
            it.setdefault("facts", []).append(
                {"field": "payout", "value": it["payout"], "tier": it.get("evidence") or "C",
                 "source": "按 cash_max 纯现金定义推定", "checked_at": DATE})
            stats["payout"] += 1
        # 工时
        if empty(it.get("hours")):
            h = guess_hours(it)
            it["hours"] = h
            it.setdefault("facts", []).append(
                {"field": "hours", "value": str(h), "tier": "C",
                 "source": "规则估算（交付物类型）", "checked_at": DATE})
            stats["hours"] += 1
        # 截止：明确字段 → 关键词上下文 → facts 指定字段
        sub = valid_date(it.get("deadline")) or fact_date(
            it, ("endTime", "raceEndTime", "deadline_submission", "submission_period"))
        if empty(it.get("deadline_submission")):
            sub2 = (context_dates(t, SUB_KW) or [None])[-1] or sub
            if sub2:
                it["deadline_submission"] = sub2
                stats["sub"] += 1
        if empty(it.get("deadline_registration")):
            reg = (context_dates(t, REG_KW) or [None])[0] or fact_date(
                it, ("signupEndTime", "deadline_registration"))
            if not reg and not empty(it.get("deadline_submission")):
                reg = it["deadline_submission"]
                it["notes"] = (it.get("notes") or "") + "｜报名截止按单一日期推定"
            if reg:
                it["deadline_registration"] = reg
                stats["reg"] += 1
        # 官方入口
        if not str(it.get("url") or "").startswith("http"):
            src = str(it.get("source_url") or "")
            if src.startswith("http"):
                it["url"] = src
                stats["url"] += 1
        miss = schema.missing_fields(it)
        if it.get("grade") in ("S", "A") and len(miss) >= 2:
            queue.append({"id": it.get("id"), "name": it.get("name"), "grade": it.get("grade"),
                          "url": it.get("url"), "missing": miss})
    json.dump(led, io.open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump({"date": DATE, "queue": queue},
              io.open(QUEUE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    tot = sum((len(schema.REQUIRED_FIELDS) - len(schema.missing_fields(it)))
              / len(schema.REQUIRED_FIELDS) for it in items)
    sa = [it for it in items if it.get("grade") in ("S", "A")]
    sat = sum((len(schema.REQUIRED_FIELDS) - len(schema.missing_fields(it)))
              / len(schema.REQUIRED_FIELDS) for it in sa)
    text = """# S3.2 字段补齐报告（规则档 v2）

- 输入/输出：%d 条
- 补齐：现金 %d ｜ 兑现方式 %d ｜ 工时 %d ｜ 交付截止 %d ｜ 报名截止 %d ｜ 入口 %d
- 整体完整度：**%.1f%%**
- S/A 完整度：**%.1f%%**（%d 条）
- 待人工/LLM 队列（S/A 缺 ≥2 字段）：**%d 条**
""" % (len(items), stats["cash"], stats["payout"], stats["hours"], stats["sub"],
       stats["reg"], stats["url"], tot / len(items) * 100,
       sat / max(len(sa), 1) * 100, len(sa), len(queue))
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
