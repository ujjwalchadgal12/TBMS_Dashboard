"""
BTMS live dashboard.
Run with:  streamlit run btms_dashboard.py
(needs:    pip install streamlit pandas matplotlib)
"""
import random

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from btms_simulation import (
    CRITICAL_T, DEFAULTS, WARNING_T, pcm_capacity_kwh, simulate,
)

st.set_page_config(page_title="BTMS Dashboard", layout="wide")
st.title("BTMS: PCM Thermal Battery for a Data Centre")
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


# ---------------- animated background ----------------
def inject_background(state):
    """Thermal-themed animated background that reacts to the simulation result.
    state: "ok" | "warning" | "critical"
    """
    palette = {                      # accent 1, accent 2
        "ok":       ("#00e5ff", "#2979ff"),
        "warning":  ("#ffb300", "#ff6d00"),
        "critical": ("#ff1744", "#d50000"),
    }
    a1, a2 = palette[state]
    n_heat, n_cold = {"ok": (10, 24), "warning": (20, 14), "critical": (32, 6)}[state]

    rng = random.Random(7)           # fixed seed: particles don't jump on every rerun
    particles = []
    for kind, n in (("heat", n_heat), ("cold", n_cold)):
        for _ in range(n):
            particles.append(
                f'<span class="p {kind}" style="--x:{rng.uniform(0, 100):.1f}%;'
                f'--s:{rng.uniform(3, 9):.1f}px;--d:{rng.uniform(9, 20):.1f}s;'
                f'--dl:-{rng.uniform(0, 20):.1f}s;--dx:{rng.uniform(-60, 60):.0f}px"></span>'
            )

    css = f"""
:root{{--a1:{a1};--a2:{a2};--hot:#ff7043;--cold:#7fdcff}}
html,body{{background:#05080f}}
.stApp{{isolation:isolate;background:radial-gradient(ellipse at 20% 0%,#0e1c2e 0%,#070c16 55%,#04060b 100%)!important}}
[data-testid="stAppViewContainer"],[data-testid="stMain"],[data-testid="stMainBlockContainer"],[data-testid="stHeader"]{{background:transparent!important}}
[data-testid="stSidebar"]{{background:rgba(8,14,24,.72)!important;backdrop-filter:blur(14px);border-right:1px solid rgba(255,255,255,.07)}}
.btms-bg{{position:fixed;inset:0;z-index:-1;pointer-events:none;overflow:hidden}}
.btms-bg .orb{{position:absolute;border-radius:50%;filter:blur(90px);opacity:.38}}
.btms-bg .o1{{width:46vw;height:46vw;left:-12vw;top:-14vw;background:radial-gradient(circle,var(--a1),transparent 65%);animation:drift1 22s ease-in-out infinite alternate}}
.btms-bg .o2{{width:40vw;height:40vw;right:-10vw;top:18vh;background:radial-gradient(circle,var(--a2),transparent 65%);animation:drift2 26s ease-in-out infinite alternate}}
.btms-bg .o3{{width:34vw;height:34vw;left:30vw;bottom:-16vw;background:radial-gradient(circle,var(--hot),transparent 65%);opacity:.22;animation:drift1 30s ease-in-out infinite alternate-reverse}}
.btms-bg .dots{{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.07) 1px,transparent 1px);background-size:28px 28px;opacity:.5}}
.btms-bg .floor{{position:absolute;left:-50%;width:200%;bottom:-2vh;height:55vh;transform:perspective(520px) rotateX(63deg);transform-origin:50% 100%;background-image:linear-gradient(var(--a1) 1px,transparent 1px),linear-gradient(90deg,var(--a1) 1px,transparent 1px);background-size:64px 64px;opacity:.22;-webkit-mask-image:linear-gradient(to top,#000 10%,transparent 90%);mask-image:linear-gradient(to top,#000 10%,transparent 90%);animation:gridmove 5s linear infinite}}
.btms-bg .scan{{position:absolute;left:0;right:0;height:140px;background:linear-gradient(to bottom,transparent,color-mix(in srgb,var(--a1) 14%,transparent),transparent);animation:scan 9s linear infinite}}
.btms-bg .vig{{position:absolute;inset:0;background:radial-gradient(ellipse at center,transparent 45%,rgba(0,0,0,.55) 100%)}}
.btms-bg .p{{position:absolute;left:var(--x);width:var(--s);height:var(--s);border-radius:50%;opacity:0;animation-duration:var(--d);animation-delay:var(--dl);animation-iteration-count:infinite;animation-timing-function:linear}}
.btms-bg .p.heat{{bottom:-20px;background:var(--hot);box-shadow:0 0 12px 3px rgba(255,112,67,.55);animation-name:rise}}
.btms-bg .p.cold{{top:-20px;background:var(--cold);box-shadow:0 0 10px 2px rgba(127,220,255,.55);animation-name:fall}}
@keyframes rise{{0%{{transform:translate(0,0) scale(.6);opacity:0}}12%{{opacity:.8}}100%{{transform:translate(var(--dx),-110vh) scale(1.4);opacity:0}}}}
@keyframes fall{{0%{{transform:translate(0,0);opacity:0}}12%{{opacity:.85}}100%{{transform:translate(var(--dx),110vh);opacity:0}}}}
@keyframes drift1{{from{{transform:translate(0,0) scale(1)}}to{{transform:translate(9vw,7vh) scale(1.25)}}}}
@keyframes drift2{{from{{transform:translate(0,0) scale(1.1)}}to{{transform:translate(-10vw,-6vh) scale(.9)}}}}
@keyframes gridmove{{from{{background-position:0 0}}to{{background-position:0 64px}}}}
@keyframes scan{{from{{top:-160px}}to{{top:100vh}}}}
[data-testid="stMainBlockContainer"] h1{{background:linear-gradient(90deg,#fff 30%,var(--a1));-webkit-background-clip:text;background-clip:text;-webkit-text-fill-color:transparent}}
[data-testid="stMetric"]{{background:rgba(255,255,255,.045);border:1px solid rgba(255,255,255,.09);border-radius:14px;padding:14px 16px;backdrop-filter:blur(10px);box-shadow:0 0 26px -12px var(--a1)}}
[data-testid="stImage"] img{{border-radius:14px;box-shadow:0 12px 40px -14px var(--a1)}}
@media (prefers-reduced-motion:reduce){{.btms-bg *{{animation:none!important}}}}
"""
    html = (
        "<style>" + css + "</style>"
        '<div class="btms-bg"><div class="orb o1"></div><div class="orb o2"></div>'
        '<div class="orb o3"></div><div class="dots"></div><div class="floor"></div>'
        '<div class="scan"></div>' + "".join(particles) + '<div class="vig"></div></div>'
    )
    # drop blank/indented lines so Streamlit's markdown doesn't treat it as a code block
    html = "\n".join(line.strip() for line in html.splitlines() if line.strip())
    st.markdown(html, unsafe_allow_html=True)


