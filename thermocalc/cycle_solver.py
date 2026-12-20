"""Cycle solver (no GUI code). Units: kPa, m3, K, kg, kJ."""

import math

import numpy as np

from .cycles import CYCLES


def variable_owners(cycle):
    """(variable, point) -> first point of its group of equal values."""

    owner = {}

    for variable, points in cycle["same"]:
        for point in points:
            owner[(variable, point)] = points[0]

    return owner


def describe_variable(cycle, key):
    """Readable name of a solver variable, for example 'V2 = V3'."""

    variable, point = key

    if variable == "C":
        return "mass m"

    for var, points in cycle["same"]:
        if var == variable and points[0] == point:
            return " = ".join(f"{var}{p}" for p in points)

    return f"{variable}{point}"


def ratio_label(cycle):
    """Name of the ratio of a cycle (compression or pressure ratio)."""

    variable, numerator, denominator = cycle["ratio"]

    if variable == "p":
        return f"Pressure ratio p{numerator}/p{denominator}"

    return f"Compression ratio V{numerator}/V{denominator}"


def ratio_value(cycle, states):
    """Ratio of a cycle calculated from the solved states."""

    variable, numerator, denominator = cycle["ratio"]

    return states[numerator][variable] / states[denominator][variable]


def solve_cycle(cycle, known, k, R, mass=None, ratio=None):
    """
    Solve all state points of a cycle.

    known: {(variable, point): value}  in kPa, m3, K
    All relations are linear in logarithms:
        state:      ln p + ln V - ln T - ln(mR) = 0
        adiabatic:  ln p_i - ln p_j + k (ln V_i - ln V_j) = 0
        ratio:      ln x_a - ln x_b = ln r      (optional)
    Equal values (isobaric, isochoric, isothermal) are merged variables.
    """

    owner = variable_owners(cycle)

    def key(variable, point):
        return (variable, owner.get((variable, point), point))

    keys = []

    for point in cycle["points"]:
        for variable in "pVT":
            item = key(variable, point)
            if item not in keys:
                keys.append(item)

    keys.append(("C", 0))
    index = {item: i for i, item in enumerate(keys)}

    rows = []
    consts = []

    for point in cycle["points"]:
        row = np.zeros(len(keys))
        row[index[key("p", point)]] += 1
        row[index[key("V", point)]] += 1
        row[index[key("T", point)]] -= 1
        row[index[("C", 0)]] -= 1
        rows.append(row)
        consts.append(0.0)

    for start, end, kind in cycle["processes"]:
        if kind == "adi":
            row = np.zeros(len(keys))
            row[index[key("p", start)]] += 1
            row[index[key("p", end)]] -= 1
            row[index[key("V", start)]] += k
            row[index[key("V", end)]] -= k
            rows.append(row)
            consts.append(0.0)

    if ratio is not None:
        variable, numerator, denominator = cycle["ratio"]
        row = np.zeros(len(keys))
        row[index[key(variable, numerator)]] += 1
        row[index[key(variable, denominator)]] -= 1
        rows.append(row)
        consts.append(math.log(ratio))

    A = np.array(rows)
    b = np.array(consts)

    known_logs = {}

    for (variable, point), value in known.items():
        known_logs[key(variable, point)] = math.log(value)

    if mass is not None:
        known_logs[("C", 0)] = math.log(mass * R)

    known_index = [index[item] for item in known_logs]
    unknown_index = [i for i in range(len(keys)) if i not in known_index]

    known_values = np.array([known_logs[keys[i]] for i in known_index])

    rhs = (
        b - (A[:, known_index] @ known_values)
        if known_index else b.copy()
    )

    M = A[:, unknown_index]

    solution, _, _, _ = np.linalg.lstsq(M, rhs, rcond=None)

    if np.linalg.norm(M @ solution - rhs) > 1e-6:
        raise ValueError(
            "The entered values are not consistent with the ideal-gas "
            "law and the processes of this cycle."
        )

    _, singular, vt = np.linalg.svd(M)
    rank = int((singular > 1e-9).sum())
    null_space = vt[rank:].T

    undetermined = []

    for n, i in enumerate(unknown_index):
        if null_space.shape[1] and np.abs(null_space[n]).max() > 1e-7:
            undetermined.append(keys[i])

    if undetermined:
        names = ", ".join(
            describe_variable(cycle, item) for item in undetermined
        )
        raise ValueError(
            f"Not enough known values. At least {null_space.shape[1]} more "
            f"independent value(s) must be entered.\n\n"
            f"Still undetermined: {names}"
        )

    logs = np.zeros(len(keys))

    for i, value in zip(known_index, known_values):
        logs[i] = value

    for n, i in enumerate(unknown_index):
        logs[i] = solution[n]

    values = {item: math.exp(logs[index[item]]) for item in keys}

    states = {
        point: {v: values[key(v, point)] for v in "pVT"}
        for point in cycle["points"]
    }

    return states, values[("C", 0)]


