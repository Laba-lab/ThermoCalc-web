"""Ideal-gas process solver (no GUI code). Units: kPa, m3, K, kg, kJ."""

import math

import numpy as np

from .gases import get_state_properties


PROCESSES = [
    "Adiabatic",
    "Polytropic",
    "Isothermal",
    "Isobaric",
    "Isochoric",
]


REVERSIBILITY_OPTIONS = [
    "Reversible",
    "Non-reversible",
]


def parse_optional_float(value):
    """Convert an Entry text value to float, or return None if empty."""

    value = value.strip()

    if value == "":
        return None

    try:
        return float(value)
    except ValueError:
        raise ValueError(f"Invalid numeric value: '{value}'")


def validate_positive(value, name):
    """Ensure that a thermodynamic value is positive."""

    if value is not None and value <= 0:
        raise ValueError(f"{name} must be greater than zero.")


def calculate_mass(p_kpa, V_m3, T_k, R):
    """Calculate mass using pV = mRT."""

    if p_kpa is None or V_m3 is None or T_k is None:
        raise ValueError(
            "p1, T1, and V1 must be known to calculate mass."
        )

    return p_kpa * V_m3 / (R * T_k)


def get_theoretical_exponent(process_name, gamma):
    """Return the theoretical polytropic exponent for a process."""

    if process_name == "Adiabatic":
        return gamma

    elif process_name == "Isothermal":
        return 1.0

    elif process_name == "Isobaric":
        return 0.0

    elif process_name == "Isochoric":
        return math.inf

    else:
        return None


