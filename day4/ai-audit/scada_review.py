import csv
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel

FOLDER = Path(__file__).resolve().parent
OLLAMA_URL = "http://127.0.0.1:11434"
MODEL = "llama3.2"


class Alarm(BaseModel):
    equipment: str
    category: Literal[
        "protection",
        "communication",
        "power quality",
        "equipment health",
    ]
    severity: Literal["critical", "warning", "info"]
    evidence_quote: str


def classify(client, message):
    response = client.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": MODEL,
            "stream": False,
            "format": Alarm.model_json_schema(),
            "options": {"temperature": 0},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Classify the simulated SCADA alarm. "
                        "Use protection for protective trips or relay operations, "
                        "communication for telemetry loss or recovery, "
                        "power quality for voltage deviation, imbalance or harmonics, "
                        "and equipment health for physical condition or maintenance. "
                        "Use critical for an active protective trip or confirmed outage, "
                        "warning for an active deviation or maintenance issue, "
                        "and info for recovery or informational status. "
                        "Identify the equipment mentioned in the message. "
                        "In evidence_quote, copy a short, exact substring from the "
                        "original message, preserving its spelling and capitalization."
                    ),
                },
                {"role": "user", "content": message},
            ],
        },
    )
    response.raise_for_status()
    return Alarm.model_validate_json(response.json()["message"]["content"])


def review_alarm(client, row):
    result = {
        **row,
        "equipment": "",
        "category": "",
        "severity": "",
        "evidence_quote": "",
        "review": "",
    }

    try:
        prediction = classify(client, row["message"])
    except httpx.HTTPStatusError as error:
        result["review"] = f"Ollama HTTP error {error.response.status_code}"
        return result
    except httpx.RequestError as error:
        result["review"] = f"Ollama request error: {type(error).__name__}"
        return result
    except (ValueError, KeyError, TypeError) as error:
        result["review"] = f"Invalid model response: {type(error).__name__}"
        return result

    result.update(prediction.model_dump())

    label_match = (
        prediction.category == row["expected_category"]
        and prediction.severity == row["expected_severity"]
    )
    quote = prediction.evidence_quote.strip()
    evidence_ok = bool(quote) and quote in row["message"]

    label_status = "Match" if label_match else "Label mismatch"
    evidence_status = "Quote verified" if evidence_ok else "Quote needs review"
    result["review"] = f"{label_status} | {evidence_status}"
    return result


def main():
    source_path = FOLDER / "alarms.csv"
    output_path = FOLDER / "scada_results.csv"

    with source_path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required_columns = {
            "id",
            "message",
            "expected_category",
            "expected_severity",
        }
        missing_columns = required_columns.difference(reader.fieldnames or [])
        if missing_columns:
            raise SystemExit(
                f"alarms.csv is missing columns: {', '.join(sorted(missing_columns))}"
            )
        alarms = list(reader)

    if not alarms:
        raise SystemExit("alarms.csv contains no alarm rows.")

    results = []
    with httpx.Client(timeout=90) as client:
        try:
            client.get(f"{OLLAMA_URL}/api/tags").raise_for_status()
        except httpx.HTTPError:
            raise SystemExit(
                "Could not reach Ollama. Open the Ollama app and retry."
            ) from None

        for row in alarms:
            result = review_alarm(client, row)
            results.append(result)
            print(f'{row["id"]}: {result["review"]}', flush=True)

    with output_path.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)

    total = len(results)
    classified = [row for row in results if row["category"] and row["severity"]]
    category_matches = sum(
        row["category"] == row["expected_category"] for row in classified
    )
    severity_matches = sum(
        row["severity"] == row["expected_severity"] for row in classified
    )
    verified_quotes = sum(
        bool(row["evidence_quote"].strip())
        and row["evidence_quote"].strip() in row["message"]
        for row in classified
    )

    print(f"\nValid predictions: {len(classified)}/{total}")
    print(f"Category matches across all alarms: {category_matches}/{total}")
    print(f"Severity matches across all alarms: {severity_matches}/{total}")
    print(f"Verified supporting quotes across all alarms: {verified_quotes}/{total}")

    if classified and len(classified) < total:
        print(f"Category matches among valid predictions: {category_matches}/{len(classified)}")
        print(f"Severity matches among valid predictions: {severity_matches}/{len(classified)}")

    print("Saved scada_results.csv")


if __name__ == "__main__":
    main()