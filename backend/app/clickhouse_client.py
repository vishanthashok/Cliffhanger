from __future__ import annotations

from typing import Any

import clickhouse_connect

from app.config import get_settings

_client = None


def get_client():
    global _client
    if _client is None:
        s = get_settings()
        _client = clickhouse_connect.get_client(
            host=s.clickhouse_host,
            port=s.clickhouse_port,
            username=s.clickhouse_user,
            password=s.clickhouse_password,
            database=s.clickhouse_database,
            secure=s.clickhouse_secure,
        )
    return _client


def query_rows(sql: str, parameters: dict[str, Any] | None = None) -> list[dict]:
    """Run a parameterized query and return list of dicts (column_name -> value)."""
    client = get_client()
    result = client.query(sql, parameters=parameters or {})
    cols = result.column_names
    return [dict(zip(cols, row)) for row in result.result_rows]


RETENTION_SQL = """
SELECT video_second,
       uniqExact(viewer_id) AS viewers
FROM playback_events
WHERE show_id = {show_id:String}
  AND episode_id = {episode_id:String}
  AND event_type = 'watching'
GROUP BY video_second
ORDER BY video_second
"""

CLIFFS_SQL = """
SELECT
    video_second,
    viewers,
    prev_viewers,
    viewers_lost,
    drop_pct
FROM (
    SELECT
        video_second,
        viewers,
        lagInFrame(viewers) OVER (ORDER BY video_second) AS prev_viewers,
        lagInFrame(viewers) OVER (ORDER BY video_second) - viewers AS viewers_lost,
        round(
            (lagInFrame(viewers) OVER (ORDER BY video_second) - viewers)
            / nullIf(lagInFrame(viewers) OVER (ORDER BY video_second), 0) * 100,
            1
        ) AS drop_pct
    FROM (
        SELECT video_second, uniqExact(viewer_id) AS viewers
        FROM playback_events
        WHERE show_id = {show_id:String}
          AND episode_id = {episode_id:String}
          AND event_type = 'watching'
        GROUP BY video_second
    )
)
WHERE viewers_lost > 0
  AND drop_pct >= {min_drop_pct:Float64}
ORDER BY viewers_lost DESC
LIMIT 10
"""

SCENE_SQL = """
SELECT scene_type, has_music, subtitle_text, start_second, end_second
FROM scenes
WHERE episode_id = {episode_id:String}
  AND start_second <= {second:UInt32}
  AND end_second >= {second:UInt32}
ORDER BY start_second DESC
LIMIT 1
"""

CATALOG_SQL = """
SELECT
    episode_id,
    argMax(video_second, drop_pct) AS worst_second,
    max(drop_pct) AS worst_drop_pct,
    argMax(viewers_lost, drop_pct) AS worst_viewers_lost
FROM (
    SELECT
        episode_id,
        video_second,
        viewers,
        lagInFrame(viewers) OVER (PARTITION BY episode_id ORDER BY video_second) AS prev_viewers,
        lagInFrame(viewers) OVER (PARTITION BY episode_id ORDER BY video_second) - viewers AS viewers_lost,
        round(
            (lagInFrame(viewers) OVER (PARTITION BY episode_id ORDER BY video_second) - viewers)
            / nullIf(lagInFrame(viewers) OVER (PARTITION BY episode_id ORDER BY video_second), 0) * 100,
            1
        ) AS drop_pct
    FROM (
        SELECT episode_id, video_second, uniqExact(viewer_id) AS viewers
        FROM playback_events
        WHERE show_id = {show_id:String}
          AND event_type = 'watching'
        GROUP BY episode_id, video_second
    )
)
WHERE viewers_lost > 0
GROUP BY episode_id
ORDER BY episode_id
"""

EPISODES_SQL = """
SELECT DISTINCT show_id, episode_id
FROM playback_events
ORDER BY show_id, episode_id
"""


def get_retention_curve(show_id: str, episode_id: str) -> list[dict]:
    return query_rows(RETENTION_SQL, {"show_id": show_id, "episode_id": episode_id})


def get_cliffs(show_id: str, episode_id: str, min_drop_pct: float = 3.0) -> list[dict]:
    return query_rows(
        CLIFFS_SQL,
        {"show_id": show_id, "episode_id": episode_id, "min_drop_pct": min_drop_pct},
    )


def get_scene(episode_id: str, second: int) -> dict:
    rows = query_rows(SCENE_SQL, {"episode_id": episode_id, "second": second})
    if not rows:
        return {
            "scene_type": "unknown",
            "has_music": 0,
            "subtitle_text": "",
        }
    row = rows[0]
    return {
        "scene_type": row["scene_type"],
        "has_music": int(row["has_music"]),
        "subtitle_text": row["subtitle_text"],
    }


def get_catalog(show_id: str) -> list[dict]:
    return query_rows(CATALOG_SQL, {"show_id": show_id})


def list_episodes() -> list[dict]:
    return query_rows(EPISODES_SQL)
