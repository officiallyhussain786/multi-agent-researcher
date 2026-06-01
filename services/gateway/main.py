"""
Gateway — Single Entry Point
Features:
  - POST /research        → sync research (existing)
  - GET  /research/stream → SSE live streaming (new)
  - GET  /history         → per-user session list
  - GET  /history/{id}    → single session (ownership checked)
  - POST /chat/{id}       → follow-up Q&A on a report (new)
  - GET  /download/{id}/pdf|markdown
"""

import os
import re
import uuid
import io
import json
import threading
import asyncio
from datetime import datetime

import httpx
import redis
import redis.asyncio as aioredis
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib import colors

app = FastAPI(title="Aria Autonomous Research Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8001")
WRITER_URL       = os.getenv("WRITER_URL",       "http://writer:8004")
REDIS_URL        = os.getenv("REDIS_URL",        "redis://redis:6379")
SESSION_TTL      = 7 * 24 * 3600  # 7 days

# ── Sync Redis client (for persistence + publish) ──────────────────────────────
_redis: redis.Redis | None = None

def get_redis() -> redis.Redis | None:
    global _redis
    if _redis is None:
        try:
            _redis = redis.from_url(REDIS_URL, decode_responses=True)
            _redis.ping()
        except Exception as e:
            print(f"[Gateway] Redis unavailable: {e}")
            _redis = None
    return _redis


# ── Session persistence helpers ────────────────────────────────────────────────

def save_session(session: dict):
    sid = session["session_id"]
    cid = session.get("client_id", "default")
    r = get_redis()
    if r:
        r.set(f"session:{sid}", json.dumps(session), ex=SESSION_TTL)
        r.lpush(f"client:{cid}:sessions", sid)
        r.expire(f"client:{cid}:sessions", SESSION_TTL)
    # Always keep in-memory fallback
    _mem[sid] = session

def get_session(session_id: str) -> dict | None:
    r = get_redis()
    if r:
        raw = r.get(f"session:{session_id}")
        if raw:
            return json.loads(raw)
    return _mem.get(session_id)

def get_client_sessions(client_id: str) -> list[dict]:
    r = get_redis()
    sessions = []
    if r:
        sids = r.lrange(f"client:{client_id}:sessions", 0, 49)
        for sid in sids:
            data = get_session(sid)
            if data and data.get("topic"):
                sessions.append(data)
    else:
        sessions = [s for s in _mem.values()
                    if s.get("client_id") == client_id and s.get("topic")]
    return sessions

# In-memory fallback (used when Redis is down)
_mem: dict = {}


# ── Request/Response models ────────────────────────────────────────────────────

class ResearchRequest(BaseModel):
    topic: str
    client_id: str = "default"

class ChatRequest(BaseModel):
    question: str
    client_id: str = "default"


# ── Helpers ────────────────────────────────────────────────────────────────────

def clean_text(text: str) -> str:
    text = re.sub(r'\[([^\]]+)\]\((https?://[^\)]+)\)', r'\1 (\2)', text)
    text = text.replace("**", "").replace("*", "").replace("`", "").replace("#", "")
    text = re.sub(r'[^\x00-\x7F]+', ' ', text)
    text = ' '.join(w[:80] + '...' if len(w) > 80 else w for w in text.split())
    return text.strip()

def build_markdown(session: dict) -> str:
    return f"""# Research Report
**Topic:** {session['topic']}
**Date:** {session['timestamp']}
**Confidence Score:** {session['score']} / 1.0
**Feedback:** {session.get('feedback', 'N/A')}

---

{session['report']}

---

## Sources
{chr(10).join(f"- {s}" for s in session.get('sources', []))}
"""

def _run_research_sync(topic: str, stream_id: str) -> dict:
    """Blocking call to orchestrator — runs in a thread for SSE."""
    response = httpx.post(
        f"{ORCHESTRATOR_URL}/run",
        json={"topic": topic, "stream_id": stream_id},
        timeout=300
    )
    return response.json()


# ══════════════════════════════════════════════════════════════════════════════
# ENDPOINTS
# ══════════════════════════════════════════════════════════════════════════════

# ── 1. Sync research (existing, unchanged behaviour) ──────────────────────────

@app.post("/research")
def research(req: ResearchRequest):
    try:
        response = httpx.post(
            f"{ORCHESTRATOR_URL}/run",
            json={"topic": req.topic, "stream_id": ""},
            timeout=300
        )
        result = response.json()
        if not response.is_success or "detail" in result:
            raise HTTPException(
                status_code=response.status_code if not response.is_success else 500,
                detail=result.get("detail", "Orchestrator error")
            )
        session_id = str(uuid.uuid4())[:8]
        session = {
            "session_id": session_id,
            "client_id": req.client_id,
            "timestamp": datetime.utcnow().isoformat(),
            **result
        }
        save_session(session)
        result["session_id"] = session_id
        return result
    except HTTPException:
        raise
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Research timed out.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── 2. SSE streaming research (new) ──────────────────────────────────────────

