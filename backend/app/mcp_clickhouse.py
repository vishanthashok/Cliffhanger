"""
MCP ClickHouse bridge — routes SELECT queries through the official mcp-clickhouse
server so ClickHouse is invoked via MCP at runtime (hackathon track requirement).

Falls back to clickhouse-connect if the MCP server cannot be started.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)

_mcp_session = None
_mcp_lock = asyncio.Lock()
_mcp_failed = False


def _mcp_env() -> dict[str, str]:
    s = get_settings()
    env = os.environ.copy()
    env["CLICKHOUSE_HOST"] = s.clickhouse_host
    env["CLICKHOUSE_PORT"] = str(s.clickhouse_port)
    env["CLICKHOUSE_USER"] = s.clickhouse_user
    env["CLICKHOUSE_PASSWORD"] = s.clickhouse_password
    env["CLICKHOUSE_DATABASE"] = s.clickhouse_database
    env["CLICKHOUSE_SECURE"] = "true" if s.clickhouse_secure else "false"
    env["CLICKHOUSE_VERIFY"] = "false"
    return env


def _mcp_command() -> tuple[str, list[str]]:
    """Prefer `mcp-clickhouse` on PATH, else `python -m mcp_clickhouse`."""
    exe = shutil.which("mcp-clickhouse")
    if exe:
        return exe, []
    return "python", ["-m", "mcp_clickhouse.main"]


async def _ensure_session():
    """Lazy-start an MCP stdio client session to mcp-clickhouse."""
    global _mcp_session, _mcp_failed
    if _mcp_failed:
        return None
    if _mcp_session is not None:
        return _mcp_session

    async with _mcp_lock:
        if _mcp_session is not None:
            return _mcp_session
        if _mcp_failed:
            return None
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client

            cmd, args = _mcp_command()
            # Keep the stdio context alive for the process lifetime by storing it.
            params = StdioServerParameters(command=cmd, args=args, env=_mcp_env())
            # Use a long-lived pattern: enter contexts manually
            stdio_cm = stdio_client(params)
            read, write = await stdio_cm.__aenter__()
            session = ClientSession(read, write)
            await session.__aenter__()
            await session.initialize()
            _mcp_session = {"session": session, "stdio_cm": stdio_cm}
            logger.info("mcp-clickhouse session started")
            return _mcp_session
        except Exception as e:
            logger.warning("mcp-clickhouse unavailable, will use clickhouse-connect: %s", e)
            _mcp_failed = True
            return None


def _parse_mcp_result(result: Any) -> list[dict]:
    """Normalize mcp-clickhouse tool output into list[dict]."""
    texts: list[str] = []
    content = getattr(result, "content", None) or []
    for block in content:
        text = getattr(block, "text", None)
        if text:
            texts.append(text)
    raw = "\n".join(texts).strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        lines = [ln for ln in raw.splitlines() if ln.strip()]
        if len(lines) < 2:
            return [{"raw": raw}]
        headers = re.split(r"\t|,", lines[0])
        rows = []
        for ln in lines[1:]:
            vals = re.split(r"\t|,", ln)
            rows.append(dict(zip(headers, vals)))
        return rows

    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        # Official mcp-clickhouse shape: {"columns": [...], "rows": [[...], ...]}
        if "columns" in data and "rows" in data and isinstance(data["rows"], list):
            cols = data["columns"]
            out = []
            for row in data["rows"]:
                if isinstance(row, dict):
                    out.append(row)
                else:
                    out.append(dict(zip(cols, row)))
            return out
        for key in ("data", "rows", "result", "results"):
            if key in data and isinstance(data[key], list):
                rows = data[key]
                if rows and isinstance(rows[0], dict):
                    return rows
                return rows
        return [data]
    return [{"value": data}]


async def run_select_via_mcp(sql: str) -> list[dict] | None:
    """
    Execute a SELECT through mcp-clickhouse's run_query tool.
    Returns None if MCP is unavailable (caller should fall back).
    """
    bundle = await _ensure_session()
    if bundle is None:
        return None
    session = bundle["session"]
    try:
        # Official tool name on current mcp-clickhouse package
        result = await session.call_tool("run_query", {"query": sql})
        return _parse_mcp_result(result)
    except Exception as e:
        logger.warning("MCP query failed: %s", e)
        return None


def run_select_via_mcp_sync(sql: str) -> list[dict] | None:
    """Sync wrapper for FastAPI / tool call sites."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(run_select_via_mcp(sql))

    # Already in an event loop (e.g. FastAPI) — schedule a new task carefully
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(lambda: asyncio.run(run_select_via_mcp(sql))).result(timeout=120)


def format_literal(value: Any) -> str:
    """Escape a Python value for safe embedding in ClickHouse SQL (MCP has no named params)."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    s = str(value).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{s}'"


def render_sql(template: str, params: dict[str, Any]) -> str:
    """
    Replace ClickHouse named placeholders {name:Type} with escaped literals
    so the query can be sent to mcp-clickhouse.
    """
    def repl(match: re.Match) -> str:
        name = match.group(1)
        if name not in params:
            raise KeyError(f"Missing SQL param: {name}")
        return format_literal(params[name])

    return re.sub(r"\{(\w+):[^}]+\}", repl, template)
