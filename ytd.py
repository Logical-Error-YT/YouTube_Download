#!/usr/bin/env python3
"""
YouTube Downloader - A feature-rich GUI application for downloading YouTube videos
Requires: yt-dlp, tkinter (built-in), pillow, requests
Install dependencies: pip install yt-dlp pillow requests
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import os
import sys
import subprocess
import re
from pathlib import Path
import time

# ─────────────────────────────────────────
# Dependency Check & Auto-Install
# ─────────────────────────────────────────
def check_and_install(package, import_name=None):
    import_name = import_name or package
    try:
        __import__(import_name)
    except ImportError:
        print(f"Installing {package}...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", package, "-q"])

check_and_install("yt-dlp", "yt_dlp")
check_and_install("Pillow", "PIL")
check_and_install("requests")

import yt_dlp
import requests
try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# ─────────────────────────────────────────
# Color Palette & Fonts
# ─────────────────────────────────────────
COLORS = {
    "bg":          "#0f0f0f",
    "surface":     "#1a1a1a",
    "surface2":    "#242424",
    "border":      "#2e2e2e",
    "accent":      "#ff0000",
    "accent_dark": "#cc0000",
    "text":        "#f1f1f1",
    "text_dim":    "#aaaaaa",
    "text_muted":  "#666666",
    "success":     "#00c853",
    "warning":     "#ffab00",
    "error":       "#ff1744",
    "progress_bg": "#2e2e2e",
    "white":       "#ffffff",
}

FONT_TITLE = ("Segoe UI", 22, "bold")
FONT_HEAD  = ("Segoe UI", 12, "bold")
FONT_BODY  = ("Segoe UI", 10)
FONT_SMALL = ("Segoe UI", 9)
FONT_MONO  = ("Consolas", 9)
FONT_LARGE = ("Segoe UI", 14, "bold")

# ─────────────────────────────────────────
# Utilities
# ─────────────────────────────────────────
def human_size(n):
    if n is None:
        return "?"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"

def sanitize(name, max_len=60):
    name = re.sub(r'[\\/*?:"<>|]', "", name)
    return name[:max_len] if len(name) > max_len else name

# ─────────────────────────────────────────
# YDL Logger
# ─────────────────────────────────────────
class _YDLLogger:
    def __init__(self, log_fn):
        self._log = log_fn

    def debug(self, msg):
        if msg.startswith("[debug]"):
            return
        self._log(msg, "info")

    def info(self, msg):
        self._log(msg, "info")

    def warning(self, msg):
        self._log(msg, "warning")

    def error(self, msg):
        self._log(msg, "error")

# ─────────────────────────────────────────
# Main Application
# ─────────────────────────────────────────
class YTDownloaderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("YT Downloader")
        self.geometry("940x800")
        self.minsize(820, 660)
        self.configure(bg=COLORS["bg"])

        # State variables
        self.download_path  = tk.StringVar(value=str(Path.home() / "Downloads"))
        self.url_var        = tk.StringVar()
        self.format_var     = tk.StringVar(value="best_video")
        self.quality_var    = tk.StringVar(value="2160")
        self.audio_fmt_var  = tk.StringVar(value="mp3")
        self.speed_limit    = tk.StringVar(value="")
        self.sub_lang       = tk.StringVar(value="en")
        self.embed_subs     = tk.BooleanVar(value=False)
        self.embed_thumb    = tk.BooleanVar(value=True)
        self.add_metadata   = tk.BooleanVar(value=True)
        self.playlist_mode  = tk.BooleanVar(value=False)
        self.playlist_start = tk.StringVar(value="1")
        self.playlist_end   = tk.StringVar(value="")
        self.proxy_var      = tk.StringVar(value="")
        self._custom_fmt_id = tk.StringVar(value="")

        self._fetch_thread  = None
        self._dl_thread     = None
        self._cancel_flag   = threading.Event()
        self._video_info    = None

        self._build_ui()
        self._style_ttk()

    # ── TTK Style ──────────────────────────────────
    def _style_ttk(self):
        s = ttk.Style(self)
        s.theme_use("clam")

        s.configure("TFrame",      background=COLORS["bg"])
        s.configure("Card.TFrame", background=COLORS["surface"], relief="flat")
        s.configure("TLabel",      background=COLORS["bg"],      foreground=COLORS["text"],    font=FONT_BODY)
        s.configure("Card.TLabel", background=COLORS["surface"], foreground=COLORS["text"],    font=FONT_BODY)
        s.configure("Dim.TLabel",  background=COLORS["surface"], foreground=COLORS["text_dim"],font=FONT_SMALL)

        s.configure("TEntry",
                    fieldbackground=COLORS["surface2"],
                    foreground=COLORS["text"],
                    insertcolor=COLORS["text"],
                    bordercolor=COLORS["border"],
                    lightcolor=COLORS["border"],
                    darkcolor=COLORS["border"],
                    font=FONT_BODY)
        s.map("TEntry",
              bordercolor=[("focus", COLORS["accent"])],
              lightcolor=[("focus", COLORS["accent"])])

        s.configure("TCombobox",
                    fieldbackground=COLORS["surface2"],
                    foreground=COLORS["text"],
                    background=COLORS["surface2"],
                    selectbackground=COLORS["accent"],
                    font=FONT_BODY)
        s.map("TCombobox", fieldbackground=[("readonly", COLORS["surface2"])])

        s.configure("TCheckbutton",
                    background=COLORS["surface"],
                    foreground=COLORS["text_dim"],
                    font=FONT_SMALL,
                    indicatorcolor=COLORS["surface2"],
                    indicatorrelief="flat")
        s.map("TCheckbutton",
              indicatorcolor=[("selected", COLORS["accent"])])

        s.configure("Horizontal.TProgressbar",
                    troughcolor=COLORS["progress_bg"],
                    background=COLORS["accent"],
                    thickness=8,
                    bordercolor=COLORS["progress_bg"])

        s.configure("TNotebook",
                    background=COLORS["bg"],
                    bordercolor=COLORS["border"],
                    tabmargins=[0, 0, 0, 0])
        s.configure("TNotebook.Tab",
                    background=COLORS["surface"],
                    foreground=COLORS["text_dim"],
                    padding=[16, 8],
                    font=FONT_BODY)
        s.map("TNotebook.Tab",
              background=[("selected", COLORS["surface2"])],
              foreground=[("selected", COLORS["white"])])

        s.configure("Treeview",
                    background=COLORS["surface2"],
                    foreground=COLORS["text_dim"],
                    fieldbackground=COLORS["surface2"],
                    font=FONT_MONO,
                    rowheight=22)
        s.configure("Treeview.Heading",
                    background=COLORS["surface"],
                    foreground=COLORS["text_dim"],
                    font=FONT_SMALL,
                    relief="flat")
        s.map("Treeview", background=[("selected", COLORS["accent"])])

    # ── Build UI ────────────────────────────────────
    def _build_ui(self):
        # Header
        hdr = tk.Frame(self, bg=COLORS["bg"], pady=14)
        hdr.pack(fill="x", padx=24)

        tk.Label(hdr, text="▶", fg=COLORS["accent"], bg=COLORS["bg"],
                 font=("Segoe UI", 26, "bold")).pack(side="left")
        tk.Label(hdr, text=" YT Downloader", fg=COLORS["white"], bg=COLORS["bg"],
                 font=FONT_TITLE).pack(side="left")
        tk.Label(hdr, text="   Max Quality · All Formats · Playlists",
                 fg=COLORS["text_muted"], bg=COLORS["bg"], font=FONT_SMALL).pack(side="left", pady=6)

        # Divider
        tk.Frame(self, bg=COLORS["border"], height=1).pack(fill="x", padx=24)

        # URL Bar
        url_frame = tk.Frame(self, bg=COLORS["bg"], pady=14)
        url_frame.pack(fill="x", padx=24)

        tk.Label(url_frame, text="YouTube URL", fg=COLORS["text_muted"],
                 bg=COLORS["bg"], font=FONT_SMALL).pack(anchor="w")

        row = tk.Frame(url_frame, bg=COLORS["bg"])
        row.pack(fill="x", pady=(4, 0))

        self.url_entry = ttk.Entry(row, textvariable=self.url_var, font=FONT_BODY)
        self.url_entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.url_entry.bind("<Return>", lambda e: self._fetch_info())

        self._mk_btn(row, "📋 Paste", self._paste_url,
                     bg=COLORS["surface2"], fg=COLORS["text_dim"]).pack(side="left", padx=(6, 0))
        self.fetch_btn = self._mk_btn(row, "🔍 Fetch Info", self._fetch_info,
                                       bg=COLORS["surface2"], fg=COLORS["text"])
        self.fetch_btn.pack(side="left", padx=(6, 0))

        # Tabs
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=24, pady=(0, 8))

        self.tab_main     = ttk.Frame(self.nb)
        self.tab_options  = ttk.Frame(self.nb)
        self.tab_playlist = ttk.Frame(self.nb)
        self.tab_log      = ttk.Frame(self.nb)

        self.nb.add(self.tab_main,     text="  Download  ")
        self.nb.add(self.tab_options,  text="  Options  ")
        self.nb.add(self.tab_playlist, text="  Playlist  ")
        self.nb.add(self.tab_log,      text="  Log  ")

        self._build_main_tab()
        self._build_options_tab()
        self._build_playlist_tab()
        self._build_log_tab()

        # Status bar
        bar = tk.Frame(self, bg=COLORS["surface2"], height=28)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)

        self.status_lbl = tk.Label(bar, text="Ready", bg=COLORS["surface2"],
                                    fg=COLORS["text_dim"], font=FONT_SMALL, anchor="w")
        self.status_lbl.pack(side="left", padx=12, fill="y")
        tk.Label(bar, text=f"yt-dlp {yt_dlp.version.__version__}",
                 bg=COLORS["surface2"], fg=COLORS["text_muted"], font=FONT_SMALL).pack(side="right", padx=12)

    # ── Main Tab ──────────────────────────────────
    def _build_main_tab(self):
        t = self.tab_main

        # Video info card
        self.info_card = tk.Frame(t, bg=COLORS["surface"],
                                   highlightthickness=1, highlightbackground=COLORS["border"])
        self.info_card.pack(fill="x", padx=16, pady=(16, 6))

        self.thumb_label = tk.Label(self.info_card, bg=COLORS["surface"], text="")
        self.thumb_label.pack(side="left", padx=12, pady=12)

        info_right = tk.Frame(self.info_card, bg=COLORS["surface"])
        info_right.pack(side="left", fill="both", expand=True, pady=12)

        self.title_lbl = tk.Label(info_right,
                                   text="Paste a YouTube URL above and click Fetch Info",
                                   bg=COLORS["surface"], fg=COLORS["text_muted"],
                                   font=FONT_HEAD, wraplength=520, justify="left")
        self.title_lbl.pack(anchor="w")

        self.meta_lbl = tk.Label(info_right, text="",
                                  bg=COLORS["surface"], fg=COLORS["text_dim"],
                                  font=FONT_SMALL, justify="left")
        self.meta_lbl.pack(anchor="w", pady=(4, 0))

        # Format selection card
        fmt_card = tk.Frame(t, bg=COLORS["surface"],
                            highlightthickness=1, highlightbackground=COLORS["border"])
        fmt_card.pack(fill="x", padx=16, pady=4)

        tk.Label(fmt_card, text="Download Format", bg=COLORS["surface"],
                 fg=COLORS["white"], font=FONT_HEAD).pack(anchor="w", padx=16, pady=(12, 6))

        # Radio buttons
        frow = tk.Frame(fmt_card, bg=COLORS["surface"])
        frow.pack(fill="x", padx=16)

        for txt, val in [
            ("🎬 Best Video + Audio", "best_video"),
            ("🎵 Audio Only",         "audio_only"),
            ("📺 Video Only",         "video_only"),
            ("🎞 Custom Format ID",   "custom"),
        ]:
            tk.Radiobutton(frow, text=txt, variable=self.format_var, value=val,
                           bg=COLORS["surface"], fg=COLORS["text_dim"],
                           selectcolor=COLORS["surface2"],
                           activebackground=COLORS["surface"],
                           activeforeground=COLORS["text"],
                           font=FONT_BODY, cursor="hand2",
                           command=self._on_format_change).pack(side="left", padx=(0, 16))

        # Quality / audio / custom row
        qrow = tk.Frame(fmt_card, bg=COLORS["surface"])
        qrow.pack(fill="x", padx=16, pady=(8, 6))

        tk.Label(qrow, text="Max Res:", bg=COLORS["surface"],
                 fg=COLORS["text_dim"], font=FONT_SMALL).pack(side="left")
        self.quality_cb = ttk.Combobox(qrow, textvariable=self.quality_var,
                                        values=["4320","2160","1440","1080","720","480","360","240","144"],
                                        width=7, state="readonly")
        self.quality_cb.pack(side="left", padx=(4, 16))

        tk.Label(qrow, text="Audio Fmt:", bg=COLORS["surface"],
                 fg=COLORS["text_dim"], font=FONT_SMALL).pack(side="left")
        self.audio_cb = ttk.Combobox(qrow, textvariable=self.audio_fmt_var,
                                      values=["mp3","m4a","opus","flac","wav","aac"],
                                      width=7, state="readonly")
        self.audio_cb.pack(side="left", padx=(4, 16))

        tk.Label(qrow, text="Format ID:", bg=COLORS["surface"],
                 fg=COLORS["text_dim"], font=FONT_SMALL).pack(side="left")
        self.custom_fmt_entry = ttk.Entry(qrow, textvariable=self._custom_fmt_id, width=14)
        self.custom_fmt_entry.pack(side="left", padx=(4, 0))
        self.custom_fmt_entry.configure(state="disabled")

        # Available formats treeview
        fl = tk.Frame(fmt_card, bg=COLORS["surface"])
        fl.pack(fill="x", padx=16, pady=(4, 12))

        tk.Label(fl, text="Available Formats  (click a row to auto-select it)",
                 bg=COLORS["surface"], fg=COLORS["text_muted"], font=FONT_SMALL).pack(anchor="w")

        cols = ("id","ext","res","vcodec","acodec","size")
        self.fmt_tree = ttk.Treeview(fl, columns=cols, show="headings",
                                      height=5, selectmode="browse")
        for c, w, lbl in [("id",55,"ID"),("ext",50,"Ext"),("res",95,"Resolution"),
                            ("vcodec",110,"Video Codec"),("acodec",110,"Audio Codec"),("size",80,"Size")]:
            self.fmt_tree.heading(c, text=lbl)
            self.fmt_tree.column(c, width=w, anchor="center")

        sy = ttk.Scrollbar(fl, orient="vertical", command=self.fmt_tree.yview)
        self.fmt_tree.configure(yscrollcommand=sy.set)
        self.fmt_tree.pack(side="left", fill="x", expand=True)
        sy.pack(side="left", fill="y")
        self.fmt_tree.bind("<<TreeviewSelect>>", self._on_fmt_select)

        # Save-to card
        dst_card = tk.Frame(t, bg=COLORS["surface"],
                            highlightthickness=1, highlightbackground=COLORS["border"])
        dst_card.pack(fill="x", padx=16, pady=4)

        tk.Label(dst_card, text="Save To", bg=COLORS["surface"],
                 fg=COLORS["white"], font=FONT_HEAD).pack(anchor="w", padx=16, pady=(10, 4))

        drow = tk.Frame(dst_card, bg=COLORS["surface"])
        drow.pack(fill="x", padx=16, pady=(0, 10))

        ttk.Entry(drow, textvariable=self.download_path, font=FONT_BODY).pack(
            side="left", fill="x", expand=True, ipady=5)
        self._mk_btn(drow, "📂 Browse", self._browse_folder,
                     bg=COLORS["surface2"], fg=COLORS["text"]).pack(side="left", padx=(6, 0))

        # Action buttons
        btn_frame = tk.Frame(t, bg=COLORS["bg"])
        btn_frame.pack(fill="x", padx=16, pady=8)

        self.dl_btn = self._mk_btn(btn_frame, "⬇  Download", self._start_download,
                                    bg=COLORS["accent"], fg=COLORS["white"],
                                    font=FONT_LARGE, padx=28)
        self.dl_btn.pack(side="left")

        self.cancel_btn = self._mk_btn(btn_frame, "✕ Cancel", self._cancel_download,
                                        bg=COLORS["surface2"], fg=COLORS["text_dim"])
        self.cancel_btn.pack(side="left", padx=(10, 0))
        self.cancel_btn.configure(state="disabled")

        self._mk_btn(btn_frame, "📁 Open Folder", self._open_folder,
                     bg=COLORS["surface2"], fg=COLORS["text"]).pack(side="right")

        # Progress card
        prog_card = tk.Frame(t, bg=COLORS["surface"],
                             highlightthickness=1, highlightbackground=COLORS["border"])
        prog_card.pack(fill="x", padx=16, pady=(4, 16))

        self.progress_var = tk.DoubleVar()
        ttk.Progressbar(prog_card, variable=self.progress_var, maximum=100,
                        style="Horizontal.TProgressbar").pack(fill="x", padx=16, pady=(12, 4))

        prow = tk.Frame(prog_card, bg=COLORS["surface"])
        prow.pack(fill="x", padx=16, pady=(0, 10))

        self.pct_lbl   = tk.Label(prow, text="0%",  bg=COLORS["surface"], fg=COLORS["accent"], font=FONT_HEAD)
        self.speed_lbl = tk.Label(prow, text="",    bg=COLORS["surface"], fg=COLORS["text_dim"], font=FONT_SMALL)
        self.eta_lbl   = tk.Label(prow, text="",    bg=COLORS["surface"], fg=COLORS["text_dim"], font=FONT_SMALL)
        self.size_lbl  = tk.Label(prow, text="",    bg=COLORS["surface"], fg=COLORS["text_muted"], font=FONT_SMALL)
        self.pct_lbl.pack(side="left")
        self.speed_lbl.pack(side="left", padx=10)
        self.eta_lbl.pack(side="left")
        self.size_lbl.pack(side="right")

    # ── Options Tab ───────────────────────────────
    def _build_options_tab(self):
        t = self.tab_options

        def section(title):
            f = tk.Frame(t, bg=COLORS["surface"],
                         highlightthickness=1, highlightbackground=COLORS["border"])
            f.pack(fill="x", padx=16, pady=6)
            tk.Label(f, text=title, bg=COLORS["surface"],
                     fg=COLORS["white"], font=FONT_HEAD).pack(anchor="w", padx=16, pady=(10, 6))
            inner = tk.Frame(f, bg=COLORS["surface"])
            inner.pack(fill="x", padx=16, pady=(0, 12))
            return inner

        # Subtitles
        s1 = section("Subtitles & Captions")
        ttk.Checkbutton(s1, text="Download & Embed Subtitles into video file",
                        variable=self.embed_subs).pack(anchor="w")
        r = tk.Frame(s1, bg=COLORS["surface"])
        r.pack(anchor="w", pady=(4, 0))
        tk.Label(r, text="Language code:", bg=COLORS["surface"],
                 fg=COLORS["text_dim"], font=FONT_SMALL).pack(side="left")
        ttk.Entry(r, textvariable=self.sub_lang, width=8).pack(side="left", padx=(6, 0))
        tk.Label(r, text="  (e.g. en, hi, fr, auto)",
                 bg=COLORS["surface"], fg=COLORS["text_muted"], font=FONT_SMALL).pack(side="left")

        # Metadata
        s2 = section("Metadata & Thumbnail")
        ttk.Checkbutton(s2, text="Embed Thumbnail into media file",
                        variable=self.embed_thumb).pack(anchor="w")
        ttk.Checkbutton(s2, text="Write Metadata (title, uploader, date, description)",
                        variable=self.add_metadata).pack(anchor="w")

        # Speed limit
        s3 = section("Download Speed Limit")
        r3 = tk.Frame(s3, bg=COLORS["surface"])
        r3.pack(anchor="w")
        tk.Label(r3, text="Limit speed to:", bg=COLORS["surface"],
                 fg=COLORS["text_dim"], font=FONT_SMALL).pack(side="left")
        ttk.Entry(r3, textvariable=self.speed_limit, width=10).pack(side="left", padx=(6, 6))
        tk.Label(r3, text="(e.g. 2M, 500K — blank = unlimited)",
                 bg=COLORS["surface"], fg=COLORS["text_muted"], font=FONT_SMALL).pack(side="left")

        # Proxy
        s4 = section("Proxy / Network")
        r4 = tk.Frame(s4, bg=COLORS["surface"])
        r4.pack(anchor="w")
        tk.Label(r4, text="Proxy URL:", bg=COLORS["surface"],
                 fg=COLORS["text_dim"], font=FONT_SMALL).pack(side="left")
        ttk.Entry(r4, textvariable=self.proxy_var, width=36).pack(side="left", padx=(6, 6))
        tk.Label(r4, text="(e.g. socks5://127.0.0.1:9050)",
                 bg=COLORS["surface"], fg=COLORS["text_muted"], font=FONT_SMALL).pack(side="left")

    # ── Playlist Tab ──────────────────────────────
    def _build_playlist_tab(self):
        t = self.tab_playlist
        card = tk.Frame(t, bg=COLORS["surface"],
                        highlightthickness=1, highlightbackground=COLORS["border"])
        card.pack(fill="x", padx=16, pady=16)

        tk.Label(card, text="Playlist / Channel Download", bg=COLORS["surface"],
                 fg=COLORS["white"], font=FONT_HEAD).pack(anchor="w", padx=16, pady=(12, 6))
        ttk.Checkbutton(card, text="Enable Playlist Mode (downloads entire playlist or channel)",
                        variable=self.playlist_mode).pack(anchor="w", padx=16)

        r = tk.Frame(card, bg=COLORS["surface"])
        r.pack(anchor="w", padx=16, pady=(8, 12))
        tk.Label(r, text="Start index:", bg=COLORS["surface"],
                 fg=COLORS["text_dim"], font=FONT_SMALL).pack(side="left")
        ttk.Entry(r, textvariable=self.playlist_start, width=6).pack(side="left", padx=6)
        tk.Label(r, text="End index:", bg=COLORS["surface"],
                 fg=COLORS["text_dim"], font=FONT_SMALL).pack(side="left", padx=(12, 0))
        ttk.Entry(r, textvariable=self.playlist_end, width=6).pack(side="left", padx=6)
        tk.Label(r, text="(blank = all)", bg=COLORS["surface"],
                 fg=COLORS["text_muted"], font=FONT_SMALL).pack(side="left")

        tk.Label(card, text="Playlist Queue (populated after Fetch Info on a playlist URL)",
                 bg=COLORS["surface"], fg=COLORS["text_muted"], font=FONT_SMALL).pack(anchor="w", padx=16)

        qf = tk.Frame(card, bg=COLORS["surface"])
        qf.pack(fill="x", padx=16, pady=(4, 12))

        self.queue_box = tk.Listbox(qf, bg=COLORS["surface2"], fg=COLORS["text_dim"],
                                     font=FONT_MONO, relief="flat", height=12,
                                     selectbackground=COLORS["accent"],
                                     highlightthickness=0)
        sq = ttk.Scrollbar(qf, orient="vertical", command=self.queue_box.yview)
        self.queue_box.configure(yscrollcommand=sq.set)
        self.queue_box.pack(side="left", fill="both", expand=True)
        sq.pack(side="left", fill="y")

    # ── Log Tab ───────────────────────────────────
    def _build_log_tab(self):
        t = self.tab_log
        ctrl = tk.Frame(t, bg=COLORS["bg"])
        ctrl.pack(fill="x", padx=16, pady=8)
        self._mk_btn(ctrl, "Clear Log", self._clear_log,
                     bg=COLORS["surface2"], fg=COLORS["text_dim"], font=FONT_SMALL).pack(side="right")

        self.log_box = scrolledtext.ScrolledText(
            t, bg=COLORS["surface2"], fg=COLORS["text_dim"],
            font=FONT_MONO, relief="flat", state="disabled",
            wrap="word", height=30, insertbackground=COLORS["text"]
        )
        self.log_box.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        self.log_box.tag_configure("info",    foreground=COLORS["text_dim"])
        self.log_box.tag_configure("success", foreground=COLORS["success"])
        self.log_box.tag_configure("warning", foreground=COLORS["warning"])
        self.log_box.tag_configure("error",   foreground=COLORS["error"])
        self.log_box.tag_configure("accent",  foreground=COLORS["accent"])

    # ── Helpers ───────────────────────────────────
    def _mk_btn(self, parent, text, cmd, bg=None, fg=None, font=None, padx=12):
        return tk.Button(
            parent, text=text, command=cmd,
            bg=bg or COLORS["accent"],
            fg=fg or COLORS["white"],
            relief="flat",
            font=font or FONT_BODY,
            padx=padx,
            cursor="hand2",
            activebackground=COLORS["accent_dark"],
            activeforeground=COLORS["white"]
        )

    def _log(self, msg, tag="info"):
        def _do():
            self.log_box.configure(state="normal")
            ts = time.strftime("%H:%M:%S")
            self.log_box.insert("end", f"[{ts}] {msg}\n", tag)
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.after(0, _do)

    def _status(self, msg):
        self.after(0, lambda: self.status_lbl.configure(text=msg))

    def _clear_log(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def _paste_url(self):
        try:
            txt = self.clipboard_get()
            self.url_var.set(txt.strip())
        except Exception:
            pass

    def _browse_folder(self):
        folder = filedialog.askdirectory(initialdir=self.download_path.get())
        if folder:
            self.download_path.set(folder)

    def _open_folder(self):
        path = self.download_path.get()
        if os.path.exists(path):
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])

    def _on_format_change(self):
        val = self.format_var.get()
        self.custom_fmt_entry.configure(state="normal" if val == "custom" else "disabled")
        self.quality_cb.configure(state="disabled" if val in ("audio_only", "custom") else "readonly")
        self.audio_cb.configure(state="disabled" if val == "video_only" else "readonly")

    def _on_fmt_select(self, event):
        sel = self.fmt_tree.selection()
        if sel:
            fmt_id = self.fmt_tree.item(sel[0])["values"][0]
            self._custom_fmt_id.set(str(fmt_id))
            self.format_var.set("custom")
            self._on_format_change()

    # ── Fetch Info ────────────────────────────────
    def _fetch_info(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("No URL", "Please enter a YouTube URL.")
            return
        if self._fetch_thread and self._fetch_thread.is_alive():
            return
        self._set_ui_fetching(True)
        self._log(f"Fetching info: {url}", "accent")
        self._status("Fetching video info...")
        self._fetch_thread = threading.Thread(target=self._do_fetch, args=(url,), daemon=True)
        self._fetch_thread.start()

    def _do_fetch(self, url):
        try:
            opts = {"quiet": True, "no_warnings": True, "extract_flat": False}
            if self.proxy_var.get().strip():
                opts["proxy"] = self.proxy_var.get().strip()
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                self._video_info = info
            self.after(0, self._update_info_ui)
        except Exception as e:
            self._log(f"Fetch error: {e}", "error")
            self._status("Error fetching info.")
            self.after(0, lambda: self._set_ui_fetching(False))

    def _update_info_ui(self):
        info = self._video_info
        if not info:
            return

        title    = info.get("title", "Unknown")
        uploader = info.get("uploader", "")
        duration = info.get("duration", 0)
        views    = info.get("view_count", 0)
        dur_str  = f"{duration // 60}:{duration % 60:02d}" if duration else "?"
        views_str = f"{views:,}" if views else "?"

        self.title_lbl.configure(text=sanitize(title, 80), fg=COLORS["text"])
        self.meta_lbl.configure(text=f"👤 {uploader}   ⏱ {dur_str}   👁 {views_str} views")

        # Populate formats
        for row in self.fmt_tree.get_children():
            self.fmt_tree.delete(row)

        for f in reversed(info.get("formats", [])):
            fid   = f.get("format_id", "?")
            ext   = f.get("ext", "?")
            res   = f.get("resolution") or f"{f.get('width', '?')}x{f.get('height', '?')}"
            vc    = (f.get("vcodec") or "none")[:14]
            ac    = (f.get("acodec") or "none")[:14]
            fsize = human_size(f.get("filesize") or f.get("filesize_approx"))
            self.fmt_tree.insert("", "end", values=(fid, ext, res, vc, ac, fsize))

        # Playlist queue
        if info.get("_type") == "playlist":
            entries = info.get("entries") or []
            self.queue_box.delete(0, "end")
            for i, e in enumerate(entries, 1):
                t = (e.get("title") if e else None) or "?"
                self.queue_box.insert("end", f"  {i:3}.  {sanitize(t, 60)}")
            self._log(f"Playlist: {len(entries)} videos found", "warning")

        # Thumbnail
        thumb_url = info.get("thumbnail")
        if thumb_url and PIL_AVAILABLE:
            threading.Thread(target=self._load_thumb, args=(thumb_url,), daemon=True).start()

        self._log(f"Fetched: {sanitize(title, 60)}", "success")
        self._status(f"Ready: {sanitize(title, 45)}")
        self._set_ui_fetching(False)

    def _load_thumb(self, url):
        try:
            r = requests.get(url, timeout=8)
            from io import BytesIO
            img = Image.open(BytesIO(r.content)).resize((128, 72), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            def _set():
                self.thumb_label.configure(image=photo, text="")
                self.thumb_label._photo = photo
            self.after(0, _set)
        except Exception:
            pass

    def _set_ui_fetching(self, fetching):
        state = "disabled" if fetching else "normal"
        self.fetch_btn.configure(
            state=state,
            text="⏳ Fetching..." if fetching else "🔍 Fetch Info"
        )

    # ── Download ──────────────────────────────────
    def _build_ydl_opts(self):
        fmt = self.format_var.get()
        quality = self.quality_var.get()
        audio_fmt = self.audio_fmt_var.get()
        postprocessors = []

        if fmt == "audio_only":
            format_str = "bestaudio/best"
            postprocessors.append({
                "key": "FFmpegExtractAudio",
                "preferredcodec": audio_fmt,
                "preferredquality": "0",
            })
        elif fmt == "video_only":
            format_str = f"bestvideo[height<={quality}]"
        elif fmt == "custom":
            format_str = self._custom_fmt_id.get() or "bestvideo+bestaudio/best"
        else:
            format_str = (
                f"bestvideo[height<={quality}][ext=mp4]+bestaudio[ext=m4a]"
                f"/bestvideo[height<={quality}]+bestaudio"
                f"/best[height<={quality}]"
                f"/bestvideo+bestaudio/best"
            )

        if self.add_metadata.get():
            postprocessors.append({"key": "FFmpegMetadata", "add_metadata": True})
        if self.embed_thumb.get():
            postprocessors.append({"key": "EmbedThumbnail"})
        if self.embed_subs.get():
            postprocessors.append({"key": "FFmpegEmbedSubtitle"})

        opts = {
            "format":                      format_str,
            "outtmpl":                     os.path.join(
                                               self.download_path.get(),
                                               "%(title)s [%(id)s].%(ext)s"
                                           ),
            "merge_output_format":         "mp4",
            "postprocessors":              postprocessors,
            "writesubtitles":              self.embed_subs.get(),
            "subtitleslangs":              [self.sub_lang.get()] if self.embed_subs.get() else [],
            "writethumbnail":              self.embed_thumb.get(),
            "addmetadata":                 self.add_metadata.get(),
            "progress_hooks":              [self._progress_hook],
            "noplaylist":                  not self.playlist_mode.get(),
            "concurrent_fragment_downloads": 4,
            "logger":                      _YDLLogger(self._log),
        }

        if self.speed_limit.get().strip():
            opts["ratelimit"] = self.speed_limit.get().strip()
        if self.proxy_var.get().strip():
            opts["proxy"] = self.proxy_var.get().strip()
        if self.playlist_mode.get():
            try:
                opts["playliststart"] = int(self.playlist_start.get())
            except Exception:
                pass
            try:
                opts["playlistend"] = int(self.playlist_end.get())
            except Exception:
                pass

        return opts

    def _start_download(self):
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("No URL", "Please enter a YouTube URL.")
            return
        if not os.path.isdir(self.download_path.get()):
            messagebox.showerror("Bad Path", "Download folder does not exist.")
            return
        if self._dl_thread and self._dl_thread.is_alive():
            messagebox.showinfo("Busy", "A download is already in progress.")
            return

        self._cancel_flag.clear()
        self.progress_var.set(0)
        self.pct_lbl.configure(text="0%")
        self.speed_lbl.configure(text="")
        self.eta_lbl.configure(text="")
        self.size_lbl.configure(text="")
        self.dl_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self._status("Downloading...")
        self.nb.select(self.tab_log)
        self._log("─" * 60, "info")
        self._log(f"Starting download: {url}", "accent")

        self._dl_thread = threading.Thread(target=self._do_download, args=(url,), daemon=True)
        self._dl_thread.start()

    def _do_download(self, url):
        try:
            opts = self._build_ydl_opts()
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
            if not self._cancel_flag.is_set():
                self._log("✓ Download complete!", "success")
                self._status("Download complete!")
                self.after(0, lambda: self.progress_var.set(100))
                self.after(0, lambda: self.pct_lbl.configure(text="100%"))
                self.after(0, lambda: messagebox.showinfo("Done", "Download finished successfully!"))
        except yt_dlp.utils.DownloadCancelled:
            self._log("Download cancelled.", "warning")
            self._status("Cancelled.")
        except Exception as e:
            self._log(f"Download error: {e}", "error")
            self._status("Download failed.")
            self.after(0, lambda: messagebox.showerror("Error", str(e)))
        finally:
            self.after(0, self._reset_dl_ui)

    def _progress_hook(self, d):
        if self._cancel_flag.is_set():
            raise yt_dlp.utils.DownloadCancelled()

        status = d.get("status")
        if status == "downloading":
            pct_str = d.get("_percent_str", "0%").strip().replace("%", "")
            speed   = d.get("_speed_str", "").strip()
            eta     = d.get("_eta_str", "").strip()
            dl      = human_size(d.get("downloaded_bytes"))
            total   = human_size(d.get("total_bytes") or d.get("total_bytes_estimate"))
            try:
                pct_f = float(pct_str)
            except Exception:
                pct_f = 0.0

            def _upd():
                self.progress_var.set(pct_f)
                self.pct_lbl.configure(text=f"{pct_f:.1f}%")
                self.speed_lbl.configure(text=f"⚡ {speed}" if speed else "")
                self.eta_lbl.configure(text=f"ETA {eta}" if eta else "")
                self.size_lbl.configure(text=f"{dl} / {total}")
            self.after(0, _upd)

        elif status == "finished":
            fname = os.path.basename(d.get("filename", ""))
            self._log(f"✓ Saved: {fname}", "success")

    def _cancel_download(self):
        self._cancel_flag.set()
        self._log("Cancelling download...", "warning")
        self._status("Cancelling...")

    def _reset_dl_ui(self):
        self.dl_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")


# ─────────────────────────────────────────
# Entry Point
# ─────────────────────────────────────────
if __name__ == "__main__":
    app = YTDownloaderApp()
    app.mainloop()
