"""
TBMS live dashboard.
Run with:  streamlit run tbms_dashboard.py
(needs:    pip install streamlit pandas matplotlib)
"""
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from tbms_simulation import (
    CRITICAL_T, DEFAULTS, WARNING_T, pcm_capacity_kwh, simulate,
)

st.set_page_config(page_title="TBMS Dashboard", layout="wide")
st.title("TBMS: PCM Thermal Battery for a Data Centre")
st.caption("Simulation using design assumptions, not experimental results.")

# ---------------- sidebar inputs ----------------
sb = st.sidebar
sb.header("Data-centre load")
base_load = sb.slider("Base heat load (kW)", 1.0, 15.0, DEFAULTS["base_load"], 0.5)
peak_load = sb.slider("Peak heat load (kW)", 1.0, 20.0, DEFAULTS["peak_load"], 0.5)
peak_start, peak_end = sb.slider("Peak window (h)", 0.0, 8.0, (2.0, 4.0), 0.25)

sb.header("Cooling")
chiller_cap = sb.slider("Chiller capacity (kW)", 2.0, 20.0, DEFAULTS["chiller_cap"], 0.5)
thermal_mass = sb.slider("Room thermal mass (kWh/°C)", 0.5, 5.0, DEFAULTS["thermal_mass"], 0.1)

sb.header("PCM battery")
pcm_mass = sb.slider("PCM mass (kg)", 5.0, 150.0, DEFAULTS["pcm_mass"], 1.0)
pcm_latent = sb.slider("Latent heat (kJ/kg)", 100.0, 300.0, DEFAULTS["pcm_latent"], 5.0)
pcm_max_discharge = sb.slider("Max discharge (kW)", 0.5, 10.0, DEFAULTS["pcm_max_discharge"], 0.5)
pcm_max_charge = sb.slider("Max recharge (kW)", 0.1, 5.0, DEFAULTS["pcm_max_charge"], 0.1)
initial_soc = sb.slider("Initial PCM charge (%)", 0.0, 100.0, DEFAULTS["initial_soc"], 5.0)

sb.header("Cost (₹)")
pcm_price = sb.number_input("PCM price (₹/kg), enter your quotation", 0.0, 10000.0, 0.0, 10.0)
other_cost = sb.number_input(
    "Other hardware total (₹)", 0.0, 1_000_000.0, 5900.0, 100.0,
    help="Heat exchanger, insulation, container, sensor, controller, fan/pump, wiring, misc.",
)

params = dict(
    base_load=base_load, peak_load=peak_load, peak_start=peak_start, peak_end=peak_end,
    chiller_cap=chiller_cap, thermal_mass=thermal_mass, pcm_mass=pcm_mass,
    pcm_latent=pcm_latent, pcm_max_discharge=pcm_max_discharge,
    pcm_max_charge=pcm_max_charge, initial_soc=initial_soc,
)


@st.cache_data
def run_both(**kw):
    return simulate(True, **kw), simulate(False, **kw)


with_pcm, without = run_both(**params)
cap = pcm_capacity_kwh(pcm_mass, pcm_latent)

# ---------------- KPI row ----------------
def minutes_above(df, limit):
    return int((df.Temperature_C >= limit).sum())

total_cost = pcm_price * pcm_mass + other_cost
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("PCM capacity", f"{cap:.2f} kWh")
c2.metric("Peak temp, with TBMS", f"{with_pcm.Temperature_C.max():.1f} °C",
          f"{with_pcm.Temperature_C.max() - without.Temperature_C.max():.1f} °C vs none",
          delta_color="inverse")
c3.metric("Peak temp, no TBMS", f"{without.Temperature_C.max():.1f} °C")
c4.metric(f"Minutes ≥ {WARNING_T:.0f} °C (with / without)",
          f"{minutes_above(with_pcm, WARNING_T)} / {minutes_above(without, WARNING_T)}")
c5.metric("Cost per kWh stored", f"₹{total_cost / cap:,.0f}" if cap > 0 else "n/a")

if (with_pcm.Temperature_C >= CRITICAL_T).any():
    st.error(f"Critical temperature ({CRITICAL_T:.0f} °C) is reached even with TBMS. "
             "Increase PCM mass, discharge rate or chiller capacity.")
elif (with_pcm.Temperature_C >= WARNING_T).any():
    st.warning(f"Temperature exceeds the {WARNING_T:.0f} °C warning level with TBMS.")
else:
    st.success("With TBMS the room stays below the warning temperature for the whole run.")

# ---------------- charts ----------------
def style(ax, xlabel, ylabel, title):
    ax.set_xlabel(xlabel); ax.set_ylabel(ylabel); ax.set_title(title)
    ax.grid(True, alpha=0.3)

left, right = st.columns(2)

with left:
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.plot(with_pcm.Time_h, with_pcm.Heat_Load_kW, label="Heat load")
    ax.plot(with_pcm.Time_h, with_pcm.Chiller_kW, label="Chiller")
    ax.plot(with_pcm.Time_h, with_pcm.PCM_Discharge_kW, label="PCM discharge")
    ax.plot(with_pcm.Time_h, with_pcm.PCM_Charge_kW, label="PCM recharge", ls=":")
    style(ax, "Time (h)", "Power (kW)", "Load management")
    ax.legend(fontsize=8)
    st.pyplot(fig)

with right:
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.plot(without.Time_h, without.Temperature_C, label="Without TBMS")
    ax.plot(with_pcm.Time_h, with_pcm.Temperature_C, label="With TBMS")
    ax.axhline(WARNING_T, ls="--", c="orange", label=f"Warning {WARNING_T:.0f} °C")
    ax.axhline(CRITICAL_T, ls="--", c="red", label=f"Critical {CRITICAL_T:.0f} °C")
    style(ax, "Time (h)", "Temperature (°C)", "Room temperature")
    ax.legend(fontsize=8)
    st.pyplot(fig)

left, right = st.columns(2)

with left:
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.plot(with_pcm.Time_h, with_pcm.PCM_SOC_percent, color="tab:green")
    ax.set_ylim(0, 105)
    style(ax, "Time (h)", "SOC (%)", "PCM state of charge")
    st.pyplot(fig)

with right:
    modes = with_pcm.Mode.value_counts().rename("Minutes")
    st.subheader("Operating modes (with TBMS)")
    st.bar_chart(modes)

# ---------------- data ----------------
with st.expander("Raw simulation data"):
    st.dataframe(with_pcm, width="stretch")
    st.download_button("Download CSV", with_pcm.to_csv(index=False),
                       "tbms_results.csv", "text/csv")