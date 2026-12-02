"""Steps 6 and 7: render the video, then have a vision model look at frames from it."""

import base64
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from langchain_core.messages import HumanMessage

from agents.models import structured
from agents.prompts import FRAME_CHECK
from agents.schemas import FrameReports
from agents.verify import fill

FPS = 30  # must match renderer/src/Reel.tsx


class RenderError(Exception):
    pass


def find_npx() -> str:
    """The npx program to run. On Windows it's npx.cmd: the file named just "npx" next to it
    is a Unix shell script, which Windows can't start, and shutil.which("npx") can return it."""
    return shutil.which("npx.cmd") or shutil.which("npx") or "npx"


class Renderer:
    """Runs the Remotion renderer (Node) as a separate program."""

    def __init__(self, settings):
        self.dir = settings.renderer_dir
        self.extra = []
        if settings.render_gl:
            self.extra.append(f"--gl={settings.render_gl}")
        if settings.browser_executable:
            self.extra.append(f"--browser-executable={settings.browser_executable}")
        self.npx = find_npx()

    def _props(self, storyboard: dict, fact_sheet: dict, folder: Path) -> Path:
        path = folder / "props.json"
        path.write_text(json.dumps({"storyboard": storyboard, "factSheet": fact_sheet}))
        return path

    def _run(self, args: list[str], timeout: int) -> subprocess.CompletedProcess:
        try:
            # Node writes UTF-8; without this, Windows would read it as cp1252 and fail on characters like "━"
            return subprocess.run([self.npx, *args], cwd=self.dir, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
        except OSError as error:
            raise RenderError(f"Couldn't start the renderer with {self.npx}: {error}") from error

    def validate(self, storyboard: dict, fact_sheet: dict) -> list[str]:
        """The renderer's own rules (src/validate.ts). Returns the problems, if any."""
        with tempfile.TemporaryDirectory() as folder:
            result = self._run(["tsx", "scripts/validate.ts", str(self._props(storyboard, fact_sheet, Path(folder)))], timeout=120)
        if result.returncode == 0:
            return []
        problems = [line[2:] for line in result.stdout.splitlines() if line.startswith("- ")]
        return problems or [result.stdout.strip() or result.stderr.strip()]

    def render(self, storyboard: dict, fact_sheet: dict, out: Path) -> None:
        props = self._props(storyboard, fact_sheet, out.parent)
        result = self._run(["remotion", "render", "src/index.ts", "Reel", str(out), f"--props={props}", *self.extra], timeout=3600)
        if result.returncode != 0 or not out.exists():
            raise RenderError((result.stderr or result.stdout)[-2000:])

    def still(self, storyboard: dict, fact_sheet: dict, frame: int, out: Path) -> None:
        props = self._props(storyboard, fact_sheet, out.parent)
        result = self._run(["remotion", "still", "src/index.ts", "Reel", str(out), f"--props={props}", f"--frame={frame}", *self.extra], timeout=600)
        if result.returncode != 0 or not out.exists():
            raise RenderError((result.stderr or result.stdout)[-2000:])


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def render(state: dict, renderer, settings) -> dict:
    folder = Path(settings.output_dir) / state["reel_id"]
    folder.mkdir(parents=True, exist_ok=True)
    video = folder / "reel.mp4"
    try:
        renderer.render(state["storyboard"], state["fact_sheet"], video)
    except (RenderError, subprocess.TimeoutExpired) as error:
        return {"status": "stopped", "stop_reason": "Rendering failed.", "problems": [str(error)], "output_dir": str(folder)}
    return {"video": str(video), "output_dir": str(folder)}


def beat_frames(storyboard: dict, display: dict) -> list[tuple[int, str]]:
    """The frame in the middle of each text beat, with the text that should be on screen there."""
    frames, start = [], 0.0
    for scene in storyboard["scenes"]:
        for beat in scene.get("beats", []):
            middle = start + (beat["at"] + beat["until"]) / 2
            expected = fill(beat["text"], display) + (f" / {fill(beat['subtext'], display)}" if beat.get("subtext") else "")
            frames.append((round(middle * FPS), expected))
        start += scene["seconds"]
    return frames


def check_frames(state: dict, models, renderer) -> dict:
    if state.get("status") == "stopped":
        return {}
    folder = Path(state["output_dir"]) / "frames"
    folder.mkdir(exist_ok=True)
    frames = beat_frames(state["storyboard"], state["fact_sheet"]["display"])
    content, expected = [], []
    for frame, text in frames:
        path = folder / f"frame_{frame}.png"
        try:
            renderer.still(state["storyboard"], state["fact_sheet"], frame, path)
        except RenderError as error:
            return {"frame_reports": [{"frame": frame, "problem": f"Couldn't render this frame: {error}"}]}
        content.append({"type": "image", "base64": base64.b64encode(path.read_bytes()).decode(), "mime_type": "image/png"})
        expected.append(f"Frame {frame}: {text}")

    prompt = {"type": "text", "text": FRAME_CHECK.format(expected="\n".join(expected))}
    result: FrameReports = structured(models.vision, FrameReports).invoke([HumanMessage(content=[prompt, *content])])
    return {"frame_reports": [r.model_dump() for r in result.reports], "model_calls": state.get("model_calls", 0) + 1}
