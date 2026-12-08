"""The whole pipeline, run as a graph with scripted models (see pipeline_fakes.py)."""

import json
import re

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agents.graph import build_graph
from agents.models import Models
from agents.render import RenderError, beat_frames
from agents.schemas import Line, Script, Verdict, Verdicts
from agents.verify import fill
from tests.pipeline_fakes import (
    FRAMES_OK,
    LINES,
    PLAN,
    RESEARCH_REPLIES,
    SCRIPT,
    VQ,
    FakeModel,
    FakeRenderer,
    FakeToolBox,
    all_supported,
    settings,
    storyboard_for,
)


def make(models, tmp_path, renderer=None, max_model_calls=60):
    graph = build_graph(models, FakeToolBox, renderer or FakeRenderer(), settings(tmp_path, max_model_calls)).compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "test"}, "recursion_limit": 100}
    return graph, config


def start(graph, config):
    return graph.invoke({"topic": "asteroid flybys this month", "reel_id": "flyby-test", "status": "working", "model_calls": 0}, config)


def happy_models(script=SCRIPT, extra_writer=None, checker_answers=None, checker_fail=False):
    writer_answers = {"FactPlan": [PLAN], "Script": [script], "Storyboard": [storyboard_for(script.lines)]}
    for name, items in (extra_writer or {}).items():
        writer_answers[name] = items + writer_answers.get(name, [])
    return Models(
        writer=FakeModel(tool_replies=list(RESEARCH_REPLIES), answers=writer_answers),
        checker=FakeModel(answers={"Verdicts": checker_answers or [all_supported(script.lines)]}, fail=checker_fail),
        fallback_checker=FakeModel(answers={"Verdicts": [all_supported(script.lines)]}),
        vision=FakeModel(answers={"FrameReports": [FRAMES_OK]}),
    )


def test_a_reel_goes_from_topic_to_output_folder(tmp_path):
    graph, config = make(happy_models(), tmp_path)

    paused = start(graph, config)

    # It pauses for review with the video and the lines filled in
    review = paused["__interrupt__"][0].value
    assert review["video"].endswith("reel.mp4")
    assert review["lines"][0] == "An asteroid passes Earth on 12 Dec 2026"
    assert review["lines"][1] == "2010 VQ comes within 4.6 times the Moon's distance"

    done = graph.invoke(Command(resume={"approved": True, "notes": ""}), config)

    assert done["status"] == "done"
    folder = tmp_path / "output" / "flyby-test"
    assert {p.name for p in folder.iterdir()} >= {"reel.mp4", "caption.txt", "credits.txt", "manifest.json", "storyboard.json", "fact_sheet.json", "frames"}
    caption = (folder / "caption.txt").read_text()
    assert "NASA/JPL Close-Approach Data (measured data)" in caption
    assert "International Astronomical Union (official release)" in caption


def test_every_number_comes_from_the_sources(tmp_path):
    graph, config = make(happy_models(), tmp_path)
    paused = start(graph, config)
    state = graph.get_state(config).values

    sheet = state["fact_sheet"]
    # Values were copied from the tool results by code, not typed by the model
    assert sheet["facts"][f"{VQ}_dist"]["value"] == 0.011715191719348
    assert sheet["facts"]["vq_ld"]["value"] == pytest.approx(0.011715191719348 * 149597870.7 / 384400)
    assert sheet["display"]["2010_vq_name"] == "2010 VQ"
    # No digit appears in any line or storyboard text outside a placeholder
    for scene in state["storyboard"]["scenes"]:
        for beat in scene["beats"]:
            assert not re.search(r"\d", re.sub(r"\{[a-z0-9_]+\}", "", beat["text"]))
    assert paused["__interrupt__"]


def test_research_without_official_data_stops(tmp_path):
    models = happy_models()
    models.writer.tool_replies = [RESEARCH_REPLIES[1].model_copy(update={"content": "No tool covers black hole mergers."})]
    graph, config = make(models, tmp_path)

    result = start(graph, config)

    assert result["status"] == "stopped"
    assert "No official data" in result["stop_reason"]
    assert "__interrupt__" not in result


