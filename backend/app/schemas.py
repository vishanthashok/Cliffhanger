from __future__ import annotations

from pydantic import BaseModel, Field


class Cliff(BaseModel):
    timestamp: str  # "04:12"
    video_second: int
    pct_lost: float
    viewers_lost: int
    scene_type: str
    cause: str
    fix: str


class RetentionReport(BaseModel):
    show_id: str
    episode_id: str
    retention_curve: list[dict] = Field(default_factory=list)
    cliffs: list[Cliff] = Field(default_factory=list)
    catalog_insights: list[str] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    show_id: str
    episode_id: str


class EpisodeInfo(BaseModel):
    show_id: str
    episode_id: str
