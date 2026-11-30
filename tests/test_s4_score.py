#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if os.path.join(ROOT, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
import s4_score  # noqa: E402


def base(**kw):
    it = {"id": 1, "name": "测试赛事", "organizer": "测试", "kind": "race",
          "cash_max": 100000, "currency": "CNY", "evidence": "A",
          "status": "verified", "grade": "A", "hours": 20,
          "deadline_submission": "2026-12-31", "gates": [], "facts": []}
    it.update(kw)
    return it


class TestS4Score(unittest.TestCase):
    def test_cash_clamped(self):
        a = base(cash_max=100000)
        s4_score.score(a)
        self.assertAlmostEqual(a["scores"]["cash"], 5 / 7, places=3)
        b = base(cash_max=20_000_000)
        s4_score.score(b)
        self.assertEqual(b["scores"]["cash"], 1.0)

    def test_geo(self):
        a = base(notes="线上提交")
        s4_score.score(a)
        self.assertEqual(a["scores"]["geo"], 1.0)
        b = base(notes="线下决赛")
        s4_score.score(b)
        self.assertEqual(b["scores"]["geo"], 0.4)

    def test_access_hard(self):
        a = base(gates=[{"gate": "学生", "severity": "hard"}])
        s4_score.score(a)
        self.assertAlmostEqual(a["scores"]["access"], 0.66, places=2)

    def test_legacy_ev_missing(self):
        a = base(ev_model="legacy", cash_structure=[])
        ev, model, _ = s4_score.compute_ev(a)
        self.assertIsNone(ev)
        self.assertEqual(model, "missing")

    def test_time_perennial(self):
        a = base(perennial=True)
        s4_score.score(a)
        self.assertEqual(a["scores"]["time"], 0.7)


if __name__ == "__main__":
    unittest.main()
