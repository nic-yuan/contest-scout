#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阿里云天池 adapter（v3 proxy JSON API，来自 ai-contest-radar / cn-contest-radar 的实测路径）。

接口：https://tianchi.aliyun.com/v3/proxy/competition/api/race/page?pageNum=N&pageSize=50
字段：raceId / name / bonus / currency / raceListStatus / signupStart/End / raceEndTime /
      tagsList / isSeries / trackList
"""

from .base import Adapter

API = "https://tianchi.aliyun.com/v3/proxy/competition/api/race/page"
URL = "https://tianchi.aliyun.com/competition/entrance/%s"
SIGNUP = {0: "报名中", 1: "即将开始", 2: "进行中", 4: "已结束"}


def _dt(v):
    return str(v)[:16].replace(" ", "T") if v else None


class TianchiAdapter(Adapter):
    id = "tianchi"

    def fetch(self):
        fixture = self.load_fixture("tianchi.json")
        pages = []
        if fixture is not None:
            pages = [fixture]
        else:
            for page in range(1, 13):
                d = self.http_json("%s?pageNum=%d&pageSize=50" % (API, page))
                pages.append(d)
                items = (d.get("data") or {}).get("list") or []
                if not items:
                    break
        rows = []
        seen = set()
        for d in pages:
            for r in (d.get("data") or {}).get("list") or []:
                flat = (r.get("trackList") or []) if r.get("isSeries") else [r]
                for x in flat:
                    rid = x.get("raceId") or r.get("raceId")
                    if rid in seen:
                        continue
                    seen.add(rid)
                    if x.get("raceListStatus") == 4:
                        continue
                    name = (x.get("name") or r.get("name") or "").strip()
                    if not name:
                        continue
                    bonus = x.get("bonus") or r.get("bonus") or 0
                    currency = x.get("currency") if x.get("currency") is not None else r.get("currency")
                    tags = [t.get("tagNameCn", "").replace("\u200c", "").strip()
                            for t in (x.get("tagsList") or r.get("tagsList") or [])]
                    rows.append({
                        "name": name,
                        "organizer": "阿里云天池",
                        "organizer_type": "bigtech",
                        "kind": "race",
                        "subkind": "hackathon" if "黑客松" in name else "algorithm",
                        "url": URL % rid,
                        "cash_max": float(bonus) if bonus else None,
                        "currency": "USD" if currency == 1 else "CNY",
                        "cash_structure_text": ("官方 bonus 字段：%s（currency=%s）"
                                                % (bonus, currency)),
                        "deadline_registration": _dt(x.get("signupStartTime") or r.get("signupStartTime")),
                        "deadline_submission": _dt(x.get("raceEndTime") or r.get("raceEndTime")),
                        "eligibility": "天池公开赛；资格以赛题页为准",
                        "gates": [],
                        "hours": None,
                        "evidence_tier": "A",
                        "source_url": "https://tianchi.aliyun.com/competition/activeList",
                        "notes": "天池 v3 API；状态=%s；tags=%s"
                                 % (SIGNUP.get(x.get("raceListStatus") or r.get("raceListStatus"), ""),
                                    "/".join(tags[:3])),
                        "facts": [
                            {"field": "name", "value": name, "tier": "A",
                             "source": "tianchi api", "checked_at": self.date},
                            {"field": "bonus", "value": str(bonus), "tier": "A",
                             "source": "tianchi api", "checked_at": self.date},
                            {"field": "raceEndTime", "value": str(x.get("raceEndTime")),
                             "tier": "A", "source": "tianchi api", "checked_at": self.date},
                        ],
                    })
        return self.findings(rows, "scanned" if rows else "empty", "天池 v3 API 抓取")
