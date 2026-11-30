#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""采集器：按源表分派 adapter，输出与 bank --import-findings 兼容的 findings。

用法：
  python scripts/collect.py --dry-run
  python scripts/collect.py --source openatom,datafountain
  python scripts/collect.py --group S
  python scripts/collect.py --all --date 2026-12-01
  python scripts/collect.py --source openatom --fixture tests/fixtures
"""

import argparse
import json
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from adapters import get_adapter  # noqa: E402
from adapters.base import today  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def select(sources, args):
    enabled = [s for s in sources if s.get("enabled", True)]
    if args.source:
        want = {x.strip() for x in args.source.split(",") if x.strip()}
        unknown = want - {s["id"] for s in sources}
        if unknown:
            print("[警告] 未在源表中找到：%s" % "、".join(sorted(unknown)))
        return [s for s in enabled if s["id"] in want]
    if args.group:
        tiers = {x.strip().upper() for x in args.group.split(",")}
        return [s for s in enabled if s.get("tier") in tiers]
    return enabled


def default_limit(source):
    return 200 if source.get("access_method") == "api" else 50


def update_coverage(source, status, found, note, date):
    path = os.path.join("data", "coverage.json")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        cov = json.load(f)
    by_id = {s.get("id"): s for s in cov.get("sources") or []}
    row = by_id.get(source["id"])
    if row is None:
        row = {"id": source["id"], "name": source.get("name", ""),
               "kinds": source.get("kinds") or [], "type": source.get("type", ""),
               "url": source.get("url", ""),
               "cadence_days": source.get("cadence_days", 7)}
        cov.setdefault("sources", []).append(row)
    row["last_checked"] = date
    row["found_last"] = found
    row["note"] = status if not note else "%s｜%s" % (status, note[:80])
    cov["updated_at"] = date
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(cov, f, ensure_ascii=False, indent=2)
        f.write("\n")


def main():
    p = argparse.ArgumentParser(description="contest-scout 采集器（S1.2）")
    p.add_argument("--sources", default=os.path.join("data", "sources.json"))
    p.add_argument("--source", help="逗号分隔的源 id")
    p.add_argument("--group", help="按 tier 选择：S / A / B / C，可逗号")
    p.add_argument("--all", action="store_true", help="全部启用的源")
    p.add_argument("--date", default=today(), help="采集日期（默认今天）")
    p.add_argument("--out", default=None, help="输出目录（默认 data/raw/<date>）")
    p.add_argument("--fixture", default=None, help="离线 fixture 目录（测试用）")
    p.add_argument("--limit", type=int, default=None, help="单源最多条目（默认 API 200 / 其他 50）")
    p.add_argument("--timeout", type=int, default=15)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-coverage", action="store_true", help="不回写覆盖台账")
    p.add_argument("--strict", action="store_true", help="有 error/blocked 时返回 2")
    args = p.parse_args()

    if not (args.source or args.group or args.all):
        print("[错误] 至少给 --source / --group / --all 之一", file=sys.stderr)
        return 1
    data = load_json(args.sources)
    targets = select(data.get("sources") or [], args)
    out_dir = args.out or os.path.join("data", "raw", args.date)

    if args.dry_run:
        print("| 源 | tier | access | parser | 将执行 |")
        print("|---|---|---|---|---|")
        for s in targets:
            cls = get_adapter(s)
            print("| %s | %s | %s | %s | %s |"
                  % (s["id"], s.get("tier"), s.get("access_method"),
                     s.get("parser") or "-",
                     "adapter" if cls else "跳过（无 adapter）"))
        print("\n共 %d 个源；其中 %d 个有 adapter。"
              % (len(targets), sum(1 for s in targets if get_adapter(s))))
        return 0

    if not args.fixture:
        os.makedirs(out_dir, exist_ok=True)
    rows = []
    for s in targets:
        cls = get_adapter(s)
        if not cls:
            rows.append({"id": s["id"], "status": "no_adapter", "items": 0, "note": ""})
            continue
        adapter = cls(s, fixture_dir=args.fixture, timeout=args.timeout,
                      limit=(args.limit or default_limit(s)), date=args.date)
        payload, err_status, err_note = adapter.run()
        if payload is None:
            payload = {"group": s["id"], "swept_at": args.date, "items": [],
                       "sources_checked": [adapter.checked(err_status, 0, err_note or "")],
                       "rejected": []}
            status = err_status
        else:
            sc = (payload.get("sources_checked") or [{}])[0]
            status = sc.get("status") or "scanned"
        path = os.path.join(out_dir, "%s.json" % s["id"])
        if not args.fixture:  # fixture 模式也写，便于测试检查
            pass
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.write("\n")
        note = (payload.get("sources_checked") or [{}])[0].get("note", "")
        rows.append({"id": s["id"], "status": status,
                     "items": len(payload.get("items") or []),
                     "note": note})
        if not args.no_coverage:
            update_coverage(s, status, len(payload.get("items") or []), note, args.date)

    summary = {"date": args.date, "out": out_dir, "sources": rows,
               "written_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
    os.makedirs(os.path.join("data", "raw"), exist_ok=True)
    with open(os.path.join("data", "raw", "_last_run.json"), "w",
              encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print("| 源 | 状态 | 条目 | 备注 |")
    print("|---|---|---|---|")
    for r in rows:
        print("| %s | %s | %d | %s |" % (r["id"], r["status"], r["items"], r["note"][:60]))
    ok = sum(1 for r in rows if r["status"] in ("scanned", "empty"))
    print("\n完成：%d 源，成功/空 %d，跳过 %d，错误 %d ｜ 输出 %s"
          % (len(rows), ok,
             sum(1 for r in rows if r["status"] == "no_adapter"),
             sum(1 for r in rows if r["status"] in ("error", "blocked")), out_dir))
    if args.strict and any(r["status"] in ("error", "blocked") for r in rows):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
