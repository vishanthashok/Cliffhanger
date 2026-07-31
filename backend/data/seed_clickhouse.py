"""
Seed ClickHouse with Night Shift synthetic playback events and planted cliffs.
Run: python -m data.seed_clickhouse  (from backend/)
  or: python backend/data/seed_clickhouse.py
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import clickhouse_connect
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

SHOW_ID = "night_shift"
EPISODES = ["night_shift_e1", "night_shift_e2", "night_shift_e3"]
# FAST_SEED=1 uses fewer viewers for quicker local demos (cliffs still plant correctly)
N_VIEWERS = 200 if os.getenv("FAST_SEED", "").lower() in ("1", "true", "yes") else 1000
LENGTH = 1800
BATCH_SIZE = 50_000

CLIFFS = {
    "night_shift_e1": {252: 0.12, 600: 0.08},
    "night_shift_e2": {95: 0.15},
    "night_shift_e3": {1400: 0.06},
}


def vid(n: int) -> str:
    return hashlib.sha256(f"viewer{n}".encode()).hexdigest()[:16]


def get_client():
    host = os.getenv("CLICKHOUSE_HOST", "localhost")
    port = int(os.getenv("CLICKHOUSE_PORT", "8123"))
    user = os.getenv("CLICKHOUSE_USER", "default")
    password = os.getenv("CLICKHOUSE_PASSWORD", "")
    database = os.getenv("CLICKHOUSE_DATABASE", "default")
    secure = os.getenv("CLICKHOUSE_SECURE", "false").lower() in ("1", "true", "yes")
    return clickhouse_connect.get_client(
        host=host,
        port=port,
        username=user,
        password=password,
        database=database,
        secure=secure,
    )


def create_schema(client) -> None:
    client.command(
        """
        CREATE TABLE IF NOT EXISTS playback_events (
            event_time   DateTime,
            show_id      String,
            episode_id   String,
            viewer_id    String,
            video_second UInt32,
            event_type   Enum8('watching'=1,'pause'=2,'rewind'=3,'seek'=4,'quit'=5),
            device       LowCardinality(String),
            country      LowCardinality(String)
        ) ENGINE = MergeTree
        ORDER BY (show_id, episode_id, video_second, event_time)
        """
    )
    client.command(
        """
        CREATE TABLE IF NOT EXISTS scenes (
            episode_id    String,
            start_second  UInt32,
            end_second    UInt32,
            scene_type    LowCardinality(String),
            has_music     UInt8,
            subtitle_text String
        ) ENGINE = MergeTree
        ORDER BY (episode_id, start_second)
        """
    )


def flush(client, rows: list) -> list:
    if not rows:
        return rows
    client.insert(
        "playback_events",
        rows,
        column_names=[
            "event_time",
            "show_id",
            "episode_id",
            "viewer_id",
            "video_second",
            "event_type",
            "device",
            "country",
        ],
    )
    return []


def generate_and_insert(client, episode_id: str, n_viewers: int = N_VIEWERS, length: int = LENGTH) -> int:
    """Stream synthetic events into ClickHouse in batches. Returns rows inserted."""
    random.seed(hash(episode_id) & 0xFFFFFFFF)
    base = datetime(2026, 7, 1, 20, 0, 0)
    alive = set(range(n_viewers))
    cliffs = CLIFFS.get(episode_id, {})
    rows: list = []
    total = 0

    for s in range(length):
        if s in cliffs and alive:
            k = max(1, int(len(alive) * cliffs[s]))
            k = min(k, len(alive))
            for v in random.sample(list(alive), k):
                rows.append(
                    (
                        base + timedelta(seconds=s),
                        SHOW_ID,
                        episode_id,
                        vid(v),
                        s,
                        "quit",
                        "tv",
                        "US",
                    )
                )
                alive.discard(v)

        # ~0.1%/sec natural decay among remaining viewers
        if random.random() < 0.001 and alive:
            v = random.choice(list(alive))
            alive.discard(v)
            rows.append(
                (
                    base + timedelta(seconds=s),
                    SHOW_ID,
                    episode_id,
                    vid(v),
                    s,
                    "quit",
                    "tv",
                    "US",
                )
            )

        for v in alive:
            rows.append(
                (
                    base + timedelta(seconds=s),
                    SHOW_ID,
                    episode_id,
                    vid(v),
                    s,
                    "watching",
                    "tv",
                    "US",
                )
            )

        if len(rows) >= BATCH_SIZE:
            n = len(rows)
            rows = flush(client, rows)
            total += n
            print(f"  {episode_id}: inserted {total:,} rows…", flush=True)

    n = len(rows)
    flush(client, rows)
    total += n
    print(f"  {episode_id}: done — {total:,} rows, {len(alive)} still watching at end", flush=True)
    return total


def load_scenes(client) -> int:
    scenes_path = Path(__file__).parent / "scenes.json"
    with open(scenes_path, encoding="utf-8") as f:
        scenes = json.load(f)
    client.command("TRUNCATE TABLE IF EXISTS scenes")
    rows = [
        (
            s["episode_id"],
            s["start_second"],
            s["end_second"],
            s["scene_type"],
            s["has_music"],
            s["subtitle_text"],
        )
        for s in scenes
    ]
    client.insert(
        "scenes",
        rows,
        column_names=[
            "episode_id",
            "start_second",
            "end_second",
            "scene_type",
            "has_music",
            "subtitle_text",
        ],
    )
    return len(rows)


def verify(client) -> None:
    print("\n=== Verification: retention sample (e1 @ cliffs) ===")
    result = client.query(
        """
        SELECT video_second, uniqExact(viewer_id) AS viewers
        FROM playback_events
        WHERE show_id = {show_id:String}
          AND episode_id = {episode_id:String}
          AND event_type = 'watching'
          AND video_second IN (251, 252, 253, 599, 600, 601)
        GROUP BY video_second
        ORDER BY video_second
        """,
        parameters={"show_id": SHOW_ID, "episode_id": "night_shift_e1"},
    )
    for row in result.result_rows:
        print(f"  second {row[0]}: {row[1]} viewers")

    print("\n=== Verification: cliff detection (e1) ===")
    result = client.query(
        """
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
        WHERE viewers_lost > 0
        ORDER BY viewers_lost DESC
        LIMIT 10
        """,
        parameters={"show_id": SHOW_ID, "episode_id": "night_shift_e1"},
    )
    for row in result.result_rows:
        print(
            f"  @{row[0]}s: {row[1]} viewers, lost {row[3]} ({row[4]}%)"
        )


def main() -> int:
    print("Connecting to ClickHouse…")
    client = get_client()
    print("Creating schema…")
    create_schema(client)

    print("Truncating playback_events…")
    client.command("TRUNCATE TABLE IF EXISTS playback_events")

    total = 0
    for ep in EPISODES:
        print(f"Seeding {ep}…")
        total += generate_and_insert(client, ep)

    n_scenes = load_scenes(client)
    print(f"Loaded {n_scenes} scenes.")
    print(f"Total playback events: {total:,}")
    verify(client)
    print("\nSeed complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
