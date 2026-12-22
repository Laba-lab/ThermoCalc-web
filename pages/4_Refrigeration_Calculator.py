import csv
import io

import streamlit as st

from thermocalc.refrigeration import (
    APP_COPYRIGHT,
    APP_CREDITS,
    CONFIG_IHX,
    CONFIG_NAMES,
    CONFIG_TWO_STAGE,
    CYCLE_NAMES,
    HEAT_PUMP,
    REFRIGERANT_DISPLAY_NAMES,
    Refrigerant,
    build_csv_rows,
    build_dome,
    fluid_type,
    format_energy,
    format_report,
    make_figure,
    resolve_fluid_name,
    solve_cycle,
)

st.set_page_config(page_title="Refrigeration calculator", layout="wide")
st.title("Refrigeration and heat pump cycle calculator")
st.caption("Refrigerant properties from CoolProp.")

K0 = 273.15


@st.cache_resource
def load_fluid(name):
    """Refrigerant object, created once per fluid and reused."""
    return Refrigerant(name)


@st.cache_data(show_spinner=False)
def get_dome(name, p_low):
    """Saturation dome for the diagrams."""
    return build_dome(load_fluid(name), p_low)


# ---- 1. Refrigerant, cycle, configuration ----
c1, c2, c3 = st.columns(3)

with c1:
    selected = st.selectbox(
        "Refrigerant", REFRIGERANT_DISPLAY_NAMES,
        index=REFRIGERANT_DISPLAY_NAMES.index("R134a"),
    )
    custom = st.text_input(
        "Or type another CoolProp name or mixture (optional)",
        placeholder="for example R1234ze(E) or HEOS::R32[0.7]&R125[0.3]",
    )

with c2:
    cycle = st.radio("Cycle", CYCLE_NAMES)

with c3:
    config = st.selectbox("Configuration", CONFIG_NAMES)

st.caption(
    "Entered saturation temperatures are dew-point temperatures. "
    "Pressures are absolute."
)

# ---- 2. Inputs ----
left, right = st.columns(2)

with left:
    st.subheader("Evaporator and condenser")
    evap_mode = st.selectbox(
        "Evaporator given as",
        ["Dew-point temperature, \u00b0C", "Pressure, bar abs"],
    )
    if evap_mode.startswith("Dew"):
        evap_value = st.number_input(
            "Evaporating temperature, \u00b0C", min_value=-150.0,
            max_value=200.0, value=-10.0, step=1.0,
        )
    else:
        evap_value = st.number_input(
            "Evaporating pressure, bar abs", min_value=0.001,
            max_value=200.0, value=1.4, step=0.1, format="%.3f",
        )

    cond_mode = st.selectbox(
        "Condenser given as",
        ["Dew-point temperature, \u00b0C", "Pressure, bar abs"],
    )
    if cond_mode.startswith("Dew"):
        cond_value = st.number_input(
            "Condensing temperature, \u00b0C", min_value=-100.0,
            max_value=200.0, value=40.0, step=1.0,
        )
    else:
        cond_value = st.number_input(
            "Condensing pressure, bar abs", min_value=0.01,
            max_value=200.0, value=8.0, step=0.5, format="%.3f",
        )

    superheat = st.number_input(
        "Superheat at evaporator outlet, K", min_value=0.0,
        max_value=150.0, value=0.0, step=1.0,
    )
    subcooling = st.number_input(
        "Subcooling at condenser outlet, K", min_value=0.0,
        max_value=100.0, value=0.0, step=1.0,
    )

with right:
    st.subheader("Compressor and capacity")
    eta_comp = st.number_input(
        "Compressor isentropic efficiency, %", min_value=1.0,
        max_value=100.0, value=100.0, step=1.0,
    )
    eta_drive = st.number_input(
        "Motor + mechanical efficiency, % (0 = not used)", min_value=0.0,
        max_value=100.0, value=0.0, step=1.0,
    )

    ihx_eff = None
    if config == CONFIG_IHX:
        ihx_eff = st.number_input(
            "Internal heat exchanger effectiveness, %", min_value=1.0,
            max_value=100.0, value=50.0, step=5.0,
        )

    p_inter_bar = None
    if config == CONFIG_TWO_STAGE:
        if st.checkbox("Set the intermediate pressure (default: geometric mean)"):
            p_inter_bar = st.number_input(
                "Intermediate pressure, bar abs", min_value=0.01,
                max_value=200.0, value=4.0, step=0.5, format="%.3f",
            )

    basis = st.selectbox(
        "Capacity basis",
        [
            "Not used",
            "Heating capacity, kW" if cycle == HEAT_PUMP else "Cooling capacity, kW",
            "Mass flow through the evaporator, kg/s",
        ],
    )
    basis_value = None
    if basis != "Not used":
        basis_value = st.number_input(
            basis, min_value=0.0, value=10.0, step=1.0,
        )

