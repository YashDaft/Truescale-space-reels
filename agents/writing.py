"""Steps 2 to 4: the fact sheet, the script and the storyboard.

Each step asks the model, checks its answer with code, and if code finds
problems asks again with the problems listed (up to TRIES times).
"""

import json
import re

from langchain_core.messages import HumanMessage

from agents.config import ROOT
from agents.models import structured
from agents.prompts import FACT_PLAN, STORYBOARD, WRITER
from agents.schemas import FactPlan, Script, Storyboard
from factsheet import FactSheetBuilder, FactSheetError

TRIES = 3
BACKDROPS = {"starfield"}  # scenes that draw nothing but a background, so they may repeat
PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")
CATALOG = json.loads((ROOT / "renderer" / "scene_catalog.json").read_text())


def catalog_text(style: str | None = None) -> str:
    """The scene catalog as the models see it, optionally for one style only."""
    scenes = {name: scene for name, scene in CATALOG["scenes"].items() if style is None or scene["style"] == style}
    styles = {name: s for name, s in CATALOG["styles"].items() if style is None or name == style}
    return json.dumps({"styles": styles, "sounds": CATALOG["sounds"], "scenes": scenes}, indent=1)


def styles_text() -> str:
    lines = []
    for style, info in CATALOG["styles"].items():
        scenes = [f"{name} ({scene['description']})" for name, scene in CATALOG["scenes"].items() if scene["style"] == style]
        lines.append(f"- {style}: {info['description']}\n  scenes: " + "; ".join(scenes))
    return "\n".join(lines)


def problems_text(problems: list[str], heading: str) -> str:
    if not problems:
        return ""
    return f"\n{heading}\n- " + "\n- ".join(problems)


# --- Step 2: fact sheet ---


def plan_facts(state: dict, models) -> dict:
    found, names = state["found"], state["names"]
    found_text = "\n".join(
        f"{key}: {f['value']} {f.get('unit') or ''}, {f['title']}, {f['level']}" for key, f in found.items()
    )
    names_text = "\n".join(f"{key}: {name}" for key, name in names.items()) or "(none)"
    calls = state.get("model_calls", 0)
    problems: list[str] = []

    for _ in range(TRIES):
        prompt = FACT_PLAN.format(
            topic=state["topic"],
            summary=state.get("summary", ""),
            found=found_text,
            names=names_text,
            catalog=catalog_text(),
            problems=problems_text(problems, "Your last plan had these problems. Fix all of them:"),
        )
        plan: FactPlan = structured(models.writer, FactPlan).invoke([HumanMessage(prompt)])
        calls += 1
        sheet, info, problems = build_sheet(plan, found, names)
        if not problems:
            return {"fact_sheet": sheet, "fact_info": info, "angle": plan.angle, "model_calls": calls}

    return {"status": "stopped", "stop_reason": "Couldn't build a valid fact sheet.", "problems": problems, "model_calls": calls}


def build_sheet(plan: FactPlan, found: dict, names: dict):
    """Builds the fact sheet from the plan. Values come from `found`, never from the model."""
    builder = FactSheetBuilder()
    problems, info = [], {}
    for key in plan.source_facts:
        if key not in found:
            problems.append(f'"{key}" is not one of the facts found')
            continue
        fact = found[key]
        builder.add_source_fact(key, fact["value"], fact["source"], fact["level"])
        info[key] = {field: fact.get(field) for field in ("unit", "title", "level", "reference", "source")}
    for key in plan.labels:
        if key in names:
            builder.add_label(key, names[key])
        else:
            problems.append(f'"{key}" is not one of the names found')
    for item in plan.worked_out:
        builder.add_worked_out(item.key, item.formula)
        info[item.key] = {"unit": None, "title": item.why, "level": "worked out", "reference": None, "source": item.formula}
    for d in plan.display:
        builder.add_display(d.key, d.fact, format=d.format, decimals=d.decimals, scale=d.scale, unit=d.unit)
    try:
        sheet = builder.build()
    except FactSheetError as error:
        return None, info, problems + error.problems
    if problems:
        return None, info, problems
    return json.loads(sheet.to_json()), info, []


# --- Step 3: writer ---


def text_problems(text: str, where: str, display: dict) -> list[str]:
    problems = []
    if re.search(r"\d", PLACEHOLDER.sub("", text)):
        problems.append(f'{where}: "{text}" has a typed digit. Use a {{placeholder}}.')
    for key in PLACEHOLDER.findall(text):
        if key not in display:
            problems.append(f'{where}: {{{key}}} is not a display placeholder')
    return problems


def script_problems(script: Script, sheet: dict) -> list[str]:
    problems = []
    if re.search(r"\d", script.title):
        problems.append("The title has a digit")
    for i, line in enumerate(script.lines, start=1):
        problems += text_problems(line.text, f"Line {i}", sheet["display"])
        if line.subtext:
            problems += text_problems(line.subtext, f"Line {i} small line", sheet["display"])
        for key in line.facts_used:
            if key not in sheet["facts"]:
                problems.append(f'Line {i}: "{key}" in facts_used is not a fact in the sheet')
    if not 2 <= len(script.lines) <= 8:
        problems.append("Write between 3 and 7 lines")
    return problems


