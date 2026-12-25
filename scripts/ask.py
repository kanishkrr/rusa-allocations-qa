"""Answer a question using only retrieved Allocations sources."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parent))

from index import search

ROOT = Path(__file__).resolve().parents[1]


def load_env() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


load_env()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)
TIMEOUT_SECONDS = 90
MIN_SCORE = 0.35
STOPWORDS = {
    "a", "an", "the", "is", "are", "do", "does", "i", "my", "for", "to", "of",
    "and", "or", "in", "on", "can", "be", "how", "what", "when", "why", "we",
    "our", "you", "me", "if", "it", "this", "that", "with", "from",
}

DEMO_QUERIES = [
    "Can leftover money be used for another event?",
    "What is SABO?",
    "When is the next football game?",
]

SYSTEM_PROMPT = """You answer questions from club officers about RUSA Allocations.
Use only the sources provided with the question.
If the sources do not answer the question, say you do not know and tell the user to email rusa.allocations@gmail.com.

Write a direct answer in 1 to 5 sentences.
Start with the answer itself. Then add the useful details from the sources: rules, deadlines, links, who to contact, or what the club should do next.
Use a source only if it directly answers this question. Ignore unrelated sources completely.
Say each fact once. Do not repeat the same fact in different words.
Copy dates, times, links, names, and acronyms exactly as the sources write them.
If the sources contain more than one relevant link, include each link and say what it is.
Do not invent extra steps, missing links, or facts that are not in the sources.
If two sources disagree on a date, time, or rule, say that they disagree and quote both.
If the Allocations website and a training slide disagree, use the website and mention the slide difference.

Write only the answer in sentences. Do not add notes, labels, bullet lists, numbered lists, or a Sources line. The program will print the sources.
"""


def keywords(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {word for word in words if word not in STOPWORDS and len(word) > 2}


def filter_hits(question: str, hits: list[tuple[float, dict]]) -> list[tuple[float, dict]]:
    query_words = keywords(question)
    kept = []
    for i, (score, chunk) in enumerate(hits):
        chunk_words = keywords(chunk["label"] + " " + chunk["text"])
        if i == 0 or (score >= 0.42 and query_words & chunk_words):
            kept.append((score, chunk))
    kept = kept or hits[:1]
    primary = [
        hit for hit in kept
        if hit[1]["source"][:2].isdigit() or hit[1]["source"] == "funding-guidelines"
    ]
    if primary and primary[0][0] >= 0.55:
        return primary
    return kept


def format_sources(hits: list[tuple[float, dict]]) -> str:
    blocks = []
    for i, (_score, chunk) in enumerate(hits, start=1):
        blocks.append(
            f"[{i}] {chunk['source']} / {chunk['label']}\n{chunk['text']}"
        )
    return "\n\n".join(blocks)


def ask_model(question: str, hits: list[tuple[float, dict]]) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is missing. Add it to the .env file.")
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            f"Question: {question}\n\n"
                            f"Sources:\n{format_sources(hits)}"
                        )
                    }
                ],
            }
        ],
        "generationConfig": {"temperature": 0},
    }
    request = urllib.request.Request(
        GEMINI_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError("Gemini did not respond. Check the API key and try again.") from exc
    try:
        answer = payload["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("Gemini returned an unexpected response.") from exc
    answer = re.sub(r"(?im)^useful details:\s*", "", answer)
    answer = re.sub(r"\s*\(Source \[?\d+\]?\)", "", answer)
    return answer.strip()


def answer_question(question: str) -> dict:
    hits = filter_hits(question, search(question, k=5))
    sources = [
        {"source": chunk["source"], "label": chunk["label"], "score": round(score, 3)}
        for score, chunk in hits
    ]
    if not hits or hits[0][0] < MIN_SCORE:
        return {
            "answer": (
                "I do not know. The sources do not cover that. "
                "Email rusa.allocations@gmail.com."
            ),
            "sources": sources,
        }
    return {"answer": ask_model(question, hits), "sources": sources}


def ask(question: str) -> None:
    result = answer_question(question)
    print(f"\nQ: {question}")
    print("Answer:")
    print(result["answer"])
    print("Sources:")
    for item in result["sources"]:
        print(f"  {item['score']:.3f}  {item['source']} / {item['label']}")


def main() -> None:
    queries = sys.argv[1:] or DEMO_QUERIES
    for query in queries:
        ask(query)


if __name__ == "__main__":
    main()
