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
STOPWORDS = {
    "a", "an", "the", "is", "are", "do", "does", "i", "my", "for", "to", "of",
    "and", "or", "in", "on", "can", "be", "how", "what", "when", "why", "we",
    "our", "you", "me", "if", "it", "this", "that", "with", "from",
}

SYSTEM_PROMPT = """You answer questions from club officers about RUSA Allocations.
Use only the sources provided with the question.
If the sources do not answer the question, say you do not know and tell the user to email rusa.allocations@gmail.com.

Write a direct answer in 1 to 5 sentences.
Start with the answer itself. Then add the useful details from the sources.
Say each fact once. Copy dates, times, links, names, and acronyms exactly as the sources write them.
If two sources disagree, say so. Prefer the Allocations website and Funding Guidelines over training slides.
Write only the answer. Do not add notes, lists, or a Sources line.
"""


def load_env() -> None:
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
    query_words = keywords(question)
    kept = [
        hit for i, hit in enumerate(hits)
        if i == 0 or (hit[0] >= 0.42 and query_words & keywords(hit[1]["label"] + " " + hit[1]["text"]))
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


def answer_question(question: str) -> dict:
    hits = filter_hits(question, search(question, k=5))
    sources = [{"source": chunk["source"], "label": chunk["label"]} for _score, chunk in hits]
    if not hits or hits[0][0] < MIN_SCORE:
        return {
            "answer": "I do not know. The sources do not cover that. Email rusa.allocations@gmail.com.",
            "sources": [],
        }
    return {"answer": ask_model(question, hits), "sources": sources}
