"""Build docs/index.html from eval/results/results.json, then add the shared chrome.

    python3 scripts/build_demo.py
"""

from __future__ import annotations

import html
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "robot-cell-deployment-model"
CSS = open(os.path.join(ROOT, "scripts", "_starter_css.txt")).read()
E = html.escape
CNAMES = {"esd": "static-safe", "line_stop": "line stop", "forklift_aisle": "forklift aisle",
          "heavy_part": "heavy part", "deformable": "flexible parts", "fine_force": "seat by feel",
          "label_peel": "label peel", "quality_hold": "quality hold", "changeover": "changeover"}
NUM_NAMES = {"kits_per_shift": "kits/shift", "person_cycle_s": "s/kit", "variants": "versions"}

# Sliders on the first screen: key, label, min, max, step, unit format
SLIDERS = [
    ("hand_life_weeks", "Hand life", 2, 52, 1, "{v} weeks"),
    ("speed_vs_person", "Robot cycle vs a person", 0.8, 2.0, 0.05, "{v}x"),
    ("interventions_per_100_kits", "Interventions per 100 kits", 0, 8, 0.25, "{v}"),
    ("robot_cost_per_year", "Robot fee per year", 10000, 120000, 1000, "${v}"),
    ("hand_cost", "Cost of one hand", 300, 6000, 100, "${v}"),
    ("loaded_labor_per_hour", "Loaded labor rate", 18, 60, 1, "${v}/h"),
    ("shifts_per_day", "Shifts a day", 1, 3, 1, "{v}"),
    ("integration_one_time", "One-time integration", 20000, 300000, 5000, "${v}"),
]


def usd(n) -> str:
    return ("-" if n < 0 else "") + f"${abs(n):,.0f}"


def verdict(res: dict) -> str:
    g = res["gate"]
    rows = []
    names = {"keyword": ("Keyword pass", "Regex for numbers, keyword lists for constraints and safety")}
    for i in range(1, g["runs"] + 1):
        names[f"claude_run{i}"] = (f"Claude, run {i}", "Reads the note with the site's job list; returns the schema")
    for s in res["setups"]:
        label, desc = names[s["name"]]
        cells = []
        for idx, r in enumerate(s["rows"], 1):
            if r.get("missing"):
                cls, word = "fail pendc", "not recorded"
            elif r["critical"]:
                cls, word = "crit", "critical error"
            elif r["passed"]:
                cls, word = "pass", "passed"
            else:
                cls, word = "fail", "failed"
            cells.append(f'<a class="cell {cls}" href="#case-{idx}" data-case="{idx}" '
                         f'aria-label="{E(label)} note {idx} {word}"></a>')
        if s["recorded"] < s["total"]:
            score = f'<b>{s["recorded"]}</b><span>of {s["total"]} recorded<br>run pending</span>'
            badge = '<span class="gate pend">PENDING</span>'
        else:
            score = f'<b>{s["passed"]}</b><span>of {s["total"]} passed<br>{s["critical"]} critical</span>'
            badge = '<span class="gate go">GO</span>' if s["go"] else '<span class="gate nogo">NO-GO</span>'
        rows.append(f'<div class="vrow"><div class="vwho"><b>{E(label)}</b><span>{E(desc)}</span></div>'
                    f'<div class="strip" role="group" aria-label="{E(label)}: every note">{"".join(cells)}</div>'
                    f'<div class="vscore">{score}</div>{badge}</div>')
    return (f'<section class="verdict" aria-labelledby="gate-h"><div class="vhead"><h2 id="gate-h">Same {g["of"]} '
            f'interview notes, same gate</h2><p>Gate: <b>{g["pass"]} of {g["of"]} on each of {g["runs"]} runs, '
            f'no critical error</b></p></div>{"".join(rows)}<div class="legend"><span><i class="pass"></i>Passed</span>'
            '<span><i class="fail"></i>Failed</span><span><i class="crit"></i>Critical: invented or wrong number, '
            'or a missed safety or line-stop point</span><span>Select a square to read the note.</span></div></section>')


