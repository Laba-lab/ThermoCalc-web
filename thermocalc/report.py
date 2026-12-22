"""Text report and CSV rows for a solve_process() result."""

from datetime import datetime

from .meta import (
    APP_AUTHOR,
    APP_COPYRIGHT,
    APP_CREDITS,
    APP_NAME,
    APP_SUBTITLE,
    APP_VERSION,
)


def build_csv_rows(result):
    """
    Convert a solve_process() result into CSV rows.

    Each row: (section, quantity, unit, value).
    The first rows identify the program, the author and the export time.
    Pressure is exported in bar and volume in cm3 to match the GUI.
    """

    p1 = result["properties_1"]
    p2 = result["properties_2"]

    rows = [
        ("Program", "Name", "", f"{APP_NAME} - {APP_SUBTITLE}"),
        ("Program", "Version", "", APP_VERSION),
        ("Program", "Author", "", APP_AUTHOR),
        ("Program", "Copyright", "", APP_COPYRIGHT),
        ("Program", "Credits", "", APP_CREDITS),
        (
            "Program",
            "Exported",
            "",
            f"{datetime.now():%Y-%m-%d %H:%M:%S}",
        ),
        ("General", "Gas ID", "", result["gas_id"]),
        ("General", "Process", "", result["process"]),
        ("General", "Reversibility", "", result["reversibility"]),
        ("General", "Polytropic exponent n", "-", result["n"]),
        ("General", "Mass m", "kg", result["m"]),
    ]

    for number, props, V in [
        (1, p1, result["V1"]),
        (2, p2, result["V2"]),
    ]:
        section = f"State {number}"

        rows.extend([
            (section, "Pressure", "bar", props["p"] / 100.0),
            (section, "Temperature", "K", props["T"]),
            (section, "Volume", "cm3", V * 1.0e6),
            (section, "Density", "kg/m3", props["rho"]),
            (section, "Specific volume", "m3/kg", props["v"]),
            (section, "Gas constant R", "kJ/(kg K)", props["R"]),
            (section, "Molar mass M", "kg/kmol", props["mw"]),
            (section, "cp", "kJ/(kg K)", props["cp"]),
            (section, "cv", "kJ/(kg K)", props["cv"]),
            (section, "Gamma", "-", props["gamma"]),
            (section, "Enthalpy h", "kJ/kg", props["h"]),
            (section, "Internal energy u", "kJ/kg", props["u"]),
            (section, "Entropy s", "kJ/(kg K)", props["s"]),
        ])

    rows.extend([
        ("Energy", "Work W", "kJ", result["W"]),
        ("Energy", "Heat Q", "kJ", result["Q"]),
        ("Energy", "Internal energy change dU", "kJ", result["delta_u"]),
        ("Energy", "Enthalpy change dH", "kJ", result["delta_h"]),
        ("Energy", "Entropy change ds", "kJ/(kg K)", result["delta_s"]),
    ])

    return rows


def format_report(result):
    """Return the text report of a solve_process() result."""

    properties_1 = result["properties_1"]
    properties_2 = result["properties_2"]

    lines = [
        f"Gas ID: {result['gas_id']}",
        f"Process: {result['process']}",
        f"Reversibility: {result['reversibility']}",
        "",
        "State 1:",
        f"  p1 = {result['p1'] / 100.0:.6g} bar",
        f"  T1 = {result['T1']:.6g} K",
        f"  V1 = {result['V1'] * 1.0e6:.6g} cm3",
        f"  m  = {result['m']:.6g} kg",
        f"  rho1 = {properties_1['rho']:.6g} kg/m3",
        f"  v1 = {properties_1['v']:.6g} m3/kg",
        f"  R1 = {properties_1['R']:.6g} kJ/(kg K)",
        f"  M1 = {properties_1['mw']:.6g} kg/kmol",
        f"  cp1 = {properties_1['cp']:.6g} kJ/(kg K)",
        f"  cv1 = {properties_1['cv']:.6g} kJ/(kg K)",
        f"  gamma1 = {properties_1['gamma']:.6g}",
        f"  h1 = {properties_1['h']:.6g} kJ/kg",
        f"  u1 = {properties_1['u']:.6g} kJ/kg",
        f"  s1 = {properties_1['s']:.6g} kJ/(kg K)",
        "",
        "State 2:",
        f"  p2 = {result['p2'] / 100.0:.6g} bar",
        f"  T2 = {result['T2']:.6g} K",
        f"  V2 = {result['V2'] * 1.0e6:.6g} cm3",
        f"  m  = {result['m']:.6g} kg",
        f"  rho2 = {properties_2['rho']:.6g} kg/m3",
        f"  v2 = {properties_2['v']:.6g} m3/kg",
        f"  R2 = {properties_2['R']:.6g} kJ/(kg K)",
        f"  M2 = {properties_2['mw']:.6g} kg/kmol",
        f"  cp2 = {properties_2['cp']:.6g} kJ/(kg K)",
        f"  cv2 = {properties_2['cv']:.6g} kJ/(kg K)",
        f"  gamma2 = {properties_2['gamma']:.6g}",
        f"  h2 = {properties_2['h']:.6g} kJ/kg",
        f"  u2 = {properties_2['u']:.6g} kJ/kg",
        f"  s2 = {properties_2['s']:.6g} kJ/(kg K)",
        "",
        "Process properties:",
        f"  n = {result['n']:.6g}",
        f"  gamma at state 1 = {result['gamma_1']:.6g}",
        f"  gamma at state 2 = {result['gamma_2']:.6g}",
        "",
        "Energy results:",
        f"  W  = {result['W']:.6g} kJ",
        f"  Q  = {result['Q']:.6g} kJ",
        f"  dU = {result['delta_u']:.6g} kJ",
        f"  dH = {result['delta_h']:.6g} kJ",
        f"  ds = {result['delta_s']:.6g} kJ/(kg K)",
    ]

    if result["process"] == "Adiabatic":
        lines.extend([
            "",
            "Adiabatic process:",
            "  Q = 0",
        ])

        if result["reversibility"] == "Reversible":
            lines.extend([
                "  Reversible adiabatic process is isentropic.",
                "  Entropy generation = 0.",
                "  T-s diagram is a vertical line.",
            ])
        else:
            lines.extend([
                "  Non-reversible adiabatic process.",
                "  Entropy is generated inside the system.",
                "  T-s diagram is not vertical.",
            ])

    return "\n".join(lines)
