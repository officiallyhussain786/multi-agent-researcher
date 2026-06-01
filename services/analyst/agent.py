"""
Analyst Agent
-------------
Job: Take the researcher's raw findings and:
     1. Remove duplicate information
     2. Flag any claims that seem weak or unverified
     3. Organize facts by category/theme
     4. Return clean, structured facts ready for the writer
"""

import os
from langchain_groq import ChatGroq
from langchain.prompts import ChatPromptTemplate

llm = ChatGroq(
    model="meta-llama/llama-4-scout-17b-16e-instruct",
    groq_api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.1
)

analyze_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a fact-checking analyst.

Your job:
1. Read the research findings carefully
2. Remove any duplicate points
3. Flag claims that are vague or lack evidence with [UNVERIFIED]
4. Group related facts under clear headings
5. Keep only the most important and well-supported facts

Be critical. Quality over quantity."""),
    ("human", """Topic: {topic}

Research findings to analyze:
{findings}

Sources available:
{sources}

Return structured, verified facts grouped by theme:""")
])

analyze_chain = analyze_prompt | llm


def analyze(topic: str, findings: str, sources: list) -> dict:
    """
    Takes raw research findings, returns clean verified facts.
    """
    print(f"[Analyst] Analyzing findings for: {topic}")

    result = analyze_chain.invoke({
        "topic": topic,
        "findings": findings,
        "sources": "\n".join(sources)
    })

    return {
        "topic": topic,
        "verified_facts": result.content,
        "sources": sources
    }
