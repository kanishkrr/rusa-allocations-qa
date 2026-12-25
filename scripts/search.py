"""Search the chunk index with a question."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from index import search

DEMO_QUERIES = [
    "Can leftover money be used for another event?",
    "How do I sign up for an appeals meeting?",
    "What is SABO?",
]


def print_results(query: str) -> None:
    print(f"\nQ: {query}")
    for rank, (score, chunk) in enumerate(search(query), start=1):
        preview = chunk["text"].replace("\n", " ")[:180]
        print(f"{rank}. {score:.3f}  {chunk['source']} / {chunk['label']}")
        print(f"   {preview}")


def main() -> None:
    queries = sys.argv[1:] or DEMO_QUERIES
    for query in queries:
        print_results(query)


if __name__ == "__main__":
    main()
