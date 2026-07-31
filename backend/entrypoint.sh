#!/bin/sh
# Cloud Run entrypoint: API listens on 0.0.0.0:$PORT
# mcp-clickhouse is launched on-demand by the Python MCP client (stdio),
# so no long-running sidecar process is required in this container.
set -e
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8080}"
