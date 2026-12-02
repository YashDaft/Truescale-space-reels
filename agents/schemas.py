"""The shapes of the models' answers. Each model step must answer with one of these."""

from typing import Literal

from pydantic import BaseModel, Field

# --- Fact sheet step ---


class WorkedOut(BaseModel):
    key: str = Field(description="A new key, lowercase letters, digits and _ only")
    formula: str = Field(description="Only + - * / ( ) and keys of facts listed before it. No typed numbers.")
    why: str = Field(description="What it means, e.g. 'closest distance in lunar distances'")


class DisplayChoice(BaseModel):
    key: str = Field(description="The display key used as {placeholder} in text")
    fact: str = Field(description="The fact this text is made from")
    format: Literal["number", "count", "percent", "minutes_seconds", "date", "year"] = "number"
    decimals: int = 0
    scale: Literal["thousand", "million", "billion", "trillion"] | None = None
    unit: str = Field(default="", description="Words after the number, no digits, e.g. 'km' or 'Earths'")


class FactPlan(BaseModel):
    angle: str = Field(description="The reel's idea in one sentence")
    source_facts: list[str] = Field(description="Keys of found facts to copy into the fact sheet")
    labels: list[str] = Field(default_factory=list, description="Name keys of found names (with digits) to show on screen")
    worked_out: list[WorkedOut] = Field(default_factory=list)
    display: list[DisplayChoice] = Field(default_factory=list)


# --- Writer step ---


class Line(BaseModel):
    text: str = Field(description="One short on-screen line. Numbers and digit-containing names only as {placeholders}.")
    subtext: str | None = Field(default=None, description="Optional smaller line under it, same rules")
    facts_used: list[str] = Field(description="Every fact key this line's claim rests on")


class Script(BaseModel):
    title: str = Field(description="Working title, no digits")
    style: Literal["cinematic", "flat", "line"]
    lines: list[Line]


# --- Storyboard step (matches renderer/src/types.ts) ---


class Beat(BaseModel):
    at: float
    until: float
    text: str
    subtext: str | None = None


class Sound(BaseModel):
    at: float
    file: str
    volume: float | None = None


class Param(BaseModel):
    # A list of name/value pairs instead of a dict: Claude's structured outputs can't
    # describe a dict with free-form keys, so it would always come back empty (decision 20)
    name: str
    value: str | list[str] = Field(description="A text, or a list of texts for list-type parameters")


class SceneSpec(BaseModel):
    scene: str
    seconds: float
    params: list[Param] = Field(default_factory=list)
    beats: list[Beat] = Field(default_factory=list)
    sounds: list[Sound] = Field(default_factory=list)


class Storyboard(BaseModel):
    title: str
    style: str
    music: str
    music_volume: float
    scenes: list[SceneSpec]


# --- Checker step ---


class Verdict(BaseModel):
    claim: str = Field(description="The claim, exactly as given")
    supported: bool
    reason: str = Field(description="Why, pointing at the facts. For unsupported claims, what is wrong.")


class Verdicts(BaseModel):
    verdicts: list[Verdict]


# --- Frame check step ---


class FrameReport(BaseModel):
    frame: int
    text_readable: bool
    nothing_cut_off: bool
    numbers_match: bool = Field(description="Every number on screen matches the expected text")
    problem: str = Field(default="", description="What is wrong, if anything")


class FrameReports(BaseModel):
    reports: list[FrameReport]
