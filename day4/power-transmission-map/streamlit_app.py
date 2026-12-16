from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Power Transmission Map", page_icon="⚡", layout="wide")
st.title("Power Transmission Map")
st.write("Follow an illustrative electricity supply path from hydropower to a Hyderabad-area consumer.")
st.caption("Connecting lines follow the supplied row order. Actual grid connections and line routes have not been verified.")

data = pd.read_csv(Path(__file__).with_name("power_TR.csv"))
stages = {
    "Generation": ("#16E0E8", "Water turns a turbine connected to a generator."),
    "Power evacuation": ("#60A5FA", "The station switchyard transfers generated power to the grid. A step-up transformer raises the voltage for transmission."),
    "Transmission": ("#FBBF24", "The high-voltage network carries bulk electricity toward receiving substations."),
    "Distribution": ("#55E68A", "Substations reduce voltage in stages. Local feeders carry electricity toward consumers."),
    "Load (consumer)": ("#E879F9", "At the end of the illustrated sequence, a consumer uses the delivered electrical energy."),
}

view = st.radio("Map view", ["Full route", "Follow the supply"], horizontal=True)
last = len(data)
if view == "Follow the supply":
    last = st.slider("Reveal supply stages", 1, len(data), 1)

visible = data.iloc[:last]
map_column, details = st.columns([3, 1])
figure = go.Figure()
legend_entries = set()

# The destination stage determines the colour of each connecting segment.
for index in range(1, last):
    pair = visible.iloc[index - 1 : index + 1]
    stage = pair.iloc[-1]["FUNCTION"]
    line_stage = "Generation" if stage == "Power evacuation" else stage
    color = stages[line_stage][0]

    if line_stage in {"Generation", "Transmission"}:
        figure.add_trace(go.Scattermap(
            lat=pair["LATITUDE"], lon=pair["LONGITUDE"], mode="lines",
            line=dict(color=color, width=12), opacity=0.22,
            hoverinfo="skip", showlegend=False,
        ))

    figure.add_trace(go.Scattermap(
        lat=pair["LATITUDE"], lon=pair["LONGITUDE"], mode="lines",
        line=dict(color=color, width=4), name=line_stage,
        showlegend=line_stage not in legend_entries,
        hoverinfo="skip",
    ))
    legend_entries.add(line_stage)

figure.add_trace(go.Scattermap(
    lat=visible["LATITUDE"], lon=visible["LONGITUDE"], mode="markers",
    marker=dict(size=12, color=[stages[stage][0] for stage in visible["FUNCTION"]]),
    text=visible["LOCATION"], customdata=visible["FUNCTION"],
    hovertemplate="%{text}<br>%{customdata}<extra></extra>",
    showlegend=False,
))
figure.update_layout(
    map=dict(
        style="carto-darkmatter",
        center=dict(lat=data["LATITUDE"].mean(), lon=data["LONGITUDE"].mean()),
        zoom=7.2,
    ),
    height=580, margin=dict(l=0, r=0, t=0, b=0),
    legend=dict(orientation="h", y=-0.03, x=0),
)

with map_column:
    st.plotly_chart(figure, use_container_width=True)
with details:
    labels = [f"{i + 1}. {name}" for i, name in enumerate(visible["LOCATION"])]
    st.selectbox("Inspect a point", labels, index=last - 1, key=f"point_{last}")
    index = labels.index(st.session_state[f"point_{last}"])
    point = visible.iloc[index]
    st.subheader(point["LOCATION"])
    st.write(f"**{point['FUNCTION']}**")
    st.write(stages[point["FUNCTION"]][1])
    st.caption(f"{point['LATITUDE']:.6f}° N · {point['LONGITUDE']:.6f}° E")

with st.expander("View source coordinates"):
    st.dataframe(data, hide_index=True)
    st.download_button("Download coordinate CSV", data.to_csv(index=False), "power_TR.csv", "text/csv")
