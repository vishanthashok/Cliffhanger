# Cliffhanger — Build Spec (0 → 1)

> **How to use this file.** Create an empty repo, drop this in as `BUILD_SPEC.md`, open the repo in Claude Code or Cursor, and say:
> *"Read BUILD_SPEC.md and build the project phase by phase. Stop after each phase, run it, and confirm it works before continuing."*
> The tricky parts (ClickHouse SQL, the Gemini agent wiring, and the seed data that makes cliffs actually appear) are written out below so you don't hallucinate them.

---

## 0. What we're building

**Cliffhanger** is an agentic retention analyst for streaming shows. You feed it an episode, and it:

1. Reconstructs the **retention curve** (how many viewers are still watching at each second) from billions of raw playback events.
2. Detects the **cliffs** — the exact timestamps where viewers bail.
3. Looks up **what's on screen** at each cliff (scene type, subtitles, whether there's music).
4. Uses **Gemini** to explain *why* people quit and suggest a concrete fix.
5. Renders a **showrunner-ready report**: annotated retention graph + ranked drop-offs + catalog-wide patterns.

**Division of labor (this is the winning architecture, do not blur it):**
- **ClickHouse** does the one thing only it can — per-second analytics over massive event volume, including cliff detection via window functions.
- **Gemini (on Google Cloud)** does the reasoning and orchestration — it calls ClickHouse as a tool, interprets results, and writes the report.

Both must be **called in code at runtime**, not just named in the README. This is a hard hackathon requirement.

**Target hackathon:** Agentic Cinema — **ClickHouse track**.

---

## 1. Tech stack

| Layer | Choice | Notes |
|---|---|---|
| Analytics DB | **ClickHouse Cloud** (free trial) or local via Docker | Partner requirement |
| Agent / LLM | **Gemini 2.5 Pro** (or latest) via **Vertex AI** + function calling | Google Cloud requirement |
| Backend | **Python 3.11 + FastAPI** | Hosts the agent + REST API |
| DB client | `clickhouse-connect` | Official ClickHouse Python client |
| GCP SDK | `google-cloud-aiplatform` / `vertexai` (optionally `google-adk`) | Agent orchestration |
| Frontend | **Next.js 14 (App Router) + TypeScript + Tailwind** | |
| Charts | **Recharts** | Retention curve + cliff markers |
| Deploy | Backend → **Cloud Run**; Frontend → **Vercel** | Both give a public hosted URL |
| License | **MIT** (`LICENSE` file, visible in repo About) | Hard requirement |

---

## 2. Repo structure (build this exactly)

```
cliffhanger/
├── README.md
├── LICENSE                     # MIT, must be detectable in repo About
├── .env.example
├── docker-compose.yml          # local ClickHouse for dev
├── backend/
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── app/
│   │   ├── main.py             # FastAPI app + endpoints
│   │   ├── config.py           # env config
│   │   ├── clickhouse_client.py# connection + query helpers
│   │   ├── tools.py            # the 4 agent tools (REAL ClickHouse calls)
│   │   ├── agent.py            # Gemini agent: tool loop + report synthesis
│   │   └── schemas.py          # pydantic models for the report
│   └── data/
│       ├── seed_clickhouse.py  # creates schema + synthetic events w/ planted cliffs
│       └── scenes.json         # scene metadata (aligned to the planted cliffs)
├── frontend/
│   ├── package.json
│   ├── app/
│   │   ├── page.tsx            # main dashboard
│   │   ├── layout.tsx
│   │   └── globals.css
│   ├── components/
│   │   ├── RetentionChart.tsx  # curve + red cliff markers
│   │   ├── CliffReport.tsx     # ranked cliffs + causes + fixes
│   │   └── CatalogInsights.tsx # cross-episode patterns
│   └── lib/api.ts              # calls backend
└── docs/
    └── DEMO_SCRIPT.md          # 3-minute video shot list
```

---

## 3. Data model (ClickHouse)

Two tables. Put these in `seed_clickhouse.py`.

