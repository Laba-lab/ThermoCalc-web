"""
Rankine cycle calculator for water and steam (CoolProp, IAPWS-95).

No GUI code: shared by the Streamlit page. Same solver as the desktop
program ThermoRankineCalc. Units: kPa, K, kJ/kg.
"""

import csv
import sys
from datetime import datetime


import numpy as np
import CoolProp
from CoolProp.CoolProp import PropsSI

from matplotlib.figure import Figure


# ---------------------------------------------------------------------------
# Application identity and credits
# ---------------------------------------------------------------------------

APP_NAME = "ThermoRankine"
APP_SUBTITLE = "Rankine cycle calculator for water and steam"
APP_VERSION = "1.2"
APP_AUTHOR = "Josip Labetic"
APP_YEAR = "2026"
APP_CREDITS = "Developed with the assistance of Perplexity AI"
APP_COPYRIGHT = f"\u00a9 {APP_YEAR} {APP_AUTHOR}"

DIAGRAM_SIGNATURE = (
    f"{APP_NAME} v{APP_VERSION}  |  {APP_COPYRIGHT}  |  {APP_CREDITS}"
)

FLUID = "Water"

T_TRIPLE = 273.16      # K
T_CRITICAL = 647.096   # K
P_CRITICAL = 22064.0   # kPa

CYCLE_NAMES = ["Simple Rankine", "Rankine with reheat"]

CYCLE_INFO = {
    "Simple Rankine": "1-2 pump, 2-3 boiler, 3-4 turbine, 4-1 condenser",
    "Rankine with reheat": (
        "1-2 pump, 2-3 boiler, 3-4 HP turbine, 4-5 reheater, "
        "5-6 LP turbine, 6-1 condenser"
    ),
}


def set_macos_app_name(name):
    """Replace "Python" in the macOS menu bar with the program name."""

    if sys.platform != "darwin":
        return

    try:
        from Foundation import NSBundle

        bundle = NSBundle.mainBundle()

        if bundle:
            info = (
                bundle.localizedInfoDictionary()
                or bundle.infoDictionary()
            )

            if info and info["CFBundleName"] == "Python":
                info["CFBundleName"] = name

    except Exception:
        pass


# ---------------------------------------------------------------------------
# Help texts
# ---------------------------------------------------------------------------

HELP_TEXT = """HOW TO USE THE PROGRAM

1. Select the cycle and press "Load cycle".
   Simple Rankine, or Rankine with one reheat stage.

2. Enter the known values (bar, degrees C, %):
   - Boiler pressure.
   - Turbine inlet temperature. Leave it empty for saturated vapor.
   - Condenser: enter EITHER the pressure OR the saturation temperature.
   - Turbine and pump isentropic efficiencies. Empty = 100 % (ideal).
   - Reheat pressure and temperature (reheat cycle only).
   - Mass flow (optional): gives power in kW.

3. Press "Calculate state values".

4. Open the T-s, h-s (Mollier) or p-V diagram. The p-V diagram uses
   logarithmic axes, because the specific volume of water and steam
   differs by a factor of thousands. Save a diagram as an image from
   its window.
   Export the numerical results with File > Export results to CSV.

STATES
   1  saturated liquid leaving the condenser
   2  pump outlet (compressed liquid)
   3  turbine inlet
   4  turbine outlet (reheat cycle: HP turbine outlet)
   5  reheater outlet (reheat cycle only)
   6  LP turbine outlet (reheat cycle only)

NOTES
 - The boiler pressure must be below the critical pressure (220.64 bar).
 - A low exit quality (x < 0.85) produces a warning.
 - Absolute values of h and s depend on the reference state of the
   property library. Only differences matter for the cycle results.
"""

