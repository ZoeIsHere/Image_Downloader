"""Site registry. To add a site: copy sites/_template.py, fill it in, import it
below and add it to the tuple. The dropdown lists sites in alphabetical order."""
from . import deviantart, fourarchive, fourchan, imagefap, luscious, photo35, pornpics

SITES = dict(sorted(((m.NAME, m) for m in (
    deviantart, fourarchive, fourchan, imagefap, luscious, photo35, pornpics)),
    key=lambda kv: kv[0].lower()))
