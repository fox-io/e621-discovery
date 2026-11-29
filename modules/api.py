import requests
import time
import logging

log = logging.getLogger(__name__)

ARTIST_TAG_CATEGORY = 1
CAT_NAMES = {0: "general", 1: "artist", 3: "copyright", 4: "character",
             5: "species", 6: "invalid", 7: "meta", 8: "lore"}


class E621Client:
    """Handles all e621 API communication with rate limiting and connection pooling."""

    API_URL = "https://e621.net/posts.json"
    TAGS_URL = "https://e621.net/tags.json"

    def __init__(self, username: str, api_key: str = ""):
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": f"e621 Discovery Script by {username}"})
        if api_key:
            self._session.auth = (username, api_key)
            log.info("API key configured — authenticated requests enabled")
        self._last_request = 0.0
        self._tag_category_cache = {}

    def api_get(self, url: str, stop_event=None, **kwargs) -> requests.Response:
        """Rate-limited GET for e621 API endpoints (1 req/s)."""
        elapsed = time.monotonic() - self._last_request
        if elapsed < 1.0:
            remaining = 1.0 - elapsed
            if stop_event:
                if stop_event.wait(timeout=remaining):
                    raise InterruptedError("api_get aborted via stop_event")
            else:
                time.sleep(remaining)
        if stop_event and stop_event.is_set():
            raise InterruptedError("api_get aborted via stop_event")
        self._last_request = time.monotonic()
        return self._session.get(url, **kwargs)

    def download(self, url: str, **kwargs) -> requests.Response:
        """Non-rate-limited GET for CDN image/thumbnail downloads."""
        return self._session.get(url, **kwargs)

    def _lookup_tag_categories(self, tag_names: list[str]) -> dict[str, int]:
        """Look up categories for tags not already cached, in batches of 100."""
        uncached = [t for t in tag_names if t not in self._tag_category_cache]
        for i in range(0, len(uncached), 100):
            batch = uncached[i:i+100]
            resp = self.api_get(self.TAGS_URL, params={
                "search[name]": ",".join(batch),
                "limit": 100,
            })
            if resp.status_code == 200:
                for tag_info in resp.json():
                    self._tag_category_cache[tag_info["name"]] = tag_info["category"]
        return {t: self._tag_category_cache.get(t, 0) for t in tag_names}

    def _normalize_file_fields(self, post: dict) -> dict:
        """Convert new files structure to old file/preview/sample fields (no API call)."""
        if "file" in post and "url" in post.get("file", {}):
            return post

        files = post.get("files", {})
        if not files:
            return post

        original = files.get("original", {})
        preview = files.get("preview", {})
        meta = files.get("meta", {})
        sample = files.get("sample", {})

        normalized = dict(post)
        normalized["file"] = {
            "url": original.get("url"),
            "ext": meta.get("ext", ""),
            "width": original.get("width"),
            "height": original.get("height"),
            "size": meta.get("size"),
            "md5": meta.get("md5"),
        }
        normalized["preview"] = {
            "url": preview.get("jpg") or preview.get("webp"),
            "width": preview.get("width"),
            "height": preview.get("height"),
        }
        normalized["sample"] = {
            "url": sample.get("jpg") or sample.get("webp"),
            "width": sample.get("width"),
            "height": sample.get("height"),
            "has": post.get("has", {}).get("sample", False),
        }
        return normalized

    def categorize_tags(self, post: dict) -> dict:
        """Categorize a post's flat tag list into the old dict format. Skips if already done."""
        if isinstance(post.get("tags"), dict):
            return post

        flat_tags = post.get("tags", [])
        tag_cats = self._lookup_tag_categories(flat_tags)

        categorized = {"general": [], "species": [], "character": [],
                       "copyright": [], "artist": [], "invalid": [],
                       "meta": [], "lore": []}
        for tag in flat_tags:
            cat = tag_cats.get(tag, 0)
            categorized.setdefault(CAT_NAMES.get(cat, "general"), []).append(tag)

        normalized = dict(post)
        normalized["tags"] = categorized
        return normalized

    def _normalize_posts(self, posts: list) -> list:
        """Normalize file fields only (fast). Tag categorization is deferred."""
        if not posts:
            return posts
        needs_file_norm = "files" in posts[0] and "file" not in posts[0]
        if needs_file_norm:
            return [self._normalize_file_fields(p) for p in posts]
        return posts

    def fetch_posts(self, tags: str = "", page: int = 1, random_order: bool = True) -> list:
        combined = ("order:random " + tags).strip() if random_order and tags else "order:random" if random_order else tags
        log.info("Fetching posts (tags=%r, page=%d, random=%s)", combined, page, random_order)
        resp = self.api_get(self.API_URL, params={"tags": combined, "page": page})
        if resp.status_code == 200:
            data = resp.json()
            posts = data.get("posts", data) if isinstance(data, dict) else data
            log.info("Received %d posts", len(posts))
            return self._normalize_posts(posts)
        log.error("Error fetching posts: HTTP %d", resp.status_code)
        return []