EQUATIONS_TEXT = """EQUATIONS

Pump work         w_p = v1 (p_boiler - p_condenser) / eta_pump
Turbine work      w_t = eta_turbine (h_in - h_out,isentropic)
Net work          w_net = w_t - w_p
Heat input        q_in = (h3 - h2) [+ (h5 - h4) with reheat]
Heat rejected     q_out = h_exit - h1
Efficiency        eta = w_net / q_in
Back-work ratio   bwr = w_p / w_t
Steam rate        3600 / w_net  (kg/kWh)
Power             P = mass flow x w_net
"""


# ---------------------------------------------------------------------------
# Water and steam properties (CoolProp)
# ---------------------------------------------------------------------------

def _f(value):
    return float(np.atleast_1d(value)[0])


class Water:
    """
    Water and steam properties from CoolProp.

    CoolProp works in SI units (Pa, J/kg). This class converts to the
    units of the program: kPa, K, kJ/kg, kJ/(kg K), m3/kg.
    """

    def Tsat(self, p):
        return PropsSI("T", "P", p * 1.0e3, "Q", 0, FLUID)

    def psat(self, T):
        return PropsSI("P", "T", T, "Q", 0, FLUID) / 1.0e3

    def h_pT(self, p, T):
        return PropsSI("H", "T", T, "P", p * 1.0e3, FLUID) / 1.0e3

    def s_pT(self, p, T):
        return PropsSI("S", "T", T, "P", p * 1.0e3, FLUID) / 1.0e3

    def v_pT(self, p, T):
        return 1.0 / PropsSI("D", "T", T, "P", p * 1.0e3, FLUID)

    def sat(self, p):
        """Saturated liquid and vapor data at pressure p (kPa)."""

        pa = p * 1.0e3

        def prop(name, x):
            return PropsSI(name, "P", pa, "Q", x, FLUID)

        return {
            "T": prop("T", 0),
            "hf": prop("H", 0) / 1.0e3,
            "hg": prop("H", 1) / 1.0e3,
            "sf": prop("S", 0) / 1.0e3,
            "sg": prop("S", 1) / 1.0e3,
            "vf": 1.0 / prop("D", 0),
            "vg": 1.0 / prop("D", 1),
        }

    def s_Tx(self, T, x):
        return PropsSI("S", "T", T, "Q", x, FLUID) / 1.0e3

    def h_Tx(self, T, x):
        return PropsSI("H", "T", T, "Q", x, FLUID) / 1.0e3

    def v_Tx(self, T, x):
        return 1.0 / PropsSI("D", "T", T, "Q", x, FLUID)

    def dome(self, n=60):
        """
        Saturation dome for the T-s, h-s and p-V diagrams.

        Returns arrays: T, s_liquid, s_vapor, h_liquid, h_vapor,
        p_saturation (kPa), v_liquid, v_vapor.
        """

        T = np.linspace(T_TRIPLE + 1.0, T_CRITICAL - 1.0, n)
        sf = np.array([self.s_Tx(t, 0) for t in T])
        sg = np.array([self.s_Tx(t, 1) for t in T])
        hf = np.array([self.h_Tx(t, 0) for t in T])
        hg = np.array([self.h_Tx(t, 1) for t in T])
        ps = np.array([self.psat(t) for t in T])
        vf = np.array([self.v_Tx(t, 0) for t in T])
        vg = np.array([self.v_Tx(t, 1) for t in T])
        return T, sf, sg, hf, hg, ps, vf, vg


def parse_optional_float(value):
    """Convert an Entry text value to float, or return None if empty."""

    value = value.strip().replace(",", ".")

    if value == "":
        return None

    try:
        return float(value)
    except ValueError:
        raise ValueError(f"Invalid numeric value: '{value}'")


# ---------------------------------------------------------------------------
# Rankine cycle solver
# ---------------------------------------------------------------------------

LOW_QUALITY_LIMIT = 0.85


def _state(steam, p, T, h, s, x):
    if x is not None:
        sat = steam.sat(p)
        v = sat["vf"] + x * (sat["vg"] - sat["vf"])
    else:
        v = steam.v_pT(p, T)
    return {"p": p, "T": T, "h": h, "s": s, "x": x, "v": v}


