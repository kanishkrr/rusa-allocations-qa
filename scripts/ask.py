"""Answer a question using only retrieved Allocations sources."""

import json
import os
import re
import urllib.request
from pathlib import Path
from urllib.error import URLError

from index import search

ROOT = Path(__file__).resolve().parents[1]
MIN_SCORE = 0.35
UNSURE = "I'm unsure, feel free to email rusa.allocations@gmail.com."
# Dates, links, emails, times, and form names must be copied from the sources.
FACT_RE = re.compile(
    r"https?://[^\s)>\"]+"
    r"|[\w.+-]+@[\w.-]+\.\w+"
    r"|\b(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}\b"
    r"|\b\d{1,2}/\d{1,2}/\d{2,4}\b"
    r"|\b\d{1,2}:\d{2}\s*(?:AM|PM)\b"
    r"|\b(?:Spring|Fall)\s+\d{4}\s+[\w&'’ -]+Forms?\b"
    r"|\bTreasurer\s*(?:&|and)\s*Officer Acknowledg(?:e)?ment Form\b",
    re.I,
)
SOURCE_TITLES = {
    "01-allocations-home": "Allocations Home",
    "02-funding": "Funding",
    "03-appeals": "Appeals",
    "04-help-nights": "Help Nights",
    "05-resources": "Resources",
    "06-faqs": "Frequently Asked Questions",
    "funding-guidelines": "Funding Guidelines",
    "treasurer-training-fall-2026": "Fall 2026 Treasurer Training",
    "budget-help-night-fall-2026": "Fall 2026 Budget Help Night",
    "transparency-report-fall-2026": "Fall 2026 Transparency Report",
    "special-events-authorization-act-2025": "Special Events Funding Authorization Act of 2025",
    "rusa-constitution-oct-2020": "RUSA Constitution",
}
STOPWORDS = {
    "a", "an", "the", "is", "are", "do", "does", "i", "my", "for", "to", "of",
    "and", "or", "in", "on", "can", "be", "how", "what", "when", "why", "we",
    "our", "you", "me", "if", "it", "this", "that", "with", "from",
}

SYSTEM_PROMPT = """You answer questions from club officers about RUSA Allocations.
Use only the sources provided with the question.
If the sources do not answer the question, say: I'm unsure, feel free to email rusa.allocations@gmail.com.

Write a direct answer in 1 to 5 sentences.
Start with the answer itself. Then add the useful details from the sources.
Say each fact once. Copy dates, times, links, form names, and acronyms exactly as the sources write them. Do not shorten, reformat, or rename them.
If two sources disagree, say so. Prefer the Allocations website and Funding Guidelines over training slides.
Write only the answer. Do not add notes, lists, or a Sources line.
"""


def load_env() -> None:
    # FastAPI does not load .env by itself, so read the local file here.
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


load_env()


def keywords(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {word for word in words if word not in STOPWORDS and len(word) > 2}


def filter_hits(question: str, hits: list[tuple[float, dict]]) -> list[tuple[float, dict]]:
    # Drop weak matches, then prefer website pages and Funding Guidelines when they score well.
    query_words = keywords(question)
    kept = [
        hit for i, hit in enumerate(hits)
        if i == 0 or (hit[0] >= MIN_SCORE and query_words & keywords(hit[1]["label"] + " " + hit[1]["text"]))
    ] or hits[:1]
    primary = [
        hit for hit in kept
        if hit[1]["source"][:2].isdigit() or hit[1]["source"] == "funding-guidelines"
    ]
    if primary and primary[0][0] >= 0.55:
        return primary
    return kept


def ask_model(question: str, hits: list[tuple[float, dict]]) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Add it to the .env file.")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    sources = "\n\n".join(
        f"[{i}] {chunk['source']} / {chunk['label']}\n{chunk['text']}"
        for i, (_score, chunk) in enumerate(hits, start=1)
    )
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps({
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": f"Question: {question}\n\nSources:\n{sources}"}]}],
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return payload["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("Gemini did not respond. Check the API key and try again.") from exc


def answer_facts(answer: str) -> list[str]:
    return [fact.rstrip(".,;:)").lower() for fact in FACT_RE.findall(answer)]


def facts_copied(answer: str, hits: list[tuple[float, dict]]) -> bool:
    source_text = "\n".join(chunk["text"] for _score, chunk in hits).lower().replace("&", "and")
    return all(fact.replace("&", "and") in source_text for fact in answer_facts(answer))


def cited_sources(answer: str, hits: list[tuple[float, dict]]) -> list[str]:
    top = hits[0][0]
    facts = answer_facts(answer)
    titles = []
    for score, chunk in hits:
        close = score >= top - 0.1
        chunk_text = chunk["text"].lower().replace("&", "and")
        supports = bool(facts) and any(fact.replace("&", "and") in chunk_text for fact in facts)
        title = SOURCE_TITLES.get(chunk["source"], chunk["source"])
        if (close or supports) and title not in titles:
            titles.append(title)
    return titles or [SOURCE_TITLES.get(hits[0][1]["source"], hits[0][1]["source"])]


def answer_question(question: str) -> dict:
    # Search first. If nothing is close enough, skip Gemini and say unsure.
    hits = filter_hits(question, search(question, k=10))
    if not hits or hits[0][0] < MIN_SCORE:
        return {"answer": UNSURE, "sources": []}
    answer = ask_model(question, hits)
    if answer != UNSURE and not facts_copied(answer, hits):
        answer = ask_model(question, hits)
    if answer == UNSURE or not facts_copied(answer, hits):
        return {"answer": UNSURE, "sources": []}
    return {"answer": answer, "sources": cited_sources(answer, hits)}
