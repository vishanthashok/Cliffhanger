# Devpost submission checklist (ClickHouse track)

Use this when filling https://agentic-cinema.devpost.com/

## Required fields

- [ ] **Project title:** Cliffhanger
- [ ] **Tagline:** Agentic retention analyst that finds where viewers quit — and why
- [ ] **Track:** ClickHouse
- [ ] **Public repo URL:** (GitHub, MIT LICENSE at root)
- [ ] **Hosted project URL:** Vercel frontend (and/or Cloud Run API docs)
- [ ] **Demo video:** ≤3 minutes, English, YouTube/Vimeo — see `docs/DEMO_SCRIPT.md`
- [ ] **Text description:** features, ClickHouse + Gemini usage, learnings

## Runtime proof (judges check the code)

- [ ] ClickHouse via **mcp-clickhouse** in `backend/app/mcp_clickhouse.py` + `tools.py`
- [ ] Gemini via Vertex in `backend/app/agent.py` (`google-cloud-aiplatform`)
- [ ] README section: "How ClickHouse + Gemini are each used at runtime"

## Before submit

- [ ] Seed ClickHouse Cloud; cliffs visible on `night_shift_e1`
- [ ] Cloud Run `/health` and `/analyze` work publicly
- [ ] Vercel UI Analyze → graph → click red cliff works
- [ ] Repo About shows MIT license
