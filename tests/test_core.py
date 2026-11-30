#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""contest-scout v5 回归测试。在 skill 根目录跑：python -m unittest discover -s tests -v"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
sys.path.insert(0, SCRIPTS)

import dates
import radar
import schema

PROFILE = {
    "version": 5,
    "constraints": {"hours_per_week": 9, "today_hours_left": 2, "max_hours_per_deal": 40},
    "preferences": {"objective": "cash_first"},
    "output": {"max_decision_rows": 10},
    "assumptions": ["每周 9 小时"],
}
SCOPE = {
    "geo": {"base": "杭州", "online_ok": True},
    "eligibility": {"individual": True, "opc_company": True},
    "kinds": list(schema.KINDS),
    "time_window_days": 120,
    "cash_policy": {"main": "纯现金"},
    "budget": {"hours_per_week": 9, "max_hours_per_deal": 40},
    "source_layers": ["bigtech", "gov", "aggregator", "overseas"],
}
TODAY = dates.parse_dt("2026-11-20")


def deal(**kw):
    base = {
        "id": 1, "name": "测试现金赛", "organizer": "测试主办", "organizer_type": "bigtech",
        "kind": "race", "url": "https://example.com", "status": "verified",
        "grade": "S", "currency": "CNY", "cash_max": 100000, "cash_pool": 0,
        "cash_equiv": "", "noncash": "",
        "cash_structure": [], "cash_structure_text": "",
        "ev_model": "missing", "ev": None, "ev_basis": "",
        "unit_price": None, "units": None, "accept_prob": None, "grant_amount": None,
        "hours": 20, "deadline_registration": "2026-12-01",
        "deadline_submission": "2026-12-20", "deadline": "2026-12-01",
        "deadline_note": "", "deadline_conflicts": [],
        "gates": [], "track": "个人", "topic": "赛题", "eligibility": "个人可",
        "payout": "赛后 30 天发放", "evidence": "A", "certainty": 45,
        "certainty_basis": "评审池中等", "media_need": "none", "notes": "",
        "facts": [], "corrections": [], "decision_locked": None,
    }
    base.update(kw)
    return base


class TestDeadlines(unittest.TestCase):
    def test_same_day(self):
        _, _, act, typ, _ = dates.resolve_deadlines(
            {"deadline_registration": "2026-11-25", "deadline_submission": "2026-11-25"})
        self.assertEqual(typ, "报名与交付同日")

    def test_reg_first(self):
        _, _, act, typ, _ = dates.resolve_deadlines(
            {"deadline_registration": "2026-11-25", "deadline_submission": "2026-12-20"})
        self.assertEqual(typ, "报名/接单截止")
        self.assertEqual(act.date().isoformat(), "2026-11-25")

    def test_single_date_not_guessed(self):
        _, _, act, typ, _ = dates.resolve_deadlines({"deadline": "2026-12-20"})
        self.assertIsNotNone(act)
        self.assertIn("未区分", typ)

    def test_none(self):
        _, _, act, typ, _ = dates.resolve_deadlines({})
        self.assertIsNone(act)
        self.assertEqual(typ, "未核实")

    def test_hours_monotonic(self):
        prev = 0.0
        for d in range(0, 15):
            cur = dates.available_hours(d, 9, 2)
            self.assertGreaterEqual(cur + 1e-9, prev)
            prev = cur


