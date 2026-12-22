"""Checks against textbook examples with the REAL CoolProp library.

Skipped when CoolProp is not installed. Reference values are from the
Cengel and Boles textbook examples (recalled values, tolerance about 1 %).
"""

import pytest

from conftest import REAL_COOLPROP

pytestmark = pytest.mark.skipif(
    not REAL_COOLPROP, reason="real CoolProp is not installed"
)


def test_rankine_textbook_example():
    from thermocalc.rankine_cp import Water, solve_rankine

    r = solve_rankine(Water(), p_boiler=3000.0, p_condenser=75.0,
                      T_turbine_in=350.0 + 273.15)
    assert r["states"][3]["h"] == pytest.approx(3116.0, rel=0.005)
    assert r["states"][4]["h"] == pytest.approx(2403.0, rel=0.005)
    assert r["states"][4]["x"] == pytest.approx(0.886, abs=0.005)
    assert r["eta"] == pytest.approx(0.260, abs=0.003)


def test_r134a_textbook_example():
    from thermocalc.refrigeration import Refrigerant, solve_cycle

    r = solve_cycle(Refrigerant("R134a"), p_evap=140.0, p_cond=800.0)
    assert r["q_evap"] == pytest.approx(143.7, abs=1.5)
    assert r["w"] == pytest.approx(36.2, abs=0.6)
    assert r["cop_cooling"] == pytest.approx(3.97, abs=0.06)


def test_blend_and_natural_names_work():
    from thermocalc.refrigeration import (
        Refrigerant, resolve_fluid_name, solve_cycle,
    )

    for text in ["R404A", "R410A", "R717", "R290"]:
        fluid = Refrigerant(resolve_fluid_name(text))
        r = solve_cycle(fluid, 0.10 * fluid.p_crit, 0.40 * fluid.p_crit,
                        superheat=5.0)
        assert r["cop_cooling"] > 1.0