```sql
-- Raw playback heartbeats. This is the "big" table.
CREATE TABLE IF NOT EXISTS playback_events (
    event_time   DateTime,
    show_id      String,
    episode_id   String,
    viewer_id    String,                 -- anonymized hash, never a real user id
    video_second UInt32,                 -- position within the video
    event_type   Enum8('watching'=1,'pause'=2,'rewind'=3,'seek'=4,'quit'=5),
    device       LowCardinality(String),
    country      LowCardinality(String)
) ENGINE = MergeTree
ORDER BY (show_id, episode_id, video_second, event_time);

-- What's on screen, per second-range. Powers the "why did they quit" step.
CREATE TABLE IF NOT EXISTS scenes (
    episode_id    String,
    start_second  UInt32,
    end_second    UInt32,
    scene_type    LowCardinality(String), -- flashback|action|dialogue|title_card|recap|credits
    has_music     UInt8,
    subtitle_text String
) ENGINE = MergeTree
ORDER BY (episode_id, start_second);
```

The `ORDER BY (show_id, episode_id, video_second, ...)` sort key is the whole trick — it's what makes per-second aggregation instant. Mention this in the README; judges reward *correct* use of the partner tech.

---

## 4. The two queries that matter

Put these in `clickhouse_client.py` as parameterized helpers.

**Retention curve** — viewers present at each second:

```sql
SELECT video_second,
       uniqExact(viewer_id) AS viewers
FROM playback_events
WHERE show_id = {show_id:String}
  AND episode_id = {episode_id:String}
  AND event_type = 'watching'
GROUP BY video_second
ORDER BY video_second;
```

**Cliff detection in ClickHouse** — use a window function so the DB does the heavy lifting (this is the "genuine use of ClickHouse" money shot):

```sql
SELECT
    video_second,
    viewers,
    any(viewers) OVER (ORDER BY video_second
                       ROWS BETWEEN 1 PRECEDING AND 1 PRECEDING) AS prev_viewers,
    prev_viewers - viewers AS viewers_lost,
    round((prev_viewers - viewers) / nullIf(prev_viewers, 0) * 100, 1) AS drop_pct
FROM (
    SELECT video_second, uniqExact(viewer_id) AS viewers
    FROM playback_events
    WHERE show_id = {show_id:String}
      AND episode_id = {episode_id:String}
      AND event_type = 'watching'
    GROUP BY video_second
)
WHERE viewers_lost > 0
ORDER BY viewers_lost DESC
LIMIT 10;
```

> If `any(...) OVER (ROWS BETWEEN 1 PRECEDING...)` is awkward on your ClickHouse version, use `lagInFrame(viewers) OVER (ORDER BY video_second)` instead — same result.

**Catalog pattern** — cross-episode aggregate (powers the "your pilots always leak in act one" insight):

```sql
SELECT episode_id,
       argMin(video_second, viewers) AS worst_second,   -- illustrative; refine as needed
       max(drop_pct) AS worst_drop_pct
FROM ( /* per-second drop_pct subquery per episode, unioned */ )
GROUP BY episode_id;
```

Keep the catalog query simple; the point is one cross-episode signal, not a data-warehouse.

---

## 5. Synthetic data — plant the cliffs (critical for a good demo)

The demo only lands if the agent *finds* something. So the seed script must plant obvious cliffs and align the `scenes` table so Gemini's explanation makes sense.

In `seed_clickhouse.py`:

- Create 1 show (`show_id = "night_shift"`) with 3 episodes, ~1,000 synthetic viewers each, episodes ~1,800 seconds long.
- Most viewers emit a `watching` heartbeat every second until they quit.
- **Plant cliffs** by making chunks of viewers `quit` at specific seconds:
  - Ep1 @ **252s**: 12% quit → scene = `flashback`, `has_music=0`, subtitle "Twenty years earlier…"
  - Ep1 @ **600s**: 8% quit → scene = `dialogue`, long slow exposition.
  - Ep2 @ **95s**: 15% quit → scene = `recap`, "Previously on…" (people skip recaps).
  - Ep3 @ **1400s**: 6% quit → scene = `credits` starting early.
- Everywhere else, viewers drop gently (natural decay of ~0.1%/sec).
- Write matching rows into `scenes.json` → load into `scenes` table so `get_scene_context` returns the planted scene at each cliff.

Sketch:

