import math

import pytest

from thermocalc.processes import parse_optional_float, solve_process


def run(gas, base, process, **changes):
    args = dict(base)
    args.update(changes)
    return solve_process(process_name=process, gas=gas, **args)


def test_isothermal_work_and_heat(gas, base):
    r = run(gas, base, "Isothermal", V2=2.0e-3)
    assert r["p2"] == pytest.approx(500.0)
    assert r["T2"] == pytest.approx(300.0)
    assert r["W"] == pytest.approx(1000.0 * 1.0e-3 * math.log(2.0))
    assert r["delta_u"] == pytest.approx(0.0)
    assert r["Q"] == pytest.approx(r["W"])


def test_isobaric(gas, base):
    r = run(gas, base, "Isobaric", T2=600.0)
    assert r["V2"] == pytest.approx(2.0e-3)
    assert r["W"] == pytest.approx(1000.0 * 1.0e-3)
    assert r["Q"] == pytest.approx(r["delta_u"] + r["W"])
    assert r["Q"] == pytest.approx(r["delta_h"])


def test_isochoric(gas, base):
    r = run(gas, base, "Isochoric", p2=2000.0)
    assert r["T2"] == pytest.approx(600.0)
    assert r["W"] == 0.0
    m = 1000.0 * 1.0e-3 / (0.287 * 300.0)
    assert r["Q"] == pytest.approx(m * 0.718 * 300.0)


def test_reversible_adiabatic(gas, base):
    r = run(gas, base, "Adiabatic", V2=0.5e-3)
    gamma = 1.005 / 0.718
    assert r["n"] == pytest.approx(gamma)
    assert r["p2"] == pytest.approx(1000.0 * 2.0 ** gamma)
    assert r["Q"] == 0.0
    assert r["W"] == pytest.approx(-r["delta_u"])
    assert r["delta_s"] == 0.0


def test_polytropic_given_pressure(gas, base):
    r = run(gas, base, "Polytropic", p2=4000.0, n_input=1.25)
    assert r["p2"] * r["V2"] ** 1.25 == pytest.approx(
        r["p1"] * r["V1"] ** 1.25)
    assert r["Q"] == pytest.approx(r["delta_u"] + r["W"])


def test_non_reversible_adiabatic_needs_n(gas, base):
    with pytest.raises(ValueError, match="enter a polytropic exponent"):
        run(gas, base, "Adiabatic", reversibility="Non-reversible", V2=0.5e-3)


def test_non_reversible_adiabatic_n_equal_gamma_rejected(gas, base):
    with pytest.raises(ValueError, match="different from gamma"):
        run(gas, base, "Adiabatic", reversibility="Non-reversible",
            V2=0.5e-3, n_input=1.005 / 0.718)


def test_non_reversible_adiabatic_generates_entropy(gas, base):
    r = run(gas, base, "Adiabatic", reversibility="Non-reversible",
            V2=0.5e-3, n_input=1.5)
    assert r["Q"] == 0.0
    assert r["delta_s"] > 0.0


@pytest.mark.parametrize("finals", [
    {}, {"p2": 500.0, "V2": 2.0e-3}, {"p2": 500.0, "T2": 300.0, "V2": 2.0e-3}])
def test_requires_exactly_one_final_value(gas, base, finals):
    with pytest.raises(ValueError):
        run(gas, base, "Polytropic", n_input=1.2, **finals)


def test_incomplete_initial_state(gas, base):
    with pytest.raises(ValueError, match="initial state"):
        run(gas, base, "Isothermal", T1=None, V2=2.0e-3)


def test_negative_value_rejected(gas, base):
    with pytest.raises(ValueError, match="greater than zero"):
        run(gas, base, "Isothermal", V2=-1.0e-3)


def test_isochoric_volume_mismatch(gas, base):
    with pytest.raises(ValueError, match="V1 and V2 must be equal"):
        run(gas, base, "Isochoric", V2=2.0e-3, p2=2000.0)


def test_parse_optional_float():
    assert parse_optional_float("  ") is None
    assert parse_optional_float("2.5") == 2.5
    with pytest.raises(ValueError):
        parse_optional_float("abc")
