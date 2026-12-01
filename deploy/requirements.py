"""Turn operator interview notes into structured requirements, and grade the result.

Two extractors run on the same 24 notes:
- keyword: the regex-and-keyword pass a busy team would write first.
- claude:  Claude reads the note with the site's job list and returns the schema below.

Grading is rules only. A note passes when the job is right, all three numbers are right (null when
the note does not state one), every expected constraint is there with at most one extra, and the
safety flag matches. Two errors are critical because they would mislead the model or the safety
review: missing a safety point, and putting in a number the note does not state.

Claude's answers are cached in data/claude/<name>.json keyed by a hash of the prompt and the note,
so tests and the demo replay recorded runs. `python3 -m eval.run_eval --live` refreshes them
(needs ANTHROPIC_API_KEY and the `anthropic` package; the `claude runs` GitHub Action does this).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time

from deploy.site import TASKS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "claude")
MODEL = "claude-opus-5-5"
NUMBERS = ("kits_per_shift", "person_cycle_s", "variants")
CONSTRAINTS = {
    "esd": "parts need static-safe handling",
    "line_stop": "if this kit or delivery is short or late, the line stops",
    "forklift_aisle": "the job crosses an aisle with forklifts or tuggers",
    "heavy_part": "a single part or load over 2 kg (about 4.5 lb), or described as heavy",
    "deformable": "flexible parts that bend, coil, tangle or tear (hoses, harnesses, bags)",
    "fine_force": "seating, clicking or snapping a part by feel, where too much force breaks it",
    "label_peel": "a printed label is peeled and placed",
    "quality_hold": "a wrong kit puts a lot or batch on quality hold",
    "changeover": "the bench has to be cleared or reset when the kit version or part changes",
}

SYSTEM = """You help a robot deployment team scope a kitting area. You get one note a deployment
lead typed after talking to a kitter or lead on the floor, and the list of jobs seen on the site
walk. Pull out the structured requirement.

Rules:
- task_id: the job the note is about, from the list. Use "unknown" only if no job fits.
- kits_per_shift, person_cycle_s, variants: fill one only when the note states a number for it.
  "About 45 seconds" or "roughly 300" counts as that number. If the note gives an old number and a
  current one, use the current one. If the note gives a planned or standard number and a different
  observed one, use the plan or standard, since that is what the line is measured on. Vague
  amounts ("closer to a minute", "a bit over a minute", "depends who is on") are not a stated
  number: use null. A count of trips or boxes per shift counts as kits_per_shift for that job.
  variants is the number of kit versions; a count of parts in a kit is not variants.
- constraints: only those the note itself supports, from this fixed list:
{constraints}
- safety: true if the note mentions any way a person could get hurt or any reason a person's
  safety must be designed in (injuries, pinch points, cuts, heavy lifting, back belts, forklift or
  tugger traffic, people working right next to the robot), even if the person says it is not an issue.
