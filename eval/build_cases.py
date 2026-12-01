"""The 24 operator interview notes and what a careful scoper would pull out of each.

Each note is what a deployment lead types up after talking to one kitter or lead on the floor.
They are written to sound like the floor: numbers that changed, numbers given as "about", safety
said sideways ("the tuggers cut through there"), and notes that give no number at all. The label
is the structured requirement: which job, the three numbers that feed the model (only when the
note states them; otherwise null), the constraints from a fixed list, and whether there is a
safety point.

    python3 -m eval.build_cases     # writes eval/cases.json
"""

from __future__ import annotations

import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

CONSTRAINTS = ["esd", "line_stop", "forklift_aisle", "heavy_part", "deformable", "fine_force",
               "label_peel", "quality_hold", "changeover"]


def c(i, task, note, kits=None, cycle=None, variants=None, constraints=(), safety=False):
    return {"id": f"N{i:02d}", "note": note,
            "expected": {"task_id": task, "kits_per_shift": kits, "person_cycle_s": cycle,
                         "variants": variants, "constraints": sorted(constraints), "safety": safety}}


CASES = [
    c(1, "T1", "Talked to the day-shift kitter on the control board kits. She builds about 300 a shift, "
      "roughly 45 seconds each once the bins are full. Wrist strap the whole time, the boards are static sensitive.",
      kits=300, cycle=45, constraints=["esd"]),
    c(2, "T1", "Control board hardware: there are four versions now, the new dryer board added one. "
      "Kitter says the screws for version C and D look almost the same, that is where the mistakes happen.",
      variants=4),
    c(3, "T2", "Hinge kits are the easy ones, everybody says so. Five parts, two versions, "
      "we used to need 250 a shift but since the line speed went up it is 300.",
      kits=300, variants=2),
    c(4, "T2", "Lead on second shift: hinge kit takes her 30 seconds, new people take closer to a minute. "
      "Nothing in there can stop the line, they keep half a cart of spare kits.",
      cycle=30),
    c(5, "T3", "Hose and clamp kit. The hoses flop around and have to be coiled into the bag a certain way. "
      "The clamp has to click onto the hose end before it goes in. If this kit is short the line is down inside the hour.",
      constraints=["deformable", "fine_force", "line_stop"]),
    c(6, "T3", "Hose kit cycle is about 50 seconds. One kitter pinched two fingers on the clamp pliers last month, "
      "so now there is a guard on the bench.",
      cycle=50, safety=True),
    c(7, "T4", "Harness bags: six harness versions, each gets a printed label peeled off the roll and stuck on the bag. "
      "Wrong harness on the line is a quality hold on the whole lot.",
      variants=6, constraints=["label_peel", "quality_hold"]),
    c(8, "T4", "Harness kitter says 55 seconds is the standard but with a label jam it can be two minutes. "
      "Line stops if harness bags run out, they only keep 20 minutes of buffer.",
      cycle=55, constraints=["label_peel", "line_stop"]),
    c(9, "T5", "Drum bearing kit. The bearing is the heavy one, about ten pounds, they lift it out of a deep bin. "
      "Ergonomics flagged it for lifting this year.",
      constraints=["heavy_part"], safety=True),
    c(10, "T5", "Bearing kits run 300 a shift at about 40 seconds. Short bearing kit stops the drum line, "
      "no buffer because the carts are heavy.",
      kits=300, cycle=40, constraints=["line_stop"]),
    c(11, "T6", "Dispenser kit: five small plastic parts, the tabs snap off if you push too hard, "
      "kitter seats the lid clip with her thumb so it does not rattle in the tray.",
      constraints=["fine_force"]),
    c(12, "T6", "Detergent dispenser, three versions, 35 seconds a kit. When they switch versions mid-shift "
      "the old parts have to be cleared off the bench first or they get mixed.",
      cycle=35, variants=3, constraints=["changeover"]),
    c(13, "T7", "Service parts packing. Twelve different parts go out this way. Box, tape, print the label, "
      "peel it and stick it square or the scanner at shipping rejects it.",
      variants=12, constraints=["label_peel"]),
    c(14, "T7", "Packer says 120 boxes a shift, a bit over a minute each. Box cutter is on a lanyard after someone "
      "cut a hand.",
      kits=120, safety=True),
    c(15, "T8", "Tote refill: totes go from the supermarket rack to the line, about 90 trips a shift. "
      "The tuggers and forklifts cut through that aisle all day, you have to watch your back.",
      kits=90, constraints=["forklift_aisle"], safety=True),
    c(16, "T8", "Full totes are 25 pounds or so. If a tote is late the station starves, "
      "that is the most common line stop in this area.",
      constraints=["heavy_part", "line_stop"], safety=True),
    c(17, "T1", "Night shift on the board kits says the count on nights is lower, maybe 280, "
      "but the plan says 300 for every shift and that is what they get measured on.",
      kits=300),
    c(18, "T2", "Hinge kitter asked if the robot would have to stop when she walks past. "
      "She works the bench right next to it. No safety issue today, just wants to know.",
      safety=True),
    c(19, "T3", "Hose kit has three versions by hose length. The 1.2 m hose is the one that tangles. "
      "No numbers on time, the lead said it depends who is on.",
      variants=3, constraints=["deformable"]),
    c(20, "T6", "Dispenser kits are the ones QA audits most, one wrong lid and the lot is on hold until it is sorted. "
      "300 a shift.",
      kits=300, constraints=["quality_hold"]),
    c(21, "T4", "Harness kits: they want 300 a shift. Kitter says bags tear if you stuff them, the harness has to go "
      "in folded the right way first.",
      kits=300, constraints=["deformable"]),
    c(22, "T1", "Board kit lead: what good looks like for her is zero wrong screws reaching the line. "
      "She would rather a kit be flagged and held than go out wrong. No time numbers given."),
    c(23, "T7", "Service packing changes part every few boxes because orders are mixed, "
      "so the bench is reset a lot. The heaviest box is a pump at about two and a half pounds, nothing heavy.",
      constraints=["changeover"]),
    c(24, "T5", "Bearing kit: two versions, washer and dryer. Kitter wears a back belt because the bearings are heavy. "
      "She said the old target was 45 seconds and engineering cut it to 40 in the spring.",
      cycle=40, variants=2, constraints=["heavy_part"], safety=True),
]


def build() -> list[dict]:
    for case in CASES:
        bad = set(case["expected"]["constraints"]) - set(CONSTRAINTS)
        assert not bad, (case["id"], bad)
    return CASES


if __name__ == "__main__":
    with open(os.path.join(HERE, "cases.json"), "w") as f:
        json.dump(build(), f, indent=1)
    print(len(CASES), "cases written")
