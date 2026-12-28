"""Run a short set of Allocations questions and check the answers."""

import json
import urllib.request

API_URL = "http://127.0.0.1:8001/ask"
UNSURE = "I'm unsure, feel free to email rusa.allocations@gmail.com."

CASES = [
    {
        "question": "What is SABO?",
        "must_include": ["Student Activities Business Office", "rcsfao.rutgers.edu"],
    },
    {
        "question": "Can leftover money be used for another event?",
        "must_include": ["not allowed"],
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
        "must_include": ["gifts"],
    },
    {
        "question": "How do appeals meetings work?",
        "must_include": ["Thursday"],
    },
    {
        "question": "When is the next football game?",
        "unsure": True,
    },
    {
        "question": "What is the weather today?",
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
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.loads(response.read().decode("utf-8"))


def check(case: dict, result: dict) -> list[str]:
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
    print(f"{passed}/{len(CASES)} passed")


if __name__ == "__main__":
    main()
