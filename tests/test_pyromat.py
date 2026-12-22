import pytest

pm = pytest.importorskip("pyromat")

from thermocalc.gases import get_gas_object
from thermocalc.processes import solve_process


def test_air_isothermal_with_pyromat():
    gas = get_gas_object("ig.air")
    r = solve_process("Isothermal", "Reversible", p1=1000.0, T1=300.0,
                      V1=1.0e-3, p2=None, T2=None, V2=2.0e-3,
                      gas=gas, gas_id="ig.air", n_input=None)
    assert r["p2"] == pytest.approx(500.0)
    assert r["properties_1"]["gamma"] == pytest.approx(1.4, abs=0.02)
