"""
Writer Agent
------------
Job: Take the analyst's verified facts and write
     a clean, well-structured research report.

Output format:
- Executive Summary (3-4 sentences)
- Key Findings (bullet points)
- Detailed Analysis (paragraphs by theme)
- Conclusion
- Sources
"""

import os
from langchain_groq import ChatGroq
from langchain.prompts import ChatPromptTemplate

llm = ChatGroq(
    model="meta-llama/llama-4-scout-17b-16e-instruct",
    groq_api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.1
)

write_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a professional research report writer.

Write clear, structured reports that are easy to read.
Use markdown formatting.
Always cite sources inline like [Source](url).
Be informative but concise."""),
    ("human", """Write a research report on: {topic}

Verified facts to include:
{verified_facts}

Sources:
{sources}

Write the full report in this structure:
## Executive Summary
## Key Findings  
## Detailed Analysis
## Conclusion
## Sources""")
])

write_chain = write_prompt | llm


def write_report(topic: str, verified_facts: str, sources: list) -> dict:
    """
    Takes verified facts, returns a formatted research report.
    """
    print(f"[Writer] Writing report for: {topic}")

    result = write_chain.invoke({
        "topic": topic,
        "verified_facts": verified_facts,
        "sources": "\n".join(sources)
    })

    return {
        "topic": topic,
        "report": result.content,
        "sources": sources
    }


# ── Follow-up chat ──────────────────────────────────────────────────────────────

chat_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a helpful research assistant.
The user has read a research report and wants to ask a follow-up question.
Answer based on the report content. Be concise and accurate.
If the answer is not in the report, say so clearly."""),
    ("human", """Research topic: {topic}

Report:
{report}

Follow-up question: {question}

Answer:""")
])

chat_chain = chat_prompt | llm


def chat_on_report(topic: str, report: str, question: str) -> str:
    print(f"[Writer] Chat on report: {question[:60]}")
    result = chat_chain.invoke({
        "topic": topic,
        "report": report[:4000],  # keep within token budget
        "question": question
    })
    return result.content
