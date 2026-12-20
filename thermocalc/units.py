"""Unit conversion. Internal units: kPa, m3, K, kg, kJ, kW."""

TO_BASE = {
    "pressure": {  # to kPa
        "Pa": 0.001, "kPa": 1.0, "MPa": 1000.0, "bar": 100.0,
        "atm": 101.325, "psi": 6.894757293168, "mmHg": 0.133322387415,
        "kgf/cm2": 98.0665,
    },
    "volume": {  # to m3
        "m3": 1.0, "L": 1.0e-3, "cm3": 1.0e-6, "mm3": 1.0e-9,
        "ft3": 0.028316846592, "in3": 1.6387064e-5, "gal (US)": 0.003785411784,
    },
    "energy": {  # to kJ
        "J": 1.0e-3, "kJ": 1.0, "MJ": 1000.0, "kWh": 3600.0,
        "kcal": 4.184, "BTU": 1.05505585262, "ft lbf": 0.0013558179483314,
    },
    "mass": {  # to kg
        "g": 1.0e-3, "kg": 1.0, "t": 1000.0, "lb": 0.45359237,
    },
    "power": {  # to kW
        "W": 1.0e-3, "kW": 1.0, "MW": 1000.0,
        "hp (mech.)": 0.74569987158227, "PS (metric)": 0.73549875,
    },
}

TEMPERATURE_UNITS = ["K", "C", "F", "R"]


def _to_kelvin(value, unit):
    if unit == "K":
        return value
    if unit == "C":
        return value + 273.15
    if unit == "F":
        return (value - 32.0) * 5.0 / 9.0 + 273.15
    if unit == "R":
        return value * 5.0 / 9.0
    raise ValueError(f"Unknown temperature unit: {unit}")


def _from_kelvin(value, unit):
    if unit == "K":
        return value
    if unit == "C":
        return value - 273.15
    if unit == "F":
        return (value - 273.15) * 9.0 / 5.0 + 32.0
    if unit == "R":
        return value * 9.0 / 5.0
    raise ValueError(f"Unknown temperature unit: {unit}")


def units_for(quantity):
    """Return the list of unit names available for a quantity."""
    if quantity == "temperature":
        return list(TEMPERATURE_UNITS)
    return list(TO_BASE[quantity])


def convert(value, from_unit, to_unit, quantity):
    """Convert value between two units of the same quantity."""
    if quantity == "temperature":
        return _from_kelvin(_to_kelvin(value, from_unit), to_unit)
    try:
        table = TO_BASE[quantity]
        return value * table[from_unit] / table[to_unit]
    except KeyError as error:
        raise ValueError(f"Unknown unit or quantity: {error}") from None


# Shortcuts used by the process calculator (GUI units -> internal units)
def bar_to_kpa(value):
    return None if value is None else value * 100.0


def cm3_to_m3(value):
    return None if value is None else value * 1.0e-6
