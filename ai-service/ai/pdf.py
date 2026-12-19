"""PDF text extraction with PyMuPDF, keeping original page numbers (1-based)."""

from dataclasses import dataclass

import pymupdf

from .errors import AIError


@dataclass(frozen=True)
class Page:
    number: int   # 1-based, as printed by PDF viewers
    text: str


@dataclass(frozen=True)
class PdfText:
    page_count: int
    pages: list[Page]   # only the pages that were read

    @property
    def pages_read(self) -> int:
        return len(self.pages)


def extract_pages(data: bytes, max_pages: int | None = None) -> PdfText:
    """Read the text of each page. Raises AIError INVALID_FILE (not a PDF, damaged,
    password-protected) or NO_TEXT_IN_PDF (no selectable text, e.g. a scan)."""
    if not data.startswith(b"%PDF"):
        raise AIError(400, "INVALID_FILE", "This file is not a PDF.")
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        raise AIError(400, "INVALID_FILE", "This PDF could not be opened. It may be damaged.")

    with doc:
        if doc.needs_pass:
            raise AIError(400, "INVALID_FILE", "This PDF is password-protected.")
        count = doc.page_count
        limit = count if max_pages is None else min(count, max_pages)
        try:
            pages = [Page(i + 1, _clean(doc[i].get_text("text"))) for i in range(limit)]
        except Exception:
            raise AIError(400, "INVALID_FILE", "This PDF could not be read. It may be damaged.")

    with_text = sum(1 for p in pages if p.text)
    if with_text == 0:
        raise AIError(422, "NO_TEXT_IN_PDF",
                      "No text could be read from this PDF. It may be a scanned image. "
                      "Please upload a PDF with selectable text.",
                      [f"pages with text: 0 of {limit}"])
    return PdfText(page_count=count, pages=pages)


def _clean(text: str) -> str:
    lines = (line.strip() for line in text.replace("\x00", "").splitlines())
    return "\n".join(line for line in lines if line)
