from datetime import date
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import gettempdir

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI(title="Campus Energy Monitoring")
DATABASE = Path(gettempdir()) / "actoryx_day2_weekly.sqlite3"
WEEK = [("Mon", 19, 480), ("Tue", 20, 510), ("Wed", 21, 465),
        ("Thu", 22, 535), ("Fri", 23, 490), ("Sat", 24, 280), ("Sun", 25, 180)]
BUILDINGS = [("Academic", 1275, "#39c2ee"), ("Laboratories", 925, "#50d99b"),
             ("Library", 405, "#ffd678"), ("Administration", 335, "#9e8df4")]
TARGET = 500
RATE = 8


@app.get("/")
def home():
    return {"project": "Campus Energy Monitoring", "dashboard": "/dashboard", "docs": "/docs"}


@app.get("/readings")
def readings():
    with closing(sqlite3.connect(DATABASE)) as connection, connection:
        connection.execute("CREATE TABLE IF NOT EXISTS daily (day INTEGER PRIMARY KEY, label TEXT, kwh INTEGER)")
        connection.executemany(
            "INSERT OR IGNORE INTO daily (label, day, kwh) VALUES (?, ?, ?)", WEEK
        )
        rows = connection.execute("SELECT label, day, kwh FROM daily ORDER BY day").fetchall()
    return [{"weekday": name, "date": f"2026-10-{day}", "kwh": kwh} for name, day, kwh in rows]


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    week = readings()
    total = sum(row["kwh"] for row in week)
    peak = max(week, key=lambda row: row["kwh"])
    bars = "".join(
        f'<div class="slot"><div class="bar" style="--height:{100 * row["kwh"] / 650:.2f}%">'
        f'<b>{row["kwh"]}</b></div><span>{row["weekday"]}</span></div>'
        for row in week
    )
    shares, arcs = [], []
    offset = 0
    building_total = sum(amount for _, amount, _ in BUILDINGS)
    for name, amount, color in BUILDINGS:
        share = 100 * amount / building_total
        shares.append(f'<li><i style="background:{color}"></i>{name}<b>{share:.1f}%</b></li>')
        arcs.append(f"{color} {offset:.6f}% {offset + share:.6f}%")
        offset += share
    above_target = [row for row in week if row["kwh"] > TARGET]
    above_dates = ", ".join(date.fromisoformat(row["date"]).strftime("%a %d %b") for row in above_target)
    lead_name, lead_energy, _ = max(BUILDINGS, key=lambda building: building[1])
    lowest = min(week, key=lambda row: row["kwh"])
    lowest_day = date.fromisoformat(lowest["date"]).strftime("%A")
    table = "".join(
        f'<tr><th scope="row">{date.fromisoformat(row["date"]):%d %b %Y}</th>'
        f'<td>{date.fromisoformat(row["date"]):%A}</td><td>{row["kwh"]}</td>' 
        f'<td>₹{row["kwh"] * RATE:,.2f}</td>'
        f'<td class="{"above" if row["kwh"] > TARGET else "within"}">'
        f'{"Above target" if row["kwh"] > TARGET else "Within target"}</td></tr>'  for row in week
    )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Campus Energy Overview</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;background:#0a1420;color:#eff8ff;font:16px system-ui,sans-serif}}