def _bisect(function, target, low, high, increasing=True, iterations=70):
    """Find T in [low, high] where function(T) = target (monotonic function)."""

    f_low = function(low) - target
    f_high = function(high) - target

    if f_low * f_high > 0:
        raise ValueError(
            "The state is outside the temperature range of the property model."
        )

    for _ in range(iterations):
        mid = 0.5 * (low + high)
        f_mid = function(mid) - target

        if f_low * f_mid <= 0:
            high, f_high = mid, f_mid
        else:
            low, f_low = mid, f_mid

    return 0.5 * (low + high)


def state_ph(steam, p, h, T_max):
    """State from pressure and enthalpy: wet, or superheated up to T_max."""

    sat = steam.sat(p)

    if h < sat["hf"] - 1e-9:
        raise ValueError("Enthalpy is below saturated liquid at this pressure.")

    if h <= sat["hg"]:
        x = (h - sat["hf"]) / (sat["hg"] - sat["hf"])
        s = sat["sf"] + x * (sat["sg"] - sat["sf"])
        return _state(steam, p, sat["T"], h, s, x)

    T = _bisect(lambda t: steam.h_pT(p, t), h, sat["T"] + 1e-3, T_max)
    return _state(steam, p, T, h, steam.s_pT(p, T), None)


def state_ps(steam, p, s, T_max):
    """State from pressure and entropy: wet, or superheated up to T_max."""

    sat = steam.sat(p)

    if s < sat["sf"] - 1e-9:
        raise ValueError("Entropy is below saturated liquid at this pressure.")

    if s <= sat["sg"]:
        x = (s - sat["sf"]) / (sat["sg"] - sat["sf"])
        h = sat["hf"] + x * (sat["hg"] - sat["hf"])
        return _state(steam, p, sat["T"], h, s, x)

    T = _bisect(lambda t: steam.s_pT(p, t), s, sat["T"] + 1e-3, T_max)
    return _state(steam, p, T, steam.h_pT(p, T), s, None)


def _turbine_inlet(steam, p, T):
    """Turbine inlet: superheated at T, or saturated vapor when T is None."""

    sat = steam.sat(p)

    if T is None:
        return _state(steam, p, sat["T"], sat["hg"], sat["sg"], 1.0)

    if T <= sat["T"] + 1e-6:
        raise ValueError(
            f"Inlet temperature must be above the saturation temperature "
            f"{sat['T'] - 273.15:.2f} C at this pressure "
            f"(or choose saturated vapor)."
        )

    return _state(steam, p, T, steam.h_pT(p, T), steam.s_pT(p, T), None)


def _expand(steam, inlet, p_out, eta):
    """Turbine stage: actual outlet state and ideal (isentropic) outlet state."""

    ideal = state_ps(steam, p_out, inlet["s"], inlet["T"])
    h_out = inlet["h"] - eta * (inlet["h"] - ideal["h"])
    actual = state_ph(steam, p_out, h_out, inlet["T"])
    return actual, ideal


