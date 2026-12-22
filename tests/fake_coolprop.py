"""Stand-in for CoolProp.PropsSI, used by the tests (no real steam or
refrigerant data). Consistent simple models with constant heat capacities:
a water-like fluid ("Water") and refrigerant-like fluids ("FAKE", and
"FAKEBLEND" with a 5 K temperature glide).
"""

import math


class _Water:
    cl, cpv, hfg, Rv, T0, v_liquid = 4.18, 1.9, 2257.0, 0.4615, 273.15, 0.001

    def Ts(self, p):
        return 1.0 / (1.0 / 373.15 - self.Rv / self.hfg * math.log(p / 101.325))

    def ps(self, T):
        return 101.325 * math.exp(self.hfg / self.Rv * (1 / 373.15 - 1 / T))

    def hf(self, T):
        return self.cl * (T - self.T0)

    def sf(self, T):
        return self.cl * math.log(T / self.T0)

    def h(self, T, p=None, x=None):
        if x is not None:
            return self.hf(T) + x * self.hfg
        Ts = self.Ts(p)
        if T <= Ts:
            return self.hf(T) + self.v_liquid * (p - self.ps(T))
        return self.hf(Ts) + self.hfg + self.cpv * (T - Ts)

    def s(self, T, p=None, x=None):
        if x is not None:
            return self.sf(T) + x * self.hfg / T
        Ts = self.Ts(p)
        if T <= Ts:
            return self.sf(T)
        return self.sf(Ts) + self.hfg / Ts + self.cpv * math.log(T / Ts)

    def d(self, T, p=None, x=None):
        if x == 1.0:
            return self.ps(T) / (self.Rv * T)
        return 1.0 / self.v_liquid


_water = _Water()


def _props_water(out, given):
    if set(given) == {"T", "P"}:
        T, p = given["T"], given["P"] / 1e3
        return {"H": _water.h(T, p=p) * 1e3, "S": _water.s(T, p=p) * 1e3,
                "D": _water.d(T, p=p)}[out]
    T = given["T"] if "T" in given else _water.Ts(given["P"] / 1e3)
    x = given["Q"]
    return {"T": T, "P": _water.ps(T) * 1e3, "H": _water.h(T, x=x) * 1e3,
            "S": _water.s(T, x=x) * 1e3, "D": _water.d(T, x=x)}[out]


class _Refrigerant:
    cl, cpv, hfg, Rv, T0, vf = 1.0, 0.85, 330.0, 0.0815, 273.15, 0.0008

    def __init__(self, glide):
        self.g = glide

    def Tmid(self, p):
        return 1.0 / (1.0 / 247.0 - self.Rv / self.hfg * math.log(p / 101.325))

    def Tb(self, p):
        return self.Tmid(p) - self.g / 2

    def Td(self, p):
        return self.Tmid(p) + self.g / 2

    def hf(self, p):
        return self.cl * (self.Tb(p) - self.T0)

    def hg(self, p):
        return self.hf(p) + self.hfg

    def sf(self, p):
        return self.cl * math.log(self.Tb(p) / self.T0)

    def sg(self, p):
        return self.sf(p) + self.hfg / self.Tmid(p)

    def vg(self, p):
        return self.Rv * self.Td(p) / p


def _props_refrigerant(out, given, glide):
    F = _Refrigerant(glide)

    if "Q" in given and "P" in given:
        p, q = given["P"] / 1e3, given["Q"]
        return {"T": F.Td(p) if q == 1 else F.Tb(p),
                "H": (F.hg(p) if q == 1 else F.hf(p)) * 1e3,
                "S": (F.sg(p) if q == 1 else F.sf(p)) * 1e3,
                "D": 1 / F.vg(p) if q == 1 else 1 / F.vf}[out]

    if "Q" in given and "T" in given:
        Tmid = given["T"] - (F.g / 2 if given["Q"] == 1 else -F.g / 2)
        return 101.325 * math.exp(F.hfg / F.Rv * (1 / 247.0 - 1 / Tmid)) * 1e3

    if set(given) == {"T", "P"}:
        T, p = given["T"], given["P"] / 1e3
        if T <= F.Tb(p):
            return {"H": (F.hf(p) + F.cl * (T - F.Tb(p))) * 1e3,
                    "S": (F.sf(p) + F.cl * math.log(T / F.Tb(p))) * 1e3,
                    "D": 1 / F.vf}[out]
        return {"H": (F.hg(p) + F.cpv * (T - F.Td(p))) * 1e3,
                "S": (F.sg(p) + F.cpv * math.log(T / F.Td(p))) * 1e3,
                "D": p / (F.Rv * T)}[out]

    p = given["P"] / 1e3

    if "S" in given:
        T = F.Td(p) * math.exp((given["S"] / 1e3 - F.sg(p)) / F.cpv)
    else:
        h = given["H"] / 1e3
        T = (F.Td(p) + (h - F.hg(p)) / F.cpv if h > F.hg(p)
             else F.Tb(p) + (h - F.hf(p)) / F.cl)

    if T <= F.Tb(p):
        if "H" not in given:
            raise ValueError("liquid not expected")
        return {"T": T, "S": (F.sf(p) + F.cl * math.log(T / F.Tb(p))) * 1e3,
                "D": 1 / F.vf, "H": given["H"]}[out]

    return {"T": T, "H": (F.hg(p) + F.cpv * (T - F.Td(p))) * 1e3,
            "S": (F.sg(p) + F.cpv * math.log(T / F.Td(p))) * 1e3,
            "D": p / (F.Rv * T)}[out]


def fake_props_si(out, *args):
    if len(args) == 1:
        return {"pcrit": 4.0e6, "Tcrit": 374.0, "Tmin": 170.0}[out]

    n1, v1, n2, v2, fluid = args
    given = {n1: v1, n2: v2}

    if fluid == "Water":
        return _props_water(out, given)

    return _props_refrigerant(out, given, 5.0 if fluid == "FAKEBLEND" else 0.0)
