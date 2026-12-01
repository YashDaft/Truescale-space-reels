"""The exoplanet and reference servers. Exoplanet fixtures are real archive answers saved on 30 Nov 2026."""

import asyncio
import json
from pathlib import Path

import pytest
from mcp.client import Client

from factsheet import FactSheetBuilder
from mcp_servers.cache import Cache
from mcp_servers.exoplanets import server as exoplanets
from mcp_servers.reference import server as reference

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "exoplanets"


class FakeResponse:
    status_code = 200

    def __init__(self, fixture):
        self._data = json.loads((FIXTURES / fixture).read_text())

    def json(self):
        return self._data


@pytest.fixture
def archive(monkeypatch, tmp_path):
    asked = []
    answers = {}

    def fake_get(url, timeout):
        asked.append(url)
        return answers["next"]

    monkeypatch.setattr(exoplanets.httpx, "get", fake_get)
    monkeypatch.setattr(exoplanets, "CACHE", Cache(tmp_path, max_age_seconds=60))
    return answers, asked


def call(server, tool, arguments):
    async def run():
        async with Client(server) as client:
            return await client.call_tool(tool, arguments)

    return asyncio.run(run())


def test_k2_18_b(archive):
    answers, asked = archive
    answers["next"] = FakeResponse("k2_18_b.json")

    result = call(exoplanets.server, "exoplanet", {"name": "K2-18 b"})
    planet = json.loads(result.content[0].text)

    assert "lower%28pl_name%29+%3D+%27k2-18+b%27" in asked[0]
    assert planet["name"] == "K2-18 b"
    assert planet["name_key"] == "k2_18_b_name"
    facts = {fact["key"]: fact for fact in planet["facts"]}
    radius = facts["k2_18_b_pl_rade"]
    assert radius["value"] == 2.37
    assert radius["unit"] == "Earth radii"
    assert radius["reference"] == "Sarkis et al. 2018"
    assert radius["level"] == "peer-reviewed paper"
    assert facts["k2_18_b_sy_dist"]["level"] == "measured data"  # no paper given for the distance
    assert facts["k2_18_b_disc_year"]["value"] == 2015
    assert planet["text_values"]["discoverymethod"] == "Transit"


def test_unknown_planet_points_to_search(archive):
    answers, _ = archive
    answers["next"] = type("Empty", (), {"status_code": 200, "json": lambda self: []})()

    result = call(exoplanets.server, "exoplanet", {"name": "Planet Nine"})

    assert result.is_error
    assert "exoplanet_search" in result.content[0].text


def test_search(archive):
    answers, _ = archive
    answers["next"] = FakeResponse("search_trappist.json")

    result = json.loads(call(exoplanets.server, "exoplanet_search", {"text": "trappist"}).content[0].text)

    assert result["matches"][0] == "TRAPPIST-1 b"
    assert len(result["matches"]) == 7


def test_quotes_in_names_cant_break_the_query():
    assert exoplanets.quoted("it's") == "it''s"


def test_reference_links_lose_their_html():
    assert exoplanets.clean('<a href="x">Smith et al. 2020</a>') == "Smith et al. 2020"


def test_unit_constants():
    facts = {f["key"]: f for f in json.loads(call(reference.server, "unit_constants", {}).content[0].text)["facts"]}
    assert facts["au_km"]["value"] == 149597870.7
    assert facts["light_year_km"]["value"] == 9460730472580.8
    assert facts["parsec_km"]["value"] == pytest.approx(3.0856775814913673e13)
    assert facts["speed_of_light_km_s"]["value"] == 299792.458
    assert all(f["level"] == "official release" for f in facts.values())


def test_a_flyby_distance_in_lunar_distances_needs_no_typed_number():
    # The pattern the pipeline uses: au -> km -> Moon distances, with every number sourced
    builder = FactSheetBuilder()
    builder.add_source_fact("vq_dist", 0.011715191719348, "https://ssd-api.jpl.nasa.gov/cad.api?x", "measured data")
    builder.add_source_fact("au_km", 149597870.7, reference.IAU_UNITS, "official release")
    builder.add_source_fact("moon_semi_major_axis_km", 384400, "https://ssd.jpl.nasa.gov/api/horizons.api?x", "measured data")
    builder.add_worked_out("vq_dist_ld", "vq_dist * au_km / moon_semi_major_axis_km")
    builder.add_display("vq_dist_ld", "vq_dist_ld", decimals=1)

    sheet = builder.build()

    assert sheet.display["vq_dist_ld"] == "4.6"
