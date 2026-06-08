# bhw-scraper

A personal REST API that scrapes [BlackHatWorld](https://www.blackhatworld.com) forums into clean, structured JSON. Built with [FastAPI](https://fastapi.tiangolo.com) and [Scrapling](https://github.com/D4Vinci/Scrapling) — a stealth browser fetcher that bypasses Cloudflare automatically.

## How it works

1. You send a BHW URL to one of the API routes.
2. The server launches a headless Firefox browser (via [camoufox](https://github.com/daijro/camoufox)) that mimics a real user and bypasses Cloudflare's bot protection.
3. The fetched HTML is parsed using XenForo 2 CSS selectors and returned as structured JSON.

Requests take ~3–8 seconds because a real browser is involved. This is intentional — it's what makes the bypass reliable.

---

## Installation

**Requirements:** Python 3.10+

```bash
# Clone and enter the project
git clone https://github.com/youruser/bhw-scraper.git
cd bhw-scraper

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Download the camoufox browser (one-time setup)
scrapling install
```

---

## Running the server

```bash
uvicorn app.main:app --reload
```

Server starts at `http://localhost:8000`. Interactive API docs (Swagger UI) available at `http://localhost:8000/docs`.

---

## Routes

### `GET /health`

Simple health check.

```bash
curl http://localhost:8000/health
```

```json
{ "status": "ok" }
```

---

### `GET /scrape?url=` · `POST /scrape`

Scrape a forum section — returns the thread list (titles, authors, reply/view counts, etc.).

**Target URL shape:** `https://www.blackhatworld.com/forums/<name>.<id>/`

**GET**
```bash
curl "http://localhost:8000/scrape?url=https://www.blackhatworld.com/forums/reddit.301/"
```

**POST**
```bash
curl -X POST http://localhost:8000/scrape \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.blackhatworld.com/forums/reddit.301/"}'
```

**Response**
```json
{
  "source_url": "https://www.blackhatworld.com/forums/reddit.301/",
  "forum_title": "Reddit",
  "count": 25,
  "threads": [
    {
      "title": "How to build Reddit karma fast in 2025",
      "url": "https://www.blackhatworld.com/seo/how-to-build-reddit-karma-fast-in-2025.1900000/",
      "author": "someuser",
      "replies": 42,
      "views": 3100,
      "last_post": "2025-06-07T18:23:00+0000",
      "is_pinned": false,
      "prefix": null
    }
  ]
}
```

| Field | Description |
|---|---|
| `forum_title` | Section heading extracted from the page |
| `threads[].prefix` | Thread tag/label (e.g. `[GUIDE]`, `[METHOD]`) if present |
| `threads[].is_pinned` | `true` for sticky/pinned threads |
| `threads[].last_post` | ISO-8601 datetime of the most recent reply |

---

### `GET /scrape/thread?url=` · `POST /scrape/thread`

Scrape an individual thread — returns all posts on the requested page.

**Target URL shape:** `https://www.blackhatworld.com/seo/<slug>.<id>/`

**GET**
```bash
curl "http://localhost:8000/scrape/thread?url=https://www.blackhatworld.com/seo/how-useful-is-reddit-karma-really.1820762/"
```

**POST**
```bash
curl -X POST http://localhost:8000/scrape/thread \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.blackhatworld.com/seo/how-useful-is-reddit-karma-really.1820762/"}'
```

**Response**
```json
{
  "source_url": "https://www.blackhatworld.com/seo/how-useful-is-reddit-karma-really.1820762/",
  "thread_title": "How useful is Reddit karma really?",
  "page": 1,
  "total_pages": 3,
  "count": 20,
  "posts": [
    {
      "post_id": "12345678",
      "author": "someuser",
      "author_url": "https://www.blackhatworld.com/members/someuser.123/",
      "date": "2024-01-01T12:00:00+0000",
      "position": 1,
      "content": "Karma matters a lot for...",
      "is_op": true
    }
  ]
}
```

| Field | Description |
|---|---|
| `page` / `total_pages` | Current page and total page count for this thread |
| `posts[].position` | Post number within the thread (#1, #2, …) |
| `posts[].is_op` | `true` for the first post (original post / OP) |
| `posts[].content` | Plain text, whitespace-normalised, includes quoted content |

**Paginating a multi-page thread** — append `page-N` to the URL:

```bash
curl "http://localhost:8000/scrape/thread?url=https://www.blackhatworld.com/seo/slug.1820762/page-2"
```

---

## Configuration

All settings can be overridden with environment variables (prefix `BHW_`):

| Variable | Default | Description |
|---|---|---|
| `BHW_HEADLESS` | `true` | Run browser headlessly. Set `false` to watch it live (useful for debugging) |
| `BHW_SOLVE_CLOUDFLARE` | `true` | Attempt to bypass Cloudflare challenges automatically |
| `BHW_FETCH_TIMEOUT` | `60` | Seconds before a fetch times out |
| `BHW_ALLOWED_HOST` | `blackhatworld.com` | Only URLs on this host are accepted |

```bash
# Example: show the browser window and increase timeout
BHW_HEADLESS=false BHW_FETCH_TIMEOUT=90 uvicorn app.main:app --reload
```

---

## Project structure

```
bhw-scraper/
├── app/
│   ├── main.py              # FastAPI app and route definitions
│   ├── fetcher.py           # Scrapling StealthyFetcher async wrapper
│   ├── models.py            # Pydantic request/response models
│   ├── config.py            # Settings (env-overridable)
│   └── parsers/
│       └── xenforo.py       # XenForo 2 HTML → structured data
└── requirements.txt
```

---

## Troubleshooting

**`count: 0` on a valid URL**
BHW may use a custom theme that shifts CSS class names. Run with `BHW_HEADLESS=false` to watch the browser, confirm the page loads correctly, then inspect the HTML and adjust selectors in `app/parsers/xenforo.py`.

**Fetch times out**
Cloudflare sometimes takes longer to clear. Try raising `BHW_FETCH_TIMEOUT=120`.

**`scrapling install` fails**
Make sure your virtual environment is active before running it.

---

## Disclaimer

This tool is for **personal use only**. Respect BlackHatWorld's terms of service and do not use this to scrape at scale or for commercial purposes.
