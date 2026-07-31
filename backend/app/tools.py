"""
Agent tools — each makes a REAL ClickHouse call.
When USE_MCP=true, SELECTs go through mcp-clickhouse (hackathon requirement).
Otherwise (or on MCP failure) falls back to clickhouse-connect.
"""
from __future__ import annotations

import logging
from typing import Any

from app import clickhouse_client as ch
from app.config import get_settings
from app.mcp_clickhouse import render_sql, run_select_via_mcp_sync

logger = logging.getLogger(__name__)


def _query(sql_template: str, params: dict[str, Any]) -> list[dict]:
    settings = get_settings()
    if settings.use_mcp:
        rendered = render_sql(sql_template, params)
        rows = run_select_via_mcp_sync(rendered)
        if rows is not None:
            logger.debug("MCP returned %d rows", len(rows))
            return _coerce_rows(rows)
        logger.info("MCP unavailable — falling back to clickhouse-connect")
    return ch.query_rows(sql_template, params)


def _coerce_rows(rows: list[dict]) -> list[dict]:
    """Best-effort type coercion for MCP JSON string values."""
    out = []
    for row in rows:
        coerced: dict[str, Any] = {}
        for k, v in row.items():
            if isinstance(v, str):
                try:
                    if "." in v:
                        coerced[k] = float(v)
                    else:
                        coerced[k] = int(v)
                    continue
                except ValueError:
                    pass
            coerced[k] = v
        out.append(coerced)
    return out


def query_retention_curve(show_id: str, episode_id: str) -> list[dict]:
    """Return [{video_second, viewers}] for the episode."""
    return _query(ch.RETENTION_SQL, {"show_id": show_id, "episode_id": episode_id})


def detect_cliffs(
    show_id: str, episode_id: str, min_drop_pct: float = 3.0
) -> list[dict]:
    """Return top drop-off points: [{video_second, viewers_lost, drop_pct}] (window-function query)."""
    return _query(
        ch.CLIFFS_SQL,
        {"show_id": show_id, "episode_id": episode_id, "min_drop_pct": min_drop_pct},
    )


def get_scene_context(episode_id: str, second: int) -> dict:
    """Return {scene_type, has_music, subtitle_text} covering that second."""
    rows = _query(ch.SCENE_SQL, {"episode_id": episode_id, "second": int(second)})
    if not rows:
        return {"scene_type": "unknown", "has_music": 0, "subtitle_text": ""}
    row = rows[0]
    return {
        "scene_type": row.get("scene_type", "unknown"),
        "has_music": int(row.get("has_music", 0)),
        "subtitle_text": row.get("subtitle_text", ""),
    }


def get_catalog_patterns(show_id: str) -> list[dict]:
    """Return per-episode worst drop-offs to surface cross-episode patterns."""
    return _query(ch.CATALOG_SQL, {"show_id": show_id})
