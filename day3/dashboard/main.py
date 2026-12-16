import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from random import Random

from fastapi import FastAPI

app = FastAPI(title="Campus Energy Audit API")
DATABASE = Path(__file__).with_name("campus_audit.db")

# Building name, opening hour, closing hour, after-hours baseline in kWh
BUILDINGS = [
    ("Academic Block", 8, 18, 4),
    ("Labs", 9, 18, 6),
    ("Library", 8, 20, 3),
    ("Hostel", 6, 23, 8),
]


def create_sample_data():
    random = Random(42)
    rows = []

    for day in range(7):
        reading_date = (date(2026, 12, 1) + timedelta(days=day)).isoformat()

        for building, opens, closes, baseline in BUILDINGS:
            for hour in range(24):
                is_open = opens <= hour < closes
                energy = baseline + random.uniform(-0.8, 0.8)

                if is_open:
                    energy += random.uniform(8, 16)
                elif building == "Labs" and 18 <= hour < 23:
                    energy += 7

                rows.append(
                    (reading_date, hour, building, round(energy, 2), not is_open, baseline)
                )

    with closing(sqlite3.connect(DATABASE)) as connection:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS readings (
                    date TEXT,
                    hour INTEGER,
                    building TEXT,
                    energy_kwh REAL,
                    after_hours INTEGER,
                    baseline_kwh REAL,
                    PRIMARY KEY (date, hour, building)
                )
            """)
            connection.executemany(
                "INSERT OR IGNORE INTO readings VALUES (?, ?, ?, ?, ?, ?)", rows
            )


create_sample_data()


@app.get("/readings")
def get_readings():
    with closing(sqlite3.connect(DATABASE)) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            "SELECT * FROM readings ORDER BY date, hour, building"
        ).fetchall()
    return {"data_source": "Simulated sample data", "readings": [dict(row) for row in rows]}