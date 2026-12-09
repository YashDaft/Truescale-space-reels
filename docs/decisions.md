# Decisions

Each entry: what was decided, what else was considered, and why.

## 1. The AI can't type numbers

**Decided:** On-screen text may only contain numbers through `{placeholders}` that point at the fact sheet. Text with a typed digit is refused before rendering.

**Considered:** Letting the model write numbers and checking them afterwards against the sources.

**Why:** Checking afterwards depends on the checker catching every mistake. Making typed numbers impossible removes the whole class of mistake. The fact sheet's numbers are copied from sources or worked out by code, never by a model. The same applies inside scenes: animated numbers such as counters and lap counts are calculated by code from the fact sheet's values.

## 2. Agents choose and fill in scenes; they don't write animation code

**Decided:** Animation code is written once per scene and reviewed. A storyboard only picks scenes from `scene_catalog.json` and fills in their settings.

**Considered:** Having a model write new Remotion code for every reel, as many "AI reel" tools do.

**Why:** Generated code can break or draw something wrong in a different way every time, and the visuals couldn't be checked. Fixed scenes with known settings can be checked; for example, `volume_fill` provably draws Jupiter at its real size ratio. Variety comes from combining scenes and adding new ones.

## 3. Scenes and styles are separate

**Decided:** A scene decides what is drawn. A style decides how text looks and moves, and can add an overlay such as film grain.

**Why:** More styles are planned. Keeping text and overlays out of the scenes means a new style doesn't require rewriting every scene.

## 4. The renderer receives its data instead of containing it

**Decided:** The storyboard and fact sheet are passed in as one JSON file (`--props`). The examples are just files.

**Why:** The Python pipeline will write these files and call the renderer. The renderer stays a tool that knows nothing about any particular reel.

## 5. One catalog for both sides

**Decided:** `scene_catalog.json` describes every scene, style, sound and parameter rule. The renderer validates against it, and the storyboard agent will read it to know what it can use.

**Why:** One source of truth, so the agent can't be told about a scene the renderer doesn't have. On startup the renderer also checks that the catalog and the code list the same scenes and styles.

## 6. Every problem is reported at once

**Decided:** The validator collects all problems before failing.

**Why:** The pipeline will send these errors back to the agent to fix. Getting all of them at once means one retry instead of one per mistake.

## 7. Cinematic pictures aren't to scale

**Decided:** The cinematic style shows mood, not proportions; its numbers live in the text. The flat and line styles are drawn to scale.

**Why:** A to-scale Sun-to-Earth flight would show nothing but black for most of the video. Saying this openly is better than implying an accuracy the picture doesn't have.

## 8. Langfuse for tracing and evaluation

**Decided:** Langfuse, self-hosted, rather than LangSmith.

**Considered:** LangSmith, already used in an earlier project.

**Why:** It's open source and can run locally in Docker, it isn't tied to one framework (it builds on OpenTelemetry), and it covers tracing, cost per reel, datasets and experiments.

## 9. On-screen number text is made by code

**Decided:** A fact sheet's `display` text (such as "1,321" or "8 minutes 19 seconds") is made by `factsheet/display.py` from a fact's value. Whoever builds the sheet only picks a format: number, count, percent, or minutes and seconds, with decimals, a scale word like "million" and a unit.

**Considered:** Letting the builder type the display text, as the first example script did.

**Why:** Typed display text would be the one place a model could still type a number, and a wrong "1,231" would pass every other check. Counts round down, so "4 laps" means four finished laps, the same way the orbit scene counts them.

## 10. Formulas can't contain typed numbers

**Decided:** A worked-out fact's formula may only use `+ - * /`, brackets and names of facts listed before it. When a fact sheet is loaded, every formula is worked out again and must give the stored value.

**Considered:** Allowing constants such as `* 100` or `/ 1000` for unit changes.

**Why:** A constant is a typed number. Percentages and "million" are handled by the display formats instead. If a real conversion is needed later, it can be added as a fact with its own source. Working formulas out again on load catches a value changed by hand after it was calculated.

## 11. The first data source is JPL, through its API

**Decided:** The first MCP server wraps JPL's Solar System Dynamics API (asteroids and comets). NASA's planetary fact sheets wait.

**Considered:** Starting with NASA's planetary fact sheets.

**Why:** The fact sheets are web pages with no data API, so a server would have to read numbers out of HTML tables, which breaks quietly if the page layout changes. JPL's API returns JSON with a version number, so a format change can be detected. Its close-approach data also covers asteroid flybys, one of the planned reel formats. The few planet values the example reels use change very rarely and stay hand-checked for now.

## 12. Tools return ready-made source facts

**Decided:** Each tool returns facts with a key, value, unit, source link and level, plus JPL's uncertainty and reference where it gives them. Values are copied from JPL's answer by code, at full precision.

**Why:** The pipeline can pass a fact straight to the fact sheet builder, so no model ever retypes a number between the source and the sheet. The uncertainty and reference are kept so the verify step and the reel's caption can use them later.

## 13. A file cache in front of each API

**Decided:** Every answer is saved as a JSON file with its URL and fetch time, and reused until it's too old (7 days for small-body data, 1 day for close approaches). Error-only answers aren't saved. If JPL's API reaches a new major version, the server refuses to read it.

