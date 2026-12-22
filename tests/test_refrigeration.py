import pytest
from matplotlib.figure import Figure

import thermocalc.refrigeration as P

PE, PC = 200.0, 1300.0


@pytest.fixture(autouse=True)
def _fake(fake_coolprop):
    """Every test in this file uses the stand-in property model."""


@pytest.fixture(params=["FAKE", "FAKEBLEND"])
def fluid(request):
    return P.Refrigerant(request.param)


def run(fluid, **kw):
    a = dict(p_evap=PE, p_cond=PC); a.update(kw)
    return P.solve_cycle(fluid, **a)

def test_energy_balance_and_cop(fluid):
    r = run(fluid)
    assert r["q_cond"] == pytest.approx(r["q_evap"] + r["w"])
    assert r["cop_heating"] == pytest.approx(r["cop_cooling"] + 1)
    assert r["states"][4]["h"] == pytest.approx(r["states"][3]["h"])
    assert r["states"][2]["s"] >= r["states"][1]["s"] - 1e-12
    assert r["cop_cooling"] < r["carnot_cooling"]
    assert 0 < r["second_law"] < 1

def test_efficiency_lowers_cop(fluid):
    ideal, real = run(fluid), run(fluid, eta_comp=0.7)
    assert real["w"] == pytest.approx(ideal["w"] / 0.7)
    assert real["cop_cooling"] < ideal["cop_cooling"]
    assert real["states"][2]["T"] > ideal["states"][2]["T"]

def test_superheat_and_subcooling(fluid):
    base = run(fluid)
    sh = run(fluid, superheat=8.0)
    sc = run(fluid, subcooling=6.0)
    assert sh["states"][1]["h"] > base["states"][1]["h"] and sh["states"][1]["x"] is None
    assert sh["states"][1]["T"] == pytest.approx(sh["sat_evap"]["Tdew"] + 8.0)
    assert sc["states"][4]["x"] < base["states"][4]["x"]
    assert sc["states"][3]["T"] == pytest.approx(sc["sat_cond"]["Tbub"] - 6.0)
    assert sc["q_evap"] > base["q_evap"]

def test_capacity_modes(fluid):
    r = run(fluid, mode=P.REFRIGERATION, capacity=10.0, eta_drive=0.9)
    assert r["power"]["Q_evap"] == pytest.approx(10.0)
    assert r["mass_flow"] == pytest.approx(r["mass_flow_total"])
    assert r["power"]["P_electric"] == pytest.approx(r["power"]["P_shaft"] / 0.9)
    assert r["power"]["Q_cond"] == pytest.approx(r["power"]["Q_evap"] + r["power"]["P_shaft"])
    h = run(fluid, mode=P.HEAT_PUMP, capacity=10.0)
    assert h["power"]["Q_cond"] == pytest.approx(10.0)
    m = run(fluid, mass_flow=0.05)
    assert m["power"]["V_suction"] == pytest.approx(0.05 * m["states"][1]["v"] * 3600)

def test_glide():
    r = run(P.Refrigerant("FAKEBLEND"))
    assert r["glide_evap"] == pytest.approx(5.0) and r["glide_cond"] == pytest.approx(5.0)
    s4 = r["states"][4]
    assert r["sat_evap"]["Tbub"] < s4["T"] < r["sat_evap"]["Tdew"]
    assert run(P.Refrigerant("FAKE"))["glide_evap"] == pytest.approx(0.0)

@pytest.mark.parametrize("kw, msg", [
    ({"p_evap": 2000.0}, "lower than condensing"),
    ({"p_cond": 3999.0}, "critical pressure"),
    ({"p_evap": -1.0}, "greater than zero"),
    ({"superheat": -1.0}, "cannot be negative"),
    ({"eta_comp": 0.0}, "Compressor efficiency"),
    ({"eta_drive": 1.5}, "Motor and mechanical"),
    ({"capacity": 5.0, "mass_flow": 0.1}, "not both"),
    ({"capacity": -5.0}, "Capacity"),
    ({"mass_flow": 0.0}, "Mass flow"),
])
def test_validation(kw, msg):
    with pytest.raises(ValueError, match=msg):
        run(P.Refrigerant("FAKE"), **kw)

def test_warnings():
    r = run(P.Refrigerant("FAKE"), p_evap=90.0)
    assert any("atmospheric" in w for w in r["warnings"])

