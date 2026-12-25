"""Simplified (schematic) p-V and T-s diagrams of a process (no GUI code)."""

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch

from .meta import DIAGRAM_SIGNATURE

SMALL_LABELS = {"p-V": ("V", "p"), "T-s": ("s", "T")}

# Simplified diagrams: normalized ideal gas (R = 1, p1 = V1 = T1 = 1)
EXPANSION_RATIO = 2.0
DEFAULT_POLYTROPIC_N = 1.3


def schematic_exponent(process, reversibility, gamma, n_user=None):
    """Exponent n of p V^n = constant for the simplified diagram."""

    if process == "Adiabatic":
        if reversibility == "Reversible":
            return gamma

        # Non-reversible adiabatic: the user value, or a typical value
        # between 1 and gamma (entropy is generated)
        return n_user if n_user is not None else 0.5 * (1.0 + gamma)

    if process == "Polytropic":
        return n_user if n_user is not None else DEFAULT_POLYTROPIC_N

    if process == "Isothermal":
        return 1.0

    if process == "Isobaric":
        return 0.0

    if process == "Isochoric":
        return None

    raise ValueError(f"Unknown process: {process}")


def schematic_process_data(process, reversibility, gamma, n_user=None,
                           points=60):
    """
    Simplified process from state 1 to state 2 (normalized units).

    Returns arrays V, p, T, s (s in units of R). Isochoric: p doubles.
    Other processes: V doubles. s = ln(T) / (gamma - 1) + ln(V).
    """

    n = schematic_exponent(process, reversibility, gamma, n_user)

    if n is None:
        V = np.ones(points)
        p = np.linspace(1.0, EXPANSION_RATIO, points)
    else:
        V = np.linspace(1.0, EXPANSION_RATIO, points)
        p = V ** (-n)

    T = p * V
    s = np.log(T) / (gamma - 1.0) + np.log(V)

    if process == "Adiabatic" and reversibility == "Reversible":
        s = np.zeros(points)

    return {"V": V, "p": p, "T": T, "s": s}


def style_small_axes(ax, diagram, background):
    """Empty axes for the small diagrams (no ticks, L-shaped frame)."""

    ax.clear()
    ax.set_facecolor(background)

    for side in ("top", "right"):
        ax.spines[side].set_visible(False)

    x_label, y_label = SMALL_LABELS[diagram]

    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel(x_label, fontsize=8, loc="right", labelpad=5)
    ax.set_ylabel(y_label, fontsize=8, loc="top", rotation=0, labelpad=10)


def draw_small_process(ax, data, diagram):
    """Draw the simplified process: line, direction arrow, points 1 and 2."""

    if diagram == "p-V":
        x, y = data["V"], data["p"]
    else:
        x, y = data["s"], data["T"]

    ax.plot(x, y, color="black", linewidth=1.3)

    middle = len(x) // 2

    ax.add_patch(
        FancyArrowPatch(
            (x[middle - 1], y[middle - 1]),
            (x[middle + 1], y[middle + 1]),
            arrowstyle="-|>",
            mutation_scale=12,
            color="black",
            zorder=5,
        )
    )

    ends = ((1, 0, -1), (2, -1, 0))

    for number, index, other in ends:
        ax.plot(x[index], y[index], "o", color="black", markersize=3)
        ax.annotate(
            str(number),
            (x[index], y[index]),
            fontsize=9,
            xytext=(
                8 if x[index] >= x[other] else -14,
                6 if y[index] >= y[other] else -14,
            ),
            textcoords="offset points",
        )

    ax.margins(0.20)


def exponent_note(process):
    """Short text about the exponent n of a process."""

    return {
        "Adiabatic": "n = gamma (reversible adiabatic)",
        "Polytropic": "n = user-defined",
        "Isothermal": "n = 1",
        "Isobaric": "n = 0",
        "Isochoric": "n = infinity",
    }.get(process, "n = ---")


def make_small_figure(data, diagram, figsize=(4.2, 3.0)):
    """One simplified diagram as a matplotlib Figure (for the web page)."""

    figure = Figure(figsize=figsize, dpi=100)
    axes = figure.add_subplot(111)

    style_small_axes(axes, diagram, "white")
    draw_small_process(axes, data, diagram)

    figure.tight_layout()
    return figure
