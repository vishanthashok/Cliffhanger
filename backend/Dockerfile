FROM python:3.11-slim

WORKDIR /app

# System deps for mcp-clickhouse / networking
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY data ./data

COPY entrypoint.sh ./entrypoint.sh
RUN chmod +x ./entrypoint.sh

ENV PORT=8080
ENV PYTHONUNBUFFERED=1
ENV USE_MCP=true

# Start API on 0.0.0.0:$PORT (Cloud Run requirement)
CMD ["./entrypoint.sh"]
