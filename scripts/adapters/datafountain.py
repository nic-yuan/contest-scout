#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DataFountain adapter（S 类 JSON API）。"""

from .base import Adapter, iso_to_cst

API = "https://www.datafountain.cn/api/competitions"


class DataFountainAdapter(Adapter):
    id = "datafountain"

    def fetch(self):
        fixture = self.load_fixture("datafountain.json")
        data = fixture if fixture is not None else self.http_json(API)
        comp = (data.get("cmpt") or {})
        records = comp.get("competitions") or []
        items = []
        seen = set()
        for rec in records:
            rid = rec.get("id")
            if rid is None or rid in seen:
                continue
            seen.add(rid)
            title = (rec.get("title") or "").strip()
            if not title:
                continue
            organizers = rec.get("organizers") or []
            org = "、".join(str(x.get("name", "")).strip() for x in organizers
                            if isinstance(x, dict)) or "DataFountain"
            reward = rec.get("reward")
            cash = None
            try:
                cash = float(reward) if reward not in (None, "") else None
            except (TypeError, ValueError):
                cash = None
            state = rec.get("state") or ""
            tags = [t.get("nameCn") for t in (rec.get("tags") or []) if t.get("nameCn")]
            items.append({
                "name": title,
                "organizer": org,
                "organizer_type": "community",
                "kind": "race",
                "subkind": "data_science",
                "url": "https://www.datafountain.cn/competitions/%s" % rid,
                "cash_max": cash,
                "currency": "CNY",
                "cash_structure_text": ("官方 reward 字段：%s 元" % cash) if cash else "官方列表未给金额",
                "deadline_registration": None,
                "deadline_submission": iso_to_cst(rec.get("endTime")),
                "eligibility": "DataFountain 平台赛；资格以赛题页为准",
                "gates": [],
                "hours": None,
                "evidence_tier": "A",
                "source_url": "https://www.datafountain.cn/",
                "notes": "DataFountain API 自动采集；state=%s；tags=%s；teams=%s users=%s"
                         % (state, "/".join(tags[:3]), rec.get("teams"), rec.get("users")),
                "facts": [
                    {"field": "name", "value": title, "tier": "A",
                     "source": "datafountain api", "checked_at": self.date},
                    {"field": "reward", "value": str(reward), "tier": "A",
                     "source": "datafountain api", "checked_at": self.date},
                    {"field": "endTime", "value": str(rec.get("endTime")), "tier": "A",
                     "source": "datafountain api", "checked_at": self.date},
                ],
            })
        status = "scanned" if items else "empty"
        return self.findings(items, status, "DataFountain API 抓取")
