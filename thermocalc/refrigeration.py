"""
Refrigeration and heat pump cycles with CoolProp refrigerant properties.

No GUI code: shared by the Streamlit page. Same solver as the desktop
program ThermoRefrigCalc. Units: kPa (absolute), K, kJ/kg.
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

APP_NAME = "ThermoRefrigCalc"
APP_SUBTITLE = "Refrigeration and heat pump cycle calculator"
APP_VERSION = "1.2"
APP_AUTHOR = "Josip Labetic"
APP_YEAR = "2026"
APP_CREDITS = "Developed with the assistance of Perplexity AI"
APP_COPYRIGHT = f"\u00a9 {APP_YEAR} {APP_AUTHOR}"

DIAGRAM_SIGNATURE = (
    f"{APP_NAME} v{APP_VERSION}  |  {APP_COPYRIGHT}  |  {APP_CREDITS}"
)

REFRIGERATION = "Refrigeration cycle"
HEAT_PUMP = "Heat pump cycle"
CYCLE_NAMES = [REFRIGERATION, HEAT_PUMP]

CYCLE_INFO = {
    REFRIGERATION: "Useful effect: cooling in the evaporator.",
    HEAT_PUMP: "Useful effect: heating in the condenser.",
}

# Warning limits (rough rules of thumb, not manufacturer limits)
DISCHARGE_TEMPERATURE_WARNING = 150.0 + 273.15   # K
PRESSURE_RATIO_WARNING = 10.0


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
# Refrigerant list: (name shown in the program, CoolProp fluid name, type)
# ---------------------------------------------------------------------------

REFRIGERANTS = [
    # Blends modeled in CoolProp as pseudo-pure fluids
    ("R404A", "R404A", "blend"),
    ("R407C", "R407C", "blend"),
    ("R410A", "R410A", "blend"),
    ("R507A", "R507A", "blend"),

    # Hydrofluorocarbons (HFC)
    ("R23", "R23", "pure"),
    ("R32", "R32", "pure"),
    ("R41", "R41", "pure"),
    ("R125", "R125", "pure"),
    ("R134a", "R134a", "pure"),
    ("R143a", "R143a", "pure"),
    ("R152a", "R152A", "pure"),
    ("R161", "R161", "pure"),
    ("R227ea", "R227EA", "pure"),
    ("R236ea", "R236EA", "pure"),
    ("R236fa", "R236FA", "pure"),
    ("R245ca", "R245ca", "pure"),
    ("R245fa", "R245fa", "pure"),
    ("R365mfc", "R365MFC", "pure"),

    # Hydrofluoroolefins (HFO) and related low-GWP fluids
    ("R1123", "R1123", "pure"),
    ("R1132(E)", "R1132(E)", "pure"),
    ("R1224yd(Z)", "R1224YDZ", "pure"),
    ("R1233zd(E)", "R1233zd(E)", "pure"),
    ("R1234yf", "R1234yf", "pure"),
    ("R1234ze(E)", "R1234ze(E)", "pure"),
    ("R1234ze(Z)", "R1234ze(Z)", "pure"),
    ("R1243zf", "R1243zf", "pure"),
    ("R1336mzz(E)", "R1336mzz(E)", "pure"),
    ("R1336mzz(Z)", "R1336mzz(Z)", "pure"),

    # Older CFC, HCFC and PFC refrigerants
    ("R11", "R11", "pure"),
    ("R12", "R12", "pure"),
    ("R13", "R13", "pure"),
    ("R13I1", "R13I1", "pure"),
    ("R14", "R14", "pure"),
    ("R21", "R21", "pure"),
    ("R22", "R22", "pure"),
    ("R40", "R40", "pure"),
    ("R113", "R113", "pure"),
    ("R114", "R114", "pure"),
    ("R115", "R115", "pure"),
    ("R116", "R116", "pure"),
    ("R123", "R123", "pure"),
    ("R124", "R124", "pure"),
    ("R141b", "R141b", "pure"),
    ("R142b", "R142b", "pure"),
    ("R218", "R218", "pure"),
    ("RC318", "RC318", "pure"),

    # Natural refrigerants
    ("R717 (Ammonia)", "Ammonia", "pure"),
    ("R290 (Propane)", "n-Propane", "pure"),
    ("R600a (Isobutane)", "IsoButane", "pure"),
    ("R600 (n-Butane)", "n-Butane", "pure"),
    ("R1270 (Propylene)", "Propylene", "pure"),
    ("R170 (Ethane)", "Ethane", "pure"),
    ("R1150 (Ethylene)", "Ethylene", "pure"),
    ("R744 (Carbon dioxide)", "CarbonDioxide", "pure"),
    ("RE170 (Dimethyl ether)", "DimethylEther", "pure"),
    ("R718 (Water)", "Water", "pure"),
]

REFRIGERANT_DISPLAY_NAMES = [item[0] for item in REFRIGERANTS]

EXTRA_ALIASES = {
    "NH3": "Ammonia",
    "CO2": "CarbonDioxide",
    "PROPANE": "n-Propane",
    "BUTANE": "n-Butane",
    "ISOBUTANE": "IsoButane",
    "R152A": "R152A",
}


def _key(text):
    return text.upper().replace(" ", "")


def resolve_fluid_name(text):
    """Convert the text typed by the user to a CoolProp fluid name."""

    text = text.strip()

    if not text:
        raise ValueError("Select or type a refrigerant.")

    # Full CoolProp strings, for example "HEOS::R32[0.7]&R125[0.3]"
    if "::" in text or "&" in text:
        return text

    wanted = _key(text)

    for display, name, _ in REFRIGERANTS:
        keys = {_key(display), _key(display.split(" (")[0]), _key(name)}
        if wanted in keys:
            return name

    return EXTRA_ALIASES.get(wanted, text)


def fluid_type(name):
    for _, cp_name, kind in REFRIGERANTS:
        if cp_name == name:
            return kind
    return "pure"


# ---------------------------------------------------------------------------
# Help texts
# ---------------------------------------------------------------------------

HELP_TEXT = """HOW TO USE THE PROGRAM

1. Select the refrigerant (or type its name), the cycle (Refrigeration
   cycle or Heat pump cycle) and the configuration:
   - Single-stage.
   - Single-stage with internal heat exchanger (suction-line heat
     exchanger).
   - Two-stage with flash-tank economizer.
   Press "Load cycle".

