import json
import os
import shutil
import subprocess
import unittest

from deploy import fit, model, pilot, requirements, site
from eval import build_cases

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T1 = [t for t in site.TASKS if t["id"] == "T1"]


class Model(unittest.TestCase):
    def test_pilot_cell_by_hand(self):
        r = model.run(T1, site.ASSUMPTIONS)
        # 300 kits x 45 s = 3.75 person-hours a shift; 3 shifts x 250 days; $32 an hour.
        self.assertAlmostEqual(r["labor_value"], 3.75 * 750 * 32, places=2)
        # 300 x 45 x 1.4 = 18,900 robot seconds vs 7.25 h x 3600 x 0.85 = 22,185 available.
        self.assertEqual(r["robots"], 1)
        self.assertAlmostEqual(r["utilization"], 18900 / 22185, places=4)
        # hands: 18,900 s x 750 shifts = 3,937.5 work hours; 3 weeks x 40 h = 120 h; two hands.
        self.assertAlmostEqual(r["hands_per_year"], 3937.5 / 120 * 2, places=2)

    def test_breakeven_is_breakeven(self):
        r = model.run(T1, site.ASSUMPTIONS)
        be = model.run(T1, {**site.ASSUMPTIONS, "hand_life_weeks": r["breakeven_hand_weeks"]})
        self.assertAlmostEqual(be["net_per_year"], 0, delta=200)

    def test_solver_matches_closed_form(self):
        r = model.run(T1, site.ASSUMPTIONS)
        s = model.solve(T1, site.ASSUMPTIONS, "hand_life_weeks", 0.5, 200)
        self.assertAlmostEqual(s, r["breakeven_hand_weeks"], places=1)

    def test_more_demand_adds_robots(self):
        big = [{**T1[0], "kits_per_shift": 900}]
        self.assertEqual(model.run(big, site.ASSUMPTIONS)["robots"], 3)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_javascript_model_matches_python(self):
        cases = []
        for t in site.TASKS:
            for change in ({}, {"hand_life_weeks": 12, "speed_vs_person": 1.0}, {"shifts_per_day": 2}):
                cases.append(([t], {**site.ASSUMPTIONS, **change}))
        js = ("const m=require(process.argv[1]);const c=JSON.parse(require('fs').readFileSync(0));"
              "process.stdout.write(JSON.stringify(c.map(([t,a])=>m.run(t,a))))")
        out = subprocess.run(["node", "-e", js, os.path.join(ROOT, "docs", "model.js")],
                             input=json.dumps(cases), capture_output=True, text=True, check=True)
        for (tasks, a), got in zip(cases, json.loads(out.stdout)):
            want = model.run(tasks, a)
            for k in ("robots", "labor_value", "annual_cost", "net_per_year", "hand_cost"):
                self.assertAlmostEqual(got[k], want[k], delta=0.02, msg=(tasks[0]["id"], k))


class Fit(unittest.TestCase):
    def test_blocked_and_ranked(self):
        rows = {r["id"]: r for r in fit.rank(site.TASKS, site.ROBOT)}
        self.assertEqual(rows["T5"]["verdict"], "not for the pilot")
        self.assertEqual(rows["T8"]["verdict"], "not for the pilot")
        self.assertEqual(fit.rank(site.TASKS, site.ROBOT)[0]["id"], "T1")


class Requirements(unittest.TestCase):
    def test_cases(self):
        cases = build_cases.build()
        self.assertEqual(len(cases), 24)
        self.assertEqual(len({c["id"] for c in cases}), 24)

    def test_cases_json_current(self):
        on_disk = json.load(open(os.path.join(ROOT, "eval", "cases.json")))
        self.assertEqual(on_disk, json.loads(json.dumps(build_cases.build())))

    def test_grading(self):
        exp = {"task_id": "T1", "kits_per_shift": 300, "person_cycle_s": None, "variants": None,
               "constraints": ["esd"], "safety": True}
        good = {**exp, "constraints": ["esd", "changeover"]}
        self.assertTrue(requirements.grade(good, exp)["passed"])
        invented = {**exp, "person_cycle_s": 60}
        self.assertTrue(requirements.grade(invented, exp)["critical"])
        no_safety = {**exp, "safety": False}
        self.assertTrue(requirements.grade(no_safety, exp)["critical"])
        two_extra = {**exp, "constraints": ["esd", "changeover", "label_peel"]}
        self.assertFalse(requirements.grade(two_extra, exp)["passed"])

    def test_keyword_baseline_fails_gate(self):
        cases = build_cases.build()
        grades = [requirements.grade(requirements.keyword_extract(c["note"]), c["expected"]) for c in cases]
        self.assertLess(sum(g["passed"] for g in grades), 22)
        self.assertGreater(sum(g["critical"] for g in grades), 0)


class Pilot(unittest.TestCase):
    def test_gates(self):
        r = pilot.assess(pilot.simulate())
        self.assertEqual(r["shadow_gate_day"], 12)
        self.assertEqual(r["live_gate_day"], 29)
        self.assertEqual(r["unplanned_hand_swaps"], 2)
        day17 = r["days"][16]
        self.assertFalse(day17["passed"])
        self.assertEqual(day17["streak"], 0)


if __name__ == "__main__":
    unittest.main()