class TestGrades(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(schema.grade_for_cash(100000), "S")
        self.assertEqual(schema.grade_for_cash(99999), "A")
        self.assertEqual(schema.grade_for_cash(30000), "A")
        self.assertEqual(schema.grade_for_cash(9999), "C")
        self.assertEqual(schema.grade_for_cash(0), "N")

    def test_currency(self):
        self.assertEqual(schema.grade_for_cash(120000, "USD"), "S")
        self.assertEqual(schema.grade_for_cash(5000, "USD"), "A")
        self.assertEqual(schema.grade_for_cash(5000, "CNY"), "C")


class TestEV(unittest.TestCase):
    def test_missing_never_falls_back(self):
        r = radar.evaluate(deal(cash_max=100000), TODAY, PROFILE, SCOPE)
        self.assertIsNone(r["ev"])

    def test_ladder(self):
        it = deal(ev_model="ladder", cash_structure=[
            {"tier": "一等", "amount": 100000, "slots": 1, "prob": 0.005},
            {"tier": "二等", "amount": 50000, "slots": 3, "prob": 0.015}])
        r = radar.evaluate(it, TODAY, PROFILE, SCOPE)
        self.assertAlmostEqual(r["ev"], 100000 * 0.005 + 50000 * 0.015, places=2)

    def test_ladder_missing_prob(self):
        it = deal(ev_model="ladder", cash_structure=[
            {"tier": "一等", "amount": 100000, "slots": 1, "prob": None}])
        r = radar.evaluate(it, TODAY, PROFILE, SCOPE)
        self.assertIsNone(r["ev"])

    def test_ladder_non_numeric_prob(self):
        # 检索员常把概率写成「未核实」字符串：必须降级为 EV 未核实，不能崩
        it = deal(ev_model="ladder", cash_structure=[
            {"tier": "一等", "amount": 100000, "slots": 1, "prob": "未核实"}])
        r = radar.evaluate(it, TODAY, PROFILE, SCOPE)
        self.assertIsNone(r["ev"])

    def test_unit(self):
        it = deal(kind="bounty", ev_model="unit", unit_price=800, units=5, accept_prob=0.6)
        r = radar.evaluate(it, TODAY, PROFILE, SCOPE)
        self.assertAlmostEqual(r["ev"], 2400, places=2)

    def test_fixed(self):
        it = deal(kind="grant", ev_model="fixed", grant_amount=300000, accept_prob=0.1)
        r = radar.evaluate(it, TODAY, PROFILE, SCOPE)
        self.assertAlmostEqual(r["ev"], 30000, places=2)

    def test_legacy_flagged(self):
        it = deal(ev_model="legacy", ev=4500)
        r = radar.evaluate(it, TODAY, PROFILE, SCOPE)
        self.assertEqual(r["ev"], 4500)
        self.assertIn("迁移值", radar.ev_str(r))


class TestSortAndStart(unittest.TestCase):
    def test_grade_first(self):
        s = radar.evaluate(deal(id=1, grade="S", cash_max=200000, ev_model="legacy", ev=100),
                           TODAY, PROFILE, SCOPE)
        a = radar.evaluate(deal(id=2, grade="A", cash_max=50000, ev_model="legacy", ev=9000),
                           TODAY, PROFILE, SCOPE)
        self.assertLess(radar.sort_key(s), radar.sort_key(a))

    def test_ev_desc_within_grade(self):
        hi = radar.evaluate(deal(id=1, grade="A", cash_max=50000, ev_model="legacy", ev=9000),
                            TODAY, PROFILE, SCOPE)
        lo = radar.evaluate(deal(id=2, grade="A", cash_max=50000, ev_model="legacy", ev=1000),
                            TODAY, PROFILE, SCOPE)
        self.assertLess(radar.sort_key(hi), radar.sort_key(lo))

    def test_portfolio_objective_changes_order(self):
        a = radar.evaluate(deal(id=1, grade="A", cash_max=50000, certainty=90,
                                ev_model="legacy", ev=1000), TODAY, PROFILE, SCOPE)
        b = radar.evaluate(deal(id=2, grade="A", cash_max=50000, certainty=20,
                                ev_model="legacy", ev=9000), TODAY, PROFILE, SCOPE)
        self.assertLess(radar.sort_key(a, "portfolio_first"), radar.sort_key(b, "portfolio_first"))
        self.assertLess(radar.sort_key(b, "cash_first"), radar.sort_key(a, "cash_first"))

    def test_can_start(self):
        # 剩 4 天、需 40h → 到提交截止可用约 5.1h，今天不能开始
        hard = radar.evaluate(deal(id=1, hours=40,
                                   deadline_registration="2026-11-24",
                                   deadline_submission="2026-11-24"), TODAY, PROFILE, SCOPE)
        easy = radar.evaluate(deal(id=2, hours=2,
                                   deadline_registration="2026-11-24",
                                   deadline_submission="2026-11-24"), TODAY, PROFILE, SCOPE)
        self.assertFalse(hard["can_start"])
        self.assertIn("做不完", radar.why(hard))
        self.assertTrue(easy["can_start"])

    def test_register_early_submit_later_is_feasible(self):
        # 报名只剩 5 天、提交还有 13 天、需 15h → 报名先占位，作品到提交前可做完
        it = deal(id=3, hours=15,
                  deadline_registration="2026-11-25",
                  deadline_submission="2026-12-03")
        r = radar.evaluate(it, TODAY, PROFILE, SCOPE)
        self.assertTrue(r["feasible_done"])
        self.assertFalse(r["feasible_action"])
        self.assertTrue(r["can_start"])
        self.assertIn("先占位", radar.why(r))


class TestGates(unittest.TestCase):
    def test_hard_gate_dead(self):
        r = radar.evaluate(deal(gates=[{"gate": "voting_ranked"}]), TODAY, PROFILE, SCOPE)
        self.assertTrue(r["dead"])
        self.assertIn("红线", r["dead_reason"])

    def test_convertible_is_cost(self):
        r = radar.evaluate(deal(gates=[{"gate": "onsite_required"}]), TODAY, PROFILE, SCOPE)
        self.assertFalse(r["dead"])
        self.assertGreaterEqual(r["gate_cost"], 20)

    def test_alias_gate(self):
        it = deal(gates=[{"gate": "english_only_submission"}])
        probs = schema.validate_library({"items": [it]})[0]
        self.assertFalse(any("未知门槛码" in p for p in probs))


class TestRender(unittest.TestCase):
    def _rows(self):
        return [
            radar.evaluate(deal(id=1, name="S 档大厂赛", grade="S", cash_max=200000,
                                ev_model="legacy", ev=8000), TODAY, PROFILE, SCOPE),
            radar.evaluate(deal(id=2, name="A 档地方赛", grade="A", cash_max=50000,
                                ev_model="legacy", ev=2000, kind="grant"), TODAY, PROFILE, SCOPE),
            radar.evaluate(deal(id=3, name="B 档小活", grade="B", cash_max=20000,
                                kind="bounty", ev_model="unit",
                                unit_price=1000, units=3, accept_prob=0.8), TODAY, PROFILE, SCOPE),
        ]

    def test_screen_body_one_screen(self):
        text = radar.render_screen(self._rows(), "2026-11-20", PROFILE,
                                   {"checked_at": "x", "today_dt": TODAY},
                                   {"sources": []}, SCOPE)
        self.assertLessEqual(len(text.split("<details>")[0].splitlines()), 80)
        self.assertIn("今天做什么", text)
        self.assertIn("今天能开始", text)
        self.assertIn("覆盖缺口", text)

    def test_no_forbidden_wording(self):
        text = radar.render_screen(self._rows(), "2026-11-20", PROFILE,
                                   {"checked_at": "x", "today_dt": TODAY},
                                   {"sources": []}, SCOPE)
        for bad in ("建议放弃", "不建议参加", "值得一试"):
            self.assertNotIn(bad, text)

    def test_weekly_four_kinds(self):
        text = radar.render_weekly(self._rows(), "2026-11-20", PROFILE,
                                   {"checked_at": "x", "today_dt": TODAY},
                                   {"sources": []}, SCOPE)
        for kind in schema.KINDS:
            self.assertIn(schema.KIND_LABELS[kind], text)

    def test_digest_short(self):
        text = radar.render_digest(self._rows(), "2026-11-20")
        self.assertLess(len(text.encode("utf-8")), 4000)

    def test_scope_render(self):
        text = radar.render_scope(SCOPE, PROFILE)
        self.assertIn("范围卡", text)
        self.assertIn("现金口径", text)


class TestBank(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "contests.json")
        self.run_bank("--init")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_bank(self, *args):
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), self.path] + list(args),
                              capture_output=True, text=True, encoding="utf-8")

    def load(self):
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def test_add_race_ladder(self):
        p = self.run_bank("--add", "--name", "档位赛", "--organizer", "主办", "--kind", "race",
                          "--cash-max", "100000", "--hours", "20",
                          "--deadline-reg", "2026-12-01",
                          "--ladder", "一等:100000:1:0.01,二等:50000:3:0.03",
                          "--evidence", "A")
        self.assertEqual(p.returncode, 0, p.stderr)
        it = self.load()["items"][0]
        self.assertEqual(it["ev_model"], "ladder")
        self.assertAlmostEqual(it["ev"], 100000 * 0.01 + 50000 * 0.03, places=2)
        self.assertEqual(it["evidence"], "A")
        self.assertEqual(it["grade"], "S")

    def test_add_bounty_unit(self):
        self.run_bank("--add", "--name", "悬赏单", "--organizer", "平台", "--kind", "bounty",
                      "--cash-max", "800", "--hours", "6",
                      "--unit-price", "800", "--units", "5", "--accept-prob", "0.6",
                      "--evidence", "B")
        it = self.load()["items"][0]
        self.assertAlmostEqual(it["ev"], 2400, places=2)

    def test_cash_without_structure_warns(self):
        p = self.run_bank("--add", "--name", "无结构赛", "--organizer", "主办",
                          "--kind", "race", "--cash-max", "50000", "--hours", "10")
        self.assertIn("EV 未核实", p.stdout)
        self.assertIsNone(self.load()["items"][0]["ev"])

    def test_update_does_not_reset_status(self):
        self.run_bank("--add", "--name", "状态赛", "--organizer", "主办", "--cash-max", "20000")
        self.run_bank("--update", "--id", "1", "--status", "registered")
        self.run_bank("--update", "--id", "1", "--notes", "只改备注")
        it = self.load()["items"][0]
        self.assertEqual(it["status"], "registered")

    def test_unknown_gate_rejected(self):
        p = self.run_bank("--add", "--name", "门槛赛", "--organizer", "主办", "--gate", "nope")
        self.assertNotEqual(p.returncode, 0)

    def test_fact_and_correct(self):
        self.run_bank("--add", "--name", "事实赛", "--organizer", "主办")
        self.run_bank("--fact", "--id", "1", "--field", "cash_max", "--value", "80000",
                      "--tier", "A", "--source", "官方页")
        self.run_bank("--correct", "--id", "1", "--field", "cash_max",
                      "--old", "60000", "--new", "80000", "--basis", "二等奖档位", "--tier", "A")
        it = self.load()["items"][0]
        self.assertEqual(len(it["facts"]), 1)
        self.assertEqual(it["corrections"][0]["new"], "80000")

    def test_import_findings(self):
        sweep = os.path.join(self.tmp, "sweep")
        os.makedirs(sweep)
        payload = {
            "group": "test", "swept_at": "2026-11-20",
            "items": [{
                "name": "扫到的赛", "organizer": "某平台", "organizer_type": "bigtech",
                "kind": "race", "url": "https://example.com/x", "cash_max": 120000,
                "currency": "CNY", "cash_structure_text": "冠军 12 万",
                "deadline_registration": "2026-12-01", "deadline_submission": "2026-12-20",
                "eligibility": "个人可", "hours": 30, "evidence_tier": "A",
                "source_url": "https://example.com/x", "notes": "test",
                "facts": [{"field": "cash_max", "value": "120000", "tier": "A",
                           "source": "官方页", "checked_at": "2026-11-20"}],
            }],
            "sources_checked": [{"source": "tianchi", "result": "ok", "found": 1}],
            "rejected": [],
        }
        with open(os.path.join(sweep, "x.json"), "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        p = self.run_bank("--import-findings", sweep)
        self.assertEqual(p.returncode, 0, p.stderr)
        it = self.load()["items"][0]
        self.assertEqual(it["grade"], "S")
        self.assertEqual(it["evidence"], "A")
        self.assertEqual(it["status"], "verified")
        self.assertEqual(it["ev_model"], "missing")


class TestCoverage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "coverage.json")
        self.run_cov("--seed")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cov(self, *args):
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, "coverage.py"), self.path] + list(args),
                              capture_output=True, text=True, encoding="utf-8")

    def test_seed_all_kinds(self):
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
        self.assertGreaterEqual(len(data["sources"]), 90)
        kinds = {k for s in data["sources"] for k in s.get("kinds", [])}
        self.assertEqual(kinds, set(schema.KINDS))

    def test_plan_full_and_incremental(self):
        p = self.run_cov("--plan", "full")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("扫描计划", p.stdout)
        self.assertIn("检索式", p.stdout)
        p2 = self.run_cov("--plan", "incremental")
        self.assertIn("扫描计划", p2.stdout)

    def test_touch(self):
        with open(self.path, encoding="utf-8") as f:
            sid = json.load(f)["sources"][0]["id"]
        self.run_cov("--touch", sid, "--date", "2026-11-20")
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["sources"][0]["last_checked"], "2026-11-20")


