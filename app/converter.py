"""Pure conversion logic. It has no web code, so it is easy to test."""

import math

# Each unit is stored as how many "base units" it equals
# (metres for length, kilograms for mass).
LINEAR_UNITS = {
    "length": {
        "m": 1.0,
        "km": 1000.0,
        "cm": 0.01,
        "mm": 0.001,
        "mi": 1609.344,
        "ft": 0.3048,
        "in": 0.0254,
    },
    "mass": {
        "kg": 1.0,
        "g": 0.001,
        "lb": 0.45359237,
        "oz": 0.028349523125,
    },
}

# Temperature is not a simple multiplication, so it is handled separately.
TEMPERATURE_UNITS = ("c", "f", "k")


class ConversionError(ValueError):
    """Raised when the user asks for something we cannot convert."""


def list_units() -> dict:
    """Return every supported category and its units."""
    units = {category: sorted(table) for category, table in LINEAR_UNITS.items()}
    units["temperature"] = list(TEMPERATURE_UNITS)
    return units


def _to_kelvin(value: float, unit: str) -> float:
    if unit == "c":
        return value + 273.15
    if unit == "f":
        return (value - 32) * 5 / 9 + 273.15
    return value  # already kelvin


def _from_kelvin(kelvin: float, unit: str) -> float:
    if unit == "c":
        return kelvin - 273.15
    if unit == "f":
        return (kelvin - 273.15) * 9 / 5 + 32
    return kelvin


def convert(category: str, value: float, from_unit: str, to_unit: str) -> float:
    """Convert value from one unit to another, or raise ConversionError."""
    category = category.lower()
    from_unit = from_unit.lower()
    to_unit = to_unit.lower()

    if not math.isfinite(value):
        raise ConversionError("value must be a finite number")

    if category == "temperature":
        for unit in (from_unit, to_unit):
            if unit not in TEMPERATURE_UNITS:
                raise ConversionError(f"unknown temperature unit '{unit}'")
        kelvin = _to_kelvin(value, from_unit)
        if kelvin < 0:
            raise ConversionError("temperature is below absolute zero")
        result = _from_kelvin(kelvin, to_unit)
    else:
        table = LINEAR_UNITS.get(category)
        if table is None:
            raise ConversionError(f"unknown category '{category}'")
        for unit in (from_unit, to_unit):
            if unit not in table:
                raise ConversionError(f"unknown {category} unit '{unit}'")
        result = value * table[from_unit] / table[to_unit]

    if not math.isfinite(result):
        raise ConversionError("result is too large to represent")
    return result