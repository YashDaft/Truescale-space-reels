"""The reference MCP server: unit definitions needed to convert between units.

Formulas in a fact sheet can't contain typed numbers (decision 10), so
converting au to km, for example, needs "1 au in km" as a source fact.
These are fixed by definition, not measured, and each links to its definition.

Run it with:  uv run python -m mcp_servers.reference
"""

import math

from mcp.server.mcpserver import MCPServer

IAU_UNITS = "https://iauarchive.eso.org/public/measuring/"
LEVEL = "official release"

AU_KM = 149_597_870.7  # IAU 2012 Resolution B2: exactly 149 597 870 700 m

CONSTANTS = [
    ("au_km", AU_KM, "km", "one astronomical unit (au), in km: exact by IAU definition", IAU_UNITS),
    ("light_year_km", 9_460_730_472_580.8, "km", "one light-year, in km: light's travel in one Julian year, exact by IAU definition", IAU_UNITS),
    # IAU 2015 Resolution B2: a parsec is exactly 648000/pi au
    ("parsec_km", 648_000 / math.pi * AU_KM, "km", "one parsec, in km: exactly 648000/pi au by IAU definition", "https://arxiv.org/abs/1510.06262"),
    ("speed_of_light_km_s", 299_792.458, "km/s", "the speed of light in vacuum, in km/s: exact by SI definition", "https://physics.nist.gov/cgi-bin/cuu/Value?c"),
]

server = MCPServer(
    "truescale-reference",
    instructions="Unit definitions (au, light-year, parsec, speed of light) as source facts, for converting units in formulas.",
)


@server.tool()
def unit_constants() -> dict:
    """Unit definitions for converting between units in formulas: 1 au, 1 light-year and
    1 parsec in km, and the speed of light in km/s. Exact by definition."""
    return {
        "facts": [
            {"key": key, "value": value, "unit": unit, "title": title, "uncertainty": None, "reference": None, "source": source, "level": LEVEL}
            for key, value, unit, title, source in CONSTANTS
        ]
    }
