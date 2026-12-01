"""The real model setup: settings Claude accepts, and answer shapes it can fill in.

No network: the models are only built, never called.
"""

from anthropic import transform_schema
from langchain_anthropic import ChatAnthropic

from agents.models import make_models, structured
from agents.schemas import Beat, Param, SceneSpec, Storyboard
from agents.writing import board_from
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

