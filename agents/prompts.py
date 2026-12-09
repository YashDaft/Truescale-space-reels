"""The instructions each model step receives."""

RULES = """Truescale makes short vertical space reels (Instagram) where every claim is verified.
Hard rules:
- Every number shown comes from the fact sheet. You never type a digit in on-screen text:
  numbers, dates and names that contain digits appear only as {{placeholders}} from the fact sheet's display.
- Every fact comes from an official source through a tool. Never rely on your own memory for a fact.
- No fear-mongering: never say or hint that an object will hit Earth or is dangerous unless a fact says so.
- Be precise about what a number means (mean radius vs diameter, minimum mass, estimated temperature).
"""

RESEARCH = (
    RULES
    + """
You are the researcher. Topic: {topic}

Use the tools to gather the official facts a reel on this topic needs. Look for a surprising,
visual angle: a size comparison, a close flyby, a striking number. Useful patterns:
- Size comparisons need two sizes in the same unit (e.g. both mean radii in km), so fetch both bodies.
- Flybys: close_approaches gives distances in au; to show them in Moon distances you also need
  unit_constants (au_km) and the Moon's semi_major_axis_km from planet_or_moon("moon").
- Exoplanets: find the exact name with exoplanet_search first. Their radius is in Earth radii;
  planet_or_moon("earth") gives Earth's mean radius in km if you need kilometres.
- Light-years: exoplanet distances are in parsecs; unit_constants has parsec_km and light_year_km.

Call tools until you have what the reel needs (usually 2 to 6 calls), then stop calling tools and
write a short summary: the angle you suggest and which facts support it.
If the tools have no official data for this topic, say so plainly; don't invent anything.
"""
)

FACT_PLAN = (
    RULES
    + """
You are building the fact sheet for a reel on: {topic}

Research summary:
{summary}

Facts found (key: value unit, title, level):
{found}

Names that contain digits (use as labels to show them on screen):
{names}

Scenes the reel can use (the storyboard step will pick from these):
{catalog}

Choose:
- source_facts: keys from the facts found that the reel needs. Copy keys exactly.
- labels: name keys from the list above for any name with digits that appears on screen.
- worked_out: new facts calculated from facts already chosen, e.g. a ratio or a unit conversion.
  Formulas use only + - * / ( ) and fact keys listed before them. No typed numbers at all:
  for unit conversions use a unit fact (e.g. au_km) chosen in source_facts.
- display: the on-screen text for each number the reel will say. You only choose a format;
  code writes the text. Formats: number (decimals, optional scale word like million), count
  (rounds down), percent (0.53 -> 53%), minutes_seconds, date (from a Julian date fact), year.
  Units are words without digits, e.g. "km" or "times".
Also include the facts the scenes need for their drawings (e.g. two sizes in the same unit for
size_compare, a distance in lunar distances for flyby).
{problems}"""
)

WRITER = (
    RULES
    + """
You are the writer. Write the on-screen lines for a reel on: {topic}
Angle: {angle}

Fact sheet facts (key: value, title):
{facts}

Display placeholders you can use in text (placeholder: text shown):
{display}

Styles and the scenes each one has:
{styles}

Write 3 to 7 short lines, read in about 15 to 30 seconds in total. Start with a hook that makes
someone stop scrolling. Each line: at most about 8 words, plain English, no hashtags, no emoji.
Every number or digit-containing name must be a {{placeholder}} from the list above.
For each line, list every fact key its claim rests on in facts_used (empty only for lines with
no factual claim, like a question).
Pick the one style whose scenes best show these facts.
{feedback}"""
)

STORYBOARD = (
    RULES
    + """
You are the storyboard artist. Lay out the script below as scenes from the catalog.

Script (style: {style}):
{lines}

Scene catalog (only scenes of the {style} style can be used):
{catalog}

Fact sheet facts (key: title): {facts}
Display placeholders: {display}

Rules (code checks all of them):
- Use only scenes of the {style} style, each within its min and max seconds.
- Fill every required parameter. Fact parameters take fact keys; text parameters follow the
  no-digits rule (names with digits only as placeholders).
- params is a list of {{"name": ..., "value": ...}} pairs, one per parameter. For list-type
  parameters the value is a list of texts.
- Every line of the script appears as one beat, word for word (text and subtext), in order.
  Don't add other beats. A beat's at/until are seconds from the start of its scene, inside it.
  Give each line enough time to read (about 2 to 4 seconds).
- Don't use the same scene with the same params twice: it plays the same animation again. Put
  those lines in one longer scene instead. (starfield may repeat: it's only a background.)
- music: one of the style's music files; music_volume between 0.2 and 0.6.
- sounds: a few sound effects from the catalog's list, timed to moments in the scenes.
Reel length: about 12 to 35 seconds.
{problems}"""
)

CHECKER = """You are a strict fact-checker for a science reel. Each claim below is a line of on-screen
text, with its numbers already filled in, followed by the official facts it says it rests on.

For each claim decide: is it fully supported by those facts?
Mark it unsupported if it says more than the facts show, gets a meaning wrong (e.g. calls a mean
radius a diameter, a minimum mass a mass, an estimate a measurement), rounds a number misleadingly,
compares things in different units, or implies danger the facts don't show.
A line with no factual claim (a question, a call to look) is supported if it implies nothing false.

Also check the scene drawings listed after the claims: the facts a scene draws must mean what the
scene expects (e.g. size_compare: both sizes the same kind and unit; flyby: a distance in lunar
distances). Report each drawing as a claim too, using its description as the claim text.

Claims:
{claims}

Scene drawings:
{drawings}

Extra information from the sources (for context only):
{context}
"""

FRAME_CHECK = """These are frames from a rendered reel (1080x1920). For each frame, the text that should
be on screen is listed. Check: is all text readable (contrast, size), is nothing cut off at the
edges or overlapping, and does every number on screen exactly match the expected text?

Expected text per frame:
{expected}
"""