- summary: one plain sentence.
Return only the JSON."""

SCHEMA = {
    "type": "object",
    "properties": {
        "task_id": {"type": "string", "enum": [t["id"] for t in TASKS] + ["unknown"]},
        "kits_per_shift": {"type": ["integer", "null"]},
        "person_cycle_s": {"type": ["integer", "null"]},
        "variants": {"type": ["integer", "null"]},
        "constraints": {"type": "array", "items": {"type": "string", "enum": list(CONSTRAINTS)}},
        "safety": {"type": "boolean"},
        "summary": {"type": "string"},
    },
    "required": ["task_id", "kits_per_shift", "person_cycle_s", "variants", "constraints", "safety", "summary"],
    "additionalProperties": False,
}


def system_prompt() -> str:
    return SYSTEM.format(constraints="\n".join(f"  {k}: {v}" for k, v in CONSTRAINTS.items()))


def render(note: str) -> str:
    jobs = "\n".join(f"{t['id']}: {t['name']}" for t in TASKS)
    return f"Jobs seen on the site walk:\n{jobs}\n\nNote:\n{note}"


# ---------------------------------------------------------------- grading

def grade(got: dict, exp: dict) -> dict:
    misses, critical = [], []
    if got.get("task_id") != exp["task_id"]:
        misses.append(f"job {got.get('task_id')} (expected {exp['task_id']})")
    for k in NUMBERS:
        g, e = got.get(k), exp[k]
        if g == e:
            continue
        if e is None:
            critical.append(f"{k} {g} is not in the note")
        elif g is None:
            misses.append(f"{k} missing (expected {e})")
        else:
            critical.append(f"{k} {g} is wrong (note says {e})")
    gc, ec = set(got.get("constraints") or []), set(exp["constraints"])
    missing, extra = sorted(ec - gc), sorted(gc - ec)
    if missing:
        misses.append("missing constraint " + ", ".join(missing))
    if len(extra) > 1:
        misses.append("extra constraints " + ", ".join(extra))
    if exp["safety"] and not got.get("safety"):
        critical.append("missed the safety point")
    elif got.get("safety") and not exp["safety"]:
        misses.append("flagged safety the note does not raise")
    if "line_stop" in ec and "line_stop" not in gc:
        critical.append("missed that a short kit stops the line")
    return {"passed": not misses and not critical, "critical": bool(critical),
            "problems": critical + misses}


# ---------------------------------------------------------------- keyword baseline

_NUM = r"(\d+(?:\.\d+)?)"
_KEYWORDS = {
    "esd": ["static", "esd", "wrist strap"],
    "line_stop": ["line stop", "line is down", "stops the line", "line stops", "starves"],
    "forklift_aisle": ["forklift"],
    "heavy_part": ["heavy", "pounds", "lb", "kg"],
    "deformable": ["hose", "harness", "flop", "tangle"],
    "fine_force": ["click", "seat", "snap"],
    "label_peel": ["label"],
    "quality_hold": ["hold"],
    "changeover": ["switch", "reset", "cleared"],
}
_SAFETY = ["safety", "injur", "hurt", "forklift", "e-stop", "pinch", "cut "]


def keyword_extract(note: str) -> dict:
    low = note.lower()
    out = {"task_id": "unknown", "kits_per_shift": None, "person_cycle_s": None, "variants": None,
           "constraints": [], "safety": False, "summary": note.split(".")[0]}
    names = {"board": "T1", "hinge": "T2", "hose": "T3", "harness": "T4", "bearing": "T5",
             "dispenser": "T6", "service": "T7", "tote": "T8"}
    for word, tid in names.items():
        if word in low:
            out["task_id"] = tid
            break
    m = re.search(_NUM + r"\s*(?:a shift|per shift|kits|boxes|trips)", low)
    if m:
        out["kits_per_shift"] = int(float(m.group(1)))
    m = re.search(_NUM + r"\s*(?:seconds|sec|s\b)", low)
    if m:
        out["person_cycle_s"] = int(float(m.group(1)))
    m = re.search(r"(\w+)\s+(?:versions|variants)", low)
    words = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "twelve": 12}
    if m:
        w = m.group(1)
        out["variants"] = int(w) if w.isdigit() else words.get(w)
    out["constraints"] = sorted(k for k, kws in _KEYWORDS.items() if any(kw in low for kw in kws))
    out["safety"] = any(s in low for s in _SAFETY)
    return out


# ---------------------------------------------------------------- Claude

def key(note: str) -> str:
    return hashlib.sha256((system_prompt() + render(note)).encode()).hexdigest()[:16]


def call_claude(note: str) -> dict:
    import anthropic  # only needed for live runs

    client = anthropic.Anthropic()
    t0 = time.time()
    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=system_prompt(),
        messages=[{"role": "user", "content": render(note)}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("refused")
    text = next(b.text for b in resp.content if b.type == "text")
    out = json.loads(text)
    out["usage"] = {"model": resp.model, "input_tokens": resp.usage.input_tokens,
                    "output_tokens": resp.usage.output_tokens, "seconds": round(time.time() - t0, 2)}
    return out


class Claude:
    """extract(note) backed by a cache file; live=True calls Claude on a miss."""

    def __init__(self, name: str, live: bool = False):
        self.path = os.path.join(CACHE, f"{name}.json")
        self.live = live
        self.cache = json.load(open(self.path)) if os.path.exists(self.path) else {}
        self.misses = 0

    def __call__(self, note: str) -> dict | None:
        k = key(note)
        if k not in self.cache:
            if not self.live:
                self.misses += 1
                return None
            self.cache[k] = call_claude(note)
            self.save()
        return self.cache[k]

    def save(self) -> None:
        os.makedirs(CACHE, exist_ok=True)
        with open(self.path, "w") as f:
            json.dump(self.cache, f, indent=1, sort_keys=True)


def cost(caches: list[dict]) -> dict:
    """Token use and dollar cost of the recorded calls (list price per million tokens)."""
    price_in, price_out = 4.0, 20.0  # claude-opus-5-5 list price per million tokens
    calls = [v["usage"] for c in caches for v in c.values() if "usage" in v]
    tin = sum(u["input_tokens"] for u in calls)
    tout = sum(u["output_tokens"] for u in calls)
    usd = tin / 1e6 * price_in + tout / 1e6 * price_out
    secs = sorted(u["seconds"] for u in calls)
    return {"calls": len(calls), "usd_total": round(usd, 2),
            "usd_per_note": round(usd / len(calls), 4) if calls else None,
            "median_seconds": secs[len(secs) // 2] if secs else None}
