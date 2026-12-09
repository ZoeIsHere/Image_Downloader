"""ImageFap: download a gallery or a single photo.

Supported URLs:
    https://www.imagefap.com/gallery/12345678   (also /pictures/12345678/... and gallery.php?gid=)
    https://www.imagefap.com/photo/123456789/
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
NAME = "ImageFap"
URL_HINT = "https://www.imagefap.com/gallery/12345678"
NEEDS_COOKIES = False  # public galleries work without cookies
COOKIES_OPTIONAL = True  # show the cookies.txt picker anyway: it helps if you hit the human check

ROOT = "https://www.imagefap.com"
URL_RE = re.compile(
    r"^https?://(?:www\.|beta\.)?imagefap\.com/"
    r"(?:(?:gallery\.php\?gid=|gallery/|pictures/)(\d+)|photo/(\d+))")
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
ALLOWED_HOSTS = ("imagefap.com", "fapcdn.com")
PAGE_DELAY = 2.0  # ImageFap throttles fast clients with a human-verification page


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


def get_page(session, url, **kw):
    r = session.get(url, timeout=30, **kw)
    if r.url.rstrip("/").endswith("/human-verification"):
        raise RuntimeError("ImageFap is asking for a human check. Open imagefap.com in your browser, "
                           "pass the check, export fresh cookies.txt, pick it here, and try again.")
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code} for {urlparse(url).path}")
    return r.text


def gallery_info(session, gid):
    """(title, first image id, picture count) from the gallery page."""
    page = get_page(session, f"{ROOT}/gallery/{gid}")
    title = re.search(r"<title>([^<]*)", page)
    first = re.search(r'id="img_ed_(\d+)"', page)
    count = re.search(r" 1 of (\d+) pics\"", page)
    if not first:
        raise RuntimeError("Gallery not found, empty, or private.")
    return (html.unescape(title.group(1)).strip() if title else gid,
            first.group(1), int(count.group(1)) if count else 0)


def list_files(session, url):
    """Yield (name, file_url) for every picture."""
    gid, photo_id = URL_RE.match(url.strip()).groups()

    if photo_id:
        page = get_page(session, f"{ROOT}/photo/{photo_id}/")
        m = re.search(r'original="([^"]+)"', page)
        if not m:
            raise RuntimeError("Couldn't find the full-size image on that photo page.")
        yield photo_id, html.unescape(m.group(1))
        return

    _, first_id, total = gallery_info(session, gid)
    # The photo viewer's "partial" view returns the full-size links in batches.
    photo_url = f"{ROOT}/photo/{first_id}/"
    params = {"gid": gid, "idx": 0, "partial": "true"}
    headers = {"X-Requested-With": "XMLHttpRequest",
               "Referer": f"{photo_url}?pgid=&gid={first_id}&page=0"}
    seen = set()
    while True:
        batch = re.findall(r'<a href="([^"]+)"', get_page(session, photo_url, params=params, headers=headers))
        for link in batch:
            link = html.unescape(link)
            name = Path(urlparse(link).path).stem
            if name not in seen:
                seen.add(name)
                yield name, link
        if not batch or (len(batch) < 24 and len(seen) >= total):
            return
        params["idx"] += len(batch)
        time.sleep(PAGE_DELAY)


# ---- 2. The entry point the app calls ------------------------------------
def download(url, cookies_path, output_dir, delay=0.5, log=print,
             progress=lambda done, total: None, stop=None):
    if not is_valid_url(url):
        raise RuntimeError(f"Not a supported {NAME} URL (expected something like {URL_HINT})")
    session = make_session(cookies_path)

    gid, photo_id = URL_RE.match(url.strip()).groups()
    if gid:
        title, _, total = gallery_info(session, gid)
        folder = f"{gid} {title}"
        log(f"{title} — {total or '?'} pictures")
    else:
        folder, total = "photos", 1
    out = Path(output_dir) / safe_name(NAME) / safe_name(folder)
    out.mkdir(parents=True, exist_ok=True)

    delay = max(delay, 1.0)  # slower than this trips ImageFap's human check
    num = ok = skipped = failed = 0
    for name, file_url in list_files(session, url):
        if stop and stop.is_set():
            log(f"Stopped: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
            return out
        num += 1
        progress(num, max(total, num + 1))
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
            log(f"  [{num}/{total or '?'}] {dest.name}")
        except Exception as e:
            failed += 1
            log(f"  failed {dest.name}: {e}")
        time.sleep(delay)

    progress(num, max(num, 1))
    log(f"Done: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
    return out