@pytest.mark.parametrize("name", ["FAKE", "FAKEBLEND"])
@pytest.mark.parametrize("kind", ["p-h", "T-s", "h-s"])
def test_drawing(name, kind):
    f = P.Refrigerant(name)
    r = run(f, superheat=5.0, subcooling=4.0, eta_comp=0.75, capacity=3.0, eta_drive=0.9)
    dome = P.build_dome(f, 0.4 * PE)
    fig = Figure(); ax = fig.add_subplot(111)
    P.draw_cycle(ax, r, f, dome, full=True, kind=kind)
    assert len(ax.lines) >= 7
    fig2 = Figure(); ax2 = fig2.add_subplot(111)
    P.draw_cycle(ax2, r, f, dome, full=False, kind=kind)
    text = P.format_report(r)
    assert "COP" in text and "State 4" in text
    assert all(len(x) == 4 for x in P.build_csv_rows(r))

@pytest.mark.parametrize("text, expected", [
    ("r22", "R22"), ("R134A", "R134a"), ("R152a", "R152A"), ("ammonia", "Ammonia"),
    ("R717", "Ammonia"), ("nh3", "Ammonia"), ("R290", "n-Propane"), ("propane", "n-Propane"),
    ("r600a", "IsoButane"), ("CO2", "CarbonDioxide"), ("R744", "CarbonDioxide"),
    ("r1234ze(e)", "R1234ze(E)"), ("R404a", "R404A"), ("r407c", "R407C"),
    ("HEOS::R32[0.7]&R125[0.3]", "HEOS::R32[0.7]&R125[0.3]"), ("Water", "Water"),
    ("n-Pentane", "n-Pentane"),
])
def test_names(text, expected):
    assert P.resolve_fluid_name(text) == expected

def test_name_empty_and_table():
    with pytest.raises(ValueError): P.resolve_fluid_name("  ")
    names = [d for d, _, _ in P.REFRIGERANTS]
    assert len(names) == len(set(names)) and "R22" in names and "R404A" in names

def test_p_dew():
    f = P.Refrigerant("FAKE")
    assert f.p_dew(f.sat(PE)["Tdew"]) == pytest.approx(PE, rel=1e-9)


def test_hs_endpoints():
    f = P.Refrigerant("FAKEBLEND")
    r = run(f, superheat=5.0, subcooling=4.0)
    st = r["states"]
    s_l, T_l, h_l = P.isobar_path(f, r["p_cond"], st[2], st[3], st[2]["T"] + 20, st[4]["T"] - 5)
    assert h_l[0] == pytest.approx(st[2]["h"]) and h_l[-1] == pytest.approx(st[3]["h"])
    assert all(h_l[i] >= h_l[i + 1] - 1e-9 for i in range(len(h_l) - 1))
    xs, ys = P.ideal_compression_line(f, r["states"][1], r["ideal_lines"][0][1], "h-s")
    assert ys[1] == pytest.approx(r["ideal_lines"][0][1]["h"])


def test_ihx():
    f = P.Refrigerant("FAKE")
    base = run(f, superheat=5.0)
    r = run(f, superheat=5.0, config=P.CONFIG_IHX, ihx_effectiveness=0.6)
    st = r["states"]
    assert list(st) == [1, "1'", 2, 3, "3'", 4]
    assert r["q_ihx"] > 0
    assert st["1'"]["h"] == pytest.approx(st[1]["h"] + r["q_ihx"])
    assert st["3'"]["h"] == pytest.approx(st[3]["h"] - r["q_ihx"])
    assert st[4]["h"] == pytest.approx(st["3'"]["h"])
    assert r["q_cond"] == pytest.approx(r["q_evap"] + r["w"])
    assert r["q_evap"] > base["q_evap"]
    assert st["1'"]["T"] > st[1]["T"] and st["3'"]["T"] < st[3]["T"]
    full = run(f, superheat=5.0, config=P.CONFIG_IHX, ihx_effectiveness=1.0)
    half = run(f, superheat=5.0, config=P.CONFIG_IHX, ihx_effectiveness=0.5)
    assert full["q_ihx"] == pytest.approx(2 * half["q_ihx"])

def test_ihx_validation():
    f = P.Refrigerant("FAKE")
    with pytest.raises(ValueError, match="Enter the internal"):
        run(f, config=P.CONFIG_IHX)
    with pytest.raises(ValueError, match="effectiveness must be"):
        run(f, config=P.CONFIG_IHX, ihx_effectiveness=1.2)
    with pytest.raises(ValueError, match="warmer"):
        run(f, config=P.CONFIG_IHX, ihx_effectiveness=0.5, superheat=60.0)

