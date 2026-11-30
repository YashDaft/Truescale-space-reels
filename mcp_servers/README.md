# MCP servers

Each server wraps one family of official data sources and gives agents tools that return **source facts**: numbers copied from the source by code, each with its link and level, ready for the fact sheet builder.

```python
builder.add_source_fact(fact["key"], fact["value"], fact["source"], fact["level"])
```

## jpl: asteroids, comets, planets, moons and the Sun from NASA/JPL

Uses JPL's [Solar System Dynamics API](https://ssd-api.jpl.nasa.gov/doc/), which returns JSON. No key is needed.

| Tool | What it returns |
|---|---|
| `small_body(name)` | One asteroid or comet from the [Small-Body Database](https://ssd-api.jpl.nasa.gov/doc/sbdb.html): its orbit (size of orbit, period, closest possible distance to Earth's orbit…) and physical data (diameter, rotation period, albedo…). |
| `close_approaches(date_min, date_max, max_distance_ld=10)` | Asteroids and comets passing Earth between two dates, from [Close-Approach Data](https://ssd-api.jpl.nasa.gov/doc/cad.html). Includes the time as a Julian date, for the `date` display format. |
| `planet_or_moon(name)` | The Sun, the planets, Pluto and 12 large moons from [Horizons](https://ssd-api.jpl.nasa.gov/doc/horizons.html): radius, mass, density, gravity, escape speed, day and year length, tilt, temperature, orbital speed. Read through a whitelist (decision 17). |

Each fact looks like this:

```json
{
  "key": "433_eros_diameter",
  "value": 16.84,
  "unit": "km",
  "title": "diameter",
  "uncertainty": 0.06,
  "reference": "Yeomans et al. (2000) Science v.289,pp.2085-2088",
  "source": "https://ssd-api.jpl.nasa.gov/sbdb.api?sstr=Eros&phys-par=1&full-prec=1",
  "level": "measured data"
}
```

Values that aren't a single number, such as a shape (`34.4x11.2x11.2`) or a spectral type (`S`), come back separately in `text_values`.

If a name matches several objects, the tool answers with an error that lists them, so the agent can ask again with one designation.

Results also carry a `name_key` for names with digits (e.g. `433_eros_name`), so the pipeline can show them on screen as labels.

### Running it

```bash
uv run python -m mcp_servers.jpl
```

To try it in Claude Desktop, add this to its MCP settings, with your own path to the repo:

```json
{
  "mcpServers": {
    "truescale-jpl": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/Truescale-space-reels", "python", "-m", "mcp_servers.jpl"]
    }
  }
}
```

### Cache

Answers are saved in `.cache/jpl/` at the top of the repo, with the URL and the time they were fetched: small-body data for 7 days, close approaches for 1 day. Answers that are only an error message, like "not found", aren't saved.

## exoplanets: planets around other stars

Uses the [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/docs/TAP/usingTAP.html)'s TAP service (table `pscomppars`, one row per confirmed planet). Run with `uv run python -m mcp_servers.exoplanets`.

| Tool | What it returns |
|---|---|
| `exoplanet_search(text)` | Up to 20 planet names containing the text |
| `exoplanet(name)` | Distance, radius and mass (in Earth units), year length, distance from its star, estimated temperature, its star's temperature, and when and how it was found. Values with a paper reference get the level "peer-reviewed paper". |

## reference: unit definitions

`unit_constants()` returns 1 au, 1 light-year and 1 parsec in km, and the speed of light, each exact by definition and linked to it. Formulas can't contain typed numbers (decision 10), so unit conversions use these. Run with `uv run python -m mcp_servers.reference`.
