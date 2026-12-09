# Image Downloader

A small Windows/desktop app for downloading albums from supported sites. Pick a site, paste the album or gallery URL, choose where to save, and go.

## Supported sites

> [!WARNING]
> Some supported sites may contain **NSFW (adult) content**. Use only if you are of legal age in your region.

| Site | Authentication |
|------|----------------|
| [Luscious](https://www.luscious.net) | `cookies.txt` required |
| [DeviantArt](https://www.deviantart.com) | `cookies.txt` required |
| [ImageFap](https://www.imagefap.com) | None (`cookies.txt` optional) |

See [docs/supportedsites.md](docs/supportedsites.md) for full details on each site's capabilities and authentication.

## Get the .exe
- Latest build: **Actions** tab → latest "Build Windows exe" run → download the `ImageDownloader-windows` artifact.
- Releases: pushing a tag like `v1.0.0` attaches `ImageDownloader.exe` to a GitHub Release.

## Run from source
```
pip install -r requirements.txt
python main.py                      # opens the window
python main.py Luscious ALBUM_URL cookies.txt -o downloads
python main.py DeviantArt GALLERY_URL cookies.txt -o downloads   # command line
```

## Adding a site
Create `image_downloader/sites/<name>.py` exposing `NAME`, `URL_HINT`, `NEEDS_COOKIES`, `is_valid_url(url)` and `download(url, cookies_path, output_dir, delay, log, progress, stop)`, then register it in `image_downloader/sites/__init__.py`.