def test_a_fact_plan_with_unknown_keys_is_retried(tmp_path):
    bad = PLAN.model_copy(update={"source_facts": [*PLAN.source_facts, "made_up_fact"]})
    models = happy_models(extra_writer={"FactPlan": [bad]})
    graph, config = make(models, tmp_path)

    start(graph, config)

    second_prompt = models.writer.prompts["FactPlan"][1]
    assert '"made_up_fact" is not one of the facts found' in second_prompt


def test_a_script_with_a_typed_number_is_retried(tmp_path):
    typed = Script(title="x", style="line", lines=[Line(text="It passes at 4.6 Moon distances", facts_used=[]), *LINES[1:]])
    models = happy_models(extra_writer={"Script": [typed]})
    graph, config = make(models, tmp_path)

    start(graph, config)

    assert "has a typed digit" in models.writer.prompts["Script"][1]


def test_renderer_rule_problems_go_back_to_the_storyboard(tmp_path):
    models = happy_models(extra_writer={"Storyboard": [storyboard_for(LINES)]})
    renderer = FakeRenderer(problems=[["Scene 1 (flyby): 20 s is outside 9-14 s"]])
    graph, config = make(models, tmp_path, renderer)

    start(graph, config)

    assert "20 s is outside 9-14 s" in models.writer.prompts["Storyboard"][1]
    assert len(renderer.validated) == 2


def repeating_storyboard():
    """The usual storyboard, with its last line moved to a second, identical scene."""
    board = storyboard_for(LINES)
    first = board.scenes[0]
    second = first.model_copy(update={"beats": first.beats[-1:]})
    first.beats = first.beats[:-1]
    board.scenes.append(second)
    return board


def test_a_repeated_animation_goes_back_to_the_storyboard(tmp_path):
    models = happy_models(extra_writer={"Storyboard": [repeating_storyboard()]})
    graph, config = make(models, tmp_path)

    start(graph, config)

    assert "repeats the animation of scene 1" in models.writer.prompts["Storyboard"][1]
    assert len(graph.get_state(config).values["storyboard"]["scenes"]) == 1


def test_a_repeated_animation_never_stops_the_reel(tmp_path):
    models = happy_models(extra_writer={"Storyboard": [repeating_storyboard() for _ in range(3)]}, checker_answers=[all_supported(LINES, drawings=2)])
    graph, config = make(models, tmp_path)

    paused = start(graph, config)

    assert len(models.writer.prompts["Storyboard"]) == 3
    assert not paused["__interrupt__"][0].value.get("stop_reason")
    assert len(graph.get_state(config).values["storyboard"]["scenes"]) == 2


class BrokenRenderer(FakeRenderer):
    def validate(self, storyboard, fact_sheet):
        raise RenderError("Couldn't start the renderer with npx: not a valid Win32 application")


def test_a_renderer_that_cant_start_stops_with_a_message(tmp_path):
    models = happy_models()
    graph, config = make(models, tmp_path, BrokenRenderer())

    paused = start(graph, config)

    review = paused["__interrupt__"][0].value
    assert review["stop_reason"] == "The renderer couldn't run."
    assert len(models.writer.prompts["Storyboard"]) == 1  # not retried: asking the model again won't help


def test_an_unsupported_line_is_rewritten(tmp_path):
    rejected = Verdicts(
        verdicts=[
            Verdict(claim=LINES[0].text, supported=True, reason="ok"),
            Verdict(claim=LINES[1].text, supported=False, reason="Says 'within'; the facts give the nominal distance, not the minimum."),
            Verdict(claim=LINES[2].text, supported=True, reason="ok"),
            Verdict(claim="drawing", supported=True, reason="ok"),
        ]
    )
    fixed = Script(title=SCRIPT.title, style="line", lines=[LINES[0], Line(text="{2010_vq_name} passes at about {vq_ld}", facts_used=LINES[1].facts_used), LINES[2]])
    models = happy_models(script=fixed, extra_writer={"Script": [SCRIPT], "Storyboard": [storyboard_for(LINES)]}, checker_answers=[rejected, all_supported(fixed.lines)])
    graph, config = make(models, tmp_path)

    paused = start(graph, config)

    assert "nominal distance, not the minimum" in models.writer.prompts["Script"][1]
    assert paused["__interrupt__"][0].value["lines"][1] == "2010 VQ passes at about 4.6 times the Moon's distance"


