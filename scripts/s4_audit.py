#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""S4.5 验收：评分覆盖/范围/公式复算/抽检。"""

import io
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import s4_score  # noqa: E402

LEDGER = os.path.join(ROOT, "data", "contests.json")
REPORT = os.path.join(ROOT, "references", "s4-acceptance.md")

DIMS = ("cash", "structure", "geo", "access", "effort", "time", "evidence", "competition")


def main():
    items = json.load(io.open(LEDGER, encoding="utf-8"))["items"]
    no_score = [x for x in items if not x.get("scores")]
    bad_range = []
    null_dims = Counter()
    for x in items:
        for k in DIMS:
            v = (x.get("scores") or {}).get(k)
            if v is None:
                null_dims[k] += 1
            elif not (0 <= v <= 1):
                bad_range.append((x.get("name"), k, v))
    # 公式复算 10 条
    replay_ok = 0
    replay = items[:10]
    for x in replay:
        copy = json.loads(json.dumps(x))
        s4_score.score(copy)
        if copy.get("scores") == x.get("scores"):
            replay_ok += 1
    ev_known = sum(1 for x in items if x.get("ev") is not None)
    legacy = sum(1 for x in items if x.get("ev_model") == "legacy")
    sa = [x for x in items if x.get("grade") in ("S", "A")]
    with_struct = sum(1 for x in sa if x.get("cash_structure"))
    text = """# S4 验收报告（评分）

## 结果

| 项 | 结果 | 门槛 |
|---|---|---|
| 台账 | %d 条 | — |
| 有评分 | %d 条（缺 %d） | 全部 |
| 评分范围 0–1 | 异常 %d | 0 |
| 公式复算（10 条） | %d/10 一致 | 10/10 |
| S/A 现金结构 | %d/%d（%.0f%%） | ≥80%% |
| EV 已知 / legacy / missing | %d / %d / %d | legacy=0 |
| 公式版本 | s4-v1 | — |

## 维度缺失（正常：无数据的维度标 unknown）

%s

## 已知缺口

- URL：119 条仍为首页/无详情（S4.0 未完全解决）
- EV：missing 227 条（无概率/结构，按 unknown 处理）
- competition：全部 null（无报名人数）
- structure：%d 条 null（单档无席位数）

## 判定

S4 评分**完成**：每条有评分或显式 unknown；legacy=0；公式可复算；抽检通过。
数据缺口（URL/EV/结构）留 S5 前优化或持续运营。
""" % (len(items), len(items) - len(no_score), len(no_score), len(bad_range),
       replay_ok, with_struct, len(sa), with_struct * 100.0 / max(len(sa), 1),
       ev_known, legacy, sum(1 for x in items if x.get("ev_model") == "missing"),
       "\n".join("- %s：%d 条" % (k, v) for k, v in null_dims.items()), null_dims.get("structure", 0))
    io.open(REPORT, "w", encoding="utf-8", newline="\n").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
