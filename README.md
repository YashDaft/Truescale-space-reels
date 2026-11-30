# Truescale

Space reels where every number is checked against official sources before it reaches the screen.

You give it a topic. Agents research the facts from official sources like NASA/JPL's data, write short on-screen text, and lay out a storyboard from a library of animated scenes. The text is checked against the sources, the reel is rendered, and you approve it before it's posted. No voiceover: animation, text, sound effects and music.

Work in progress.

## How it's built

| Part | Status |
|---|---|
| `renderer/`: storyboard + fact sheet → video (Remotion, Three.js), with validation and 7 scenes in 3 styles | Done |
| `factsheet/`: fact sheet schema and builder (Python, Pydantic) | Done |
| `mcp_servers/`: NASA/JPL (asteroids, comets, flybys, planets, moons), NASA Exoplanet Archive, unit definitions | Done |
| `agents/`: LangGraph pipeline: research → fact sheet → writer → storyboard → verify loop → render → frame check → your review → output folder | Done |
| Langfuse tracing and an evaluation of how many planted errors the checks catch | Next |

Design decisions and the reasons for them are in [docs/decisions.md](docs/decisions.md).

## Making a reel

You need [Node.js](https://nodejs.org) 22 or newer, [uv](https://docs.astral.sh/uv/) and Git.

**Once:**

1. Install everything:
   ```bash
   uv sync
   cd renderer && npm install && cd ..
   ```
2. Make a free database on [Neon](https://neon.tech): create a project, open **Connect**, turn **Connection pooling** off, and copy the connection string.
3. Copy `.env.example` to `.env` and fill in `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY` and `DATABASE_URL`. `.env` is never uploaded.
4. Create the pipeline's tables:
   ```bash
   uv run truescale setup
   ```

**Each reel:**

```bash
uv run truescale make "an asteroid passing Earth this month"
```

It researches, writes, checks every line, renders, and then pauses to show you the video's path and the lines. Type `y` to approve, `n` to reject, or write notes and it makes a new version. Approved reels land in `output/<reel id>/` with `reel.mp4`, `caption.txt`, `credits.txt` and `manifest.json` (every fact, its source and every check).

If you close the window while it waits, continue later with `uv run truescale resume <reel id>`; its progress is saved in Neon.

Topics that work today: asteroids and comets (sizes, orbits), close flybys of Earth, the Sun, planets and large moons (sizes, gravity, days, years), and exoplanets. If a topic has no official data in these sources, the pipeline stops and says so.

## Running the Python tests

The tests use saved API answers and scripted model answers, so they need no network and no API keys.

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
```

How to run the renderer is in [renderer/README.md](renderer/README.md), and the MCP servers in [mcp_servers/README.md](mcp_servers/README.md).

## License

Copyright (c) 2026 Yash Daftari. All rights reserved.

The code is public to read, but it isn't licensed for reuse. Please ask if you'd like to use any of it.
