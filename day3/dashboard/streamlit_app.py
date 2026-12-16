import os

import httpx
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Campus Energy Audit", page_icon="⚡", layout="wide")

st.title("Campus Energy Audit")
st.write("Find which campus building to investigate for after-hours electricity use.")

api_url = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/")

try:
    response = httpx.get(f"{api_url}/readings", timeout=15)
    response.raise_for_status()
except httpx.HTTPError:
    st.error("Could not load readings. Check that your FastAPI terminal is still running.")
    st.stop()

payload = response.json()
readings = pd.DataFrame(payload["readings"])
st.caption(f"{payload['data_source']} · {readings['date'].min()} to {readings['date'].max()}")

# Flag only electricity used above the building's after-hours baseline.
excess = (readings["energy_kwh"] - readings["baseline_kwh"]).clip(lower=0)
readings["flagged_kwh"] = excess.where(readings["after_hours"].eq(1), 0)

ranking = (
    readings.groupby("building", as_index=False)["flagged_kwh"]
    .sum()
    .sort_values("flagged_kwh", ascending=False)
)

st.subheader("Which building should we investigate first?")
rank_chart = px.bar(
    ranking,
    x="flagged_kwh",
    y="building",
    orientation="h",
    labels={"flagged_kwh": "Flagged after-hours use (kWh)", "building": "Building"},
    color_discrete_sequence=["#137C80"],
)
rank_chart.update_yaxes(autorange="reversed")
st.plotly_chart(rank_chart)

building = st.selectbox("Inspect a building", ranking["building"].tolist())
selected = readings[readings["building"].eq(building)]
flagged_total = selected["flagged_kwh"].sum()

st.subheader(f"After-hours heatmap · {building}")
st.caption("Darker cells show more electricity used above the after-hours baseline.")
heatmap_data = selected.pivot(index="date", columns="hour", values="flagged_kwh")
heatmap = px.imshow(
    heatmap_data,
    aspect="auto",
    color_continuous_scale=["#FFF8E7", "#F7BD55", "#B84320"],
    zmin=0,
    labels={"x": "Hour of day (24-hour clock)", "y": "Date", "color": "Flagged kWh"},
)
heatmap.update_xaxes(dtick=2)
st.plotly_chart(heatmap)

st.subheader("Test a savings scenario")
reduction = st.slider("Reduce flagged after-hours use by (%)", 0, 100, 20)

with st.expander("Edit calculation assumptions"):
    st.caption("Illustrative values for this demo. Change them to match your scenario.")
    tariff = st.number_input("Electricity tariff (₹/kWh)", min_value=0.0, value=8.0)
    factor = st.number_input("Grid emissions factor (kg CO₂e/kWh)", min_value=0.0, value=0.70)

saved_kwh = flagged_total * reduction / 100
energy, cost, carbon = st.columns(3)
energy.metric("Electricity saved", f"{saved_kwh:,.1f} kWh")
cost.metric("Estimated cost saved", f"₹{saved_kwh * tariff:,.2f}")
carbon.metric("Estimated emissions avoided", f"{saved_kwh * factor:,.1f} kg CO₂e")