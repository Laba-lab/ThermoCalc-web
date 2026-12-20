import pytest

from thermocalc.units import (
    PROGRAM_UNITS,
    UNIT_CATEGORIES,
    bar_to_kpa,
    cm3_to_m3,
    convert_units,
    unit_names,
)


def test_pressure():
    assert convert_units("Pressure", 1.0, "bar", "kPa") == pytest.approx(100.0)
    assert convert_units("Pressure", 1.0, "atm", "kPa") == pytest.approx(101.325)
    assert convert_units("Pressure", 14.5038, "psi", "bar") == pytest.approx(1.0, rel=1e-4)


def test_volume_energy_power():
    assert convert_units("Volume", 1000.0, "cm3", "L") == pytest.approx(1.0)
    assert convert_units("Energy", 1.0, "kWh", "kJ") == pytest.approx(3600.0)
    assert convert_units("Power", 1.0, "hp (mech.)", "kW") == pytest.approx(0.74569987158227)
    assert convert_units("Volumetric flow", 3600.0, "m3/h", "m3/s") == pytest.approx(1.0)


def test_temperature():
    assert convert_units("Temperature", 0.0, "\u00b0C", "K") == pytest.approx(273.15)
    assert convert_units("Temperature", 212.0, "\u00b0F", "\u00b0C") == pytest.approx(100.0)
    assert convert_units("Temperature", 300.0, "K", "\u00b0F") == pytest.approx(80.33, abs=0.01)


def test_round_trip_every_unit():
    for category in UNIT_CATEGORIES:
        names = unit_names(category)
        for unit in names:
            there = convert_units(category, 7.5, unit, names[0])
            assert convert_units(category, there, names[0], unit) == pytest.approx(7.5)


def test_program_units_exist():
    for category, unit in PROGRAM_UNITS.items():
        assert unit in unit_names(category)


def test_unknown_unit():
    with pytest.raises(KeyError):
        convert_units("Pressure", 1.0, "bar", "furlong")


def test_gui_shortcuts():
    assert bar_to_kpa(2.0) == 200.0
    assert cm3_to_m3(1000.0) == pytest.approx(1.0e-3)
    assert bar_to_kpa(None) is None
