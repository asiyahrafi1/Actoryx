# Day 2 · Campus Energy Monitoring

This FastAPI and SQLite reconstruction follows the original weekly dashboard screenshot. It uses the seven visible daily readings and the displayed illustrative tariff. The Academic total is transcribed from the Key Findings screenshot. The remaining building totals are estimates consistent with the displayed percentages. The dashboard includes Key Findings and a Daily Monitoring Record.

[Original dashboard](https://campus-energy-dashboard.fastapicloud.dev/dashboard)

## Run on Windows

From this folder in a Python 3.12 environment, run:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn main:app --port 8013
```

Open [the local dashboard](http://127.0.0.1:8013/dashboard) or [FastAPI docs](http://127.0.0.1:8013/docs).
