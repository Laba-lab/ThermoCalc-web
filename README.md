# ThermoCalc web

Browser versions of Tkinter calculators, built with [Streamlit](https://streamlit.io):

- **Process calculator** (from ThermoCalc v2.3): adiabatic, polytropic, isothermal, isobaric and isochoric ideal-gas processes.
- **Cycle calculator** (from ThermoCycleCalc v1.6): Otto, Diesel, Sabathe, Brayton, Carnot, Stirling and Ericsson cycles.

- **Rankine calculator** (from ThermoRankineCalc): steam power cycle with turbine and pump efficiencies, optional reheat, T-s, h-s and p-V diagrams, CSV export.
- **Refrigeration calculator** (from ThermoRefrigCalc): refrigeration and heat pump cycles with many refrigerants; single-stage, with internal heat exchanger, or two-stage with flash-tank economizer; p-h, T-s and h-s diagrams, CSV export.

Ideal-gas properties come from [PYroMat](http://pyromat.org). Water, steam and refrigerant properties come from [CoolProp](http://www.coolprop.org).

## Run locally

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
streamlit run app.py
```

## Structure

```
app.py                      home page
pages/                      one file per calculator
thermocalc/                 calculation library (no GUI code)
tests/                      pytest tests
```

The `thermocalc` library holds the solvers, reports, diagram builders and unit converter. It is shared by the web pages and can also be imported by the Tkinter programs.

## Author

Josip Labetic. Developed with the assistance of Perplexity AI.
