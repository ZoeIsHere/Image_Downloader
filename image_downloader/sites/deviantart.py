"""DeviantArt site module: gallery, gallery folder, scraps, favourites or a single deviation.

Supported URLs:
    https://www.deviantart.com/USER                     (whole gallery)
    https://www.deviantart.com/USER/gallery/all
    https://www.deviantart.com/USER/gallery/12345678/folder-name
    https://www.deviantart.com/USER/gallery/scraps
    https://www.deviantart.com/USER/favourites[/12345678/name]
    https://www.deviantart.com/USER/art/title-123456789
"""
import http.cookiejar
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

from .common import fetch_file, safe_name

ROOT = "https://www.deviantart.com"
URL_RE = re.compile(
    r"^https?://(?:www\.)?deviantart\.com/([\w-]+)"
    r"(?:/(gallery|favourites|art)(?:/([^/?#]+)(?:/[^/?#]+)?)?)?/?(?:[?#].*)?$", re.I)
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".mp4", ".webm"}
ALLOWED_HOSTS = ("deviantart.com", "deviantart.net", "wixmp.com")


def is_da_host(url):
    p = urlparse(url)
    host = p.hostname or ""
    return p.scheme == "https" and any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS)


class Api:
    """DeviantArt's own web endpoints (what the site's pages call), authenticated by your cookies."""

    def __init__(self, cookies_path):
        jar = http.cookiejar.MozillaCookieJar(cookies_path)
        try:
            jar.load(ignore_discard=True, ignore_expires=True)
        except (OSError, http.cookiejar.LoadError) as e:
            raise RuntimeError(f"Couldn't read cookies file: {e}")
        self.s = requests.Session()
        self.s.cookies = jar
        self.s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
            "Referer": ROOT + "/",
        })
        page = self.get(ROOT + "/").text
        m = re.search(r"window\.__CSRF_TOKEN__ = '([^']+)'", page)
        if not m:
            raise RuntimeError("Couldn't get a session token from deviantart.com "
                               "(cookies expired, or the site blocked the request).")
        self.csrf = m.group(1)

    def get(self, url, **kw):
        for attempt in range(5):
            r = self.s.get(url, timeout=30, **kw)
            if r.status_code != 429:
                break
            time.sleep(10 * (attempt + 1))  # rate limited: back off and retry
        if r.status_code >= 400:
            raise RuntimeError(f"HTTP {r.status_code} for {urlparse(url).path}\nServer said: {r.text[:500]}")
        return r

    def call(self, endpoint, params):
        return self.get(ROOT + "/_puppy/" + endpoint, params={**params, "csrf_token": self.csrf}).json()

    def paginate(self, params):
        params = {**params, "offset": 0, "limit": 24}
        while True:
            data = self.call("dashared/gallection/contents", params)
            for obj in data.get("results") or []:
                yield obj.get("deviation", obj)
            if not data.get("hasMore"):
                return
            if data.get("nextCursor"):
                params.pop("offset", None)
                params["cursor"] = data["nextCursor"]
            else:
                params["offset"] = data.get("nextOffset") or params["offset"] + params["limit"]

    def single(self, user, slug):
        dev_id = slug.rsplit("-", 1)[-1]
        data = self.call("dadeviation/init", {"deviationid": dev_id, "username": user,
                                              "type": "art", "include_session": "false"})
        if "deviation" not in data:
            raise RuntimeError(f"Deviation not found or no access: {data}")
        return data["deviation"]


def best_url(dev):
    """Best file URL for a deviation, or None if it has no image/video."""
    media = dev.get("media") or {}
    types = {t.get("t"): t for t in media.get("types") or []}
    videos = [t for t in media.get("types") or [] if t.get("t") == "video" and t.get("b")]
    if videos:
        return max(videos, key=lambda t: t.get("h", 0))["b"]
    base, full = media.get("baseUri"), types.get("fullview")
    if not base or not full:
        return None  # literature/journals have no file
    tokens = media.get("token") or []
    if not tokens:
        return base  # public original
    if len(tokens) > 1:
        return f"{base}?token={tokens[-1]}"  # second token unlocks the original file
    path = (full.get("c") or "").replace("<prettyName>", media.get("prettyName", ""))
    path = path.replace(",q_75", ",q_100")  # ask for full JPEG quality instead of 75
    return f"{base}{path}?token={tokens[0]}"


def download_gallery(url, cookies_path, output_dir, delay=0.5, log=print,
                     progress=lambda done, total: None, stop=None):
    m = URL_RE.match(url.strip())
    if not m:
        raise RuntimeError("Not a supported DeviantArt URL (gallery, folder, scraps, favourites or /art/ page).")
    user, kind, sub = m.group(1), (m.group(2) or "gallery").lower(), m.group(3)

    api = Api(cookies_path)

    if kind == "art":
        if not sub:
            raise RuntimeError("That /art/ URL is missing the deviation name.")
        devs, label, total = [api.single(user, sub)], "art", 1
    else:
        params = {"username": user, "type": "collection" if kind == "favourites" else "gallery"}
        if sub and sub.lower() == "scraps":
            params["scraps_folder"] = "true"
        elif sub and sub.isdigit():
            params["folderid"] = sub
        else:
            params["all_folder"] = "true"
        label = kind if not sub else f"{kind} {sub}"
        devs, total = api.paginate(params), 0  # total unknown until the end

    out = Path(output_dir) / safe_name(user) / safe_name(label)
    out.mkdir(parents=True, exist_ok=True)
    log(f"{user} — {label}")

    num = ok = skipped = failed = 0
    for dev in devs:
        if stop and stop.is_set():
            log(f"Stopped: {ok} downloaded, {skipped} already there, {failed} failed -> {out}")
            return out
        num += 1
        progress(num, max(total, num + 1))
        title = dev.get("title") or "untitled"
        file_url = best_url(dev)
        if not file_url:
            log(f"  skip '{title}' (no image or video)"); skipped += 1; continue
        ext = Path(urlparse(file_url).path).suffix.lower()
        if ext not in ALLOWED_EXT or not is_da_host(file_url):
            log(f"  skip '{title}' (unexpected host or type)"); failed += 1; continue
        dest = out / f"{safe_name(title)[:80]}_{dev.get('deviationId')}{ext}"
        if dest.exists():
            skipped += 1; continue
        try:
            fetch_file(api.s, file_url, dest)
            ok += 1
            log(f"  [{num}] {dest.name}")
        except Exception as e:
            failed += 1
            log(f"  failed '{title}': {e}")
        time.sleep(delay)

    progress(num, max(num, 1))
    log(f"Done: {ok} downloaded, {skipped} skipped/already there, {failed} failed -> {out}")
    return out


NAME = "DeviantArt"
URL_HINT = "https://www.deviantart.com/USER/gallery/all"
NEEDS_COOKIES = True


def is_valid_url(url):
    return bool(URL_RE.match(url.strip()))


def download(url, cookies_path, output_dir, delay=0.5, log=print,
             progress=lambda done, total: None, stop=None):
    return download_gallery(url, cookies_path, output_dir, delay, log, progress, stop)