```python
import random, hashlib
from datetime import datetime, timedelta
import clickhouse_connect

def vid(n): return hashlib.sha256(f"viewer{n}".encode()).hexdigest()[:16]

CLIFFS = {  # episode_id -> {second: fraction_who_quit}
    "night_shift_e1": {252: 0.12, 600: 0.08},
    "night_shift_e2": {95: 0.15},
    "night_shift_e3": {1400: 0.06},
}

def generate(episode_id, n_viewers=1000, length=1800):
    rows = []
    base = datetime(2026, 7, 1, 20, 0, 0)
    alive = set(range(n_viewers))
    cliffs = CLIFFS.get(episode_id, {})
    for s in range(length):
        # planted cliff: a fraction of currently-alive viewers quit at this second
        if s in cliffs and alive:
            k = int(len(alive) * cliffs[s])
            for v in random.sample(list(alive), k):
                rows.append((base + timedelta(seconds=s), "night_shift",
                             episode_id, vid(v), s, "quit", "tv", "US"))
                alive.discard(v)
        # gentle natural decay
        if random.random() < 0.1 and alive:
            v = random.choice(list(alive)); alive.discard(v)
            rows.append((base + timedelta(seconds=s), "night_shift",
                         episode_id, vid(v), s, "quit", "tv", "US"))
        # everyone still alive emits a 'watching' heartbeat
        for v in alive:
            rows.append((base + timedelta(seconds=s), "night_shift",
                         episode_id, vid(v), s, "watching", "tv", "US"))
    return rows

# insert rows with clickhouse_connect client.insert(...)
```

---

## 6. The agent (Gemini + tools) — the heart of the score

Gemini is given four tools and forced through a deterministic pipeline. Implement in `tools.py` (the actual functions) and `agent.py` (the model + loop).

**Tools (`tools.py`) — each makes a REAL ClickHouse call:**

```python
def query_retention_curve(show_id: str, episode_id: str) -> list[dict]:
    """Return [{video_second, viewers}] for the episode."""

def detect_cliffs(show_id: str, episode_id: str, min_drop_pct: float = 3.0) -> list[dict]:
    """Return top drop-off points: [{video_second, viewers_lost, drop_pct}] (window-function query)."""

def get_scene_context(episode_id: str, second: int) -> dict:
    """Return {scene_type, has_music, subtitle_text} covering that second."""

def get_catalog_patterns(show_id: str) -> list[dict]:
    """Return per-episode worst drop-offs to surface cross-episode patterns."""
```

**Agent (`agent.py`) — Vertex AI function calling:**

```python
import vertexai
from vertexai.generative_models import GenerativeModel, Tool, FunctionDeclaration
from app import tools

vertexai.init(project=PROJECT_ID, location="us-central1")

# 1) declare the tools to Gemini (name, description, params)
# 2) model = GenerativeModel("gemini-2.5-pro", tools=[Tool(function_declarations=[...])])
# 3) run a loop: send system+user prompt -> if Gemini requests a function call,
#    execute the matching python tool, feed the result back -> repeat until it returns text.
# 4) final call: ask Gemini to return ONLY JSON matching schemas.RetentionReport
```

**System prompt (enforces the deterministic pipeline — paste verbatim):**

```
You are Cliffhanger, a retention analyst for a streaming studio.
Analyze exactly one episode using ONLY the tools provided. Follow this order:
1. Call detect_cliffs to find the biggest drop-offs.
2. For each of the top 3 cliffs, call get_scene_context at that second.
3. Call get_catalog_patterns once for cross-episode signal.
For every cliff, state the timestamp (mm:ss), % of viewers lost, the on-screen cause
grounded in the scene context you retrieved, and ONE specific, actionable editorial fix.
Do not invent numbers — every figure must come from a tool result.
Return ONLY valid JSON matching the RetentionReport schema. No prose, no markdown.
```

**Report schema (`schemas.py`):**

```python
class Cliff(BaseModel):
    timestamp: str          # "04:12"
    video_second: int
    pct_lost: float
    viewers_lost: int
    scene_type: str
    cause: str              # Gemini's explanation
    fix: str                # Gemini's suggestion

class RetentionReport(BaseModel):
    show_id: str
    episode_id: str
    retention_curve: list[dict]   # for the chart
    cliffs: list[Cliff]
    catalog_insights: list[str]
```

> **ADK option:** if you'd rather use `google-adk`, register the same four functions as ADK `FunctionTool`s and run an `LlmAgent` — the pipeline and prompt are identical. Function calling via the Vertex SDK is the lower-risk path for a hackathon.

---

## 7. Backend API (`main.py`)

