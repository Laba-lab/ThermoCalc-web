import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class StubGas:
    """Ideal gas with constant cp and cv (air-like). Mimics the PYroMat methods used."""

    _R, _cp, _cv, _mw = 0.287, 1.005, 0.718, 28.97

    def R(self):
        return np.array([self._R])

    def mw(self):
        return np.array([self._mw])

    def cp(self, T=None, p=None):
        return np.array([self._cp])

    def cv(self, T=None, p=None):
        return np.array([self._cv])

    def rho(self, T, p):
        return np.array([p / (self._R * T)])

    def h(self, T=None, p=None):
        return np.array([self._cp * T])

    def e(self, T=None, p=None):
        return np.array([self._cv * T])

    def s(self, T=None, p=None):
        return np.array([self._cp * math.log(T) - self._R * math.log(p)])


@pytest.fixture
def gas():
    return StubGas()


@pytest.fixture
def base():
    """Initial state: 10 bar = 1000 kPa, 1 L = 0.001 m3, 300 K."""
    return dict(p1=1000.0, V1=1.0e-3, T1=300.0, p2=None, V2=None, T2=None,
                reversibility="Reversible", n_input=None, gas_id="stub")
