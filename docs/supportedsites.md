# Supported Sites

> [!WARNING]
> **Some supported sites host NSFW (adult) content.** You must be of legal age in your region to use them. Only download content you are allowed to access, and respect each site's terms of service and the rights of the creators.

| Site | URL | Capabilities | Authentication |
|------|-----|--------------|----------------|
| Luscious | https://www.luscious.net | Full album download (images, GIFs and videos); keeps album order; skips files already downloaded, so a stopped download can be resumed | `cookies.txt` required (Netscape format, exported from your logged-in browser) |
| DeviantArt | https://www.deviantart.com | Whole gallery, a gallery folder, scraps, favourites (or a favourites folder) or a single deviation; images, GIFs and videos at the best quality available; skips files already downloaded; waits and retries when rate limited. Text-only posts (journals, literature) are skipped | `cookies.txt` required (Netscape format, exported from your logged-in browser) |
| ImageFap | https://www.imagefap.com | A whole gallery or a single photo; full-size images; skips files already downloaded. Downloads run slower (at least 1 second per file) because ImageFap shows a human check to fast clients | None for public galleries. `cookies.txt` is optional: if ImageFap shows a human check, pass it in your browser, export fresh cookies and select the file |

## Authentication

**`cookies.txt`**: export your cookies while logged in to the site (or, for ImageFap, after passing its human check) using a browser extension (for example "Get cookies.txt LOCALLY"), then choose the file in the app. Treat this file like a password and never share it or commit it to Git.

## Requesting a site

Open an issue on GitHub with the site name and an example album URL. See the README for how to add a site yourself.