def solve_rankine(steam, p_boiler, p_condenser, T_turbine_in=None,
                  eta_turbine=1.0, eta_pump=1.0, reheat=None, mass_flow=None):
    """
    Solve a Rankine cycle: simple, or with one reheat stage.

    p_boiler, p_condenser : kPa
    T_turbine_in          : K (superheated), or None for saturated vapor
    reheat                : None, or {"p": kPa, "T": K}
    mass_flow             : kg/s, or None
    Returns a dict with states 1..4 (or 1..6 with reheat) and energies in kJ/kg.
    """

    for value, name in [(p_boiler, "Boiler pressure"),
                        (p_condenser, "Condenser pressure")]:
        if value is None or value <= 0:
            raise ValueError(f"{name} must be greater than zero.")

    if p_boiler >= P_CRITICAL:
        raise ValueError(
            "Boiler pressure must be below the critical pressure "
            f"({P_CRITICAL / 100:.1f} bar). Supercritical cycles are not supported."
        )

    if p_condenser >= p_boiler:
        raise ValueError("Condenser pressure must be lower than boiler pressure.")

    for value, name in [(eta_turbine, "Turbine efficiency"),
                        (eta_pump, "Pump efficiency")]:
        if not 0.0 < value <= 1.0:
            raise ValueError(f"{name} must be between 0 and 100 %.")

    if mass_flow is not None and mass_flow <= 0:
        raise ValueError("Mass flow must be greater than zero.")

    if T_turbine_in is not None and T_turbine_in <= T_TRIPLE:
        raise ValueError("Turbine inlet temperature is too low.")

    if reheat is not None:
        if not p_condenser < reheat["p"] < p_boiler:
            raise ValueError(
                "Reheat pressure must lie between condenser and boiler pressure."
            )

    # State 1: saturated liquid leaving the condenser
    sat_c = steam.sat(p_condenser)
    s1 = _state(steam, p_condenser, sat_c["T"], sat_c["hf"], sat_c["sf"], 0.0)

    # State 2: pump outlet
    w_pump_ideal = s1["v"] * (p_boiler - p_condenser)
    w_pump = w_pump_ideal / eta_pump
    h2 = s1["h"] + w_pump
    T_boil = steam.Tsat(p_boiler)

    if h2 >= steam.sat(p_boiler)["hf"]:
        raise ValueError("Pump outlet is not compressed liquid.")

    T2 = _bisect(lambda t: steam.h_pT(p_boiler, t), h2, s1["T"], T_boil - 1e-3)
    s2 = _state(steam, p_boiler, T2, h2, steam.s_pT(p_boiler, T2), None)

    # State 3: turbine inlet
    s3 = _turbine_inlet(steam, p_boiler, T_turbine_in)

    states = {1: s1, 2: s2, 3: s3}
    ideal = {}

    if reheat is None:
        s4, i4 = _expand(steam, s3, p_condenser, eta_turbine)
        states[4] = s4
        ideal[4] = i4
        w_turbine = s3["h"] - s4["h"]
        q_in = s3["h"] - s2["h"]
        last = s4
        processes = [(1, 2, "Pump"), (2, 3, "Boiler"),
                     (3, 4, "Turbine"), (4, 1, "Condenser")]
    else:
        s4, i4 = _expand(steam, s3, reheat["p"], eta_turbine)
        s5 = _turbine_inlet(steam, reheat["p"], reheat["T"])
        s6, i6 = _expand(steam, s5, p_condenser, eta_turbine)
        states.update({4: s4, 5: s5, 6: s6})
        ideal.update({4: i4, 6: i6})
        w_turbine = (s3["h"] - s4["h"]) + (s5["h"] - s6["h"])
        q_in = (s3["h"] - s2["h"]) + (s5["h"] - s4["h"])
        last = s6
        processes = [(1, 2, "Pump"), (2, 3, "Boiler"), (3, 4, "HP turbine"),
                     (4, 5, "Reheater"), (5, 6, "LP turbine"),
                     (6, 1, "Condenser")]

    q_out = last["h"] - s1["h"]
    w_net = w_turbine - w_pump

    if w_net <= 0:
        raise ValueError("Net work is not positive. Check the efficiencies.")

    warnings = []
    if last["x"] is not None and last["x"] < LOW_QUALITY_LIMIT:
        warnings.append(
            f"Turbine exit quality is {last['x']:.3f}. Below about "
            f"{LOW_QUALITY_LIMIT:.2f} the moisture damages the last blades; "
            "consider a higher inlet temperature, a higher condenser pressure "
            "or reheat."
        )

    result = {
        "states": states,
        "ideal": ideal,
        "processes": processes,
        "p_boiler": p_boiler,
        "p_condenser": p_condenser,
        "reheat": reheat,
        "eta_turbine": eta_turbine,
        "eta_pump": eta_pump,
        "w_pump": w_pump,
        "w_turbine": w_turbine,
        "w_net": w_net,
        "q_in": q_in,
        "q_out": q_out,
        "eta": w_net / q_in,
        "back_work_ratio": w_pump / w_turbine,
        "steam_rate": 3600.0 / w_net,          # kg/kWh
        "mass_flow": mass_flow,
        "warnings": warnings,
    }

    if mass_flow is not None:
        result["power"] = {
            "P_net": mass_flow * w_net,
            "P_turbine": mass_flow * w_turbine,
            "P_pump": mass_flow * w_pump,
            "Q_in": mass_flow * q_in,
            "Q_out": mass_flow * q_out,
        }

    return result


