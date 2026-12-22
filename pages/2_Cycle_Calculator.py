import csv
import io

import streamlit as st

from thermocalc.cycle_plots import make_cycle_figure
from thermocalc.cycle_report import build_cycle_csv_rows, format_cycle_report
from thermocalc.cycle_solver import (
    calculate_cycle,
    ratio_label,
    result_cycle_data,
    schematic_cycle_data,
)
from thermocalc.cycles import CYCLE_NAMES, CYCLES, PROCESS_NAMES
from thermocalc.gases import (
    COMMON_GAS_TABLE,
    get_gas_object,
    get_reference_properties,
)
from thermocalc.processes import parse_optional_float
from thermocalc.units import bar_to_kpa, cm3_to_m3

st.set_page_config(page_title="Cycle calculator", layout="wide")
st.title("Thermodynamic cycles calculator")

DIAGRAMS = ["p-V", "T-s"]


@st.cache_resource
def load_gas(gas_id):
    """Load a PYroMat gas once and reuse it for every rerun."""
    return get_gas_object(gas_id)


# ---- 1. Gas, cycle and "Load cycle" ----
with st.sidebar:
    st.header("1. Gas and cycle")
    labels = {f"{name} ({gid})": gid for gid, _, name in COMMON_GAS_TABLE}
    gas_id = labels[st.selectbox("Ideal gas", list(labels))]
    custom_gas = st.text_input("Other PYroMat gas ID (optional)", placeholder="ig.CO2")
    if custom_gas.strip():
        gas_id = custom_gas.strip()
    cycle_name = st.selectbox("Cycle", CYCLE_NAMES)

    if st.button("Load cycle", type="primary"):
        try:
            properties = get_reference_properties(load_gas(gas_id), 300.0)
            st.session_state["cycle_loaded"] = {
                "gas_id": gas_id,
                "cycle_name": cycle_name,
                "properties": properties,
            }
            st.session_state.pop("cycle_result", None)
        except Exception as error:
            st.error(str(error))

loaded = st.session_state.get("cycle_loaded")

if not loaded:
    st.info("Choose a gas and a cycle in the sidebar, then press **Load cycle**.")
    st.stop()

gas_id = loaded["gas_id"]
cycle_name = loaded["cycle_name"]
properties = loaded["properties"]
k = properties["gamma"]
R = properties["R"]
cycle = CYCLES[cycle_name]

st.caption(
    f"**{cycle_name}** with {gas_id}:  R = {R:.5f} kJ/(kg K),  "
    f"M = {properties['mw']:.5f} kg/kmol,  gamma = {k:.5f} @ 300 K.  "
    + ",  ".join(
        f"{a}-{b} {PROCESS_NAMES[kind]}" for a, b, kind in cycle["processes"]
    )
)

# ---- 2. Known state values ----
st.subheader("2. Enter known state values (leave unknown fields empty)")

master = {}
notes = []
for variable, points in cycle["same"]:
    for point in points:
        master[(variable, point)] = points[0]
    notes.append(" = ".join(f"{variable}{p}" for p in points))

prefix = f"cycin_{cycle_name}_"


def input_key(variable, owner):
    return f"{prefix}{variable}_{owner}"


header = st.columns([1, 2, 2, 2])
for column, text in zip(header[1:], ["p, bar", "V, cm3", "T, K"]):
    column.markdown(f"**{text}**")

for point in cycle["points"]:
    row = st.columns([1, 2, 2, 2])
    row[0].markdown(f"Point {point}")
    for column, variable in zip(row[1:], ["p", "V", "T"]):
        owner = master.get((variable, point), point)
        if owner == point:
            column.text_input(
                f"{variable}{point}",
                key=input_key(variable, owner),
                label_visibility="collapsed",
            )
        else:
            column.text_input(
                f"{variable}{point}",
                value=st.session_state.get(input_key(variable, owner), ""),
                disabled=True,
                label_visibility="collapsed",
                help=f"Equal to {variable}{owner}: enter it once at point {owner}.",
            )

st.caption("Equal values, enter once (greyed cells copy the first one):  " + ",  ".join(notes))

