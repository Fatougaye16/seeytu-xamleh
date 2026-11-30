"""
Paper search providers (OpenAlex, arXiv, ...) behind one generic interface.

A provider only knows how to *search* its API and turn the response into a normalized
document. Everything else is shared: the HTTP client, polite rate limiting and retries,
PDF download and text extraction (in memory only), and the fallback to the abstract.

Normalized document (what every provider's search returns):
    id, title, summary, published, authors (list[str]), doi, pdf_url, landing_page_url, source
search_with_content() adds:
    content (str | None), content_type ("full_text" | "abstract" | None), error (str | None)

To add a provider: write `async def _x_search(provider, client, query, max_results, **opts)`
returning normalized documents, then register it in PROVIDERS.
"""

import asyncio
import logging
import os
import re
import threading
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

import httpx
import pypdfium2 as pdfium

logger = logging.getLogger(__name__)

USER_AGENT = "seeytu-xamleh-rag/0.1"
_MAX_RETRIES = 4


# --------------------------------------------------------------------------------------
# Shared plumbing
# --------------------------------------------------------------------------------------

class Throttle:
    """Serializes requests to one host and keeps at least `min_interval` seconds between them."""

    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self._lock = asyncio.Lock()
        self._last = 0.0

    async def __aenter__(self):
        await self._lock.acquire()
        loop = asyncio.get_running_loop()
        wait = self._last + self.min_interval - loop.time()
        if wait > 0:
            await asyncio.sleep(wait)

    async def __aexit__(self, *exc):
        self._last = asyncio.get_running_loop().time()
        self._lock.release()


SearchFn = Callable[..., Awaitable[list[dict]]]


@dataclass
class Provider:
    name: str
    search: SearchFn
    throttle: Throttle | None = None
    pdf_concurrency: int = 4
    _pdf_slots: asyncio.Semaphore = field(init=False, repr=False)

    def __post_init__(self):
        self._pdf_slots = asyncio.Semaphore(self.pdf_concurrency)


async def _get(client: httpx.AsyncClient, url: str, *, throttle: Throttle | None = None, **kwargs) -> httpx.Response:
    """GET with optional throttling; retries 429/503 honoring Retry-After, else exponential backoff."""
    for attempt in range(_MAX_RETRIES):
        if throttle:
            async with throttle:
                response = await client.get(url, **kwargs)
        else:
            response = await client.get(url, **kwargs)

        if response.status_code not in (429, 503) or attempt == _MAX_RETRIES - 1:
            response.raise_for_status()
            return response

        retry_after = response.headers.get("Retry-After", "")
        delay = float(retry_after) if retry_after.isdigit() else 2.0 * 2**attempt
        logger.warning("%s returned %s, retrying in %.0fs", url, response.status_code, delay)
        await asyncio.sleep(delay)
    raise AssertionError("unreachable")


def _new_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(60.0, connect=10.0),
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    )


_pdfium_lock = threading.Lock()


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    with _pdfium_lock:
        pdf = pdfium.PdfDocument(pdf_bytes)
        try:
            pages = []
            for page in pdf:
                textpage = page.get_textpage()
                pages.append(textpage.get_text_bounded())
                textpage.close()
                page.close()
        finally:
            pdf.close()
    return "\n\n".join(p.strip() for p in pages if p.strip())


async def fetch_full_text(provider: "Provider", client: httpx.AsyncClient, pdf_url: str) -> str:
    """Download a PDF into memory and return its raw extracted text (nothing touches disk)."""
    async with provider._pdf_slots:
        response = await _get(client, pdf_url, throttle=provider.throttle)
    if not response.content.startswith(b"%PDF"):
        raise ValueError(f"not a PDF (content-type: {response.headers.get('content-type')})")
    return await asyncio.to_thread(_extract_pdf_text, response.content)


