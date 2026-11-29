# AegisTrade AI — Windows Local Setup Guide

**Purpose:** install and run the AegisTrade capstone project safely on a Windows 10 or Windows 11 computer.  
**Main dashboard:** `http://127.0.0.1:8501`  
**FastAPI backend:** `http://127.0.0.1:8000`  
**Operating mode:** simulation and historical research only—no live broker connection.

## 1. What the user needs

- A 64-bit Windows 10 or Windows 11 computer with at least 8 GB RAM.
- Administrator access for installing software.
- Internet access for the first installation.
- Python **3.11 or 3.12**. Do not use a newer Python version unless the project dependencies have been tested with it.
- Git for Windows.
- PowerShell 5.1 or PowerShell 7.
- Optional: Docker Desktop for Prometheus, Grafana and the full container stack.
- Optional: the user's own OpenRouter account, ChatGPT-supported Codex CLI login, or Claude CLI login. The application works in its deterministic/synthetic mode without them.

Do **not** copy another person's `.env`, OpenRouter key, reviewer token, Codex login files or Claude login files. Each installation creates its own local reviewer credential and Grafana password.

## 2. Install Git for Windows

Download Git for Windows from its official website:

```text
https://git-scm.com/download/win
```

The default installer selections are suitable for this project. After installation, open a **new PowerShell window** and verify:

```powershell
git --version
```

If the command is not found, close and reopen PowerShell. If it remains unavailable, confirm that Git was added to the Windows `PATH` during installation.

## 3. Install Python 3.11

Download the 64-bit Python 3.11 installer from:

```text
https://www.python.org/downloads/windows/
```

During installation:

1. Select **Add python.exe to PATH**.
2. Keep the Python launcher enabled.
3. Complete the installation.

Open a new PowerShell window and verify:

```powershell
py -3.11 --version
```

The result should show Python 3.11.x. Python 3.12 is also supported:

```powershell
py -3.12 --version
```

If Microsoft Store opens when `python` is typed, use the `py` launcher in this guide. You may also disable the Windows Python app-execution aliases under **Settings → Apps → Advanced app settings → App execution aliases**.

## 4. Download the project from GitHub

Open PowerShell and choose a working folder such as `Documents`:

```powershell
Set-Location "$HOME\Documents"
git clone https://github.com/vkmgenai/KarthikaKrishnakumar.git
Set-Location ".\KarthikaKrishnakumar\aegistrade-ai"
```

Confirm that this is the correct project folder:

```powershell
Get-Location
Get-Item README.md, scripts\start_windows.ps1, app\ui.py
```

All three files should be listed. Run the remaining commands from this `aegistrade-ai` folder.

If the repository is private, the user must be granted GitHub access and authenticate using their own GitHub account. Do not share a password or personal access token in chat or email.

## 5. First start—the recommended one-command method

From the project folder, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start_windows.ps1
```

This command applies the execution-policy exception only to this PowerShell process. It does not permanently weaken the computer's PowerShell policy.

On the first run, the script:

1. Creates a private Python virtual environment in `.venv`.
2. Installs the packages from `requirements.txt`.
3. Creates a private `.env` with a random local reviewer token and Grafana password.
4. Starts FastAPI on port `8000`.
5. Waits for the API health check.
6. Starts Streamlit on port `8501`.

Package installation can take several minutes. Keep the PowerShell window open. When startup succeeds, open:

- Dashboard: `http://127.0.0.1:8501`
- API landing page: `http://127.0.0.1:8000/`
- API documentation: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

`127.0.0.1` means the services are available only on that Windows computer.

## 6. What to check after startup

In the dashboard:

1. Confirm that the left panel says **SIMULATION ONLY—No live broker connection**.
2. Confirm that **Local reviewer authentication** says `configured`.
3. Open **Market Data** and verify that a universe and data source are shown.
4. Open **Overview** and select a symbol.
5. Open **Policy Knowledge** and perform a policy query.
6. Open **AI Agent Experiments**. C0 can run without external LLM inference; C1 and C2 require a configured provider and explicit consent.
7. Open **Strategy Backtests** for the C2 historical-portfolio workflow. Research calls require an enabled inference provider.

