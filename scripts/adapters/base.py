#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""adapter 基类：统一 HTTP、findings 格式、状态与失败隔离。"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

CST = timezone(timedelta(hours=8))


class BlockedError(Exception):
    """源需要登录/验证码/被墙：标 blocked，不编造。"""


def now_iso():
    return datetime.now(CST).strftime("%Y-%m-%dT%H:%M+08:00")


def today():
    return datetime.now(CST).strftime("%Y-%m-%d")


def iso_to_cst(value):
    if not value:
        return None
    s = str(value).strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=CST)
        return dt.astimezone(CST).strftime("%Y-%m-%dT%H:%M")
    except ValueError:
        return str(value)[:16].replace(" ", "T")


def parse_money(text):
    """'¥ 10万' / '10万元' / '1,000,000元' / '¥ 50 万' → int(元)。"""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    s = str(text).replace(",", "").replace(" ", "")
    m = re.search(r"([0-9.]+)\s*亿", s)
    if m:
        return float(m.group(1)) * 100000000
    m = re.search(r"([0-9.]+)\s*万", s)
    if m:
        return float(m.group(1)) * 10000
    m = re.search(r"([0-9.]+)\s*元", s)
    if m:
        return float(m.group(1))
    return None


class Adapter:
    id = "base"

    def __init__(self, source, fixture_dir=None, timeout=15, limit=50, date=None):
        self.source = source
        self.fixture_dir = fixture_dir
        self.timeout = timeout
        self.limit = limit
        self.date = date or today()

    # ---------- 网络 ----------
    def http_json(self, url, tries=2):
        last = None
        for i in range(tries):
            try:
                req = urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0 contest-scout/0.1",
                                  "Accept": "application/json,*/*"})
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read().decode("utf-8", "replace"))
            except urllib.error.HTTPError as e:
                last = e
                if e.code in (401, 403):
                    raise BlockedError("HTTP %d（需登录/被拒）" % e.code)
            except Exception as e:  # noqa: BLE001
                last = e
            time.sleep(0.5 * (i + 1))
        raise RuntimeError("请求失败：%s（%s）" % (url, last))

    def load_fixture(self, name):
        if not self.fixture_dir:
            return None
        path = os.path.join(self.fixture_dir, name)
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    # ---------- 解析 ----------
    @staticmethod
    def parse_bonus(text):
        return parse_money(text)

    # ---------- 输出 ----------
    def checked(self, status, found, note=""):
        return {"name": self.source.get("name", self.id),
                "url": self.source.get("url", ""),
                "status": status, "found": found,
                "checked_at": self.date, "note": note}

    def findings(self, items, status, note="", rejected=None):
        return {"group": self.id, "swept_at": self.date,
                "items": items[: self.limit],
                "sources_checked": [self.checked(status, len(items[: self.limit]), note)],
                "rejected": rejected or []}

    def fetch(self):
        raise NotImplementedError

    def run(self):
        """返回 (findings|None, status, note)。异常不抛出，交给 collect 记录。"""
        try:
            payload = self.fetch()
            if not isinstance(payload, dict):
                raise RuntimeError("adapter 返回非 dict")
            payload.setdefault("group", self.id)
            payload.setdefault("swept_at", self.date)
            payload.setdefault("rejected", [])
            payload.setdefault("items", [])
            payload.setdefault("sources_checked",
                               [self.checked("empty" if not payload["items"] else "scanned",
                                             len(payload["items"]))])
            return payload, None, None
        except BlockedError as e:
            return None, "blocked", str(e)
        except Exception as e:  # noqa: BLE001
            return None, "error", "%s: %s" % (type(e).__name__, str(e)[:200])
