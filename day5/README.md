# Day 5 · Campus Energy Audit MCP

The dashboard presents an after-hours investigation using simulated readings.
Groq GPT-OSS 20B chooses which tools to call. A Python MCP client discovers
the tools from the in-process MCP server and runs them. FastAPI and SQLite
supply the underlying data. Each result shows its tool name and evidence table.

The tools rank buildings, find the selected building's peak flagged hours,
and calculate electricity, cost and emissions savings. The controls supply
all scenario inputs. One investigation can call all three tools. The agent
can read the simulated data and calculate estimates.

## Run locally on Windows

Extract the ZIP and open its folder in a new VS Code window. Use **Terminal →
New Terminal**. Run each line separately.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

In the same terminal, set your Groq key at a masked prompt and start FastAPI.

```powershell
$env:GROQ_API_KEY = [System.Net.NetworkCredential]::new("", (Read-Host "Paste your Groq API key" -AsSecureString)).Password
.\.venv\Scripts\python.exe -m uvicorn main:app --port 8015
```

Leave FastAPI running. Open a second terminal in the same folder.

```powershell
$env:API_URL = "http://127.0.0.1:8015"
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.port 8515
```

Open http://localhost:8515. Choose Labs and 20%. Open **MCP investigation**
and click **Run investigation**. The default question asks for all three tools.
Compare the savings with the cards above, then try a single-tool question and
a zero-percent savings scenario. Save a screenshot of an actual working run.

## Publish

1. Create a new GitHub repository and upload the supplied project files. Keep
   your credentials, virtual environment and local cloud configuration private.
2. FastAPI Cloud's three-app limit means you can link this folder to your existing
   **Day 4 AI** backend, which was deployed under `my-fastapi-project`. That
   updates that backend in place. This project preserves Day 4's `/readings` and
   `/ask-audit` contracts and adds `/ask-agent`. Keep your Day 4 ZIP as a backup.
   Test locally before updating. In this folder, run
   `.\.venv\Scripts\fastapi.exe cloud link` and choose the Day 4 AI app.
   Then run `.\.venv\Scripts\fastapi.exe deploy`. Use the same server-side
   GROQ_API_KEY secret already set for that backend.
3. Check the Day 4 dashboard's ranking question after the backend update.
4. Deploy the new repository on Streamlit Community Cloud using branch `main`,
   main file `streamlit_app.py` and Python 3.12. Set `API_URL` in Streamlit
   Secrets to the FastAPI base address, without any endpoint suffix.
5. Open the new Streamlit URL in an incognito tab and confirm the MCP
   investigation displays tool names and evidence. Submit the new public
   dashboard link and your new GitHub repository URL.