opt1, opt2, opt3 = st.columns(3)
mass_text = opt1.text_input("Mass m, kg (optional, replaces V1)")
ratio_text = opt2.text_input(f"{ratio_label(cycle)} (optional, > 1)")
regen_text = opt3.text_input(
    "Regenerator efficiency, % (empty = 0 %)",
    disabled=not cycle.get("regen"),
)
flow1, flow2 = st.columns(2)
mass_flow_text = flow1.text_input("Mass flow, kg/s (optional, for power)")
volume_flow_text = flow2.text_input("Volumetric flow at point 1, m3/h (optional)")


def clear_inputs():
    for key in list(st.session_state):
        if key.startswith("cycin_"):
            st.session_state[key] = ""
    st.session_state.pop("cycle_result", None)


left, right = st.columns([1, 1])
calculate_clicked = left.button("Calculate state values", type="primary")
right.button("Clear inputs", on_click=clear_inputs)

if calculate_clicked:
    try:
        known = {}
        for variable, point in [(v, p) for p in cycle["points"] for v in "pVT"]:
            owner = master.get((variable, point), point)
            if owner != point:
                continue
            value = parse_optional_float(
                st.session_state.get(input_key(variable, owner), "")
            )
            if value is None:
                continue
            if variable == "p":
                value = bar_to_kpa(value)
            elif variable == "V":
                value = cm3_to_m3(value)
            known[(variable, point)] = value

        percent = parse_optional_float(regen_text) if cycle.get("regen") else None
        if percent is not None and not 0.0 <= percent <= 100.0:
            raise ValueError("Regenerator effectiveness must be between 0 and 100 %.")

        st.session_state["cycle_result"] = calculate_cycle(
            cycle_name,
            gas_id,
            k,
            R,
            known,
            mass=parse_optional_float(mass_text),
            ratio=parse_optional_float(ratio_text),
            effectiveness=0.0 if percent is None else percent / 100.0,
            mass_flow=parse_optional_float(mass_flow_text),
            volume_flow=parse_optional_float(volume_flow_text),
        )
    except Exception as error:
        st.session_state.pop("cycle_result", None)
        st.error(str(error))

result = st.session_state.get("cycle_result")
if result and result["cycle_name"] != cycle_name:
    result = None

# ---- 3. Results ----
if result:
    st.subheader("3. Results")
    e = result["energy"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Net work W, kJ", f"{e['W_net']:.5g}")
    c2.metric("Heat input Q_in, kJ", f"{e['Q_in']:.5g}")
    if e["W_net"] >= 0:
        c3.metric("Efficiency", f"{e['eta'] * 100:.3f} %")
        c4.metric("MEP, bar", f"{e['mep'] / 100:.4g}")
    else:
        w = abs(e["W_net"])
        c3.metric("COP cooling", f"{e['Q_in'] / w:.3f}")
        c4.metric("COP heating", f"{abs(e['Q_out']) / w:.3f}")

    st.dataframe(
        [
            {
                "Point": point,
                "p, bar": state["p"] / 100.0,
                "V, cm3": state["V"] * 1.0e6,
                "T, K": state["T"],
                "s, kJ/(kg K)": result["s"][point],
            }
            for point, state in result["states"].items()
        ],
        hide_index=True,
    )
    st.dataframe(
        [
            {
                "Process": f"{p['start']}-{p['end']}",
                "Type": PROCESS_NAMES[p["kind"]],
                "W, kJ": p["W"],
                "Q, kJ": p["Q"],
                "dU, kJ": p["dU"],
                "dS, kJ/K": p["dS"],
            }
            for p in e["processes"]
        ],
        hide_index=True,
    )

    power = result.get("power")
    if power:
        label = "Power generated" if power["generated"] else "Power used"
        st.metric(f"{label}, kW", f"{abs(power['P_net']):.5g}")

    curves, points = result_cycle_data(cycle, result)
    real = True
else:
    curves, points = schematic_cycle_data(cycle, k)
    real = False
    st.caption("Schematic diagrams. Calculate state values to see real values.")

columns = st.columns(2)
for column, diagram in zip(columns, DIAGRAMS):
    column.pyplot(make_cycle_figure(cycle_name, curves, points, diagram, real))

if result:
    with st.expander("Full report"):
        st.code(format_cycle_report(result))

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Section", "Quantity", "Unit", "Value"])
    writer.writerows(build_cycle_csv_rows(result))
    st.download_button(
        "Download results (CSV)",
        buffer.getvalue().encode("utf-8-sig"),
        file_name=f"{result['gas_id']}_{result['cycle_name']}.csv",
        mime="text/csv",
    )
