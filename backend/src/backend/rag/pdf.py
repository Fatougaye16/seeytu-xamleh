"""PDF text extraction, shared by paper search and document uploads. Works on bytes in memory."""

import threading

import pypdfium2 as pdfium

# pdfium is not thread-safe; extraction runs in worker threads, so serialize it.
_pdfium_lock = threading.Lock()


class UnreadablePdf(ValueError):
    """The bytes aren't a PDF pdfium can open (corrupt, password-protected, not a PDF)."""


def extract_pdf_pages(pdf_bytes: bytes) -> list[str]:
    """Return the text of every page, in order. A page with no text layer gives an empty string."""
    with _pdfium_lock:
        try:
            pdf = pdfium.PdfDocument(pdf_bytes)
        except pdfium.PdfiumError as exc:
            raise UnreadablePdf(str(exc)) from exc
        try:
            pages = []
            for page in pdf:
                textpage = page.get_textpage()
                pages.append(textpage.get_text_bounded())
                textpage.close()
                page.close()
        finally:
            pdf.close()
    return pages


def extract_pdf_text(pdf_bytes: bytes) -> str:
    """All the PDF's text, non-empty pages separated by blank lines."""
    return "\n\n".join(p.strip() for p in extract_pdf_pages(pdf_bytes) if p.strip())
