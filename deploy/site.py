"""The example site: what a deployment lead brings back from a site visit.

One kitting area at an appliance plant. Eight jobs were seen on the walk. Every number here is
made up for the example and stated as an assumption; on a real deployment each one comes from the
site's own time studies, the line's build plan and the robot maker's spec sheet.
"""

from __future__ import annotations

# The robot being scoped: a wheeled two-arm robot with dexterous hands. These limits are
# assumptions for the example, not any maker's published spec.
ROBOT = {
    "payload_kg_per_hand": 3.0,
    "can_share_forklift_aisle": False,  # pilot rule: no robot in a live forklift aisle
}

# What each job looks like on the walk.
#   kits_per_shift   demand from the line's build plan
#   person_cycle_s   a trained kitter's time per kit (stopwatch on the walk)
#   parts / variants parts per kit, and how many kit versions the line runs
#   max_part_kg      heaviest single part
#   deformable       hoses, harnesses, bags
#   fine_force       seating a clip or connector by feel
#   label_peel       peeling and placing a printed label
#   forklift_aisle   the job crosses a live forklift aisle
#   esd              parts need static-safe handling
#   line_stop        a missed kit stops the main line within the hour
TASKS = [
    {"id": "T1", "name": "Control board hardware kit", "kits_per_shift": 300, "person_cycle_s": 45,
     "parts": 7, "variants": 4, "max_part_kg": 0.4, "deformable": False, "fine_force": False,
     "label_peel": False, "forklift_aisle": False, "esd": True, "line_stop": False},
    {"id": "T2", "name": "Door hinge hardware kit", "kits_per_shift": 300, "person_cycle_s": 30,
     "parts": 5, "variants": 2, "max_part_kg": 0.3, "deformable": False, "fine_force": False,
     "label_peel": False, "forklift_aisle": False, "esd": False, "line_stop": False},
    {"id": "T3", "name": "Hose and clamp kit", "kits_per_shift": 300, "person_cycle_s": 50,
     "parts": 6, "variants": 3, "max_part_kg": 0.6, "deformable": True, "fine_force": True,
     "label_peel": False, "forklift_aisle": False, "esd": False, "line_stop": True},
    {"id": "T4", "name": "Wire harness bag kit", "kits_per_shift": 300, "person_cycle_s": 55,
     "parts": 4, "variants": 6, "max_part_kg": 0.5, "deformable": True, "fine_force": False,
     "label_peel": True, "forklift_aisle": False, "esd": False, "line_stop": True},
    {"id": "T5", "name": "Drum bearing kit", "kits_per_shift": 300, "person_cycle_s": 40,
     "parts": 3, "variants": 2, "max_part_kg": 4.5, "deformable": False, "fine_force": False,
     "label_peel": False, "forklift_aisle": False, "esd": False, "line_stop": True},
    {"id": "T6", "name": "Detergent dispenser kit", "kits_per_shift": 300, "person_cycle_s": 35,
     "parts": 5, "variants": 3, "max_part_kg": 0.2, "deformable": False, "fine_force": True,
     "label_peel": False, "forklift_aisle": False, "esd": False, "line_stop": False},
    {"id": "T7", "name": "Service part packing", "kits_per_shift": 120, "person_cycle_s": 70,
     "parts": 3, "variants": 12, "max_part_kg": 1.2, "deformable": False, "fine_force": False,
     "label_peel": True, "forklift_aisle": False, "esd": False, "line_stop": False},
    {"id": "T8", "name": "Line-side tote refill", "kits_per_shift": 90, "person_cycle_s": 120,
     "parts": 1, "variants": 8, "max_part_kg": 12.0, "deformable": False, "fine_force": False,
     "label_peel": False, "forklift_aisle": True, "esd": False, "line_stop": True},
]

# Plant and cost assumptions for the financial model. Every one is a slider on the demo page.
ASSUMPTIONS = {
    "shift_hours": 8.0,
    "paid_break_hours": 0.75,
    "shifts_per_day": 3,
    "days_per_year": 250,
    "loaded_labor_per_hour": 32.0,     # wage plus benefits, a public proxy until the site gives its own
    "speed_vs_person": 1.4,            # the robot takes 1.4x a trained person's cycle time
    "robot_uptime": 0.85,              # share of scheduled time the robot is able to work
    "interventions_per_100_kits": 2.0, # times a person steps in, per 100 kits
    "minutes_per_intervention": 3.0,
    "robots_per_operator": 4,          # one operator watches this many robots when live
    "operator_attention": 0.25,        # share of the operator's shift spent on the robots outside interventions
    "robot_cost_per_year": 36000.0,    # assumed lease or service fee per robot per year
    "hand_life_weeks": 3.0,            # weeks of one-shift work (40 working hours a week) before a hand is replaced
    "hand_cost": 1200.0,               # assumed cost of one replacement hand
    "support_cost_per_year": 8000.0,   # remote support and spares per robot
    "integration_one_time": 90000.0,   # cell build, fixtures, safety review, post-training
}