def test_lines_that_keep_failing_are_dropped(tmp_path):
    def reject_second():
        return Verdicts(verdicts=[Verdict(claim="a", supported=i != 1, reason="unsupported" if i == 1 else "ok") for i in range(3)] + [Verdict(claim="d", supported=True, reason="ok")])

    kept = [LINES[0], LINES[2]]
    models = happy_models(extra_writer={"Script": [SCRIPT]}, checker_answers=[reject_second(), reject_second(), all_supported(kept)])
    # First version, rewritten version (still failing), then the version without the dropped line
    models.writer.answers["Storyboard"] = [storyboard_for(LINES), storyboard_for(LINES), storyboard_for(kept)]
    graph, config = make(models, tmp_path)

    paused = start(graph, config)

    review = paused["__interrupt__"][0].value
    assert review["dropped"] == [LINES[1].text]
    assert len(review["lines"]) == 2


def test_the_checker_falls_back_to_the_other_provider(tmp_path):
    models = happy_models(checker_fail=True)
    graph, config = make(models, tmp_path)

    paused = start(graph, config)

    assert paused["__interrupt__"]
    assert models.fallback_checker.prompts["Verdicts"]


def test_the_budget_stops_the_loop_and_asks_you(tmp_path):
    rejected = Verdicts(verdicts=[Verdict(claim="a", supported=False, reason="nope")] * 3 + [Verdict(claim="d", supported=True, reason="ok")])
    models = happy_models(checker_answers=[rejected])
    graph, config = make(models, tmp_path, max_model_calls=4)

    paused = start(graph, config)

    review = paused["__interrupt__"][0].value
    assert "budget" in review["stop_reason"]
    assert review["video"] is None


def test_your_notes_send_it_back_to_the_writer(tmp_path):
    models = happy_models(extra_writer={"Script": [SCRIPT], "Storyboard": [storyboard_for(LINES)]}, checker_answers=[all_supported(LINES), all_supported(LINES)])
    models.vision.answers["FrameReports"].append(FRAMES_OK)
    graph, config = make(models, tmp_path)
    start(graph, config)

    paused = graph.invoke(Command(resume={"approved": False, "notes": "Make the hook punchier"}), config)

    assert "Make the hook punchier" in models.writer.prompts["Script"][1]
    assert paused["__interrupt__"]


def test_rejecting_without_notes_ends_it(tmp_path):
    graph, config = make(happy_models(), tmp_path)
    start(graph, config)

    result = graph.invoke(Command(resume={"approved": False, "notes": ""}), config)

    assert result["status"] == "rejected"


def test_frames_are_taken_mid_beat():
    board = storyboard_for(LINES).model_dump(exclude_none=True)
    display = {"vq_date": "12 Dec 2026", "vq_ld": "4.6 x", "vq_speed": "4.3 km/s", "2010_vq_name": "2010 VQ"}
    frames = beat_frames(board, display)
    assert [f for f, _ in frames] == [68, 182, 296]
    assert frames[2][1] == "moving at 4.3 km/s / relative to Earth"


def test_fill():
    assert fill("at {a} and {b}", {"a": "1"}) == "at 1 and {b}"


def test_the_caption_has_no_api_jargon(tmp_path):
    graph, config = make(happy_models(), tmp_path)
    start(graph, config)
    graph.invoke(Command(resume={"approved": True, "notes": ""}), config)
    manifest = json.loads((tmp_path / "output" / "flyby-test" / "manifest.json").read_text())
    assert manifest["facts"]["vq_ld"]["formula"] == f"{VQ}_dist * au_km / moon_semi_major_axis_km"
    assert manifest["checks"]["claims"][0]["supported"] is True