**Considered:** Storing answers in Postgres now.

**Why:** Files need no setup and are easy to read while building. The saved record already holds what a fact's history needs (where, what and when), so moving it to Postgres later is a storage change, not a design change. Refusing a new major version is safer than reading a changed format wrongly.

## 14. General scenes that work for any topic

**Decided:** Four scenes that draw from whatever facts they're given: `size_compare` (flat), `flyby` (line), `big_number` and `starfield` (cinematic). The first three scenes stay, each tied to one topic.

**Considered:** Writing scenes for specific topics as reels come up.

**Why:** The storyboard agent can only use what's in the catalog. With fixed scenes, the pipeline could only remake three reels. For now a reel uses one style, because each scene belongs to one style. Sharing scenes across styles comes later.

## 15. How the verify loop escalates

**Decided:** If the checker rejects lines, the writer rewrites them and is told exactly why. If the same lines fail again, they're dropped. If it still fails, or the reel has used its budget of model calls (`MAX_MODEL_CALLS`), it goes to you with the problems listed. Scene drawings are checked too: the facts a scene draws must mean what the scene expects.

**Considered:** A fixed number of retries; going back to research.

**Why:** A fixed retry count either gives up too early or wastes money. "Stuck" (the same failure twice) and a budget are better stopping signals. The limits should be set from the planted-errors evaluation. Going back to research is left out of v1 to keep the loop simple.

## 16. Names with digits are labels in the fact sheet

**Decided:** Names like "433 Eros" or "K2-18 b" go in the fact sheet's display as labels, copied from the source by code, and appear on screen as placeholders.

**Why:** On-screen text can't contain typed digits (decision 1), and many space names have digits. Copying them by code keeps the rule with no exceptions.

## 17. Horizons is read through a whitelist

**Decided:** The Horizons reader only takes a listed set of quantities (radius, mass, density, gravity, escape speed, day and year length, tilt, temperature, orbital speed), each with a label pattern and a unit check. It applies mass multipliers like "x 10^24" and skips anything approximate.

**Considered:** Reading every "label = value" pair.

**Why:** Horizons sends free-form text whose labels differ between bodies. Reading everything would produce wrong facts, such as Earth's "1/298" flattening or the Sun's "~1988410" mass. Missing a fact is safe; a wrong one isn't.

## 18. A small MCP adapter instead of langchain-mcp-adapters

**Decided:** `agents/tools.py` connects to the MCP servers with the MCP SDK's own client and passes their tool definitions to the model.

**Why:** langchain-mcp-adapters doesn't yet work with version 2 of the MCP SDK, which the servers use. The adapter is short and also means tool results are collected by code (decision 12).

## 19. The graph runs synchronously; research runs its own event loop

**Decided:** The LangGraph graph is synchronous with the normal Postgres checkpointer (Neon). The research step starts the MCP servers inside its own asyncio loop.

**Considered:** An async graph with the async Postgres checkpointer.

**Why:** On Windows, the async Postgres driver needs one kind of event loop and starting server processes needs the other, so a fully async pipeline can't do both there.

## 20. Claude answers through its structured outputs

**Decided:** Claude models answer with Claude's built-in structured outputs (`method="json_schema"`), and no model sets a temperature. A scene's `params` is a list of `{name, value}` pairs (`value` is a list for list-type parameters), turned back into a dict by code before validation. A name given twice is reported as a problem.

**Considered:** Forced tool calls (the library's default); keeping `params` as a dict; one schema per scene.

**Why:** Current Claude models always think, can't be forced to call a tool, and reject a non-default temperature. Structured outputs guarantee the answer's shape with thinking on. But they can't describe a dict with free-form keys, so `params` would always come back empty. A list of pairs keeps one simple schema; one schema per scene would be stricter but much more code.

## 21. The same animation doesn't play twice

**Decided:** Code checks the storyboard for a scene used twice with the same parameters and sends it back to the model. If the last try still repeats, it's accepted. `starfield` may repeat.

**Considered:** Only asking in the prompt; stopping the reel; a check in the renderer.

**Why:** The first real reel played one size comparison twice, the second time behind lines about something else. A prompt alone can't guarantee it, but a repeat is dull rather than wrong, so it shouldn't stop a reel. That's also why it isn't one of the renderer's rules. `starfield` is only a background.

## 22. Draw on the graphics card, encode on the CPU

**Decided:** On a PC with a graphics card, set `RENDER_GL=angle`. Videos are still encoded on the CPU, and Remotion picks how many frames to render at once. The setting stays off by default, since CI and many machines have no graphics card.

**Considered:** Encoding on the card too (NVENC); limiting how many frames render at once.

**Why:** Measured on a 16-thread PC with an RTX 2080 Super, two runs each. The 3D scene `light_journey` (10 s) took 18 s instead of 40 s, and a frame compared side by side looked the same. A flat reel (22 s) gained only a few seconds. NVENC at 8 Mbps was no faster than drawing on the card alone and made files almost four times bigger. Flat reels peaked at about 60% CPU without a limit, so one isn't needed.
