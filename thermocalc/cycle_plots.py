"""Cycle diagrams as matplotlib Figure objects (no Tkinter, no pyplot)."""

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import FancyArrowPatch

from .cycles import PROCESS_NAMES
from .meta import CYCLE_DIAGRAM_SIGNATURE as DIAGRAM_SIGNATURE


AXIS_KEYS = {"p-V": ("V", "p"), "T-s": ("s", "T")}

FULL_LABELS = {
    "p-V": ("Volume (schematic)", "Pressure (schematic)"),
    "T-s": ("Entropy (schematic)", "Temperature (schematic)"),
}

REAL_LABELS = {
    "p-V": ("Volume, cm3", "Pressure, bar"),
    "T-s": ("Entropy relative to state 1, kJ/(kg K)", "Temperature, K"),
}

LINE_COLORS = [
    "tab:blue", "tab:green", "tab:orange", "tab:red", "tab:purple",
]


def draw_cycle_on_axes(ax, curves, points, diagram, full=False):
    """
    Draw one cycle diagram.
    full=False: simple black drawing for the main window.
    full=True : coloured processes, direction arrows, legend and
                the enclosed area, for the full-size window.
    """

    x_key, y_key = AXIS_KEYS[diagram]

    all_x = []
    all_y = []

    for index, curve in enumerate(curves):
        x = curve[x_key]
        y = curve[y_key]

        all_x.extend(x)
        all_y.extend(y)

        if not full:
            ax.plot(x, y, color="black", linewidth=1.3)
            continue

        color = LINE_COLORS[index % len(LINE_COLORS)]

        ax.plot(
            x, y,
            linewidth=2.5,
            color=color,
            label=(
                f"{curve['start']}-{curve['end']} "
                f"{PROCESS_NAMES[curve['kind']]}"
            ),
        )

        middle = len(x) // 2

        ax.add_patch(
            FancyArrowPatch(
                (x[middle - 1], y[middle - 1]),
                (x[middle + 1], y[middle + 1]),
                arrowstyle="-|>",
                mutation_scale=20,
                color=color,
                zorder=5,
            )
        )

    if full:
        # Enclosed area = net work (p-V) or net heat (T-s)
        ax.fill(all_x, all_y, color="tab:blue", alpha=0.12)

    center_x = np.mean([d[x_key] for d in points.values()])
    center_y = np.mean([d[y_key] for d in points.values()])

    for number, data in points.items():
        x = data[x_key]
        y = data[y_key]

        if full:
            ax.scatter([x], [y], color="red", s=60, zorder=6)
        else:
            ax.plot(x, y, "o", color="black", markersize=3)

        ax.annotate(
            str(number),
            (x, y),
            fontsize=12 if full else 9,
            fontweight="bold" if full else "normal",
            xytext=(11 if x >= center_x else -17,
                    8 if y >= center_y else -18),
            textcoords="offset points",
        )

    ax.margins(0.15 if full else 0.20)


def make_cycle_figure(cycle_name, curves, points, diagram, real, figsize=(6, 4.5)):
    """Full diagram (p-V or T-s), schematic or with calculated values."""

    figure = Figure(figsize=figsize, dpi=100)
    axes = figure.add_subplot(111)

    draw_cycle_on_axes(axes, curves, points, diagram, full=True)

    if real:
        x_label, y_label = REAL_LABELS[diagram]
        axes.grid(True)
    else:
        x_label, y_label = FULL_LABELS[diagram]
        axes.set_xticks([])
        axes.set_yticks([])

    axes.set_xlabel(x_label)
    axes.set_ylabel(y_label)
    axes.set_title(f"{cycle_name} cycle: {diagram} diagram")
    axes.legend(fontsize=9)

    figure.tight_layout(rect=[0, 0.03, 1, 1])
    figure.text(0.99, 0.008, DIAGRAM_SIGNATURE, ha="right", va="bottom",
                fontsize=7, color="gray")

    return figure
