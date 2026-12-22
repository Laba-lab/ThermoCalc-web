import streamlit as st

st.set_page_config(page_title="ThermoCalc", page_icon="🔥", layout="wide")

st.title("ThermoCalc")
st.write(
    "Browser versions of the thermodynamic calculators. "
    "Choose a calculator in the sidebar."
)
st.markdown(
    "- **Process calculator**: ideal-gas state changes "
    "(adiabatic, polytropic, isothermal, isobaric, isochoric).\n"
    "- **Cycle calculator**: Otto, Diesel, Sabathe, Brayton, Carnot, "
    "Stirling and Ericsson cycles.\n"
    "- **Rankine calculator**: steam power cycle for water and steam, "
    "with turbine and pump efficiencies and optional reheat.\n"
    "- **Refrigeration calculator**: refrigeration and heat pump cycles "
    "with many refrigerants; single-stage, internal heat exchanger or "
    "two-stage with flash-tank economizer."
)
st.caption("© 2026 Josip Labetic | Developed with the assistance of Perplexity AI")
