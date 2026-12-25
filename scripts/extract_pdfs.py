"""Extract text from the source PDFs into sources/extracted/."""

from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = ROOT / "sources" / "raw"
OUT_DIR = ROOT / "sources" / "extracted"

OUTPUT_NAMES = {
    "FundingGuidelines (1).pdf": "funding-guidelines.txt",
    "Updated Fall 2026 Treasurer Training Presentation .pdf": "treasurer-training-fall-2026.txt",
    "Updated Fall 2026 Budget Help Night Presentation.pdf": "budget-help-night-fall-2026.txt",
    "Fall 2026 Transparency Report.pdf": "transparency-report-fall-2026.txt",
    "Special Events Funding Authorization Act of 2025.pdf": "special-events-authorization-act-2025.txt",
    "RUSA_Special_Events_Report.pdf": "special-events-report.txt",
    "RUSA Constitution  as of Oct 2020.pdf": "rusa-constitution-oct-2020.txt",
}


def extract_pdf(path: Path) -> str:
    pages = []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            pages.append(f"--- page {i} ---\n{text}")
    return "\n\n".join(pages).strip() + "\n"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for pdf_name, out_name in OUTPUT_NAMES.items():
        pdf_path = PDF_DIR / pdf_name
        if not pdf_path.exists():
            raise FileNotFoundError(pdf_path)
        text = extract_pdf(pdf_path)
        (OUT_DIR / out_name).write_text(text, encoding="utf-8")
        print(f"{pdf_name} -> {out_name} ({len(text)} chars)")


if __name__ == "__main__":
    main()
