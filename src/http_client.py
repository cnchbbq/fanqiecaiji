"""HTTP client: zero-dependency fetch with UA rotation, timeout and retries.

Uses only the Python standard library (urllib) so the project runs anywhere
with Python 3.10+ and no pip install. If you prefer requests, swap fetch_html.
"""

import urllib.request
import urllib.error
import urllib.parse
import time
import random
import json

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
]


def fetch_html(url, timeout=25, retries=3, delay=1.0):
    """Fetch a URL and return decoded HTML text, with retry/backoff."""
    last = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": random.choice(USER_AGENTS),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                charset = r.headers.get_content_charset() or "utf-8"
                return r.read().decode(charset, "replace")
        except Exception as e:  # noqa: BLE001 - retry on any network error
            last = e
            if attempt < retries:
                time.sleep(delay * attempt)
    raise RuntimeError(f"fetch failed after {retries} attempts: {url} -> {last}")


def fetch_json(url, params=None, timeout=25, retries=3, delay=1.0):
    """GET a JSON API and return parsed dict, with retry/backoff."""
    last = None
    for attempt in range(1, retries + 1):
        q = url
        if params:
            q = url + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(
            q,
            headers={
                "User-Agent": random.choice(USER_AGENTS),
                "Accept": "application/json,text/plain,*/*",
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Referer": "https://fanqienovel.com/rank/0_2_1139",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                charset = r.headers.get_content_charset() or "utf-8"
                return json.loads(r.read().decode(charset, "replace"))
        except Exception as e:  # noqa: BLE001 - retry on any network error
            last = e
            if attempt < retries:
                time.sleep(delay * attempt)
    raise RuntimeError(f"fetch_json failed after {retries} attempts: {url} -> {last}")