if (with_pcm.Temperature_C >= CRITICAL_T).any():
    inject_background("critical")
elif (with_pcm.Temperature_C >= WARNING_T).any():
    inject_background("warning")
else:
    inject_background("ok")


# ---------------- animated cursor ----------------
def inject_cursor():
    """Glowing dot + trailing ring + particle trail + click ripple.
    Runs as JS inside a zero-height component and draws on the parent page."""
    js = """
<script>
(function () {
  const P = window.parent, D = P.document;
  if (P.matchMedia && P.matchMedia("(pointer: coarse)").matches) return;   // skip touch devices
  if (P.__btmsCursor) P.__btmsCursor();                                    // clean up previous run

  const css = D.createElement("style");
  css.textContent = `
    html, body, .stApp, .stApp * { cursor: none !important; }
    .stApp input[type=text], .stApp input[type=number], .stApp textarea { cursor: text !important; }
    #btms-dot, #btms-ring { position: fixed; left: 0; top: 0; pointer-events: none; z-index: 100000;
      border-radius: 50%; will-change: transform; }
    #btms-dot  { width: 8px; height: 8px; margin: -4px 0 0 -4px; background: var(--a1, #00e5ff);
      box-shadow: 0 0 14px 3px var(--a1, #00e5ff); }
    #btms-ring { width: 38px; height: 38px; margin: -19px 0 0 -19px; border: 1.5px solid var(--a1, #00e5ff);
      opacity: .75; transition: width .25s, height .25s, margin .25s, background .25s, opacity .25s; }
    #btms-ring.hover { width: 64px; height: 64px; margin: -32px 0 0 -32px;
      background: color-mix(in srgb, var(--a1, #00e5ff) 14%, transparent); opacity: 1; }
    #btms-ring.down { width: 26px; height: 26px; margin: -13px 0 0 -13px; }
    #btms-fx { position: fixed; inset: 0; pointer-events: none; z-index: 99999; }
  `;
  D.head.appendChild(css);

  const dot = D.createElement("div");  dot.id = "btms-dot";
  const ring = D.createElement("div"); ring.id = "btms-ring";
  const cv = D.createElement("canvas"); cv.id = "btms-fx";
  D.body.append(cv, ring, dot);
  const ctx = cv.getContext("2d");

  function resize() { cv.width = P.innerWidth; cv.height = P.innerHeight; }
  resize(); P.addEventListener("resize", resize);

  const accent = () => (P.getComputedStyle(D.documentElement).getPropertyValue("--a1").trim() || "#00e5ff");
  let mx = P.innerWidth / 2, my = P.innerHeight / 2, rx = mx, ry = my, lx = mx, ly = my;
  const parts = [], waves = [];

  function spawn(x, y, n, speed, hot) {
    for (let i = 0; i < n; i++) {
      const a = Math.random() * 6.283, s = Math.random() * speed;
      parts.push({ x, y, vx: Math.cos(a) * s, vy: Math.cos(a + 1.6) * s - (hot ? 0.4 : 0),
                   r: 1.5 + Math.random() * 3, life: 1, color: hot ? "#ff7043" : accent() });
    }
  }

  function onMove(e) {
    mx = e.clientX; my = e.clientY;
    const dist = Math.hypot(mx - lx, my - ly);
    if (dist > 6) { spawn(mx, my, 1 + (dist > 30 ? 1 : 0), 0.8, Math.random() < 0.3); lx = mx; ly = my; }
    const t = e.target;
    const hov = t.closest && t.closest("button, a, [role=slider], [data-baseweb=select], input, summary, label");
    ring.classList.toggle("hover", !!hov);
  }
  function onDown() { ring.classList.add("down");
    waves.push({ x: mx, y: my, r: 8, life: 1 }); spawn(mx, my, 16, 3.5, false); spawn(mx, my, 6, 3, true); }
  function onUp() { ring.classList.remove("down"); }
  D.addEventListener("mousemove", onMove);
  D.addEventListener("mousedown", onDown);
  D.addEventListener("mouseup", onUp);

  let raf;
  function loop() {
    rx += (mx - rx) * 0.16; ry += (my - ry) * 0.16;                 // ring lags behind the dot
    dot.style.transform = `translate(${mx}px, ${my}px)`;
    ring.style.transform = `translate(${rx}px, ${ry}px)`;

    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.globalCompositeOperation = "lighter";
    for (let i = parts.length - 1; i >= 0; i--) {
      const p = parts[i];
      p.x += p.vx; p.y += p.vy; p.vx *= 0.96; p.vy *= 0.96; p.life -= 0.028;
      if (p.life <= 0) { parts.splice(i, 1); continue; }
      ctx.globalAlpha = p.life * 0.9; ctx.fillStyle = p.color;
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r * p.life + 0.4, 0, 6.283); ctx.fill();
    }
    for (let i = waves.length - 1; i >= 0; i--) {
      const w = waves[i]; w.r += 4; w.life -= 0.03;
      if (w.life <= 0) { waves.splice(i, 1); continue; }
      ctx.globalAlpha = w.life * 0.8; ctx.strokeStyle = accent(); ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(w.x, w.y, w.r, 0, 6.283); ctx.stroke();
    }
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
    raf = P.requestAnimationFrame(loop);
  }
  loop();

  P.__btmsCursor = function () {                                    // called on next Streamlit rerun
    P.cancelAnimationFrame(raf);
    D.removeEventListener("mousemove", onMove); D.removeEventListener("mousedown", onDown);
    D.removeEventListener("mouseup", onUp); P.removeEventListener("resize", resize);
    css.remove(); dot.remove(); ring.remove(); cv.remove();
  };
})();
</script>
"""
    components.html(js, height=0)


