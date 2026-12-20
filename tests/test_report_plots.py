import pytest

from thermocalc.plots import PLOT_TYPES, make_figure
from thermocalc.processes import solve_process
from thermocalc.report import build_csv_rows, format_report


@pytest.fixture
def result(gas, base):
    args = dict(base)
    args["V2"] = 2.0e-3
    return solve_process(process_name="Isothermal", gas=gas, **args)


def test_format_report_contains_energy_results(result):
    text = format_report(result)
    assert "Energy results:" in text
    assert "W  =" in text


def test_csv_rows_have_four_columns(result):
    rows = build_csv_rows(result)
    assert all(len(row) == 4 for row in rows)
    assert any(row[1] == "Work W" for row in rows)


@pytest.mark.parametrize("plot_type", PLOT_TYPES)
def test_figures_build(result, plot_type):
    assert make_figure(result, plot_type).axes


def test_unknown_plot_type(result):
    with pytest.raises(ValueError):
        make_figure(result, "h-s")