class TestProfileScope(unittest.TestCase):
    def test_profile_and_scope_check(self):
        p = os.path.join(ROOT, "data", "profile.json")
        s = os.path.join(ROOT, "data", "scope.json")
        if not (os.path.exists(p) and os.path.exists(s)):
            self.skipTest("缺少画像或范围卡")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "intake_card.py"), p,
                            "--check", "--scope", s],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TestProfileV6(unittest.TestCase):
    """v6 是开放工具画像：任何合法用户组合都应通过，非法权重/枚举应被拒。"""

    EXAMPLES = ("student-en.json", "student-cn.json", "opc-cn-cash.json",
                "overseas-remote.json", "low-effort.json")

    def test_examples_valid(self):
        scope = os.path.join(ROOT, "data", "scope.json")
        base = os.path.join(ROOT, "assets", "profiles", "examples")
        for name in self.EXAMPLES:
            path = os.path.join(base, name)
            if not os.path.exists(path):
                self.skipTest("缺少示例画像")
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "intake_card.py"),
                                path, "--check", "--scope", scope],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, name + "\n" + r.stdout + r.stderr)

    def test_bad_weights_rejected(self):
        base = os.path.join(ROOT, "assets", "profiles", "examples", "opc-cn-cash.json")
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "bad.json")
            with open(base, encoding="utf-8") as f:
                d = json.load(f)
            d["weights"]["cash"] = 0.9
            with open(bad, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "intake_card.py"),
                                bad, "--check"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2)
            self.assertIn("weights 之和", r.stdout)