2. Enter the known values (bar absolute, degrees C, K, %, kW):
   - Evaporator: enter EITHER the evaporating temperature OR the
     evaporating pressure.
   - Condenser: enter EITHER the condensing temperature OR the
     condensing pressure.
   - Superheat at the evaporator outlet, in K (empty = 0).
   - Subcooling at the condenser outlet, in K (empty = 0).
   - Compressor isentropic efficiency, % (empty = 100 %).
   - Internal heat exchanger effectiveness, % (that configuration only).
   - Intermediate pressure, bar abs (two-stage only). Empty = geometric
     mean of the evaporating and condensing pressure.
   - Motor and mechanical efficiency, % (optional, for electric power).
   - Capacity in kW OR mass flow through the evaporator in kg/s
     (optional, not both).
     Refrigeration cycle: cooling capacity (evaporator).
     Heat pump cycle: heating capacity (condenser).

3. Press "Calculate state values".

4. Open the p-h, T-s or h-s (Mollier) diagram. The h-s window can show
   background isobars (tick box "Show isobars"). Save a diagram as an
   image from its window.
   Export the numerical results with File > Export results to CSV.

TEMPERATURES AND BLENDS
 - Entered saturation temperatures are DEW-POINT (saturated vapor)
   temperatures. For pure refrigerants this is the usual saturation
   temperature.
 - R404A, R407C, R410A and R507A are blends. The program shows the
   temperature glide: the bubble-point temperature of the liquid is
   lower than the dew-point temperature at the same pressure.
 - Subcooling is measured from the BUBBLE point of the condenser
   pressure.

STATES, single-stage
   1  evaporator outlet / compressor inlet
   2  compressor outlet
   3  condenser outlet / expansion valve inlet
   4  expansion valve outlet / evaporator inlet (two-phase)
   With the internal heat exchanger: 1' compressor inlet (vapor
   heated), 3' expansion valve inlet (liquid cooled).

STATES, two-stage with flash tank
   1 evaporator outlet, 2 LP compressor outlet, 3 HP compressor inlet
   (flash vapor mixed with the LP outlet), 4 HP compressor outlet,
   5 condenser outlet, 6 first valve outlet, 7 flash tank liquid,
   8 flash tank vapor, 9 second valve outlet.
   Specific values are per kg through the condenser; the fraction
   (1 - x6) of it goes through the evaporator.

INTERNAL HEAT EXCHANGER
   Effectiveness = actual heat / maximum possible heat, where the
   maximum is limited by the vapor side (vapor heated to the liquid
   inlet temperature) or the liquid side (liquid cooled to the vapor
   inlet temperature), whichever is smaller.

LIMITS
 - Single-stage cycle, subcritical only: the condensing pressure must
   be below the critical pressure. Transcritical CO2 is not supported.
 - No pressure drops in pipes and heat exchangers.
 - Absolute values of h and s depend on the reference state of the
   property library. Only differences matter for the cycle results.
"""

REFRIGERANT_HELP_TEXT = """HOW TO ENTER A REFRIGERANT

Pick a name from the list, or type it. These forms are accepted:
   R134a, r134a, R22, R404A, R717, ammonia, R290, propane, CO2

Any other CoolProp fluid name can also be typed, for example
   R1234ze(E)     R1233zd(E)     n-Pentane

A mixture can be typed as a CoolProp string, with mole fractions:
   HEOS::R32[0.697615]&R125[0.302385]

Blends such as R407A, R448A, R449A, R452A, R454B, R513A and R502 are
not in the list. Only R404A, R407C, R410A and R507A are available as
ready-made blends.

Use Refrigerant > Refrigerant list... to see all names.
"""

EQUATIONS_TEXT = """EQUATIONS (per kg of refrigerant)

Compressor work       w = (h2s - h1) / eta_isentropic
Refrigerating effect  q_evap = h1 - h4
Condenser heat        q_cond = h2 - h3
Energy balance        q_cond = q_evap + w
Expansion valve       h4 = h3
COP cooling           COP_c = q_evap / w
COP heating           COP_h = q_cond / w = COP_c + 1
Carnot COP cooling    Te / (Tc - Te)
Carnot COP heating    Tc / (Tc - Te)
   (Te, Tc = mean of bubble and dew temperatures at p_evap, p_cond)
Second-law efficiency COP / COP_Carnot
Mass flow             m = capacity / q_evap  (refrigeration)
                      m = capacity / q_cond  (heat pump)
Internal HX           q_ihx = eff x min(q_vapor_max, q_liquid_max)
                      h1' = h1 + q_ihx,  h3' = h3 - q_ihx
Two-stage (per kg through the condenser, x6 = flash vapor fraction)
                      x6 = (h5 - hf_i) / (hg_i - hf_i)
                      h3 = x6 h8 + (1 - x6) h2   (mixing)
                      w = (1 - x6)(h2 - h1) + (h4 - h3)
                      q_evap = (1 - x6)(h1 - h9)
