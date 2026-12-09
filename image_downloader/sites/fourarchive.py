"""4archive.org: single threads and whole boards.

Supported URLs:
    https://4archive.org/board/g/thread/12345678   (one thread)
    https://4archive.org/board/g/                  (a whole board, newest page first)
    https://4archive.org/board/g/3                 (a board, starting from page 3)

4archive sits behind a Cloudflare "verify you are human" check. This module does not
try to get past it: pass the check yourself in your browser, export that browser's
cookies.txt (it holds the cf_clearance cookie), and set USER_AGENT below to that
browser's exact user agent (Cloudflare ties the cookie to it).
"""
import html
import http.cookiejar
import re
import time
from pathlib import Path
from urllib.parse import urlparse, urljoin

import requests

from .common import fetch_file, safe_name

# ---- 1. Site info (shown in the GUI) -------------------------------------
NAME = "4archive"
URL_HINT = "https://4archive.org/board/g/thread/12345678"
NEEDS_COOKIES = True    # needed in practice: Cloudflare's cf_clearance cookie

# Must match the browser you exported cookies from (about:support or chrome://version shows it).
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0"

ROOT = "https://4archive.org"
_BASE = r"^https?://(?:www\.)?4archive\.org/board/([A-Za-z0-9]+)"
THREAD_RE = re.compile(_BASE + r"/thread/(\d+)")
BOARD_RE = re.compile(_BASE + r"(?:/(\d+))?/?(?:[?#].*)?$")

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".webm", ".mp4"}
ALLOWED_HOSTS = ("4archive.org", "4cdn.org", "imgur.com")   # add a host here if the log says one was skipped
MAX_PAGES = 500       # hard stop on runaway board pagination
PAGE_DELAY = 1.0      # pause between HTML page requests (threads, board pages)

POST_SPLIT = 'class="postContainer'
FILE_RE = re.compile(r'class="fileText".*?>File: <a[^>]*?href="([^"]+)"', re.S)
ALT_RE = re.compile(r'alt="Image: ([^"]*)"')
NO_RE = re.compile(r">Post No\.\s*(\d+)")
THREAD_ID_RE = re.compile(r'class="thread" id="t(\d+)"')


def is_valid_url(url):
    url = url.strip()
    return bool(THREAD_RE.match(url) or BOARD_RE.match(url))


def is_allowed_host(url):
    p = urlparse(url)
    host = p.hostname or ""
    return p.scheme == "https" and any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)


def make_session(cookies_path):
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Referer": ROOT + "/"})
    if cookies_path:
        jar = http.cookiejar.MozillaCookieJar(cookies_path)
        try:
            jar.load(ignore_discard=True, ignore_expires=True)
        except (OSError, http.cookiejar.LoadError) as e:
            raise RuntimeError(f"Couldn't read cookies file: {e}")
        s.cookies = jar
    return s


def _is_challenge(r):
    return r.headers.get("cf-mitigated") == "challenge" or (
        r.status_code in (403, 503) and "Just a moment" in r.text)


def _get(session, url):
    try:
        r = session.get(url, timeout=30)
    except requests.RequestException as e:
        raise RuntimeError(f"Request to {url} failed: {e}")
    if _is_challenge(r):
        raise RuntimeError(
            "4archive answered with a Cloudflare check. Open 4archive.org in your browser and pass it, "
            "then export that browser's cookies.txt and pick it here. Also set USER_AGENT in "
            "sites/fourarchive.py to that browser's exact user agent.")
    if r.status_code == 404:
        return None
    try:
        r.raise_for_status()
    except requests.RequestException as e:
        raise RuntimeError(f"Request to {url} failed: {e}")
    return r.text


def _thread_files(session, board, thread, log):
    page = _get(session, f"{ROOT}/board/{board}/thread/{thread}")
    if page is None:
        log(f"  thread /{board}/{thread} not found")
        return
    for i, post in enumerate(page.split(POST_SPLIT)[1:], 1):
        m = FILE_RE.search(post)
        if not m:
            continue
        url = urljoin(ROOT + "/", html.unescape(m[1]))   # handles //host/... and relative links
        no = NO_RE.search(post)
        alt = ALT_RE.search(post)
        name = Path(html.unescape(alt[1]) if alt else urlparse(url).path).stem
        yield f"{board}_{thread}_{no[1] if no else i}_{name}", url


def _board_threads(session, board, start):
    seen = set()
    for n in range(start, start + MAX_PAGES):
        page = _get(session, f"{ROOT}/board/{board}/{n}")
        ids = THREAD_ID_RE.findall(page or "") or re.findall(rf"/board/{board}/thread/(\d+)", page or "")
        new = [i for i in dict.fromkeys(ids) if i not in seen]
        if not new:   # past the last page
            return
        seen.update(new)
        yield from new
        time.sleep(PAGE_DELAY)


def list_files(session, url, log=print):
    """Yield (title, file_url). Titles are board_thread_post_filename, so names stay stable."""
    url = url.strip()
    if m := THREAD_RE.match(url):
        yield from _thread_files(session, m[1], m[2], log)
        return
    m = BOARD_RE.match(url)
    board, start = m[1], int(m[2] or 1)
    for thread in _board_threads(session, board, start):
        log(f"Thread /{board}/{thread}")
        yield from _thread_files(session, board, thread, log)
        time.sleep(PAGE_DELAY)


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
            failed += 1   # old 4chan-hosted images are often gone (404)
            log(f"  failed {file_url}: {e}")
        time.sleep(delay)

    progress(num, max(num, 1))
    log(f"Done: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
    return out
