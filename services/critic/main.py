from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from agent import score_report

app = FastAPI(title="Critic Agent")


class CriticRequest(BaseModel):
    topic: str
    report: str


@app.post("/critique")
def run_critique(req: CriticRequest):
    try:
        result = score_report(req.topic, req.report)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
def health():
    return {"status": "ok", "service": "critic"}