Opening the application does not place live orders and does not automatically spend money on model calls.

## 7. Stop and restart the project

To stop both services, return to the launch PowerShell window and press:

```text
Ctrl+C
```

To start the application again later:

```powershell
Set-Location "$HOME\Documents\KarthikaKrishnakumar\aegistrade-ai"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start_windows.ps1
```

The script reuses `.venv` and preserves the private `.env`.

## 8. Manual installation if the start script fails

From the project folder:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts\bootstrap.py
.venv\Scripts\python.exe scripts\launch_local.py
```

If Python 3.11 is unavailable but Python 3.12 is installed, replace only the first command with:

```powershell
py -3.12 -m venv .venv
```

After `.venv` exists, always use `.venv\Scripts\python.exe` or the supplied Windows launcher. Do not mix global Python packages with this environment.

## 9. Verify the installation

Keep the application running and open a second PowerShell window:

```powershell
Set-Location "$HOME\Documents\KarthikaKrishnakumar\aegistrade-ai"
.venv\Scripts\python.exe scripts\smoke_local.py
```

The smoke check should report `PASS` for its local API checks.

For the complete automated test suite, stop the application first if tests require exclusive access to local state, then run:

```powershell
.venv\Scripts\python.exe -m pytest -q
```

The exact test count can change as the project evolves, but the command should complete without failed tests.

## 10. Initial free configuration

The bootstrap process creates `.env` with safe defaults similar to:

```text
AEGIS_DATA_SOURCE=synthetic
AEGIS_RETRIEVAL_MODE=offline
AEGIS_ENABLE_LLM_EXPERIMENTS=false
```

This is the recommended first test because it requires no API key and cannot make external inference calls. `.env` is private and ignored by Git.

Inspect only the non-secret settings with:

```powershell
Get-Content .env | Select-String '^(AEGIS_DATA_SOURCE|AEGIS_RETRIEVAL_MODE|AEGIS_ENABLE_LLM_EXPERIMENTS|AEGIS_LLM_BACKEND)='
```

Do not print or share the entire `.env`, because it may contain credentials.

## 11. Optional: enable an inference provider

AegisTrade retains three adapters. Configure only one initially. Restart the application after editing `.env` or authenticating a CLI.

Open `.env` in Notepad:

```powershell
notepad .env
```

### Option A—OpenRouter API

The user must use their own key. Add or update:

```text
AEGIS_LLM_BACKEND=openrouter
OPENROUTER_API_KEY=the_users_private_key
OPENROUTER_MODEL=openai/gpt-4.1-mini
AEGIS_ENABLE_LLM_EXPERIMENTS=true
```

Begin with one research case and a small displayed inference allowance. OpenRouter usage can incur charges. Never commit or screenshot the key.

### Option B—ChatGPT/Codex CLI

Install the supported Codex CLI and authenticate using the user's own account. Verify in PowerShell:

```powershell
codex login
codex --version
Get-Command codex
```

Set:

```text
AEGIS_LLM_BACKEND=codex_cli
AEGIS_ENABLE_LLM_EXPERIMENTS=true
```

If `codex` is not on `PATH`, set `AEGIS_CODEX_BIN` in `.env` to the exact executable path returned by `Get-Command codex`. ChatGPT subscription limits still apply.

### Option C—Claude CLI

Install Claude Code and authenticate using the user's own account. Verify:

```powershell
claude auth login
claude --version
Get-Command claude
```

Set:

```text
AEGIS_LLM_BACKEND=claude_cli
AEGIS_ENABLE_LLM_EXPERIMENTS=true
```

If needed, set `AEGIS_CLAUDE_BIN` to the exact executable path returned by `Get-Command claude`. Claude account limits still apply.

The dashboard's provider selector shows whether each adapter is ready. There is no automatic fallback between providers.

## 12. Optional: prepare NSE historical data

The Git repository does not necessarily include private runtime databases or a complete downloaded market cache. A fresh clone therefore starts safely with synthetic/offline data.

To prepare historical data through the UI:

1. Open **Market Data**.
2. Choose one of the configured universes.
3. Select the historical period.
4. Start **Prepare selected universe**.
5. Keep the application running while the progress indicator advances.
6. Review provenance and coverage warnings before activating the dataset.

This step requires internet access. NSE source availability can vary. The project uses historical daily OHLCV for research and never connects to a broker. Current-constituent survivorship bias and unresolved corporate actions must remain disclosed.

The optional macOS Vision OCR path is not available on Windows. Original PDFs and ordinary text extraction still work; image-only documents must be reviewed or processed with a separately approved OCR tool.

## 13. Use a different dashboard port

The standard launcher uses dashboard port `8501` and API port `8000`. To use another Streamlit port, start the services manually in two PowerShell windows.

PowerShell window 1:

```powershell
Set-Location "$HOME\Documents\KarthikaKrishnakumar\aegistrade-ai"
Get-Content .env | ForEach-Object {
    if ($_ -match '^\s*([^#][^=]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim().Trim('"').Trim("'"), 'Process')
    }
}
$env:PYTHONPATH = (Get-Location).Path
.venv\Scripts\python.exe -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

