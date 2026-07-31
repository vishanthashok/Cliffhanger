# Cliffhanger — Demo Script (≤ 3 minutes)

Shot list for the Agentic Cinema / ClickHouse track submission video.
Record in English (or add English subtitles). Show the **product working**, not a trailer.

---

## 0:00–0:20 — Hook

- Full-screen: dark control-room UI, brand **Cliffhanger** visible.
- VO: *"Showrunners know viewers leave. They don't know exactly when — or why."*
- Cut to episode picker on `night_shift_e1`.

## 0:20–0:50 — Analyze

- Click **Analyze**.
- Show the spinner: *"Querying ClickHouse · Gemini synthesizing report"*.
- VO: *"Cliffhanger rebuilds the retention curve from playback events in ClickHouse, then Gemini explains the cliffs."*

## 0:50–1:40 — The money shot

- Retention curve animates in (electric green line).
- Zoom / pan to the **red cliff markers**.
- **Click the cliff at ~04:12 (252s)**.
- Card scrolls into view: flashback, −12%, cause + editorial fix.
- VO: *"At four-twelve, twelve percent quit — flashback, no music. The fix: cold-open it or add score."*

## 1:40–2:20 — Catalog + architecture

- Scroll to **Catalog patterns**.
- VO: *"Cross-episode, ClickHouse surfaces the same early-leak pattern."*
- Quick cut to architecture diagram in README (or a slide):
  - ClickHouse = per-second analytics + window-function cliff detection (via **mcp-clickhouse**)
  - Gemini on Vertex AI = tool loop + report

## 2:20–2:50 — Second cliff (optional polish)

- Switch to `night_shift_e2` or click the recap cliff.
- Show "Previously on…" quit spike.

## 2:50–3:00 — Close

- End on hosted URL + GitHub.
- VO: *"Cliffhanger — retention that showrunners can act on. ClickHouse track."*
- Fade out.

---

## Checklist before recording

- [ ] Seed data loaded; cliffs visible on e1 @ 252 and 600
- [ ] Backend `/analyze` cached so second take is instant
- [ ] Frontend on Vercel (or localhost with clean UI)
- [ ] Mic levels / no desktop notifications
