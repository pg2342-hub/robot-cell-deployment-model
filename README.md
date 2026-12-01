# robot-cell-deployment-model

[![tests](https://github.com/pg2342-hub/robot-cell-deployment-model/actions/workflows/ci.yml/badge.svg)](https://github.com/pg2342-hub/robot-cell-deployment-model/actions/workflows/ci.yml)

Demo page: https://pranavgudise.dev/robot-cell-deployment-model/

Scoping a robot cell starts on the floor: a walk of the area, a stopwatch, and short talks with the people who do the work. This build turns that into a deployment plan for a kitting area, in four parts:

1. **Which jobs go first** (`deploy/fit.py`). Eight jobs seen on the walk, each scored for a first pilot. A part over the hand's payload or a live forklift aisle rules a job out; flexible parts, label peeling, seating by feel, line-stop risk, static-safe handling and many kit versions cost points.
2. **Requirements from operator notes** (`deploy/requirements.py`). Claude turns each note a deployment lead types after a talk on the floor into a structured requirement: the job, the three numbers the model needs (only when the note states them), constraints from a fixed list, and any safety point. Rules grade it on 24 notes. Inventing a number, getting one wrong, or missing a safety or line-stop point is critical.
3. **The financial model** (`deploy/model.py`, and `docs/model.js` for the page's sliders). Robots needed and how busy they are, operator hours, hands used, annual cost against the kitting time freed, payback on the one-time integration, and the break-even value of the inputs that move the answer most.
4. **The pilot tracker** (`deploy/pilot.py`). Thirty days of daily logs checked against six acceptance criteria. Shadow until five passing days in a row, then live; ten passing live days in a row earn the next cell.

## Results

| Requirements gate (24 notes, GO = 22 on each of 3 runs, no critical) | Passed | Critical | Call |
|---|---|---|---|
| Keyword pass | 15 | 5 | NO-GO |
| Claude, runs 1 to 3 | 23, 23, 23 | 0 | GO |

Claude's one miss on every run is note N10: it flagged a safety point from "the carts are heavy", which the label does not count. The 72 recorded calls cost $0.58 (under a cent and about 1.4 s per note).

The pilot cell (control board hardware kit, 300 kits a shift, three shifts) under the stated assumptions:

| | Pilot assumptions | Production targets |
|---|---|---|
| Hand life, cycle vs a person, interventions per 100 kits | 3 weeks, 1.4x, 2 | 12 weeks, 1.2x, 1 |
| Kitting time freed a year | $90,000 | $90,000 |
| Cost a year (robot fee, hands, operator time, support) | $140,825 | $75,350 |
| Net a year | -$50,825 | $14,650 |
| Break-even hand life | 8.5 weeks | 6.4 weeks |

Hands are the biggest cost line under the pilot assumptions. The pilot's job is to measure hand life, cycle time and interventions on the floor, because those three numbers decide whether the next cell pays.

The simulated pilot meets the shadow gate on day 12 and earns the next cell on day 29, after a new kit version (day 17) and an early hand failure (day 19) reset the live streak.

## Run it

Python 3.10+, standard library only (the `anthropic` package is needed only to refresh the Claude runs; node is needed only for the test that checks the page's model against the Python one).

```
python3 -m eval.run_eval        # gate, fit ranking, model and pilot; writes eval/results/results.json
python3 -m unittest             # tests
python3 scripts/build_demo.py   # rebuild docs/index.html
```

Claude's answers are recorded in `data/claude/` (model `claude-opus-5-5`, structured JSON output, effort low). The `claude runs` GitHub Action refreshes them when the prompt or the notes change.

## Data

Everything is synthetic. The site, its jobs, the operator notes and the pilot logs are invented for the example, and the pilot's problems are planted by hand. Robot limits, the robot fee, hand cost and hand life are assumptions, not any maker's figures; on a real deployment the site's own rates and time studies and the robot's measured numbers replace them.