inject_cursor()

# ---------------- KPI row ----------------
def minutes_above(df, limit):
    return int((df.Temperature_C >= limit).sum())

total_cost = pcm_price * pcm_mass + other_cost
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("PCM capacity", f"{cap:.2f} kWh")
c2.metric("Peak temp, with BTMS", f"{with_pcm.Temperature_C.max():.1f} °C",
          f"{with_pcm.Temperature_C.max() - without.Temperature_C.max():.1f} °C vs none",
          delta_color="inverse")
c3.metric("Peak temp, no BTMS", f"{without.Temperature_C.max():.1f} °C")
c4.metric(f"Minutes ≥ {WARNING_T:.0f} °C (with / without)",
          f"{minutes_above(with_pcm, WARNING_T)} / {minutes_above(without, WARNING_T)}")
c5.metric("Cost per kWh stored", f"₹{total_cost / cap:,.0f}" if cap > 0 else "n/a")

if (with_pcm.Temperature_C >= CRITICAL_T).any():
    st.error(f"Critical temperature ({CRITICAL_T:.0f} °C) is reached even with BTMS. "
             "Increase PCM mass, discharge rate or chiller capacity.")
elif (with_pcm.Temperature_C >= WARNING_T).any():
    st.warning(f"Temperature exceeds the {WARNING_T:.0f} °C warning level with BTMS.")
else:
    st.success("With BTMS the room stays below the warning temperature for the whole run.")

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
    ax.plot(without.Time_h, without.Temperature_C, label="Without BTMS")
    ax.plot(with_pcm.Time_h, with_pcm.Temperature_C, label="With BTMS")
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
    st.subheader("Operating modes (with BTMS)")
    st.bar_chart(modes)

# ---------------- data ----------------
with st.expander("Raw simulation data"):
    st.dataframe(with_pcm, width="stretch")
    st.download_button("Download CSV", with_pcm.to_csv(index=False),
                       "btms_results.csv", "text/csv")