Shaft power           P = m w
Electric power        P_el = P / eta_drive
Suction volume flow   V = m v1
"""


# ---------------------------------------------------------------------------
# Refrigerant properties (CoolProp)
# ---------------------------------------------------------------------------

class Refrigerant:
    """
    Refrigerant properties from CoolProp.

    CoolProp works in SI units (Pa, J/kg). This class converts to the
    units of the program: kPa, K, kJ/kg, kJ/(kg K), m3/kg.

    Two-phase states are always built from the saturated liquid and
    vapor values at the same pressure (lever rule), because CoolProp
    does not support two-phase inputs for the pseudo-pure blends.
    """

    def __init__(self, name):
        self.name = name
        self.p_crit = PropsSI("pcrit", name) / 1.0e3
        self.T_crit = PropsSI("Tcrit", name)

        try:
            self.T_min = PropsSI("Tmin", name)
        except Exception:
            self.T_min = None

    def p_dew(self, T):
        """Saturation pressure at the dew-point temperature T (kPa)."""
        return PropsSI("P", "T", T, "Q", 1, self.name) / 1.0e3

    def sat(self, p):
        """Saturated liquid and vapor data at pressure p (kPa)."""

        pa = p * 1.0e3

        def prop(name, q):
            return PropsSI(name, "P", pa, "Q", q, self.name)

        return {
            "Tbub": prop("T", 0),
            "Tdew": prop("T", 1),
            "hf": prop("H", 0) / 1.0e3,
            "hg": prop("H", 1) / 1.0e3,
            "sf": prop("S", 0) / 1.0e3,
            "sg": prop("S", 1) / 1.0e3,
            "vf": 1.0 / prop("D", 0),
            "vg": 1.0 / prop("D", 1),
        }

    def h_pT(self, p, T):
        return PropsSI("H", "T", T, "P", p * 1.0e3, self.name) / 1.0e3

    def s_pT(self, p, T):
        return PropsSI("S", "T", T, "P", p * 1.0e3, self.name) / 1.0e3

    def v_pT(self, p, T):
        return 1.0 / PropsSI("D", "T", T, "P", p * 1.0e3, self.name)

    def h_ps(self, p, s):
        return PropsSI("H", "P", p * 1.0e3, "S", s * 1.0e3, self.name) / 1.0e3

    def T_ps(self, p, s):
        return PropsSI("T", "P", p * 1.0e3, "S", s * 1.0e3, self.name)

    def T_ph(self, p, h):
        return PropsSI("T", "P", p * 1.0e3, "H", h * 1.0e3, self.name)

    def s_ph(self, p, h):
        return PropsSI("S", "P", p * 1.0e3, "H", h * 1.0e3, self.name) / 1.0e3

    def v_ph(self, p, h):
        return 1.0 / PropsSI("D", "P", p * 1.0e3, "H", h * 1.0e3, self.name)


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
# Cycle solver
# ---------------------------------------------------------------------------

CONFIG_SINGLE = "Single-stage"
CONFIG_IHX = "Single-stage with internal heat exchanger"
CONFIG_TWO_STAGE = "Two-stage with flash-tank economizer"
CONFIG_NAMES = [CONFIG_SINGLE, CONFIG_IHX, CONFIG_TWO_STAGE]

CONFIG_INFO = {
    CONFIG_SINGLE: "States: 1 evaporator out, 2 compressor out, "
                   "3 condenser out, 4 valve out.",
    CONFIG_IHX: (
        "States: 1 evaporator out, 1' compressor in, 2 compressor out,\n"
        "3 condenser out, 3' valve in, 4 valve out."
    ),
    CONFIG_TWO_STAGE: (
        "States: 1 evaporator out, 2 LP compressor out, 3 HP compressor in\n"
        "(after mixing), 4 HP compressor out, 5 condenser out, 6 valve 1 out,\n"
        "7 flash tank liquid, 8 flash tank vapor, 9 valve 2 out."
    ),
}


def _state(p, T, h, s, x, v):
    return {"p": p, "T": T, "h": h, "s": s, "x": x, "v": v}


def _saturated_state(p, sat, x):
    """Saturated liquid (x = 0) or saturated vapor (x = 1) at pressure p."""

    if x == 0:
        return _state(p, sat["Tbub"], sat["hf"], sat["sf"], 0.0, sat["vf"])

    return _state(p, sat["Tdew"], sat["hg"], sat["sg"], 1.0, sat["vg"])


def _two_phase_state(p, h, sat, what):
    """Two-phase state from pressure and enthalpy (lever rule)."""

    if not sat["hf"] < h < sat["hg"]:
        raise ValueError(
            f"{what} ends outside the two-phase region. "
            "Check the pressures and the subcooling."
        )

    x = (h - sat["hf"]) / (sat["hg"] - sat["hf"])

    return _state(
        p,
        sat["Tbub"] + x * (sat["Tdew"] - sat["Tbub"]),
        h,
        sat["sf"] + x * (sat["sg"] - sat["sf"]),
        x,
        sat["vf"] + x * (sat["vg"] - sat["vf"]),
    )


def _single_phase_state(fluid, p, h):
    return _state(
        p, fluid.T_ph(p, h), h, fluid.s_ph(p, h), None, fluid.v_ph(p, h)
    )


def _compress(fluid, inlet, p_out, eta, sat_out):
    """Compressor: outlet state, ideal outlet state, specific work."""

    if inlet["s"] <= sat_out["sg"]:
        raise ValueError(
            "The isentropic compression ends inside the two-phase region. "
            "Increase the superheat."
        )

    h_ideal = fluid.h_ps(p_out, inlet["s"])
    work = (h_ideal - inlet["h"]) / eta
    outlet = _single_phase_state(fluid, p_out, inlet["h"] + work)
    ideal = _state(
        p_out, fluid.T_ps(p_out, inlet["s"]), h_ideal, inlet["s"], None, None
    )

    return outlet, ideal, work


def _single_stage(fluid, p_evap, p_cond, sat_e, sat_c, s1, s_cond,
                  eta_comp, ihx_effectiveness):
    """Single-stage cycle, optionally with an internal heat exchanger."""

    states = {1: s1}
    q_ihx = None

    if ihx_effectiveness is None:
        inlet, valve_in = s1, s_cond
    else:
        # Effectiveness = actual heat / maximum possible heat
        T_hot, T_cold = s_cond["T"], s1["T"]

        if T_hot <= T_cold:
            raise ValueError(
                "The internal heat exchanger needs liquid warmer than the "
                "evaporator outlet vapor."
            )

        q_vapor_max = fluid.h_pT(p_evap, T_hot) - s1["h"]
        q_liquid_max = s_cond["h"] - fluid.h_pT(p_cond, T_cold)
        q_ihx = ihx_effectiveness * min(q_vapor_max, q_liquid_max)

        inlet = _single_phase_state(fluid, p_evap, s1["h"] + q_ihx)
        valve_in = _single_phase_state(fluid, p_cond, s_cond["h"] - q_ihx)

    outlet, ideal, work = _compress(fluid, inlet, p_cond, eta_comp, sat_c)
    s4 = _two_phase_state(p_evap, valve_in["h"], sat_e, "The expansion")

    if ihx_effectiveness is None:
        states.update({2: outlet, 3: s_cond, 4: s4})
        processes = [
            ("Compressor", 1, 2, "line", None),
            ("Condenser", 2, 3, "isobar", p_cond),
            ("Expansion valve", 3, 4, "line", None),
            ("Evaporator", 4, 1, "isobar", p_evap),
        ]
        ideal_lines = [(1, ideal)]
        inlet_key = 1
    else:
        states.update({"1'": inlet, 2: outlet, 3: s_cond, "3'": valve_in, 4: s4})
        processes = [
            ("Compressor", "1'", 2, "line", None),
            ("Condenser", 2, 3, "isobar", p_cond),
            ("Internal heat exchanger", 3, "3'", "isobar", p_cond),
            ("Expansion valve", "3'", 4, "line", None),
            ("Evaporator", 4, 1, "isobar", p_evap),
            ("Internal heat exchanger", 1, "1'", "isobar", p_evap),
        ]
        ideal_lines = [("1'", ideal)]
        inlet_key = "1'"

    return {
        "states": states,
        "processes": processes,
        "ideal_lines": ideal_lines,
        "w": work,
        "w_lp": None,
        "w_hp": None,
        "q_evap": s1["h"] - s4["h"],
        "q_cond": outlet["h"] - s_cond["h"],
        "q_ihx": q_ihx,
        "frac_evap": 1.0,
        "inlet_key": inlet_key,
        "final_key": 2,
        "p_inter": None,
        "sat_inter": None,
        "x_flash": None,
        "ratios": [p_cond / p_evap],
    }


def _two_stage(fluid, p_evap, p_cond, p_inter, sat_e, sat_c, s1, s5,
               eta_comp):
    """
    Two-stage cycle with a flash-tank economizer (flash intercooler).

    The flow is 1 kg through the condenser and the high-pressure
    compressor; the fraction (1 - x6) goes through the evaporator and the
    low-pressure compressor, the fraction x6 is flash vapor.
    """

    sat_i = fluid.sat(p_inter)

    # Low-pressure compression 1 - 2
    s2, ideal_lp, work_lp_specific = _compress(
        fluid, s1, p_inter, eta_comp, sat_i
    )

    # First expansion 5 - 6 into the flash tank, then separation
    s6 = _two_phase_state(p_inter, s5["h"], sat_i, "The first expansion")
    s7 = _saturated_state(p_inter, sat_i, 0)
    s8 = _saturated_state(p_inter, sat_i, 1)
    x_flash = s6["x"]
    frac = 1.0 - x_flash

    # Mixing of the flash vapor with the low-pressure compressor outlet
    h3 = x_flash * s8["h"] + frac * s2["h"]

    if h3 <= sat_i["hg"]:
        raise ValueError(
            "The mixed vapor before the high-pressure compressor is not "
            "superheated. Increase the superheat."
        )

    s3 = _single_phase_state(fluid, p_inter, h3)

    # High-pressure compression 3 - 4
    s4, ideal_hp, work_hp = _compress(fluid, s3, p_cond, eta_comp, sat_c)

    # Second expansion 7 - 9
    s9 = _two_phase_state(p_evap, s7["h"], sat_e, "The second expansion")

    work_lp = frac * work_lp_specific

    states = {1: s1, 2: s2, 3: s3, 4: s4, 5: s5, 6: s6, 7: s7, 8: s8, 9: s9}
    processes = [
        ("LP compressor", 1, 2, "line", None),
        ("Mixing", 2, 3, "isobar", p_inter),
        ("Flash vapor", 8, 3, "isobar", p_inter),
        ("HP compressor", 3, 4, "line", None),
        ("Condenser", 4, 5, "isobar", p_cond),
        ("Expansion valve 1", 5, 6, "line", None),
        ("Flash tank", 6, 7, "line", None),
        ("Flash tank", 6, 8, "line", None),
        ("Expansion valve 2", 7, 9, "line", None),
        ("Evaporator", 9, 1, "isobar", p_evap),
    ]

    return {
        "states": states,
        "processes": processes,
        "ideal_lines": [(1, ideal_lp), (3, ideal_hp)],
        "w": work_lp + work_hp,
        "w_lp": work_lp,
        "w_hp": work_hp,
        "q_evap": frac * (s1["h"] - s9["h"]),
        "q_cond": s4["h"] - s5["h"],
        "q_ihx": None,
        "frac_evap": frac,
        "inlet_key": 1,
        "final_key": 4,
        "p_inter": p_inter,
        "sat_inter": sat_i,
        "x_flash": x_flash,
        "ratios": [p_inter / p_evap, p_cond / p_inter],
    }


def solve_cycle(fluid, p_evap, p_cond, mode=REFRIGERATION,
                config=CONFIG_SINGLE, superheat=0.0, subcooling=0.0,
                eta_comp=1.0, eta_drive=None, capacity=None,
                mass_flow=None, ihx_effectiveness=None, p_inter=None):
    """
    Solve a vapor-compression cycle.

    p_evap, p_cond, p_inter : kPa (absolute); p_inter only for two-stage,
                              None = geometric mean of p_evap and p_cond
    superheat               : K above the dew point at p_evap
    subcooling              : K below the bubble point at p_cond
    ihx_effectiveness       : 0 to 1, internal heat exchanger only
    capacity                : kW (cooling for refrigeration, heating for
                              heat pump)
    mass_flow               : kg/s through the evaporator
    Specific values are per kg of refrigerant through the condenser.
    """

    if config not in CONFIG_NAMES:
        raise ValueError("Unknown cycle configuration.")

    if p_evap is None or p_evap <= 0 or p_cond is None or p_cond <= 0:
        raise ValueError("Pressures must be greater than zero.")

    if p_evap >= p_cond:
        raise ValueError(
            "Evaporating pressure must be lower than condensing pressure."
        )

    if p_cond >= 0.999 * fluid.p_crit:
        raise ValueError(
            "Condensing pressure must be below the critical pressure "
            f"({fluid.p_crit / 100:.2f} bar). Transcritical cycles are "
            "not supported."
        )

    if superheat < 0 or subcooling < 0:
        raise ValueError("Superheat and subcooling cannot be negative.")

    if not 0.0 < eta_comp <= 1.0:
        raise ValueError("Compressor efficiency must be between 0 and 100 %.")

    if eta_drive is not None and not 0.0 < eta_drive <= 1.0:
        raise ValueError(
            "Motor and mechanical efficiency must be between 0 and 100 %."
        )

    if capacity is not None and mass_flow is not None:
        raise ValueError("Enter the capacity or the mass flow, not both.")

    if capacity is not None and capacity <= 0:
        raise ValueError("Capacity must be greater than zero.")

    if mass_flow is not None and mass_flow <= 0:
        raise ValueError("Mass flow must be greater than zero.")

    if config == CONFIG_IHX:
        if ihx_effectiveness is None:
            raise ValueError("Enter the internal heat exchanger effectiveness.")

        if not 0.0 < ihx_effectiveness <= 1.0:
            raise ValueError(
                "Heat exchanger effectiveness must be between 0 and 100 %."
            )
    else:
        ihx_effectiveness = None

    if config == CONFIG_TWO_STAGE:
        if p_inter is None:
            p_inter = (p_evap * p_cond) ** 0.5

        if not p_evap < p_inter < p_cond:
            raise ValueError(
                "Intermediate pressure must lie between the evaporating "
                "and the condensing pressure."
            )
    else:
        p_inter = None

    sat_e = fluid.sat(p_evap)
    sat_c = fluid.sat(p_cond)

    # State 1: evaporator outlet
    if superheat > 0:
        T1 = sat_e["Tdew"] + superheat
        s1 = _state(
            p_evap, T1, fluid.h_pT(p_evap, T1), fluid.s_pT(p_evap, T1),
            None, fluid.v_pT(p_evap, T1),
        )
    else:
        s1 = _saturated_state(p_evap, sat_e, 1)

    # Condenser outlet
    if subcooling > 0:
        T_out = sat_c["Tbub"] - subcooling
        s_cond = _state(
            p_cond, T_out, fluid.h_pT(p_cond, T_out),
            fluid.s_pT(p_cond, T_out), None, fluid.v_pT(p_cond, T_out),
        )
    else:
        s_cond = _saturated_state(p_cond, sat_c, 0)

    if config == CONFIG_TWO_STAGE:
        core = _two_stage(
            fluid, p_evap, p_cond, p_inter, sat_e, sat_c, s1, s_cond,
            eta_comp,
        )
    else:
        core = _single_stage(
            fluid, p_evap, p_cond, sat_e, sat_c, s1, s_cond, eta_comp,
            ihx_effectiveness,
        )

    states = core["states"]
    w, q_evap, q_cond = core["w"], core["q_evap"], core["q_cond"]
    frac = core["frac_evap"]

    if q_evap <= 0 or w <= 0:
        raise ValueError("The cycle has no refrigerating effect.")

    # Carnot reference: mean of bubble and dew temperatures
    T_e = 0.5 * (sat_e["Tbub"] + sat_e["Tdew"])
    T_c = 0.5 * (sat_c["Tbub"] + sat_c["Tdew"])
    cop_cooling = q_evap / w
    cop_heating = q_cond / w
    carnot_cooling = T_e / (T_c - T_e)
    carnot_heating = T_c / (T_c - T_e)

    inlet = states[core["inlet_key"]]
    discharge = states[core["final_key"]]

    warnings = []

    if discharge["T"] > DISCHARGE_TEMPERATURE_WARNING:
        warnings.append(
            f"Discharge temperature is {discharge['T'] - 273.15:.0f} C. "
            "Compare it with the limit of the compressor and the oil."
        )

    if max(core["ratios"]) > PRESSURE_RATIO_WARNING:
        warnings.append(
            f"Pressure ratio is {max(core['ratios']):.1f}. A single "
            "compressor stage is hard to use at this ratio; "
            "consider two stages."
        )

    if p_evap < 101.325:
        warnings.append(
            "Evaporating pressure is below atmospheric pressure; "
            "air can leak into the system."
        )

    result = {
        "cycle_name": mode,
        "config": config,
        "fluid": fluid.name,
        "states": states,
        "processes": core["processes"],
        "ideal_lines": core["ideal_lines"],
        "sat_evap": sat_e,
        "sat_cond": sat_c,
        "sat_inter": core["sat_inter"],
        "p_evap": p_evap,
        "p_cond": p_cond,
        "p_inter": core["p_inter"],
        "x_flash": core["x_flash"],
        "frac_evap": frac,
        "ihx_effectiveness": ihx_effectiveness,
        "q_ihx": core["q_ihx"],
        "superheat": superheat,
        "subcooling": subcooling,
        "eta_comp": eta_comp,
        "eta_drive": eta_drive,
        "w": w,
        "w_lp": core["w_lp"],
        "w_hp": core["w_hp"],
        "q_evap": q_evap,
        "q_cond": q_cond,
        "cop_cooling": cop_cooling,
        "cop_heating": cop_heating,
        "carnot_cooling": carnot_cooling,
        "carnot_heating": carnot_heating,
        "second_law": (
            cop_heating / carnot_heating if mode == HEAT_PUMP
            else cop_cooling / carnot_cooling
        ),
        "stage_ratios": core["ratios"],
        "pressure_ratio": p_cond / p_evap,
        "discharge_key": core["final_key"],
        "glide_evap": sat_e["Tdew"] - sat_e["Tbub"],
        "glide_cond": sat_c["Tdew"] - sat_c["Tbub"],
        "volumetric_capacity": q_evap / (frac * inlet["v"]),
        "warnings": warnings,
        "mass_flow": None,
        "mass_flow_total": None,
        "power": None,
    }

    # Capacity or mass flow
    m_total = None

    if capacity is not None:
        m_total = capacity / (q_cond if mode == HEAT_PUMP else q_evap)
    elif mass_flow is not None:
        m_total = mass_flow / frac

    if m_total is not None:
        shaft = m_total * w
        result["mass_flow"] = m_total * frac
        result["mass_flow_total"] = m_total
        result["power"] = {
            "Q_evap": m_total * q_evap,
            "Q_cond": m_total * q_cond,
            "P_shaft": shaft,
            "P_lp": None if core["w_lp"] is None else m_total * core["w_lp"],
            "P_hp": None if core["w_hp"] is None else m_total * core["w_hp"],
            "P_electric": None if eta_drive is None else shaft / eta_drive,
            "V_suction": m_total * frac * inlet["v"] * 3600.0,   # m3/h
            "V_suction_hp": (
                m_total * states[3]["v"] * 3600.0
                if config == CONFIG_TWO_STAGE else None
            ),
        }

    return result


# ---------------------------------------------------------------------------
# Saturation dome and cycle lines for the diagrams
# ---------------------------------------------------------------------------

def build_dome(fluid, p_low, n=60):
    """Saturation dome as arrays, from p_low up to near the critical point."""

    p_high = 0.995 * fluid.p_crit
    rows = []

    for p in np.geomspace(p_low, p_high, n):
        try:
            rows.append((p, fluid.sat(p)))
        except Exception:
            continue

    if len(rows) < 3:
        raise ValueError("The saturation dome could not be calculated.")

    dome = {"p": np.array([row[0] for row in rows])}

    for key in ("Tbub", "Tdew", "hf", "hg", "sf", "sg"):
        dome[key] = np.array([row[1][key] for row in rows])

    return dome


def line_color(name):
    """Colour of a process line, chosen from its name."""

    if "ompressor" in name:
        return "tab:red"
    if "Condenser" in name:
        return "tab:orange"
    if "valve" in name:
        return "tab:green"
    if "Evaporator" in name:
        return "tab:blue"
    if "Internal" in name:
        return "tab:purple"
    return "tab:brown"


def point_xy(state, kind):
    """Diagram coordinates of a state."""

    if kind == "p-h":
        return state["h"], state["p"] / 100.0

    if kind == "h-s":
        return state["s"], state["h"]

    return state["s"], state["T"] - 273.15


def isobar_curve(fluid, p, T_max, T_low=None, n=30):
    """
    Isobar as arrays s, T, h: liquid, saturation plateau, superheated vapor.

    The arrays are sorted by increasing entropy.
    """

    sat = fluid.sat(p)
    Tb, Td = sat["Tbub"], sat["Tdew"]

    if T_low is None:
        T_low = Tb - 40.0

    if fluid.T_min is not None:
        T_low = max(T_low, fluid.T_min + 1.0)

    s, T, h = [], [], []

    if T_low < Tb - 0.05:
        for t in np.linspace(T_low, Tb - 0.05, n):
            s.append(fluid.s_pT(p, t))
            h.append(fluid.h_pT(p, t))
            T.append(t)

    s += [sat["sf"], sat["sg"]]
    h += [sat["hf"], sat["hg"]]
    T += [Tb, Td]

    if T_max > Td + 0.1:
        for t in np.linspace(Td + 0.05, T_max, n):
            s.append(fluid.s_pT(p, t))
            h.append(fluid.h_pT(p, t))
            T.append(t)

    return np.array(s), np.array(T), np.array(h)


def isobar_path(fluid, p, a, b, T_max, T_low):
    """Points (s, T, h) along an isobar from state a to state b."""

    s_curve, T_curve, h_curve = isobar_curve(fluid, p, T_max, T_low)
    low, high = sorted((a["s"], b["s"]))
    mask = (s_curve > low) & (s_curve < high)

    result = []

    for values, key in zip((s_curve, T_curve, h_curve), ("s", "T", "h")):
        middle = values[mask]

        if a["s"] > b["s"]:
            middle = middle[::-1]

        result.append(np.concatenate([[a[key]], middle, [b[key]]]))

    return tuple(result)


def ideal_compression_line(fluid, start, ideal, kind):
    """Dashed line of an isentropic compression from start to ideal."""

    if kind == "T-s":
        return [start["s"], ideal["s"]], [start["T"] - 273.15, ideal["T"] - 273.15]

    if kind == "h-s":
        return [start["s"], ideal["s"]], [start["h"], ideal["h"]]

    xs, ys = [], []

    for p in np.geomspace(start["p"], ideal["p"], 15):
        try:
            xs.append(fluid.h_ps(p, start["s"]))
            ys.append(p / 100.0)
        except Exception:
            continue

    if len(xs) < 2:
        return [start["h"], ideal["h"]], [start["p"] / 100, ideal["p"] / 100]

    return xs, ys


def nice_pressures(p_low, p_high):
    """Round pressure values (kPa) for the background isobars of h-s."""

    for series in ([1, 2, 5], [1, 1.5, 2, 3, 5, 7]):
        values = []

        for power in range(-3, 5):
            for factor in series:
                p = factor * 10.0 ** power * 100.0      # bar to kPa
                if p_low <= p <= p_high:
                    values.append(p)

        if len(values) >= 4:
            return values

    return values


def draw_background_isobars(axes, result, fluid, T_max):
    """Thin isobars with pressure labels (h-s diagram)."""

    p_low = 0.6 * result["p_evap"]
    p_high = min(1.6 * result["p_cond"], 0.97 * fluid.p_crit)
    first = True

    for p in nice_pressures(p_low, p_high):
        try:
            s, T, h = isobar_curve(fluid, p, T_max, n=20)
        except Exception:
            continue

        axes.plot(
            s, h, color="lightsteelblue", linewidth=0.8, zorder=1,
            label="Isobars (bar)" if first else None,
        )
        first = False

        axes.annotate(
            f"{p / 100:.3g}", (s[-1], h[-1]), xytext=(2, 0),
            textcoords="offset points", fontsize=7, color="gray",
        )


def draw_cycle(axes, result, fluid, dome, full=True, kind="p-h",
               show_isobars=False):
    """
    Draw the cycle on a p-h, T-s or h-s axes.

    kind = "p-h": pressure in bar (log axis) against enthalpy in kJ/kg.
    kind = "T-s": temperature in degrees C against entropy.
    kind = "h-s": enthalpy in kJ/kg against entropy (Mollier diagram).
    full = False: small schematic preview.
    show_isobars: thin background isobars (h-s only).
    """

    states = result["states"]
    T_max = max(s["T"] for s in states.values()) + 20.0
    T_low = min(s["T"] for s in states.values()) - 5.0

    if kind == "p-h":
        x_liquid, y_liquid = dome["hf"], dome["p"] / 100.0
        x_vapor, y_vapor = dome["hg"], dome["p"] / 100.0
    elif kind == "h-s":
        x_liquid, y_liquid = dome["sf"], dome["hf"]
        x_vapor, y_vapor = dome["sg"], dome["hg"]
    else:
        x_liquid, y_liquid = dome["sf"], dome["Tbub"] - 273.15
        x_vapor, y_vapor = dome["sg"], dome["Tdew"] - 273.15

    if kind == "h-s" and show_isobars and full:
        draw_background_isobars(axes, result, fluid, T_max + 40.0)

    axes.plot(x_liquid, y_liquid, color="gray", linewidth=1.2)
    axes.plot(
        x_vapor, y_vapor, color="gray", linewidth=1.2,
        label="Saturation dome" if full else None,
    )

    shown = set()

    for name, a_key, b_key, line_type, p in result["processes"]:
        a, b = states[a_key], states[b_key]

        if line_type == "isobar" and kind == "p-h":
            xs, ys = [a["h"], b["h"]], [p / 100.0, p / 100.0]
        elif line_type == "isobar":
            s_line, T_line, h_line = isobar_path(fluid, p, a, b, T_max, T_low)
            xs = s_line
            ys = T_line - 273.15 if kind == "T-s" else h_line
        else:
            xa, ya = point_xy(a, kind)
            xb, yb = point_xy(b, kind)
            xs, ys = [xa, xb], [ya, yb]

        axes.plot(
            xs, ys, linewidth=2.5 if full else 1.8,
            color=line_color(name),
            label=name if (full and name not in shown) else None,
        )
        shown.add(name)

    for start_key, ideal in result["ideal_lines"]:
        xs, ys = ideal_compression_line(fluid, states[start_key], ideal, kind)
        axes.plot(xs, ys, "--", color="gray", linewidth=1.0)

    for point, state in states.items():
        x, y = point_xy(state, kind)
        axes.scatter(x, y, color="black", s=40 if full else 14, zorder=6)
        axes.annotate(
            str(point), (x, y), xytext=(6, 6), textcoords="offset points",
            fontsize=10 if full else 7, fontweight="bold",
        )

    if kind == "p-h":
        axes.set_yscale("log")


# ---------------------------------------------------------------------------
# Report and CSV
# ---------------------------------------------------------------------------

def format_energy(result):
    """Energy results as text lines."""

    heat_pump = result["cycle_name"] == HEAT_PUMP
    two_stage = result["config"] == CONFIG_TWO_STAGE
    sat_e, sat_c = result["sat_evap"], result["sat_cond"]
    discharge = result["states"][result["discharge_key"]]

    lines = [
        f"{result['cycle_name']} - {result['fluid']}",
        f"Configuration: {result['config']}",
        f"Evaporator: {result['p_evap'] / 100:.5g} bar, "
        f"dew {sat_e['Tdew'] - 273.15:.4g} C, "
        f"bubble {sat_e['Tbub'] - 273.15:.4g} C",
    ]

    if two_stage:
        sat_i = result["sat_inter"]
        lines.append(
            f"Intermediate: {result['p_inter'] / 100:.5g} bar, "
            f"dew {sat_i['Tdew'] - 273.15:.4g} C, "
            f"bubble {sat_i['Tbub'] - 273.15:.4g} C"
        )

    lines += [
        f"Condenser:  {result['p_cond'] / 100:.5g} bar, "
        f"dew {sat_c['Tdew'] - 273.15:.4g} C, "
        f"bubble {sat_c['Tbub'] - 273.15:.4g} C",
        f"Superheat: {result['superheat']:.4g} K,  "
        f"subcooling: {result['subcooling']:.4g} K,  "
        f"compressor efficiency: {result['eta_comp'] * 100:.4g} %",
    ]

    if result["ihx_effectiveness"] is not None:
        lines.append(
            f"Internal heat exchanger effectiveness: "
            f"{result['ihx_effectiveness'] * 100:.4g} %"
        )

    basis = "per kg through the condenser" if two_stage else "per kg"
    lines += ["", f"Energy results {basis}:"]

    if two_stage:
        lines += [
            f"  Flash vapor fraction x6  = {result['x_flash']:.4f}",
            f"  Evaporator flow fraction = {result['frac_evap']:.4f}",
            f"  LP compressor work   = {result['w_lp']:.5g} kJ/kg",
            f"  HP compressor work   = {result['w_hp']:.5g} kJ/kg",
        ]

    lines += [
        f"  Compressor work      = {result['w']:.5g} kJ/kg",
        f"  Refrigerating effect = {result['q_evap']:.5g} kJ/kg",
        f"  Condenser heat       = {result['q_cond']:.5g} kJ/kg",
    ]

    if result["q_ihx"] is not None:
        lines.append(f"  Internal HX heat     = {result['q_ihx']:.5g} kJ/kg")

    cooling = (
        f"  COP cooling = {result['cop_cooling']:.4f}  "
        f"(Carnot {result['carnot_cooling']:.3f})"
    )
    heating = (
        f"  COP heating = {result['cop_heating']:.4f}  "
        f"(Carnot {result['carnot_heating']:.3f})"
    )

    lines += [heating, cooling] if heat_pump else [cooling, heating]

    ratios = ", ".join(f"{r:.3g}" for r in result["stage_ratios"])

    lines += [
        f"  Second-law efficiency = {result['second_law'] * 100:.2f} %",
        f"  Pressure ratio{' per stage' if two_stage else ''}"
        f"        = {ratios}",
        f"  Discharge temperature = {discharge['T'] - 273.15:.4g} C",
        f"  Volumetric capacity   = {result['volumetric_capacity']:.5g} kJ/m3",
    ]

    power = result.get("power")

    if power:
        lines += ["", f"Evaporator mass flow = {result['mass_flow']:.5g} kg/s"]

        if two_stage:
            lines.append(
                f"Condenser mass flow  = {result['mass_flow_total']:.5g} kg/s"
            )

        lines += [
            f"  Evaporator capacity = {power['Q_evap']:.5g} kW",
            f"  Condenser capacity  = {power['Q_cond']:.5g} kW",
            f"  Compressor shaft power = {power['P_shaft']:.5g} kW",
        ]

        if two_stage:
            lines += [
                f"    LP compressor = {power['P_lp']:.5g} kW",
                f"    HP compressor = {power['P_hp']:.5g} kW",
            ]

        if power["P_electric"] is not None:
            cop_el = (
                power["Q_cond"] if heat_pump else power["Q_evap"]
            ) / power["P_electric"]
            lines += [
                f"  Electric power         = {power['P_electric']:.5g} kW",
                f"  Electric COP           = {cop_el:.4f}",
            ]

        lines.append(
            f"  Suction volume flow    = {power['V_suction']:.5g} m3/h"
        )

        if two_stage:
            lines.append(
                f"  HP suction volume flow = {power['V_suction_hp']:.5g} m3/h"
            )

    for warning in result["warnings"]:
        lines += ["", "Warning: " + warning]

    return "\n".join(lines)


def format_report(result):
    """Full text report: states followed by the energy results."""

    lines = []

    for point, s in result["states"].items():
        quality = "" if s["x"] is None else f", x = {s['x']:.4f}"
        lines.append(
            f"State {point}: p = {s['p'] / 100:.5g} bar, "
            f"T = {s['T'] - 273.15:.5g} C, h = {s['h']:.6g} kJ/kg, "
            f"s = {s['s']:.5g} kJ/(kg K){quality}"
        )

    return "\n".join(lines) + "\n\n" + format_energy(result)


def build_csv_rows(result):
    """Rows: (section, quantity, unit, value)."""

    sat_e, sat_c = result["sat_evap"], result["sat_cond"]

    rows = [
        ("Program", "Name", "", f"{APP_NAME} - {APP_SUBTITLE}"),
        ("Program", "Version", "", APP_VERSION),
        ("Program", "Author", "", APP_AUTHOR),
        ("Program", "Copyright", "", APP_COPYRIGHT),
        ("Program", "Credits", "", APP_CREDITS),
        ("Program", "Exported", "", f"{datetime.now():%Y-%m-%d %H:%M:%S}"),
        ("General", "Cycle", "", result["cycle_name"]),
        ("General", "Configuration", "", result["config"]),
        ("General", "Refrigerant (CoolProp name)", "", result["fluid"]),
        ("General", "Evaporating pressure", "bar", result["p_evap"] / 100.0),
        ("General", "Evaporating dew temperature", "C", sat_e["Tdew"] - 273.15),
        ("General", "Evaporating bubble temperature", "C", sat_e["Tbub"] - 273.15),
        ("General", "Condensing pressure", "bar", result["p_cond"] / 100.0),
        ("General", "Condensing dew temperature", "C", sat_c["Tdew"] - 273.15),
        ("General", "Condensing bubble temperature", "C", sat_c["Tbub"] - 273.15),
        ("General", "Superheat", "K", result["superheat"]),
        ("General", "Subcooling", "K", result["subcooling"]),
        ("General", "Compressor isentropic efficiency", "-", result["eta_comp"]),
    ]

    if result["p_inter"] is not None:
        rows.append(
            ("General", "Intermediate pressure", "bar", result["p_inter"] / 100.0)
        )

    if result["ihx_effectiveness"] is not None:
        rows.append(
            ("General", "Internal HX effectiveness", "-",
             result["ihx_effectiveness"])
        )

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
        ("Energy", "Compressor work", "kJ/kg", result["w"]),
        ("Energy", "Refrigerating effect", "kJ/kg", result["q_evap"]),
        ("Energy", "Condenser heat", "kJ/kg", result["q_cond"]),
        ("Energy", "COP cooling", "-", result["cop_cooling"]),
        ("Energy", "COP heating", "-", result["cop_heating"]),
        ("Energy", "Carnot COP cooling", "-", result["carnot_cooling"]),
        ("Energy", "Carnot COP heating", "-", result["carnot_heating"]),
        ("Energy", "Second-law efficiency", "-", result["second_law"]),
        ("Energy", "Overall pressure ratio", "-", result["pressure_ratio"]),
        ("Energy", "Volumetric capacity", "kJ/m3", result["volumetric_capacity"]),
    ]

    if result["q_ihx"] is not None:
        rows.append(("Energy", "Internal HX heat", "kJ/kg", result["q_ihx"]))

    if result["x_flash"] is not None:
        rows += [
            ("Energy", "Flash vapor fraction", "-", result["x_flash"]),
            ("Energy", "LP compressor work", "kJ/kg", result["w_lp"]),
            ("Energy", "HP compressor work", "kJ/kg", result["w_hp"]),
        ]

    power = result.get("power")

    if power:
        rows += [
            ("Power", "Evaporator mass flow", "kg/s", result["mass_flow"]),
            ("Power", "Condenser mass flow", "kg/s", result["mass_flow_total"]),
            ("Power", "Evaporator capacity", "kW", power["Q_evap"]),
            ("Power", "Condenser capacity", "kW", power["Q_cond"]),
            ("Power", "Compressor shaft power", "kW", power["P_shaft"]),
            ("Power", "Electric power", "kW",
             "" if power["P_electric"] is None else power["P_electric"]),
            ("Power", "Suction volume flow", "m3/h", power["V_suction"]),
        ]

    return rows



# ---------------------------------------------------------------------------
# Figure for the web page
# ---------------------------------------------------------------------------

def make_figure(result, fluid, dome, kind="p-h", show_isobars=True,
                figsize=(8, 5.5)):
    """p-h, T-s or h-s diagram of a solved cycle as a matplotlib Figure."""

    figure = Figure(figsize=figsize, dpi=100)
    axes = figure.add_subplot(111)
    axes.grid(True, which="both", alpha=0.4)

    draw_cycle(
        axes, result, fluid, dome, full=True, kind=kind,
        show_isobars=show_isobars,
    )

    if kind == "p-h":
        axes.set_xlabel("Specific enthalpy, kJ/kg")
        axes.set_ylabel("Pressure, bar (absolute, log scale)")
    elif kind == "h-s":
        axes.set_xlabel("Entropy, kJ/(kg K)")
        axes.set_ylabel("Specific enthalpy, kJ/kg")
    else:
        axes.set_xlabel("Entropy, kJ/(kg K)")
        axes.set_ylabel("Temperature, \u00b0C")

    axes.set_title(
        f"{result['cycle_name']}, {result['config']} "
        f"({result['fluid']}): {kind} diagram"
    )
    axes.legend(fontsize=9)

    figure.tight_layout(rect=[0, 0.03, 1, 1])
    figure.text(
        0.99, 0.008, DIAGRAM_SIGNATURE, ha="right", va="bottom",
        fontsize=7, color="gray",
    )

    return figure
