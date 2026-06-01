---
title: Multi Agent Researcher
emoji: 🚀
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Multi-Agent Research Assistant

Give it any topic → it autonomously researches, fact-checks, and delivers a structured report.

## Architecture

```
User → Gateway (8000)
         ↓
    Orchestrator (8001)  ← LangGraph manages the flow
         ↓
    ┌────┴────────────────────┐
    ↓         ↓         ↓    ↓
Researcher  Analyst  Writer  Critic
  (8002)    (8003)   (8004)  (8005)
    ↓
MCP Server (8006)
  - ArXiv search
  - Wikipedia lookup
```

## Flow

```
Researcher → searches web + arxiv + wikipedia
    ↓
Analyst → fact-checks, removes duplicates
    ↓
Writer → writes structured markdown report
    ↓
Critic → scores quality (0.0 - 1.0)
    ↓
Score < 0.7? → retry (max 2 times)
Score ≥ 0.7? → return report to user
```

## Tech Stack

- **LangGraph** — stateful agent orchestration with retry loop
- **Groq (Llama 3.3 70B)** — free, fast LLM
- **Tavily** — live web search
- **MCP Server** — custom tool server (ArXiv + Wikipedia)
- **FastAPI** — each service is a FastAPI app
- **Docker Compose** — runs everything with one command

## Setup

1. Clone the repo
2. Add your API keys to `.env`:
```
GROQ_API_KEY=your_key
TAVILY_API_KEY=your_key
```

3. Run:
```bash
docker compose up --build
```

4. Use it:
```bash
curl -X POST http://localhost:8000/research \
  -H "Content-Type: application/json" \
  -d '{"topic": "impact of AI on healthcare in 2026"}'
```

Or open http://localhost:8000/docs for the interactive UI.

## Services

| Service | Port | Job |
|---|---|---|
| gateway | 8000 | Entry point for users |
| orchestrator | 8001 | LangGraph workflow manager |
| researcher | 8002 | Web + ArXiv + Wikipedia search |
| analyst | 8003 | Fact checker |
| writer | 8004 | Report generator |
| critic | 8005 | Quality scorer |
| mcp-server | 8006 | Tool provider |
| redis | 6379 | Cache |
