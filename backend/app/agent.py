"""
Gemini agent on Vertex AI — function-calling loop over ClickHouse tools.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from app import tools
from app.config import get_settings
from app.schemas import Cliff, RetentionReport

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are Cliffhanger, a retention analyst for a streaming studio.
Analyze exactly one episode using ONLY the tools provided. Follow this order:
1. Call detect_cliffs to find the biggest drop-offs.
2. For each of the top 3 cliffs, call get_scene_context at that second.
3. Call get_catalog_patterns once for cross-episode signal.
For every cliff, state the timestamp (mm:ss), % of viewers lost, the on-screen cause
grounded in the scene context you retrieved, and ONE specific, actionable editorial fix.
Do not invent numbers — every figure must come from a tool result.
Return ONLY valid JSON matching the RetentionReport schema. No prose, no markdown."""

TOOL_DECLARATIONS = [
    {
        "name": "detect_cliffs",
        "description": (
            "Detect the biggest viewer drop-off points (cliffs) for an episode "
            "using ClickHouse window functions. Returns video_second, viewers_lost, drop_pct."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "show_id": {"type": "string"},
                "episode_id": {"type": "string"},
                "min_drop_pct": {
                    "type": "number",
                    "description": "Minimum drop percentage to include (default 3.0)",
                },
            },
            "required": ["show_id", "episode_id"],
        },
    },
    {
        "name": "get_scene_context",
        "description": (
            "Look up what is on screen at a given video second: scene_type, "
            "has_music, subtitle_text."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "episode_id": {"type": "string"},
                "second": {"type": "integer"},
            },
            "required": ["episode_id", "second"],
        },
    },
    {
        "name": "get_catalog_patterns",
        "description": (
            "Cross-episode worst drop-offs for a show, for catalog-level insights."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "show_id": {"type": "string"},
            },
            "required": ["show_id"],
        },
    },
    {
        "name": "query_retention_curve",
        "description": "Return per-second viewer counts for the retention chart.",
        "parameters": {
            "type": "object",
            "properties": {
                "show_id": {"type": "string"},
                "episode_id": {"type": "string"},
            },
            "required": ["show_id", "episode_id"],
        },
    },
]


def _dispatch(name: str, args: dict[str, Any]) -> Any:
    if name == "detect_cliffs":
        return tools.detect_cliffs(
            args["show_id"],
            args["episode_id"],
            float(args.get("min_drop_pct", 3.0)),
        )
    if name == "get_scene_context":
        return tools.get_scene_context(args["episode_id"], int(args["second"]))
    if name == "get_catalog_patterns":
        return tools.get_catalog_patterns(args["show_id"])
    if name == "query_retention_curve":
        return tools.query_retention_curve(args["show_id"], args["episode_id"])
    raise ValueError(f"Unknown tool: {name}")


def _seconds_to_timestamp(seconds: int) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m:02d}:{s:02d}"


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        text = text[start : end + 1]
    return json.loads(text)


