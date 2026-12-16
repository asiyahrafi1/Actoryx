import os

import httpx
import streamlit as st

st.set_page_config(page_title="Campus Energy Calculator", page_icon="⚡")
st.title("Campus Energy Calculator")
api = os.getenv("API_URL", "http://127.0.0.1:8011").rstrip("/")


def call(path, **params):
    try:
        response = httpx.get(f"{api}{path}", params=params, timeout=12)
        result = response.json()
        if response.is_error:
            detail = result.get("detail") if isinstance(result, dict) else None
            st.error(detail if isinstance(detail, str) else "The API rejected the inputs.")
            return None
        return result
    except (httpx.HTTPError, ValueError):
        st.error("Could not reach the calculator API. Check that FastAPI is running and API_URL is correct.")
        return None


arithmetic, appliance, monthly = st.tabs(["Arithmetic", "Appliance cost", "Monthly bill"])
with arithmetic:
    with st.form("arithmetic"):
        a = st.number_input("First number", value=12.0)
        b = st.number_input("Second number", value=3.0)
        operation = st.selectbox("Operation", ["Add", "Subtract", "Multiply", "Divide"])
        calculate = st.form_submit_button("Calculate")
    if calculate:
        codes = {"Add": "add", "Subtract": "sub", "Multiply": "mul", "Divide": "div"}
        result = call("/calculate", a=a, b=b, op=codes[operation])
        if result is not None:
            st.metric("Result", result["result"])

with appliance:
    with st.form("appliance"):
        watts = st.number_input("Appliance power (W)", 0.0, 50000.0, 1500.0)
        hours = st.number_input("Hours used per day", 0.0, 24.0, 8.0)
        rate = st.number_input("Electricity rate (₹/kWh)", 0.0, 50.0, 8.0)
        estimate = st.form_submit_button("Estimate cost")
    if estimate:
        result = call("/energy-cost", watts=watts, hours=hours, rate=rate)
        if result is not None:
            energy, daily, month = st.columns(3)
            energy.metric("Energy per day", f"{result['units']:.3f} kWh")
            daily.metric("Cost per day", f"₹{result['cost_rs']:,.2f}")
            month.metric("Cost over 30 days", f"₹{result['monthly_cost_rs']:,.2f}")

with monthly:
    st.caption("Illustrative rates of ₹3, ₹4.50 and ₹6.50 per kWh. The estimate covers energy charges.")
    with st.form("monthly"):
        units = st.number_input("Monthly use (kWh)", 0.0, 1000000.0, 250.0)
        estimate = st.form_submit_button("Calculate slab charges")
    if estimate:
        result = call("/bill", units=units)
        if result is not None:
            st.metric("Estimated energy charges", f"₹{result['bill_rs']:,.2f}")
            st.dataframe(result["slabs"], hide_index=True)

with st.expander("Recent calculations"):
    if st.button("Load history"):
        rows = call("/history", limit=8)
        if rows is not None:
            st.dataframe(
                [{"Time (UTC)": row["at"], "Calculation": row["kind"],
                  "Result": row["result"]} for row in rows],
                hide_index=True,
            )
