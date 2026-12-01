"""Run everything and write eval/results/results.json (the demo page reads it).

1. Requirements gate: the keyword baseline and three Claude runs on the 24 interview notes.
   GO needs 22 of 24 on every run with no critical error.
2. Robot-fit ranking of the eight jobs seen on the walk.
3. The financial model for the pilot cell, today's assumptions and production targets, plus
   what has to be true for break-even.
4. The simulated 30-day pilot, checked day by day against the acceptance criteria.

    python3 -m eval.run_eval          # replay recorded Claude answers
    python3 -m eval.run_eval --live   # call Claude for anything not recorded
"""

from __future__ import annotations

import argparse
import json
import os

from deploy import fit, model, pilot, requirements, site

HERE = os.path.dirname(os.path.abspath(__file__))
GATE_PASS, RUNS = 22, 3
PILOT_TASK = "T1"
TARGETS = {"hand_life_weeks": 12.0, "speed_vs_person": 1.2, "interventions_per_100_kits": 1.0}


def run_setup(name, extract, cases):
    rows = []
    for c in cases:
        got = extract(c["note"])
        if got is None:
            rows.append({"id": c["id"], "missing": True})
            continue
        g = requirements.grade(got, c["expected"])
        rows.append({"id": c["id"], "got": {k: v for k, v in got.items() if k != "usage"}, **g})
    done = [r for r in rows if not r.get("missing")]
    passed = sum(r["passed"] for r in done)
    crit = sum(r["critical"] for r in done)
    return {"name": name, "rows": rows, "passed": passed, "critical": crit, "recorded": len(done),
            "total": len(cases), "go": len(done) == len(cases) and passed >= GATE_PASS and crit == 0}


def main(live: bool = False) -> dict:
    cases = json.load(open(os.path.join(HERE, "cases.json")))
    setups = [run_setup("keyword", requirements.keyword_extract, cases)]
    claude = []
    for i in range(1, RUNS + 1):
        ex = requirements.Claude(f"run{i}", live=live)
        setups.append(run_setup(f"claude_run{i}", ex, cases))
        claude.append(ex.cache)
    task = [t for t in site.TASKS if t["id"] == PILOT_TASK]
    a = site.ASSUMPTIONS
    target = {**a, **TARGETS}
    weeks = [1, 2, 3, 4, 6, 8, 10, 12, 16, 20, 26, 39, 52]
    out = {
        "gate": {"pass": GATE_PASS, "of": len(cases), "runs": RUNS,
                 "go": all(s["go"] for s in setups[1:])},
        "setups": setups,
        "cases": cases,
        "cost": requirements.cost(claude),
        "fit": fit.rank(site.TASKS, site.ROBOT),
        "tasks": site.TASKS,
        "robot": site.ROBOT,
        "assumptions": a,
        "targets": TARGETS,
        "pilot_task": PILOT_TASK,
        "model_today": model.run(task, a),
        "model_targets": model.run(task, target),
        "has_to_be_true": model.what_has_to_be_true(task, a),
        "curve_today": model.curve(task, a, weeks),
        "curve_parity": model.curve(task, {**a, "speed_vs_person": 1.0}, weeks),
        "pilot": pilot.assess(pilot.simulate()),
    }
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    with open(os.path.join(HERE, "results", "results.json"), "w") as f:
        json.dump(out, f, indent=1)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    r = main(ap.parse_args().live)
    for s in r["setups"]:
        print(f"{s['name']:12} {s['passed']}/{s['total']} passed, {s['critical']} critical, "
              f"{s['recorded']} recorded, {'GO' if s['go'] else 'NO-GO'}")
    print("gate", "GO" if r["gate"]["go"] else "NO-GO", "| cost", r["cost"])
    t, g = r["model_today"], r["model_targets"]
    print("today net", t["net_per_year"], "breakeven hand weeks", t["breakeven_hand_weeks"],
          "| targets net", g["net_per_year"], "payback", g["payback_months"])
    p = r["pilot"]
    print("pilot shadow gate day", p["shadow_gate_day"], "next-cell gate day", p["live_gate_day"])