@app.get("/research/stream")
async def research_stream(topic: str, client_id: str = "default"):
    stream_id = str(uuid.uuid4())[:8]

    # Subscribe to Redis pub/sub BEFORE starting research so no events are missed
    async_redis = aioredis.from_url(REDIS_URL, decode_responses=True)
    pubsub = async_redis.pubsub()
    await pubsub.subscribe(f"stream:{stream_id}")

    # Start blocking research in a background thread
    def run_and_publish():
        try:
            result = _run_research_sync(topic, stream_id)
            if "detail" in result:
                get_redis() and get_redis().publish(
                    f"stream:{stream_id}",
                    json.dumps({"type": "error", "detail": result["detail"]})
                )
                return
            session_id = str(uuid.uuid4())[:8]
            session = {
                "session_id": session_id,
                "client_id": client_id,
                "timestamp": datetime.utcnow().isoformat(),
                **result
            }
            save_session(session)
            result["session_id"] = session_id
            r = get_redis()
            if r:
                r.publish(f"stream:{stream_id}", json.dumps({"type": "complete", **result}))
        except Exception as e:
            r = get_redis()
            if r:
                r.publish(f"stream:{stream_id}", json.dumps({"type": "error", "detail": str(e)}))

    thread = threading.Thread(target=run_and_publish, daemon=True)
    thread.start()

    async def event_gen():
        try:
            yield f"data: {json.dumps({'type': 'start', 'stream_id': stream_id})}\n\n"
            async for message in pubsub.listen():
                if message["type"] == "message":
                    data = json.loads(message["data"])
                    yield f"data: {json.dumps(data)}\n\n"
                    if data.get("type") in ("complete", "error"):
                        break
        finally:
            await pubsub.unsubscribe(f"stream:{stream_id}")
            await async_redis.aclose()

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


# ── 3. History ────────────────────────────────────────────────────────────────

@app.get("/history")
def get_history(client_id: str = "default"):
    sessions = get_client_sessions(client_id)
    return [
        {"session_id": s["session_id"], "topic": s.get("topic", ""),
         "score": s.get("score", 0), "timestamp": s.get("timestamp", "")}
        for s in sessions
    ]

@app.get("/history/{session_id}")
def get_session_endpoint(session_id: str, client_id: str = "default"):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.get("client_id") != client_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return session


# ── 4. Follow-up chat (new) ───────────────────────────────────────────────────

@app.post("/chat/{session_id}")
def chat(session_id: str, req: ChatRequest):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.get("client_id") != req.client_id:
        raise HTTPException(status_code=403, detail="Access denied")
    try:
        response = httpx.post(
            f"{WRITER_URL}/chat",
            json={
                "topic": session["topic"],
                "report": session.get("report", ""),
                "question": req.question
            },
            timeout=60
        )
        return response.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── 5. Downloads ──────────────────────────────────────────────────────────────

@app.get("/download/{session_id}/markdown")
def download_markdown(session_id: str, client_id: str = "default"):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.get("client_id") != client_id:
        raise HTTPException(status_code=403, detail="Access denied")
    return Response(
        content=build_markdown(session),
        media_type="text/markdown",
        headers={"Content-Disposition": f"attachment; filename=research_{session_id}.md"}
    )

@app.get("/download/{session_id}/pdf")
def download_pdf(session_id: str, client_id: str = "default"):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.get("client_id") != client_id:
        raise HTTPException(status_code=403, detail="Access denied")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], textColor=colors.HexColor("#1a1a2e"))
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=colors.HexColor("#16213e"))
    body = styles["BodyText"]
    body.leading = 16
    story = []
    story.append(Paragraph("Research Report", h1))
    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph(f"<b>Topic:</b> {clean_text(session['topic'])}", body))
    story.append(Paragraph(f"<b>Date:</b> {session['timestamp']}", body))
    story.append(Paragraph(f"<b>Confidence Score:</b> {session['score']} / 1.0", body))
    story.append(Paragraph(f"<b>Feedback:</b> {clean_text(session.get('feedback', 'N/A'))}", body))
    story.append(Spacer(1, 0.5*cm))
    for line in session["report"].split("\n"):
        line = line.strip()
        if not line:
            story.append(Spacer(1, 0.2*cm))
        elif line.startswith("## "):
            story.append(Paragraph(clean_text(line[3:]), h2))
        elif line.startswith("# "):
            story.append(Paragraph(clean_text(line[2:]), h1))
        else:
            story.append(Paragraph(clean_text(line), body))
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph("Sources", h2))
    for src in session.get("sources", []):
        story.append(Paragraph(f"• {clean_text(src)}", body))
    doc.build(story)
    return Response(
        content=buf.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=research_{session_id}.pdf"}
    )


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"service": "Aria Autonomous Research Agent", "docs": "/docs"}

@app.get("/health")
def health():
    r = get_redis()
    return {"status": "ok", "service": "gateway", "redis": "connected" if r else "unavailable"}
