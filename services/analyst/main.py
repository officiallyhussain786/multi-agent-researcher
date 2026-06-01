from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from agent import analyze

app = FastAPI(title="Analyst Agent")


class AnalystRequest(BaseModel):
    topic: str
    findings: str
    sources: list[str]


@app.post("/analyze")
def run_analysis(req: AnalystRequest):
    try:
        result = analyze(req.topic, req.findings, req.sources)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
def health():
    return {"status": "ok", "service": "analyst"}
