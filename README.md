# Image Downloader

A small desktop app (Windows .exe, or Python) for downloading albums and galleries from supported sites. Pick a site, paste the URL, choose where to save, and go.

## Supported sites

> [!WARNING]
> Some supported sites may contain **NSFW (adult) content**. Use only if you are of legal age in your region.

| Site | Authentication |
|------|----------------|
| [35photo](https://35photo.pro) | None (`cookies.txt` optional, needed for 18+ photos) |
| [4archive](https://4archive.org) | `cookies.txt` required (passes its Cloudflare check) |
| [4chan](https://boards.4chan.org) | None |
| [DeviantArt](https://www.deviantart.com) | `cookies.txt` required |
| [ImageFap](https://www.imagefap.com) | None (`cookies.txt` optional) |
| [Luscious](https://www.luscious.net) | `cookies.txt` required |
| [PornPics](https://www.pornpics.com) | None |

See [docs/supportedsites.md](docs/supportedsites.md) for each site's supported URLs, capabilities and authentication.

## Get the .exe
- Latest build: **Actions** tab → latest "Build Windows exe" run → download the `ImageDownloader-windows` artifact.
- Releases: pushing a tag like `v1.0.0` attaches `ImageDownloader.exe` to a GitHub Release.

Windows may show a SmartScreen warning because the app isn't code-signed. Click **More info → Run anyway**.

## Using the app
1. Choose a site from the dropdown.
2. Paste the album or gallery URL (an example is shown under the box).
3. If the site needs it, choose your `cookies.txt` (see [Authentication](docs/supportedsites.md#authentication)).
4. Choose a save folder (default: `Downloads/image_downloader`) and click **Download**.

Files are saved in `<save folder>/<site>/<album>/`. Files you already have are skipped, so you can stop and re-run an album to resume it.

## Run from source
Requires Python 3.9+ with tkinter.

```
pip install -r requirements.txt
python main.py        # opens the window
```

Command line:

```
python main.py SITE URL [cookies.txt] [-o OUTPUT_DIR] [--delay SECONDS]

python main.py 35photo PORTFOLIO_URL -o downloads
python main.py 4archive THREAD_OR_BOARD_URL cookies.txt -o downloads
python main.py 4chan THREAD_OR_BOARD_URL -o downloads
python main.py DeviantArt GALLERY_URL cookies.txt -o downloads
python main.py ImageFap GALLERY_URL -o downloads
python main.py Luscious ALBUM_URL cookies.txt -o downloads
python main.py PornPics GALLERY_URL -o downloads
```

## Adding a site
1. Copy [`image_downloader/sites/_template.py`](image_downloader/sites/_template.py) to `image_downloader/sites/<name>.py` and fill it in. The main part to write is `list_files()`.
2. Register it in `image_downloader/sites/__init__.py`.
3. Add a row to the table above and to [docs/supportedsites.md](docs/supportedsites.md).

Each site module exposes `NAME`, `URL_HINT`, `NEEDS_COOKIES`, optionally `COOKIES_OPTIONAL`, `is_valid_url(url)` and `download(url, cookies_path, output_dir, delay, log, progress, stop)`.

## Disclaimer
Download only content you have the right to access, and follow each site's terms of service. The authors aren't responsible for how this tool is used.
