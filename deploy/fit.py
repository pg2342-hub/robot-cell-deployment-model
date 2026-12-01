"""Robot-fit scoring for the jobs seen on a site walk.

Rules, not a model: each job starts at 100 and loses points for what makes a first pilot harder.
Two things block a job outright for the pilot: a part heavier than one hand can carry, and a job
that crosses a live forklift aisle. The score is for picking the FIRST cell, not for judging
whether a job can ever be automated.
"""

from __future__ import annotations

PENALTIES = [
    ("deformable", 15, "flexible parts (hoses, harnesses, bags)"),
    ("label_peel", 15, "peels and places a printed label"),
    ("fine_force", 10, "seats a clip or connector by feel"),
    ("line_stop", 10, "a missed kit stops the main line within the hour; needs a buffer"),
    ("esd", 5, "static-safe handling; needs a grounded cell"),
]
VARIANT_FREE = 2      # kit versions included before the score drops
VARIANT_PENALTY = 3   # points per kit version above that (each one is more post-training and more checks)
PILOT_MIN_SCORE = 75


def score(task: dict, robot: dict) -> dict:
    blockers, reasons = [], []
    if task["max_part_kg"] > robot["payload_kg_per_hand"]:
        blockers.append(f"heaviest part {task['max_part_kg']} kg is over the {robot['payload_kg_per_hand']} kg hand payload")
    if task["forklift_aisle"] and not robot["can_share_forklift_aisle"]:
        blockers.append("crosses a live forklift aisle")
    s = 100
    for field, pts, why in PENALTIES:
        if task[field]:
            s -= pts
            reasons.append(f"-{pts} {why}")
    extra = max(0, task["variants"] - VARIANT_FREE)
    if extra:
        s -= extra * VARIANT_PENALTY
        reasons.append(f"-{extra * VARIANT_PENALTY} {task['variants']} kit versions")
    person_hours = task["kits_per_shift"] * task["person_cycle_s"] / 3600
    if blockers:
        verdict = "not for the pilot"
    elif s >= PILOT_MIN_SCORE:
        verdict = "pilot candidate"
    else:
        verdict = "later phase"
    return {"id": task["id"], "name": task["name"], "score": s, "blockers": blockers,
            "reasons": reasons, "person_hours_per_shift": round(person_hours, 2), "verdict": verdict}


def rank(tasks: list[dict], robot: dict) -> list[dict]:
    """Pilot candidates first (by labor hours they free, then score), then later phase, then blocked."""
    order = {"pilot candidate": 0, "later phase": 1, "not for the pilot": 2}
    rows = [score(t, robot) for t in tasks]
    return sorted(rows, key=lambda r: (order[r["verdict"]], -r["person_hours_per_shift"], -r["score"]))
