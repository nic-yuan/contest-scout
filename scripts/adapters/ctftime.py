#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CTFtime adapter（公开 JSON API；CTF 赛事）。"""

import time
from datetime import datetime, timedelta, timezone

from .base import Adapter, parse_money

API = "https://ctftime.org/api/v1/events/"
CST = timezone(timedelta(hours=8))


class CtftimeAdapter(Adapter):
    id = "ctftime"

    def fetch(self):
        fixture = self.load_fixture("ctftime.json")
        if fixture is not None:
            events = fixture
        else:
            start = int(time.time())
            finish = int((datetime.now(CST) + timedelta(days=120)).timestamp())
            events = self.http_json("%s?limit=100&start=%d&finish=%d" % (API, start, finish))
        items = []
        for e in events:
            title = (e.get("title") or "").strip()
            if not title:
                continue
            prizes = e.get("prizes")
            cash = parse_money(prizes) if prizes else None
            orgs = e.get("organizers") or []
            org = "、".join(o.get("name", "") for o in orgs if isinstance(o, dict)) or "CTFtime"
            items.append({
                "name": title,
                "organizer": org,
                "organizer_type": "overseas",
                "kind": "race",
                "subkind": "ctf",
                "url": e.get("url") or e.get("ctftime_url") or "https://ctftime.org/",
                "cash_max": cash,
                "currency": "USD" if (prizes and "$" in str(prizes)) else "CNY",
                "cash_structure_text": ("CTFtime prizes：%s" % prizes) if prizes else "CTFtime 未给奖金",
                "deadline_registration": None,
                "deadline_submission": (e.get("finish") or "")[:16].replace("T", " "),
                "eligibility": "CTFtime 公开赛事；以赛事页为准",
                "gates": [{"gate": "english_only", "severity": "hard", "cost_hours": 0}],
                "hours": None,
                "evidence_tier": "A",
                "source_url": "https://ctftime.org/",
                "notes": "CTFtime API；format=%s；weight=%s；location=%s"
                         % (e.get("format"), e.get("weight"), e.get("location")),
                "facts": [
                    {"field": "name", "value": title, "tier": "A",
                     "source": "ctftime api", "checked_at": self.date},
                    {"field": "start", "value": str(e.get("start")), "tier": "A",
                     "source": "ctftime api", "checked_at": self.date},
                    {"field": "prizes", "value": str(prizes), "tier": "A",
                     "source": "ctftime api", "checked_at": self.date},
                ],
            })
        return self.findings(items, "scanned" if items else "empty", "CTFtime API 抓取")
