"""
MCP Server — Tool Provider
--------------------------
This service provides two tools that agents can call:
1. search_arxiv   → finds academic papers on a topic
2. search_wikipedia → gets a summary from Wikipedia

Other services call this via HTTP. Simple as that.
"""

import arxiv
import wikipediaapi
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="MCP Tool Server")

wiki = wikipediaapi.Wikipedia(user_agent="MultiAgentResearcher/1.0", language="en")


# --- Request models (what callers must send) ---

class ArxivRequest(BaseModel):
    query: str
    max_results: int = 5


class WikiRequest(BaseModel):
    topic: str


# --- Tool 1: Search ArXiv for academic papers ---

@app.post("/tools/arxiv")
def search_arxiv(req: ArxivRequest):
    search = arxiv.Search(
        query=req.query,
        max_results=req.max_results,
        sort_by=arxiv.SortCriterion.Relevance
    )
    results = []
    for paper in search.results():
        results.append({
            "title": paper.title,
            "summary": paper.summary[:500],  # first 500 chars only
            "url": paper.entry_id,
            "published": str(paper.published.date())
        })
    return {"papers": results}


# --- Tool 2: Get Wikipedia summary ---

@app.post("/tools/wikipedia")
def search_wikipedia(req: WikiRequest):
    page = wiki.page(req.topic)
    if not page.exists():
        return {"summary": f"No Wikipedia page found for '{req.topic}'"}
    return {
        "title": page.title,
        "summary": page.summary[:1000],  # first 1000 chars
        "url": page.fullurl
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "mcp-server"}
