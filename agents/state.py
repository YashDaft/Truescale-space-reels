"""What the pipeline remembers about one reel. LangGraph saves this to Postgres after every step."""

from typing import TypedDict


class ReelState(TypedDict, total=False):
    topic: str
    reel_id: str
    status: str  # "working", "stopped", "done" or "rejected"
    stop_reason: str
    model_calls: int  # counted against the per-reel budget

    # Research
    found: dict[str, dict]  # every fact the tools returned, by key, with unit, title, source and level
    names: dict[str, str]  # name keys -> names containing digits, e.g. "433_eros_name": "433 Eros"
    context: list[str]  # other text from the sources, e.g. "K2-18 b: discoverymethod = Transit"
    summary: str

    # Fact sheet
    angle: str
    fact_sheet: dict
    fact_info: dict[str, dict]  # unit, title, level, reference and source of each fact in the sheet

    # Writing and storyboard
    script: dict
    storyboard: dict
    feedback: str  # for the writer: from the checker, or your notes
    problems: list[str]  # the last step's problems, shown to you if it gives up

    # Verify loop
    verdicts: list[dict]
    failures: list[list[str]]  # the failing claims of each round, to notice when it's stuck
    dropped: list[str]  # lines removed because they couldn't be verified
    route: str  # where the verify step sends the reel next

    # Render and review
    output_dir: str
    video: str
    frame_reports: list[dict]
    review: dict
