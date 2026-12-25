import csv
import io

import streamlit as st

from thermocalc.gases import (
    COMMON_GAS_TABLE,
    get_gas_object,
    get_reference_properties,
)
from thermocalc.plots import PLOT_TYPES, make_figure
from thermocalc.processes import (
    PROCESSES,
    REVERSIBILITY_OPTIONS,
    parse_optional_float,
    solve_process,
)
from thermocalc.report import build_csv_rows, format_report
from thermocalc.schematic import (
    exponent_note,
    make_small_figure,
    schematic_process_data,
)
from thermocalc.units import bar_to_kpa, cm3_to_m3

st.set_page_config(page_title="Process calculator", layout="wide")
st.title("Thermodynamic process calculator")


@st.cache_resource
def load_gas(gas_id):
    """Load a PYroMat gas once and reuse it for every rerun."""
    return get_gas_object(gas_id)


# ---- 1. Gas, process, reversibility (sidebar) ----
with st.sidebar:
    st.header("1. Gas and process")
    labels = {f"{name} ({gid})": gid for gid, _, name in COMMON_GAS_TABLE}
    gas_id = labels[st.selectbox("Ideal gas", list(labels))]
    process = st.selectbox("Process", PROCESSES)
    reversibility = st.selectbox("Reversibility", REVERSIBILITY_OPTIONS)

    n_needed = process == "Polytropic" or (
        process == "Adiabatic" and reversibility == "Non-reversible"
    )
    n_input = None
    if n_needed:
        n_input = st.number_input("Polytropic exponent n", 0.01, 50.0, 1.3, 0.01)
    else:
        st.caption("Exponent n is fixed by the process.")

    # Load the gas: properties are shown here and the simplified
    # diagrams appear in the main area
    if st.button("Load gas properties", type="primary", use_container_width=True):
        try:
            properties = get_reference_properties(load_gas(gas_id), 300.0)
            st.session_state["gas_info"] = {"gas_id": gas_id, **properties}
        except Exception as error:
            st.session_state.pop("gas_info", None)
            st.error(str(error))

    gas_info = st.session_state.get("gas_info")

    if gas_info:
        st.markdown(
            f"**Loaded gas: {gas_info['gas_id']}**  \n"
            f"R = {gas_info['R']:.5f} kJ/(kg K)  \n"
            f"M = {gas_info['mw']:.5f} kg/kmol  \n"
            f"cp = {gas_info['cp']:.5f} kJ/(kg K) @ 300 K  \n"
            f"cv = {gas_info['cv']:.5f} kJ/(kg K) @ 300 K  \n"
            f"gamma = {gas_info['gamma']:.5f} @ 300 K  \n"
            f"{exponent_note(process)}"
        )

        if gas_info["gas_id"] != gas_id:
            st.warning(
                "The selected gas is not the loaded gas. "
                "Press Load gas properties again."
            )
    else:
        st.caption("Press Load gas properties to load the gas data.")

# ---- Simplified process visualization ----
st.subheader("Process visualization (simplified)")

gas_info = st.session_state.get("gas_info")

if gas_info:
    sketch = schematic_process_data(
        process, reversibility, gas_info["gamma"], n_user=n_input,
    )
    col_pv, col_ts = st.columns(2)
    with col_pv:
        st.pyplot(make_small_figure(sketch, "p-V"))
    with col_ts:
        st.pyplot(make_small_figure(sketch, "T-s"))
    st.caption(
        "Schematic sketch of the selected process for the loaded gas. "
        "The calculated diagrams appear after Calculate state values."
    )
else:
    st.info("Press Load gas properties (left) to show the simplified p-V and T-s diagrams.")

# ---- 2. Known state values ----
st.subheader("2. Known state values (leave unknown fields empty)")
left, right = st.columns(2)
with left:
    p1 = st.text_input("Initial pressure p1, bar")
    V1 = st.text_input("Initial volume V1, cm3")
    T1 = st.text_input("Initial temperature T1, K")
with right:
    p2 = st.text_input("Final pressure p2, bar")
    V2 = st.text_input("Final volume V2, cm3")
    T2 = st.text_input("Final temperature T2, K")

# ---- 3. Calculate ----
if st.button("Calculate state values", type="primary"):
    try:
        result = solve_process(
            process_name=process,
            reversibility=reversibility,
            p1=bar_to_kpa(parse_optional_float(p1)),
            T1=parse_optional_float(T1),
            V1=cm3_to_m3(parse_optional_float(V1)),
            p2=bar_to_kpa(parse_optional_float(p2)),
            T2=parse_optional_float(T2),
            V2=cm3_to_m3(parse_optional_float(V2)),
            gas=load_gas(gas_id),
            gas_id=gas_id,
            n_input=n_input,
        )
        st.session_state["process_result"] = result
    except Exception as error:
        st.session_state.pop("process_result", None)
        st.error(str(error))

result = st.session_state.get("process_result")

if result:
    st.subheader("3. Results")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Work W, kJ", f"{result['W']:.5g}")
    c2.metric("Heat Q, kJ", f"{result['Q']:.5g}")
    c3.metric("ΔU, kJ", f"{result['delta_u']:.5g}")
    c4.metric("ΔH, kJ", f"{result['delta_h']:.5g}")

    states = {
        "p, bar": [result["p1"] / 100, result["p2"] / 100],
        "T, K": [result["T1"], result["T2"]],
        "V, cm3": [result["V1"] * 1e6, result["V2"] * 1e6],
    }
    st.dataframe(states, hide_index=False)

    tabs = st.tabs(PLOT_TYPES)
    for tab, plot_type in zip(tabs, PLOT_TYPES):
        with tab:
            st.pyplot(make_figure(result, plot_type))

    with st.expander("Full report"):
        st.code(format_report(result))

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Section", "Quantity", "Unit", "Value"])
    writer.writerows(build_csv_rows(result))
    st.download_button(
        "Download results (CSV)",
        buffer.getvalue().encode("utf-8-sig"),
        file_name=f"{result['gas_id']}_{result['process']}.csv",
        mime="text/csv",
    )
