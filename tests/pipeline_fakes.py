"""Stand-ins for the pipeline's models, MCP servers and renderer, so the whole graph can run in tests.

The tools are not faked in what they return: they read the real saved JPL answers with the real
parsers. Only the language models are scripted.
"""

import json
from pathlib import Path

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from agents.config import Settings
from agents.schemas import Beat, DisplayChoice, FactPlan, FrameReport, FrameReports, Line, Param, SceneSpec, Script, Sound, Storyboard, Verdict, Verdicts, WorkedOut
from agents.tools import ToolError
from mcp_servers.jpl import horizons, parse
from mcp_servers.reference.server import unit_constants

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CAD_URL = "https://ssd-api.jpl.nasa.gov/cad.api?dist-max=10LD&date-min=2026-11-26&date-max=2027-01-31&diameter=true&fullname=true"


def record(path, url):
    return {"url": url, "fetched_at": "2026-11-30T10:00:00+00:00", "data": json.loads((FIXTURES / path).read_text())}


class FakeToolBox:
    """The research tools, answering from saved real API answers."""

    calls: list = []

    def __init__(self):
        self.tools = [{"name": n, "description": n, "input_schema": {"type": "object", "properties": {}}} for n in ("close_approaches", "planet_or_moon", "unit_constants", "small_body")]

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return None

    async def call(self, name, arguments):
        FakeToolBox.calls.append((name, arguments))
        if name == "close_approaches":
            return parse.close_approaches(record("jpl/cad_close_approaches.json", CAD_URL))
        if name == "planet_or_moon":
            body = arguments["name"]
            return horizons.body_facts(record(f"horizons/{body}.json", f"https://ssd.jpl.nasa.gov/api/horizons.api?COMMAND={body}"), body)
        if name == "unit_constants":
            return unit_constants()
        raise ToolError(f"no such tool {name}")


class FakeModel:
    """A chat model that gives scripted answers: tool-calling replies, then one answer per schema."""

    def __init__(self, tool_replies=(), answers=None, fail=False):
        self.tool_replies = list(tool_replies)
        self.answers = {name: list(items) for name, items in (answers or {}).items()}
        self.fail = fail
        self.prompts: dict[str, list[str]] = {}

    def bind_tools(self, tools):
        return RunnableLambda(lambda messages: self.tool_replies.pop(0))

    def with_structured_output(self, schema, method=None):
        def answer(messages):
            if self.fail:
                raise RuntimeError("model unavailable")
            text = messages[0].content if isinstance(messages[0].content, str) else str(messages[0].content)
            self.prompts.setdefault(schema.__name__, []).append(text)
            return self.answers[schema.__name__].pop(0)

        return RunnableLambda(answer)


class FakeRenderer:
    def __init__(self, problems=None):
        self.problems = list(problems or [])  # lists of problems to return from validate, in order
        self.validated = []

    def validate(self, storyboard, fact_sheet):
        self.validated.append(storyboard)
        return self.problems.pop(0) if self.problems else []

    def render(self, storyboard, fact_sheet, out):
        out.write_bytes(b"fake video")

    def still(self, storyboard, fact_sheet, frame, out):
        out.write_bytes(b"\x89PNG fake")


def settings(tmp_path, max_model_calls=60) -> Settings:
    return Settings(
        database_url=None,
        writer_model="w",
        checker_model="c",
        fallback_checker_model="f",
        vision_model="v",
        max_model_calls=max_model_calls,
        output_dir=tmp_path / "output",
        renderer_dir=Path(__file__).resolve().parents[1] / "renderer",
        render_gl=None,
        browser_executable=None,
    )


# --- A scripted flyby reel about 2010 VQ, which passes Earth on 12 Dec 2026 ---

VQ = "2010_vq_20261212"

RESEARCH_REPLIES = [
    AIMessage(
        content="",
        tool_calls=[
            {"name": "close_approaches", "args": {"date_min": "2026-11-26", "date_max": "2027-01-31"}, "id": "1"},
            {"name": "unit_constants", "args": {}, "id": "2"},
            {"name": "planet_or_moon", "args": {"name": "moon"}, "id": "3"},
        ],
    ),
    AIMessage(content="2010 VQ passes Earth on 12 Dec 2026 at about 4.6 lunar distances. Angle: a close flyby, drawn to scale."),
]

PLAN = FactPlan(
    angle="An asteroid slips past Earth closer than most people think, drawn to scale.",
    source_facts=[f"{VQ}_dist", f"{VQ}_jd", f"{VQ}_v_rel", "au_km", "moon_semi_major_axis_km"],
    labels=["2010_vq_name"],
    worked_out=[WorkedOut(key="vq_ld", formula=f"{VQ}_dist * au_km / moon_semi_major_axis_km", why="closest distance in lunar distances")],
    display=[
        DisplayChoice(key="vq_ld", fact="vq_ld", decimals=1, unit="times the Moon's distance"),
        DisplayChoice(key="vq_date", fact=f"{VQ}_jd", format="date"),
        DisplayChoice(key="vq_speed", fact=f"{VQ}_v_rel", decimals=1, unit="km/s"),
    ],
)

LINES = [
    Line(text="An asteroid passes Earth on {vq_date}", facts_used=[f"{VQ}_jd"]),
    Line(text="{2010_vq_name} comes within {vq_ld}", facts_used=[f"{VQ}_dist", "au_km", "moon_semi_major_axis_km"]),
    Line(text="moving at {vq_speed}", subtext="relative to Earth", facts_used=[f"{VQ}_v_rel"]),
]
SCRIPT = Script(title="A close flyby this December", style="line", lines=LINES)


def storyboard_for(lines) -> Storyboard:
    beats, at = [], 0.5
    for line in lines:
        beats.append(Beat(at=at, until=at + 3.5, text=line.text, subtext=line.subtext))
        at += 3.8
    return Storyboard(
        title="ignored",
        style="line",
        music="line_drone.wav",
        music_volume=0.4,
        scenes=[
            SceneSpec(
                scene="flyby",
                seconds=12,
                params=[
                    Param(name="distance_ld_fact", value="vq_ld"),
                    Param(name="object_label", value="{2010_vq_name}"),
                    Param(name="footnote", value="Earth and asteroid not to scale. Source: NASA/JPL"),
                ],
                beats=beats,
                sounds=[Sound(at=7.0, file="ping.wav", volume=0.6)],
            )
        ],
    )


def all_supported(lines, drawings=1) -> Verdicts:
    return Verdicts(verdicts=[Verdict(claim=l.text, supported=True, reason="matches the facts") for l in lines] + [Verdict(claim="drawing", supported=True, reason="ok")] * drawings)


FRAMES_OK = FrameReports(reports=[FrameReport(frame=f, text_readable=True, nothing_cut_off=True, numbers_match=True) for f in (68, 182, 296)])
