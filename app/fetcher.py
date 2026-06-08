"""
Async wrapper around Scrapling's StealthyFetcher.

StealthyFetcher.fetch() is synchronous (runs camoufox/Firefox under the
hood), so we push it onto a thread pool with run_in_threadpool() to avoid
blocking FastAPI's event loop.
"""

import functools

from fastapi.concurrency import run_in_threadpool
from scrapling.fetchers import StealthyFetcher

from app.config import settings


async def fetch_page(url: str):
    """
    Fetch *url* with a stealth browser, bypassing Cloudflare if needed.
    Returns a Scrapling Adaptor (page object) ready for CSS/XPath querying.
    Raises RuntimeError on fetch failure.
    """
    _fetch = functools.partial(
        StealthyFetcher.fetch,
        url,
        headless=settings.headless,
        solve_cloudflare=settings.solve_cloudflare,
        network_idle=True,
        timeout=settings.fetch_timeout * 1000,  # Scrapling takes ms
    )
    try:
        page = await run_in_threadpool(_fetch)
    except Exception as exc:
        raise RuntimeError(f"Fetch failed for {url}: {exc}") from exc

    if page is None:
        raise RuntimeError(f"Fetch returned None for {url}")

    return page
