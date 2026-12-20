"""Diagrams as matplotlib Figure objects (no Tkinter, no pyplot)."""

from matplotlib.figure import Figure

from .meta import DIAGRAM_SIGNATURE
from .processes import generate_process_data

PLOT_TYPES = ["p-V", "T-V", "p-T", "T-s"]


def make_figure(result, plot_type, figsize=(7, 5)):
    """Build a p-V, T-V, p-T or T-s diagram for a solve_process() result."""

    V, p, T, s = generate_process_data(result)
    V = V * 1.0e6      # cm3
    p = p / 100.0      # bar

    series = {
        "p-V": (V, p, "Volume, cm3", "Pressure, bar"),
        "T-V": (V, T, "Volume, cm3", "Temperature, K"),
        "p-T": (p, T, "Pressure, bar", "Temperature, K"),
        "T-s": (s, T, "Entropy, kJ/(kg K)", "Temperature, K"),
    }

    if plot_type not in series:
        raise ValueError(f"Unknown diagram type: {plot_type}")

    x, y, x_label, y_label = series[plot_type]

    figure = Figure(figsize=figsize, dpi=100)
    axes = figure.add_subplot(111)
    axes.grid(True)

    axes.plot(x, y, linewidth=2.5, label=result["process"])

    if plot_type == "p-V" and result["V1"] != result["V2"]:
        axes.fill_between(x, y, 0, alpha=0.18, label="Boundary work area")

    axes.scatter([x[0], x[-1]], [y[0], y[-1]], color="red", s=60, zorder=6)
    axes.annotate("1", (x[0], y[0]), xytext=(8, 8),
                  textcoords="offset points", fontweight="bold")
    axes.annotate("2", (x[-1], y[-1]), xytext=(8, 8),
                  textcoords="offset points", fontweight="bold")

    axes.set_xlabel(x_label)
    axes.set_ylabel(y_label)
    axes.set_title(f"{plot_type} diagram")
    axes.legend()

    figure.tight_layout(rect=[0, 0.03, 1, 1])
    figure.text(0.99, 0.008, DIAGRAM_SIGNATURE, ha="right", va="bottom",
                fontsize=7, color="gray")

    return figure