@pytest.mark.parametrize("name", ["FAKE", "FAKEBLEND"])
def test_two_stage(name):
    f = P.Refrigerant(name)
    r = run(f, superheat=5.0, config=P.CONFIG_TWO_STAGE, capacity=12.0, eta_comp=0.8)
    st = r["states"]
    assert list(st) == [1, 2, 3, 4, 5, 6, 7, 8, 9]
    pi = (PE * PC) ** 0.5
    assert r["p_inter"] == pytest.approx(pi)
    x6 = r["x_flash"]
    assert 0 < x6 < 1 and r["frac_evap"] == pytest.approx(1 - x6)
    assert st[6]["h"] == pytest.approx(st[5]["h"]) and st[9]["h"] == pytest.approx(st[7]["h"])
    assert st[3]["h"] == pytest.approx(x6 * st[8]["h"] + (1 - x6) * st[2]["h"])
    assert st[7]["x"] == 0.0 and st[8]["x"] == 1.0
    assert r["q_cond"] == pytest.approx(r["q_evap"] + r["w"])
    assert r["w"] == pytest.approx(r["w_lp"] + r["w_hp"])
    assert r["power"]["Q_evap"] == pytest.approx(12.0)
    assert r["power"]["P_lp"] + r["power"]["P_hp"] == pytest.approx(r["power"]["P_shaft"])
    assert r["mass_flow"] == pytest.approx(r["mass_flow_total"] * (1 - x6))
    assert len(r["stage_ratios"]) == 2 and r["discharge_key"] == 4
    assert len(r["ideal_lines"]) == 2
    # flash tank mass balance: h6 = x6 hg + (1 - x6) hf
    assert st[6]["h"] == pytest.approx(x6 * st[8]["h"] + (1 - x6) * st[7]["h"])

def test_two_stage_user_pressure_and_validation():
    f = P.Refrigerant("FAKE")
    r = run(f, superheat=5.0, config=P.CONFIG_TWO_STAGE, p_inter=400.0)
    assert r["p_inter"] == 400.0
    with pytest.raises(ValueError, match="Intermediate pressure"):
        run(f, config=P.CONFIG_TWO_STAGE, p_inter=100.0)
    with pytest.raises(ValueError, match="Intermediate pressure"):
        run(f, config=P.CONFIG_TWO_STAGE, p_inter=1500.0)
    with pytest.raises(ValueError, match="Unknown"):
        run(f, config="three-stage")

@pytest.mark.parametrize("name", ["FAKE", "FAKEBLEND"])
@pytest.mark.parametrize("kind", ["p-h", "T-s", "h-s"])
@pytest.mark.parametrize("config", [P.CONFIG_IHX, P.CONFIG_TWO_STAGE])
def test_drawing_configs(name, kind, config):
    f = P.Refrigerant(name)
    r = run(f, superheat=5.0, subcooling=3.0, config=config, ihx_effectiveness=0.6, eta_comp=0.8, capacity=5.0, eta_drive=0.9, mode=P.HEAT_PUMP)
    dome = P.build_dome(f, 0.4 * PE)
    fig = Figure(); ax = fig.add_subplot(111)
    P.draw_cycle(ax, r, f, dome, full=True, kind=kind, show_isobars=True)
    fig2 = Figure(); ax2 = fig2.add_subplot(111)
    P.draw_cycle(ax2, r, f, dome, full=False, kind=kind)
    text = P.format_report(r)
    assert "Configuration" in text and "COP" in text
    assert all(len(x) == 4 for x in P.build_csv_rows(r))

def test_background_isobars_drawn():
    f = P.Refrigerant("FAKE")
    r = run(f, superheat=5.0)
    dome = P.build_dome(f, 0.4 * PE)
    fig = Figure(); ax = fig.add_subplot(111)
    P.draw_cycle(ax, r, f, dome, full=True, kind="h-s", show_isobars=True)
    fig2 = Figure(); ax2 = fig2.add_subplot(111)
    P.draw_cycle(ax2, r, f, dome, full=True, kind="h-s", show_isobars=False)
    assert len(ax.lines) > len(ax2.lines) + 3
    vals = P.nice_pressures(0.6 * PE, 1.6 * PC)
    assert vals == sorted(vals) and len(vals) >= 4 and all(0.6 * PE <= v <= 1.6 * PC for v in vals)


@pytest.mark.parametrize("kind", ["p-h", "T-s", "h-s"])
def test_make_figure(kind):
    f = P.Refrigerant("FAKE")
    r = run(f, superheat=5.0)
    dome = P.build_dome(f, 0.4 * PE)
    figure = P.make_figure(r, f, dome, kind=kind)
    assert figure.axes and figure.axes[0].get_title()
