#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""源 URL 可达性检查：批量 GET，报告状态；用于补源后验收，防止编造/死链。

用法：
  python scripts/check_sources.py            # 检查 enabled 且有 url 的源
  python scripts/check_sources.py --all      # 含 disabled
  python scripts/check_sources.py --json out.json
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"


def probe(row):
    url = row.get("url") or ""
    if not url.startswith("http"):
        return {"id": row.get("id"), "url": url, "status": "no-url", "note": ""}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=10) as r:
            return {"id": row.get("id"), "url": url, "status": r.status, "note": ""}
    except urllib.error.HTTPError as e:
        return {"id": row.get("id"), "url": url, "status": e.code, "note": "HTTPError"}
    except Exception as e:  # noqa: BLE001
        return {"id": row.get("id"), "url": url, "status": "ERR", "note": type(e).__name__}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--file", default="data/sources.json")
    p.add_argument("--all", action="store_true")
    p.add_argument("--json", default=None)
    p.add_argument("--workers", type=int, default=12)
    args = p.parse_args()
    with open(args.file, encoding="utf-8") as f:
        data = json.load(f)
    rows = [s for s in data.get("sources") or []
            if (args.all or s.get("enabled", True))]
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        results = list(ex.map(probe, rows))
    ok = [r for r in results if isinstance(r["status"], int) and 200 <= r["status"] < 400]
    bad = [r for r in results if r not in ok]
    print("检查 %d 源：可达 %d ｜ 异常 %d" % (len(results), len(ok), len(bad)))
    for r in bad[:30]:
        print("  %-28s %-6s %s %s" % (r["id"], r["status"], r["url"][:60], r["note"]))
    if args.json:
        with open(args.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
            f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
