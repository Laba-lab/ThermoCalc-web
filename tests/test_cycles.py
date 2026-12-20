import math

import pytest

from thermocalc.cycle_plots import make_cycle_figure
from thermocalc.cycle_report import build_cycle_csv_rows, format_cycle_report
from thermocalc.cycle_solver import (
    calculate_cycle,
    result_cycle_data,
    schematic_cycle_data,
    solve_cycle,
)
from thermocalc.cycles import CYCLE_NAMES, CYCLES

K = 1.4
R = 0.287
P1, V1, T1 = 100.0, 1.0e-3, 300.0   # kPa, m3, K


def base(**extra):
    known = {("p", 1): P1, ("V", 1): V1, ("T", 1): T1}
    known.update(extra)
    return known


def run(name, known, **kwargs):
    return calculate_cycle(name, "stub", K, R, known, **kwargs)


def test_otto_efficiency():
    r = run("Otto", base(**{}) | {("T", 3): 1800.0}, ratio=8.0)
    assert r["energy"]["eta"] == pytest.approx(1 - 8.0 ** (1 - K))


def test_diesel_efficiency():
    r_c, rc = 18.0, 2.0
    v2 = V1 / r_c
    r = run("Diesel", base(**{}) | {("V", 3): rc * v2}, ratio=r_c)
    expected = 1 - (1 / r_c ** (K - 1)) * (rc ** K - 1) / (K * (rc - 1))
    assert r["energy"]["eta"] == pytest.approx(expected)


def test_sabathe_efficiency():
    r_c, alpha, beta = 10.0, 1.5, 1.5
    p2 = P1 * r_c ** K
    v2 = V1 / r_c
    known = base(**{}) | {("p", 3): alpha * p2, ("V", 4): beta * v2}
    r = run("Sabathe (dual)", known, ratio=r_c)
    expected = 1 - (1 / r_c ** (K - 1)) * (alpha * beta ** K - 1) / (
        (alpha - 1) + K * alpha * (beta - 1))
    assert r["energy"]["eta"] == pytest.approx(expected)


def test_brayton_efficiency():
    rp = 10.0
    r = run("Brayton (Joule)", base(**{}) | {("T", 3): 1400.0}, ratio=rp)
    assert r["energy"]["eta"] == pytest.approx(1 - rp ** ((1 - K) / K))


def test_carnot_efficiency():
    v2_guess = V1 * (T1 / 600.0) ** (1 / (K - 1))
    r = run("Carnot", base(**{}) | {("T", 2): 600.0, ("V", 3): 2 * v2_guess})
    assert r["energy"]["eta"] == pytest.approx(1 - T1 / 600.0)


def test_stirling_with_ideal_regenerator_equals_carnot():
    known = base(**{}) | {("T", 3): 900.0}
    r = run("Stirling", known, ratio=4.0, effectiveness=1.0)
    assert r["energy"]["eta"] == pytest.approx(1 - T1 / 900.0)


def test_stirling_without_regenerator_is_less_efficient():
    known = base(**{}) | {("T", 3): 900.0}
    r = run("Stirling", known, ratio=4.0, effectiveness=0.0)
    assert 0 < r["energy"]["eta"] < 1 - T1 / 900.0


def test_ericsson_with_ideal_regenerator_equals_carnot():
    known = base(**{}) | {("p", 2): 4 * P1, ("T", 3): 900.0}
    r = run("Ericsson", known, effectiveness=1.0)
    assert r["energy"]["eta"] == pytest.approx(1 - T1 / 900.0)


@pytest.mark.parametrize("name", CYCLE_NAMES)
def test_energy_balance_closes(name):
    known = {
        "Otto": {("T", 3): 1800.0},
        "Diesel": {("V", 3): 2 * V1 / 18.0},
        "Sabathe (dual)": {("p", 3): 1.5 * P1 * 10.0 ** K, ("V", 4): 1.5 * V1 / 10.0},
        "Brayton (Joule)": {("T", 3): 1400.0},
        "Carnot": {("T", 2): 600.0, ("V", 3): 2 * V1 * (T1 / 600.0) ** (1 / (K - 1))},
        "Stirling": {("T", 3): 900.0},
        "Ericsson": {("p", 2): 4 * P1, ("T", 3): 900.0},
    }[name]
    ratio = {"Otto": 8.0, "Diesel": 18.0, "Sabathe (dual)": 10.0,
             "Brayton (Joule)": 10.0, "Stirling": 4.0}.get(name)
    r = run(name, {**base(), **known}, ratio=ratio)
    e = r["energy"]
    assert e["dS_sum"] == pytest.approx(0.0, abs=1e-9)
    assert e["W_net"] == pytest.approx(sum(p["Q"] for p in e["processes"]))
    assert make_cycle_figure(name, *result_cycle_data(CYCLES[name], r),
                             "p-V", True).axes
    assert make_cycle_figure(name, *schematic_cycle_data(CYCLES[name], K),
                             "T-s", False).axes
    assert "W_net" in format_cycle_report(r)
    assert all(len(row) == 4 for row in build_cycle_csv_rows(r))


def test_not_enough_values():
    with pytest.raises(ValueError, match="Not enough known values"):
        run("Otto", base(**{}), ratio=8.0)


def test_inconsistent_values():
    with pytest.raises(ValueError, match="not consistent"):
        run("Otto", base(**{}) | {("V", 2): 2.0e-4, ("T", 3): 1800.0}, ratio=8.0)


def test_ratio_must_exceed_one():
    with pytest.raises(ValueError, match="greater than 1"):
        run("Otto", base(**{}) | {("T", 3): 1800.0}, ratio=0.9)


def test_power_from_mass_flow():
    r = run("Otto", base(**{}) | {("T", 3): 1800.0}, ratio=8.0, mass_flow=0.1)
    rate = 0.1 / r["energy"]["m"]
    assert r["power"]["P_net"] == pytest.approx(r["energy"]["W_net"] * rate)
    assert r["power"]["generated"]


def test_mismatched_flows_rejected():
    with pytest.raises(ValueError, match="do not match"):
        run("Otto", base(**{}) | {("T", 3): 1800.0}, ratio=8.0,
            mass_flow=0.1, volume_flow=1.0)


def test_unknown_cycle():
    with pytest.raises(ValueError):
        run("Atkinson", base(**{}))


def test_solve_cycle_returns_all_points():
    states, C = solve_cycle(CYCLES["Otto"], base(**{}) | {("T", 3): 1800.0}, K, R, ratio=8.0)
    assert set(states) == {1, 2, 3, 4}
    assert C == pytest.approx(P1 * V1 / T1)