header{{padding:24px 3%;border-bottom:1px solid #243443;color:#45c7f1;letter-spacing:.13em;font-weight:750}}
header span{{color:#adbed1;letter-spacing:normal;font-weight:400;margin-left:18px}}
main{{max-width:1740px;margin:auto;padding:28px 4% 56px}}
h1{{margin:0 0 10px;font-size:clamp(28px,3vw,38px)}} h2{{font-size:22px;margin:0 0 10px}}
p,small,.label,li{{color:#adc2d7}} .intro{{display:flex;justify-content:space-between;gap:12px;align-items:start;flex-wrap:wrap}}
.badge{{border:1px solid #60491e;background:#332918;color:#ffd678;padding:9px 12px;border-radius:7px;font-size:13px}}
.cards,.charts{{display:grid;gap:18px;margin:24px 0}}
.cards{{grid-template-columns:repeat(auto-fit,minmax(195px,1fr))}}
.charts{{grid-template-columns:minmax(0,3fr) minmax(0,2fr)}}
.card,section{{background:#101e2e;border:1px solid #24384a;border-radius:16px;padding:22px}}
.card{{border-top:2px solid #4bc3e8}} .value{{display:block;font-size:clamp(25px,3vw,38px);font-weight:750;margin:11px 0 5px}}
.value small{{font-size:15px}}
.legend{{font-size:14px}} .legend b{{color:#ffd678;margin-left:14px}}
.plot{{height:280px;display:flex;position:relative;margin:28px 0 22px;border-bottom:1px solid #33485c;
background:repeating-linear-gradient(to top,transparent 0 calc(25% - 1px),#263849 calc(25% - 1px) 25%)}}
.target{{position:absolute;bottom:{100 * TARGET / 650:.4f}%;left:0;right:0;border-top:2px dashed #ffd678;z-index:2}}
.slot{{position:relative;flex:1;display:flex;align-items:flex-end;justify-content:center;min-width:0}}
.slot span{{position:absolute;bottom:-24px;color:#adc2d7;font-size:13px}}
.bar{{height:var(--height);width:57%;position:relative;border-radius:6px 6px 0 0;background:linear-gradient(#49c5ef,#2cb6e1)}}
.bar b{{position:absolute;left:50%;transform:translateX(-50%);top:-23px;font-size:14px}}
.share{{display:flex;gap:20px;align-items:center;flex-wrap:wrap;margin-top:24px}}
.ring{{width:clamp(145px,14vw,215px);aspect-ratio:1;border-radius:50%;background:conic-gradient({', '.join(arcs)});display:grid;place-items:center}}
.hole{{width:74%;aspect-ratio:1;border-radius:50%;background:#101e2e;display:grid;align-content:center;text-align:center}}
.hole strong{{font-size:clamp(22px,3vw,34px)}} ul{{list-style:none;padding:0;margin:0;flex:1;min-width:150px}}
li{{display:flex;align-items:center;gap:8px;padding:9px 0}} li b{{margin-left:auto;color:#eff8ff}}
i{{width:10px;height:10px;border-radius:50%;flex:none}} a{{color:#7dd3fc}}
section+section{{margin-top:22px}} .charts section+section{{margin-top:0}}
.findings{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:22px;margin-top:22px}}
.findings article{{border-left:3px solid #39c2ee;padding-left:15px}}
.findings p{{margin:10px 0 0}}
.table-wrap{{overflow-x:auto}} table{{border-collapse:collapse;width:100%;min-width:580px}}
th,td{{text-align:left;padding:16px 12px;border-bottom:1px solid #293b4d}}
thead th{{color:#adc2d7;font-weight:500}} tbody th{{font-weight:500}}
.above{{color:#ffd678}} .within{{color:#50d99b}}
footer{{margin-top:22px;color:#adc2d7;font-size:14px}}
@media(max-width:850px){{.charts{{grid-template-columns:1fr}}}}
</style>
<header>⚡ CAMPUS ENERGY <span>Weekly Performance Monitor</span></header>
<main>
<div class="intro"><div><h1>Campus Energy Overview</h1><p>My College Campus · 19 Oct 2026 – 25 Oct 2026</p></div>
<span class="badge">DEMONSTRATION DATA</span></div>
<div class="cards">
<div class="card"><span class="label">Total consumption</span><span class="value">{total:,} <small>kWh</small></span><small>7-day monitoring period</small></div>
<div class="card"><span class="label">Daily average</span><span class="value">{total / len(week):,.1f} <small>kWh/day</small></span><small>Target: {TARGET} kWh/day</small></div>
<div class="card"><span class="label">Estimated energy cost</span><span class="value">₹{total * RATE:,}</span><small>Energy charge: ₹{RATE:.2f}/kWh</small></div>
<div class="card"><span class="label">Highest-use day</span><span class="value">{peak['kwh']} <small>kWh</small></span><small>Thursday · {peak['date'][-2:]} Oct</small></div>
</div>
<div class="charts">
<section><h2>Daily Consumption vs Target</h2><p class="legend">● Consumption <b>– – –</b> Target: {TARGET} kWh</p>
<div class="plot" role="img" aria-label="Weekly consumption bar chart. Values are listed in the readings table.">{bars}<div class="target"></div></div></section>
<section><h2>Building Energy Share</h2><p>Share of monitored weekly consumption</p>
<div class="share"><div class="ring" aria-hidden="true"><div class="hole"><strong>{building_total:,}</strong><small>kWh · weekly total</small></div></div><ul>{''.join(shares)}</ul></div></section>
</div>
<section><h2>Key Findings</h2>
<div class="findings">
<article><strong>{len(above_target)} days above target</strong><p>{above_dates} exceeded {TARGET} kWh.</p></article>
<article><strong>{lead_name} leads</strong><p>{lead_energy:,} kWh used during the week.</p></article>
<article><strong>Lowest use: {lowest_day}</strong><p>{lowest['kwh']} kWh. Check operating hours before interpreting efficiency.</p></article>
</div></section>
<section><h2>Daily Monitoring Record</h2>
<div class="table-wrap"><table><thead><tr><th>Date</th><th>Day</th><th>Energy (kWh)</th><th>Estimated cost</th><th>Against target</th></tr></thead><tbody>{table}</tbody></table></div>
<p><small>Monitoring period: {len(week)} days　 ·　 Buildings: {len(BUILDINGS)}　 ·　 Data entry: manual　 ·　 Units: kWh · ₹</small></p></section>
<footer>Sample readings for demonstration. Reconstructed from dashboard screenshots. Building totals except Academic were estimated from the displayed shares. <a href="/docs">API documentation</a></footer>
</main></html>"""