def _offline_report(show_id: str, episode_id: str) -> RetentionReport:
    """
    Deterministic fallback when Vertex credentials are missing.
    Still uses REAL ClickHouse tool calls — only the prose is templated.
    """
    cliffs_raw = tools.detect_cliffs(show_id, episode_id, min_drop_pct=3.0)[:3]
    catalog = tools.get_catalog_patterns(show_id)
    curve = tools.query_retention_curve(show_id, episode_id)

    cliffs: list[Cliff] = []
    for c in cliffs_raw:
        second = int(c.get("video_second", 0))
        scene = tools.get_scene_context(episode_id, second)
        scene_type = scene.get("scene_type", "unknown")
        subtitle = scene.get("subtitle_text", "")
        has_music = int(scene.get("has_music", 0))
        pct = float(c.get("drop_pct") or 0)
        lost = int(c.get("viewers_lost") or 0)

        if scene_type == "flashback":
            cause = (
                f"Abrupt flashback ({subtitle or 'no subtitle'}) with "
                f"{'score' if has_music else 'no music'} — viewers lose narrative momentum."
            )
            fix = "Cold-open the flashback or add a short bridging score before the time jump."
        elif scene_type == "recap":
            cause = f"Extended recap card ({subtitle or 'Previously on…'}) — skip-prone for returning viewers."
            fix = "Cut the recap to under 20 seconds or make it skippable with a progress skip button."
        elif scene_type == "credits":
            cause = f"Credits begin early ({subtitle or 'credits'}) while story energy is still high."
            fix = "Hold the final beat 30–45s longer before rolling credits; tease next episode cold open."
        elif scene_type == "dialogue":
            cause = f"Dense exposition dialogue ({subtitle[:80] or 'long dialogue'}) with no music bed."
            fix = "Break the monologue with a visual cutaway or underscore with tension music."
        else:
            cause = f"On-screen {scene_type}: {subtitle or 'scene change'} coincides with the drop."
            fix = "Tighten pacing around this beat and re-test with a 5-second trim."

        cliffs.append(
            Cliff(
                timestamp=_seconds_to_timestamp(second),
                video_second=second,
                pct_lost=pct,
                viewers_lost=lost,
                scene_type=scene_type,
                cause=cause,
                fix=fix,
            )
        )

    insights: list[str] = []
    for row in catalog:
        ep = row.get("episode_id", "?")
        worst = int(row.get("worst_second") or 0)
        drop = float(row.get("worst_drop_pct") or 0)
        insights.append(
            f"{ep}: worst cliff at {_seconds_to_timestamp(worst)} (−{drop}% viewers)."
        )
    if len(catalog) >= 2:
        early = [r for r in catalog if int(r.get("worst_second") or 9999) < 300]
        if early:
            insights.append(
                "Pattern: multiple episodes leak viewers in act one — audit openings and recaps."
            )

    return RetentionReport(
        show_id=show_id,
        episode_id=episode_id,
        retention_curve=curve,
        cliffs=cliffs,
        catalog_insights=insights,
    )


def analyze_episode(show_id: str, episode_id: str) -> RetentionReport:
    settings = get_settings()
    if not settings.google_cloud_project or settings.google_cloud_project == "your-project-id":
        logger.warning("No GCP project configured — using offline ClickHouse-backed report")
        return _offline_report(show_id, episode_id)

    try:
        import vertexai
        from vertexai.generative_models import (
            Content,
            FunctionDeclaration,
            GenerativeModel,
            Part,
            Tool,
        )
    except ImportError:
        logger.warning("vertexai not installed — offline report")
        return _offline_report(show_id, episode_id)

    try:
        vertexai.init(
            project=settings.google_cloud_project,
            location=settings.google_cloud_location,
        )

        declarations = [
            FunctionDeclaration(
                name=d["name"],
                description=d["description"],
                parameters=d["parameters"],
            )
            for d in TOOL_DECLARATIONS
        ]
        tool = Tool(function_declarations=declarations)
        model = GenerativeModel(
            settings.gemini_model,
            tools=[tool],
            system_instruction=SYSTEM_PROMPT,
        )

        user_msg = (
            f"Analyze show_id={show_id} episode_id={episode_id}. "
            "Follow the required tool order, then return RetentionReport JSON with fields: "
            "show_id, episode_id, cliffs (timestamp, video_second, pct_lost, viewers_lost, "
            "scene_type, cause, fix), catalog_insights (list of strings). "
            "Omit retention_curve from your JSON — the API will attach it."
        )

        chat = model.start_chat()
        response = chat.send_message(user_msg)

        # Tool-calling loop
        for _ in range(16):
            candidate = response.candidates[0]
            parts = candidate.content.parts
            fn_calls = [p for p in parts if getattr(p, "function_call", None)]
            if not fn_calls:
                break

            fn_response_parts = []
            for part in fn_calls:
                fc = part.function_call
                name = fc.name
                args = dict(fc.args) if fc.args else {}
                logger.info("Tool call: %s(%s)", name, args)
                result = _dispatch(name, args)
                fn_response_parts.append(
                    Part.from_function_response(
                        name=name,
                        response={"result": result},
                    )
                )

            response = chat.send_message(fn_response_parts)

        text = ""
        for part in response.candidates[0].content.parts:
            if getattr(part, "text", None):
                text += part.text

        data = _extract_json(text)
        data["show_id"] = show_id
        data["episode_id"] = episode_id
        # Always attach authoritative curve from ClickHouse
        data["retention_curve"] = tools.query_retention_curve(show_id, episode_id)
        return RetentionReport.model_validate(data)

    except Exception as e:
        logger.exception("Vertex agent failed (%s) — falling back to offline report", e)
        return _offline_report(show_id, episode_id)
