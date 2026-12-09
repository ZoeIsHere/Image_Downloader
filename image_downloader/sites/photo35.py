"""35photo.pro: user portfolios, single photos/series, tag listings, and genres.

Supported URLs:
    https://35photo.pro/username/            (whole portfolio)
    https://35photo.pro/username/photo_123/  (or https://35photo.pro/photo_123/)
    https://35photo.pro/tags/name/
    https://35photo.pro/genre_99/            (popular)  or  .../genre_99/new/  (newest)
"""
import http.cookiejar
import re
import time
from pathlib import Path
from urllib.parse import urlparse, quote, unquote

import requests

from .common import fetch_file, safe_name

# ---- 1. Site info (shown in the GUI) -------------------------------------
NAME = "35photo"
URL_HINT = "https://35photo.pro/username/"
NEEDS_COOKIES = False   # public photos work without cookies
COOKIES_OPTIONAL = True  # show the cookies.txt picker: needed for 18+ photos

ROOT = "https://35photo.pro"
API = "https://api.35photo.pro/"
_BASE = r"^https?://(?:[a-z0-9-]+\.)?35photo\.pro/"
PHOTO_RE = re.compile(_BASE + r"(?:[^/?#]+/)?photo_(\d+)")
TAG_RE = re.compile(_BASE + r"tags/([^/?#]+)")
GENRE_RE = re.compile(_BASE + r"genre_(\d+)/?(new/?)?(?:[?#].*)?$")
_RESERVED = r"(?!photo_|genre_|(?:genre|tags|rating|reg|search|pages|ps|items|photographers|show_block)\b)"
USER_RE = re.compile(_BASE + _RESERVED + r"([A-Za-z0-9_.-]+)/?(?:[?#].*)?$")
ID_RE = re.compile(r"/photo_(\d+)/")

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
ALLOWED_HOSTS = ("35photo.pro",)   # covers c1.35photo.pro etc.
MAX_PAGES = 2000                   # hard stop on runaway pagination


def is_valid_url(url):
    url = url.strip()
    return bool(PHOTO_RE.match(url) or TAG_RE.match(url) or GENRE_RE.match(url) or USER_RE.match(url))


def is_allowed_host(url):
    p = urlparse(url)
    host = p.hostname or ""
    return p.scheme == "https" and any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)


def make_session(cookies_path):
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


def _get(session, url, **kw):
    try:
        r = session.get(url, timeout=30, **kw)
        r.raise_for_status()
        return r
    except requests.RequestException as e:
        raise RuntimeError(f"Request to {urlparse(url).hostname} failed: {e}")


def _json(resp):
    try:
        return resp.json()
    except ValueError:
        raise RuntimeError(f"{urlparse(resp.url).hostname} returned something that isn't JSON")


def _photo_data(session, pid):
    """Returns (info dict or None, API response code)."""
    resp = _json(_get(session, API, params={"method": "photo.getData", "photoId": pid}))
    data = resp.get("data") if isinstance(resp, dict) else None
    info = data.get(str(pid)) if isinstance(data, dict) else None
    return info, (resp.get("response") if isinstance(resp, dict) else None)


def _new_ids(html, seen):
    new = [i for i in dict.fromkeys(ID_RE.findall(html or "")) if i not in seen]
    seen.update(new)
    return new


def _user_ids(session, login):
    page = _get(session, f"{ROOT}/{login}/").text
    m = re.search(r"/user_(\d+)\.xml", page)
    if m:
        uid = m[1]
    else:   # fallback: ask the API who owns one of the photos on the page
        m = re.search(rf"/{re.escape(login)}/photo_(\d+)/", page)
        info = _photo_data(session, m[1])[0] if m else None
        if not info:
            raise RuntimeError(f"Couldn't find user '{login}' (or they have no photos)")
        uid = info["user_id"]

    yield from _paginate(session, {"page": "photoUser", "user_id": uid}, "999999999", set())


def _paginate(session, params, last, seen):
    """The site's "load more" feed: each answer gives the ID to continue from."""
    for _ in range(MAX_PAGES):
        d = _json(_get(session, f"{ROOT}/show_block.php",
                       headers={"X-Requested-With": "XMLHttpRequest"},
                       params={"type": "getNextPageData", **params, "lastId": last}))
        new = _new_ids(d.get("data"), seen)
        if not new:
            return
        yield from new
        last = d.get("lastId")
        if not last:
            return


def _genre_ids(session, gid, new_only):
    page = _get(session, f"{ROOT}/genre_{gid}/" + ("new/" if new_only else "")).text
    # grid cards link with #actual; other links on the page (sidebar etc.) don't
    ids = list(dict.fromkeys(re.findall(r"/photo_(\d+)/#actual", page)))
    if not ids:
        raise RuntimeError(f"Couldn't find any photos on genre {gid}")
    seen = set(ids)
    yield from ids
    yield from _paginate(session, {"page": "genre", "community_id": gid,
                                   "photo_rating": "0" if new_only else "50"},
                         min(ids, key=int), seen)


def _tag_ids(session, tag):
    tag = quote(unquote(tag), safe="")
    seen = set()
    for n in range(1, MAX_PAGES + 1):
        page = _get(session, f"{ROOT}/tags/{tag}/" + (f"list_{n}/" if n > 1 else "")).text
        new = _new_ids(page, seen)
        if not new:   # past the last page (or redirected back to page 1)
            return
        yield from new


def _photo_files(session, pid, log):
    info, code = _photo_data(session, pid)
    if not info:
        why = {403: "18+ photo: use cookies from an account with the adult filter off",
               400: "photo not found"}.get(code, f"API answered {code}")
        log(f"  skip photo {pid}: {why}")
        return
    name = info.get("photo_name") or ""
    series = info.get("series") or []
    if series:
        for i, s in enumerate(series, 1):
            yield f"{pid}_{i:02d}_{s.get('title') or name}", s.get("src", "")
    else:
        yield f"{pid}_{name}", info.get("src", "")


def list_files(session, url, log=print):
    """Yield (title, file_url). Titles start with the photo ID so names stay stable across runs."""
    url = url.strip()
    if m := PHOTO_RE.match(url):
        ids = [m[1]]
    elif m := TAG_RE.match(url):
        ids = _tag_ids(session, m[1])
    elif m := GENRE_RE.match(url):
        ids = _genre_ids(session, m[1], bool(m[2]))
    else:
        ids = _user_ids(session, USER_RE.match(url)[1])
    for pid in ids:
        yield from _photo_files(session, pid, log)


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
        # no running-number prefix: the photo ID in the title keeps names stable when new uploads appear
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
        time.sleep(delay)   # also paces the per-photo API calls

    progress(num, max(num, 1))
    log(f"Done: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
    return out