class TestSourcesRegistry(unittest.TestCase):
    """S1.1 源表 v2：字段/权重/覆盖对齐，且能出排序表。"""

    def test_validate_ok(self):
        path = os.path.join(ROOT, "data", "sources.json")
        if not os.path.exists(path):
            self.skipTest("缺少 data/sources.json")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "sources.py"),
                            path, "--validate"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("校验通过", r.stdout)

    def test_top_and_matrix(self):
        path = os.path.join(ROOT, "data", "sources.json")
        if not os.path.exists(path):
            self.skipTest("缺少 data/sources.json")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "sources.py"),
                            path, "--top", "--limit", "5"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("kczg", r.stdout)
        r2 = subprocess.run([sys.executable, os.path.join(SCRIPTS, "sources.py"),
                             path, "--matrix"],
                            capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertIn("tier", r2.stdout)


class TestCollect(unittest.TestCase):
    """S1.2 采集框架：dry-run、fixture 采集、无 adapter 隔离、输出可被 bank 导入。"""

    FIX = os.path.join(ROOT, "tests", "fixtures")

    def _run(self, *args):
        return subprocess.run([sys.executable, os.path.join(SCRIPTS, "collect.py")] + list(args),
                              capture_output=True, text=True, encoding="utf-8")

    def test_dry_run(self):
        r = self._run("--source", "openatom,datafountain", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("openatom", r.stdout)
        self.assertIn("adapter", r.stdout)

    def test_fixture_collect_and_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self._run("--source", "openatom,datafountain", "--fixture", self.FIX,
                          "--out", tmp, "--date", "2026-12-01")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for name in ("openatom.json", "datafountain.json"):
                path = os.path.join(tmp, name)
                self.assertTrue(os.path.exists(path), name)
                with open(path, encoding="utf-8") as f:
                    d = json.load(f)
                self.assertEqual(len(d["items"]), 1)
                self.assertEqual(d["sources_checked"][0]["status"], "scanned")
            # 输出能被 bank 导入（临时台账）
            ledger = os.path.join(tmp, "ledger.json")
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), ledger, "--init"],
                           check=True, capture_output=True)
            r2 = subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), ledger,
                                 "--import-findings", tmp],
                                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            self.assertIn("导入", r2.stdout + r2.stderr)

    def test_no_adapter_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self._run("--source", "openatom,wechat-mp", "--fixture", self.FIX,
                          "--out", tmp, "--date", "2026-12-01")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("no_adapter", r.stdout)


