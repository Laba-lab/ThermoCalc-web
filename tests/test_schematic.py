import numpy as np
import pytest

from thermocalc.schematic import (
    DEFAULT_POLYTROPIC_N,
    EXPANSION_RATIO,
    exponent_note,
    make_small_figure,
    schematic_exponent,
    schematic_process_data,
)

GAMMA = 1.4


def data(process, reversibility="Reversible", n=None, gamma=GAMMA):
    return schematic_process_data(process, reversibility, gamma, n_user=n)


def test_exponents():
    assert schematic_exponent("Adiabatic", "Reversible", GAMMA) == GAMMA
    assert schematic_exponent("Isothermal", "Reversible", GAMMA) == 1.0
    assert schematic_exponent("Isobaric", "Reversible", GAMMA) == 0.0
    assert schematic_exponent("Isochoric", "Reversible", GAMMA) is None
    assert schematic_exponent("Polytropic", "Reversible", GAMMA) == DEFAULT_POLYTROPIC_N
    assert schematic_exponent("Polytropic", "Reversible", GAMMA, 1.25) == 1.25
    assert schematic_exponent("Adiabatic", "Non-reversible", GAMMA, 1.2) == 1.2
    assert 1.0 < schematic_exponent("Adiabatic", "Non-reversible", GAMMA) < GAMMA
    with pytest.raises(ValueError):
        schematic_exponent("Isentropic", "Reversible", GAMMA)


def test_start_and_end_states():
    d = data("Isothermal")
    assert (d["V"][0], d["p"][0], d["T"][0]) == (1.0, 1.0, 1.0)
    assert d["V"][-1] == pytest.approx(EXPANSION_RATIO)


def test_isothermal_isobaric_isochoric_adiabatic():
    assert np.allclose(data("Isothermal")["T"], 1.0)
    assert np.allclose(data("Isobaric")["p"], 1.0)
    assert np.allclose(data("Isochoric")["V"], 1.0)
    d = data("Adiabatic")
    assert np.allclose(d["s"], 0.0)
    assert d["p"][-1] == pytest.approx(EXPANSION_RATIO ** -GAMMA)


def test_adiabatic_steeper_for_larger_gamma():
    low = data("Adiabatic", gamma=1.1)["p"][-1]
    high = data("Adiabatic", gamma=1.67)["p"][-1]
    assert high < low


def test_entropy_changes_have_expected_sign():
    assert data("Isothermal")["s"][-1] > 0
    assert data("Isobaric")["s"][-1] > 0
    assert data("Isochoric")["s"][-1] > 0
    assert data("Adiabatic", "Non-reversible")["s"][-1] > 0


def test_entropy_matches_ideal_gas_formula():
    d = data("Polytropic", n=1.2)
    expected = np.log(d["T"][-1]) / (GAMMA - 1) + np.log(d["V"][-1])
    assert d["s"][-1] == pytest.approx(expected)


@pytest.mark.parametrize("process", ["Adiabatic", "Polytropic", "Isothermal", "Isobaric", "Isochoric"])
@pytest.mark.parametrize("diagram", ["p-V", "T-s"])
def test_small_figures_build(process, diagram):
    assert make_small_figure(data(process), diagram).axes


def test_exponent_note():
    assert "gamma" in exponent_note("Adiabatic")
    assert exponent_note("nothing") == "n = ---"
