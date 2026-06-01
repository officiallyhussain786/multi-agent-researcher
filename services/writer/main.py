from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from agent import write_report, chat_on_report

app = FastAPI(title="Writer Agent")


class WriterRequest(BaseModel):
    topic: str
    verified_facts: str
    sources: list[str]


class ChatRequest(BaseModel):
    topic: str
    report: str
    question: str


@app.post("/write")
def run_writer(req: WriterRequest):
    try:
        result = write_report(req.topic, req.verified_facts, req.sources)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chat")
def run_chat(req: ChatRequest):
    try:
        answer = chat_on_report(req.topic, req.report, req.question)
        return {"answer": answer}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
def health():
    return {"status": "ok", "service": "writer"}
