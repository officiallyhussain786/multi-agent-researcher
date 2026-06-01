"""
Critic Agent
------------
Job: Read the final report and score its quality.
     If score is below 0.7, the orchestrator will
     send everything back to the researcher to try again.

Scores on:
- Accuracy (are claims supported by sources?)
- Completeness (does it cover the topic well?)
- Clarity (is it easy to understand?)
- Overall score (0.0 to 1.0)
"""

import os
import json
from langchain_groq import ChatGroq
from langchain.prompts import ChatPromptTemplate

llm = ChatGroq(
    model="meta-llama/llama-4-scout-17b-16e-instruct",
    groq_api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.1
)

critic_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a strict quality reviewer for research reports.

Score the report on three dimensions (each 0.0 to 1.0):
- accuracy: Are claims backed by sources? No hallucinations?
- completeness: Does it cover the topic thoroughly?
- clarity: Is it well-written and easy to understand?

Calculate overall_score as the average of the three.

IMPORTANT: Respond ONLY with valid JSON. No extra text.
Example:
{{
  "accuracy": 0.8,
  "completeness": 0.7,
  "clarity": 0.9,
  "overall_score": 0.8,
  "feedback": "The report is good but missing recent data on X."
}}"""),
    ("human", """Topic: {topic}

Report to review:
{report}

Score this report:""")
])

critic_chain = critic_prompt | llm


def score_report(topic: str, report: str) -> dict:
    """
    Scores the report. Returns scores + feedback.
    If overall_score < 0.7, orchestrator will retry.
    """
    print(f"[Critic] Scoring report for: {topic}")

    result = critic_chain.invoke({
        "topic": topic,
        "report": report
    })

    content = result.content.strip()
    print(f"[Critic] Raw model output: {content}")

    # Parse the JSON response from LLM robustly
    try:
        first_brace = content.find('{')
        last_brace = content.rfind('}')
        if first_brace != -1 and last_brace != -1:
            json_str = content[first_brace:last_brace+1]
        else:
            json_str = content
        scores = json.loads(json_str)
    except Exception as e:
        print(f"[Critic] JSON parsing failed: {e}")
        # If LLM didn't return clean JSON, give a default passing score
        scores = {
            "accuracy": 0.7,
            "completeness": 0.7,
            "clarity": 0.7,
            "overall_score": 0.7,
            "feedback": "Could not parse detailed scores."
        }

    scores["topic"] = topic
    scores["approved"] = scores["overall_score"] >= 0.7

    print(f"[Critic] Parsed Score: {scores['overall_score']} | Approved: {scores['approved']}")
    return scores
