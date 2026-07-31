# Cliffhanger

**Agentic retention analyst for streaming shows.**  
Feed it an episode → reconstruct the retention curve → detect cliffs → explain *why* viewers quit → suggest an editorial fix.

Built for the [Agentic Cinema](https://agentic-cinema.devpost.com/) hackathon — **ClickHouse track**.

---

## Architecture

```
┌─────────────┐     POST /analyze      ┌──────────────────┐
│  Next.js UI │ ──────────────────────►│  FastAPI (Cloud  │
│  (Vercel)   │ ◄── RetentionReport ───│  Run / local)    │
└─────────────┘                        └────────┬─────────┘
                                                │
                         ┌──────────────────────┼──────────────────────┐
                         ▼                      ▼                      ▼
                  ┌─────────────┐      ┌─────────────────┐    ┌──────────────┐
                  │ Gemini 2.5  │      │  mcp-clickhouse │    │ clickhouse-  │
                  │ Vertex AI   │─────►│  (MCP runtime)  │───►│ connect      │
                  │ tool loop   │      └────────┬────────┘    │ (/retention) │
                  └─────────────┘               ▼             └──────┬───────┘
                                       ┌─────────────────┐           │
                                       │   ClickHouse    │◄──────────┘
                                       │ playback_events │
                                       │ scenes          │
                                       └─────────────────┘
```

### How ClickHouse + Gemini are each used at runtime

| Layer | Runtime use |
|---|---|
| **ClickHouse** | Per-second `uniqExact` retention; **window-function cliff detection** (`lagInFrame`); scene lookup; catalog patterns. Agent tools call ClickHouse through the official **`mcp-clickhouse`** MCP server (`run_select_query`). Chart fast-path uses `clickhouse-connect`. |
| **Gemini (Vertex AI)** | Orchestrates the tool pipeline (detect cliffs → scene context ×3 → catalog patterns) and writes the showrunner report JSON. |

The `ORDER BY (show_id, episode_id, video_second, event_time)` sort key makes per-second aggregation instant — that's the ClickHouse money shot.

---

## Quick start

See **[how_to_setup.md](./how_to_setup.md)** for a beginner, signup-to-running walkthrough.

```bash
# 1. Start ClickHouse
docker compose up -d

# 2. Backend
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
pip install mcp-clickhouse   # optional but recommended for track compliance
cp ../.env.example ../.env
python data/seed_clickhouse.py
uvicorn app.main:app --host 0.0.0.0 --port 8080

# 3. Frontend (new terminal)
cd frontend
npm install
echo "NEXT_PUBLIC_API_URL=http://localhost:8080" > .env.local
npm run dev
```

Open http://localhost:3000 → pick `night_shift_e1` → **Analyze**.

Without GCP credentials, the API still runs a **ClickHouse-backed offline report** (real cliffs + templated causes). With Vertex configured, Gemini writes the causes/fixes.

---

## API

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/episodes` | Available episodes |
| POST | `/analyze` | `{show_id, episode_id}` → full `RetentionReport` (cached) |
| GET | `/retention/{show_id}/{episode_id}` | Raw retention curve |

---

## Demo data (planted cliffs)

Show `night_shift`, 3 episodes × ~1000 viewers × 1800s:

| Episode | Cliff | Drop | Scene |
|---|---|---|---|
| e1 | 252s | ~12% | flashback, no music — "Twenty years earlier…" |
| e1 | 600s | ~8% | long dialogue / exposition |
| e2 | 95s | ~15% | recap — "Previously on…" |
| e3 | 1400s | ~6% | credits early |

---

## Deploy

- Backend → **Cloud Run** — see [docs/DEPLOY.md](docs/DEPLOY.md)
- Frontend → **Vercel** (`NEXT_PUBLIC_API_URL` = Cloud Run URL)
- Analytics → **ClickHouse Cloud** (seed with the same script)

Demo shot list: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)

---

## License

[MIT](./LICENSE)
