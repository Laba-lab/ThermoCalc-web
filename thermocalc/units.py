"""Unit converter data from ThermoCycleCalc v1.6, plus GUI-unit shortcuts."""


UNIT_CATEGORIES = {
    "Pressure": {
        "Pa": 1.0, "kPa": 1.0e3, "MPa": 1.0e6, "bar": 1.0e5,
        "mbar": 100.0, "atm": 101325.0, "at (kgf/cm2)": 98066.5,
        "psi": 6894.757293168, "mmHg": 133.322387415,
    },
    "Temperature": None,
    "Volume": {
        "m3": 1.0, "L": 1.0e-3, "cm3": 1.0e-6, "mm3": 1.0e-9,
        "ft3": 0.028316846592, "in3": 1.6387064e-5,
        "gal (US)": 3.785411784e-3,
    },
    "Mass": {
        "kg": 1.0, "g": 1.0e-3, "t": 1000.0,
        "lb": 0.45359237, "oz": 0.028349523125,
    },
    "Mass flow": {
        "kg/s": 1.0, "kg/min": 1 / 60, "kg/h": 1 / 3600, "g/s": 1.0e-3,
        "t/h": 1000 / 3600, "lb/s": 0.45359237,
        "lb/h": 0.45359237 / 3600,
    },
    "Volumetric flow": {
        "m3/s": 1.0, "m3/min": 1 / 60, "m3/h": 1 / 3600, "L/s": 1.0e-3,
        "L/min": 1.0e-3 / 60, "cm3/s": 1.0e-6,
        "ft3/min (cfm)": 0.028316846592 / 60,
        "gal/min (US)": 3.785411784e-3 / 60,
    },
    "Energy": {
        "J": 1.0, "kJ": 1.0e3, "MJ": 1.0e6, "Wh": 3600.0,
        "kWh": 3.6e6, "cal": 4.184, "kcal": 4184.0, "BTU": 1055.05585262,
    },
    "Power": {
        "W": 1.0, "kW": 1.0e3, "MW": 1.0e6,
        "hp (mech.)": 745.69987158227, "PS (metric hp)": 735.49875,
        "kcal/h": 4184.0 / 3600, "BTU/h": 1055.05585262 / 3600,
    },
    "Specific energy": {
        "J/kg": 1.0, "kJ/kg": 1.0e3, "MJ/kg": 1.0e6,
        "kcal/kg": 4184.0, "BTU/lb": 2326.0,
    },
    "Specific heat / entropy": {
        "J/(kg K)": 1.0, "kJ/(kg K)": 1.0e3, "kcal/(kg K)": 4184.0,
        "BTU/(lb R)": 4186.8,
    },
    "Density": {
        "kg/m3": 1.0, "g/L": 1.0, "g/cm3": 1000.0, "lb/ft3": 16.01846337396,
    },
}

TEMPERATURE_UNITS = {
    "K": (lambda x: x, lambda k: k),
    "\u00b0C": (lambda x: x + 273.15, lambda k: k - 273.15),
    "\u00b0F": (lambda x: (x - 32.0) * 5.0 / 9.0 + 273.15,
                lambda k: (k - 273.15) * 9.0 / 5.0 + 32.0),
    "\u00b0R": (lambda x: x * 5.0 / 9.0, lambda k: k * 9.0 / 5.0),
}

PROGRAM_UNITS = {
    "Pressure": "bar",
    "Temperature": "K",
    "Volume": "cm3",
    "Mass": "kg",
    "Mass flow": "kg/s",
    "Volumetric flow": "m3/h",
    "Energy": "kJ",
    "Power": "kW",
    "Specific energy": "kJ/kg",
    "Specific heat / entropy": "kJ/(kg K)",
    "Density": "kg/m3",
}


def unit_names(category):
    """Names of the units of one category."""

    if category == "Temperature":
        return list(TEMPERATURE_UNITS)

    return list(UNIT_CATEGORIES[category])


def convert_units(category, value, from_unit, to_unit):
    """Convert a value between two units of the same category."""

    if category == "Temperature":
        kelvin = TEMPERATURE_UNITS[from_unit][0](value)
        return TEMPERATURE_UNITS[to_unit][1](kelvin)

    units = UNIT_CATEGORIES[category]

    return value * units[from_unit] / units[to_unit]


# Shortcuts used by the calculators (GUI units -> internal units)
def bar_to_kpa(value):
    return None if value is None else value * 100.0


def cm3_to_m3(value):
    return None if value is None else value * 1.0e-6