async def _with_content(provider: "Provider", client: httpx.AsyncClient, doc: dict) -> dict:
    """Attach the paper's full text, falling back to its abstract so the RAG always has something."""
    error = "no pdf link"
    if doc.get("pdf_url"):
        try:
            text = await fetch_full_text(provider, client, doc["pdf_url"])
            if text.strip():
                return {**doc, "content": text, "content_type": "full_text", "error": None}
            error = "pdf had no extractable text"
        except Exception as exc: 
            error = f"{type(exc).__name__}: {exc}"
    summary = doc.get("summary") or None
    return {**doc, "content": summary, "content_type": "abstract" if summary else None, "error": error}


# --------------------------------------------------------------------------------------
# Providers: search + parse only
# --------------------------------------------------------------------------------------

# --- OpenAlex ------------------------------------------------------------------------
OPENALEX_API_URL = os.getenv("OPENALEX_API_URL")
# Optional: an API key raises your quota; an email puts you in OpenAlex's "polite pool".
OPENALEX_API_KEY = os.getenv("OPENALEX_API_KEY")
OPENALEX_EMAIL = os.getenv("OPENALEX_EMAIL")
_OPENALEX_FIELDS = ",".join([
    "id", "doi", "display_name", "publication_date", "authorships",
    "abstract_inverted_index", "best_oa_location", "open_access",
])


def _reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    """OpenAlex stores abstracts as {word: [positions]}; rebuild the plain text."""
    if not inverted_index:
        return ""
    positions = [(pos, word) for word, idxs in inverted_index.items() for pos in idxs]
    return " ".join(word for _, word in sorted(positions))


def _parse_openalex_work(work: dict) -> dict:
    best_oa = work.get("best_oa_location") or {}
    return {
        "id": work.get("id"),
        "title": work.get("display_name") or "",
        "summary": _reconstruct_abstract(work.get("abstract_inverted_index")),
        "published": work.get("publication_date"),
        "authors": [
            a["author"]["display_name"]
            for a in work.get("authorships") or []
            if (a.get("author") or {}).get("display_name")
        ],
        "doi": work.get("doi"),
        "pdf_url": best_oa.get("pdf_url"),
        "landing_page_url": best_oa.get("landing_page_url") or (work.get("open_access") or {}).get("oa_url"),
        "source": "openalex",
    }


async def _openalex_search(
    provider: Provider, client: httpx.AsyncClient, query: str, max_results: int,
    *, open_access_only: bool = True, **_: object,
) -> list[dict]:
    params: dict[str, object] = {"search": query, "per_page": max_results, "select": _OPENALEX_FIELDS}
    if open_access_only:
        params["filter"] = "open_access.is_oa:true"
    if OPENALEX_API_KEY:
        params["api_key"] = OPENALEX_API_KEY
    if OPENALEX_EMAIL:
        params["mailto"] = OPENALEX_EMAIL
    response = await _get(client, OPENALEX_API_URL, throttle=provider.throttle, params=params)
    return [_parse_openalex_work(w) for w in response.json().get("results", [])]


# --- arXiv ---------------------------------------------------------------------------
ARXIV_API_URL = "https://export.arxiv.org/api/query"
_ATOM = "{http://www.w3.org/2005/Atom}"
_ARXIV_NS = "{http://arxiv.org/schemas/atom}"
_ARXIV_FIELD_PREFIX = re.compile(r"^(ti|au|abs|co|jr|cat|rn|id|all):", re.IGNORECASE)


def _parse_arxiv_entry(entry: ET.Element) -> dict:
    entry_id = entry.findtext(f"{_ATOM}id", "")
    pdf_url = next(
        (
            link.get("href")
            for link in entry.findall(f"{_ATOM}link")
            if link.get("title") == "pdf" or link.get("type") == "application/pdf"
        ),
        entry_id.replace("/abs/", "/pdf/") if entry_id else None,
    )
    doi = entry.findtext(f"{_ARXIV_NS}doi")
    return {
        "id": entry_id,
        "title": " ".join(entry.findtext(f"{_ATOM}title", "").split()),
        "summary": " ".join(entry.findtext(f"{_ATOM}summary", "").split()),
        "published": entry.findtext(f"{_ATOM}published"),
        "authors": [a.findtext(f"{_ATOM}name") for a in entry.findall(f"{_ATOM}author") if a.findtext(f"{_ATOM}name")],
        "doi": f"https://doi.org/{doi}" if doi else None,
        "pdf_url": pdf_url,
        "landing_page_url": entry_id or None,
        "source": "arxiv",
    }


