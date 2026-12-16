import os
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from random import Random
from tempfile import gettempdir
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Campus Energy Audit AI")
DATABASE = Path(gettempdir()) / "asiyah_day4_audit_demo_v1.sqlite3"
BUILDINGS = {
    "Academic Block": (8, 18, 4),
    "Labs": (9, 18, 6),
    "Library": (8, 20, 3),
    "Hostel": (6, 23, 8),
}


def initialize():
    rng = Random(42)
    rows = []
    for day in range(7):
        day_label = (date(2026, 12, 1) + timedelta(days=day)).isoformat()
        for building, (opening, closing, baseline) in BUILDINGS.items():
            for hour in range(24):
                after_hours = not opening <= hour < closing
                energy = baseline + rng.uniform(-0.8, 0.8)
                if not after_hours:
                    energy += rng.uniform(8, 16)
                elif building == "Labs" and 18 <= hour < 23:
                    energy += 7
                rows.append((day_label, hour, building, round(energy * 100), after_hours, baseline * 100))
    with closing_connection() as conn:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS readings (
                    day TEXT, hour INTEGER, building TEXT, energy INTEGER,
                    after_hours INTEGER, baseline INTEGER,
                    PRIMARY KEY (day, hour, building)
                )
            """)
            conn.executemany("INSERT OR IGNORE INTO readings VALUES (?, ?, ?, ?, ?, ?)", rows)


def closing_connection():
    return closing(sqlite3.connect(DATABASE))


initialize()


@app.get("/readings")
def readings():
    with closing_connection() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT day AS date, hour, building, energy / 100.0 AS energy_kwh,
                   CASE WHEN after_hours THEN max(energy - baseline, 0) ELSE 0 END / 100.0 AS flagged_kwh
            FROM readings ORDER BY day, hour, building
        """).fetchall()
    return [dict(row) for row in rows]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=400)
    building: Literal["Academic Block", "Labs", "Library", "Hostel"]
    reduction: int = Field(ge=0, le=100)
    tariff: float = Field(ge=0, le=100)
    emissions_factor: float = Field(ge=0, le=5)


class Route(BaseModel):
    intent: Literal["ranking", "peak_hours", "savings", "unsupported"]


def route_question(question):
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        raise HTTPException(503, "Set GROQ_API_KEY on the FastAPI server.")
    prompt = (
        "Route a campus energy audit question to exactly one intent. "
        "ranking: which building should be investigated first or comparison across buildings. "
        "peak_hours: which hours drive flagged after-hours use. "
        "savings: estimate energy, rupees or emissions from the current scenario controls. "
        "Dates are fixed to the full demo week. Building-specific and scenario questions use "
        "the visible controls only. If a question specifies a different building or percentage "
        "from those controls, a date filter, live data, unrelated topics or multiple requests, use unsupported."
    )
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": "openai/gpt-oss-20b",
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": question},
                ],
                "response_format": {"type": "json_schema", "json_schema": {
                    "name": "audit_intent", "schema": Route.model_json_schema(),
                }},
                "max_completion_tokens": 256,
            },
            timeout=20,
        )
        response.raise_for_status()
        return Route.model_validate_json(response.json()["choices"][0]["message"]["content"]).intent
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        raise HTTPException(502, "Groq could not classify the question. Check the server key or retry.") from None


def answer_from_readings(intent, request):
    if intent == "unsupported":
        return {"answer": "Ask about the building ranking, the highest flagged hours, or savings using the current controls.", "evidence": []}

    expr = "SUM(max(energy - baseline, 0)) / 100.0"
    with closing_connection() as conn:
        if intent == "ranking":
            rows = conn.execute(
                f"SELECT building, {expr} FROM readings WHERE after_hours GROUP BY building ORDER BY 2 DESC, building"
            ).fetchall()
            evidence = [{"Building": name, "Flagged kWh": value} for name, value in rows]
            name, value = rows[0]
            return {"answer": f"Investigate **{name}** first. It recorded **{value:.2f} kWh** above baseline after hours over the demo week.", "evidence": evidence}

        rows = conn.execute(
            f"SELECT hour, {expr} FROM readings WHERE after_hours AND building = ? GROUP BY hour ORDER BY 2 DESC, hour",
            (request.building,),
        ).fetchall()

    if intent == "peak_hours":
        evidence = [{"Hour": f"{hour:02d}:00", "Flagged kWh": value} for hour, value in rows[:5]]
        hour, value = rows[0]
        return {"answer": f"For **{request.building}**, the highest flagged hour starts at **{hour:02d}:00** and totals **{value:.2f} kWh** across the week.", "evidence": evidence}

    flagged = round(sum(value for _, value in rows), 2)
    saved = flagged * request.reduction / 100
    return {
        "answer": f"At **{request.reduction}%** reduction, **{request.building}** could save **{saved:.2f} kWh**, **₹{saved * request.tariff:.2f}**, and **{saved * request.emissions_factor:.2f} kg CO₂e** over the demo week, assuming the avoided electricity would have come from the grid.",
        "evidence": [{
            "Building": request.building, "Flagged kWh": flagged, "Reduction (%)": request.reduction,
            "Tariff (₹/kWh)": request.tariff, "Grid factor (kg CO₂e/kWh)": request.emissions_factor,
        }],
    }


@app.post("/ask-audit")
def ask_audit(request: AskRequest):
    context = (
        f"Selected building: {request.building}. Selected reduction: {request.reduction}%. "
        f"Question: {request.question}"
    )
    return answer_from_readings(route_question(context), request)


@app.post("/ask-agent")
async def ask_agent(request: AskRequest):
    from audit_agent import run_agent

    return await run_agent(request, answer_from_readings)
