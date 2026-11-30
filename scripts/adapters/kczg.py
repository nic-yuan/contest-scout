#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""科创中国·技术需求库 adapter（服务端渲染 HTML，按页解析）。"""

import re

from .base import Adapter, parse_money

BASE = "https://kczg.org.cn"
LIST = BASE + "/needs"


class KczgAdapter(Adapter):
    id = "kczg"

    def _page(self, page):
        if self.fixture_dir:
            fx = self.load_fixture("kczg.json")
            if fx is not None:
                return fx.get("html", "") if page == 1 else ""
        import urllib.request
        url = "%s?page=%d" % (LIST, page)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 contest-scout/0.1"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return r.read().decode("utf-8", "replace")

    def fetch(self):
        max_pages = max(1, min(20, (self.limit + 9) // 10))
        items = []
        seen = set()
        for page in range(1, max_pages + 1):
            html = self._page(page)
            if not html:
                break
            blocks = re.findall(r'<div class="list-needs">(.*?)(?=<div class="list-needs">|$)',
                                html, re.S)
            if not blocks:
                break
            for b in blocks:
                m = re.search(r'<div class="title">\s*<p>(.*?)</p>', b, re.S)
                if not m:
                    continue
                title = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1))).strip()
                if not title or title in seen:
                    continue
                seen.add(title)
                mid = re.search(r"/needs/detailThe\?type=1&id=(\d+)", b)
                budget = re.search(r"预算:\s*</span>\s*([^<]+)", b)
                publisher = re.search(r"需 求 方:\s*([^<]+)", b)
                pubdate = re.search(r"发布时间:\s*([0-9-]+)", b)
                tag = re.search(r'<span class="tag">([^<]+)</span>', b)
                items.append({
                    "name": title,
                    "organizer": (publisher.group(1).strip() if publisher else "科创中国需求方"),
                    "organizer_type": "gov",
                    "kind": "grant",
                    "subkind": "tech_demand",
                    "url": ("%s/needs/detailThe?type=1&id=%s" % (BASE, mid.group(1))
                            if mid else BASE + "/needs"),
                    "cash_max": parse_money(budget.group(1)) if budget else None,
                    "currency": "CNY",
                    "cash_structure_text": ("需求预算：%s" % budget.group(1).strip()
                                            if budget else "列表未标预算"),
                    "deadline_registration": None,
                    "deadline_submission": None,
                    "eligibility": "科创中国技术需求；应征资格以需求详情为准",
                    "gates": [{"gate": "qualification_required", "severity": "unknown",
                               "cost_hours": 8, "resolve": "需按需求方要求对接，资质待核"}],
                    "hours": None,
                    "evidence_tier": "A",
                    "source_url": BASE + "/needs",
                    "notes": "科创中国列表；产业=%s；发布=%s"
                             % (tag.group(1).strip() if tag else "",
                                pubdate.group(1) if pubdate else ""),
                    "facts": [
                        {"field": "name", "value": title, "tier": "A",
                         "source": "kczg list", "checked_at": self.date},
                        {"field": "budget", "value": budget.group(1).strip() if budget else "",
                         "tier": "A", "source": "kczg list", "checked_at": self.date},
                    ],
                })
                if len(items) >= self.limit:
                    break
            if len(items) >= self.limit:
                break
        return self.findings(items, "scanned" if items else "empty", "科创中国 HTML 列表抓取")
