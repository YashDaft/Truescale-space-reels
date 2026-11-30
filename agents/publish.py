"""Steps 8 and 9: your review, then the output folder for the reel.

The folder holds everything needed to post and to prove the reel:
    reel.mp4         the video
    caption.txt      ready to paste into Instagram: the lines, then each source with its level
    credits.txt      sources, music and sound credits
    manifest.json    every fact, its source and level, and every check's result
    storyboard.json, fact_sheet.json   what was rendered
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from langgraph.types import interrupt

from agents.verify import fill

# Readable names for source links in captions
SOURCE_NAMES = [
    ("ssd-api.jpl.nasa.gov/sbdb.api", "NASA/JPL Small-Body Database"),
    ("ssd-api.jpl.nasa.gov/cad.api", "NASA/JPL Close-Approach Data"),
    ("ssd.jpl.nasa.gov/api/horizons.api", "NASA/JPL Horizons"),
    ("exoplanetarchive.ipac.caltech.edu", "NASA Exoplanet Archive"),
    ("iauarchive.eso.org", "International Astronomical Union"),
    ("arxiv.org/abs/1510.06262", "International Astronomical Union"),
    ("physics.nist.gov", "NIST"),
]


def source_name(url: str) -> str:
    for part, name in SOURCE_NAMES:
        if part in url:
            return name
    return url


def review(state: dict) -> dict:
    """Pauses the pipeline until you answer. Your answer: {"approved": bool, "notes": str}."""
    stopped = state.get("status") == "stopped"
    answer = interrupt(
        {
            "reel_id": state["reel_id"],
            "title": state.get("script", {}).get("title", state["topic"]),
            "video": state.get("video"),
            "lines": [fill(line["text"], state["fact_sheet"]["display"]) for line in state.get("script", {}).get("lines", [])]
            if state.get("fact_sheet")
            else [],
            "dropped": state.get("dropped", []),
            "problems": state.get("problems", []) if stopped else [],
            "stop_reason": state.get("stop_reason") if stopped else None,
            "frame_problems": [r for r in state.get("frame_reports", []) if r.get("problem")],
        }
    )
    approved = bool(answer.get("approved")) and bool(state.get("video")) and not stopped
    notes = (answer.get("notes") or "").strip()
    update = {"review": {"approved": approved, "notes": notes}}
    if not approved and notes:
        # Start the writing again with your notes; the verify loop starts fresh
        update.update({"feedback": f"Notes from the reviewer, follow them:\n{notes}", "failures": [], "dropped": [], "status": "working", "stop_reason": ""})
    elif not approved:
        update["status"] = "rejected"
    return update


def caption(state: dict) -> str:
    display = state["fact_sheet"]["display"]
    lines = [fill(line["text"], display) + (f" {fill(line['subtext'], display)}" if line.get("subtext") else "") for line in state["script"]["lines"]]
    sources = {}
    for key, fact in state["fact_sheet"]["facts"].items():
        if fact.get("source"):
            sources.setdefault((source_name(fact["source"]), fact["level"]), None)
    source_lines = [f"- {name} ({level})" for name, level in sources]
    return "\n".join([state["script"]["title"], "", *lines, "", "Sources:", *source_lines, "", "Every number in this reel is checked against official data."]) + "\n"


def publish(state: dict) -> dict:
    folder = Path(state["output_dir"])
    (folder / "caption.txt").write_text(caption(state), encoding="utf-8")
    sources = sorted({fact["source"] for fact in state["fact_sheet"]["facts"].values() if fact.get("source")})
    credits = ["Data sources:", *[f"- {source_name(url)}: {url}" for url in sources], "", "Music and sound effects: generated for Truescale (renderer/scripts/make_assets.py)."]
    if any(scene["scene"] == "light_journey" for scene in state["storyboard"]["scenes"]):
        credits.append("Earth image: NASA Blue Marble (public domain).")
    (folder / "credits.txt").write_text("\n".join(credits) + "\n", encoding="utf-8")
    (folder / "storyboard.json").write_text(json.dumps(state["storyboard"], indent=2), encoding="utf-8")
    (folder / "fact_sheet.json").write_text(json.dumps(state["fact_sheet"], indent=2), encoding="utf-8")
    manifest = {
        "reel_id": state["reel_id"],
        "topic": state["topic"],
        "made_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "facts": {key: {**fact, **state["fact_info"].get(key, {})} for key, fact in state["fact_sheet"]["facts"].items()},
        "lines": state["script"]["lines"],
        "dropped_lines": state.get("dropped", []),
        "checks": {"claims": state.get("verdicts", []), "frames": state.get("frame_reports", [])},
        "model_calls": state.get("model_calls", 0),
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"status": "done"}
