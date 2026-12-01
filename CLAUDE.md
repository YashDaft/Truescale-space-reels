# Truescale: notes for Claude

Truescale makes short vertical space reels where every number is checked against official sources. A topic goes in; agents research official data, build a fact sheet, write on-screen lines, lay out a storyboard from a scene catalog, verify every claim, render the video, and pause for the owner's review.

The owner reviews and merges every change but doesn't write the code. Explain things clearly; keep code simple enough to read and explain in an interview.

## Map

| Folder | What it is | Read first |
|---|---|---|
| `renderer/` | Remotion + Three.js. Storyboard + fact sheet JSON → video. Scenes, styles, `scene_catalog.json`, `src/validate.ts` | `renderer/README.md` |
| `factsheet/` | Pydantic schema and builder for fact sheets; formulas; display formats | `factsheet/schema.py`, `builder.py` |
| `mcp_servers/` | MCP servers: `jpl` (asteroids, comets, flybys, planets, moons), `exoplanets`, `reference` (unit definitions), with a file cache | `mcp_servers/README.md` |
| `agents/` | LangGraph pipeline: research → fact_sheet → write → storyboard → verify → render → check_frames → review → publish. CLI in `agents/cli.py` | `agents/graph.py` |
| `tests/` | pytest. Saved real API answers in `tests/fixtures/`; scripted models in `tests/pipeline_fakes.py` | |
| `docs/decisions.md` | Every design decision with what was considered and why | Read before changing a design |

## Core rules (don't break these)

1. **The AI never types a number.** On-screen text uses `{placeholders}` from the fact sheet's `display`. Names with digits ("433 Eros") are labels in `display` too. Formulas contain only `+ - * /`, brackets and fact keys, no typed numbers.
2. **Facts come from tools, copied by code.** The research step collects facts from tool results; the fact sheet step only chooses keys. A model never retypes a value.
3. **The pipeline's agents only choose scenes from the catalog and fill in their settings** (storyboard JSON). They never write animation code. New scenes are written during development, test-rendered, and approved by the owner before they enter the catalog.
4. **Every fact has a source link and a level:** measured data, official release, peer-reviewed paper, or preprint. News and social media are never fact sources.
5. **No fear-mongering.** Never imply an object will hit Earth or is dangerous unless a fact says so (the verify step blocks risk words).
6. **Correct pictures:** flat and line styles are drawn to scale from fact-sheet numbers; cinematic is mood, not to scale.

## How to work

- **Before changing anything, explain the plan and whether it will work, then wait for the owner's OK.** This applies to code, config and docs.
- **Work on a new branch and open a PR. Never push to `main`.** Show the result and wait for approval before opening the PR.
- **List every change and why**, every time code is revised.
- **Keep code simple.** No clever abstractions; plain functions and clear names.
- Explanations, learning notes and review questions go in the chat. **PR descriptions stay short and professional** (the repo is public). No session links and no personal or career reasons in commits, PRs or docs.
- **Never open, print or edit `.env`.** It holds API keys and the database URL. Commands that need it (`truescale make`) read it themselves. `.env.example` is the template and must never contain real keys.
- When a design decision is made, add it to `docs/decisions.md` (decided / considered / why).
- Fix the cause, not the symptom. If a fix needs a new dependency, say so and why.
- Before saying something works, run it: tests, the type check, and a real pipeline run when the change touches the pipeline.

## Commands

Run from the repo root unless noted. The owner is on Windows (PowerShell); paths and commands must work there.

```bash
uv sync                          # Python environment (.venv) from uv.lock, Python 3.12
uv run pytest                    # all Python tests; no network or keys needed
uv run truescale setup           # create the LangGraph tables in Neon (once)
uv run truescale make "topic"    # make a reel; pauses for review (y / n / notes)
uv run truescale resume REEL_ID  # continue a reel waiting for review

cd renderer
npm install
npm run typecheck                                  # TypeScript check
npm run validate -- tests/scenes/flyby.json        # renderer rules, no render
npx remotion still src/index.ts Reel out/x.png --props=tests/scenes/flyby.json --frame=250
npx remotion studio                                # preview scenes in the browser
```

Finished reels go to `output/<reel id>/` (`reel.mp4`, `caption.txt`, `credits.txt`, `manifest.json`). API answers are cached in `.cache/`. Both are gitignored.

## Settings

`agents/config.py` reads `.env`: `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `DATABASE_URL` (Neon, connection pooling off), and optional `WRITER_MODEL`, `CHECKER_MODEL`, `FALLBACK_CHECKER_MODEL`, `VISION_MODEL`, `MAX_MODEL_CALLS`, `OUTPUT_DIR`, `RENDER_GL`. See `.env.example`.

## Known limits

- One style per reel: each scene belongs to one style.
- The verify loop rewrites, then drops failing lines, then sends to review; it doesn't go back to research yet.
- Topics without official data in the connected sources (black holes, galaxies, imagery, eclipses) stop with a message.
- Next planned work: Langfuse tracing and the planted-errors evaluation, plus lint, type checks, coverage and security checks in CI.
