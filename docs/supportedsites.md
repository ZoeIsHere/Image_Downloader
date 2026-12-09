# Supported Sites

> [!WARNING]
> **Some supported sites host NSFW (adult) content.** You must be of legal age in your region to use them. Only download content you are allowed to access, and respect each site's terms of service and the rights of the creators.

| Site | URL | Capabilities | Authentication |
|------|-----|--------------|----------------|
| 35photo | https://35photo.pro | A photographer's whole portfolio, a single photo or series, all photos under a tag, or a whole genre (popular or newest, which can be very large); full-size images; series photos are saved individually; skips files already downloaded. Photos are named with their photo ID, so re-running a portfolio only downloads new uploads | None for regular photos. `cookies.txt` is optional but required for 18+ photos: use cookies from an account with the adult filter turned off, otherwise those photos are skipped and noted in the log |
| 4archive | https://4archive.org | A single thread, or a whole board (newest page first, or starting from a page number); images and WebM/MP4 videos; files are named by board, thread, post number and original filename; skips files already downloaded. Old images hosted on 4chan are often gone and will show as failed | `cookies.txt` required: 4archive sits behind a Cloudflare "verify you are human" check (see below) |
| 4chan | https://boards.4chan.org | A single thread, all live threads on a board, or a board's archive (newest first); images, GIFs, WebM/MP4 videos and PDFs; files are named by board, thread, post number and original filename; skips files already downloaded. Uses 4chan's public read-only API, limited to one request per second, so whole boards are slow. Pruned or deleted threads and files are skipped | None |
| DeviantArt | https://www.deviantart.com | Whole gallery, a gallery folder, scraps, favourites (or a favourites folder) or a single deviation; images, GIFs and videos at the best quality available; skips files already downloaded; waits and retries when rate limited. Text-only posts (journals, literature) are skipped | `cookies.txt` required (Netscape format, exported from your logged-in browser) |
| ImageFap | https://www.imagefap.com | A whole gallery or a single photo; full-size images; skips files already downloaded. Downloads run slower (at least 1 second per file) because ImageFap shows a human check to fast clients | None for public galleries. `cookies.txt` is optional: if ImageFap shows a human check, pass it in your browser, export fresh cookies and select the file |
| Luscious | https://www.luscious.net | Full album download (images, GIFs and videos); keeps album order; skips files already downloaded, so a stopped download can be resumed | `cookies.txt` required (Netscape format, exported from your logged-in browser) |
| PornPics | https://www.pornpics.com | A whole gallery (language-prefixed URLs such as `/de/galleries/...` also work); full-size images; skips files already downloaded | None (public galleries) |

## Supported URL formats

| Site | Examples |
|------|----------|
| 35photo | `https://35photo.pro/username/` (whole portfolio)<br>`https://35photo.pro/username/photo_123/` (single photo or series)<br>`https://35photo.pro/tags/name/`<br>`https://35photo.pro/genre_99/` (popular) or `https://35photo.pro/genre_99/new/` (newest) |
| 4archive | `https://4archive.org/board/g/thread/12345678` (one thread)<br>`https://4archive.org/board/g/` (whole board)<br>`https://4archive.org/board/g/3` (board, starting from page 3) |
| 4chan | `https://boards.4chan.org/g/thread/12345678` (one thread)<br>`https://boards.4chan.org/g/` (live threads on a board)<br>`https://boards.4chan.org/g/archive` (a board's archive) |
| DeviantArt | `https://www.deviantart.com/USER` (whole gallery)<br>`https://www.deviantart.com/USER/gallery/all`<br>`https://www.deviantart.com/USER/gallery/12345678/folder-name`<br>`https://www.deviantart.com/USER/gallery/scraps`<br>`https://www.deviantart.com/USER/favourites`<br>`https://www.deviantart.com/USER/art/title-123456789` |
| ImageFap | `https://www.imagefap.com/gallery/12345678` (also `/pictures/12345678/...`)<br>`https://www.imagefap.com/photo/123456789/` |
| Luscious | `https://www.luscious.net/albums/title_12345/` |
| PornPics | `https://www.pornpics.com/galleries/title-12345678/` |

## Authentication

**None**: public content, nothing to set up.

**`cookies.txt`**: export your cookies while logged in to the site (for ImageFap, after passing its human check; for 35photo, from an account with the adult filter off) using a browser extension (for example "Get cookies.txt LOCALLY"), then choose the file in the app. Treat this file like a password and never share it or commit it to Git.

### 4archive and Cloudflare

This app does not bypass Cloudflare. Open 4archive.org in your browser, pass the "verify you are human" check, then export that browser's `cookies.txt` (it contains the `cf_clearance` cookie) and choose it in the app. Cloudflare ties that cookie to your browser's user agent, and the app sends a Firefox 133 one. If the check keeps coming back, set `USER_AGENT` in `image_downloader/sites/fourarchive.py` to your browser's exact user agent (this needs running from source, not the .exe). Pass the check again if the cookie expires.

## Requesting a site

Open an issue on GitHub with the site name and an example URL. To add one yourself, see [Adding a site](../README.md#adding-a-site) in the README.