def fmt_req(d: dict) -> str:
    nums = ", ".join(f"{NUM_NAMES[k]} {d[k]}" for k in NUM_NAMES if d.get(k) is not None) or "no numbers"
    cons = ", ".join(CNAMES[c] for c in d.get("constraints", [])) or "no constraints"
    return f'{E(d["task_id"])} · {E(nums)} · {E(cons)}{" · <b>safety</b>" if d.get("safety") else ""}'


def case_table(res: dict) -> str:
    claude = res["setups"][1]
    kw = res["setups"][0]
    rows = []
    for idx, c in enumerate(res["cases"], 1):
        def cell(r):
            if r.get("missing"):
                return '<td class="v">not recorded</td>'
            if r["passed"]:
                return f'<td class="v ok">Pass<div class="why">{fmt_req(r["got"])}</div></td>'
            cls = "v bad crit" if r["critical"] else "v bad"
            return f'<td class="{cls}">{E("; ".join(r["problems"]))}</td>'
        tier = "crit" if (not claude["rows"][idx - 1].get("missing") and claude["rows"][idx - 1]["critical"]) else (
            "fail" if not claude["rows"][idx - 1].get("missing") and not claude["rows"][idx - 1]["passed"] else "pass")
        rows.append(f'<tr id="case-{idx}" data-tier="{tier}"><td class="n">{E(c["id"])}</td>'
                    f'<td class="tx">{E(c["note"])}</td><td class="tx exp">{fmt_req(c["expected"])}</td>'
                    f'{cell(kw["rows"][idx - 1])}{cell(claude["rows"][idx - 1])}</tr>')
    return ('<div class="scroll"><table class="t" id="cases"><thead><tr><th>#</th><th>Operator note</th>'
            '<th>Expected requirement</th><th>Keyword pass</th><th>Claude, run 1</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def fit_table(res: dict) -> str:
    rows = []
    for r in res["fit"]:
        why = "; ".join(r["blockers"] or r["reasons"]) or "nothing that makes a first pilot harder"
        badge = {"pilot candidate": "go", "later phase": "part", "not for the pilot": "nogo"}[r["verdict"]]
        rows.append(f'<tr><td class="n">{r["id"]}</td><td>{E(r["name"])}</td><td class="n">{r["score"]}</td>'
                    f'<td class="n">{r["person_hours_per_shift"]:.2f}</td><td class="tx ch">{E(why)}</td>'
                    f'<td><span class="badge {badge}">{E(r["verdict"])}</span></td></tr>')
    return ('<div class="scroll"><table class="t"><thead><tr><th>#</th><th>Job</th><th>Fit</th>'
            '<th>Person-hours a shift</th><th>Why</th><th>Call</th></tr></thead><tbody>' + "".join(rows)
            + "</tbody></table></div>")


def pilot_board(res: dict) -> str:
    p = res["pilot"]
    crit = {c["id"]: c for c in p["criteria"]}
    tiles = []
    for d in p["days"]:
        cls = ("pass" if d["passed"] else "fail") + (" live" if d["phase"] == "live" else " shadow")
        if d["day"] in (p["shadow_gate_day"], p["live_gate_day"]):
            cls += " gated"
        tiles.append(f'<button type="button" class="day {cls}" data-day="{d["day"]}" '
                     f'aria-label="Day {d["day"]}, {d["phase"]}, {"passed" if d["passed"] else "failed"}">'
                     f'<span>{d["day"]}</span></button>')
    details = []
    for d in p["days"]:
        lines = []
        for cid, ok in d["checks"].items():
            c = crit[cid]
            val = d[c["field"]]
            shown = f"{val * 100:.2f}%" if cid == "accuracy" else (f"{val * 100:.1f}%" if cid == "throughput" else f"{val}")
            thr = c["threshold"]
            tshown = f"{thr * 100:.1f}%" if cid in ("accuracy", "throughput") else f"{thr:g}"
            lines.append(f'<tr><td>{E(c["label"])}</td><td class="n">{shown}</td>'
                         f'<td class="n">{E(c["op"].replace(">=", "at least ").replace("<=", "at most ").replace("==", ""))}{tshown}</td>'
                         f'<td class="v {"ok" if ok else "bad"}">{"Pass" if ok else "Fail"}</td></tr>')
        note = f'<p class="dnote">{E(d["note"])}</p>' if d["note"] else ""
        details.append(f'<div class="dday" data-day="{d["day"]}" hidden><h3>Day {d["day"]}, {d["phase"]}: '
                       f'{"passed" if d["passed"] else "failed"}, streak {d["streak"]}</h3>{note}'
                       f'<p class="ch">{d["kits"]} kits built, {d["kit_errors"]} kit errors caught at the check station, '
                       f'{d["interventions"]} interventions, {d["hand_hours"]} hand-hours.</p>'
                       f'<table class="t mini"><thead><tr><th>Criterion</th><th>Today</th><th>Needs</th><th></th></tr></thead>'
                       f'<tbody>{"".join(lines)}</tbody></table></div>')
    live_days = [d for d in p["days"] if d["phase"] == "live"]
    stats = "".join([
        f'<div class="st"><span>Shadow gate met</span><b>Day {p["shadow_gate_day"]}</b><i>5 passing days in a row; live from day {p["shadow_gate_day"] + 1}</i></div>',
        f'<div class="st"><span>Next cell earned</span><b>Day {p["live_gate_day"]}</b><i>10 passing live days in a row</i></div>',
        f'<div class="st"><span>Live days passed</span><b>{p["live_days_passed"]} of {len(live_days)}</b><i>a new kit version and a hand failure reset the streak</i></div>',
        f'<div class="st"><span>Unplanned hand swaps</span><b>{p["unplanned_hand_swaps"]}</b><i>{p["hand_hours_total"]:,.0f} hand-hours logged</i></div>',
    ])
    return (f'<div class="sum">{stats}</div><div class="days" role="group" aria-label="Pilot days">{"".join(tiles)}</div>'
            '<div class="legend inl"><span><i class="pass"></i>Day passed every criterion</span><span><i class="fail"></i>Day failed one or more</span>'
            '<span><i class="shd"></i>Shadow (kits checked, none sent to the line)</span><span><i class="gt"></i>Gate met</span></div>'
            + "".join(details))


def criteria_list(res: dict) -> str:
    items = []
    for c in res["pilot"]["criteria"]:
        thr = c["threshold"]
        t = f"{thr * 100:.1f}%" if c["id"] in ("accuracy", "throughput") else f"{thr:g}"
        op = {">=": "at least", "<=": "at most", "==": "exactly"}[c["op"]]
        items.append(f"<li>{E(c['label'])}: {op} {t}</li>")
    return "<ul class='crit'>" + "".join(items) + "</ul>"


def build() -> str:
    res = json.load(open(os.path.join(ROOT, "eval", "results", "results.json")))
    model_js = open(os.path.join(ROOT, "docs", "model.js")).read()
    today, tgt = res["model_today"], res["model_targets"]
    data = {"tasks": res["tasks"], "assumptions": res["assumptions"], "targets": res["targets"],
            "fit": [{"id": r["id"], "verdict": r["verdict"]} for r in res["fit"]]}
    cands = [r for r in res["fit"] if r["verdict"] == "pilot candidate"]
    seg = "".join(f'<button type="button" role="radio" aria-checked="{"true" if i == 0 else "false"}" data-job="{r["id"]}">'
                  f'{r["id"]}&nbsp; <span>{E(r["name"].replace(" kit", "").replace(" hardware", ""))}</span></button>'
                  for i, r in enumerate(cands))
    scen = ('<button type="button" role="radio" aria-checked="true" data-sc="today">Pilot assumptions</button>'
            '<button type="button" role="radio" aria-checked="false" data-sc="targets">Production targets</button>')
    sliders = "".join(
        f'<label class="sl"><span>{E(lbl)} <output data-for="{k}"></output></span>'
        f'<input type="range" data-k="{k}" data-fmt="{E(fmt)}" min="{lo}" max="{hi}" step="{st}"></label>'
        for k, lbl, lo, hi, st, fmt in SLIDERS)
    claude_runs = res["setups"][1:]
    recorded = all(s["recorded"] == s["total"] for s in claude_runs)
    if recorded:
        gate_line = (f'Claude scored {", ".join(str(s["passed"]) for s in claude_runs)} of {res["gate"]["of"]} on three runs '
                     f'with {sum(s["critical"] for s in claude_runs)} critical errors; the keyword pass scored '
                     f'{res["setups"][0]["passed"]} with {res["setups"][0]["critical"]} critical.')
    else:
        gate_line = "Claude runs are not recorded yet; the keyword pass scores " + str(res["setups"][0]["passed"]) + "."
    cost = res["cost"]
    cost_line = (f' {cost["calls"]} recorded Claude calls cost ${cost["usd_total"]:.2f} in all (about '
                 f'${cost["usd_per_note"]:.3f} and {cost["median_seconds"]} s per note).') if cost["calls"] else ""
    desc = (f"Scopes a robot kitting cell from a site walk: the pilot cell needs hands that last about "
            f"{today['breakeven_hand_weeks']:.1f} weeks to break even under the stated assumptions. {gate_line}")
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Robot cell deployment model</title>
<meta name="description" content="{E(desc)}">
{CSS}
.tool{{margin:36px 0 0;border:1px solid var(--rule);border-radius:16px;background:#fbfaf6;display:grid;grid-template-columns:minmax(0,340px) minmax(0,1fr)}}
.tool .in{{padding:20px 22px;border-right:1px solid var(--rule)}}
.tool .out{{padding:20px 24px 22px}}
.tool h2{{all:unset;display:block;font:300 22px/1.2 var(--serif);margin:0 0 12px}}
.tool .seg{{margin:0 0 12px;border-radius:14px;display:grid;grid-template-columns:1fr;width:100%}}
.tool .seg button{{text-align:left;border-radius:10px}}
#scen{{grid-template-columns:1fr 1fr}}#scen button{{text-align:center}}
.sl{{display:block;margin:0 0 12px;font-size:14px}}
.sl span{{display:flex;justify-content:space-between;gap:8px;color:var(--ink-2)}}
.sl output{{color:var(--ink);font-family:var(--mono);font-size:13px}}
.sl input{{width:100%;accent-color:var(--green)}}
.big{{display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 18px;margin:0 0 6px}}
.big b{{font:300 46px/1 var(--serif);font-variant-numeric:tabular-nums}}
.big span{{color:var(--ink-2);font-size:15px}}
.big .badge{{font-size:12px}}
.kp{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:16px 0 4px;padding:14px 0;border-top:1px solid var(--rule);border-bottom:1px solid var(--rule)}}
.st span{{display:block;font-size:13px;color:var(--ink-2)}}
.st b{{display:block;font:300 28px/1.15 var(--serif);font-variant-numeric:tabular-nums;margin-top:4px}}
.st i{{display:block;font-style:normal;font-size:12px;color:var(--ink-2);margin-top:2px}}
.wf{{margin:14px 0 0}}
.wf .r{{display:grid;grid-template-columns:11em minmax(0,1fr) 6.5em;align-items:center;gap:10px;font-size:14px;margin:6px 0}}
.wf .bar{{height:14px;border-radius:3px;background:var(--green)}}
.wf .bar.cost{{background:var(--ink)}}
.wf .bar.net.neg{{background:transparent;border:1.5px solid var(--ink)}}
.wf .val{{text-align:right;font-variant-numeric:tabular-nums;font-family:var(--mono);font-size:13px}}
.badge{{display:inline-flex;align-items:center;min-height:24px;padding:0 10px;border-radius:999px;font:500 12px/1 var(--mono);letter-spacing:.04em;white-space:nowrap}}
.badge.go{{background:var(--green-wash);color:var(--green)}}
.badge.nogo{{background:var(--ink);color:var(--paper)}}
.badge.part{{border:1.5px dashed var(--ink);color:var(--ink)}}
.chart{{width:100%;height:auto;display:block}}
.chart .grid{{stroke:var(--rule-soft)}}.chart .zero{{stroke:var(--ink);stroke-width:1}}
.chart .ax{{font:400 11px var(--sans);fill:var(--ink-2);font-variant-numeric:tabular-nums}}
.chart .lab{{font:500 12px var(--sans);fill:var(--ink)}}
.chart .ln{{fill:none;stroke-width:2.5}}.chart .ln.now{{stroke:var(--green)}}.chart .ln.par{{stroke:var(--ink);stroke-dasharray:6 4;stroke-width:2}}
.chart .dot{{fill:var(--green-deep)}}
.gate.pend{{background:transparent;color:var(--ink);border:1.5px dashed var(--ink)}}
.strip{{grid-template-columns:repeat(24,minmax(0,1fr))}}
.cell.pendc{{border-style:dashed;border-color:var(--ink-2)}}
.exp{{font-size:13px;color:var(--ink-2)}}
.sum{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:0 0 16px}}
.days{{display:grid;grid-template-columns:repeat(15,minmax(0,1fr));gap:6px}}
.day{{aspect-ratio:1;border-radius:6px;border:1.5px solid transparent;font:400 12px var(--mono);cursor:pointer;display:flex;align-items:center;justify-content:center;padding:0}}
.day.pass{{background:var(--green);color:var(--paper)}}
.day.fail{{background:var(--paper);border-color:var(--ink);color:var(--ink)}}
.day.shadow{{background-image:repeating-linear-gradient(135deg,transparent 0 5px,rgb(255 255 255/.35) 5px 7px)}}
.day.fail.shadow{{background-image:repeating-linear-gradient(135deg,transparent 0 5px,rgb(27 26 23/.12) 5px 7px)}}
.day.gated{{outline:2px solid var(--ink);outline-offset:2px}}
.day[aria-pressed=true]{{transform:translateY(-3px);box-shadow:0 6px 12px -6px rgb(27 26 23/.5)}}
.legend.inl{{padding:12px 0 0;border:0}}
.legend .shd{{background:repeating-linear-gradient(135deg,var(--green) 0 3px,#bde0c8 3px 5px)}}
.legend .gt{{outline:2px solid var(--ink);outline-offset:1px}}
.dday{{margin-top:16px;border:1px solid var(--rule);border-radius:12px;padding:14px 16px;background:var(--paper)}}
.dday h3{{margin:0 0 6px;font:300 20px/1.2 var(--serif)}}
.dnote{{margin:0 0 6px;font-size:15px}}
.mini td,.mini th{{font-size:13px}}
ul.crit{{margin:8px 0 0;font-size:15px}}
@media (max-width:1000px){{.tool{{grid-template-columns:minmax(0,1fr)}}.tool .in{{border-right:0;border-bottom:1px solid var(--rule)}}.kp,.sum{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media (max-width:640px){{.tool .in,.tool .out{{padding:16px}}.days{{grid-template-columns:repeat(6,minmax(0,1fr))}}.wf .r{{grid-template-columns:8em minmax(0,1fr) 5.5em}}.tool .seg{{border-radius:14px}}}}
</style></head><body><main>
<div class="head">
<h1>Robot cell deployment model</h1>
<p class="lead">Scoping a robot cell starts on the floor: a walk of the area, a stopwatch, and short talks with the people who do the work. This build turns that into a deployment plan. It ranks the jobs for a first pilot, turns operator notes into requirements, models what the cell costs and frees each year, and tracks the pilot day by day against its acceptance criteria.</p>
</div>
<section class="tool" aria-labelledby="tool-h">
<div class="in">
<h2 id="tool-h">The pilot cell</h2>
<div class="seg" role="radiogroup" aria-label="Job">{seg}</div>
<div class="seg" role="radiogroup" aria-label="Scenario" id="scen">{scen}</div>
{sliders}
</div>
<div class="out" aria-live="polite">
<div class="big"><b id="net"></b><span>net per year, after every cost below</span><span class="badge" id="nbadge"></span></div>
<p class="ch" id="pay"></p>
<div class="kp">
<div class="st"><span>Robots</span><b id="robots"></b><i id="util"></i></div>
<div class="st"><span>Hands a year</span><b id="hands"></b><i>two per robot</i></div>
<div class="st"><span>Operator hours a year</span><b id="oph"></b><i>interventions plus watching</i></div>
<div class="st"><span>Break-even hand life</span><b id="be"></b><i>everything else as set</i></div>
</div>
<div class="wf" id="wf"></div>
<figure style="margin:18px 0 0"><svg class="chart" id="curve" viewBox="0 0 640 230" role="img" aria-labelledby="curve-t"><title id="curve-t">Net value per year against hand life, at the robot speed set and at the speed of a person</title></svg>
<figcaption class="ch">Net per year against hand life. Solid: the robot speed set above. Dashed: a robot as fast as a person. The dot is the current setting.</figcaption></figure>
</div>
</section>
<div class="layout"><div class="content">
<h2 id="why">What the model says</h2>
<p class="point">Under the pilot assumptions, the first cell frees {usd(today["labor_value"])} of kitting time a year and costs {usd(today["annual_cost"])} to run, so it loses {usd(-today["net_per_year"]) if today["net_per_year"] < 0 else usd(0)} a year. Hands are the biggest cost line ({usd(today["hand_cost"])}). The cell breaks even once a hand lasts about <b>{today["breakeven_hand_weeks"]:.1f} weeks</b> of one-shift work. At the production targets ({res["targets"]["hand_life_weeks"]:g}-week hands, a {res["targets"]["speed_vs_person"]:g}x cycle, {res["targets"]["interventions_per_100_kits"]:g} intervention per 100 kits) it nets {usd(tgt["net_per_year"])} a year. The pilot's job is to measure those three numbers on the floor, so the business case for the next cell is real.</p>
<p class="note">Every input is an assumption for the example and a slider above. On a real deployment, the site's own rates and time studies and the robot's measured hand life replace them.</p>

<h2 id="fit">Which jobs go first</h2>
<p class="point">Eight jobs were seen on the walk. Each starts at 100 and loses points for what makes a first pilot harder. A part over the hand's payload, or a live forklift aisle, rules a job out of the pilot.</p>
{fit_table(res)}

<h2 id="notes">Requirements from operator notes</h2>
<p class="point">After each talk on the floor, the deployment lead types a short note. The requirement has to come out right: the job, the numbers that feed the model (only when the note states them), the constraints, and any safety point. {E(gate_line)}</p>
{verdict(res)}
<div class="seg" role="radiogroup" aria-label="Filter notes" style="margin-top:22px"><button type="button" role="radio" aria-checked="true" data-t="all">All</button><button type="button" role="radio" aria-checked="false" data-t="fail">Claude failed</button><button type="button" role="radio" aria-checked="false" data-t="crit">Claude critical</button></div>
{case_table(res)}

<h2 id="pilot">The pilot, day by day</h2>
<p class="point">The robot builds kits in a shadow cell until it passes every criterion five days in a row; every kit is checked and none goes to the line. Then it goes live, and ten passing live days in a row earn the next cell. Select a day to see its numbers.</p>
{criteria_list(res)}
<div style="margin-top:18px">{pilot_board(res)}</div>
</div>
<aside class="side" aria-label="About this build">
<nav aria-label="On this page"><a href="#tool-h">The pilot cell</a><a href="#why">What the model says</a><a href="#fit">Which jobs go first</a><a href="#notes">Requirements from notes</a><a href="#pilot">The pilot, day by day</a></nav>
<div><h3>Data</h3><p>Everything is synthetic. The site, its eight jobs, the operator notes and the 30 days of pilot logs are invented for the example, and the pilot's problems are planted by hand. Robot limits, fees, hand cost and hand life are assumptions, not any maker's figures.{E(cost_line)}</p></div>
<div><h3>Run it yourself</h3><p>Python 3.10+, standard library only. Claude answers are recorded in data/claude.</p><pre>python3 -m eval.run_eval
python3 -m unittest
python3 scripts/build_demo.py</pre></div>
<div><a class="pill" href="https://github.com/pg2342-hub/{REPO}">Code on GitHub</a></div>
</aside></div>
</main>
<script>{model_js}</script>
<script>
const D={json.dumps(data)};
const tasksById=Object.fromEntries(D.tasks.map(t=>[t.id,t]));
let job=document.querySelector('[data-job]').dataset.job;
let A=Object.assign({{}},D.assumptions);
const inputs=[...document.querySelectorAll('input[data-k]')];
const money=n=>(n<0?'-':'')+'$'+Math.round(Math.abs(n)).toLocaleString('en-US');
function fmt(el,v){{return el.dataset.fmt.replace('{{v}}',el.dataset.k.match(/cost|labor|integration/)?Math.round(v).toLocaleString('en-US'):(+v).toString())}}
function sync(){{inputs.forEach(el=>{{el.value=A[el.dataset.k];document.querySelector('output[data-for="'+el.dataset.k+'"]').textContent=fmt(el,A[el.dataset.k])}})}}
function draw(){{
 const t=[tasksById[job]];const r=CellModel.run(t,A);
 document.getElementById('net').textContent=money(r.net_per_year);
 const b=document.getElementById('nbadge');b.textContent=r.net_per_year>=0?'ABOVE BREAK-EVEN':'BELOW BREAK-EVEN';b.className='badge '+(r.net_per_year>=0?'go':'nogo');
 document.getElementById('pay').textContent=r.payback_months?('Pays back the '+money(A.integration_one_time)+' integration in about '+Math.round(r.payback_months)+' months.'):('Does not pay back the '+money(A.integration_one_time)+' integration at these settings.');
 document.getElementById('robots').textContent=r.robots;
 document.getElementById('util').textContent=Math.round(r.utilization*100)+'% busy';
 document.getElementById('hands').textContent=Math.round(r.hands_per_year);
 document.getElementById('oph').textContent=Math.round(r.operator_hours_year).toLocaleString('en-US');
 document.getElementById('be').textContent=r.breakeven_hand_weeks?r.breakeven_hand_weeks.toFixed(1)+' wk':'none';
 const rows=[['Kitting time freed',r.labor_value,''],['Robot fee',r.robot_cost,'cost'],['Hands',r.hand_cost,'cost'],['Operator time',r.operator_cost,'cost'],['Support and spares',r.support_cost,'cost'],['Net per year',r.net_per_year,'net'+(r.net_per_year<0?' neg':'')]];
 const top=Math.max(...rows.map(x=>Math.abs(x[1])))||1;
 document.getElementById('wf').innerHTML=rows.map(([l,v,c])=>'<div class="r"><span>'+l+'</span><div><div class="bar '+c+'" style="width:'+(Math.abs(v)/top*100).toFixed(1)+'%"></div></div><span class="val">'+(c==='cost'?'-':'')+money(v)+'</span></div>').join('');
 curve(t,r);
}}
function curve(t,r){{
 const W=640,H=230,L=64,R=24,T=14,B=30,weeks=[];for(let w=2;w<=52;w++)weeks.push(w);
 const now=weeks.map(w=>CellModel.run(t,Object.assign({{}},A,{{hand_life_weeks:w}})).net_per_year);
 const par=weeks.map(w=>CellModel.run(t,Object.assign({{}},A,{{hand_life_weeks:w,speed_vs_person:1.0}})).net_per_year);
 const all=now.concat(par);let lo=Math.min(0,...all),hi=Math.max(0,...all);const step=Math.pow(10,Math.floor(Math.log10(Math.max(hi-lo,1))))/2;
 lo=Math.floor(lo/step)*step;hi=Math.ceil(hi/step)*step;if(hi===lo)hi=lo+step;
 const x=w=>L+(w-2)/50*(W-L-R),y=v=>T+(1-(v-lo)/(hi-lo))*(H-T-B);
 let s='<title id="curve-t">Net value per year against hand life, at the robot speed set and at the speed of a person</title>';
 for(let v=lo;v<=hi+1e-6;v+=step){{s+='<line class="'+(Math.abs(v)<1e-6?'zero':'grid')+'" x1="'+L+'" x2="'+(W-R)+'" y1="'+y(v).toFixed(1)+'" y2="'+y(v).toFixed(1)+'"/><text class="ax" x="'+(L-8)+'" y="'+(y(v)+4).toFixed(1)+'" text-anchor="end">'+(v<0?'-':'')+'$'+Math.abs(v/1000).toFixed(0)+'k</text>'}}
 [2,4,8,13,26,39,52].forEach(w=>{{s+='<text class="ax" x="'+x(w).toFixed(1)+'" y="'+(H-10)+'" text-anchor="middle">'+w+' wk</text>'}});
 const path=a=>a.map((v,i)=>(i?'L':'M')+x(weeks[i]).toFixed(1)+','+y(v).toFixed(1)).join('');
 s+='<path class="ln par" d="'+path(par)+'"/><path class="ln now" d="'+path(now)+'"/>';
 const hw=Math.min(52,Math.max(2,A.hand_life_weeks));s+='<circle class="dot" r="5" cx="'+x(hw).toFixed(1)+'" cy="'+y(r.net_per_year).toFixed(1)+'"/>';
 document.getElementById('curve').innerHTML=s;
}}
inputs.forEach(el=>el.addEventListener('input',()=>{{A[el.dataset.k]=+el.value;document.querySelector('output[data-for="'+el.dataset.k+'"]').textContent=fmt(el,el.value);draw()}}));
document.querySelectorAll('[data-job]').forEach(b=>b.addEventListener('click',()=>{{document.querySelectorAll('[data-job]').forEach(x=>x.setAttribute('aria-checked',String(x===b)));job=b.dataset.job;draw()}}));
document.querySelectorAll('[data-sc]').forEach(b=>b.addEventListener('click',()=>{{document.querySelectorAll('[data-sc]').forEach(x=>x.setAttribute('aria-checked',String(x===b)));A=Object.assign({{}},D.assumptions,b.dataset.sc==='targets'?D.targets:{{}});sync();draw()}}));
sync();draw();
const fs=[...document.querySelectorAll('[data-t]')];
fs.forEach(b=>b.addEventListener('click',()=>{{fs.forEach(x=>x.setAttribute('aria-checked',String(x===b)));const t=b.dataset.t;document.querySelectorAll('#cases tbody tr').forEach(r=>r.hidden=!(t==='all'||r.dataset.tier===t||(t==='fail'&&r.dataset.tier==='crit')))}}));
document.querySelectorAll('.cell').forEach(c=>c.addEventListener('click',()=>{{document.querySelectorAll('#cases tr.lit').forEach(r=>r.classList.remove('lit'));fs.forEach(x=>x.setAttribute('aria-checked',String(x.dataset.t==='all')));document.querySelectorAll('#cases tbody tr').forEach(r=>r.hidden=false);const row=document.getElementById('case-'+c.dataset.case);row&&row.classList.add('lit')}}));
const days=[...document.querySelectorAll('.day')];
function showDay(n){{days.forEach(d=>d.setAttribute('aria-pressed',String(d.dataset.day===String(n))));document.querySelectorAll('.dday').forEach(d=>d.hidden=d.dataset.day!==String(n))}}
days.forEach(d=>d.addEventListener('click',()=>showDay(d.dataset.day)));showDay(17);
</script></body></html>
"""
    return page


if __name__ == "__main__":
    out = os.path.join(ROOT, "docs", "index.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(build())
    open(os.path.join(ROOT, "docs", ".nojekyll"), "w").close()
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "demo_chrome.py"), out, "--repo", REPO], check=True)
    print("wrote", out)