def write(state: dict, models) -> dict:
    sheet = state["fact_sheet"]
    facts_text = "\n".join(f"{key}: {f['value']}, {state['fact_info'].get(key, {}).get('title', '')}" for key, f in sheet["facts"].items())
    display_text = "\n".join(f"{{{key}}}: {text}" for key, text in sheet["display"].items())
    calls = state.get("model_calls", 0)
    problems: list[str] = []

    for _ in range(TRIES):
        feedback = state.get("feedback", "") + problems_text(problems, "Your last script had these problems. Fix all of them:")
        prompt = WRITER.format(
            topic=state["topic"], angle=state.get("angle", ""), facts=facts_text, display=display_text, styles=styles_text(), feedback=feedback
        )
        script: Script = structured(models.writer, Script).invoke([HumanMessage(prompt)])
        calls += 1
        problems = script_problems(script, sheet)
        if not problems:
            return {"script": script.model_dump(), "model_calls": calls, "problems": []}

    return {"status": "stopped", "stop_reason": "The writer couldn't produce a valid script.", "problems": problems, "model_calls": calls}


# --- Step 4: storyboard ---


def beats_match_script(storyboard: Storyboard, script: dict) -> list[str]:
    """Every script line must appear once as a beat, word for word, in order, and nothing else."""
    beats = [(b.text, b.subtext or None) for scene in storyboard.scenes for b in scene.beats]
    lines = [(line["text"], line.get("subtext") or None) for line in script["lines"]]
    if beats == lines:
        return []
    return [f"The beats must be exactly the script's lines, in order. Expected {lines}, got {beats}"]


def board_from(storyboard: Storyboard, title: str) -> tuple[dict, list[str]]:
    """The storyboard as the renderer wants it: each scene's params as a {name: value} dict.

    The model answers params as a list of name/value pairs (see schemas.Param).
    A name given twice is reported, not silently overwritten.
    """
    board = storyboard.model_dump(exclude_none=True)
    board["title"] = title
    problems = []
    for i, scene in enumerate(board["scenes"], start=1):
        params = {}
        for pair in scene["params"]:
            if pair["name"] in params:
                problems.append(f'Scene {i} ({scene["scene"]}): parameter "{pair["name"]}" is given twice')
            params[pair["name"]] = pair["value"]
        scene["params"] = params
    return board, problems


def repeated_scenes(board: dict) -> list[str]:
    """Scenes that would play exactly the same animation as an earlier one."""
    problems, seen = [], []
    for i, scene in enumerate(board["scenes"], start=1):
        picture = (scene["scene"], scene["params"])
        if picture in seen and scene["scene"] not in BACKDROPS:
            problems.append(
                f"Scene {i} ({scene['scene']}) repeats the animation of scene {seen.index(picture) + 1}. "
                "Show something different, or put its lines in one longer scene."
            )
        seen.append(picture)
    return problems


def make_storyboard(state: dict, models, renderer) -> dict:
    from agents.render import RenderError  # imported here: render imports verify, which imports this file
    script, sheet = state["script"], state["fact_sheet"]
    lines_text = "\n".join(
        f"{i}. {line['text']}" + (f"  (small line: {line['subtext']})" if line.get("subtext") else "")
        for i, line in enumerate(script["lines"], start=1)
    )
    facts_text = ", ".join(f"{key}: {state['fact_info'].get(key, {}).get('title', '')}" for key in sheet["facts"])
    display_text = ", ".join(f"{{{key}}} = {text}" for key, text in sheet["display"].items())
    calls = state.get("model_calls", 0)
    problems: list[str] = []

    for attempt in range(1, TRIES + 1):
        prompt = STORYBOARD.format(
            style=script["style"],
            lines=lines_text,
            catalog=catalog_text(script["style"]),
            facts=facts_text,
            display=display_text,
            problems=problems_text(problems, "Your last storyboard had these problems. Fix all of them:")
            + (f"\nThe fact-checker found problems with the last storyboard:\n{state['feedback']}" if state.get("feedback") else ""),
        )
        storyboard: Storyboard = structured(models.writer, Storyboard).invoke([HumanMessage(prompt)])
        calls += 1
        board, problems = board_from(storyboard, script["title"])
        try:
            problems += beats_match_script(storyboard, script) + renderer.validate(board, sheet)
        except RenderError as error:
            # A setup problem, not the model's: asking again won't help
            return {"status": "stopped", "stop_reason": "The renderer couldn't run.", "problems": [str(error)], "model_calls": calls}
        repeats = repeated_scenes(board)
        # A repeat looks dull but isn't wrong, so on the last try it's accepted instead of stopping the reel
        if not problems and (not repeats or attempt == TRIES):
            return {"storyboard": board, "model_calls": calls, "problems": []}
        problems += repeats

    return {"status": "stopped", "stop_reason": "The storyboard kept breaking the renderer's rules.", "problems": problems, "model_calls": calls}
