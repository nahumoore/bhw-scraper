from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Query

from app.config import settings
from app.fetcher import fetch_page
from app.models import ScrapeRequest, ScrapeResponse, ThreadResponse
from app.parsers.xenforo import parse_thread_list, parse_thread_page

app = FastAPI(
    title="BHW Scraper",
    description="Scrapes BlackHatWorld forum thread lists into structured JSON.",
    version="0.1.0",
)


def _validate_host(url: str) -> None:
    """Reject URLs that don't belong to the configured allowed host."""
    parsed = urlparse(url)
    host = parsed.netloc.lower().lstrip("www.")
    if settings.allowed_host not in host:
        raise HTTPException(
            status_code=400,
            detail=f"URL host '{parsed.netloc}' not allowed. Only {settings.allowed_host}.",
        )


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/scrape", response_model=ScrapeResponse)
async def scrape_post(body: ScrapeRequest) -> ScrapeResponse:
    """Scrape a BHW forum URL and return structured thread data."""
    url = str(body.url)
    _validate_host(url)
    return await _scrape(url)


@app.get("/scrape", response_model=ScrapeResponse)
async def scrape_get(url: str = Query(..., description="Full BHW forum URL to scrape")) -> ScrapeResponse:
    """Convenience GET endpoint — useful for quick browser/curl testing."""
    _validate_host(url)
    return await _scrape(url)


async def _scrape(url: str) -> ScrapeResponse:
    try:
        page = await fetch_page(url)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    try:
        forum_title, threads = parse_thread_list(page, base_url=url)
    except Exception as exc:
        print(f"[bhw-scraper] Parser error for {url}: {exc}")
        forum_title, threads = None, []

    return ScrapeResponse(
        source_url=url,
        forum_title=forum_title,
        count=len(threads),
        threads=threads,
    )


# ── Thread (individual post list) ──────────────────────────────────────────────

@app.post("/scrape/thread", response_model=ThreadResponse)
async def scrape_thread_post(body: ScrapeRequest) -> ThreadResponse:
    """Scrape a BHW thread URL and return its posts."""
    url = str(body.url)
    _validate_host(url)
    return await _scrape_thread(url)


@app.get("/scrape/thread", response_model=ThreadResponse)
async def scrape_thread_get(
    url: str = Query(..., description="Full BHW thread URL to scrape"),
) -> ThreadResponse:
    """Convenience GET endpoint for thread scraping."""
    _validate_host(url)
    return await _scrape_thread(url)


async def _scrape_thread(url: str) -> ThreadResponse:
    try:
        page = await fetch_page(url)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    try:
        thread_title, current_page, total_pages, posts = parse_thread_page(page, base_url=url)
    except Exception as exc:
        print(f"[bhw-scraper] Thread parser error for {url}: {exc}")
        thread_title, current_page, total_pages, posts = None, 1, 1, []

    return ThreadResponse(
        source_url=url,
        thread_title=thread_title,
        page=current_page,
        total_pages=total_pages,
        count=len(posts),
        posts=posts,
    )
