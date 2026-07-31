"""
Cliffhanger FastAPI — retention analysis API powered by ClickHouse + Gemini.
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.agent import analyze_episode
from app.clickhouse_client import get_retention_curve, list_episodes
from app.config import get_settings
from app.schemas import AnalyzeRequest, EpisodeInfo, RetentionReport

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("cliffhanger")

settings = get_settings()

app = FastAPI(
    title="Cliffhanger",
    description="Agentic retention analyst for streaming shows",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory cache: (show_id, episode_id) -> RetentionReport dict
_report_cache: dict[tuple[str, str], dict[str, Any]] = {}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/episodes", response_model=list[EpisodeInfo])
def episodes():
    try:
        rows = list_episodes()
        if not rows:
            # Seed defaults so UI works before seed
            return [
                EpisodeInfo(show_id="night_shift", episode_id="night_shift_e1"),
                EpisodeInfo(show_id="night_shift", episode_id="night_shift_e2"),
                EpisodeInfo(show_id="night_shift", episode_id="night_shift_e3"),
            ]
        return [EpisodeInfo(**r) for r in rows]
    except Exception as e:
        logger.warning("episodes fallback: %s", e)
        return [
            EpisodeInfo(show_id="night_shift", episode_id="night_shift_e1"),
            EpisodeInfo(show_id="night_shift", episode_id="night_shift_e2"),
            EpisodeInfo(show_id="night_shift", episode_id="night_shift_e3"),
        ]


@app.post("/analyze", response_model=RetentionReport)
def analyze(req: AnalyzeRequest):
    key = (req.show_id, req.episode_id)
    if key in _report_cache:
        return RetentionReport.model_validate(_report_cache[key])
    try:
        report = analyze_episode(req.show_id, req.episode_id)
        _report_cache[key] = report.model_dump()
        return report
    except Exception as e:
        logger.exception("analyze failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/retention/{show_id}/{episode_id}")
def retention(show_id: str, episode_id: str):
    try:
        return get_retention_curve(show_id, episode_id)
    except Exception as e:
        logger.exception("retention failed")
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.delete("/cache")
def clear_cache():
    _report_cache.clear()
    return {"cleared": True}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.port,
        reload=True,
    )