class TestSubscriptionAndKPI(unittest.TestCase):
    """S1.4/S1.5：人工订阅文件可导入；覆盖 KPI 可生成。"""

    def test_subscription_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "sub.json")
            with open(src, "w", encoding="utf-8") as f:
                json.dump([{"name": "订阅测试赛", "organizer": "主办",
                            "official_url": "https://example.com", "prize": "¥10,000",
                            "start": "2026-12-01", "deadline": "2026-12-31"}], f)
            out = os.path.join(tmp, "out")
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "ingest_subscription.py"),
                                "--source", "file", "--file", src, "--out", out,
                                "--date", "2026-12-01"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            files = [x for x in os.listdir(out) if x.endswith(".json")]
            self.assertTrue(files)
            with open(os.path.join(out, files[0]), encoding="utf-8") as f:
                d = json.load(f)
            self.assertEqual(len(d["items"]), 1)

    def test_kpi(self):
        path = os.path.join(ROOT, "data", "coverage.json")
        if not os.path.exists(path):
            self.skipTest("缺少覆盖台账")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "coverage.py"),
                            path, "--kpi", "--today", "2026-11-30"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("覆盖 KPI", r.stdout)


class TestDashboard(unittest.TestCase):
    def test_dashboard_generates_selfcontained_html(self):
        path = os.path.join(ROOT, "data", "contests.json")
        if not os.path.exists(path):
            self.skipTest("没有 data/contests.json")
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "dash.html")
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "dashboard.py"), path,
                                "--today", "2026-11-20", "--out", out],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            with open(out, encoding="utf-8") as f:
                t = f.read()
            for marker in ("赛事雷达工作台", "覆盖矩阵", "今天能开始", "待补结构",
                           "本周截止", "导出 CSV", "下一步命令"):
                self.assertIn(marker, t)
            self.assertNotIn("<script src=", t)
            self.assertNotIn("<link rel=\"stylesheet\"", t)
            self.assertGreater(len(t), 20000)


