"""The deployment financial model for one robot cell.

For one job (or a set of jobs in one cell) and a set of assumptions it answers: how many robots,
how busy they are, how many operator hours the cell still needs, what the hands cost, what the
cell costs and frees per year, and the payback on the one-time integration. It also solves for the
break-even value of the three inputs that move the answer most (hand life, robot speed, and
interventions), so the pilot knows which number it has to prove.

The demo page runs the same model in JavaScript for its sliders; tests/test_model.py checks that
both give the same numbers.
"""

from __future__ import annotations

import math

MAX_UTILIZATION = 0.90   # plan robots so none runs above 90% of its available time
HOURS_PER_HAND_WEEK = 40.0


def run(tasks: list[dict], a: dict) -> dict:
    paid_h = a["shift_hours"] - a["paid_break_hours"]
    shifts_year = a["shifts_per_day"] * a["days_per_year"]
    avail_s = paid_h * 3600 * a["robot_uptime"]                  # robot seconds per shift

    kits = sum(t["kits_per_shift"] for t in tasks)
    person_s = sum(t["kits_per_shift"] * t["person_cycle_s"] for t in tasks)
    robot_s = person_s * a["speed_vs_person"]                    # robot work seconds per shift
    load = robot_s / avail_s                                     # robots' worth of work
    robots = max(1, math.ceil(load / MAX_UTILIZATION - 1e-9))
    utilization = load / robots

    person_hours_year = person_s / 3600 * shifts_year
    labor_value = person_hours_year * a["loaded_labor_per_hour"]

    intervention_h = kits * shifts_year * a["interventions_per_100_kits"] / 100 * a["minutes_per_intervention"] / 60
    watch_h = robots / a["robots_per_operator"] * a["operator_attention"] * paid_h * shifts_year
    operator_h = intervention_h + watch_h
    operator_cost = operator_h * a["loaded_labor_per_hour"]

    robot_work_h = robot_s / 3600 * shifts_year                  # hours the hands are actually working
    hand_life_h = a["hand_life_weeks"] * HOURS_PER_HAND_WEEK
    hands_year = robot_work_h / hand_life_h * 2                  # two hands per robot
    hand_cost = hands_year * a["hand_cost"]

    robot_cost = robots * a["robot_cost_per_year"]
    support_cost = robots * a["support_cost_per_year"]
    annual_cost = robot_cost + support_cost + operator_cost + hand_cost
    net = labor_value - annual_cost
    payback_months = a["integration_one_time"] / net * 12 if net > 0 else None

    # Break-even hand life: the hand life at which net = 0, with everything else fixed.
    room_for_hands = labor_value - (robot_cost + support_cost + operator_cost)
    breakeven_hand_weeks = (robot_work_h * 2 * a["hand_cost"] / room_for_hands / HOURS_PER_HAND_WEEK
                            if room_for_hands > 0 else None)

    return {
        "kits_per_shift": kits,
        "robots": robots,
        "utilization": round(utilization, 4),
        "person_hours_per_shift": round(person_s / 3600, 3),
        "person_hours_year": round(person_hours_year, 1),
        "labor_value": round(labor_value, 2),
        "intervention_hours_year": round(intervention_h, 1),
        "operator_hours_year": round(operator_h, 1),
        "operator_cost": round(operator_cost, 2),
        "hands_per_year": round(hands_year, 2),
        "hand_cost": round(hand_cost, 2),
        "robot_cost": round(robot_cost, 2),
        "support_cost": round(support_cost, 2),
        "annual_cost": round(annual_cost, 2),
        "net_per_year": round(net, 2),
        "payback_months": round(payback_months, 1) if payback_months is not None else None,
        "breakeven_hand_weeks": round(breakeven_hand_weeks, 2) if breakeven_hand_weeks is not None else None,
    }


def solve(tasks: list[dict], a: dict, key: str, lo: float, hi: float, target_months: float | None = None) -> float | None:
    """The value of `key` in [lo, hi] where the cell starts to break even (or to pay back within
    target_months), everything else held. None if no value in the range works. Bisection."""
    def ok(v):
        r = run(tasks, {**a, key: v})
        if target_months is None:
            return r["net_per_year"] >= 0
        return r["payback_months"] is not None and r["payback_months"] <= target_months
    ok_lo, ok_hi = ok(lo), ok(hi)
    if not ok_lo and not ok_hi:
        return None
    if ok_lo and ok_hi:
        return lo if key in ("hand_life_weeks",) else hi
    for _ in range(60):
        mid = (lo + hi) / 2
        if ok(mid) == ok_hi:
            hi = mid
        else:
            lo = mid
    return round(hi if ok_hi else lo, 3)


def what_has_to_be_true(tasks: list[dict], a: dict, target_months: float = 24.0) -> dict:
    """For each lever, the value it needs (others held) for break-even and for payback in target_months."""
    levers = {
        "hand_life_weeks": (0.5, 200.0),
        "speed_vs_person": (0.5, 3.0),
        "interventions_per_100_kits": (0.0, 50.0),
        "robot_cost_per_year": (0.0, 200000.0),
    }
    out = {}
    for k, (lo, hi) in levers.items():
        out[k] = {"now": a[k], "breakeven": solve(tasks, a, k, lo, hi),
                  f"payback_{int(target_months)}m": solve(tasks, a, k, lo, hi, target_months)}
    return out


def curve(tasks: list[dict], a: dict, weeks: list[float]) -> list[dict]:
    """Net value per year across a range of hand lives: the demo page's signature chart."""
    return [{"weeks": w, "net": run(tasks, {**a, "hand_life_weeks": w})["net_per_year"]} for w in weeks]
