"""Extract PDFs, chunk the sources, and build the search index."""

import json
import re
import sys
from pathlib import Path

import pdfplumber

sys.path.insert(0, str(Path(__file__).resolve().parent))

from index import build_index

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "sources" / "raw"
EXTRACTED_DIR = ROOT / "sources" / "extracted"
WEBSITE_DIR = RAW_DIR / "website"
CHUNKS_PATH = ROOT / "sources" / "chunks.jsonl"

# Special Events Report is omitted because it contains club contact emails.
PDFS = {
    "FundingGuidelines (1).pdf": "funding-guidelines.txt",
    "Updated Fall 2026 Treasurer Training Presentation .pdf": "treasurer-training-fall-2026.txt",
    "Updated Fall 2026 Budget Help Night Presentation.pdf": "budget-help-night-fall-2026.txt",
    "Fall 2026 Transparency Report.pdf": "transparency-report-fall-2026.txt",
    "Special Events Funding Authorization Act of 2025.pdf": "special-events-authorization-act-2025.txt",
    "RUSA Constitution  as of Oct 2020.pdf": "rusa-constitution-oct-2020.txt",
}


def extract_pdfs() -> None:
    EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)
    for pdf_name, out_name in PDFS.items():
        pages = []
        with pdfplumber.open(RAW_DIR / pdf_name) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                text = (page.extract_text() or "").strip()
                pages.append(f"--- page {i} ---\n{text}")
        (EXTRACTED_DIR / out_name).write_text("\n\n".join(pages).strip() + "\n", encoding="utf-8")


def add_chunk(chunks: list[dict], source: str, label: str, text: str) -> None:
    cleaned = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(cleaned) < 40:
        return
    chunks.append({"source": source, "label": label, "text": cleaned})


def chunk_sources() -> None:
    chunks: list[dict] = []
    for path in sorted(EXTRACTED_DIR.glob("*.txt")):
        parts = re.split(r"--- page (\d+) ---\n?", path.read_text(encoding="utf-8"))
        for i in range(1, len(parts), 2):
            page_text = parts[i + 1]
            # Keep only constitution pages that mention allocations.
            if path.stem == "rusa-constitution-oct-2020" and "allocation" not in page_text.lower():
                continue
            add_chunk(chunks, path.stem, f"page {parts[i]}", page_text)
    for path in sorted(WEBSITE_DIR.glob("*.md")):
        for section in re.split(r"\n(?=## )", path.read_text(encoding="utf-8")):
            label = section.strip().splitlines()[0].lstrip("# ").strip() if section.strip() else "intro"
            add_chunk(chunks, path.stem, label or "intro", section)
    CHUNKS_PATH.write_text(
        "".join(json.dumps(chunk, ensure_ascii=False) + "\n" for chunk in chunks),
        encoding="utf-8",
    )
    print(f"wrote {len(chunks)} chunks")


def main() -> None:
    extract_pdfs()
    chunk_sources()
    build_index()


if __name__ == "__main__":
    main()
