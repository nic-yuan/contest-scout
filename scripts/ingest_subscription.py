#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""订阅/数据层导入：AI 赛事雷达（GitHub data.js / manual.json）与人工 JSON。

用法：
  python scripts/ingest_subscription.py --source ai-radar --date 2026-11-30
  python scripts/ingest_subscription.py --source manual
  python scripts/ingest_subscription.py --source file --file data/subscriptions/competehub.json
  python scripts/ingest_subscription.py --source hackathon-finder   # 打印人工步骤
"""

import argparse
import base64
import json
import os
import re
import sys
import urllib.request
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

REPO = "ye4wzp/ai-contest-radar"
GH = "https://api.github.com/repos/%s/contents/data/" % REPO
UA = "Mozilla/5.0 contest-scout/0.1"


def http_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def gh_text(name):
    d = http_json(GH + name + "?ref=main")
    raw = base64.b64decode(d["content"]).decode("utf-8", "replace")
    return raw


def parse_data_js(raw):
    i = raw.find("__DATA__")
    if i < 0:
        raise ValueError("data.js 中没有 __DATA__")
    j = raw.find("{", i)
    obj, _ = json.JSONDecoder().raw_decode(raw[j:])
    return obj


def parse_money(text):
    if not text:
        return None
    s = str(text).replace(",", "")
    vals = []
    for m in re.finditer(r"([0-9.]+)\s*(亿|万|元)", s):
        n = float(m.group(1))
        n *= {"亿": 1e8, "万": 1e4, "元": 1}.get(m.group(2), 1)
        vals.append(n)
    return max(vals) if vals else None


def subkind(type_text):
    t = str(type_text or "")
    if any(k in t for k in ("黑客", "hackathon", "Hackathon")):
        return "hackathon"
    if any(k in t for k in ("数据", "算法")):
        return "algorithm"
    if any(k in t for k in ("创意", "设计", "视频", "短剧", "内容")):
        return "design"
    return "algorithm"


def map_item(c, source_label, date):
    name = (c.get("name") or c.get("title") or "").strip()
    if not name:
        return None
    url = c.get("official_url") or c.get("url") or ""
    cash = parse_money(c.get("prize"))
    tags = c.get("tags") or []
    return {
        "name": name,
        "organizer": c.get("organizer") or "",
        "organizer_type": "community",
        "kind": "race",
        "subkind": subkind(c.get("type")),
        "url": url,
        "cash_max": cash,
        "currency": "CNY",
        "cash_structure_text": ("订阅源 prize 原文：%s" % c.get("prize")) if c.get("prize") else "订阅源未给金额",
        "deadline_registration": c.get("start") or None,
        "deadline_submission": c.get("deadline") or c.get("end") or None,
        "eligibility": "订阅源条目；资格以官方页为准",
        "gates": [],
        "hours": None,
        "evidence_tier": "C",
        "source_url": "https://github.com/%s" % REPO,
        "notes": "订阅源（C 级线索）：%s；type=%s；city=%s；tags=%s"
                 % (source_label, c.get("type"), c.get("city"),
                    "/".join(tags[:4]) if isinstance(tags, list) else ""),
        "facts": [
            {"field": "name", "value": name, "tier": "C",
             "source": source_label, "checked_at": date},
            {"field": "prize", "value": str(c.get("prize")), "tier": "C",
             "source": source_label, "checked_at": date},
        ],
    }


def write_findings(items, out_dir, date, source_id, source_name, url):
    os.makedirs(out_dir, exist_ok=True)
    payload = {
        "group": source_id,
        "swept_at": date,
        "items": items,
        "sources_checked": [{"name": source_name, "url": url, "status":
                             "scanned" if items else "empty",
                             "found": len(items), "checked_at": date, "note": "订阅触发"}],
        "rejected": [],
    }
    path = os.path.join(out_dir, "%s.json" % source_id)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("写入 %s：%d 条" % (path, len(items)))
    return path


def main():
    p = argparse.ArgumentParser(description="订阅/数据层导入")
    p.add_argument("--source", required=True,
                   choices=["ai-radar", "manual", "file", "hackathon-finder", "competehub"])
    p.add_argument("--file", help="--source file 时的 JSON 路径")
    p.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"))
    p.add_argument("--out", default=None, help="输出目录（默认 data/raw/<date>）")
    p.add_argument("--limit", type=int, default=200)
    args = p.parse_args()
    out_dir = args.out or os.path.join("data", "raw", args.date)

    if args.source == "hackathon-finder":
        print("Hackathon Finder（Apify）需要 API token：\n"
              "1) 在 Apify 运行 alabaster_estate_eo8/hackathon-finder\n"
              "2) 导出 dataset 为 JSON\n"
              "3) 转成 data/subscriptions/*.json（字段 name/organizer/official_url/prize/start/deadline）\n"
              "4) python scripts/ingest_subscription.py --source file --file <文件>")
        return 0
    if args.source == "competehub":
        print("CompeteHub 周报为邮件订阅，无公开 API：\n"
              "1) 订阅 competehub.dev 周报\n"
              "2) 把新增赛事手动整理成 data/subscriptions/competehub-<date>.json\n"
              "3) python scripts/ingest_subscription.py --source file --file <文件>\n"
              "参考格式见 data/subscriptions/template.json")
        return 0

    if args.source == "ai-radar":
        obj = parse_data_js(gh_text("data.js"))
        comps = obj.get("competitions") or []
        items = [x for x in (map_item(c, "AI 赛事雷达 data.js", args.date) for c in comps) if x]
        return 0 if write_findings(items[: args.limit], out_dir, args.date,
                                   "ai-radar", "AI 赛事雷达（GitHub data.js）",
                                   "https://github.com/%s" % REPO) else 1
    if args.source == "manual":
        comps = json.loads(gh_text("manual.json"))
        items = [x for x in (map_item(c, "AI 赛事雷达 manual.json", args.date) for c in comps) if x]
        return 0 if write_findings(items[: args.limit], out_dir, args.date,
                                   "ai-radar-manual", "AI 赛事雷达（manual.json）",
                                   "https://github.com/%s" % REPO) else 1
    # --source file：人工/第三方导出的 JSON 列表
    if not args.file or not os.path.exists(args.file):
        print("[错误] --source file 需要存在的 --file", file=sys.stderr)
        return 1
    with open(args.file, encoding="utf-8") as f:
        comps = json.load(f)
    if isinstance(comps, dict):
        comps = comps.get("competitions") or comps.get("items") or []
    items = [x for x in (map_item(c, "人工订阅文件", args.date) for c in comps) if x]
    name = os.path.basename(args.file)
    return 0 if write_findings(items[: args.limit], out_dir, args.date,
                               "sub-" + re.sub(r"\W+", "-", name)[:20], name, args.file) else 1


if __name__ == "__main__":
    sys.exit(main())
