"""Site registry. To add a site: create sites/<name>.py exposing
NAME, URL_HINT, NEEDS_COOKIES, is_valid_url(url) and
download(url, cookies_path, output_dir, delay, log, progress, stop),
then add it to SITES below."""
from . import deviantart, fourarchive, imagefap, luscious, photo35, pornpics

SITES = {m.NAME: m for m in (luscious, deviantart, imagefap, pornpics, photo35, fourarchive)}
