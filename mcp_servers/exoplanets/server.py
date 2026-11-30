"""The exoplanets MCP server: planets around other stars, from the NASA Exoplanet Archive.

Uses the archive's TAP service, which takes an SQL-like query in the URL and
returns JSON: https://exoplanetarchive.ipac.caltech.edu/docs/TAP/usingTAP.html
The table is "pscomppars": one row per confirmed planet, each value taken from
a published paper (named in the matching *_reflink column).

Run it with:  uv run python -m mcp_servers.exoplanets
"""

import re
from pathlib import Path
from typing import Annotated
from urllib.parse import urlencode

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field

from mcp_servers.cache import Cache
from mcp_servers.jpl.parse import make_key, number

TAP_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
CACHE = Cache(Path(__file__).resolve().parents[2] / ".cache" / "exoplanets", max_age_seconds=7 * 24 * 60 * 60)

# column: (unit, title, level when there is no paper reference)
COLUMNS = {
    "sy_dist": ("pc", "distance from the Sun, in parsecs", "measured data"),
    "pl_rade": ("Earth radii", "radius, in Earth radii", "measured data"),
    "pl_bmasse": ("Earth masses", "mass (or minimum mass), in Earth masses", "measured data"),
    "pl_orbper": ("d", "time for one orbit (its year), in days", "measured data"),
    "pl_orbsmax": ("au", "mean distance from its star (semi-major axis), in au", "measured data"),
    "pl_eqt": ("K", "equilibrium temperature: an estimate that ignores any atmosphere", "measured data"),
    "st_teff": ("K", "its star's surface temperature", "measured data"),
    "sy_pnum": (None, "number of known planets in its system", "official release"),
    "disc_year": (None, "year it was discovered", "official release"),
}
TEXT_COLUMNS = ["hostname", "discoverymethod", "disc_facility"]
REFERENCES = ["pl_rade", "pl_bmasse", "pl_orbper", "pl_eqt"]  # columns that have a *_reflink

server = MCPServer(
    "truescale-exoplanets",
    instructions=(
        "Confirmed planets around other stars, from the NASA Exoplanet Archive. Use exoplanet_search "
        "to find a planet's exact name, then exoplanet for its facts. Copy values exactly."
    ),
)


class ArchiveError(Exception):
    pass


def query(sql: str) -> dict:
    """Runs a query, from the cache if it's fresh. Returns {"url", "fetched_at", "data"}."""
    url = f"{TAP_URL}?{urlencode({'query': sql, 'format': 'json'})}"
    cached = CACHE.get(url)
    if cached is not None:
        return cached
    try:
        response = httpx.get(url, timeout=60)
    except httpx.HTTPError as error:
        raise ArchiveError(f"Couldn't reach the Exoplanet Archive: {error}") from None
    if response.status_code != 200:
        raise ArchiveError(f"The Exoplanet Archive answered with HTTP {response.status_code}")
    data = response.json()
    if not isinstance(data, list):
        raise ArchiveError("The Exoplanet Archive's answer wasn't a list of rows")
    return CACHE.put(url, data)


def quoted(text: str) -> str:
    """Text made safe to put inside '...' in a query."""
    return text.replace("'", "''")


def planet_facts(record: dict) -> dict:
    """Facts about one planet from an archive answer with one row."""
    row = record["data"][0]
    prefix = make_key(row["pl_name"])
    facts = []
    for column, (unit, title, level) in COLUMNS.items():
        value = number(row.get(column))
        if value is None:
            continue
        reference = clean(row.get(f"{column}_reflink")) if column in REFERENCES else None
        facts.append(
            {
                "key": f"{prefix}_{column}",
                "value": value,
                "unit": unit,
                "title": f"{row['pl_name']}: {title}",
                "uncertainty": None,
                "reference": reference,
                "source": record["url"],
                "level": "peer-reviewed paper" if reference else level,
            }
        )
    return {
        "name": row["pl_name"],
        "name_key": f"{prefix}_name",
        "source": record["url"],
        "fetched_at": record["fetched_at"],
        "facts": facts,
        "text_values": {column: row.get(column) for column in TEXT_COLUMNS if row.get(column)},
    }


def clean(reference) -> str | None:
    """Reference links can come as HTML; keep the text only."""
    if not reference:
        return None
    return re.sub(r"<[^>]+>", "", str(reference)).strip() or None


@server.tool()
def exoplanet_search(text: Annotated[str, Field(min_length=2, description='Part of a planet or star name, e.g. "trappist"')]) -> dict:
    """Confirmed exoplanets whose name contains the text (up to 20), to find the exact name."""
    sql = f"select top 20 pl_name,hostname from pscomppars where lower(pl_name) like '%{quoted(text.lower())}%' order by pl_name"
    try:
        record = query(sql)
    except ArchiveError as error:
        raise ToolError(str(error)) from None
    return {"source": record["url"], "matches": [row["pl_name"] for row in record["data"]]}


@server.tool()
def exoplanet(name: Annotated[str, Field(min_length=2, description='The exact planet name, e.g. "K2-18 b"')]) -> dict:
    """Facts about one confirmed exoplanet: distance, radius, mass, year length, temperature,
    its star's temperature, and when and how it was found. Each fact names the paper it comes from."""
    columns = ",".join([*COLUMNS, *[f"{c}_reflink" for c in REFERENCES], *TEXT_COLUMNS, "pl_name"])
    sql = f"select {columns} from pscomppars where lower(pl_name) = '{quoted(name.lower())}'"
    try:
        record = query(sql)
    except ArchiveError as error:
        raise ToolError(str(error)) from None
    if not record["data"]:
        raise ToolError(f'No confirmed planet is called "{name}". Use exoplanet_search to find the exact name.')
    return planet_facts(record)
