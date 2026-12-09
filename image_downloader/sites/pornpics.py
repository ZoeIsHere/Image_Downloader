"""PornPics: download a gallery.

Supported URLs:
    https://www.pornpics.com/galleries/title-12345678/
    (language prefixes like /de/galleries/... work too)
"""
import html
import http.cookiejar
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

from .common import fetch_file, safe_name

# ---- 1. Site info (shown in the GUI) -------------------------------------
NAME = "PornPics"
URL_HINT = "https://www.pornpics.com/galleries/title-12345678/"
NEEDS_COOKIES = False  # galleries are public

ROOT = "https://www.pornpics.com"
URL_RE = re.compile(r"^https?://(?:www\.)?pornpics\.com(?:/\w\w)?/galleries/((?:[^/?#]+-)?(\d+))")
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
ALLOWED_HOSTS = ("pornpics.com",)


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
        "Referer": ROOT + "/",
    })
    if cookies_path:
        jar = http.cookiejar.MozillaCookieJar(cookies_path)
        try:
            jar.load(ignore_discard=True, ignore_expires=True)
        except (OSError, http.cookiejar.LoadError) as e:
            raise RuntimeError(f"Couldn't read cookies file: {e}")
        s.cookies = jar
    return s


def gallery_page(session, url):
    """(gallery id, title, [full-size image urls]) — the whole gallery is on one page."""
    slug, gid = URL_RE.match(url.strip()).groups()
    r = session.get(f"{ROOT}/galleries/{slug}/", timeout=30)
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: gallery not found or removed.")
    page = r.text
    title = re.search(r"<h1>([^<]*)", page)
    links = [html.unescape(u) for u in re.findall(r"class='rel-link' href='([^']+)'", page)]
    if not links:
        raise RuntimeError("No images found on that gallery page (the site layout may have changed).")
    return gid, html.unescape(title.group(1)).strip() if title else gid, links


def list_files(session, url):
    """Yield (name, file_url) for every picture."""
    for link in gallery_page(session, url)[2]:
        yield Path(urlparse(link).path).stem, link


# ---- 2. The entry point the app calls ------------------------------------
def download(url, cookies_path, output_dir, delay=0.5, log=print,
             progress=lambda done, total: None, stop=None):
    if not is_valid_url(url):
        raise RuntimeError(f"Not a supported {NAME} URL (expected something like {URL_HINT})")
    session = make_session(cookies_path)

    gid, title, links = gallery_page(session, url)
    total = len(links)
    log(f"{title} — {total} pictures")
    out = Path(output_dir) / safe_name(NAME) / safe_name(f"{gid} {title}")
    out.mkdir(parents=True, exist_ok=True)

    num = ok = skipped = failed = 0
    for file_url in links:
        if stop and stop.is_set():
            log(f"Stopped: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
            return out
        num += 1
        progress(num, total)
        name = Path(urlparse(file_url).path).stem
        ext = Path(urlparse(file_url).path).suffix.lower()
        if ext not in ALLOWED_EXT or not is_allowed_host(file_url):
            log(f"  skip {urlparse(file_url).hostname}{urlparse(file_url).path} (unexpected host or type)")
            failed += 1; continue
        dest = out / f"{num:04d}_{safe_name(name)[:80]}{ext}"
        if dest.exists():
            skipped += 1; continue
        try:
            fetch_file(session, file_url, dest)   # safe download: size cap, .part file
            ok += 1
            log(f"  [{num}/{total}] {dest.name}")
        except Exception as e:
            failed += 1
            log(f"  failed {dest.name}: {e}")
        time.sleep(delay)

    log(f"Done: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
    return out
