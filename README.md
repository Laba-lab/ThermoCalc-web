# ThermoCalc web

Browser versions of two Tkinter calculators, built with [Streamlit](https://streamlit.io):

- **Process calculator** (from ThermoCalc v2.3): adiabatic, polytropic, isothermal, isobaric and isochoric ideal-gas processes.
- **Cycle calculator** (from ThermoCycleCalc v1.6): Otto, Diesel, Sabathe, Brayton, Carnot, Stirling and Ericsson cycles.

Gas properties come from [PYroMat](http://pyromat.org).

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
