from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from agent import research

app = FastAPI(title="Researcher Agent")


class ResearchRequest(BaseModel):
    topic: str


@app.post("/research")
def run_research(req: ResearchRequest):
    try:
        result = research(req.topic)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
def health():
    return {"status": "ok", "service": "researcher"}
