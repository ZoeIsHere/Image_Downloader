"""Helpers shared by all site modules."""
import re

MAX_BYTES = 200 * 1024 * 1024  # skip anything bigger than 200 MB


def safe_name(s):
    return re.sub(r'[^\w\- .]', "_", s).strip(" .")[:120] or "album"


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