if st.button("Calculate", type="primary"):
    try:
        fluid = load_fluid(resolve_fluid_name(custom.strip() or selected))

        def pressure(mode, value):
            if mode.startswith("Dew"):
                return fluid.p_dew(value + K0)
            return value * 100.0

        result = solve_cycle(
            fluid,
            p_evap=pressure(evap_mode, evap_value),
            p_cond=pressure(cond_mode, cond_value),
            mode=cycle,
            config=config,
            superheat=superheat,
            subcooling=subcooling,
            eta_comp=eta_comp / 100.0,
            eta_drive=eta_drive / 100.0 if eta_drive > 0 else None,
            capacity=basis_value if basis.endswith("capacity, kW") else None,
            mass_flow=basis_value if basis.endswith("kg/s") else None,
            ihx_effectiveness=None if ihx_eff is None else ihx_eff / 100.0,
            p_inter=None if p_inter_bar is None else p_inter_bar * 100.0,
        )
        st.session_state["refrigeration_result"] = result
    except Exception as error:
        st.session_state.pop("refrigeration_result", None)
        st.error(str(error))

result = st.session_state.get("refrigeration_result")

# ---- Results ----
if result:
    st.subheader("Results")

    kind_text = "blend (temperature glide)" if fluid_type(result["fluid"]) == "blend" else "pure fluid"
    st.caption(
        f"{result['cycle_name']}, {result['config']}, "
        f"{result['fluid']} ({kind_text})"
    )

    for warning in result["warnings"]:
        st.warning(warning)

    heat_pump = result["cycle_name"] == HEAT_PUMP
    cop_main = result["cop_heating"] if heat_pump else result["cop_cooling"]
    cop_other = result["cop_cooling"] if heat_pump else result["cop_heating"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("COP heating" if heat_pump else "COP cooling", f"{cop_main:.3f}")
    c2.metric("COP cooling" if heat_pump else "COP heating", f"{cop_other:.3f}")
    c3.metric("Second-law efficiency", f"{result['second_law'] * 100:.1f} %")
    c4.metric(
        "Discharge temperature, \u00b0C",
        f"{result['states'][result['discharge_key']]['T'] - K0:.1f}",
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Compressor work, kJ/kg", f"{result['w']:.5g}")
    c2.metric("Refrigerating effect, kJ/kg", f"{result['q_evap']:.5g}")
    c3.metric("Condenser heat, kJ/kg", f"{result['q_cond']:.5g}")
    c4.metric("Pressure ratio", ", ".join(f"{r:.3g}" for r in result["stage_ratios"]))

    power = result.get("power")
    if power:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Evaporator capacity, kW", f"{power['Q_evap']:.5g}")
        c2.metric("Condenser capacity, kW", f"{power['Q_cond']:.5g}")
        c3.metric("Shaft power, kW", f"{power['P_shaft']:.5g}")
        c4.metric("Suction flow, m3/h", f"{power['V_suction']:.5g}")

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

    fluid = load_fluid(result["fluid"])
    dome = get_dome(result["fluid"], 0.4 * result["p_evap"])
    tabs = st.tabs(["p-h diagram", "T-s diagram", "h-s diagram"])

    for tab, kind in zip(tabs, ["p-h", "T-s", "h-s"]):
        with tab:
            show_isobars = True
            if kind == "h-s":
                show_isobars = st.checkbox("Show isobars", value=True)
            st.pyplot(make_figure(result, fluid, dome, kind=kind, show_isobars=show_isobars))

    with st.expander("Energy results"):
        st.code(format_energy(result))

    with st.expander("Full report"):
        st.code(format_report(result))

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Section", "Quantity", "Unit", "Value"])
    writer.writerows(build_csv_rows(result))
    st.download_button(
        "Download results (CSV)",
        buffer.getvalue().encode("utf-8-sig"),
        file_name="refrigeration_cycle.csv",
        mime="text/csv",
    )

st.caption(f"{APP_COPYRIGHT}  |  {APP_CREDITS}")
