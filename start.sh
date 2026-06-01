#!/bin/bash
set -e

echo "[Hugging Face Deploy] Starting Redis server..."
redis-server --daemonize yes --port 6379

echo "[Hugging Face Deploy] Exporting local service URLs..."
export ORCHESTRATOR_URL=http://127.0.0.1:8001
export RESEARCHER_URL=http://127.0.0.1:8002
export ANALYST_URL=http://127.0.0.1:8003
export WRITER_URL=http://127.0.0.1:8004
export CRITIC_URL=http://127.0.0.1:8005
export MCP_SERVER_URL=http://127.0.0.1:8006
export REDIS_URL=redis://127.0.0.1:6379

echo "[Hugging Face Deploy] Starting microservices in background..."

cd /app/services/mcp-server
uvicorn main:app --host 127.0.0.1 --port 8006 > /app/mcp-server.log 2>&1 &

cd /app/services/critic
uvicorn main:app --host 127.0.0.1 --port 8005 > /app/critic.log 2>&1 &

cd /app/services/writer
uvicorn main:app --host 127.0.0.1 --port 8004 > /app/writer.log 2>&1 &

cd /app/services/analyst
uvicorn main:app --host 127.0.0.1 --port 8003 > /app/analyst.log 2>&1 &

cd /app/services/researcher
uvicorn main:app --host 127.0.0.1 --port 8002 > /app/researcher.log 2>&1 &

cd /app/services/orchestrator
uvicorn main:app --host 127.0.0.1 --port 8001 > /app/orchestrator.log 2>&1 &

# Sleep for a moment to let internal services start
sleep 3

echo "[Hugging Face Deploy] Starting gateway on public port 7860..."
cd /app/services/gateway
exec uvicorn main:app --host 0.0.0.0 --port 7860
