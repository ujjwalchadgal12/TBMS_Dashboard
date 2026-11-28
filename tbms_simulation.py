"""
TBMS simulation: data-centre room cooled by a chiller + PCM "cold battery".

PCM SOC = how much cold is stored (100% = fully frozen, ready to absorb heat).
All numbers are DESIGN ASSUMPTIONS, not experimental results.

Use simulate(...) from other code (e.g. the dashboard), or run this file
directly to write tbms_results.csv and baseline_results.csv.
"""
import pandas as pd

DEFAULTS = dict(
    hours=8,
    base_load=5.0,        # kW
    peak_load=10.0,       # kW
    peak_start=2.0,       # h
    peak_end=4.0,         # h
    chiller_cap=7.0,      # kW (max heat removal)
    setpoint=24.0,        # degC
    thermal_mass=1.5,     # kWh/degC (room air + racks)
    kp=2.0,               # kW per degC above setpoint
    pcm_mass=45.0,        # kg
    pcm_latent=200.0,     # kJ/kg
    pcm_max_discharge=3.0,  # kW
    pcm_max_charge=1.0,     # kW
    initial_soc=100.0,    # %
)

DT = 1 / 60  # 1 minute, in hours
WARNING_T = 27.0
CRITICAL_T = 30.0


def pcm_capacity_kwh(pcm_mass, pcm_latent):
    return pcm_mass * pcm_latent / 3600


def simulate(use_pcm=True, **overrides):
    p = {**DEFAULTS, **overrides}
    cap = pcm_capacity_kwh(p["pcm_mass"], p["pcm_latent"])
    T = p["setpoint"]
    pcm = cap * p["initial_soc"] / 100 if use_pcm else 0.0
    rows = []

    for i in range(int(p["hours"] / DT)):
        t = i * DT
        Q = p["peak_load"] if p["peak_start"] <= t < p["peak_end"] else p["base_load"]

        # chiller removes the load plus a correction if the room is warm
        demand = max(0.0, Q + p["kp"] * (T - p["setpoint"]))
        chiller = min(p["chiller_cap"], demand)

        # PCM covers what the chiller cannot
        deficit = demand - chiller
        pcm_discharge = 0.0
        if use_pcm and deficit > 0 and pcm > 0:
            pcm_discharge = min(deficit, p["pcm_max_discharge"], pcm / DT)
            pcm -= pcm_discharge * DT

        # spare chiller capacity recharges the PCM (only if the room is not warm)
        pcm_charge = 0.0
        if use_pcm and cap > 0 and T <= p["setpoint"] + 0.5:
            spare = p["chiller_cap"] - chiller
            pcm_charge = max(0.0, min(spare, p["pcm_max_charge"], (cap - pcm) / DT))
            pcm += pcm_charge * DT

        # room energy balance
        T += (Q - chiller - pcm_discharge) * DT / p["thermal_mass"]

        if T >= CRITICAL_T:
            mode = "CRITICAL"
        elif pcm_discharge > 0:
            mode = "PCM DISCHARGE"
        elif pcm_charge > 0:
            mode = "PCM RECHARGE"
        elif Q > p["chiller_cap"]:
            mode = "HIGH LOAD"
        else:
            mode = "NORMAL"

        rows.append({
            "Time_h": t,
            "Heat_Load_kW": Q,
            "Chiller_kW": chiller,
            "PCM_Discharge_kW": pcm_discharge,
            "PCM_Charge_kW": pcm_charge,
            "Temperature_C": T,
            "PCM_SOC_percent": pcm / cap * 100 if cap > 0 else 0.0,
            "Mode": mode,
        })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    with_pcm = simulate(True)
    without = simulate(False)
    with_pcm.to_csv("tbms_results.csv", index=False)
    without.to_csv("baseline_results.csv", index=False)

    cap = pcm_capacity_kwh(DEFAULTS["pcm_mass"], DEFAULTS["pcm_latent"])
    print(f"PCM capacity: {cap:.2f} kWh")
    print(f"Max temp WITH TBMS:    {with_pcm.Temperature_C.max():.2f} C")
    print(f"Max temp WITHOUT TBMS: {without.Temperature_C.max():.2f} C")
    for name, d in (("with", with_pcm), ("without", without)):
        print(f"Minutes above {WARNING_T} C ({name}): {(d.Temperature_C >= WARNING_T).sum()}")
    print("\nModes (with TBMS):")
    print(with_pcm.Mode.value_counts())
