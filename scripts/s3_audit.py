#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S3.4 质量抽检：分层 20 条，按 dead/ended/drift/unknown 四类核对。"""

import io
import json
import os
import re
import ssl
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import dates  # noqa: E402

SRC = os.path.join(ROOT, "data", "staging", "s3-normalized.json")
OUT = os.path.join(ROOT, "data", "staging", "s3-audited.json")
REPORT = os.path.join(ROOT, "outputs", "s34-audit-report.md")
ISSUES = os.path.join(ROOT, "outputs", "s3-issues.md")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
CTX = ssl._create_unverified_context()


def log_issue(text):
    with io.open(ISSUES, "a", encoding="utf-8", newline="\n") as f:
        f.write("- [S3.4] " + text + "\n")


def probe(it):
    url = str(it.get("url") or "")
    if not url.startswith("http"):
        return {"status": "unknown", "http": None, "title": "", "note": "无 URL"}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=12, context=CTX) as r:
            body = r.read(200000).decode("utf-8", "replace")
            m = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
            title = re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
            return {"status": "ok", "http": r.status, "title": title, "note": ""}
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 405, 429):
            return {"status": "blocked", "http": e.code, "title": "", "note": "WAF/登录墙"}
        return {"status": "dead", "http": e.code, "title": "", "note": "HTTP %d" % e.code}
    except Exception as e:  # noqa: BLE001
        return {"status": "unknown", "http": None, "title": "", "note": type(e).__name__}


def classify(it, p):
    name = re.sub(r"[\s\-_·—:：,，.。!！?？'\"“”‘’/\\|（）()]+", "", str(it.get("name") or ""))
    title = re.sub(r"[\s\-_·—:：,，.。!！?？'\"“”‘’/\\|（）()]+", "", p.get("title") or "")
    if p["status"] == "dead":
        return "dead"
    if p["status"] == "blocked":
        return "blocked"
    if p["status"] == "unknown":
        return "unknown"
    if not title:
        return "unknown"
    tokens = [name[i:i + 4] for i in range(max(0, len(name) - 3))]
    if name not in title and not any(tok and tok in title for tok in tokens):
        return "drift"
    # 已截止（按日期）
    act = dates.parse_dt(it.get("deadline_submission") or it.get("deadline_registration"))
    if act and act < dates.parse_dt("2026-11-30") and it.get("status") != "closed":
        return "ended"
    return "ok"


def main():
    led = json.load(io.open(SRC, encoding="utf-8"))
    items = led["items"]
    active = [it for it in items if it.get("status") not in ("closed", "excluded")]
    sample = []
    for g in ("S", "A", "B", "C"):
        cand = [it for it in active if it.get("grade") == g]
        sample += cand[:5]
    if len(sample) < 20:
        sample += [it for it in active if it not in sample][: 20 - len(sample)]
    sample = sample[:20]
    with ThreadPoolExecutor(max_workers=8) as ex:
        probes = list(ex.map(probe, sample))
    rows = []
    for it, p in zip(sample, probes):
        verdict = classify(it, p)
        rows.append((it, p, verdict))
        if verdict == "dead":
            it["status"] = "pending"
            it["notes"] = (it.get("notes") or "") + "｜URL 不可达，待核"
        elif verdict == "drift":
            it["notes"] = (it.get("notes") or "") + "｜⚠️ 页面标题与名称不一致，待核"
        elif verdict == "ended":
            it["status"] = "closed"
    bad = sum(1 for _, _, v in rows if v != "ok")
    if bad:
        for it, p, v in rows:
            if v != "ok":
                log_issue("%s：%s（%s）" % (v, str(it.get("name"))[:32], p.get("note") or p.get("http")))
    tmp = OUT + ".tmp"
    json.dump(led, io.open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    os.replace(tmp, OUT)
    lines = ["# S3.4 质量抽检报告", "",
             "- 抽样 20 条；异常 **%d 条（%.0f%%）**" % (bad, bad * 100.0 / 20), "",
             "| # | 名称 | 档位 | 结论 | 备注 |", "|---|---|---|---|---|"]
    for i, (it, p, v) in enumerate(rows, 1):
        lines.append("| %d | %s | %s | %s | %s |" % (
            i, str(it.get("name"))[:28], it.get("grade"), v, (p.get("note") or p.get("title") or "")[:36]))
    text = "\n".join(lines) + "\n"
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