# ---------------------------------------------------------------------------
# Report and CSV
# ---------------------------------------------------------------------------

def format_energy(result):
    """Energy results as text lines (kJ/kg, and kW when a flow is given)."""

    lines = [
        f"Cycle: {result['cycle_name']}",
        f"Boiler pressure:    {result['p_boiler'] / 100:.6g} bar",
        f"Condenser pressure: {result['p_condenser'] / 100:.6g} bar "
        f"({result['states'][1]['T'] - 273.15:.5g} C)",
        f"Turbine efficiency: {result['eta_turbine'] * 100:.4g} %",
        f"Pump efficiency:    {result['eta_pump'] * 100:.4g} %",
        "",
        "Energy results:",
        f"  Pump work     = {result['w_pump']:.6g} kJ/kg",
        f"  Turbine work  = {result['w_turbine']:.6g} kJ/kg",
        f"  Net work      = {result['w_net']:.6g} kJ/kg",
        f"  Heat input    = {result['q_in']:.6g} kJ/kg",
        f"  Heat rejected = {result['q_out']:.6g} kJ/kg",
        f"  Efficiency    = {result['eta'] * 100:.4f} %",
        f"  Back-work ratio = {result['back_work_ratio']:.5f}",
        f"  Steam rate    = {result['steam_rate']:.5g} kg/kWh",
    ]

    power = result.get("power")

    if power:
        lines += [
            "",
            f"Power at {result['mass_flow']:.6g} kg/s:",
            f"  Net power     = {power['P_net']:.6g} kW",
            f"  Turbine power = {power['P_turbine']:.6g} kW",
            f"  Pump power    = {power['P_pump']:.6g} kW",
            f"  Heat input    = {power['Q_in']:.6g} kW",
            f"  Heat rejected = {power['Q_out']:.6g} kW",
        ]

    for warning in result["warnings"]:
        lines += ["", "Warning: " + warning]

    return "\n".join(lines)


def format_report(result):
    """Full text report: states followed by the energy results."""

    lines = []

    for point, s in result["states"].items():
        quality = "" if s["x"] is None else f", x = {s['x']:.4f}"
        lines.append(
            f"State {point}: p = {s['p'] / 100:.6g} bar, "
            f"T = {s['T'] - 273.15:.5g} C, h = {s['h']:.6g} kJ/kg, "
            f"s = {s['s']:.6g} kJ/(kg K){quality}"
        )

    return "\n".join(lines) + "\n\n" + format_energy(result)


