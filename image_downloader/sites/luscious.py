"""Luscious.net site module: downloads every file in an album."""
import http.cookiejar
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

API = "https://members.luscious.net/graphql/nobatch/?operationName={}"
ALBUM_RE = re.compile(
    r"^https?://(?:www\.|members\.)?luscious\.net"
    r"/(?:albums|pictures/c/[^/?#]+/album)/(?:[^/?#]*_)?(\d+)")
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".webm"}
MAX_BYTES = 200 * 1024 * 1024  # skip anything bigger than 200 MB

Q_ALBUM = """query AlbumGet($id: ID!) { album { get(id: $id) {
  ... on Album { id title number_of_pictures }
  ... on MutationError { errors { code message } } } } }"""

# The site's API removed PictureInAlbumListInput, so use the older picture.list call.
Q_PICS = """query AlbumListOwnPictures($input: PictureListInput!) {
  picture { list(input: $input) {
    info { has_next_page total_items }
    items { id position url_to_original url_to_video } } } }"""


def gql(session, op, query, variables):
    r = session.post(API.format(op), timeout=30,
                     json={"id": "1", "operationName": op, "query": query, "variables": variables})
    if r.status_code >= 400:
        raise RuntimeError(f"{op} failed: HTTP {r.status_code}\nServer said: {r.text[:1000]}")
    body = r.json()
    if body.get("errors"):
        raise RuntimeError(f"{op} failed: {body['errors']}")
    return body["data"]


def safe_name(s):
    return re.sub(r'[^\w\- .]', "_", s).strip(" .")[:120] or "album"


def is_luscious_host(url):
    host = urlparse(url).hostname or ""
    return urlparse(url).scheme == "https" and (host == "luscious.net" or host.endswith(".luscious.net"))


def fetch_file(session, url, dest):
    with session.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        size = int(r.headers.get("Content-Length") or 0)
        if size > MAX_BYTES:
            raise RuntimeError(f"too large ({size} bytes)")
        tmp = dest.with_suffix(dest.suffix + ".part")
        written = 0
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(65536):
                written += len(chunk)
                if written > MAX_BYTES:
                    f.close(); tmp.unlink(missing_ok=True)
                    raise RuntimeError("too large")
                f.write(chunk)
        tmp.replace(dest)  # only a finished file gets the real name


def download_album(album_url, cookies_path, output_dir, delay=0.5, log=print,
                   progress=lambda done, total: None, stop=None):
    """Download one album. Raises RuntimeError with a readable message on failure."""
    m = ALBUM_RE.match(album_url.strip())
    if not m:
        raise RuntimeError("Not a luscious.net album URL (expected .../albums/title_12345/)")
    album_id = m.group(1)

    jar = http.cookiejar.MozillaCookieJar(cookies_path)
    try:
        jar.load(ignore_discard=True, ignore_expires=True)
    except (OSError, http.cookiejar.LoadError) as e:
        raise RuntimeError(f"Couldn't read cookies file: {e}")

    s = requests.Session()
    s.cookies = jar
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
        "Referer": "https://members.luscious.net/",
    })

    album = gql(s, "AlbumGet", Q_ALBUM, {"id": album_id})["album"]["get"]
    if "errors" in album:
        raise RuntimeError(f"Album not found or no access: {album['errors']}")
    total = album["number_of_pictures"]
    log(f"{album['title']} — {total} files")

    out = Path(output_dir) / safe_name(f"{album['id']} {album['title']}")
    out.mkdir(parents=True, exist_ok=True)

    # No "display": the server no longer accepts "position" as a sort value.
    variables = {"input": {"filters": [{"name": "album_id", "value": album_id}], "page": 1}}
    num = ok = skipped = failed = 0
    while True:
        data = gql(s, "AlbumListOwnPictures", Q_PICS, variables)["picture"]["list"]
        for pic in data["items"]:
            if stop and stop.is_set():
                log(f"Stopped: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
                return out
            num += 1
            progress(num, total)
            url = pic["url_to_video"] or pic["url_to_original"]
            if not url:
                failed += 1; continue
            if url.startswith("//"):
                url = "https:" + url
            ext = Path(urlparse(url).path).suffix.lower()
            if ext not in ALLOWED_EXT or not is_luscious_host(url):
                log(f"  skip {url} (unexpected host or type)"); failed += 1; continue
            dest = out / f"{int(pic.get('position') or num):04d}_{pic['id']}{ext}"  # album order even if the API returns another order
            if dest.exists():
                skipped += 1; continue
            try:
                fetch_file(s, url, dest)
                ok += 1
                log(f"  [{num}/{total}] {dest.name}")
            except Exception as e:
                failed += 1
                log(f"  failed {url}: {e}")
            time.sleep(delay)
        if not data["info"]["has_next_page"]:
            break
        variables["input"]["page"] += 1

    log(f"Done: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
    return out


NAME = "Luscious"
URL_HINT = "https://www.luscious.net/albums/title_12345/"
NEEDS_COOKIES = True


def is_valid_url(url):
    return bool(ALBUM_RE.match(url.strip()))


def download(url, cookies_path, output_dir, delay=0.5, log=print,
             progress=lambda done, total: None, stop=None):
    return download_album(url, cookies_path, output_dir, delay, log, progress, stop)
