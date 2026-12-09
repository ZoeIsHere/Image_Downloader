"""TEMPLATE for a new site. Copy this file to sites/<yoursite>.py and fill it in.

Then register it in sites/__init__.py:
    from . import yoursite
    SITES = {m.NAME: m for m in (luscious, deviantart, yoursite)}
and add a row to README.md and docs/supportedsites.md.
"""
import http.cookiejar
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

from .common import fetch_file, safe_name

# ---- 1. Site info (shown in the GUI) -------------------------------------
NAME = "ExampleSite"                         # name in the dropdown; also the CLI site name
URL_HINT = "https://www.example.com/album/12345"   # example URL shown under the URL box
NEEDS_COOKIES = True                         # False hides the cookies.txt picker

URL_RE = re.compile(r"^https?://(?:www\.)?example\.com/album/(\d+)")
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".webm"}
ALLOWED_HOSTS = ("example.com", "examplecdn.com")   # only download from these


def is_valid_url(url):
    """The GUI calls this before starting. Return True if the URL belongs to this site."""
    return bool(URL_RE.match(url.strip()))


def is_allowed_host(url):
    p = urlparse(url)
    host = p.hostname or ""
    return p.scheme == "https" and any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)


def make_session(cookies_path):
    """Build a requests session, logged in with the user's cookies.txt (Netscape format)."""
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
        "Referer": "https://www.example.com/",
    })
    if cookies_path:
        jar = http.cookiejar.MozillaCookieJar(cookies_path)
        try:
            jar.load(ignore_discard=True, ignore_expires=True)
        except (OSError, http.cookiejar.LoadError) as e:
            raise RuntimeError(f"Couldn't read cookies file: {e}")
        s.cookies = jar
    return s


def list_files(session, url):
    """Yield (title, file_url) for everything to download. Fill this in:
    call the site's API or parse its pages, follow pagination, and yield each file."""
    raise NotImplementedError("list_files is not written yet")
    yield  # keeps this a generator


# ---- 2. The entry point the app calls ------------------------------------
def download(url, cookies_path, output_dir, delay=0.5, log=print,
             progress=lambda done, total: None, stop=None):
    """Download everything at `url` into output_dir. Must:
      - log(text) for messages the user should see
      - progress(done, total) to move the bar (use total=0 if unknown)
      - check stop.is_set() between files and return early if set
      - raise RuntimeError("readable message") on failures
    """
    if not is_valid_url(url):
        raise RuntimeError(f"Not a supported {NAME} URL (expected something like {URL_HINT})")
    session = make_session(cookies_path)

    out = Path(output_dir) / safe_name(NAME)
    out.mkdir(parents=True, exist_ok=True)

    num = ok = skipped = failed = 0
    for title, file_url in list_files(session, url):
        if stop and stop.is_set():
            log(f"Stopped: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
            return out
        num += 1
        progress(num, num + 1)
        ext = Path(urlparse(file_url).path).suffix.lower()
        if ext not in ALLOWED_EXT or not is_allowed_host(file_url):
            log(f"  skip {file_url} (unexpected host or type)"); failed += 1; continue
        dest = out / f"{num:04d}_{safe_name(title)[:80]}{ext}"
        if dest.exists():
            skipped += 1; continue
        try:
            fetch_file(session, file_url, dest)   # safe download: size cap, .part file
            ok += 1
            log(f"  [{num}] {dest.name}")
        except Exception as e:
            failed += 1
            log(f"  failed {file_url}: {e}")
        time.sleep(delay)

    progress(num, max(num, 1))
    log(f"Done: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
    return out
