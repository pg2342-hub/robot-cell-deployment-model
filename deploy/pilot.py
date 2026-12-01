"""The pilot acceptance tracker: daily robot logs checked against the acceptance criteria.

The pilot runs in two phases, as in the plan:
- Shadow (up to 15 days): the robot builds kits in a parallel cell; every kit is checked and none
  goes to the line. People still build every kit the line uses.
- Live (from the day after the shadow gate is met): robot kits go to the line; one operator
  watches the cell and logs every time a person steps in.

The daily logs are simulated with problems planted by hand so the tracker's calls are easy to
follow: a worn hand on day 6, a new kit version on day 17 that the robot has not been trained on,
and a hand that fails early on day 19. Every number is synthetic.

Phase gates:
- Shadow to live: 5 passing days in a row in shadow, with no kit error that reached the check
  station unflagged on any of those days.
- Live to the next cell: 10 passing days in a row live.
"""

from __future__ import annotations

import random

CRITERIA = [
    # id, label, field, comparison, threshold
    ("accuracy", "Kit accuracy at the check station", "kit_accuracy", ">=", 0.995),
    ("interventions", "Interventions per 100 kits", "interventions_per_100", "<=", 2.0),
    ("throughput", "Kits built vs the shift plan", "throughput_vs_plan", ">=", 1.0),
    ("mtbi", "Minutes between interventions", "minutes_between_interventions", ">=", 30.0),
    ("safety", "Safety stops caused by the robot", "robot_safety_stops", "==", 0),
    ("hands", "Unplanned hand swaps", "unplanned_hand_swaps", "==", 0),
]
SHADOW_MAX = 15
SHADOW_STREAK, LIVE_STREAK = 5, 10
PLAN_KITS = 300 * 3          # kits per day: 300 a shift, three shifts
WORK_MINUTES = 7.25 * 60 * 3  # paid minutes per day


def _check(value, op, threshold) -> bool:
    return {">=": value >= threshold, "<=": value <= threshold, "==": value == threshold}[op]


def simulate(seed: int = 7, total_days: int = 30) -> list[dict]:
    """Daily logs for one cell. The cell stays in shadow until the shadow gate is met (at most
    SHADOW_MAX days), then goes live; the logs do not know the gate, the gate reads the logs."""
    rng = random.Random(seed)
    days, streak, phase = [], 0, "shadow"
    for d in range(1, total_days + 1):
        learning = max(0.0, 1 - d / 9)                       # post-training settles over about nine days
        errors_rate = 0.002 + 0.010 * learning + rng.uniform(0, 0.0015)
        ipk = 0.9 + 3.5 * learning + rng.uniform(0, 0.4)
        tvp = 0.95 + 0.07 * (1 - learning) + rng.uniform(-0.008, 0.008)
        note = ""
        unplanned = 0
        if d == 6:      # the first hand wears out mid-shift
            unplanned, ipk, tvp = 1, ipk + 1.2, tvp - 0.06
            note = "Left hand swapped mid-shift; grip slipping on small screws"
        if d == 17:     # a new kit version arrives with one day's notice
            errors_rate, ipk, tvp = 0.011, 3.4, 0.95
            note = "New board version added with one day's notice; robot not yet trained on it"
        if d == 18:
            errors_rate, ipk = 0.006, 2.6
            note = "Post-training on the new version; second shift back to normal"
        if d == 19:     # a hand fails early
            unplanned, ipk, tvp = 1, ipk + 0.9, tvp - 0.04
            note = "Right hand fingertip sensor failed early; swapped from spares"
        kits = round(PLAN_KITS * tvp)
        errors = round(kits * errors_rate)
        interventions = max(1, round(kits * ipk / 100))
        row = {
            "day": d, "phase": phase, "kits": kits, "kit_errors": errors,
            "interventions": interventions, "unplanned_hand_swaps": unplanned,
            "robot_safety_stops": 0,
            "kit_accuracy": round(1 - errors / kits, 4),
            "interventions_per_100": round(interventions / kits * 100, 2),
            "throughput_vs_plan": round(kits / PLAN_KITS, 3),
            "minutes_between_interventions": round(WORK_MINUTES / interventions, 1),
            "hand_hours": round(kits * 45 * 1.4 / 3600, 1),
            "note": note,
        }
        days.append(row)
        if phase == "shadow":
            streak = streak + 1 if all(_check(row[f], op, t) for _, _, f, op, t in CRITERIA) else 0
            if streak >= SHADOW_STREAK or d >= SHADOW_MAX:
                phase = "live" if streak >= SHADOW_STREAK else "shadow"
    return days


def assess(days: list[dict]) -> dict:
    """Pass/fail per criterion per day, the streaks, and the phase gate calls."""
    out, streak = [], 0
    shadow_gate_day = live_gate_day = None
    for day in days:
        checks = {cid: _check(day[field], op, thr) for cid, _, field, op, thr in CRITERIA}
        passed = all(checks.values())
        if day["phase"] == "live" and out and out[-1]["phase"] == "shadow":
            streak = 0  # the live streak starts fresh
        streak = streak + 1 if passed else 0
        if day["phase"] == "shadow" and shadow_gate_day is None and streak >= SHADOW_STREAK:
            shadow_gate_day = day["day"]
        if day["phase"] == "live" and live_gate_day is None and streak >= LIVE_STREAK:
            live_gate_day = day["day"]
        out.append({**day, "checks": checks, "passed": passed, "streak": streak})
    live = [d for d in out if d["phase"] == "live"]
    return {
        "days": out,
        "criteria": [{"id": c[0], "label": c[1], "field": c[2], "op": c[3], "threshold": c[4]} for c in CRITERIA],
        "shadow_gate_day": shadow_gate_day,
        "live_gate_day": live_gate_day,
        "go_live": shadow_gate_day is not None,
        "next_cell": live_gate_day is not None,
        "live_days_passed": sum(d["passed"] for d in live),
        "live_days": len(live),
        "hand_hours_total": round(sum(d["hand_hours"] for d in out), 1),
        "unplanned_hand_swaps": sum(d["unplanned_hand_swaps"] for d in out),
    }