PowerShell window 2—for example, dashboard port `8510`:

```powershell
Set-Location "$HOME\Documents\KarthikaKrishnakumar\aegistrade-ai"
$env:AEGIS_API_URL = 'http://127.0.0.1:8000'
$env:PYTHONPATH = (Get-Location).Path
.venv\Scripts\python.exe -m streamlit run app\ui.py --server.address 127.0.0.1 --server.port 8510 --server.headless true
```

Open `http://127.0.0.1:8510`.

## 14. Port-conflict troubleshooting

Check whether another process is using a required port:

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
Get-NetTCPConnection -LocalPort 8501 -State Listen -ErrorAction SilentlyContinue
```

First return to any earlier AegisTrade PowerShell window and press `Ctrl+C`. If that window is unavailable, inspect the owning process before stopping anything:

```powershell
$connection = Get-NetTCPConnection -LocalPort 8000 -State Listen
Get-Process -Id $connection.OwningProcess
```

Only after confirming that it is an old AegisTrade Python process, stop that exact process:

```powershell
Stop-Process -Id $connection.OwningProcess
```

Repeat with port `8501` if needed. Do not use broad process-killing commands.

## 15. Optional: run Prometheus and Grafana with Docker Desktop

Install Docker Desktop from its official website and make sure it is running. Docker Desktop may request WSL 2; follow the official installer instructions and restart Windows if required.

From the project folder, create `.env` first if it does not exist:

```powershell
.venv\Scripts\python.exe scripts\bootstrap.py
```

Start the complete container stack:

```powershell
docker compose up --build
```

Then open:

- Dashboard: `http://127.0.0.1:8501`
- FastAPI: `http://127.0.0.1:8000/docs`
- Prometheus: `http://127.0.0.1:9090`
- Grafana: `http://127.0.0.1:3000`

Grafana uses username `admin` and the `AEGIS_GRAFANA_PASSWORD` value generated in `.env`.

Grafana provisions two dashboards: **AegisTrade AI - Operations** for runtime health and **AegisTrade AI - Capstone Evaluation** for retained E1–E4 summaries. The latter reads metrics produced from existing ledger reports, so displaying a completed experiment does not spend model credits. If its selectors are empty, confirm an E1–E4 run exists in the configured capstone ledger, open `http://127.0.0.1:9090/targets`, and allow one 15-second scrape interval.

Stop the stack with `Ctrl+C`, followed by:

```powershell
docker compose down
```

Do **not** use `docker compose down -v` unless you intentionally want to delete Docker runtime databases, cached vectors, simulated runs and reviewed lessons stored in volumes.

## 16. Common problems

