# Day 3 · Streamlit Calculator

Start the Day 1 API from the repository root:

```powershell
python -m pip install -r day1/requirements.txt -r day3/calculator/requirements.txt
python -m uvicorn main:app --app-dir day1 --port 8011
```

In a second terminal at the repository root:

```powershell
python -m streamlit run day3/calculator/streamlit_app.py --server.port 8511
```

Open the [local calculator](http://localhost:8511).