async def _arxiv_search(
    provider: Provider, client: httpx.AsyncClient, query: str, max_results: int, **_: object,
) -> list[dict]:
    # A bare query like "graph neural networks" should search all fields.
    search_query = query if _ARXIV_FIELD_PREFIX.match(query.strip()) else f"all:{query}"
    params = {"search_query": search_query, "start": 0, "max_results": max_results}
    response = await _get(client, ARXIV_API_URL, throttle=provider.throttle, params=params)
    root = ET.fromstring(response.content)
    return [_parse_arxiv_entry(e) for e in root.findall(f"{_ATOM}entry")]


# --- Registry --------------------------------------------------------------------------
PROVIDERS: dict[str, Provider] = {
    "openalex": Provider("openalex", _openalex_search, pdf_concurrency=4),
    # arXiv's terms: at most one request every 3 seconds, one connection at a time.
    "arxiv": Provider("arxiv", _arxiv_search, throttle=Throttle(3.0), pdf_concurrency=1),
}

# Providers /ask searches when the vector store has nothing; override with SEARCH_PROVIDERS=openalex,arxiv
DEFAULT_PROVIDERS = tuple(
    p.strip() for p in os.getenv("SEARCH_PROVIDERS", "openalex,arxiv").split(",") if p.strip() in PROVIDERS
)


# --------------------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------------------

def get_provider(name: str) -> Provider:
    try:
        return PROVIDERS[name]
    except KeyError:
        raise ValueError(f"unknown provider {name!r}; available: {', '.join(PROVIDERS)}") from None


async def search(provider_name: str, query: str, max_results: int, **opts) -> list[dict]:
    """Metadata only (title, abstract, links) — fast, no PDF downloads."""
    provider = get_provider(provider_name)
    async with _new_client() as client:
        return await provider.search(provider, client, query, max_results, **opts)


async def search_with_content(provider_name: str, query: str, max_results: int, **opts) -> list[dict]:
    """Search one provider, then attach each paper's full text (or its abstract as a fallback)."""
    provider = get_provider(provider_name)
    async with _new_client() as client:
        docs = await provider.search(provider, client, query, max_results, **opts)
        return list(await asyncio.gather(*(_with_content(provider, client, d) for d in docs)))


def _dedupe_key(doc: dict) -> str:
    if doc.get("doi"):
        return doc["doi"].lower().removeprefix("https://doi.org/")
    return re.sub(r"\W+", " ", (doc.get("title") or "").lower()).strip()


async def search_many(
    query: str, max_results: int, providers: tuple[str, ...] = DEFAULT_PROVIDERS, **opts
) -> list[dict]:
    """
    Search several providers concurrently, with content, and merge the results.

    The same paper found twice (same DOI, or same title) is kept once, preferring the copy
    with full text. A provider that fails is logged and skipped; only if all fail is the
    first error raised.
    """
    results = await asyncio.gather(
        *(search_with_content(name, query, max_results, **opts) for name in providers),
        return_exceptions=True,
    )
    merged: dict[str, dict] = {}
    errors: list[BaseException] = []
    for name, result in zip(providers, results):
        if isinstance(result, BaseException):
            logger.warning("provider %s failed: %s", name, result)
            errors.append(result)
            continue
        for doc in result:
            key = _dedupe_key(doc) or doc["id"]
            kept = merged.get(key)
            if kept is None or (kept.get("content_type") != "full_text" and doc.get("content_type") == "full_text"):
                merged[key] = doc
    if errors and len(errors) == len(providers):
        raise errors[0]
    return list(merged.values())
