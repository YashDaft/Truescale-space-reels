"""The real model setup: settings Claude accepts, and answer shapes it can fill in.

No network: the models are only built, never called.
"""

import sys

from anthropic import transform_schema
from langchain_anthropic import ChatAnthropic

from agents.models import make_models, structured
from agents.render import Renderer, find_npx
from agents.schemas import Beat, Param, SceneSpec, Storyboard
from agents.writing import board_from, repeated_scenes
from tests.pipeline_fakes import settings


def fake_keys(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")


def test_claude_models_set_no_temperature(monkeypatch, tmp_path):
    # Current Claude models reject a non-default temperature.
    # (Gemini's library fills in its own default, which Gemini accepts.)
    fake_keys(monkeypatch)
    models = make_models(settings(tmp_path))
    for model in (models.writer, models.fallback_checker, models.vision):
        assert model.temperature is None


def test_claude_answers_through_structured_outputs(monkeypatch):
    fake_keys(monkeypatch)
    runnable = structured(ChatAnthropic(model="claude-sonnet-5-5"), Storyboard)
    output_format = runnable.first.kwargs["output_config"]["format"]
    assert output_format["type"] == "json_schema"


def test_scene_params_survive_the_schema_conversion():
    # A free-form dict would become an object with no allowed properties, so always empty
    schema = transform_schema(SceneSpec)
    param = schema["$defs"]["Param"] if "$defs" in schema else schema["properties"]["params"]["items"]
    assert set(param["properties"]) == {"name", "value"}


def board(params):
    beat = Beat(at=0.5, until=3, text="A line")
    return Storyboard(title="ignored", style="flat", music="m.wav", music_volume=0.4, scenes=[SceneSpec(scene="orbit_clock", seconds=10, params=params, beats=[beat])])


def test_params_become_a_dict_with_list_values_kept():
    result, problems = board_from(board([Param(name="planets", value=["earth", "mars"]), Param(name="footnote", value="Not to scale")]), "Title")
    assert problems == []
    assert result["title"] == "Title"
    assert result["scenes"][0]["params"] == {"planets": ["earth", "mars"], "footnote": "Not to scale"}


def test_a_param_given_twice_is_a_problem():
    _, problems = board_from(board([Param(name="footnote", value="a"), Param(name="footnote", value="b")]), "Title")
    assert problems == ['Scene 1 (orbit_clock): parameter "footnote" is given twice']


def test_npx_prefers_the_windows_cmd_file(monkeypatch):
    found = {"npx.cmd": r"C:\nodejs\npx.cmd", "npx": r"C:\nodejs\npx"}
    monkeypatch.setattr("agents.render.shutil.which", found.get)
    assert find_npx() == r"C:\nodejs\npx.cmd"


def test_npx_elsewhere_is_plain_npx(monkeypatch):
    monkeypatch.setattr("agents.render.shutil.which", {"npx": "/usr/bin/npx"}.get)
    assert find_npx() == "/usr/bin/npx"


def test_renderer_output_is_read_as_utf8(tmp_path):
    # Remotion prints characters like "━"; Windows would otherwise read them as cp1252 and fail
    renderer = Renderer(settings(tmp_path))
    renderer.npx = sys.executable
    result = renderer._run(["-c", "import sys; sys.stdout.buffer.write('━━ done'.encode('utf-8'))"], timeout=60)
    assert result.stdout == "━━ done"


def test_the_same_animation_twice_is_reported():
    moon, mars = {"large_fact": "moon_diameter"}, {"large_fact": "mars_diameter"}
    scenes = [{"scene": "size_compare", "params": moon}, {"scene": "size_compare", "params": mars}]
    assert repeated_scenes({"scenes": scenes}) == []

    problems = repeated_scenes({"scenes": [*scenes, {"scene": "size_compare", "params": moon}]})
    assert len(problems) == 1
    assert "Scene 3 (size_compare) repeats the animation of scene 1" in problems[0]


def test_a_plain_backdrop_may_repeat():
    backdrop = {"scene": "starfield", "params": {"tint": "warm"}}
    assert repeated_scenes({"scenes": [backdrop, backdrop]}) == []
