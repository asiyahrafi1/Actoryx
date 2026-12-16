import os

import httpx
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Campus Energy Audit AI", page_icon="⚡", layout="wide")
st.title("Campus Energy Audit AI")
st.caption("Simulated campus readings · 1–7 December 2026")
api_url = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/")


@st.cache_data(ttl=120)
def load_readings(url):
    response = httpx.get(f"{url}/readings", timeout=15)
    response.raise_for_status()
    return pd.DataFrame(response.json())


try:
    data = load_readings(api_url)
except (httpx.HTTPError, ValueError):
    st.error("Could not load readings. Check the FastAPI server and API_URL.")
    st.stop()

ranking = data.groupby("building", as_index=False)["flagged_kwh"].sum().sort_values("flagged_kwh", ascending=False)
with st.sidebar:
    building = st.selectbox("Building", ranking["building"].tolist())
    reduction = st.slider("Reduce flagged use (%)", 0, 100, 20)
    tariff = st.number_input("Tariff (₹/kWh)", 0.0, 100.0, 8.0)
    factor = st.number_input("Grid factor (kg CO₂e/kWh)", 0.0, 5.0, 0.70)
    st.caption("Illustrative tariff and emissions factor.")

selected = data[data["building"].eq(building)]
flagged = round(selected["flagged_kwh"].sum(), 2)
saved = flagged * reduction / 100
first, second, third, fourth = st.columns(4)
first.metric("Flagged after-hours use", f"{flagged:.2f} kWh")
second.metric("Scenario energy saved", f"{saved:.2f} kWh")
third.metric("Scenario cost saved", f"₹{saved * tariff:.2f}")
fourth.metric("Scenario CO₂e avoided", f"{saved * factor:.2f} kg")

audit, assistant, agent = st.tabs(["Building audit", "Ask the audit", "MCP investigation"])
with audit:
    left, right = st.columns([1, 1.4])
    with left:
        st.subheader("Buildings to investigate")
        chart = px.bar(ranking, x="flagged_kwh", y="building", orientation="h",
                       color_discrete_sequence=["#078F89"],
                       labels={"flagged_kwh": "Flagged kWh", "building": "Building"})
        chart.update_yaxes(autorange="reversed")
        st.plotly_chart(chart)
    with right:
        st.subheader(f"After-hours heatmap · {building}")
        heat = selected.pivot(index="date", columns="hour", values="flagged_kwh")
        chart = px.imshow(heat, aspect="auto", color_continuous_scale=["#FFF6DC", "#F4AA42", "#A33714"],
                          zmin=0, labels={"x": "Hour", "y": "Date", "color": "Flagged kWh"})
        chart.update_xaxes(dtick=2)
        st.plotly_chart(chart)
    st.caption("Flagged use is electricity above the building’s assumed baseline during closed hours. Savings are scenario estimates.")

with assistant:
    st.subheader("Ask about the current audit")
    st.caption("Use the sidebar to set the building and savings assumptions. Answers include the readings or inputs used.")
    with st.form("audit_question"):
        choice = st.selectbox("Suggested question", [
            "Which building should I investigate first?",
            "What hours drive flagged use for the selected building?",
            "How much would the selected scenario save?",
            "Write my own question",
        ])
        custom = st.text_input("Your own question", max_chars=400)
        submitted = st.form_submit_button("Ask the audit")
    if submitted:
        question = custom.strip() if choice == "Write my own question" else choice
        if not question:
            st.info("Enter a question or choose one of the suggestions.")
        else:
            with st.spinner("Checking the audit data…"):
                try:
                    response = httpx.post(f"{api_url}/ask-audit", json={
                        "question": question, "building": building, "reduction": reduction,
                        "tariff": tariff, "emissions_factor": factor,
                    }, timeout=30)
                    if response.is_error:
                        detail = response.json().get("detail", "The audit service returned an error.")
                        st.error(detail if isinstance(detail, str) else "The audit request was invalid.")
                    else:
                        result = response.json()
                        st.markdown(result["answer"])
                        if result["evidence"]:
                            st.dataframe(result["evidence"], hide_index=True)
                except (httpx.HTTPError, ValueError):
                    st.error("Could not reach the audit assistant. Check the FastAPI server.")

with agent:
    st.subheader("Run a read-only audit investigation")
    st.caption("The agent can use more than one MCP tool. Use the sidebar to set the building and savings assumptions.")
    with st.form("agent_question"):
        prompt = st.text_input(
            "Investigation question",
            value="Rank the buildings, find the peak flagged hours for the selected building, and estimate savings for the current scenario.",
            max_chars=400,
        )
        run = st.form_submit_button("Run investigation")
    if run and not prompt.strip():
        st.info("Enter a question about the audit.")
    if run and prompt.strip():
        with st.spinner("Running the MCP investigation…"):
            try:
                response = httpx.post(
                    f"{api_url}/ask-agent",
                    json={
                        "question": prompt.strip(),
                        "building": building,
                        "reduction": reduction,
                        "tariff": tariff,
                        "emissions_factor": factor,
                    },
                    timeout=60,
                )
                response.raise_for_status()
                results = response.json()["results"]
                if not results:
                    st.info("Try asking about building ranking, peak flagged hours, or savings using the current controls.")
                for result in results:
                    with st.container(border=True):
                        st.caption(f"MCP tool: {result['tool']}")
                        st.markdown(result["answer"])
                        st.dataframe(result["evidence"], hide_index=True)
            except httpx.HTTPStatusError as error:
                detail = error.response.text if error.response.status_code in (502, 503) else ""
                st.error(f"Could not complete the investigation. {detail}")
            except (httpx.RequestError, ValueError, KeyError):
                st.error("Could not read the agent response. Check the FastAPI server and API_URL.")
