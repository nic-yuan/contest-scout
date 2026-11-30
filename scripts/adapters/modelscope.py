#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ModelScope 比赛 adapter（官方 JSON API，列表仅返回 10 个活动，标 partial）。"""

from datetime import datetime, timedelta, timezone

from .base import Adapter

API = "https://modelscope.cn/api/v1/competitions"
CST = timezone(timedelta(hours=8))


def _ts(v):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    if n <= 0:
        return None
    return datetime.fromtimestamp(n, CST).strftime("%Y-%m-%dT%H:%M")


def _subkind(cat):
    cat = str(cat or "")
    if "数据" in cat:
        return "data_science"
    if "黑客" in cat:
        return "hackathon"
    return "algorithm"


class ModelScopeAdapter(Adapter):
    id = "modelscope"

    def fetch(self):
        fixture = self.load_fixture("modelscope.json")
        data = fixture if fixture is not None else self.http_json(API + "?page=1&pageSize=50")
        races = (data.get("Data") or {}).get("Races") or []
        items = []
        for r in races:
            title = (r.get("Title") or "").strip()
            if not title:
                continue
            bonus = r.get("Bonus")
            cash = None
            try:
                cash = float(bonus) if bonus not in (None, "", 0) else None
            except (TypeError, ValueError):
                cash = None
            orgs = r.get("OrganizerInfo") or []
            org = "、".join(str(o.get("Name", "")).strip() for o in orgs
                            if isinstance(o, dict) and o.get("Name")) or "ModelScope"
            url = r.get("SubmitUrl") or r.get("SignUpUrl") or \
                "https://modelscope.cn/competitions/%s" % r.get("Id")
            items.append({
                "name": title,
                "organizer": org,
                "organizer_type": "bigtech",
                "kind": "race",
                "subkind": _subkind(r.get("CategoryCn")),
                "url": url,
                "cash_max": cash,
                "currency": "CNY",
                "cash_structure_text": ("官方 Bonus：%s；BonusDesc：%s"
                                        % (bonus, r.get("BonusDesc"))),
                "deadline_registration": _ts(r.get("RegistrationDeadline")),
                "deadline_submission": _ts(r.get("EndTime")),
                "eligibility": "ModelScope 活动/比赛；资格以活动页为准",
                "gates": [{"gate": "proprietary_stack", "severity": "convertible",
                           "cost_hours": 8, "resolve": "通常需用魔搭模型/创空间"}],
                "hours": None,
                "evidence_tier": "A",
                "source_url": "https://modelscope.cn/",
                "notes": "ModelScope API（列表接口仅回 10 个活动，标 partial）；"
                         "location=%s；players=%s；status=%s"
                         % (r.get("EventLocation"), r.get("PlayerNum"), r.get("Status")),
                "facts": [
                    {"field": "name", "value": title, "tier": "A",
                     "source": "modelscope api", "checked_at": self.date},
                    {"field": "bonus", "value": str(bonus), "tier": "A",
                     "source": "modelscope api", "checked_at": self.date},
                ],
            })
        return self.findings(items, "scanned" if items else "empty",
                             "ModelScope API 抓取（partial）")
