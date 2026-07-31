#!/usr/bin/env python
"""Smoke-test the four agent tools against a live ClickHouse (no LLM)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import tools


def main() -> int:
    show, ep = "night_shift", "night_shift_e1"
    print("=== query_retention_curve (sample) ===")
    curve = tools.query_retention_curve(show, ep)
    print(f"points: {len(curve)}")
    if curve:
        print("first:", curve[0], "last:", curve[-1])

    print("\n=== detect_cliffs ===")
    cliffs = tools.detect_cliffs(show, ep, min_drop_pct=3.0)
    print(json.dumps(cliffs[:5], indent=2, default=str))

    print("\n=== get_scene_context @ top cliffs ===")
    for c in cliffs[:3]:
        sec = int(c["video_second"])
        scene = tools.get_scene_context(ep, sec)
        print(f"  @{sec}s →", scene)

    print("\n=== get_catalog_patterns ===")
    catalog = tools.get_catalog_patterns(show)
    print(json.dumps(catalog, indent=2, default=str))

    # Sanity: planted cliffs should appear near 252 and 600
    seconds = {int(c["video_second"]) for c in cliffs}
    near_252 = any(abs(s - 252) <= 2 for s in seconds)
    near_600 = any(abs(s - 600) <= 2 for s in seconds)
    print("\n=== assertions ===")
    print("cliff near 252:", near_252)
    print("cliff near 600:", near_600)
    if not (near_252 and near_600):
        print("FAIL: expected planted cliffs missing")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