class TestFiltersAndTools(unittest.TestCase):
    LEDGER = os.path.join(ROOT, "data", "contests.json")

    def test_radar_kind_filter(self):
        if not os.path.exists(self.LEDGER):
            self.skipTest("缺少台账")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "radar.py"), self.LEDGER,
                            "--today", "2026-11-20", "--kind", "grant", "--table"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("揭榜挂帅/课题", r.stdout)
        self.assertNotIn("| race |", r.stdout)

    def test_radar_within_filter(self):
        if not os.path.exists(self.LEDGER):
            self.skipTest("缺少台账")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "radar.py"), self.LEDGER,
                            "--today", "2026-11-20", "--within", "7", "--table"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(any(x in r.stdout for x in ("≤7", "剩 ")))

    def test_coverage_plan_top(self):
        with tempfile.TemporaryDirectory() as tmp:
            cov = os.path.join(tmp, "coverage.json")
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "coverage.py"), cov, "--seed"],
                           check=True, capture_output=True)
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "coverage.py"), cov,
                                "--plan", "incremental", "--top", "3"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("本轮先扫这 3 个", r.stdout)

    def test_bank_needs_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "c.json")
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path, "--init"],
                           check=True, capture_output=True)
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path, "--add",
                            "--name", "缺结构赛", "--organizer", "主办", "--kind", "race",
                            "--cash-max", "100000", "--hours", "10",
                            "--deadline-reg", "2026-12-01", "--evidence", "A"],
                           check=True, capture_output=True)
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path,
                                "--needs-structure"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("--ladder", r.stdout)


