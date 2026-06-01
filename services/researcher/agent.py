"""
Researcher Agent
----------------
Job: Take a topic, search the web + arxiv + wikipedia,
     return a list of raw findings with sources.
"""

import os
import httpx
from langchain_groq import ChatGroq
from langchain.prompts import ChatPromptTemplate
from tavily import TavilyClient

MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://mcp-server:8006")

llm = ChatGroq(
    model="meta-llama/llama-4-scout-17b-16e-instruct",
    groq_api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.1
)

tavily = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))


def search_web(topic: str) -> list:
    """Search the live web using Tavily with advanced search depth for top-ranked resources"""
    try:
        results = tavily.search(
            query=topic,
            search_depth="advanced",
            max_results=8
        )
        return [
            {"source": r["url"], "content": r["content"]}
            for r in results.get("results", [])
        ]
    except Exception as e:
        print(f"[Researcher] Tavily error: {e}")
        return []


def search_arxiv(topic: str) -> list:
    """Call MCP server for academic papers — non-fatal if it fails"""
    try:
        response = httpx.post(
            f"{MCP_SERVER_URL}/tools/arxiv",
            json={"query": topic, "max_results": 3},
            timeout=15  # short timeout — don't block on this
        )
        papers = response.json().get("papers", [])
        return [
            {"source": p["url"], "content": f"{p['title']}: {p['summary']}"}
            for p in papers
        ]
    except Exception as e:
        print(f"[Researcher] ArXiv skipped: {e}")
        return []  # skip arxiv if it's slow, web results are enough


def search_wikipedia(topic: str) -> dict:
    """Call MCP server for Wikipedia background — non-fatal if it fails"""
    try:
        response = httpx.post(
            f"{MCP_SERVER_URL}/tools/wikipedia",
            json={"topic": topic},
            timeout=15
        )
        return response.json()
    except Exception as e:
        print(f"[Researcher] Wikipedia skipped: {e}")
        return {}


summarize_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a professional research assistant.
Your goal is to extract clear, detailed, and highly credible facts and findings from raw search results.
Prioritize reputable resources (e.g. academic databases, official documentation, major news agencies, high-authority websites).
Be concise. Group findings by sub-topics and cite the source URLs next to each fact/finding."""),
    ("human", "Topic: {topic}\n\nRaw search results:\n{raw_results}\n\nExtract key findings with source citations:")
])

summarize_chain = summarize_prompt | llm


def research(topic: str) -> dict:
    print(f"[Researcher] Searching for: {topic}")

    web_results = search_web(topic)
    arxiv_results = search_arxiv(topic)
    wiki_result = search_wikipedia(topic)

    all_results = web_results + arxiv_results

    if not all_results:
        raise Exception("No search results returned. Check your TAVILY_API_KEY.")

    raw_text = "\n\n".join([
        f"Source: {r['source']}\n{r['content']}"
        for r in all_results
    ])

    if wiki_result.get("summary"):
        raw_text = f"Wikipedia Background:\n{wiki_result['summary']}\n\n" + raw_text

    summary = summarize_chain.invoke({
        "topic": topic,
        "raw_results": raw_text[:8000]
    })

    return {
        "topic": topic,
        "findings": summary.content,
        "sources": [r["source"] for r in all_results],
        "raw_result_count": len(all_results)
    }