| Problem | Likely cause | Resolution |
|---|---|---|
| `py` is not recognized | Python launcher was not installed or PowerShell was not reopened | Repair the Python installation with the launcher enabled, then open a new PowerShell window. |
| Requested Python version not installed | Python 3.11 is absent | Install Python 3.11, or create `.venv` with supported Python 3.12. |
| Running scripts is disabled | PowerShell policy blocks direct script execution | Use the documented `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start_windows.ps1` command. Do not permanently disable the policy. |
| `ModuleNotFoundError: streamlit` | Wrong Python was used or installation did not finish | Run `.venv\Scripts\python.exe -m pip install -r requirements.txt`. |
| Long paths cause an installation error | Windows long-path support is disabled or the clone path is too deep | Clone under a short path such as `C:\Projects\KarthikaKrishnakumar` and enable long paths only according to organisational policy. |
| Dashboard says API unavailable | API stopped, failed to start, or port 8000 is occupied | Open `/health`, inspect PowerShell output and use `Get-NetTCPConnection`. |
| Reviewer actions are disabled | The API/UI did not load the generated reviewer token | Confirm `.env` exists and restart both services. Do not share the token. |
| C1/C2 provider is not ready | Provider disabled, unauthenticated, or executable/key unavailable | Configure one provider, enable LLM experiments and restart. |
| OpenRouter returns 401/402/429 | Invalid key, insufficient credit or rate limit | Check the OpenRouter account/model and reduce the case or call allowance. |
| Codex or Claude times out | CLI login, account limit, executable path or timeout | Verify the CLI directly, wait for limits to reset and resume a saved run where supported. |
| NSE preparation fails | Source, certificate, proxy or network restriction | Check the network/proxy, retry later or use synthetic data for the software demonstration. |
| Docker command is unavailable | Docker Desktop is not installed or running | Install/start Docker Desktop and open a new PowerShell window. |
| Grafana has no data | API has no activity, Prometheus target is down or stack is still starting | Exercise the dashboard and check `http://127.0.0.1:9090/targets`. |

## 17. Windows firewall and security

The supplied local launcher binds FastAPI and Streamlit to `127.0.0.1`, not the public network. If Windows Firewall prompts for access, do not enable public-network exposure for this local demonstration.

Verify listening addresses with:

```powershell
Get-NetTCPConnection -LocalPort 8000,8501 -State Listen | Select-Object LocalAddress,LocalPort,OwningProcess
```

Expected `LocalAddress` is `127.0.0.1`.

Do not:

- expose the ports through router port forwarding;
- commit `.env`, SQLite databases or provider credentials;
- copy another person's CLI authentication directory;
- substitute a live broker for the simulator;
- present historical simulation as guaranteed investment performance.

## 18. Update an existing installation

Stop the running application. From the outer cloned repository:

```powershell
Set-Location "$HOME\Documents\KarthikaKrishnakumar"
git pull --ff-only
Set-Location ".\aegistrade-ai"
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start_windows.ps1
```

`git pull --ff-only` avoids silently creating an unexpected merge. Do not run destructive Git cleanup commands if the user has local work.

## 19. Safety and hand-off checklist

- [ ] Dashboard opens on `127.0.0.1:8501` or the deliberately selected local port.
- [ ] `/health` returns a healthy API response.
- [ ] UI states **simulation only**.
- [ ] Reviewer authentication says `configured`.
- [ ] No `.env`, API key or CLI login file was copied from another person.
- [ ] External inference remains disabled until the user explicitly enables and authorises it.
- [ ] Ports listen on `127.0.0.1`, not on a public interface.
- [ ] The user understands that results are historical research outputs, not investment advice or guaranteed profitability.
- [ ] If Docker is used, the user knows not to delete volumes unintentionally.

## 20. Recommended first demonstration

1. Start with synthetic/offline data and no external inference.
2. Show **Market Data**, **Overview** and **Policy Knowledge**.
3. Run a small C0 deterministic reference case in **AI Agent Experiments**.
4. Configure one inference adapter only if required.
5. Run one C1/C2 case with explicit consent and a small allowance.
6. Use **Strategy Backtests** only after confirming that the provider is ready; use a short date range for the first C2 portfolio test.
7. If Docker is available, show the existing Grafana operational dashboard.
8. Stop local services with `Ctrl+C` when finished.

This sequence verifies the installation before spending provider allowance or starting a long historical experiment.