```
GET  /health                                   -> {"ok": true}
GET  /episodes                                 -> list of {show_id, episode_id}
POST /analyze  {show_id, episode_id}           -> RetentionReport (runs the agent)
GET  /retention/{show_id}/{episode_id}         -> raw curve (fast path for the chart)
```

`/analyze` runs the full Gemini agent loop and returns the JSON report. Cache results per episode so repeated demo runs are instant.

---

## 8. Frontend (the demo money shot)

`page.tsx`: episode picker → "Analyze" button → shows a spinner → renders:

- **`RetentionChart.tsx`** — Recharts line of `retention_curve`, with a red `ReferenceDot` + flag at each cliff second. Clicking a cliff scrolls to its card.
- **`CliffReport.tsx`** — ranked cards: `04:12 · −12% · Slow flashback, no music · Fix: cold-open the flashback or add score`.
- **`CatalogInsights.tsx`** — bullet list of cross-episode patterns.

**Design direction:** dark "control-room" aesthetic (near-black bg, one electric accent for the retention line, red for cliffs). Big legible timestamps. It should look like a tool a showrunner would actually open, not a class project. One accent color, generous spacing, monospace for numbers.

**The 3-minute video shot:** show the graph → click a red cliff → the card expands with the on-screen cause and the fix. That single interaction is the "oh, this is real" moment. Script it in `docs/DEMO_SCRIPT.md`.

---

## 9. Build order (do NOT skip ahead)

1. **Phase 1 — Data.** `docker-compose.yml` for local ClickHouse → `seed_clickhouse.py` creates schema + planted data + scenes. Verify the two queries in Section 4 return sensible cliffs.
2. **Phase 2 — Tools.** Implement the four functions in `tools.py`. Test each one directly against ClickHouse (no LLM yet).
3. **Phase 3 — Agent.** Wire Gemini function calling in `agent.py`. Confirm it walks the pipeline and returns valid `RetentionReport` JSON.
4. **Phase 4 — API.** FastAPI endpoints. Test `/analyze` end to end with curl.
5. **Phase 5 — Frontend.** Chart + report cards against the live API.
6. **Phase 6 — Deploy.** Backend → Cloud Run, frontend → Vercel. Point ClickHouse at ClickHouse Cloud.
7. **Phase 7 — Ship.** README with architecture diagram, MIT LICENSE, record the demo, fill the Devpost form.

Run and verify after **every** phase.

---

## 10. Environment (`.env.example`)

```
# ClickHouse
CLICKHOUSE_HOST=localhost
CLICKHOUSE_PORT=8123
CLICKHOUSE_USER=default
CLICKHOUSE_PASSWORD=
CLICKHOUSE_DATABASE=default

# Google Cloud / Vertex AI
GOOGLE_CLOUD_PROJECT=your-project-id
GOOGLE_CLOUD_LOCATION=us-central1
GOOGLE_APPLICATION_CREDENTIALS=./gcp-key.json
GEMINI_MODEL=gemini-2.5-pro
```

`backend/requirements.txt`:

```
fastapi
uvicorn[standard]
clickhouse-connect
google-cloud-aiplatform
pydantic
python-dotenv
```

---

## 11. Hackathon compliance checklist (bake in from day one)

- [ ] **ClickHouse called in code at runtime** — `tools.py` runs real queries via `clickhouse-connect`. Not just named in README.
- [ ] **Google Cloud called in code at runtime** — `agent.py` calls Gemini via Vertex AI.
- [ ] **Public repo + detectable open-source license** — `LICENSE` (MIT) at repo root, set in the About section.
- [ ] **Hosted project URL** — Cloud Run + Vercel links live and reachable.
- [ ] **3-minute demo video** — shows the product working (not a cinematic trailer), English or English subtitles, public on YouTube/Vimeo.
- [ ] **Track selected** — ClickHouse.
- [ ] **README** — architecture diagram, setup steps, and an explicit "how ClickHouse + Gemini are each used" section (judges look for this).
- [ ] Devpost submission form complete.

---

## 12. One-liner to kick off in Claude Code

> "Read BUILD_SPEC.md. Start with Phase 1: create docker-compose.yml, the ClickHouse schema, and seed_clickhouse.py with the planted cliffs from Section 5. Run it, show me the output of the retention and cliff-detection queries, then wait for my go-ahead before Phase 2."
