from pydantic import BaseModel, HttpUrl


class ScrapeRequest(BaseModel):
    url: HttpUrl


class Post(BaseModel):
    post_id: str | None = None
    author: str | None = None
    author_url: str | None = None
    date: str | None = None        # ISO-8601 from XenForo <time datetime="...">
    position: int | None = None    # post number within thread (#1, #2, …)
    content: str                   # plain text, whitespace-normalised
    is_op: bool = False            # True for the first post (original post)


class ThreadResponse(BaseModel):
    source_url: str
    thread_title: str | None = None
    page: int = 1
    total_pages: int = 1
    count: int
    posts: list[Post]


class Thread(BaseModel):
    title: str
    url: str
    author: str | None = None
    replies: int | None = None
    views: int | None = None
    last_post: str | None = None  # ISO-8601 datetime string from XenForo
    is_pinned: bool = False
    prefix: str | None = None


class ScrapeResponse(BaseModel):
    source_url: str
    forum_title: str | None = None
    count: int
    threads: list[Thread]