def state_entropies(states, m, k, R, first_point):
    """Specific entropy of every state relative to the first point."""

    cv = R / (k - 1.0)

    def s_of(state):
        return cv * math.log(state["T"]) + R * math.log(state["V"] / m)

    reference = s_of(states[first_point])

    return {point: s_of(state) - reference for point, state in states.items()}


def cycle_energy(cycle, states, C, k, R, effectiveness=0.0):
    """W, Q, dU, dH, dS of every process and the cycle totals."""

    m = C / R
    cv = R / (k - 1.0)
    cp = k * cv

    processes = []

    for start, end, kind in cycle["processes"]:
        A = states[start]
        B = states[end]

        dU = m * cv * (B["T"] - A["T"])
        dH = m * cp * (B["T"] - A["T"])

        if kind == "isochor":
            W = 0.0
        elif kind == "isobar":
            W = A["p"] * (B["V"] - A["V"])
        elif kind == "isoT":
            W = A["p"] * A["V"] * math.log(B["V"] / A["V"])
        else:
            W = (B["p"] * B["V"] - A["p"] * A["V"]) / (1.0 - k)

        Q = 0.0 if kind == "adi" else dU + W

        dS = m * (
            cv * math.log(B["T"] / A["T"])
            + R * math.log(B["V"] / A["V"])
        )

        processes.append({
            "start": start, "end": end, "kind": kind,
            "W": W, "Q": Q, "dU": dU, "dH": dH, "dS": dS,
        })

    W_net = sum(p["W"] for p in processes)
    Q_in = sum(p["Q"] for p in processes if p["Q"] > 0)
    Q_out = sum(p["Q"] for p in processes if p["Q"] < 0)

    # Regenerator: heat taken from the cooling process is returned to
    # the heating process instead of being exchanged with the surroundings
    regen = cycle.get("regen")
    Q_regen = 0.0

    if regen:
        heating = next(
            p for p in processes if (p["start"], p["end"]) == regen[0]
        )
        cooling = next(
            p for p in processes if (p["start"], p["end"]) == regen[1]
        )

        available = min(heating["Q"], -cooling["Q"])
        Q_regen = effectiveness * max(available, 0.0)

        Q_in -= Q_regen
        Q_out += Q_regen

    volumes = [s["V"] for s in states.values()]
    swept = max(volumes) - min(volumes)

    return {
        "m": m,
        "processes": processes,
        "W_net": W_net,
        "Q_in": Q_in,
        "Q_out": Q_out,
        "has_regen": bool(regen),
        "effectiveness": effectiveness,
        "Q_regen": Q_regen,
        "eta": W_net / Q_in if Q_in > 0 else float("nan"),
        "mep": W_net / swept if swept > 0 else float("nan"),
        "dS_sum": sum(p["dS"] for p in processes),
    }


def cycle_power(cycle, states, energy, R, mass_flow=None, volume_flow=None):
    """
    Power and heat rates from a mass flow (kg/s) and/or a volumetric flow
    at point 1 (m3/h). Returns None if no flow is given.
    """

    if mass_flow is None and volume_flow is None:
        return None

    first = states[cycle["points"][0]]

    # Density at point 1: kPa / (kJ/(kg K) * K) = kg/m3
    rho1 = first["p"] / (R * first["T"])

    if volume_flow is not None:
        mass_from_volume = rho1 * volume_flow / 3600.0

        if mass_flow is None:
            mass_flow = mass_from_volume
        elif abs(mass_flow - mass_from_volume) > 0.005 * mass_from_volume:
            raise ValueError(
                "Mass flow and volumetric flow do not match.\n\n"
                f"Density at point 1 is {rho1:.5g} kg/m3, so "
                f"{volume_flow:.6g} m3/h equals {mass_from_volume:.6g} kg/s, "
                f"not {mass_flow:.6g} kg/s."
            )

    volume_flow = mass_flow / rho1 * 3600.0

    # Cycles per second of the fluid mass m
    rate = mass_flow / energy["m"]

    work_positive = sum(p["W"] for p in energy["processes"] if p["W"] > 0)
    work_negative = sum(p["W"] for p in energy["processes"] if p["W"] < 0)

    return {
        "mass_flow": mass_flow,
        "volume_flow": volume_flow,
        "rho1": rho1,
        "P_net": energy["W_net"] * rate,
        "P_exp": work_positive * rate,
        "P_comp": work_negative * rate,
        "Q_in": energy["Q_in"] * rate,
        "Q_out": energy["Q_out"] * rate,
        "generated": energy["W_net"] >= 0,
    }