def build_csv_rows(result):
    """Rows: (section, quantity, unit, value)."""

    rows = [
        ("Program", "Name", "", f"{APP_NAME} - {APP_SUBTITLE}"),
        ("Program", "Version", "", APP_VERSION),
        ("Program", "Author", "", APP_AUTHOR),
        ("Program", "Copyright", "", APP_COPYRIGHT),
        ("Program", "Credits", "", APP_CREDITS),
        ("Program", "Exported", "", f"{datetime.now():%Y-%m-%d %H:%M:%S}"),
        ("General", "Cycle", "", result["cycle_name"]),
        ("General", "Boiler pressure", "bar", result["p_boiler"] / 100.0),
        ("General", "Condenser pressure", "bar", result["p_condenser"] / 100.0),
        ("General", "Turbine efficiency", "-", result["eta_turbine"]),
        ("General", "Pump efficiency", "-", result["eta_pump"]),
    ]

    for point, s in result["states"].items():
        section = f"State {point}"
        rows += [
            (section, "Pressure", "bar", s["p"] / 100.0),
            (section, "Temperature", "C", s["T"] - 273.15),
            (section, "Enthalpy h", "kJ/kg", s["h"]),
            (section, "Entropy s", "kJ/(kg K)", s["s"]),
            (section, "Specific volume v", "m3/kg", s["v"]),
            (section, "Quality x", "-", "" if s["x"] is None else s["x"]),
        ]

    rows += [
        ("Energy", "Pump work", "kJ/kg", result["w_pump"]),
        ("Energy", "Turbine work", "kJ/kg", result["w_turbine"]),
        ("Energy", "Net work", "kJ/kg", result["w_net"]),
        ("Energy", "Heat input", "kJ/kg", result["q_in"]),
        ("Energy", "Heat rejected", "kJ/kg", result["q_out"]),
        ("Energy", "Thermal efficiency", "-", result["eta"]),
        ("Energy", "Back-work ratio", "-", result["back_work_ratio"]),
        ("Energy", "Steam rate", "kg/kWh", result["steam_rate"]),
    ]

    power = result.get("power")

    if power:
        rows += [
            ("Power", "Mass flow", "kg/s", result["mass_flow"]),
            ("Power", "Net power", "kW", power["P_net"]),
            ("Power", "Turbine power", "kW", power["P_turbine"]),
            ("Power", "Pump power", "kW", power["P_pump"]),
            ("Power", "Heat input", "kW", power["Q_in"]),
            ("Power", "Heat rejected", "kW", power["Q_out"]),
        ]

    return rows


# ---------------------------------------------------------------------------
# T-s diagram drawing
# ---------------------------------------------------------------------------

PROCESS_COLORS = {
    "Pump": "tab:green",
    "Boiler": "tab:red",
    "Turbine": "tab:blue",
    "HP turbine": "tab:blue",
    "LP turbine": "tab:blue",
    "Reheater": "tab:orange",
    "Condenser": "tab:purple",
}


def isobar_curve(steam, p, T_max, n=40):
    """Isobar: arrays s, T, h and v for liquid, boiling plateau, vapor."""

    sat = steam.sat(p)
    Ts = sat["T"]

    T_liquid = np.linspace(T_TRIPLE + 1.0, Ts - 0.05, n)
    s = [steam.s_pT(p, t) for t in T_liquid]
    h = [steam.h_pT(p, t) for t in T_liquid]
    v = [steam.v_pT(p, t) for t in T_liquid]
    T = list(T_liquid)

    s += [sat["sf"], sat["sg"]]
    h += [sat["hf"], sat["hg"]]
    v += [sat["vf"], sat["vg"]]
    T += [Ts, Ts]

    if T_max > Ts + 0.1:
        T_vapor = np.linspace(Ts + 0.05, T_max, n)
        s += [steam.s_pT(p, t) for t in T_vapor]
        h += [steam.h_pT(p, t) for t in T_vapor]
        v += [steam.v_pT(p, t) for t in T_vapor]
        T += list(T_vapor)

    return np.array(s), np.array(T), np.array(h), np.array(v)


def isobar_path(steam, p, a, b, T_max):
    """Points (s, T, h, v) along an isobar from state a to state b."""

    curve = isobar_curve(steam, p, T_max)
    s_curve = curve[0]
    low, high = sorted((a["s"], b["s"]))
    mask = (s_curve > low) & (s_curve < high)

    result = []

    for values, key in zip(curve, ("s", "T", "h", "v")):
        middle = values[mask]

        if a["s"] > b["s"]:
            middle = middle[::-1]

        result.append(np.concatenate([[a[key]], middle, [b[key]]]))

    return tuple(result)


