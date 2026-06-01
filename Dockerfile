FROM python:3.11-slim

# Install system dependencies, including redis-server
RUN apt-get update && apt-get install -y --no-install-recommends \
    redis-server \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirement files
COPY services/gateway/requirements.txt ./gateway-req.txt
COPY services/orchestrator/requirements.txt ./orch-req.txt
COPY services/researcher/requirements.txt ./res-req.txt
COPY services/analyst/requirements.txt ./ana-req.txt
COPY services/writer/requirements.txt ./wri-req.txt
COPY services/critic/requirements.txt ./cri-req.txt
COPY services/mcp-server/requirements.txt ./mcp-req.txt

# Install all python dependencies in one layer
RUN pip install --no-cache-dir -r gateway-req.txt -r orch-req.txt -r res-req.txt -r ana-req.txt -r wri-req.txt -r cri-req.txt -r mcp-req.txt

# Copy source directories
COPY services/gateway /app/services/gateway
COPY services/orchestrator /app/services/orchestrator
COPY services/researcher /app/services/researcher
COPY services/analyst /app/services/analyst
COPY services/writer /app/services/writer
COPY services/critic /app/services/critic
COPY services/mcp-server /app/services/mcp-server

# Copy startup script
COPY start.sh /app/start.sh
RUN chmod +x /app/start.sh

# Hugging Face Spaces expects the container to listen on port 7860
EXPOSE 7860

CMD ["/app/start.sh"]
