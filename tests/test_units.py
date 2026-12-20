import pytest

from thermocalc.units import bar_to_kpa, cm3_to_m3, convert, units_for


def test_pressure():
    assert convert(1.0, "bar", "kPa", "pressure") == pytest.approx(100.0)
    assert convert(1.0, "atm", "kPa", "pressure") == pytest.approx(101.325)
    assert convert(14.5038, "psi", "bar", "pressure") == pytest.approx(1.0, rel=1e-4)


def test_volume_and_energy():
    assert convert(1000.0, "cm3", "L", "volume") == pytest.approx(1.0)
    assert convert(1.0, "kWh", "kJ", "energy") == pytest.approx(3600.0)
    assert convert(1.0, "kcal", "kJ", "energy") == pytest.approx(4.184)


def test_temperature():
    assert convert(0.0, "C", "K", "temperature") == pytest.approx(273.15)
    assert convert(212.0, "F", "C", "temperature") == pytest.approx(100.0)
    assert convert(300.0, "K", "F", "temperature") == pytest.approx(80.33, abs=0.01)


def test_round_trip():
    for quantity in ["pressure", "volume", "energy", "mass", "power"]:
        for unit in units_for(quantity):
            back = convert(convert(7.5, unit, "kJ" if quantity == "energy" else units_for(quantity)[0], quantity),
                           "kJ" if quantity == "energy" else units_for(quantity)[0], unit, quantity)
            assert back == pytest.approx(7.5)


def test_unknown_unit():
    with pytest.raises(ValueError):
        convert(1.0, "bar", "furlong", "pressure")


def test_gui_shortcuts():
    assert bar_to_kpa(2.0) == 200.0
    assert cm3_to_m3(1000.0) == pytest.approx(1.0e-3)
    assert bar_to_kpa(None) is None
