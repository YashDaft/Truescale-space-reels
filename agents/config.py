"""Settings, read from the environment and a .env file at the top of the repo."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Settings:
    database_url: str | None
    writer_model: str  # research, fact sheet, writing and storyboard
    checker_model: str  # checks every line; a different provider from the writer
    fallback_checker_model: str  # used if the checker fails
    vision_model: str  # looks at rendered frames
    max_model_calls: int  # budget per reel: the pipeline stops and asks you when it's used up
    output_dir: Path
    renderer_dir: Path
    render_gl: str | None  # "angle" draws on the graphics card, "swangle" is for a machine without one
    browser_executable: str | None


def load_settings() -> Settings:
    load_dotenv(ROOT / ".env")
    return Settings(
        database_url=os.getenv("DATABASE_URL"),
        writer_model=os.getenv("WRITER_MODEL", "claude-sonnet-5-5"),
        checker_model=os.getenv("CHECKER_MODEL", "gemini-3.5-flash"),
        fallback_checker_model=os.getenv("FALLBACK_CHECKER_MODEL", "claude-opus-5-5"),
        vision_model=os.getenv("VISION_MODEL", "claude-sonnet-5-5"),
        max_model_calls=int(os.getenv("MAX_MODEL_CALLS", "60")),
        output_dir=Path(os.getenv("OUTPUT_DIR", ROOT / "output")),
        renderer_dir=ROOT / "renderer",
        render_gl=os.getenv("RENDER_GL") or None,
        browser_executable=os.getenv("BROWSER_EXECUTABLE") or None,
    )
