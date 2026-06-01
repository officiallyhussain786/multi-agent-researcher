from typing import TypedDict, Optional


class ResearchState(TypedDict, total=False):
    # total=False means all keys are optional
    stream_id: str       # SSE channel identifier (empty string = no streaming)
    topic: str
    findings: str
    sources: list[str]
    verified_facts: str
    report: str
    score: float
    feedback: str
    approved: bool
    retry_count: int
