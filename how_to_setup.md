# How to set up Cliffhanger (step by step)

This guide assumes you are starting from zero. Follow the sections in order. By the end you will have ClickHouse running, data seeded, the API answering, and the UI open in your browser.

---

## What you need on your computer

1. **Windows 10/11** (this project was developed on Windows; Mac/Linux work too).
2. **Docker Desktop** — runs ClickHouse in a container.
3. **Python 3.11+** — backend.
4. **Node.js 20+** — frontend (`node` and `npm`).
5. A free **Google Cloud** account (optional for first local demo; required for real Gemini + Cloud Run).
6. Optionally a free **ClickHouse Cloud** trial (for deploy; local Docker is enough to develop).

---

## Step 1 — Install Docker Desktop

1. Go to https://www.docker.com/products/docker-desktop/
2. Download **Docker Desktop for Windows**.
3. Run the installer. Accept defaults. If it asks about WSL 2, say yes.
4. Restart your PC if the installer asks.
5. Open **Docker Desktop** from the Start menu. Wait until it says **Engine running** (whale icon steady in the tray).
6. Open PowerShell and check:

```powershell
docker --version
docker compose version
```

If those print version numbers, you are good.

---

## Step 2 — Install Python

1. Go to https://www.python.org/downloads/
2. Download Python 3.11 or newer.
3. Run the installer. **Check "Add python.exe to PATH"**.
4. Verify:

```powershell
python --version
pip --version
```

---

## Step 3 — Install Node.js

1. Go to https://nodejs.org/
2. Install the **LTS** version.
3. Verify:

```powershell
node --version
npm --version
```

---

## Step 4 — Get the Cliffhanger folder

If you already have this repo on disk (for example `Downloads\Cliffhanger`), open PowerShell there:

```powershell
cd "C:\Users\YOUR_NAME\Downloads\Cliffhanger"
```

(Replace with your real path.)

---

## Step 5 — Start ClickHouse (local)

From the repo root:

```powershell
docker compose up -d
```

Wait ~15 seconds, then check:

```powershell
docker compose ps
```

You want `clickhouse` with status **healthy** or **running**.

ClickHouse HTTP port is **8123**.

---

## Step 6 — Create your `.env` file

1. Copy the example file:

```powershell
Copy-Item .env.example .env
```

2. Open `.env` in a text editor. For local Docker you can leave ClickHouse defaults:

```
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=8123
CLICKHOUSE_USER=default
CLICKHOUSE_PASSWORD=
CLICKHOUSE_DATABASE=default
CLICKHOUSE_SECURE=false
```

3. For Gemini later, fill in:

```
GOOGLE_CLOUD_PROJECT=your-real-project-id
GOOGLE_CLOUD_LOCATION=us-central1
GOOGLE_APPLICATION_CREDENTIALS=./gcp-key.json
GEMINI_MODEL=gemini-2.5-pro
```

You can leave the Google lines as placeholders for now — the app still analyzes using real ClickHouse data with a built-in offline report writer.

---

## Step 7 — Install backend packages and seed data

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install mcp-clickhouse
python data/seed_clickhouse.py
```

This creates the tables, plants the cliffs, and prints a verification of drop-offs on episode 1.

**First seed can take several minutes** (millions of heartbeat rows). Let it finish.

You should see cliffs near **252s (~12%)** and **600s (~8%)**.

If you see a connection error, make sure Docker ClickHouse is up (`docker compose up -d` from the repo root).

---

## Step 8 — Run the API

Still in `backend` with the venv active:

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

In a browser open: http://localhost:8080/health  
You should see `{"ok":true}`.

Leave this terminal running.

---

## Step 9 — Run the frontend

Open a **new** PowerShell:

```powershell
cd "C:\Users\YOUR_NAME\Downloads\Cliffhanger\frontend"
npm install
Set-Content -Path .env.local -Value "NEXT_PUBLIC_API_URL=http://localhost:8080"
npm run dev
```

Open http://localhost:3000

1. Choose `night_shift_e1`
2. Click **Analyze**
3. Wait for the green retention curve and red cliff markers
4. Click a red cliff → the ranked card scrolls into view

---

## Step 10 — (Optional) Connect Google Gemini for real AI text

### 10a. Create a GCP project

1. Go to https://console.cloud.google.com/
2. Sign in with your Google account.
3. Click the project picker → **New Project** → name it `cliffhanger` → Create.
4. Copy the **Project ID** into `.env` as `GOOGLE_CLOUD_PROJECT`.

### 10b. Enable Vertex AI

1. In the console search bar, type **Vertex AI API**.
2. Click **Enable**.

### 10c. Create a service account key (local only)

1. **IAM & Admin** → **Service Accounts** → **Create**.
2. Name: `cliffhanger-local`.
3. Grant role: **Vertex AI User**.
4. Open the account → **Keys** → **Add key** → JSON.
5. Save the file as `gcp-key.json` in the **repo root** (same folder as `.env`).
6. Make sure `.env` has:

```
GOOGLE_APPLICATION_CREDENTIALS=./gcp-key.json
```

7. Restart the API (`Ctrl+C`, then `uvicorn` again).
8. Clear cache if needed: `DELETE http://localhost:8080/cache` (or restart — memory cache clears on restart).

Never commit `gcp-key.json` or `.env` to Git.

### Hackathon credits

Request ~$100 GCP credits from the Devpost / Google Cloud hackathon form if available (approval can take 1–5 days).

---

## Step 11 — (Optional) ClickHouse Cloud for deploy

1. Go to https://clickhouse.cloud/ and sign up (free trial).
2. Create a service. Copy host, port (usually **8443**), user, password.
3. Update `.env`:

```
CLICKHOUSE_HOST=xxxx.clickhouse.cloud
CLICKHOUSE_PORT=8443
CLICKHOUSE_USER=default
CLICKHOUSE_PASSWORD=your-password
CLICKHOUSE_SECURE=true
```

4. Re-run `python data/seed_clickhouse.py` against Cloud.
5. Point Cloud Run at the same values (see `docs/DEPLOY.md`).

---

## Step 12 — Deploy overview (when you are ready)

| Piece | Where | Doc |
|---|---|---|
| API | Google Cloud Run | `docs/DEPLOY.md` |
| UI | Vercel | Import `frontend/`, set `NEXT_PUBLIC_API_URL` |
| DB | ClickHouse Cloud | Seed script above |

Vercel steps in short:

1. Push this repo to GitHub (public, MIT license already in `LICENSE`).
2. https://vercel.com → **Add New Project** → import the repo.
3. Root directory: `frontend`
4. Env var: `NEXT_PUBLIC_API_URL` = your Cloud Run URL (no trailing slash)
5. Deploy

---

## Docker troubleshooting (Windows)

If `docker ps` says **Docker Desktop is unable to start**:

1. Open PowerShell **as Administrator**.
2. Run `wsl --install`, reboot when asked.
3. Open Docker Desktop again and wait for **Engine running**.
4. Then `docker compose up -d` from this repo.

Until Docker works, you can still develop against **ClickHouse Cloud**: put the Cloud host/password in `.env` and skip `docker compose`.

---

## What “done” looks like

- [ ] `/health` returns ok
- [ ] Seed verification shows cliffs at ~252s and ~600s on e1
- [ ] UI shows green curve + red markers
- [ ] Clicking a marker scrolls to cause + fix
- [ ] (Submit) public repo + MIT + hosted URLs + ≤3 min demo video

For the video shot list, open `docs/DEMO_SCRIPT.md`.

You are ready. Go find some cliffs.
