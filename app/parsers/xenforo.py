"""
Parse XenForo 2 forum thread-list pages into structured Thread objects.

Selectors target standard XenForo 2 markup.  If BHW uses a custom theme
the selectors may need tweaking — run with BHW_HEADLESS=false the first
time and inspect the HTML dump if count returns 0.

XenForo 2 thread-list structure (abbreviated):
  <div class="structItem structItem--thread" data-author="username" data-is-sticky="true">
    <div class="structItem-cell structItem-cell--main">
      <div class="structItem-title">
        <span class="label">PREFIX</span>          <!-- optional -->
        <a href="/threads/slug.123/">Title</a>
      </div>
    </div>
    <div class="structItem-cell structItem-cell--meta">
      <dl><dt>Replies</dt><dd>42</dd></dl>
      <dl><dt>Views</dt><dd>1.2K</dd></dl>
    </div>
    <div class="structItem-cell structItem-cell--latest">
      <time datetime="2024-01-01T00:00:00+0000">...</time>
    </div>
  </div>
"""

import re
from urllib.parse import urljoin

from app.models import Post, Thread


def _parse_count(s: str | None) -> int | None:
    """Convert XenForo display numbers like '1,234' or '1.2K' to int."""
    if not s:
        return None
    s = s.strip().replace(",", "")
    if s.upper().endswith("K"):
        try:
            return int(float(s[:-1]) * 1_000)
        except ValueError:
            return None
    try:
        return int(s)
    except ValueError:
        return None


def parse_thread_list(page, base_url: str) -> tuple[str | None, list[Thread]]:
    """
    Parse a XenForo 2 forum thread-list page.

    Args:
        page:     Scrapling Adaptor returned by fetch_page().
        base_url: Root URL used to resolve relative thread hrefs.

    Returns:
        (forum_title, threads)  —  forum_title is None if not found.
    """
    # ── Forum title ────────────────────────────────────────────────────────────
    forum_title: str | None = (
        page.css("h1.p-title-value::text").get()
        or page.css(".p-title-value::text").get()
        or page.css("h1::text").get()
    )
    if forum_title:
        forum_title = forum_title.strip()

    # ── Thread rows ────────────────────────────────────────────────────────────
    rows = page.css("div.structItem.structItem--thread")

    threads: list[Thread] = []
    for row in rows:
        # Author — stored as data attribute on the row element itself
        author: str | None = row.attrib.get("data-author") or None

        # Pinned — data-is-sticky="true" or sticky status icon present
        is_sticky_attr = row.attrib.get("data-is-sticky", "").lower()
        has_sticky_icon = bool(row.css(".structItem-status--sticky").get())
        is_pinned = is_sticky_attr == "true" or has_sticky_icon

        # Prefix (tag/label before the title link)
        prefix_raw = row.css(".structItem-title .label::text").get()
        prefix = prefix_raw.strip() if prefix_raw else None

        # Title + URL — last <a> inside .structItem-title to skip prefix links
        title_links = row.css(".structItem-title a")
        if not title_links:
            continue  # malformed row, skip

        title_el = title_links[-1]  # last link = the thread itself
        title = (title_el.css("::text").get() or "").strip()
        href = title_el.attrib.get("href", "")
        url = urljoin(base_url, href) if href else ""

        if not title or not url:
            continue

        # Replies / views — two <dl> inside .structItem-cell--meta
        meta_values = row.css(".structItem-cell--meta dd::text").getall()
        replies = _parse_count(meta_values[0]) if len(meta_values) > 0 else None
        views = _parse_count(meta_values[1]) if len(meta_values) > 1 else None

        # Last post datetime (ISO-8601 from XenForo's <time> element)
        last_post = row.css(".structItem-cell--latest time::attr(datetime)").get()

        threads.append(
            Thread(
                title=title,
                url=url,
                author=author,
                replies=replies,
                views=views,
                last_post=last_post,
                is_pinned=is_pinned,
                prefix=prefix,
            )
        )

    return forum_title, threads


def parse_thread_page(page, base_url: str) -> tuple[str | None, int, int, list[Post]]:
    """
    Parse a XenForo 2 individual thread page into Post objects.

    XenForo 2 post structure (abbreviated):
      <article class="message message--post" id="js-post-123456" data-author="username">
        <div class="message-cell message-cell--user">
          <h4 class="message-name"><a href="/members/user.1/" class="username">user</a></h4>
        </div>
        <div class="message-cell message-cell--main">
          <header class="message-attribution">
            <time class="u-dt" datetime="2024-01-01T00:00:00+0000">...</time>
            <div class="message-attribution-opposite"><a href="...">#3</a></div>
          </header>
          <div class="bbWrapper">post text …</div>
        </div>
      </article>

    Pagination:
      <div class="pageNav" data-xf-init="page-nav-chooser" data-page="2" data-last="5">

    Returns:
        (thread_title, current_page, total_pages, posts)
    """
    # ── Thread title ───────────────────────────────────────────────────────────
    thread_title: str | None = (
        page.css("h1.p-title-value::text").get()
        or page.css(".p-title-value::text").get()
        or page.css("h1::text").get()
    )
    if thread_title:
        thread_title = thread_title.strip()

    # ── Pagination ─────────────────────────────────────────────────────────────
    page_nav = page.css("div.pageNav[data-xf-init='page-nav-chooser']")
    if page_nav:
        nav_el = page_nav[0]
        current_page = int(nav_el.attrib.get("data-page", 1) or 1)
        total_pages = int(nav_el.attrib.get("data-last", 1) or 1)
    else:
        current_page, total_pages = 1, 1

    # ── Posts ──────────────────────────────────────────────────────────────────
    post_els = page.css("article.message.message--post")

    posts: list[Post] = []
    for i, el in enumerate(post_els):
        # post_id — from id="js-post-{id}"
        raw_id = el.attrib.get("id", "")
        post_id = raw_id.replace("js-post-", "") or None

        # author — data attribute on the article
        author = el.attrib.get("data-author") or None

        # author_url — link inside .message-name
        author_href = el.css(".message-name a::attr(href)").get()
        author_url = urljoin(base_url, author_href) if author_href else None

        # date — ISO-8601 datetime attribute
        date = el.css("time::attr(datetime)").get()

        # position — "#3" → 3 from .message-attribution-opposite
        pos_raw = el.css(".message-attribution-opposite a::text").get()
        position: int | None = None
        if pos_raw:
            m = re.search(r"\d+", pos_raw)
            position = int(m.group()) if m else None

        # content — all text inside .bbWrapper, whitespace-normalised
        text_nodes = el.css(".bbWrapper ::text").getall()
        content = " ".join(t.strip() for t in text_nodes if t.strip())
        content = re.sub(r" {2,}", " ", content).strip()

        if not content and not author:
            continue  # skip empty/ad rows

        posts.append(
            Post(
                post_id=post_id,
                author=author,
                author_url=author_url,
                date=date,
                position=position,
                content=content,
                is_op=(i == 0),  # first post on page 1 is OP
            )
        )

    return thread_title, current_page, total_pages, posts
