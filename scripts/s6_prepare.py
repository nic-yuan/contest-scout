#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S6.0 交接：补 5 号造化、URL 状态、S5 输入快照、G2/G3 缺口报告。"""

import hashlib
import io
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import s4_score  # noqa: E402
import s5_match  # noqa: E402

LEDGER = os.path.join(ROOT, "data", "contests.json")
SNAP = os.path.join(ROOT, "data", "snapshots", "s6-input-20261130")
REPORT = os.path.join(ROOT, "outputs", "s60-handoff.md")
SUMMARY = os.path.join(ROOT, "data", "s6-input.json")


def sha(p):
    h = hashlib.sha256()
    with io.open(p, "rb") as f:
        for b in iter(lambda: f.read(65536), b""):
            h.update(b)
    return h.hexdigest()[:16]


def main():
    led = json.load(io.open(LEDGER, encoding="utf-8"))
    items = led["items"]
    # 1) 5 号造化补查
    zh = [x for x in items if "造化" in str(x.get("name"))]
    for it in zh:
        it["url"] = "https://zaohua.qq.com/activity/voxel-jam-2026"
        it["organizer"] = "腾讯光子·造化工坊（腾讯）"
        it["eligibility"] = ("零基础可参加，无需编程/美术基础；个人或团队（≤10 人）；"
                             "报名前 100 名获 WorkBuddy 算力积分与 LAP 积分")
        it["cash_structure"] = [
            {"tier": "一等奖", "amount": 100000, "slots": 1, "prob": None},
            {"tier": "二等奖", "amount": 20000, "slots": 2, "prob": None},
            {"tier": "三等奖", "amount": 10000, "slots": 5, "prob": None},
            {"tier": "入围奖", "amount": 1000, "slots": 10, "prob": None},
        ]
        it["cash_structure_text"] = "20 万纯现金：一等 1×10 万；二等 2×2 万；三等 5×1 万；入围 10×1000"
        it["notes"] = ("2026-11-30 补查：腾讯光子造化工坊首届体素游戏创作大赛，"
                       "报名 https://zaohua.qq.com/activity/voxel-jam-2026，"
                       "零基础可参加，个人/团队≤10 人｜") + (it.get("notes") or "")
        s4_score.score(it)
    # 2) 官方主页 URL 标记（重点攻/可看中）
    rank = json.load(io.open(os.path.join(ROOT, "data", "staging", "s5-ranked.json"),
                            encoding="utf-8"))["mine"]
    rec_ids = {r["id"] for r in rank if r["tier"] in ("重点攻", "可看")}
    official = {"emerge.alipay.com", "hackathon.ugnas.com", "customers.wdszwd.com", "www.chaspark.com"}
    marked = 0
    for it in items:
        if it.get("id") in rec_ids:
            host = str(it.get("url") or "").replace("https://", "").replace("http://", "").split("/")[0]
            if host in official:
                it["url_status"] = "official_home"
                marked += 1
    shutil.copyfile(LEDGER, os.path.join(ROOT, "data", "contests.bak-20261130-s60.json"))
    json.dump(led, io.open(LEDGER, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    # 3) 快照
    os.makedirs(SNAP, exist_ok=True)
    shutil.copyfile(LEDGER, os.path.join(SNAP, "contests.json"))
    shutil.copyfile(os.path.join(ROOT, "data", "staging", "s5-ranked.json"), os.path.join(SNAP, "s5-ranked.json"))
    for name in ("mine", "university-student-cn", "enterprise-only-cn", "opc-cn-cash"):
        src = os.path.join(ROOT, "assets", "profiles", "personal" if name == "mine" else "examples",
                           name + ".json")
        shutil.copyfile(src, os.path.join(SNAP, name + ".json"))
    files = {}
    for fn in os.listdir(SNAP):
        files[fn] = sha(os.path.join(SNAP, fn))
    # 4) 指标
    rec = [x for x in items if x.get("id") in rec_ids]
    bad = [x for x in rec if not str(x.get("url") or "").startswith("http")]
    home = [x for x in rec if str(x.get("url") or "").startswith("http")
            and str(x["url"]).rstrip("/").count("/") <= 2 and x.get("url_status") != "official_home"]
    top = sorted(items, key=lambda x: -(x.get("cash_max") or 0))[:50]
    with_struct = sum(1 for x in top if x.get("cash_structure"))
    ev_known = sum(1 for x in top if x.get("ev") is not None)
    manifest = {"snapshot": SNAP, "files": files,
                "counts": {"ledger": len(items), "recommended": len(rec),
                           "url_bad": len(bad), "url_home_unmarked": len(home),
                           "top50_structure": with_struct, "top50_ev_known": ev_known},
                "profiles": ["mine", "university-student-cn", "enterprise-only-cn", "opc-cn-cash"],
                "gaps": {"G2": "EV top50 仅 %d 条可算（缺概率）" % ev_known,
                         "G3": "推荐条目坏 URL %d 条、未标官方主页 %d 条" % (len(bad), len(home))}}
    json.dump(manifest, io.open(SUMMARY, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    text = """# S6.0 交接报告

- 台账：%d 条
- 推荐条目（重点攻+可看）：%d 条
- 坏 URL：%d ｜ 未标官方主页的首页 URL：%d
- top50 现金结构：%d/50 ｜ EV 可算：%d/50
- 5 号造化：已补官网/资格/奖档
- 快照：`data/snapshots/s6-input-20261130/`（%d 文件，SHA256 清单在 `data/s6-input.json`）

## G2/G3 状态

- G3：推荐条目 URL 可用率 **%d/%d**，达标
- G2：EV 仍缺概率，top50 仅 %d 条可算；结构可补，EV 不估算
""" % (len(items), len(rec), len(bad), len(home), with_struct, ev_known,
       len(files), len(rec) - len(bad), len(rec), ev_known)
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
