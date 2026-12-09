"""Reads planet, moon and Sun data from JPL Horizons answers.

Horizons sends its physical data as a block of text in two columns, e.g.
    Vol. Mean Radius (km) = 69911+-6          Flattening            = 0.06487
and each body labels things a little differently. Reading every line would
produce wrong facts (Earth's "Flattening = 1/298", the Sun's "~1988410"), so
this reads only the quantities listed in QUANTITIES, each with a label pattern
and a unit check. Anything approximate (~) or not a plain number is skipped.
"""

import re

from mcp_servers.jpl.api import JplError
from mcp_servers.jpl.parse import LEVEL

# Horizons' ID for each body this server offers
BODIES = {
    "sun": "10",
    "mercury": "199",
    "venus": "299",
    "earth": "399",
    "moon": "301",
    "mars": "499",
    "phobos": "401",
    "deimos": "402",
    "jupiter": "599",
    "io": "501",
    "europa": "502",
    "ganymede": "503",
    "callisto": "504",
    "saturn": "699",
    "enceladus": "602",
    "titan": "606",
    "uranus": "799",
    "neptune": "899",
    "triton": "801",
    "pluto": "999",
    "charon": "901",
}

# key, unit, title, label pattern, unit pattern (searched in the label with the text
# after the number, and in that text alone)
QUANTITIES = [
    ("mean_radius_km", "km", "mean radius", r"^(vol\.? )?mean radius", r"\bkm\b"),
    ("equatorial_radius_km", "km", "radius at the equator", r"^equ(at)?(\.|orial)?\s*radius", r"\bkm\b"),
    ("mass_kg", "kg", "mass", r"^mass[\s,]*(x\s*)?10\^\d+", r"\bkg\b"),
    ("density_g_cm3", "g/cm^3", "mean density", r"^(mean )?density", r"g(/cm\^3| cm\^-3)"),
    ("geometric_albedo", None, "geometric albedo (how much light it reflects, 0 to 1)", r"^geometric albedo", r""),
    ("surface_gravity_m_s2", "m/s^2", "gravity at the surface (at the equator where given)", r"^(equ\. grav|g_e,|surface accel|surface gravity)", r"m/s\^2"),
    ("escape_speed_km_s", "km/s", "escape speed", r"^escape (speed|vel)", r"km/s"),
    ("orbit_period_days", "d", "time for one orbit (its year), in days", r"^((mean )?sidereal orb(it)?\.? per|orbit(al)? period)", r"(^|, )d(ays)?\b"),
    ("orbit_period_years", "y", "time for one orbit (its year), in Earth years", r"^(mean )?sidereal orb(it)?\.? per", r"(^|, )yr?\b"),
    ("mean_temperature_k", "K", "mean surface temperature", r"^(mean temperature|mean surface temp)", r"\bK\b"),
    ("effective_temperature_k", "K", "effective surface temperature", r"^effective temp", r"\bK\b"),
    ("obliquity_deg", "deg", "axial tilt", r"^obliquity to orbit", r"\bdeg\b"),
    ("orbital_speed_km_s", "km/s", "mean orbital speed", r"^(mean orbit (speed|vel)|orbit(al)? speed)", r"km/s"),
    ("semi_major_axis_km", "km", "mean distance from the body it orbits (semi-major axis)", r"^semi-major axis", r"\bkm\b"),
]

# Rotation is written in several ways: "9h 55m 29.711 s", "24.622962 hr", "25.38 d"
ROTATION_LABEL = r"^(sid(ereal|\.)? rot\. per|mean sidereal day|adopted sid\. rot\. per)"

PAIR = re.compile(r"([A-Za-z_][^=]*?)\s*=\s*(.*?)(?=\s{2,}[A-Za-z_][^=]*?=|$)")
NUMBER = re.compile(r"^([+-]?\d+(?:\.\d+)?)(?:\s*\+-\s*(\.?\d[\d.]*))?(.*)$")
HOURS_MINUTES_SECONDS = re.compile(r"^(\d+)h\s+(\d+)m\s+([\d.]+)\s*s")


