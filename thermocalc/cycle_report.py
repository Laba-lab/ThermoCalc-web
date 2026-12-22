"""Text report and CSV rows for a cycle result."""

from datetime import datetime

from .cycles import PROCESS_NAMES
from .meta import (
    APP_AUTHOR,
    APP_COPYRIGHT,
    APP_CREDITS,
    CYCLE_APP_NAME as APP_NAME,
    CYCLE_APP_SUBTITLE as APP_SUBTITLE,
    CYCLE_APP_VERSION as APP_VERSION,
)


def format_cycle_report(result):
    """Text report for the results box and the full-size windows."""

    e = result["energy"]

    lines = [
        f"Gas ID: {result['gas_id']}",
        f"Cycle: {result['cycle_name']}",
        f"k = {result['k']:.5f}   R = {result['R']:.5f} kJ/(kg K)",
        f"m = {e['m']:.6g} kg",
        f"{result['ratio_label']} = {result['ratio']:.4f}",
        "",
        "State values:",
        f"{'Point':>5}{'p, bar':>11}{'V, cm3':>12}{'T, K':>10}"
        f"{'s, kJ/kgK':>12}",
    ]

    for point, state in result["states"].items():
        lines.append(
            f"{point:>5}{state['p'] / 100.0:>11.5g}"
            f"{state['V'] * 1.0e6:>12.5g}{state['T']:>10.5g}"
            f"{result['s'][point]:>12.5g}"
        )

    lines.append("  (s relative to point 1)")

    lines.extend([
        "",
        "Processes:",
        f"{'Proc.':<7}{'Type':<9}{'W, kJ':>9}{'Q, kJ':>9}"
        f"{'dU, kJ':>9}{'dS, kJ/K':>10}",
    ])

    for p in e["processes"]:
        lines.append(
            f"{str(p['start']) + '-' + str(p['end']):<7}"
            f"{PROCESS_NAMES[p['kind']][:8]:<9}"
            f"{p['W']:>9.4g}{p['Q']:>9.4g}{p['dU']:>9.4g}{p['dS']:>10.3g}"
        )

    lines.extend([
        "",
        "Cycle:",
        f"  Q_in  = {e['Q_in']:.6g} kJ",
        f"  Q_out = {e['Q_out']:.6g} kJ",
        f"  W_net = {e['W_net']:.6g} kJ",
    ])

    if e["has_regen"]:
        lines.extend([
            f"  (external heat, regenerator eff. = "
            f"{e['effectiveness'] * 100.0:.1f} %)",
            f"  Q_regen = {e['Q_regen']:.6g} kJ",
        ])

    if e["W_net"] >= 0:
        lines.append(f"  eta   = {e['eta'] * 100.0:.4f} %")
        lines.append(f"  MEP   = {e['mep'] / 100.0:.6g} bar")
    else:
        w = abs(e["W_net"])
        lines.append("  Counter-clockwise cycle (refrigerator / heat pump)")
        lines.append(f"  COP cooling = {e['Q_in'] / w:.4f}")
        lines.append(f"  COP heating = {abs(e['Q_out']) / w:.4f}")

    power = result.get("power")

    if power:
        lines.extend([
            "",
            "Flow and power:",
            f"  m_dot  = {power['mass_flow']:.6g} kg/s",
            f"  V_dot1 = {power['volume_flow']:.6g} m3/h (at point 1)",
            f"  Expansion power   = {power['P_exp']:.6g} kW",
            f"  Compression power = {abs(power['P_comp']):.6g} kW",
        ])

        if power["generated"]:
            lines.extend([
                f"  Power generated   = {power['P_net']:.6g} kW",
                f"  Heat input rate   = {power['Q_in']:.6g} kW",
                f"  Heat output rate  = {abs(power['Q_out']):.6g} kW",
            ])
        else:
            lines.extend([
                f"  Power used        = {abs(power['P_net']):.6g} kW",
                f"  Cooling capacity  = {power['Q_in']:.6g} kW",
                f"  Heating capacity  = {abs(power['Q_out']):.6g} kW",
            ])

    lines.extend([
        "",
        f"  Sum dS = {e['dS_sum']:.3g} kJ/K (should be 0)",
        "",
        "Constant cp and cv at 300 K are used.",
    ])

    return "\n".join(lines)


def build_cycle_csv_rows(result):
    """Rows (section, quantity, unit, value) for the CSV export."""

    e = result["energy"]

    rows = [
        ("Program", "Name", "", f"{APP_NAME} - {APP_SUBTITLE}"),
        ("Program", "Version", "", APP_VERSION),
        ("Program", "Author", "", APP_AUTHOR),
        ("Program", "Copyright", "", APP_COPYRIGHT),
        ("Program", "Credits", "", APP_CREDITS),
        ("Program", "Exported", "", f"{datetime.now():%Y-%m-%d %H:%M:%S}"),
        ("General", "Gas ID", "", result["gas_id"]),
        ("General", "Cycle", "", result["cycle_name"]),
        ("General", "k", "-", result["k"]),
        ("General", "R", "kJ/(kg K)", result["R"]),
        ("General", "Mass m", "kg", e["m"]),
        ("General", result["ratio_label"], "-", result["ratio"]),
    ]

    for point, state in result["states"].items():
        section = f"State {point}"
        rows.extend([
            (section, "Pressure", "bar", state["p"] / 100.0),
            (section, "Volume", "cm3", state["V"] * 1.0e6),
            (section, "Temperature", "K", state["T"]),
            (section, "Entropy rel. to state 1", "kJ/(kg K)",
             result["s"][point]),
        ])

    for p in e["processes"]:
        section = f"Process {p['start']}-{p['end']}"
        rows.extend([
            (section, "Type", "", PROCESS_NAMES[p["kind"]]),
            (section, "Work W", "kJ", p["W"]),
            (section, "Heat Q", "kJ", p["Q"]),
            (section, "dU", "kJ", p["dU"]),
            (section, "dH", "kJ", p["dH"]),
            (section, "dS", "kJ/K", p["dS"]),
        ])

    if e["has_regen"]:
        rows.extend([
            ("Regenerator", "Effectiveness", "%", e["effectiveness"] * 100.0),
            ("Regenerator", "Q_regen", "kJ", e["Q_regen"]),
        ])

    power = result.get("power")

    if power:
        label = "Power generated" if power["generated"] else "Power used"

        rows.extend([
            ("Flow", "Mass flow", "kg/s", power["mass_flow"]),
            ("Flow", "Volumetric flow at point 1", "m3/h",
             power["volume_flow"]),
            ("Flow", "Density at point 1", "kg/m3", power["rho1"]),
            ("Power", "Expansion power", "kW", power["P_exp"]),
            ("Power", "Compression power", "kW", abs(power["P_comp"])),
            ("Power", label, "kW", abs(power["P_net"])),
            ("Power", "Heat input rate", "kW", power["Q_in"]),
            ("Power", "Heat output rate", "kW", abs(power["Q_out"])),
        ])

    rows.extend([
        ("Cycle", "Q_in", "kJ", e["Q_in"]),
        ("Cycle", "Q_out", "kJ", e["Q_out"]),
        ("Cycle", "W_net", "kJ", e["W_net"]),
        ("Cycle", "Thermal efficiency", "-", e["eta"]),
        ("Cycle", "Mean effective pressure", "bar", e["mep"] / 100.0),
    ])

    return rows
