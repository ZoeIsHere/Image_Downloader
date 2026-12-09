"""Launcher GUI: pick a site, paste an album URL, download."""
import queue
import sys
import threading
from pathlib import Path

from .sites import SITES


def gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title("Image Downloader")
    root.minsize(660, 460)
    events = queue.Queue()  # worker thread -> UI thread (tkinter isn't thread-safe)
    stop = threading.Event()

    site_v = tk.StringVar(value=next(iter(SITES)))
    url_v = tk.StringVar()
    cookies_v = tk.StringVar()
    out_v = tk.StringVar(value=str(Path.home() / "Downloads" / "image_downloader"))

    frm = ttk.Frame(root, padding=12)
    frm.pack(fill="both", expand=True)
    frm.columnconfigure(1, weight=1)

    ttk.Label(frm, text="Site").grid(row=0, column=0, sticky="w", pady=4)
    site_cb = ttk.Combobox(frm, textvariable=site_v, values=list(SITES), state="readonly")
    site_cb.grid(row=0, column=1, sticky="ew", padx=6)

    ttk.Label(frm, text="URL").grid(row=1, column=0, sticky="w", pady=4)
    ttk.Entry(frm, textvariable=url_v).grid(row=1, column=1, sticky="ew", padx=6)
    hint = ttk.Label(frm, foreground="gray")
    hint.grid(row=2, column=1, sticky="w", padx=6)

    cookies_lbl = ttk.Label(frm, text="cookies.txt")
    cookies_entry = ttk.Entry(frm, textvariable=cookies_v)
    cookies_btn = ttk.Button(frm, text="Browse…", command=lambda: cookies_v.set(
        filedialog.askopenfilename(title="Choose cookies.txt",
                                   filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        or cookies_v.get()))
    cookies_lbl.grid(row=3, column=0, sticky="w", pady=4)
    cookies_entry.grid(row=3, column=1, sticky="ew", padx=6)
    cookies_btn.grid(row=3, column=2)

    ttk.Label(frm, text="Save to").grid(row=4, column=0, sticky="w", pady=4)
    ttk.Entry(frm, textvariable=out_v).grid(row=4, column=1, sticky="ew", padx=6)
    ttk.Button(frm, text="Browse…", command=lambda: out_v.set(
        filedialog.askdirectory(title="Choose download folder") or out_v.get())
    ).grid(row=4, column=2)

    btns = ttk.Frame(frm)
    btns.grid(row=5, column=0, columnspan=3, sticky="w", pady=8)
    start_b = ttk.Button(btns, text="Download")
    stop_b = ttk.Button(btns, text="Stop", state="disabled", command=stop.set)
    start_b.pack(side="left"); stop_b.pack(side="left", padx=6)

    bar = ttk.Progressbar(frm, mode="determinate")
    bar.grid(row=6, column=0, columnspan=3, sticky="ew")
    status = ttk.Label(frm, text="Ready")
    status.grid(row=7, column=0, columnspan=3, sticky="w", pady=(4, 0))

    logbox = tk.Text(frm, height=12, state="disabled", wrap="none")
    logbox.grid(row=8, column=0, columnspan=3, sticky="nsew", pady=(6, 0))
    frm.rowconfigure(8, weight=1)

    def on_site(*_):
        site = SITES[site_v.get()]
        hint.config(text=f"e.g. {site.URL_HINT}")
        uses_cookies = site.NEEDS_COOKIES or getattr(site, "COOKIES_OPTIONAL", False)
        cookies_lbl.config(text="cookies.txt" if site.NEEDS_COOKIES else "cookies.txt (optional)")
        for w in (cookies_lbl, cookies_entry, cookies_btn):
            (w.grid if uses_cookies else w.grid_remove)()

    site_cb.bind("<<ComboboxSelected>>", on_site)
    on_site()

    def worker(site, url, cookies, out):
        try:
            site.download(url, cookies, out,
                          log=lambda m: events.put(("log", m)),
                          progress=lambda d, t: events.put(("progress", (d, t))),
                          stop=stop)
            events.put(("done", None))
        except Exception as e:
            events.put(("error", str(e)))

    def start():
        site = SITES[site_v.get()]
        url, cookies, out = url_v.get().strip(), cookies_v.get().strip(), out_v.get().strip()
        if not site.is_valid_url(url):
            return messagebox.showerror("URL", f"Paste a {site.NAME} URL, like\n{site.URL_HINT}")
        if (site.NEEDS_COOKIES or cookies) and not Path(cookies).is_file():
            return messagebox.showerror("cookies.txt", "Choose your cookies.txt file.")
        if not site.NEEDS_COOKIES and not getattr(site, "COOKIES_OPTIONAL", False):
            cookies = ""
        if not out:
            return messagebox.showerror("Save to", "Choose a folder to save into.")
        stop.clear()
        start_b.config(state="disabled"); stop_b.config(state="normal")
        bar["value"] = 0; status.config(text="Starting…")
        threading.Thread(target=worker, args=(site, url, cookies, out), daemon=True).start()

    start_b.config(command=start)

    def poll():
        while not events.empty():
            kind, val = events.get()
            if kind == "log":
                logbox.config(state="normal"); logbox.insert("end", val + "\n")
                logbox.see("end"); logbox.config(state="disabled")
                status.config(text=val.strip()[:100])
            elif kind == "progress":
                done, total = val
                bar["maximum"] = max(total, 1); bar["value"] = done
            else:
                start_b.config(state="normal"); stop_b.config(state="disabled")
                if kind == "error":
                    status.config(text="Failed")
                    messagebox.showerror("Download failed", val)
        root.after(100, poll)

    poll()
    root.mainloop()


def cli(argv):
    import argparse
    ap = argparse.ArgumentParser(description="Image Downloader")
    ap.add_argument("site", choices=list(SITES))
    ap.add_argument("url")
    ap.add_argument("cookies", nargs="?", help="Netscape-format cookies.txt (if the site needs it)")
    ap.add_argument("-o", "--output", default="downloads")
    ap.add_argument("--delay", type=float, default=0.5, help="seconds between downloads")
    a = ap.parse_args(argv)
    try:
        SITES[a.site].download(a.url, a.cookies, a.output, a.delay)
    except RuntimeError as e:
        sys.exit(str(e))


def main():
    if len(sys.argv) == 1:  # no arguments (or double-clicked): open the window
        return gui()
    cli(sys.argv[1:])
