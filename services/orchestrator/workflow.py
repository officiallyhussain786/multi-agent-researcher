"""
Workflow — LangGraph Graph Definition
--------------------------------------
Flow:
  START → researcher → analyst → writer → critic → should_retry?
      YES (score < 0.7 and retries < 2) → back to researcher
      NO  → END

Each node publishes SSE events to Redis when stream_id is set.
"""

import os
import time
import json
import httpx
import redis
from langgraph.graph import StateGraph, END
from state import ResearchState

RESEARCHER_URL = os.getenv("RESEARCHER_URL", "http://researcher:8002")
ANALYST_URL    = os.getenv("ANALYST_URL",    "http://analyst:8003")
WRITER_URL     = os.getenv("WRITER_URL",     "http://writer:8004")
CRITIC_URL     = os.getenv("CRITIC_URL",     "http://critic:8005")
REDIS_URL      = os.getenv("REDIS_URL",      "redis://redis:6379")

_redis = None

def get_redis():
    global _redis
    if _redis is None:
        try:
            _redis = redis.from_url(REDIS_URL, decode_responses=True)
            _redis.ping()
        except Exception:
            _redis = None
    return _redis


def publish(stream_id: str, event: dict):
    """Publish an SSE event to Redis. No-op if stream_id is empty or Redis unavailable."""
    if not stream_id:
        return
    r = get_redis()
    if r:
        try:
            r.publish(f"stream:{stream_id}", json.dumps(event))
        except Exception:
            pass


def call_service(fn, service_name: str, max_retries: int = 4, wait: int = 12) -> dict:
    """Call a downstream service with retry on Groq 429 rate limits."""
    for attempt in range(max_retries):
        data = fn()
        detail = str(data.get("detail", ""))
        if "429" in detail or "rate limit" in detail.lower() or "rate_limit" in detail.lower():
            if attempt < max_retries - 1:
                print(f"[Orchestrator] {service_name} rate limited. Retrying in {wait}s... ({attempt + 1}/{max_retries - 1})")
                time.sleep(wait)
                continue
        return data
    return data


# ── Nodes ──────────────────────────────────────────────────────────────────────

def researcher_node(state: ResearchState) -> ResearchState:
    sid = state.get("stream_id", "")
    print(f"[Orchestrator] → Researcher (attempt {state.get('retry_count', 0) + 1})")
    publish(sid, {"type": "agent", "agent": "researcher", "status": "running"})

    data = call_service(
        lambda: httpx.post(f"{RESEARCHER_URL}/research",
                           json={"topic": state["topic"]}, timeout=180).json(),
        "Researcher"
    )
    print(f"[Orchestrator] Researcher response keys: {list(data.keys())}")
    if "detail" in data:
        publish(sid, {"type": "agent", "agent": "researcher", "status": "error"})
        raise Exception(f"Researcher failed: {data['detail']}")

    publish(sid, {"type": "agent", "agent": "researcher", "status": "done"})
    return {
        **state,
        "findings": data.get("findings", ""),
        "sources":  data.get("sources", []),
        "retry_count": state.get("retry_count", 0)
    }


def analyst_node(state: ResearchState) -> ResearchState:
    sid = state.get("stream_id", "")
    print("[Orchestrator] → Analyst")
    publish(sid, {"type": "agent", "agent": "analyst", "status": "running"})

    data = call_service(
        lambda: httpx.post(f"{ANALYST_URL}/analyze", json={
            "topic": state["topic"],
            "findings": state["findings"],
            "sources": state["sources"]
        }, timeout=60).json(),
        "Analyst"
    )
    if "detail" in data:
        publish(sid, {"type": "agent", "agent": "analyst", "status": "error"})
        raise Exception(f"Analyst failed: {data['detail']}")

    publish(sid, {"type": "agent", "agent": "analyst", "status": "done"})
    return {**state, "verified_facts": data["verified_facts"]}


def writer_node(state: ResearchState) -> ResearchState:
    sid = state.get("stream_id", "")
    print("[Orchestrator] → Writer")
    publish(sid, {"type": "agent", "agent": "writer", "status": "running"})

    data = call_service(
        lambda: httpx.post(f"{WRITER_URL}/write", json={
            "topic": state["topic"],
            "verified_facts": state["verified_facts"],
            "sources": state["sources"]
        }, timeout=60).json(),
        "Writer"
    )
    if "detail" in data:
        publish(sid, {"type": "agent", "agent": "writer", "status": "error"})
        raise Exception(f"Writer failed: {data['detail']}")

    publish(sid, {"type": "agent", "agent": "writer", "status": "done"})
    return {**state, "report": data["report"]}


def critic_node(state: ResearchState) -> ResearchState:
    sid = state.get("stream_id", "")
    print("[Orchestrator] → Critic")
    publish(sid, {"type": "agent", "agent": "critic", "status": "running"})

    data = call_service(
        lambda: httpx.post(f"{CRITIC_URL}/critique", json={
            "topic": state["topic"],
            "report": state["report"]
        }, timeout=60).json(),
        "Critic"
    )
    if "detail" in data:
        publish(sid, {"type": "agent", "agent": "critic", "status": "error"})
        raise Exception(f"Critic failed: {data['detail']}")

    publish(sid, {"type": "agent", "agent": "critic", "status": "done"})
    return {
        **state,
        "score":    data["overall_score"],
        "feedback": data.get("feedback", ""),
        "approved": data["approved"]
    }


def should_retry(state: ResearchState) -> str:
    retry_count = state.get("retry_count", 0)
    if not state["approved"] and retry_count < 2:
        print(f"[Orchestrator] Score {state['score']} too low. Retrying... ({retry_count + 1}/2)")
        return "retry"
    print(f"[Orchestrator] Score {state['score']}. Done!")
    return "end"


def increment_retry(state: ResearchState) -> ResearchState:
    return {**state, "retry_count": state.get("retry_count", 0) + 1}


# ── Graph ──────────────────────────────────────────────────────────────────────

def build_graph():
    graph = StateGraph(ResearchState)
    graph.add_node("researcher", researcher_node)
    graph.add_node("analyst",    analyst_node)
    graph.add_node("writer",     writer_node)
    graph.add_node("critic",     critic_node)
    graph.add_node("retry",      increment_retry)

    graph.set_entry_point("researcher")
    graph.add_edge("researcher", "analyst")
    graph.add_edge("analyst",    "writer")
    graph.add_edge("writer",     "critic")
    graph.add_conditional_edges("critic", should_retry, {"retry": "retry", "end": END})
    graph.add_edge("retry", "researcher")
    return graph.compile()


workflow = build_graph()


def run_research(topic: str, stream_id: str = "") -> dict:
    initial_state = {
        "stream_id":     stream_id,
        "topic":         topic,
        "findings":      "",
        "sources":       [],
        "verified_facts":"",
        "report":        "",
        "score":         0.0,
        "feedback":      "",
        "approved":      False,
        "retry_count":   0
    }
    final_state = workflow.invoke(initial_state)
    return {
        "topic":    final_state["topic"],
        "report":   final_state["report"],
        "score":    final_state["score"],
        "feedback": final_state["feedback"],
        "sources":  final_state["sources"],
        "retries":  final_state["retry_count"]
    }
