"""Step 5: verify. Every line and every scene drawing is checked before anything is rendered.

    a) rules, by code: no risk words
    b) a second model from a different provider (Gemini) checks each claim against its facts

If anything fails, the reel goes back step by step (decision 15):
    1. the writer rewrites the failing lines, told exactly what's wrong
    2. if the same lines fail again (stuck), they're dropped from the script
    3. if it still fails, or the per-reel budget is used up, it goes to you
"""

import re

from langchain_core.messages import HumanMessage

from agents.models import checker_with_fallback
from agents.prompts import CHECKER
from agents.schemas import Verdicts
from agents.writing import CATALOG

RISK_WORDS = re.compile(r"\b(hit|hits|strike|strikes|impact|collid\w*|danger\w*|threat\w*|doom\w*|destroy\w*|catastroph\w*|apocalyp\w*)\b", re.IGNORECASE)
PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")


def fill(text: str, display: dict) -> str:
    """Text with its {placeholders} replaced by the fact sheet's display text."""
    return PLACEHOLDER.sub(lambda m: display.get(m.group(1), m.group(0)), text)


def describe_fact(key: str, sheet: dict, info: dict) -> str:
    fact = sheet["facts"].get(key)
    if fact is None:
        return f"{key}: (not in the fact sheet)"
    i = info.get(key, {})
    parts = [f"{key} = {fact['value']}", i.get("unit") or "", f"({i.get('title', '')})"]
    if fact.get("formula"):
        parts.append(f"worked out as {fact['formula']}")
    else:
        parts.append(f"level: {fact.get('level')}")
    if i.get("reference"):
        parts.append(f"reference: {i['reference']}")
    return " ".join(p for p in parts if p)


def claims_for(state: dict) -> tuple[list[str], list[str]]:
    """The claims to check (one per script line) and the scene drawings, as text for the checker."""
    sheet, info = state["fact_sheet"], state["fact_info"]
    catalog_scenes = CATALOG["scenes"]
    claims = []
    for line in state["script"]["lines"]:
        text = fill(line["text"], sheet["display"]) + (f" / {fill(line['subtext'], sheet['display'])}" if line.get("subtext") else "")
        facts = "; ".join(describe_fact(k, sheet, info) for k in line["facts_used"]) or "(no facts)"
        claims.append(f"CLAIM: {text}\n  FACTS: {facts}")

    drawings = []
    for scene in state["storyboard"]["scenes"]:
        spec = catalog_scenes[scene["scene"]]
        fact_params = {
            name: value for name, value in scene.get("params", {}).items() if spec["params"].get(name, {}).get("type") in ("fact", "display_fact")
        }
        if fact_params:
            described = "; ".join(f"{name} ({spec['params'][name]['description']}) = {describe_fact(value, sheet, info)}" for name, value in fact_params.items())
            drawings.append(f"CLAIM: scene {scene['scene']} draws: {described}")
    return claims, drawings


def verify(state: dict, models, settings) -> dict:
    sheet = state["fact_sheet"]
    claims, drawings = claims_for(state)
    failing: dict[str, str] = {}  # claim text -> reason

    # a) Rules, by code
    for line in state["script"]["lines"]:
        for text in (line["text"], line.get("subtext") or ""):
            if RISK_WORDS.search(fill(text, sheet["display"])):
                failing[line["text"]] = "Uses a risk word (hit, impact, danger...). Don't imply danger the facts don't show."

    # b) The checker model, on every claim and drawing
    prompt = CHECKER.format(claims="\n".join(claims), drawings="\n".join(drawings) or "(none)", context="\n".join(state.get("context", [])) or "(none)")
    result: Verdicts = checker_with_fallback(models, Verdicts).invoke([HumanMessage(prompt)])
    calls = state.get("model_calls", 0) + 1
    verdicts = [v.model_dump() for v in result.verdicts]

    # Match verdicts to lines by order; a line without a verdict counts as unchecked
    lines = state["script"]["lines"]
    for i, line in enumerate(lines):
        verdict = verdicts[i] if i < len(verdicts) else None
        if verdict is None:
            failing.setdefault(line["text"], "The checker gave no verdict for this line.")
        elif not verdict["supported"]:
            failing.setdefault(line["text"], verdict["reason"])
    drawing_failures = [v for v in verdicts[len(lines) :] if not v["supported"]]

    update = {"verdicts": verdicts, "model_calls": calls}
    if not failing and not drawing_failures:
        return {**update, "route": "render", "feedback": ""}

    problems = [f'"{text}": {reason}' for text, reason in failing.items()] + [f"{v['claim']}: {v['reason']}" for v in drawing_failures]
    update["problems"] = problems

    if calls >= settings.max_model_calls:
        return {**update, "route": "review", "status": "stopped", "stop_reason": "The per-reel budget of model calls was used up."}

    # A drawing problem means the storyboard (or the facts it picked) must change
    if drawing_failures and not failing:
        return {**update, "route": "storyboard", "feedback": "\n".join(problems)}

    # Has this exact set of lines failed before? Then rewriting isn't working.
    this_round = sorted(failing)
    stuck = this_round in state.get("failures", [])
    update["failures"] = state.get("failures", []) + [this_round]
    feedback = "The fact-checker rejected these lines. Rewrite them so they say only what the facts support:\n- " + "\n- ".join(problems)

    if not stuck:
        return {**update, "route": "write", "feedback": feedback}

    # Stuck: drop the failing lines, once, if enough lines are left
    script = state["script"]
    kept = [line for line in script["lines"] if line["text"] not in failing]
    if not state.get("dropped") and len(kept) >= 2:
        return {
            **update,
            "route": "storyboard",
            "script": {**script, "lines": kept},
            "dropped": [line["text"] for line in script["lines"] if line["text"] in failing],
        }

    return {**update, "route": "review", "status": "stopped", "stop_reason": "Some lines still couldn't be verified after rewriting and dropping."}
