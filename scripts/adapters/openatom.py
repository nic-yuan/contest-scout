#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""开放原子大赛 adapter（S 类 API）。"""

from .base import Adapter, iso_to_cst, now_iso
import re

API = "https://competition.openatom.tech/api/competition/list"


def _subkind(title):
    if any(k in title for k in ("贡献", "开源", "PR", "代码")):
        return "oss_contribution"
    return "algorithm"


class OpenAtomAdapter(Adapter):
    id = "openatom"

    def fetch(self):
        fixture = self.load_fixture("openatom.json")
        if fixture is not None:
            pages = [fixture]
        else:
            pages = []
            # 该 API 用 page 参数，size 固定 20；先取第一页拿 total
            first = self.http_json("%s?page=1" % API)
            pages.append(first)
            res = first.get("result") or {}
            total = int(res.get("total") or 0)
            size = int(res.get("size") or 20) or 20
            page_count = max(1, (total + size - 1) // size)
            for page in range(2, min(page_count, 10) + 1):
                pages.append(self.http_json("%s?page=%d" % (API, page)))
        items = []
        seen = set()
        for page in pages:
            for rec in (page.get("result") or {}).get("records") or []:
                rid = rec.get("id")
                if not rid or rid in seen:
                    continue
                seen.add(rid)
                title = (rec.get("title") or "").strip()
                if not title:
                    continue
                bonus = rec.get("bonus")
                cash = self.parse_bonus(bonus)
                url = rec.get("outLink") or "https://competition.openatom.tech/"
                organizer = rec.get("coBuildUnitNames") or rec.get("organizers") or "开放原子开源基金会"
                if isinstance(organizer, list):
                    organizer = "、".join(str(x) for x in organizer)
                items.append({
                    "name": title,
                    "organizer": organizer,
                    "organizer_type": "community",
                    "kind": "race",
                    "subkind": _subkind(title),
                    "url": url,
                    "cash_max": cash,
                    "currency": "CNY",
                    "cash_structure_text": ("官方 bonus 字段原文：%s" % bonus) if bonus else "官方列表未给金额",
                    "deadline_registration": None,
                    "deadline_submission": iso_to_cst(rec.get("endTime")),
                    "eligibility": "开放原子大赛赛项；具体资格以赛项页为准",
                    "gates": [{"gate": "open_source_required", "severity": "convertible",
                               "cost_hours": 2}],
                    "hours": None,
                    "evidence_tier": "A",
                    "source_url": "https://competition.openatom.tech/",
                    "notes": "开放原子 API 自动采集；start=%s end=%s；status=%s"
                             % (rec.get("startTime"), rec.get("endTime"),
                                rec.get("status_dictText") or rec.get("status")),
                    "facts": [
                        {"field": "name", "value": title, "tier": "A",
                         "source": "openatom api", "checked_at": self.date},
                        {"field": "bonus", "value": str(bonus), "tier": "A",
                         "source": "openatom api", "checked_at": self.date},
                        {"field": "endTime", "value": str(rec.get("endTime")), "tier": "A",
                         "source": "openatom api", "checked_at": self.date},
                    ],
                })
        status = "scanned" if items else "empty"
        return self.findings(items, status, "开放原子 API 分页抓取")
