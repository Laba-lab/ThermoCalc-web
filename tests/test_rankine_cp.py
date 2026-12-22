import pytest

import thermocalc.rankine_cp as rankine_module
from thermocalc.rankine_cp import (
    build_csv_rows, format_report, make_figure, solve_rankine,
)

PB, PC, T3 = 3000.0, 7.5, 623.15   # kPa, kPa, K (350 C)


def solve(steam, **kwargs):
    args = dict(p_boiler=PB, p_condenser=PC, T_turbine_in=T3)
    args.update(kwargs)
    result = solve_rankine(steam, **args)
    result["cycle_name"] = "Rankine with reheat" if args.get("reheat") else "Simple Rankine"
    return result


def test_energy_balance_closes(water):
    r = solve(water)
    assert r["q_in"] - r["q_out"] == pytest.approx(r["w_net"])
    assert r["w_net"] == pytest.approx(r["w_turbine"] - r["w_pump"])
    assert 0 < r["eta"] < 1


def test_ideal_pump_work_is_v_dp(water):
    r = solve(water)
    assert r["w_pump"] == pytest.approx(0.001 * (PB - PC))
    assert r["states"][1]["x"] == 0.0


def test_ideal_turbine_is_isentropic(water):
    r = solve(water)
    s3, s4 = r["states"][3], r["states"][4]
    assert s4["s"] == pytest.approx(s3["s"], rel=1e-9)
    assert s4["p"] == PC and 0 < s4["x"] < 1


def test_turbine_efficiency_lowers_cycle_efficiency(water):
    ideal = solve(water)
    real = solve(water, eta_turbine=0.85)
    assert real["eta"] < ideal["eta"]
    assert real["states"][4]["h"] > ideal["states"][4]["h"]


def test_pump_efficiency_raises_pump_work(water):
    assert solve(water, eta_pump=0.8)["w_pump"] == pytest.approx(
        solve(water)["w_pump"] / 0.8)


def test_saturated_vapor_inlet(water):
    assert solve(water, T_turbine_in=None)["states"][3]["x"] == 1.0


def test_reheat(water):
    simple = solve(water)
    r = solve(water, reheat={"p": 600.0, "T": T3})
    assert set(r["states"]) == {1, 2, 3, 4, 5, 6}
    assert r["w_turbine"] > simple["w_turbine"] and r["q_in"] > simple["q_in"]
    assert r["q_in"] - r["q_out"] == pytest.approx(r["w_net"])


def test_power_from_mass_flow(water):
    r = solve(water, mass_flow=12.5)
    assert r["power"]["P_net"] == pytest.approx(12.5 * r["w_net"])


def test_low_quality_warning(water, monkeypatch):
    monkeypatch.setattr(rankine_module, "LOW_QUALITY_LIMIT", 0.99)
    assert solve(water)["warnings"]


@pytest.mark.parametrize("kwargs, message", [
    ({"p_condenser": 4000.0}, "lower than boiler"),
    ({"p_boiler": 25000.0}, "critical pressure"),
    ({"p_boiler": -1.0}, "greater than zero"),
    ({"T_turbine_in": 400.0}, "above the saturation temperature"),
    ({"eta_turbine": 0.0}, "Turbine efficiency"),
    ({"eta_pump": 1.2}, "Pump efficiency"),
    ({"mass_flow": 0.0}, "Mass flow"),
    ({"reheat": {"p": 5.0, "T": T3}}, "Reheat pressure"),
    ({"reheat": {"p": 6000.0, "T": T3}}, "Reheat pressure"),
])
def test_validation(water, kwargs, message):
    with pytest.raises(ValueError, match=message):
        solve(water, **kwargs)


@pytest.mark.parametrize("reheat", [None, {"p": 600.0, "T": T3}])
@pytest.mark.parametrize("kind", ["T-s", "h-s", "p-V"])
def test_report_csv_and_figures(water, reheat, kind):
    r = solve(water, eta_turbine=0.9, mass_flow=5.0, reheat=reheat)
    assert "Efficiency" in format_report(r)
    assert all(len(row) == 4 for row in build_csv_rows(r))
    assert make_figure(r, water, water.dome(), kind=kind).axes
