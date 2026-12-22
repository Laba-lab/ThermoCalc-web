import csv
import io

import streamlit as st

from thermocalc.rankine_cp import (
    APP_COPYRIGHT,
    APP_CREDITS,
    Water,
    build_csv_rows,
    format_report,
    make_figure,
    solve_rankine,
)

st.set_page_config(page_title="Rankine calculator", layout="wide")
st.title("Rankine cycle calculator for water and steam")
st.caption("Water and steam properties from CoolProp (IAPWS-95).")

K0 = 273.15
CYCLES = ["Simple Rankine", "Rankine with reheat"]


@st.cache_resource
def load_water():
    """Water model and saturation dome, created once and reused."""
    water = Water()
    return water, water.dome()


# ---- Inputs ----
cycle = st.radio("Cycle", CYCLES, horizontal=True)
reheat_on = cycle == "Rankine with reheat"

left, right = st.columns(2)

with left:
    st.subheader("Boiler and turbine")
    p_boiler_bar = st.number_input(
        "Boiler pressure, bar", min_value=0.1, max_value=220.0,
        value=30.0, step=1.0,
    )
    inlet_mode = st.selectbox(
        "Turbine inlet steam",
        ["Superheated (enter temperature)", "Saturated vapor"],
    )
    T_inlet_c = None
    if inlet_mode.startswith("Superheated"):
        T_inlet_c = st.number_input(
            "Turbine inlet temperature, \u00b0C", min_value=50.0,
            max_value=1000.0, value=350.0, step=10.0,
        )
    eta_turbine = st.number_input(
        "Turbine isentropic efficiency, %", min_value=1.0,
        max_value=100.0, value=100.0, step=1.0,
    )

with right:
    st.subheader("Condenser and pump")
    cond_mode = st.selectbox(
        "Condenser given as", ["Pressure, bar", "Saturation temperature, \u00b0C"]
    )
    if cond_mode.startswith("Pressure"):
        cond_value = st.number_input(
            "Condenser pressure, bar", min_value=0.01, max_value=200.0,
            value=0.75, step=0.05, format="%.3f",
        )
    else:
        cond_value = st.number_input(
            "Condenser temperature, \u00b0C", min_value=1.0,
            max_value=200.0, value=40.0, step=1.0,
        )
    eta_pump = st.number_input(
        "Pump isentropic efficiency, %", min_value=1.0, max_value=100.0,
        value=100.0, step=1.0,
    )
    mass_flow = st.number_input(
        "Mass flow, kg/s (0 = not used)", min_value=0.0,
        max_value=100000.0, value=0.0, step=1.0,
    )

reheat_p_bar = reheat_T_c = None
if reheat_on:
    st.subheader("Reheat")
    c1, c2 = st.columns(2)
    reheat_p_bar = c1.number_input(
        "Reheat pressure, bar", min_value=0.1, max_value=200.0,
        value=5.0, step=0.5,
    )
    reheat_T_c = c2.number_input(
        "Reheat temperature, \u00b0C", min_value=50.0, max_value=1000.0,
        value=350.0, step=10.0,
    )

if st.button("Calculate", type="primary"):
    try:
        water, _ = load_water()

        if cond_mode.startswith("Pressure"):
            p_condenser = cond_value * 100.0
        else:
            p_condenser = water.psat(cond_value + K0)

        result = solve_rankine(
            water,
            p_boiler=p_boiler_bar * 100.0,
            p_condenser=p_condenser,
            T_turbine_in=None if T_inlet_c is None else T_inlet_c + K0,
            eta_turbine=eta_turbine / 100.0,
            eta_pump=eta_pump / 100.0,
            reheat=(
                {"p": reheat_p_bar * 100.0, "T": reheat_T_c + K0}
                if reheat_on else None
            ),
            mass_flow=mass_flow if mass_flow > 0 else None,
        )
        result["cycle_name"] = cycle
        st.session_state["rankine_result"] = result
    except Exception as error:
        st.session_state.pop("rankine_result", None)
        st.error(str(error))

result = st.session_state.get("rankine_result")

# ---- Results ----
if result:
    st.subheader("Results")

    for warning in result["warnings"]:
        st.warning(warning)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Thermal efficiency", f"{result['eta'] * 100:.2f} %")
    c2.metric("Net work, kJ/kg", f"{result['w_net']:.5g}")
    c3.metric("Heat input, kJ/kg", f"{result['q_in']:.5g}")
    c4.metric("Heat rejected, kJ/kg", f"{result['q_out']:.5g}")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Turbine work, kJ/kg", f"{result['w_turbine']:.5g}")
    c2.metric("Pump work, kJ/kg", f"{result['w_pump']:.4g}")
    c3.metric("Back-work ratio", f"{result['back_work_ratio']:.4f}")
    c4.metric("Steam rate, kg/kWh", f"{result['steam_rate']:.4g}")

    power = result.get("power")
    if power:
        c1, c2, c3 = st.columns(3)
        c1.metric("Net power, kW", f"{power['P_net']:.5g}")
        c2.metric("Heat input, kW", f"{power['Q_in']:.5g}")
        c3.metric("Heat rejected, kW", f"{power['Q_out']:.5g}")

    st.dataframe(
        [
            {
                "State": str(point),
                "p, bar": s["p"] / 100.0,
                "T, \u00b0C": s["T"] - K0,
                "h, kJ/kg": s["h"],
                "s, kJ/(kg K)": s["s"],
                "x": s["x"],
                "v, m3/kg": s["v"],
            }
            for point, s in result["states"].items()
        ],
        hide_index=True,
    )

    water, dome = load_water()
    tabs = st.tabs(["T-s diagram", "h-s diagram", "p-V diagram"])

    for tab, kind in zip(tabs, ["T-s", "h-s", "p-V"]):
        with tab:
            st.pyplot(make_figure(result, water, dome, kind=kind))

    with st.expander("Full report"):
        st.code(format_report(result))

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Section", "Quantity", "Unit", "Value"])
    writer.writerows(build_csv_rows(result))
    st.download_button(
        "Download results (CSV)",
        buffer.getvalue().encode("utf-8-sig"),
        file_name="rankine_cycle.csv",
        mime="text/csv",
    )

st.caption(f"{APP_COPYRIGHT}  |  {APP_CREDITS}")
