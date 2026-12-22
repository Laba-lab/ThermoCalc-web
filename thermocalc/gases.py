"""Gas properties. PYroMat is optional at import time so the logic can be tested without it."""

import contextlib
import io

import numpy as np

try:
    import pyromat as pm

    pm.config["unit_pressure"] = "kPa"
    pm.config["unit_energy"] = "kJ"
    pm.config["unit_temperature"] = "K"
    pm.config["unit_mass"] = "kg"
    pm.config["unit_volume"] = "m3"
except ImportError:  # tests with a stub gas still work
    pm = None


COMMON_GASES = [
    "ig.air",
    "ig.N2",
    "ig.O2",
    "ig.H2",
    "ig.He",
    "ig.CO2",
    "ig.CH4",
    "ig.C3H8",
    "ig.H2O",
]


COMMON_GAS_TABLE = [
    ("ig.air", "Air", "Air (mixture)"),
    ("ig.N2", "N2", "Nitrogen"),
    ("ig.O2", "O2", "Oxygen"),
    ("ig.H2", "H2", "Hydrogen"),
    ("ig.He", "He", "Helium"),
    ("ig.Ar", "Ar", "Argon"),
    ("ig.Ne", "Ne", "Neon"),
    ("ig.CO2", "CO2", "Carbon dioxide"),
    ("ig.CO", "CO", "Carbon monoxide"),
    ("ig.CH4", "CH4", "Methane"),
    ("ig.C2H6", "C2H6", "Ethane"),
    ("ig.C3H8", "C3H8", "Propane"),
    ("ig.H2O", "H2O", "Water vapor"),
    ("ig.NH3", "NH3", "Ammonia"),
    ("ig.N2O", "N2O", "Nitrous oxide"),
    ("ig.H2S", "H2S", "Hydrogen sulfide"),
]


def get_gas_object(gas_id):
    """Load any gas available in PYroMat using its gas ID."""

    try:
        gas = pm.get(gas_id)
    except Exception as error:
        raise ValueError(
            f"Cannot load PYroMat gas '{gas_id}'.\n"
            f"Check the gas ID and PYroMat installation.\n\n{error}"
        )

    return gas


def call_pyromat_property(gas, method_name, **kwargs):
    """Call a PYroMat property method and return a float."""

    if not hasattr(gas, method_name):
        raise AttributeError(
            f"The selected PYroMat gas object has no method "
            f"'{method_name}'."
        )

    method = getattr(gas, method_name)

    result = method(**kwargs)

    return float(np.atleast_1d(result)[0])


def get_density(gas, temperature, pressure):
    """Get density using rho() or d(), depending on the PYroMat model."""

    if hasattr(gas, "rho"):
        return call_pyromat_property(
            gas,
            "rho",
            T=temperature,
            p=pressure,
        )

    elif hasattr(gas, "d"):
        return call_pyromat_property(
            gas,
            "d",
            T=temperature,
            p=pressure,
        )

    else:
        raise AttributeError(
            "The selected PYroMat gas object does not provide a "
            "supported density method."
        )


def get_state_properties(gas, temperature, pressure):
    """
    Calculate gas properties at one thermodynamic state.

    Inputs:
        gas        : PYroMat gas object
        temperature: K
        pressure   : kPa
    """

    if temperature is None or pressure is None:
        raise ValueError(
            "Temperature and pressure are required to calculate "
            "gas properties."
        )

    temperature = float(temperature)
    pressure = float(pressure)

    if temperature <= 0:
        raise ValueError("Temperature must be greater than zero.")

    if pressure <= 0:
        raise ValueError("Pressure must be greater than zero.")

    density = get_density(gas, temperature, pressure)

    specific_volume = 1.0 / density

    R = call_pyromat_property(gas, "R")
    mw = call_pyromat_property(gas, "mw")

    cp = call_pyromat_property(
        gas,
        "cp",
        T=temperature,
    )

    cv = call_pyromat_property(
        gas,
        "cv",
        T=temperature,
    )

    gamma = cp / cv

    enthalpy = call_pyromat_property(
        gas,
        "h",
        T=temperature,
    )

    if hasattr(gas, "e"):
        internal_energy = call_pyromat_property(
            gas,
            "e",
            T=temperature,
        )

    elif hasattr(gas, "u"):
        internal_energy = call_pyromat_property(
            gas,
            "u",
            T=temperature,
        )

    else:
        internal_energy = enthalpy - R * temperature

    entropy = call_pyromat_property(
        gas,
        "s",
        T=temperature,
        p=pressure,
    )

    return {
        "T": temperature,
        "p": pressure,
        "rho": density,
        "v": specific_volume,
        "R": R,
        "mw": mw,
        "cp": cp,
        "cv": cv,
        "gamma": gamma,
        "h": enthalpy,
        "u": internal_energy,
        "s": entropy,
    }


_gas_table_cache = None


def load_pyromat_gas_table():
    """
    Read every ideal-gas species from PYroMat.

    pm.info() prints a table to stdout, so the output is captured and
    parsed. Returns rows: (id, class, molar mass, CAS, name).
    The result is cached because the table is large.
    """

    global _gas_table_cache

    if _gas_table_cache is not None:
        return _gas_table_cache

    buffer = io.StringIO()

    with contextlib.redirect_stdout(buffer):
        pm.info()

    rows = []

    for line in buffer.getvalue().splitlines():
        parts = [part.strip() for part in line.split(" : ")]

        # Only ideal-gas species lines start with "ig."
        if len(parts) < 3 or not parts[0].startswith("ig."):
            continue

        if len(parts) >= 5:
            # Newer format: ID : class : MW : CAS : name
            rows.append(
                (parts[0], parts[1], parts[2], parts[3], parts[4])
            )
        else:
            # Older format: ID : class : name : properties
            rows.append(
                (parts[0], parts[1], "", "", parts[2].lstrip(": "))
            )

    _gas_table_cache = rows

    return rows


def get_reference_properties(gas, temperature=300.0):
    """R, M, cp, cv and gamma of a gas at one temperature."""

    R = call_pyromat_property(gas, "R")
    mw = call_pyromat_property(gas, "mw")
    cp = call_pyromat_property(gas, "cp", T=temperature)
    cv = call_pyromat_property(gas, "cv", T=temperature)

    return {"R": R, "mw": mw, "cp": cp, "cv": cv, "gamma": cp / cv}
