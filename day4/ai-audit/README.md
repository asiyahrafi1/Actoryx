# Day 4 • Campus Energy Audit AI

Two assignment demos using simulated campus data. This is a separate project from the published Day 3 dashboard and Day 4 power map.

## Run the dashboard on Windows

Extract the ZIP. In VS Code choose File → New Window, then File → Open Folder and select the folder with these files. Open Terminal → New Terminal. Run each line separately and wait for each command to finish.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

In that terminal, set your own [Groq API key](https://console.groq.com/keys). Keep the key out of GitHub and screenshots. Then start FastAPI.

```powershell
$env:GROQ_API_KEY = "PASTE_YOUR_GROQ_KEY_HERE"
.\.venv\Scripts\python.exe -m uvicorn main:app --port 8014
```

Open http://127.0.0.1:8014/readings to check the data. Leave FastAPI running. Open a second terminal in the same folder.

```powershell
$env:API_URL = "http://127.0.0.1:8014"
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.port 8514
```

Open http://localhost:8514. In **Ask the audit**, try the ranking and peak-hours questions. Choose Labs and 20% in the sidebar, then ask the scenario question. Compare the result with the metrics and the evidence table. Set the slider to zero and submit again.

Groq GPT-OSS 20B selects one predefined question type. Python and SQLite produce the answer and evidence. The project only supports the three demonstrated question types. To change buildings or scenario inputs, use the sidebar.

## Run local SCADA review

Install and open [Ollama for Windows](https://ollama.com/download/windows). In a new terminal in the project folder run each command separately.

```powershell
ollama pull llama3.2
.\.venv\Scripts\python.exe scada_review.py
```

Open the generated scada_results.csv to inspect predictions, reference labels and supporting quotes. The script prints category and severity matches separately. Model errors and unverifiable quotes remain in the result table for review. This twelve-message exercise uses hand-labelled simulated examples.

## Publish the dashboard

1. Create a new GitHub repository for this project and upload the supplied source files. Include .gitignore. Leave generated results, credentials and the virtual environment on your computer.
2. In your local project terminal run `.\.venv\Scripts\fastapi.exe deploy`. Create a new FastAPI Cloud app for this assignment. Set GROQ_API_KEY in that app's backend environment, using the cloud dashboard, then redeploy if prompted. Verify the new /readings URL.
3. In Streamlit Community Cloud, deploy from the new GitHub repository, branch main, main file streamlit_app.py, with Python 3.12. In Secrets set API_URL to the new FastAPI base address without /readings.
4. Open the public Streamlit URL in an incognito window and test the three question types. Share the public URL and GitHub repository link as required.
