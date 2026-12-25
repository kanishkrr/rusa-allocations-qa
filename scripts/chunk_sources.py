"""Split source text into small labeled chunks for retrieval."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRACTED_DIR = ROOT / "sources" / "extracted"
WEBSITE_DIR = ROOT / "sources" / "raw" / "website"
OUT_PATH = ROOT / "sources" / "chunks.jsonl"

MIN_CHARS = 40
SKIP_PDFS = {"special-events-report.txt"}  # club packets with contact emails


def add_chunk(chunks: list[dict], source: str, label: str, text: str) -> None:
    cleaned = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(cleaned) < MIN_CHARS:
        return
    chunks.append(
        {
            "id": f"{source}:{label}:{len(chunks) + 1}",
            "source": source,
            "label": label,
            "text": cleaned,
        }
    )


def chunk_pdf(path: Path, chunks: list[dict]) -> None:
    source = path.stem
    raw = path.read_text(encoding="utf-8")
    parts = re.split(r"--- page (\d+) ---\n?", raw)
    # split() yields ['', page_num, page_text, page_num, page_text, ...]
    for i in range(1, len(parts), 2):
        page_num = parts[i]
        page_text = parts[i + 1]
        if source == "rusa-constitution-oct-2020" and "allocation" not in page_text.lower():
            continue
        add_chunk(chunks, source, f"page {page_num}", page_text)


def chunk_website(path: Path, chunks: list[dict]) -> None:
    source = path.stem
    text = path.read_text(encoding="utf-8")
    sections = re.split(r"\n(?=## )", text)
    for section in sections:
        first_line = section.strip().splitlines()[0] if section.strip() else "intro"
        label = first_line.lstrip("# ").strip() or "intro"
        add_chunk(chunks, source, label, section)


def main() -> None:
    chunks: list[dict] = []
    for path in sorted(EXTRACTED_DIR.glob("*.txt")):
        if path.name in SKIP_PDFS:
            print(f"skip {path.name}")
            continue
        chunk_pdf(path, chunks)
    for path in sorted(WEBSITE_DIR.glob("*.md")):
        chunk_website(path, chunks)

    OUT_PATH.write_text(
        "".join(json.dumps(chunk, ensure_ascii=False) + "\n" for chunk in chunks),
        encoding="utf-8",
    )
    print(f"wrote {len(chunks)} chunks -> {OUT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