def solve_process(
    process_name,
    reversibility,
    p1,
    T1,
    V1,
    p2,
    T2,
    V2,
    gas,
    gas_id,
    n_input,
):
    """
    Solve an ideal-gas process between state 1 and state 2.

    Required inputs:
        p1, T1, V1
        plus exactly one of p2, T2, V2

    For isochoric, isothermal, and isobaric processes, the equal
    property is automatically recognized.

    n_input is only used for Polytropic and Non-reversible Adiabatic
    processes. The GUI disables and clears the n field in all other
    cases, so n_input is None there.
    """

    for value, name in [
        (p1, "p1"),
        (p2, "p2"),
        (T1, "T1"),
        (T2, "T2"),
        (V1, "V1"),
        (V2, "V2"),
    ]:
        validate_positive(value, name)

    # Automatic equality for constrained processes

    if process_name == "Isochoric":

        if V1 is None and V2 is not None:
            V1 = V2

        elif V2 is None and V1 is not None:
            V2 = V1

        elif V1 is not None and V2 is not None:
            if not math.isclose(V1, V2, rel_tol=1e-9):
                raise ValueError(
                    "For an isochoric process, V1 and V2 must be equal."
                )

    elif process_name == "Isothermal":

        if T1 is None and T2 is not None:
            T1 = T2

        elif T2 is None and T1 is not None:
            T2 = T1

        elif T1 is not None and T2 is not None:
            if not math.isclose(T1, T2, rel_tol=1e-9):
                raise ValueError(
                    "For an isothermal process, T1 and T2 must be equal."
                )

    elif process_name == "Isobaric":

        if p1 is None and p2 is not None:
            p1 = p2

        elif p2 is None and p1 is not None:
            p2 = p1

        elif p1 is not None and p2 is not None:
            if not math.isclose(p1, p2, rel_tol=1e-9):
                raise ValueError(
                    "For an isobaric process, p1 and p2 must be equal."
                )

    # Initial state must be fully defined

    if p1 is None or T1 is None or V1 is None:
        raise ValueError(
            "The initial state is not fully defined. "
            "Enter enough values so that p1, T1, and V1 can be determined."
        )

    # Determine required final-state input

    if process_name == "Isochoric":
        final_known = [
            value for value in [p2, T2] if value is not None
        ]

    elif process_name == "Isothermal":
        final_known = [
            value for value in [p2, V2] if value is not None
        ]

    elif process_name == "Isobaric":
        final_known = [
            value for value in [T2, V2] if value is not None
        ]

    else:
        final_known = [
            value for value in [p2, T2, V2] if value is not None
        ]

    if len(final_known) != 1:
        if process_name == "Isochoric":
            message = (
                "For an isochoric process, enter exactly one of "
                "p2 or T2. V2 is automatically equal to V1."
            )

        elif process_name == "Isothermal":
            message = (
                "For an isothermal process, enter exactly one of "
                "p2 or V2. T2 is automatically equal to T1."
            )

        elif process_name == "Isobaric":
            message = (
                "For an isobaric process, enter exactly one of "
                "T2 or V2. p2 is automatically equal to p1."
            )

        else:
            message = (
                "Enter exactly one final-state value: "
                "p2, T2, or V2."
            )

        raise ValueError(message)

    # Determine process exponent

    properties_1 = get_state_properties(gas, T1, p1)

    gamma_1 = properties_1["gamma"]

    if process_name == "Adiabatic":

        if reversibility == "Reversible":
            # Isentropic path: n equals gamma at state 1
            n = gamma_1

        elif reversibility == "Non-reversible":
            # The path is not isentropic, so the user must supply n
            if n_input is None:
                raise ValueError(
                    "For a non-reversible adiabatic process, enter a "
                    "polytropic exponent n different from gamma."
                )

            if n_input <= 0:
                raise ValueError(
                    "Polytropic exponent n must be greater than zero."
                )

            if math.isclose(n_input, gamma_1, rel_tol=1e-9):
                raise ValueError(
                    "For a non-reversible adiabatic process, n must be "
                    "different from gamma."
                )

            n = n_input

        else:
            raise ValueError(
                "Select either Reversible or Non-reversible."
            )

    elif process_name == "Polytropic":

        if n_input is None:
            raise ValueError("Enter the polytropic exponent n.")

        if n_input <= 0:
            raise ValueError(
                "Polytropic exponent n must be greater than zero."
            )

        n = n_input

    elif process_name == "Isothermal":
        n = 1.0

    elif process_name == "Isobaric":
        n = 0.0

    elif process_name == "Isochoric":
        n = math.inf

    else:
        raise ValueError(f"Unknown process: {process_name}")

    R = properties_1["R"]

    m = calculate_mass(p1, V1, T1, R)

    # Calculate final state

    if process_name == "Isobaric":

        p2 = p1

        if T2 is not None and V2 is None:
            V2 = V1 * T2 / T1

        elif V2 is not None and T2 is None:
            T2 = T1 * V2 / V1

    elif process_name == "Isochoric":

        V2 = V1

        if T2 is not None and p2 is None:
            p2 = p1 * T2 / T1

        elif p2 is not None and T2 is None:
            T2 = T1 * p2 / p1

    elif process_name == "Isothermal":

        T2 = T1

        if V2 is not None and p2 is None:
            p2 = p1 * V1 / V2

        elif p2 is not None and V2 is None:
            V2 = p1 * V1 / p2

    else:
        # Adiabatic or polytropic process

        if V2 is not None:
            p2 = p1 * (V1 / V2) ** n
            T2 = T1 * (V1 / V2) ** (n - 1.0)

        elif p2 is not None:
            V2 = V1 * (p1 / p2) ** (1.0 / n)
            T2 = T1 * (p2 / p1) ** ((n - 1.0) / n)

        elif T2 is not None:
            V2 = V1 * (T1 / T2) ** (1.0 / (n - 1.0))
            p2 = p1 * (V1 / V2) ** n

    for value, name in [
        (p2, "p2"),
        (T2, "T2"),
        (V2, "V2"),
    ]:
        validate_positive(value, name)

    T2_ideal_gas = p2 * V2 / (m * R)

    if not math.isclose(T2, T2_ideal_gas, rel_tol=1e-6):
        raise ValueError(
            "The entered values are not consistent with the ideal-gas "
            "equation and the selected process."
        )

    # PYroMat properties at both states

    properties_2 = get_state_properties(gas, T2, p2)

    cp_average = 0.5 * (
        properties_1["cp"] + properties_2["cp"]
    )

    cv_average = 0.5 * (
        properties_1["cv"] + properties_2["cv"]
    )

    delta_u = m * cv_average * (T2 - T1)
    delta_h = m * cp_average * (T2 - T1)

    if process_name == "Isochoric":
        W = 0.0

    elif process_name == "Isobaric":
        W = p1 * (V2 - V1)

    elif process_name == "Isothermal":
        W = p1 * V1 * math.log(V2 / V1)

    else:
        W = (p2 * V2 - p1 * V1) / (1.0 - n)

    if process_name == "Adiabatic":
        Q = 0.0
    else:
        Q = delta_u + W

    if process_name == "Adiabatic" and reversibility == "Reversible":
        delta_s = 0.0
    else:
        delta_s = properties_2["s"] - properties_1["s"]

    entropy_generation = (
        delta_s if process_name == "Adiabatic" else None
    )

    return {
        "process": process_name,
        "reversibility": reversibility,
        "gas_id": gas_id,
        "p1": p1,
        "p2": p2,
        "T1": T1,
        "T2": T2,
        "V1": V1,
        "V2": V2,
        "m": m,
        "n": n,
        "gamma_1": properties_1["gamma"],
        "gamma_2": properties_2["gamma"],
        "properties_1": properties_1,
        "properties_2": properties_2,
        "cp_average": cp_average,
        "cv_average": cv_average,
        "W": W,
        "Q": Q,
        "delta_u": delta_u,
        "delta_h": delta_h,
        "delta_s": delta_s,
        "entropy_generation": entropy_generation,
    }


def generate_process_data(result, number_of_points=300):
    """Generate intermediate values for process plots."""

    process_name = result["process"]
    reversibility = result["reversibility"]

    p1 = result["p1"]
    T1 = result["T1"]
    V1 = result["V1"]
    m = result["m"]
    n = result["n"]

    R = result["properties_1"]["R"]
    cv_average = result["cv_average"]

    V_values = np.linspace(V1, result["V2"], number_of_points)

    if process_name == "Isobaric":
        p_values = np.full_like(V_values, p1)
        T_values = p_values * V_values / (m * R)

    elif process_name == "Isochoric":
        V_values = np.full_like(V_values, V1)
        p_values = np.linspace(p1, result["p2"], number_of_points)
        T_values = p_values * V_values / (m * R)

    else:
        p_values = p1 * (V1 / V_values) ** n
        T_values = p_values * V_values / (m * R)

    if process_name == "Adiabatic" and reversibility == "Reversible":
        s_values = np.full_like(T_values, 0.0)

    else:
        s_values = (
            cv_average * np.log(T_values / T1)
            + R * np.log(V_values / V1)
        )

    return V_values, p_values, T_values, s_values
