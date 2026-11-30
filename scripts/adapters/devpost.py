#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Devpost adapter（海外官方平台 API）。"""

import re
from datetime import datetime

from .base import Adapter

API = "https://devpost.com/api/hackathons"
MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def _money(text):
    if not text:
        return None, "USD"
    raw = str(text)
    m = re.search(r"([0-9][0-9,]*(?:\.[0-9]+)?)", raw)
    if not m:
        return None, "USD"
    value = float(m.group(1).replace(",", ""))
    currency = "USD"
    if "€" in raw:
        currency = "EUR"
    elif "£" in raw:
        currency = "GBP"
    elif "¥" in raw:
        currency = "CNY"
    return value, currency


def _period(text):
    """'Oct 30 - Dec 04, 2026' → (start, end)。"""
    if not text:
        return None, None
    m = re.search(r"([A-Z][a-z]{2})\.?\s+(\d{1,2})\s*-\s*([A-Z][a-z]{2})\.?\s+(\d{1,2}),\s*(\d{4})", text)
    if m:
        sm, sd, em, ed, y = m.groups()
        try:
            start = datetime(int(y), MONTHS[sm], int(sd)).strftime("%Y-%m-%dT%H:%M")
            end = datetime(int(y), MONTHS[em], int(ed), 23, 59).strftime("%Y-%m-%dT%H:%M")
            return start, end
        except (KeyError, ValueError):
            return None, None
    m = re.search(r"([A-Z][a-z]{2})\.?\s+(\d{1,2}),\s*(\d{4})", text)
    if m:
        mm, dd, y = m.groups()
        try:
            d = datetime(int(y), MONTHS[mm], int(dd), 23, 59).strftime("%Y-%m-%dT%H:%M")
            return d, d
        except (KeyError, ValueError):
            return None, None
    return None, None


class DevpostAdapter(Adapter):
    id = "devpost"

    def fetch(self):
        fixture = self.load_fixture("devpost.json")
        if fixture is not None:
            pages = [fixture]
        else:
            pages = []
            page = 1
            while page <= 5:
                d = self.http_json("%s?status[]=open&per_page=40&page=%d" % (API, page))
                pages.append(d)
                total = int((d.get("meta") or {}).get("total_count") or 0)
                if page * 40 >= total or not d.get("hackathons"):
                    break
                page += 1
        items = []
        seen = set()
        for page in pages:
            for h in page.get("hackathons") or []:
                hid = h.get("id")
                if hid in seen:
                    continue
                seen.add(hid)
                title = (h.get("title") or "").strip()
                if not title:
                    continue
                cash, currency = _money(h.get("prize_amount"))
                start, end = _period(h.get("submission_period_dates"))
                loc = (h.get("displayed_location") or {}).get("location") or ""
                gates = [{"gate": "english_only", "severity": "hard", "cost_hours": 0}]
                if h.get("invite_only"):
                    gates.append({"gate": "invitation_only", "severity": "hard", "cost_hours": 0})
                items.append({
                    "name": title,
                    "organizer": h.get("organization_name") or "Devpost",
                    "organizer_type": "overseas",
                    "kind": "race",
                    "subkind": "hackathon",
                    "url": h.get("url") or "https://devpost.com/",
                    "cash_max": cash,
                    "currency": currency,
                    "cash_structure_text": ("官方 prize_amount：%s（现金席位数 %s）"
                                            % (str(h.get("prize_amount"))[:80],
                                               (h.get("prizes_counts") or {}).get("cash"))),
                    "deadline_registration": start,
                    "deadline_submission": end,
                    "eligibility": "Devpost 公开黑客松；资格以项目页为准",
                    "gates": gates,
                    "hours": None,
                    "evidence_tier": "A",
                    "source_url": "https://devpost.com/",
                    "notes": "Devpost API；state=%s；location=%s；registrations=%s；themes=%s"
                             % (h.get("open_state"), loc, h.get("registrations_count"),
                                "/".join(t.get("name", "") for t in (h.get("themes") or [])[:3])),
                    "facts": [
                        {"field": "name", "value": title, "tier": "A",
                         "source": "devpost api", "checked_at": self.date},
                        {"field": "prize", "value": str(h.get("prize_amount")), "tier": "A",
                         "source": "devpost api", "checked_at": self.date},
                        {"field": "submission_period", "value": str(h.get("submission_period_dates")),
                         "tier": "A", "source": "devpost api", "checked_at": self.date},
                    ],
                })
        return self.findings(items, "scanned" if items else "empty", "Devpost API 抓取")