def body_facts(record: dict, body: str) -> dict:
    """Facts about one body from a Horizons answer."""
    data = record["data"]
    if "error" in data:
        raise JplError(f"JPL Horizons: {data['error']}")
    text = data.get("result", "")

    facts = {}
    for label, value in pairs(text):
        for key, unit, title, label_pattern, unit_pattern in QUANTITIES:
            if key in facts or not re.search(label_pattern, label, re.IGNORECASE):
                continue
            reading = read_number(value)
            if reading is None:
                continue
            number, uncertainty, rest = reading
            if not re.search(unit_pattern, f"{label} {rest}".strip()) and not re.search(unit_pattern, rest):
                continue
            power = re.search(r"10\^(\d+)", label)
            if key == "mass_kg" and power:
                # Written as text first, so 6.4171 x 10^23 becomes exactly 6.4171e23
                number = float(f"{number!r}e{power.group(1)}")
                uncertainty = float(f"{uncertainty!r}e{power.group(1)}") if uncertainty is not None else None
            # "Semi-major axis, a (km) = 1221.87 (10^3)" is in thousands of km
            thousands = re.match(r"^\(10\^3\)", rest)
            if thousands:
                number = float(f"{number!r}e3")
                uncertainty = float(f"{uncertainty!r}e3") if uncertainty is not None else None
            elif "10^" in rest:
                continue  # a multiplier this doesn't know: skipped rather than read wrong
            facts[key] = make_fact(record, body, key, number, unit, title, uncertainty)

        if "rotation_period_hours" not in facts and re.search(ROTATION_LABEL, label, re.IGNORECASE):
            hours = read_rotation_hours(label, value)
            if hours is not None:
                facts["rotation_period_hours"] = make_fact(
                    record, body, "rotation_period_hours", hours, "h", "time for one turn on its axis (sidereal), in hours", None
                )

    return {
        "name": body.capitalize(),
        "source": record["url"],
        "fetched_at": record["fetched_at"],
        "facts": list(facts.values()),
    }


def pairs(text: str):
    """Every "label = value" pair in the text, two per line at most."""
    for line in text.splitlines():
        # "87.969257  d    Escape vel." -> keep the unit with its number, not with the next label
        line = re.sub(r"(\d)\s+(d|y)\s{2,}", r"\1 \2   ", line.strip())
        for match in PAIR.finditer(line):
            label, value = match.group(1).strip(), match.group(2).strip()
            # Pluto's "Density (R = 1195 km) = 1.86" would be read as a density of 1195
            if label.count("(") == label.count(")"):
                yield label, value


def read_number(value: str):
    """(number, uncertainty, rest of the text), or None if the value isn't a plain number."""
    if value.startswith("~"):
        return None
    match = NUMBER.match(value)
    if not match:
        return None
    rest = match.group(3).strip()
    # "1/298.25" is a fraction and "1.4 x 10^21" a multiplier: not read
    if rest.startswith(("/", "x")):
        return None
    uncertainty = float(match.group(2)) if match.group(2) else None
    return float(match.group(1)), uncertainty, rest


def read_rotation_hours(label: str, value: str) -> float | None:
    hms = HOURS_MINUTES_SECONDS.match(value)
    if hms:
        hours, minutes, seconds = (float(part) for part in hms.groups())
        return hours + minutes / 60 + seconds / 3600
    reading = read_number(value)
    if reading is None:
        return None
    number, _, rest = reading
    if re.search(r"\bhrs?\b", f"{label} {rest}"):
        return number
    if re.match(r"^d\b", rest):
        return number * 24
    return None


def make_fact(record, body, key, value, unit, title, uncertainty) -> dict:
    return {
        "key": f"{body}_{key}",
        "value": value,
        "unit": unit,
        "title": f"{body.capitalize()}: {title}",
        "uncertainty": uncertainty,
        "reference": None,
        "source": record["url"],
        "level": LEVEL,
    }