def process_curve(Va, pa, Vb, pb, kind, k, number=60):
    """Points of one process between two states."""

    if kind == "isochor":
        return np.full(number, Va), np.linspace(pa, pb, number)

    V = np.linspace(Va, Vb, number)

    if kind == "isobar":
        p = np.full(number, pa)
    elif kind == "isoT":
        p = pa * Va / V
    else:
        p = pa * (Va / V) ** k

    return V, p


def schematic_cycle_data(cycle, k):
    """
    Curves and points of a cycle in schematic units, for p-V and T-s.

    Ideal gas with R = 1 and cv = 1/(k-1):
        T = p V,   s = cv ln T + R ln V
    """

    nominal = cycle["nominal"](k)
    cv = 1.0 / (k - 1.0)

    def to_T_s(V, p):
        T = p * V
        s = cv * np.log(T) + np.log(V)
        return T, s

    curves = []

    for start, end, kind in cycle["processes"]:
        Va, pa = nominal[start]
        Vb, pb = nominal[end]

        V, p = process_curve(Va, pa, Vb, pb, kind, k)
        T, s = to_T_s(V, p)

        curves.append({
            "start": start, "end": end, "kind": kind,
            "V": V, "p": p, "T": T, "s": s,
        })

    points = {}

    for number, (V, p) in nominal.items():
        T, s = to_T_s(np.array(V), np.array(p))
        points[number] = {
            "V": float(V), "p": float(p), "T": float(T), "s": float(s),
        }

    return curves, points


def result_cycle_data(cycle, result):
    """Curves and points of the calculated cycle (bar, cm3, K, kJ/(kg K))."""

    states = result["states"]
    k = result["k"]
    R = result["R"]
    C = result["C"]
    m = result["energy"]["m"]
    cv = R / (k - 1.0)

    first = cycle["points"][0]
    s_ref = cv * math.log(states[first]["T"]) + R * math.log(
        states[first]["V"] / m
    )

    curves = []

    for start, end, kind in cycle["processes"]:
        A = states[start]
        B = states[end]

        V, p = process_curve(A["V"], A["p"], B["V"], B["p"], kind, k, 120)
        T = p * V / C
        s = cv * np.log(T) + R * np.log(V / m) - s_ref

        curves.append({
            "start": start, "end": end, "kind": kind,
            "V": V * 1.0e6, "p": p / 100.0, "T": T, "s": s,
        })

    points = {
        point: {
            "V": state["V"] * 1.0e6,
            "p": state["p"] / 100.0,
            "T": state["T"],
            "s": result["s"][point],
        }
        for point, state in states.items()
    }

    return curves, points

def calculate_cycle(cycle_name, gas_id, k, R, known, mass=None, ratio=None,
                    effectiveness=0.0, mass_flow=None, volume_flow=None):
    """
    Solve a cycle and collect everything the report and diagrams need.

    known: {(variable, point): value} in kPa, m3, K (same as solve_cycle).
    Mirrors the calculate() method of ThermoCycleCalc v1.6, without the GUI.
    """

    if cycle_name not in CYCLES:
        raise ValueError(f"Unknown cycle: {cycle_name}")

    cycle = CYCLES[cycle_name]

    for (variable, point), value in known.items():
        if value <= 0:
            raise ValueError(f"{variable}{point} must be greater than zero.")

    if mass is not None and mass <= 0:
        raise ValueError("Mass must be greater than zero.")

    if ratio is not None and ratio <= 1.0:
        raise ValueError(f"{ratio_label(cycle)} must be greater than 1.")

    if not 0.0 <= effectiveness <= 1.0:
        raise ValueError("Regenerator effectiveness must be between 0 and 100 %.")

    if mass_flow is not None and mass_flow <= 0:
        raise ValueError("Mass flow must be greater than zero.")

    if volume_flow is not None and volume_flow <= 0:
        raise ValueError("Volumetric flow must be greater than zero.")

    if not known and mass is None and ratio is None:
        raise ValueError("Enter the known state values first.")

    states, C = solve_cycle(cycle, known, k, R, mass, ratio)
    energy = cycle_energy(cycle, states, C, k, R, effectiveness)

    result = {
        "gas_id": gas_id,
        "cycle_name": cycle_name,
        "k": k,
        "R": R,
        "C": C,
        "states": states,
        "energy": energy,
        "ratio_label": ratio_label(cycle),
        "ratio": ratio_value(cycle, states),
    }

    result["s"] = state_entropies(states, energy["m"], k, R, cycle["points"][0])
    result["power"] = cycle_power(
        cycle, states, energy, R, mass_flow, volume_flow
    )

    return result
