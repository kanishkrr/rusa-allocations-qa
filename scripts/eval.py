"""Run a short set of Allocations questions and check the answers."""

import json
import time
import urllib.error
import urllib.request

API_URL = "http://127.0.0.1:8001/ask"
UNSURE = "I'm unsure, feel free to email rusa.allocations@gmail.com."

# Each case checks either required phrases or the unsure reply.
CASES = [
    {
        "question": "What is SABO?",
        "must_include": ["Student Activities Business Office", "rcsfao.rutgers.edu"],
    },
    {
        "question": "Can leftover money be used for another event?",
        "must_include_any": [["not allowed", "cannot"]],
    },
    {
        "question": "If we have money left over, will that hurt us in the future?",
        "must_include": ["never"],
    },
    {
        "question": "When is the Spring 2027 budget due?",
        "must_include": ["October 21st, 2026"],
    },
    {
        "question": "Can we be funded for a retreat?",
        "must_include": ["educational"],
    },
    {
        "question": "What are some common non-fundable items?",
        "must_include_any": [["gifts", "prizes"]],
    },
    {
        "question": "How do appeals meetings work?",
        "must_include": ["Thursday"],
    },
    {
        "question": "Who is the Allocations Board Chair?",
        "must_include": ["Smriti Pisharodi"],
    },
    {
        "question": "Who is the Allocations Board Vice-Chair?",
        "must_include": ["Basith Mohammed"],
    },
    {
        "question": "What forms do we need for Spring 2027 funding?",
        "must_include": ["Treasurer & Officer Acknowledgment Form"],
    },
    {
        "question": "Can we request funding for Rutgers Day from the Allocations Board?",
        "must_include": ["separate"],
    },
    {
        "question": "Can we use Organizational Maintenance for the Involvement Fair?",
        "must_include": ["Organizational Maintenance"],
    },
    {
        "question": "How long do we get to speak at an appeals meeting?",
        "must_include": ["2 minutes"],
    },
    {
        "question": "Does filling out the appeals form guarantee a meeting?",
        "must_include": ["guarantee"],
    },
    {
        "question": "When is the next football game?",
        "unsure": True,
    },
    {
        "question": "What is the weather today?",
        "unsure": True,
    },
    {
        "question": "Who won the Super Bowl?",
        "unsure": True,
    },
]


def ask(question: str) -> dict:
    request = urllib.request.Request(
        API_URL,
        data=json.dumps({"question": question}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        return {"answer": f"HTTP {exc.code}: {detail}", "sources": []}


def check(case: dict, result: dict) -> list[str]:
    # Off-topic questions must refuse. Club questions must keep the key facts and cite sources.
    answer = result.get("answer", "")
    sources = result.get("sources") or []
    errors = []
    if case.get("unsure"):
        if answer != UNSURE:
            errors.append("expected unsure reply")
        if sources:
            errors.append("unsure reply should have no sources")
        return errors
    if answer == UNSURE:
        errors.append("got unsure reply")
    for phrase in case.get("must_include", []):
        if phrase.lower() not in answer.lower():
            errors.append(f"missing: {phrase}")
    for phrases in case.get("must_include_any", []):
        if not any(phrase.lower() in answer.lower() for phrase in phrases):
            errors.append(f"missing one of: {', '.join(phrases)}")
    if not sources:
        errors.append("missing sources")
    return errors


def main() -> None:
    passed = 0
    for case in CASES:
        result = ask(case["question"])
        errors = check(case, result)
        status = "PASS" if not errors else "FAIL"
        if not errors:
            passed += 1
        print(f"{status}  {case['question']}")
        print(f"  {result.get('answer', '')}")
        if result.get("sources"):
            print(f"  Sources: {' · '.join(result['sources'])}")
        for error in errors:
            print(f"  {error}")
        print()
        time.sleep(2)
    print(f"{passed}/{len(CASES)} passed")


if __name__ == "__main__":
    main()
