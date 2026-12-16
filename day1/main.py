import json
import operator
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from tempfile import gettempdir
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, FiniteFloat

app = FastAPI(title="Campus Energy Calculator API")
DB_PATH = Path(os.environ.get("CALCULATOR_DB", str(Path(gettempdir()) / "asiyah-calculator.sqlite3")))
OPERATIONS = {"add": operator.add, "sub": operator.sub, "mul": operator.mul, "div": operator.truediv}
Number = Annotated[FiniteFloat, Field(ge=-1e12, le=1e12)]


class EnergyInputs(BaseModel):
    watts: FiniteFloat = Field(ge=0, le=50000)
    hours: FiniteFloat = Field(ge=0, le=24)
    rate: FiniteFloat = Field(default=8, ge=0, le=50)


def connect():
    connection = sqlite3.connect(DB_PATH)
    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY, at TEXT, kind TEXT, result TEXT
            )
        """)
    except sqlite3.Error:
        connection.close()
        raise
    return closing(connection)


def record(kind, result):
    with connect() as connection, connection:
        connection.execute(
            "INSERT INTO history (at, kind, result) VALUES (?, ?, ?)",
            (datetime.now(timezone.utc).isoformat(timespec="seconds"), kind, json.dumps(result)),
        )
    return result


@app.get("/")
def home():
    return {"project": "Campus Energy Calculator", "docs": "/docs"}


@app.get("/calculate")
def calculate(a: Number, b: Number, op: Literal["add", "sub", "mul", "div"]):
    if op == "div" and b == 0:
        raise HTTPException(400, "Division by zero is undefined.")
    result = OPERATIONS[op](a, b)
    if not (-float("inf") < result < float("inf")):
        raise HTTPException(400, "The result is outside the supported numeric range.")
    return record("Arithmetic", {"a": a, "b": b, "op": op, "result": result})


def energy_cost(inputs):
    units = Decimal(str(inputs.watts)) * Decimal(str(inputs.hours)) / 1000
    cost = units * Decimal(str(inputs.rate))
    return record("Appliance cost", {
        "inputs": inputs.model_dump(),
        "units": float(units),
        "cost_rs": float(round(cost, 2)),
        "monthly_cost_rs": float(round(cost * 30, 2)),
    })


@app.get("/energy-cost")
def get_energy_cost(inputs: Annotated[EnergyInputs, Query()]):
    return energy_cost(inputs)


@app.post("/energy-cost")
def post_energy_cost(inputs: EnergyInputs):
    return energy_cost(inputs)


@app.get("/bill")
def bill(units: Annotated[FiniteFloat, Query(ge=0, le=1000000)]):
    remaining = Decimal(str(units))
    slabs = []
    total = Decimal(0)
    for name, capacity, rate in [
        ("First 100 kWh", Decimal(100), Decimal("3.00")),
        ("Next 100 kWh", Decimal(100), Decimal("4.50")),
        ("Above 200 kWh", None, Decimal("6.50")),
    ]:
        count = remaining if capacity is None else min(remaining, capacity)
        remaining -= count
        amount = round(count * rate, 2)
        total += amount
        slabs.append({"Slab": name, "kWh": float(count), "Rate (₹/kWh)": float(rate), "Amount (₹)": float(amount)})
    return record("Monthly bill", {"units": units, "bill_rs": float(total), "slabs": slabs})


@app.get("/history")
def history(limit: Annotated[int, Query(ge=1, le=50)] = 8):
    with connect() as connection:
        rows = connection.execute(
            "SELECT at, kind, result FROM history ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [{"at": at, "kind": kind, "result": json.loads(result)} for at, kind, result in rows]
