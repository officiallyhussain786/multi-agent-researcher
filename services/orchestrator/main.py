from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from workflow import run_research

app = FastAPI(title="Orchestrator")


class OrchestratorRequest(BaseModel):
    topic: str
    stream_id: str = ""   # empty = no SSE streaming


@app.post("/run")
def run(req: OrchestratorRequest):
    try:
        result = run_research(req.topic, stream_id=req.stream_id)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
def health():
    return {"status": "ok", "service": "orchestrator"}
