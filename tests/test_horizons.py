"""Reading JPL Horizons answers. The fixtures are real answers saved on 30 Nov and 8 Dec 2026."""

import json
from pathlib import Path

import pytest

from mcp_servers.jpl.api import JplError
from mcp_servers.jpl.horizons import BODIES, body_facts, read_number, read_rotation_hours

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "horizons"


def facts(body):
    data = json.loads((FIXTURES / f"{body}.json").read_text())
    result = body_facts({"url": "https://ssd.jpl.nasa.gov/api/horizons.api?x", "fetched_at": "t", "data": data}, body)
    return {fact["key"].removeprefix(f"{body}_"): fact for fact in result["facts"]}


def values(body):
    return {key: fact["value"] for key, fact in facts(body).items()}


def test_jupiter():
    jupiter = values("jupiter")
    assert jupiter["mean_radius_km"] == 69911
    assert jupiter["equatorial_radius_km"] == 71492
    assert jupiter["mass_kg"] == 1.89819e27  # "Mass x 10^26 (kg) = 18.9819"
    assert jupiter["density_g_cm3"] == 1.3262
    assert jupiter["surface_gravity_m_s2"] == 24.79
    assert jupiter["escape_speed_km_s"] == 59.5
    assert jupiter["orbit_period_days"] == 4332.589
    assert jupiter["orbit_period_years"] == 11.861982204
    assert jupiter["rotation_period_hours"] == pytest.approx(9 + 55 / 60 + 29.711 / 3600)  # "9h 55m 29.711 s"
    assert jupiter["obliquity_deg"] == 3.13
    assert "mean_temperature_k" not in jupiter  # Jupiter gives a temperature at 1 bar, a different thing


def test_earth_skips_what_it_cant_read_safely():
    earth = values("earth")
    assert earth["mean_radius_km"] == 6371.01
    assert earth["mass_kg"] == 5.97219e24
    assert earth["surface_gravity_m_s2"] == 9.7803267715  # g_e, the equatorial value
    assert earth["rotation_period_hours"] == 23.9344695944
    assert earth["mean_temperature_k"] == 287.6
    assert earth["orbit_period_days"] == 365.25636
    # "Flattening = 1/298.257" and the "Mass layers" column are not read
    assert set(earth) == {
        "mean_radius_km", "mass_kg", "equatorial_radius_km", "density_g_cm3", "surface_gravity_m_s2",
        "escape_speed_km_s", "rotation_period_hours", "mean_temperature_k", "geometric_albedo",
        "obliquity_deg", "orbit_period_years", "orbital_speed_km_s", "orbit_period_days",
    }


def test_mars():
    mars = values("mars")
    assert mars["mass_kg"] == 6.4171e23
    assert mars["density_g_cm3"] == 3.933  # written "3.933(5+-4)"
    assert mars["orbit_period_years"] == 1.88081578
    assert mars["surface_gravity_m_s2"] == 3.71  # equatorial, not the polar 3.758


def test_moon():
    moon = values("moon")
    assert moon["mean_radius_km"] == 1737.53
    assert moon["semi_major_axis_km"] == 384400
    assert moon["orbit_period_days"] == 27.321582
    assert moon["mass_kg"] == 7.349e22


def test_sun_skips_approximate_values():
    sun = values("sun")
    assert sun["mean_radius_km"] == 695700
    assert sun["rotation_period_hours"] == pytest.approx(25.38 * 24)  # given in days
    assert sun["effective_temperature_k"] == 5772
    assert "mass_kg" not in sun  # written "~1988410"


def test_mercury_and_venus_label_their_year_differently():
    mercury, venus = values("mercury"), values("venus")
    assert mercury["orbit_period_days"] == 87.969257  # "Sidereal orb. per. = 87.969257  d    Escape vel. km/s = 4.435"
    assert mercury["orbit_period_years"] == 0.2408467
    assert mercury["escape_speed_km_s"] == 4.435
    assert mercury["density_g_cm3"] == 5.427
    assert venus["orbit_period_days"] == 224.70079922  # "Sidereal orb. per., d"
    assert venus["orbital_speed_km_s"] == 35.021


def test_distances_in_thousands_of_km():
    assert values("titan")["semi_major_axis_km"] == 1221870  # "1221.87 (10^3)"
    assert values("phobos")["semi_major_axis_km"] == 9377.2  # "9.3772(10^3)"


def test_moons():
    assert values("titan")["mean_radius_km"] == 2575.5
    assert values("titan")["orbit_period_days"] == 15.945421
    assert values("io")["mean_radius_km"] == 1821.49
    assert "mean_radius_km" not in values("phobos")  # "13.1 x11.1 x9.3": not round


def test_a_number_inside_a_label_is_not_the_value():
    assert "density_g_cm3" not in values("pluto")  # "Density (R = 1195 km) = 1.86 g/cm^3"
    assert values("pluto")["mean_radius_km"] == 1188.3


def test_uncertainty_and_unit_are_kept():
    radius = facts("jupiter")["mean_radius_km"]
    assert radius["uncertainty"] == 6
    assert radius["unit"] == "km"
    assert radius["level"] == "measured data"
    assert radius["title"] == "Jupiter: mean radius"


def test_an_error_answer_is_an_error():
    with pytest.raises(JplError, match="no such object"):
        body_facts({"url": "u", "fetched_at": None, "data": {"error": "no such object"}}, "mars")


@pytest.mark.parametrize(
    ("value", "expected"),
    [("69911+-6", (69911.0, 6.0, "")), ("1.3262 +- .0003", (1.3262, 0.0003, "")), ("~1988410", None), ("1/298.257", None), ("1.4 x 10^21 kg", None)],
)
def test_read_number(value, expected):
    assert read_number(value) == expected


def test_read_rotation_hours():
    assert read_rotation_hours("Sidereal rot. period", "24.622962 hr") == 24.622962
    assert read_rotation_hours("Sidereal rot. period", "a long time") is None


def test_every_body_has_a_horizons_id():
    assert BODIES["earth"] == "399"
    assert len(BODIES) == len(set(BODIES.values()))