def draw_rankine(axes, result, steam, dome, full=True, kind="T-s"):
    """
    Draw the cycle on a T-s, h-s or p-V axes.

    kind = "T-s": temperature in degrees C against entropy.
    kind = "h-s": specific enthalpy in kJ/kg against entropy.
    kind = "p-V": pressure in bar against specific volume in m3/kg.
    full = False: small schematic preview.
    """

    states = result["states"]
    T_max = max(s["T"] for s in states.values()) + 40.0

    def x_state(state):
        return state["v"] if kind == "p-V" else state["s"]

    def y_state(state):
        if kind == "T-s":
            return state["T"] - 273.15
        if kind == "h-s":
            return state["h"]
        return state["p"] / 100.0

    T_dome, s_f, s_g, h_f, h_g, p_dome, v_f, v_g = dome

    if kind == "T-s":
        x_f, x_g, y_f, y_g = s_f, s_g, T_dome - 273.15, T_dome - 273.15
    elif kind == "h-s":
        x_f, x_g, y_f, y_g = s_f, s_g, h_f, h_g
    else:
        x_f, x_g, y_f, y_g = v_f, v_g, p_dome / 100.0, p_dome / 100.0

    axes.plot(x_f, y_f, color="gray", linewidth=1.2)
    axes.plot(
        x_g, y_g, color="gray", linewidth=1.2,
        label="Saturation dome" if full else None,
    )

    shown = set()

    for start, end, name in result["processes"]:
        a, b = states[start], states[end]

        if name in ("Boiler", "Reheater", "Condenser"):
            p = result["p_condenser"] if name == "Condenser" else a["p"]
            s_line, T_line, h_line, v_line = isobar_path(
                steam, p, a, b, T_max
            )

            if kind == "T-s":
                x_line, y_line = s_line, T_line - 273.15
            elif kind == "h-s":
                x_line, y_line = s_line, h_line
            else:
                x_line, y_line = v_line, np.full(len(v_line), p / 100.0)
        else:
            x_line = [x_state(a), x_state(b)]
            y_line = [y_state(a), y_state(b)]

        label = name if (full and name not in shown) else None
        shown.add(name)

        axes.plot(
            x_line, y_line,
            linewidth=2.5 if full else 1.8,
            color=PROCESS_COLORS[name], label=label,
        )

    previous = {4: 3, 6: 5}

    for point, state in result["ideal"].items():
        start = states[previous[point]]
        axes.plot(
            [x_state(start), x_state(state)],
            [y_state(start), y_state(state)],
            "--", color="gray", linewidth=1.0,
        )

    for point, state in states.items():
        axes.scatter(
            x_state(state), y_state(state),
            color="black", s=40 if full else 14, zorder=6,
        )
        axes.annotate(
            str(point), (x_state(state), y_state(state)),
            xytext=(6, 6), textcoords="offset points",
            fontsize=10 if full else 7, fontweight="bold",
        )



# ---------------------------------------------------------------------------
# Figure for the web page
# ---------------------------------------------------------------------------

def make_figure(result, steam, dome, kind="T-s", figsize=(8, 5.5)):
    """T-s, h-s or p-V diagram of a solved cycle as a matplotlib Figure."""

    figure = Figure(figsize=figsize, dpi=100)
    axes = figure.add_subplot(111)
    axes.grid(True, which="both", alpha=0.4)

    draw_rankine(axes, result, steam, dome, full=True, kind=kind)

    if kind == "p-V":
        axes.set_xscale("log")
        axes.set_yscale("log")
        axes.set_xlabel("Specific volume, m\u00b3/kg")
        axes.set_ylabel("Pressure, bar")
    else:
        axes.set_xlabel("Entropy, kJ/(kg K)")
        axes.set_ylabel(
            "Temperature, \u00b0C" if kind == "T-s"
            else "Specific enthalpy, kJ/kg"
        )

    axes.set_title(f"{result['cycle_name']}: {kind} diagram")
    axes.legend(fontsize=9)

    figure.tight_layout(rect=[0, 0.03, 1, 1])
    figure.text(
        0.99, 0.008, DIAGRAM_SIGNATURE, ha="right", va="bottom",
        fontsize=7, color="gray",
    )

    return figure
