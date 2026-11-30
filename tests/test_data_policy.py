#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""数据策略回归：C 级金额必须为空、无 legacy EV、无重名。"""
import io, json, os, re, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LEDGER = os.path.join(ROOT, "data", "contests.json")


def norm(s):
    s = str(s or "").lower()
    s = re.sub(r"[（(].*?[）)]", "", s)
    s = re.sub(r"[\s\-_·—:：,，.。!！?？'\"“”‘’/\\|]+", "", s)
    return s


class TestDataPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = json.load(io.open(LEDGER, encoding="utf-8"))["items"]

    def test_c_level_cash_is_empty(self):
        bad = [x.get("name") for x in self.items
               if x.get("evidence") == "C" and x.get("cash_max") is not None]
        self.assertEqual(bad, [], "C 级不得设置 cash_max：%s" % bad[:5])

    def test_no_legacy_ev(self):
        bad = [x.get("name") for x in self.items if x.get("ev_model") == "legacy"]
        self.assertEqual(bad, [], "legacy EV 必须重算：%s" % bad[:5])

    def test_no_duplicate_names(self):
        seen, dup = set(), []
        for x in self.items:
            k = norm(x.get("name"))
            if k in seen:
                dup.append(x.get("name"))
            seen.add(k)
        self.assertEqual(dup, [], "重名：%s" % dup[:5])


if __name__ == "__main__":
    unittest.main()
