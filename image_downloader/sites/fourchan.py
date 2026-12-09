"""4chan: single threads, a board's live threads, or a board's archive, via 4chan's read-only JSON API.

Supported URLs:
    https://boards.4chan.org/g/thread/12345678   (one thread)
    https://boards.4chan.org/g/                  (all live threads on a board)
    https://boards.4chan.org/g/archive           (a board's archive, newest first)
"""
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

from .common import fetch_file, safe_name

# ---- 1. Site info (shown in the GUI) -------------------------------------
NAME = "4chan"
URL_HINT = "https://boards.4chan.org/g/thread/12345678"
NEEDS_COOKIES = False   # the API is public and read-only

API = "https://a.4cdn.org"
IMG = "https://i.4cdn.org"
_BASE = r"^https?://(?:boards\.)?4chan(?:nel)?\.org/([a-z0-9]+)"
THREAD_RE = re.compile(_BASE + r"/thread/(\d+)")
BOARD_RE = re.compile(_BASE + r"/?(catalog|archive|\d+)?/?(?:[?#].*)?$")

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".webm", ".mp4", ".pdf"}
ALLOWED_HOSTS = ("i.4cdn.org",)
API_DELAY = 1.0   # 4chan's API rules: at most one request per second


def is_valid_url(url):
    url = url.strip()
    return bool(THREAD_RE.match(url) or BOARD_RE.match(url))


def is_allowed_host(url):
    p = urlparse(url)
    return p.scheme == "https" and (p.hostname or "") in ALLOWED_HOSTS


def make_session(cookies_path):
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
        "Referer": "https://boards.4chan.org/",
    })
    return s


_last_call = [0.0]


def _api(session, path):
    """GET an API path, paced to one call per second. Returns parsed JSON, or None on 404."""
    wait = _last_call[0] + API_DELAY - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last_call[0] = time.monotonic()
    try:
        r = session.get(f"{API}/{path}", timeout=30)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        raise RuntimeError(f"4chan API request failed ({path}): {e}")
    except ValueError:
        raise RuntimeError(f"4chan API returned something that isn't JSON ({path})")


def _thread_files(session, board, thread, log):
    data = _api(session, f"{board}/thread/{thread}.json")
    if not data:
        log(f"  thread /{board}/{thread} is gone (pruned or deleted)")
        return
    for post in data.get("posts", []):
        if "tim" not in post or post.get("filedeleted"):
            continue
        ext = post.get("ext", "")
        name = post.get("filename") or str(post["tim"])
        yield f"{board}_{thread}_{post['no']}_{name}", f"{IMG}/{board}/{post['tim']}{ext}"


def _board_threads(session, board, archive):
    if archive:
        data = _api(session, f"{board}/archive.json")
        if data is None:
            raise RuntimeError(f"/{board}/ has no archive")
        return [str(t) for t in reversed(data)]   # newest first
    data = _api(session, f"{board}/threads.json")
    if data is None:
        raise RuntimeError(f"Board /{board}/ doesn't exist")
    return list(dict.fromkeys(str(t["no"]) for page in data for t in page.get("threads", [])))


def list_files(session, url, log=print):
    """Yield (title, file_url). Titles are board_thread_post_filename, so names stay stable."""
    url = url.strip()
    if m := THREAD_RE.match(url):
        yield from _thread_files(session, m[1], m[2], log)
        return
    m = BOARD_RE.match(url)
    board = m[1]
    threads = _board_threads(session, board, m[2] == "archive")
    log(f"/{board}/: {len(threads)} threads")
    for i, thread in enumerate(threads, 1):
        log(f"Thread {i}/{len(threads)}: /{board}/{thread}")
        yield from _thread_files(session, board, thread, log)


# ---- 2. The entry point the app calls ------------------------------------
def download(url, cookies_path, output_dir, delay=0.5, log=print,
             progress=lambda done, total: None, stop=None):
    if not is_valid_url(url):
        raise RuntimeError(f"Not a supported {NAME} URL (expected something like {URL_HINT})")
    session = make_session(cookies_path)

    out = Path(output_dir) / safe_name(NAME)
    out.mkdir(parents=True, exist_ok=True)

    num = ok = skipped = failed = 0
    for title, file_url in list_files(session, url, log):
        if stop and stop.is_set():
            log(f"Stopped: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
            return out
        num += 1
        progress(num, num + 1)
        ext = Path(urlparse(file_url).path).suffix.lower()
        if ext not in ALLOWED_EXT or not is_allowed_host(file_url):
            log(f"  skip {file_url} (unexpected host or type)"); failed += 1; continue
        dest = out / f"{safe_name(title)[:100]}{ext}"
        if dest.exists():
            skipped += 1; continue
        try:
            fetch_file(session, file_url, dest)
            ok += 1
            log(f"  [{num}] {dest.name}")
        except Exception as e:
            failed += 1
            log(f"  failed {file_url}: {e}")
        time.sleep(delay)

    progress(num, max(num, 1))
    log(f"Done: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
    return out
