"""Cycle definitions (Otto, Diesel, Sabathe, Brayton, Carnot, Stirling, Ericsson).

processes : (from point, to point, type)  type: adi | isoT | isobar | isochor
same      : (variable, [points]) values equal at these points, entered once
ratio     : (variable, numerator point, denominator point)
regen     : (heated process, cooling process) of the regenerator
nominal   : schematic (V, p) of every point, used only for the drawing
"""


def nominal_otto(k):
    r = 6.0
    V2 = 1 / r
    p2 = r ** k
    p3 = p2 * 2.5
    return {1: (1, 1), 2: (V2, p2), 3: (V2, p3), 4: (1, p3 / r ** k)}


def nominal_diesel(k):
    r = 10.0
    V2 = 1 / r
    p2 = r ** k
    V3 = V2 * 2.2
    return {1: (1, 1), 2: (V2, p2), 3: (V3, p2), 4: (1, p2 * V3 ** k)}


def nominal_sabathe(k):
    r = 10.0
    V2 = 1 / r
    p2 = r ** k
    p3 = p2 * 1.6
    V4 = V2 * 1.8
    return {
        1: (1, 1), 2: (V2, p2), 3: (V2, p3), 4: (V4, p3),
        5: (1, p3 * V4 ** k),
    }


def nominal_brayton(k):
    rp = 5.0
    V2 = rp ** (-1 / k)
    V3 = V2 * 2.2
    return {
        1: (1, 1), 2: (V2, rp), 3: (V3, rp),
        4: (V3 * rp ** (1 / k), 1),
    }


def nominal_carnot(k):
    V2 = 2 ** (-1 / (k - 1))
    V3 = V2 * 2
    V4 = V3 * 2 ** (1 / (k - 1))
    return {
        1: (1, 1), 2: (V2, 2 / V2), 3: (V3, 2 / V3), 4: (V4, 1 / V4),
    }


def nominal_stirling(k):
    return {1: (3, 1 / 3), 2: (1, 1), 3: (1, 2), 4: (3, 2 / 3)}


def nominal_ericsson(k):
    return {1: (1, 1), 2: (1 / 3, 3), 3: (2 / 3, 3), 4: (2, 1)}


CYCLES = {
    "Otto": {
        "points": [1, 2, 3, 4],
        "processes": [
            (1, 2, "adi"), (2, 3, "isochor"),
            (3, 4, "adi"), (4, 1, "isochor"),
        ],
        "same": [("V", [2, 3]), ("V", [1, 4])],
        "ratio": ("V", 1, 2),
        "nominal": nominal_otto,
    },
    "Diesel": {
        "points": [1, 2, 3, 4],
        "processes": [
            (1, 2, "adi"), (2, 3, "isobar"),
            (3, 4, "adi"), (4, 1, "isochor"),
        ],
        "same": [("p", [2, 3]), ("V", [1, 4])],
        "ratio": ("V", 1, 2),
        "nominal": nominal_diesel,
    },
    "Sabathe (dual)": {
        "points": [1, 2, 3, 4, 5],
        "processes": [
            (1, 2, "adi"), (2, 3, "isochor"), (3, 4, "isobar"),
            (4, 5, "adi"), (5, 1, "isochor"),
        ],
        "same": [("V", [2, 3]), ("p", [3, 4]), ("V", [1, 5])],
        "ratio": ("V", 1, 2),
        "nominal": nominal_sabathe,
    },
    "Brayton (Joule)": {
        "points": [1, 2, 3, 4],
        "processes": [
            (1, 2, "adi"), (2, 3, "isobar"),
            (3, 4, "adi"), (4, 1, "isobar"),
        ],
        "same": [("p", [2, 3]), ("p", [1, 4])],
        "ratio": ("p", 2, 1),
        "nominal": nominal_brayton,
    },
    "Carnot": {
        "points": [1, 2, 3, 4],
        "processes": [
            (1, 2, "adi"), (2, 3, "isoT"),
            (3, 4, "adi"), (4, 1, "isoT"),
        ],
        "same": [("T", [2, 3]), ("T", [1, 4])],
        "ratio": ("V", 1, 2),
        "nominal": nominal_carnot,
    },
    "Stirling": {
        "points": [1, 2, 3, 4],
        "processes": [
            (1, 2, "isoT"), (2, 3, "isochor"),
            (3, 4, "isoT"), (4, 1, "isochor"),
        ],
        "same": [
            ("T", [1, 2]), ("V", [2, 3]), ("T", [3, 4]), ("V", [4, 1]),
        ],
        "ratio": ("V", 1, 2),
        "regen": ((2, 3), (4, 1)),
        "nominal": nominal_stirling,
    },
    "Ericsson": {
        "points": [1, 2, 3, 4],
        "processes": [
            (1, 2, "isoT"), (2, 3, "isobar"),
            (3, 4, "isoT"), (4, 1, "isobar"),
        ],
        "same": [
            ("T", [1, 2]), ("p", [2, 3]), ("T", [3, 4]), ("p", [4, 1]),
        ],
        "ratio": ("V", 1, 2),
        "regen": ((2, 3), (4, 1)),
        "nominal": nominal_ericsson,
    },
}


CYCLE_NAMES = list(CYCLES)


PROCESS_NAMES = {
    "adi": "adiabatic",
    "isoT": "isothermal",
    "isobar": "isobaric",
    "isochor": "isochoric",
}