class TestImportRules(unittest.TestCase):
    """导入器的口径规则：准现金判定、红线不可降级、备注不污染现金判定（#44 回归）。"""

    def _import(self, item):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        path = os.path.join(tmp, "c.json")
        sweep = os.path.join(tmp, "sweep")
        os.makedirs(sweep)
        subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path, "--init"],
                       check=True, capture_output=True)
        with open(os.path.join(sweep, "g.json"), "w", encoding="utf-8") as f:
            json.dump({"group": "t", "swept_at": "2026-11-26", "items": [item],
                       "sources_checked": [], "rejected": []}, f, ensure_ascii=False)
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path,
                            "--import-findings", sweep],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(path, encoding="utf-8") as f:
            return json.load(f)["items"][0]

    def _item(self, **kw):
        base = {"name": "测试机会", "organizer": "主办", "organizer_type": "bigtech",
                "kind": "race", "url": "https://x.test", "cash_max": 10000,
                "currency": "CNY", "cash_structure_text": "一等奖 10000 元现金",
                "deadline_registration": "2026-12-20", "hours": 10,
                "evidence_tier": "B", "facts": []}
        base.update(kw)
        return base

    def test_gift_value_is_quasi_cash(self):
        it = self._import(self._item(cash_structure_text="按奖项定额（官方表述为「礼品价值」）：最佳 4 名 × ¥1,500"))
        self.assertEqual(it["cash_max"], 0)
        self.assertTrue(it["cash_equiv"])
        self.assertIn("付款形态", it["notes"])

    def test_notes_coupon_does_not_zero_cash(self):
        # #44 回归：官方结构是纯现金，备注提到"代金券"不得把票面归零
        it = self._import(self._item(
            cash_structure_text="一等奖1个6000元；二等奖2个4000元；奖金次月发放",
            notes="在校学生另有 300 元阿里云代金券，不计入奖金"))
        self.assertEqual(it["cash_max"], 10000)
        self.assertEqual(it["grade"], "B")

    def test_redline_cannot_be_downgraded(self):
        it = self._import(self._item(
            gates=[{"gate": "media_as_subject", "severity": "convertible", "cost_hours": 0},
                   {"gate": "voting_ranked", "severity": "convertible", "cost_hours": 0}]))
        sev = {g["gate"]: g["severity"] for g in it["gates"]}
        self.assertEqual(sev["media_as_subject"], "hard")
        self.assertEqual(sev["voting_ranked"], "hard")


class TestNewCli(unittest.TestCase):
    def test_checked_at_default_not_empty(self):
        path = os.path.join(ROOT, "data", "contests.json")
        if not os.path.exists(path):
            self.skipTest("缺少台账")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "radar.py"), path,
                            "--today", "2026-11-26", "--table"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_stats_date_aware(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "c.json")
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path, "--init"],
                           check=True, capture_output=True)
            for name, dl in (("已过期赛", "2026-11-20"), ("还在窗赛", "2026-12-20")):
                subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path, "--add",
                                "--name", name, "--organizer", "主办", "--cash-max", "10000",
                                "--hours", "10", "--deadline-reg", dl],
                               check=True, capture_output=True)
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path,
                                "--stats", "--today", "2026-11-26"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertIn("已过截止 1", r.stdout)
            self.assertIn("有效在窗 1", r.stdout)

    def test_dupes_detects_similar(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "c.json")
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path, "--init"],
                           check=True, capture_output=True)
            for name in ("2026 某人工智能大赛", "2026 某人工智能大赛（第二轮）"):
                subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path, "--add",
                                "--name", name, "--organizer", "同一主办"],
                               check=True, capture_output=True)
            r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "bank.py"), path, "--dupes"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertIn("疑似重复", r.stdout)

    def test_radar_report_splits_coverage_counts(self):
        if not os.path.exists(os.path.join(ROOT, "data", "contests.json")):
            self.skipTest("缺少台账")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, "radar.py"),
                            os.path.join(ROOT, "data", "contests.json"),
                            "--today", "2026-11-26", "--out-dir",
                            os.path.join(tempfile.mkdtemp(), "out")],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)


class TestRepoData(unittest.TestCase):
    def test_real_ledger_renders(self):
        path = os.path.join(ROOT, "data", "contests.json")
        if not os.path.exists(path):
            self.skipTest("没有 data/contests.json")
        with open(path, encoding="utf-8") as f:
            items = json.load(f)["items"]
        rows = [radar.evaluate(it, TODAY, PROFILE, SCOPE) for it in items]
        text = radar.render_screen(rows, "2026-11-20", PROFILE,
                                   {"checked_at": "x", "today_dt": TODAY},
                                   radar.load_json(os.path.join(ROOT, "data", "coverage.json"), {}),
                                   SCOPE)
        self.assertIn("今天做什么", text)


if __name__ == "__main__":
    unittest.main()
