import glob
import json
import os
import re
import shutil
import sys

DEFAULT_ACCENT = "#7aa2f7"

WHISKERMENU_RC = """favorites=google-chrome.desktop,com.anthropic.Claude.desktop,antigravity-ide.desktop,claude-code.desktop,xfce4-terminal.desktop,thunar.desktop
button-title=Apps
button-icon=/config/.local/share/icons/hicolor/goldcage-menu.png
show-button-title=false
show-button-icon=true
launcher-show-name=true
launcher-show-description=true
launcher-icon-size=2
category-icon-size=1
menu-width=500
menu-height=540
position-search-alternate=true
position-commands-alternate=true
"""

TERMINAL_RC = """[Configuration]
FontName=JetBrains Mono 11
FontUseSystem=FALSE
MiscAlwaysShowTabs=FALSE
MiscBell=FALSE
MiscBordersDefault=TRUE
MiscCursorBlinks=TRUE
MiscCursorShape=TERMINAL_CURSOR_SHAPE_IBEAM
MiscDefaultGeometry=110x32
MiscMenubarDefault=FALSE
MiscMouseAutohide=TRUE
MiscToolbarDefault=FALSE
MiscConfirmClose=FALSE
MiscHighlightUrls=TRUE
ScrollingLines=10000
ScrollingBar=TERMINAL_SCROLLBAR_NONE
ColorForeground=#c0caf5
ColorBackground=#1a1b26
ColorCursor=#c0caf5
ColorSelectionBackground=#33467c
ColorPalette=#15161e;#f7768e;#9ece6a;#e0af68;#7aa2f7;#bb9af7;#7dcfff;#a9b1d6;#414868;#f7768e;#9ece6a;#e0af68;#7aa2f7;#bb9af7;#7dcfff;#c0caf5
"""

PANEL_STATUSBAR_PY = r'''#!/usr/bin/env python3
# GoldCage second status row: badge / net rate & totals / CPU / RAM / clock / proxy exit IP
import fcntl
import json
import os
import signal
import sys
from datetime import datetime, timezone
import threading
import time
try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gtk, Gdk, GLib, GdkX11, Gio

PANEL_H = 35
BAR_H = 30
HIDDEN_FLAG = os.path.expanduser("~/.local/state/goldcage-statusbar.hidden")
TRAFFIC_FILE = os.path.expanduser("~/.local/state/goldcage-traffic.json")
BADGE_FILE = os.path.expanduser("~/.config/panel-badge.json")
TRAFFIC_SAVE_INTERVAL = 60
SB_ICON_DIR = "/tmp/goldcage-sb-icons"
SB_ICONS = {
    "normal": (
        "<svg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24'>"
        "<g fill='none' stroke='#7dcfff' stroke-width='2.35' stroke-linecap='round' stroke-linejoin='round'>"
        "<path d='M3 12a9 9 0 0 1 15.36-6.36L21 8'/><path d='M21 3v5h-5'/>"
        "<path d='M21 12a9 9 0 0 1-15.36 6.36L3 16'/><path d='M3 21v-5h5'/>"
        "</g></svg>"
    ),
    "hover": (
        "<svg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24'>"
        "<g fill='none' stroke='#ffffff' stroke-width='2.35' stroke-linecap='round' stroke-linejoin='round'>"
        "<path d='M3 12a9 9 0 0 1 15.36-6.36L21 8'/><path d='M21 3v5h-5'/>"
        "<path d='M21 12a9 9 0 0 1-15.36 6.36L3 16'/><path d='M3 21v-5h5'/>"
        "</g></svg>"
    ),
    "ok": (
        "<svg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24'>"
        "<path d='M20 6L9 17l-5-5' fill='none' stroke='#98c379' stroke-width='2.6' "
        "stroke-linecap='round' stroke-linejoin='round'/></svg>"
    ),
}
CGROUP_MEM_CUR = "/sys/fs/cgroup/memory.current"
CGROUP_MEM_MAX = "/sys/fs/cgroup/memory.max"
CGROUP_MEM_STAT = "/sys/fs/cgroup/memory.stat"

KIB = 1024
MIB = KIB * 1024
GIB = MIB * 1024
TIB = GIB * 1024
BYTE_UNITS = ((TIB, "TB", 2), (GIB, "GB", 2), (MIB, "MB", 1), (KIB, "KB", 1))

IP_INTERVAL = 600
IP_RETRY_INTERVAL = 15
IP_HOVER_DEBOUNCE = 5
IP_URL = "https://ipinfo.io/json"

MEM_NOTIFY_COOLDOWN = 180
NOTIFY_NONE = 0
NOTIFY_HIGH = 1
NOTIFY_CRIT = 2
NOTIFY_HIGH_ENTER = 85.0
NOTIFY_HIGH_RESET = 78.0
NOTIFY_CRIT_ENTER = 92.0
NOTIFY_CRIT_DROP = 86.0

MEM_LEVELS = (
    (3, 85.0, 80.0, "mem-high", "⚠ ", "High — close tabs or IDE to avoid OOM"),
    (2, 70.0, 66.0, "mem-warn", "▲ ", "Elevated — consider closing unused tabs"),
    (1, 55.0, 51.0, "mem-mid", "", "Moderate usage"),
    (0, 0.0, 0.0, "mem-ok", "", "Comfortable headroom"),
)
MEM_LEVEL_BY_ID = {row[0]: row for row in MEM_LEVELS}

ERR_LOG_INTERVAL = 60
_ERR_LAST_TS = {}

BAR_CSS_TEMPLATE = """
window {{
    background-color: #1e2028;
    border-bottom: 1px solid #2e3240;
}}
label {{ background: transparent; }}
.time, .date, .net, .total, .cpu-lbl, .cpu-val, .mem-lbl, .mem-val, .ip, .ip-dot, .badge-lbl {{
    font: bold 12px 'Segoe UI', sans-serif;
    font-feature-settings: "tnum";
}}
.chip, .mem-box {{
    background-color: #252834;
    border: 1px solid #333848;
    border-radius: 5px;
    padding: 0 7px;
    min-height: 22px;
    background-image: none;
}}
.badge-chip {{
    background-color: {badge_bg};
    border: 1px solid {badge_border};
    border-radius: 5px;
    padding: 0 7px;
    min-height: 22px;
}}
.badge-lbl {{ color: {badge_fg}; }}
.vsep {{
    background-color: #383e50;
    min-width: 1px;
    margin: 5px 1px;
}}
.time, .date, .total, .cpu-lbl, .cpu-ok, .mem-lbl,
.mem-box.mem-ok .mem-val, .mem-box.mem-mid .mem-val, .ip {{
    color: #e5e9f0;
}}
.cpu-warn {{ color: #e5c07b; }}
.cpu-high {{ color: #e06c75; }}
.ip-dot.dot-ok   {{ color: #98c379; }}
.ip-dot.dot-wait {{ color: #e5c07b; }}
.ip-dot.dot-err  {{ color: #e06c75; }}

.mem-box.mem-warn {{
    background-color: rgba(229, 192, 123, 0.14);
    border-color: rgba(229, 192, 123, 0.45);
}}
.mem-box.mem-warn .mem-val, .mem-box.mem-warn .mem-lbl {{ color: #e5c07b; }}
.mem-box.mem-high {{
    background-color: rgba(224, 108, 117, 0.16);
    border-color: rgba(224, 108, 117, 0.65);
}}
.mem-box.mem-high .mem-val, .mem-box.mem-high .mem-lbl {{ color: #e06c75; }}

.mem-bar, .mem-bar trough, .mem-bar progress {{
    background-image: none;
    border: none;
    outline: none;
    box-shadow: none;
    padding: 0;
    margin: 0;
}}
.mem-bar {{
    margin-top: 1px;
}}
.mem-bar trough {{
    min-height: 6px;
    min-width: 28px;
    border-radius: 3px;
    background-color: rgba(255, 255, 255, 0.14);
}}
.mem-bar progress {{
    min-height: 6px;
    border-radius: 3px;
    background-color: #98c379;
}}
.mem-box.mem-ok   .mem-bar progress {{ background-color: #98c379; }}
.mem-box.mem-mid  .mem-bar progress {{ background-color: #7aa2f7; }}
.mem-box.mem-warn .mem-bar progress {{ background-color: #e5c07b; }}
.mem-box.mem-high .mem-bar progress {{ background-color: #e06c75; }}

@keyframes gc-spin {{
    to {{ -gtk-icon-transform: rotate(1turn); }}
}}
button.refresh {{
    background: transparent;
    border: none;
    border-radius: 4px;
    padding: 0 4px;
    margin: 2px 0;
    min-height: 18px;
    min-width: 18px;
    box-shadow: none;
}}
button.refresh:hover {{ background-color: rgba(125, 207, 255, 0.16); }}
button.refresh:active {{ background-color: rgba(125, 207, 255, 0.28); }}
button.refresh.spinning image {{ animation: gc-spin 0.75s linear infinite; }}

tooltip,
tooltip.background {{
    background-color: #1e2028;
    border: 1px solid #3b4252;
    border-radius: 0px;
    color: #e5e9f0;
}}
tooltip > box {{
    padding: 10px 14px;
}}
tooltip label {{
    font: 12px 'Segoe UI', sans-serif;
    font-feature-settings: "tnum";
    color: #e5e9f0;
}}
.tip-title, .tip-sub, .tip-key, .tip-val, .tip-tot, .tip-muted,
.tip-up, .tip-dn, .tip-accent, .tip-ok, .tip-mid, .tip-warn, .tip-err,
.tip-dot-on, .tip-dot-off {{
    font: 12px 'Segoe UI', sans-serif;
    font-feature-settings: "tnum";
}}
.tip-title, .tip-val, .tip-tot, .tip-up, .tip-dn,
.tip-accent, .tip-ok, .tip-mid, .tip-warn, .tip-err {{
    font-weight: bold;
}}
.tip-title, .tip-tot {{ color: #f8f9fa; }}
.tip-sub, .tip-key   {{ color: #9aa5ce; }}
.tip-val             {{ color: #e5e9f0; }}
.tip-muted           {{ color: #7f849c; }}
.tip-up, .tip-warn   {{ color: #e5c07b; }}
.tip-dn, .tip-ok, .tip-dot-on {{ color: #98c379; }}
.tip-accent, .tip-mid {{ color: #7dcfff; }}
.tip-err             {{ color: #e06c75; }}
.tip-dot-off         {{ color: #565f89; }}
.tip-sep {{
    background-color: #3b4252;
    min-height: 1px;
    margin: 2px 0;
}}
"""


def _ensure_sb_icons():
    os.makedirs(SB_ICON_DIR, exist_ok=True)
    out = {}
    for k, svg in SB_ICONS.items():
        path = os.path.join(SB_ICON_DIR, "refresh-%s.svg" % k)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
        out[k] = Gio.FileIcon.new(Gio.File.new_for_path(path))
    return out


def _hex_to_rgba(hex_color, alpha):
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return "rgba(122, 162, 247, %.2f)" % alpha
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return "rgba(%d, %d, %d, %.2f)" % (r, g, b, alpha)


def _load_badge():
    try:
        with open(BADGE_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        lbl = str(d.get("label", "")).strip()
        col = str(d.get("color", "#7aa2f7")).strip() or "#7aa2f7"
        return lbl, col
    except (OSError, ValueError):
        return "", "#7aa2f7"


def _log_err(key, exc, interval=ERR_LOG_INTERVAL):
    now = time.monotonic()
    if now - _ERR_LAST_TS.get(key, -interval) >= interval:
        _ERR_LAST_TS[key] = now
        sys.stderr.write("[panel-statusbar] %s: %r\n" % (key, exc))
        sys.stderr.flush()


def _acquire_lock(path="/tmp/goldcage-statusbar.lock"):
    fh = open(path, "a+")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(0)
    fh.seek(0)
    fh.truncate()
    fh.write("%d\n" % os.getpid())
    fh.flush()
    return fh


def _read_proc_stat():
    try:
        with open("/proc/stat", "r") as f:
            parts = f.readline().split()
        if len(parts) < 5 or parts[0] != "cpu":
            return None
        vals = [int(x) for x in parts[1:]]
        idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
        return sum(vals), idle
    except (OSError, ValueError):
        return None


def _read_cgroup_int(path):
    try:
        with open(path, "r") as f:
            raw = f.read().strip()
        return None if raw == "max" else int(raw)
    except (OSError, ValueError):
        return None


def _read_mem_stat(path):
    anon = active_file = inactive_file = 0
    try:
        with open(path, "r") as f:
            for line in f:
                k, _, v = line.partition(" ")
                if k == "anon":
                    anon = int(v)
                elif k == "active_file":
                    active_file = int(v)
                elif k == "inactive_file":
                    inactive_file = int(v)
    except (OSError, ValueError):
        pass
    return anon, active_file, inactive_file


def read_mem():
    cur = _read_cgroup_int(CGROUP_MEM_CUR)
    if cur is None:
        return None
    lim = _read_cgroup_int(CGROUP_MEM_MAX)
    anon, active_file, inactive_file = _read_mem_stat(CGROUP_MEM_STAT)
    active = anon + active_file
    if active <= 0:
        active = cur
    return active, lim, cur, anon, active_file, inactive_file


def next_mem_level(pct, cur_level):
    if cur_level in MEM_LEVEL_BY_ID and pct >= MEM_LEVEL_BY_ID[cur_level][2]:
        return cur_level
    for lvl, enter, _exit, _cls, _pfx, _st in MEM_LEVELS:
        if pct >= enter:
            return lvl
    return 0


def format_limit_gb(lim_gb):
    return ("%.0fG" % lim_gb) if abs(lim_gb - round(lim_gb)) < 0.05 else ("%.1fG" % lim_gb)


def build_mem_view(sample, cur_level):
    active, lim, cur, anon, act_file, inact = sample
    gib = float(GIB)
    a_gb = active / gib
    if lim is not None and lim > 0:
        l_gb = lim / gib
        pct = max(0.0, min(100.0, (active * 100.0) / lim))
        level = next_mem_level(pct, cur_level)
        _lvl, _en, _st, css_cls, prefix, _status = MEM_LEVEL_BY_ID[level]
        st_cls = ("tip-ok", "tip-mid", "tip-warn", "tip-err")[level]
        st_lbl = ("● Healthy", "● Moderate", "▲ Elevated", "⚠ Critical")[level]
        text = "%s%.1f/%s" % (prefix, a_gb, format_limit_gb(l_gb))
        return {
            "has_limit": True, "pct": pct, "a_gb": a_gb, "l_gb": l_gb,
            "cur_gb": cur / gib, "anon_gb": anon / gib,
            "act_file_gb": act_file / gib, "inact_gb": inact / gib,
            "level": level, "css_cls": css_cls, "st_cls": st_cls, "st_lbl": st_lbl,
            "frac": round(pct / 100.0, 2), "text": text,
        }
    return {
        "has_limit": False, "pct": 0.0, "a_gb": a_gb, "l_gb": None,
        "cur_gb": cur / gib, "anon_gb": anon / gib,
        "act_file_gb": act_file / gib, "inact_gb": inact / gib,
        "level": 0, "css_cls": "mem-ok", "st_cls": "tip-ok", "st_lbl": "● Healthy",
        "frac": 0.0, "text": "%.1fG" % a_gb,
    }


def send_mem_notification(pct, active_gb, lim_gb, critical=False):
    try:
        import shutil
        import subprocess
        if shutil.which("notify-send") is None:
            return
        if critical:
            urgency, title = "critical", "Critical RAM Usage (%.0f%%)" % pct
            body = "Active RAM %.1f / %.1f GiB. Close tabs or apps immediately to prevent OOM." % (active_gb, lim_gb)
        else:
            urgency, title = "normal", "High RAM Usage (%.0f%%)" % pct
            body = "Active RAM %.1f / %.1f GiB. Consider closing unused tabs." % (active_gb, lim_gb)
        subprocess.Popen(
            ["notify-send", "-u", urgency, "-t", "8000", title, body],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        _log_err("mem_notify", exc)


def read_bytes():
    ifaces = {}
    try:
        with open("/proc/net/dev", "r") as f:
            for line in f.readlines()[2:]:
                parts = line.split()
                if not parts:
                    continue
                name = parts[0].rstrip(":")
                if name in ("tun0", "eth0"):
                    ifaces[name] = (int(parts[1]), int(parts[9]))
        if "tun0" in ifaces:
            return ifaces["tun0"]
        return ifaces.get("eth0")
    except (OSError, ValueError):
        return None


def fmt_rate(n):
    n = max(0.0, float(n))
    for unit, scale in (("B/s", 1.0), ("KB/s", 1024.0), ("MB/s", 1024.0 ** 2), ("GB/s", 1024.0 ** 3)):
        if n < scale * 1000 or unit == "GB/s":
            val = n / scale
            return ("%.0f%s" if unit == "B/s" or val >= 100 else "%.1f%s") % (val, unit)


def _width_tier_for_width(width):
    if width >= 910:
        return 0
    if width >= 780:
        return 1
    return 2


def _cpu_style_for_pct(pct):
    if pct >= 80.0:
        return "cpu-high", "tip-err", "High"
    if pct >= 50.0:
        return "cpu-warn", "tip-warn", "Elevated"
    return "cpu-ok", "tip-ok", "Normal"


def fmt_bytes(n):
    n = max(0.0, float(n))
    for threshold, unit, decimals in BYTE_UNITS:
        if n >= threshold:
            return "%.*f%s" % (decimals, n / threshold, unit)
    return "%dB" % int(n)


class TrafficStore:
    def __init__(self, path, save_interval=TRAFFIC_SAVE_INTERVAL):
        self.path = path
        self.save_interval = save_interval
        self.day = ""
        self.month = ""
        self.day_rx = self.day_tx = 0
        self.month_rx = self.month_tx = 0
        self.all_rx = self.all_tx = 0
        self.last_rx = self.last_tx = None
        self.dirty = False
        self.last_save = 0.0

    def load(self, sample, cur_day, cur_month, now):
        rx, tx = sample if sample is not None else (None, None)
        if not os.path.exists(self.path):
            self._reset(rx, tx, cur_day, cur_month, now, persist=(sample is not None))
            return
        try:
            with open(self.path, "r") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("traffic state is not a dict")
            self.day = str(data.get("day", cur_day))
            self.month = str(data.get("month", cur_month))
            self.day_rx = max(0, int(data.get("day_rx", 0)))
            self.day_tx = max(0, int(data.get("day_tx", 0)))
            self.month_rx = max(0, int(data.get("month_rx", 0)))
            self.month_tx = max(0, int(data.get("month_tx", 0)))
            self.all_rx = max(0, int(data.get("all_rx", 0)))
            self.all_tx = max(0, int(data.get("all_tx", 0)))
            self.last_rx = rx
            self.last_tx = tx
            self.dirty = False
            self.last_save = now
            self.rollover(cur_day, cur_month)
        except (OSError, ValueError, TypeError) as exc:
            _log_err("traffic_load", exc)
            self._reset(rx, tx, cur_day, cur_month, now, persist=(sample is not None))

    def _reset(self, rx, tx, cur_day, cur_month, now, persist):
        self.day = cur_day
        self.month = cur_month
        self.day_rx = self.day_tx = 0
        self.month_rx = self.month_tx = 0
        self.all_rx = self.all_tx = 0
        self.last_rx = rx
        self.last_tx = tx
        self.dirty = persist
        self.last_save = now
        if persist:
            self.save(now, force=True)

    def rollover(self, cur_day, cur_month):
        if self.month != cur_month:
            self.month = cur_month
            self.month_rx = self.month_tx = 0
            self.dirty = True
        if self.day != cur_day:
            self.day = cur_day
            self.day_rx = self.day_tx = 0
            self.dirty = True

    def apply_delta(self, rx, tx):
        if self.last_rx is None or self.last_tx is None:
            self.last_rx, self.last_tx = rx, tx
            return 0, 0
        delta_rx = max(0, rx - self.last_rx) if rx >= self.last_rx else 0
        delta_tx = max(0, tx - self.last_tx) if tx >= self.last_tx else 0
        self.last_rx, self.last_tx = rx, tx
        if delta_rx or delta_tx:
            self.day_rx += delta_rx
            self.day_tx += delta_tx
            self.month_rx += delta_rx
            self.month_tx += delta_tx
            self.all_rx += delta_rx
            self.all_tx += delta_tx
            self.dirty = True
        return delta_rx, delta_tx

    def save(self, now, force=False):
        if not self.dirty:
            return False
        if not force and (now - self.last_save) < self.save_interval:
            return False
        tmp = self.path + ".tmp"
        payload = {
            "day": self.day,
            "month": self.month,
            "day_rx": self.day_rx,
            "day_tx": self.day_tx,
            "month_rx": self.month_rx,
            "month_tx": self.month_tx,
            "all_rx": self.all_rx,
            "all_tx": self.all_tx,
            "last_rx": self.last_rx or 0,
            "last_tx": self.last_tx or 0,
        }
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(tmp, "w") as f:
                json.dump(payload, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
            self.dirty = False
            self.last_save = now
            return True
        except OSError as exc:
            _log_err("traffic_save", exc)
            return False

    def format_summary(self):
        day_tot = self.day_rx + self.day_tx
        month_tot = self.month_rx + self.month_tx
        all_tot = self.all_rx + self.all_tx
        label = "Today %s · %s" % (fmt_bytes(day_tot), fmt_bytes(all_tot))
        rows = (
            ("Today", self.day, fmt_bytes(self.day_tx), fmt_bytes(self.day_rx), fmt_bytes(day_tot)),
            ("Month", self.month, fmt_bytes(self.month_tx), fmt_bytes(self.month_rx), fmt_bytes(month_tot)),
            ("Total", "All time", fmt_bytes(self.all_tx), fmt_bytes(self.all_rx), fmt_bytes(all_tot)),
        )
        return label, rows


IP_REFRESH = threading.Event()
_IP_LOCK = threading.Lock()
_IP_STATE = {
    "text": "Locating…",
    "last": 0.0,
    "ok": False,
    "busy": True,
    "seq": 0,
    "data": None,
}


def get_ip_snapshot():
    with _IP_LOCK:
        snap = dict(_IP_STATE)
        if snap["data"] is not None:
            snap["data"] = dict(snap["data"])
        return snap


def trigger_ip_refresh(min_interval):
    now = time.time()
    with _IP_LOCK:
        if _IP_STATE["busy"]:
            return None
        if now - _IP_STATE["last"] < min_interval:
            return None
        start_seq = _IP_STATE["seq"]
        _IP_STATE["busy"] = True
    IP_REFRESH.set()
    return start_seq


def _ip_str(j, key):
    return str(j.get(key) or "").strip()


def _format_ip_location(city, region, cc):
    if city and cc:
        return "%s, %s" % (city, cc)
    for part in (city, region, cc):
        if part:
            return part
    return "Unknown"


def parse_ip_response(j, now=None):
    cc, ip = _ip_str(j, "country"), _ip_str(j, "ip")
    city, region = _ip_str(j, "city"), _ip_str(j, "region")
    org, host = _ip_str(j, "org"), _ip_str(j, "hostname")
    tz, postal = _ip_str(j, "timezone"), _ip_str(j, "postal")
    loc_text = _format_ip_location(city, region, cc)
    area = " · ".join(x for x in (city, region, cc) if x) or "-"
    tz_pos = "  ".join(x for x in (tz, postal) if x) or "-"
    return {
        "text": ("%s · %s" % (loc_text, ip)) if ip else loc_text,
        "last": time.time() if now is None else now,
        "ok": True,
        "data": {
            "ip": ip or "-",
            "area": area,
            "tz_pos": tz_pos,
            "org": org or "-",
            "host": host,
        },
    }


def format_ip_error(prev_text, now=None):
    if "Locating" in prev_text or "Refreshing" in prev_text:
        text = "Location unavailable"
    else:
        text = prev_text
    return {
        "text": text,
        "last": time.time() if now is None else now,
        "ok": False,
        "data": None,
    }


def fetch_ip_once(prev_text):
    import urllib.request
    try:
        req = urllib.request.Request(IP_URL, headers={"User-Agent": "curl/8"})
        with urllib.request.urlopen(req, timeout=8) as r:
            j = json.load(r)
        return parse_ip_response(j)
    except Exception:
        return format_ip_error(prev_text)


def ip_worker():
    while True:
        IP_REFRESH.clear()
        with _IP_LOCK:
            _IP_STATE["busy"] = True
            prev_text = _IP_STATE["text"]
        new_state = fetch_ip_once(prev_text)
        with _IP_LOCK:
            _IP_STATE.update(new_state)
            _IP_STATE["busy"] = False
            _IP_STATE["seq"] += 1
        IP_REFRESH.wait(IP_INTERVAL if new_state["ok"] else IP_RETRY_INTERVAL)


class _X11Client:
    def __init__(self):
        self.lib = None
        self.dpy = None
        self._atoms = {}

    def get(self):
        if self.lib is not None:
            return self.lib, self.dpy
        import ctypes
        import ctypes.util
        path = ctypes.util.find_library("X11")
        if not path:
            return None, None
        xlib = ctypes.CDLL(path)
        xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
        xlib.XOpenDisplay.restype = ctypes.c_void_p
        xlib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        xlib.XDefaultRootWindow.restype = ctypes.c_ulong
        xlib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        xlib.XInternAtom.restype = ctypes.c_ulong
        xlib.XChangeProperty.argtypes = [
            ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
            ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int,
        ]
        xlib.XGetWindowProperty.argtypes = [
            ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long,
            ctypes.c_long, ctypes.c_int, ctypes.c_ulong,
            ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        xlib.XGetWindowProperty.restype = ctypes.c_int
        xlib.XFree.argtypes = [ctypes.c_void_p]
        xlib.XFlush.argtypes = [ctypes.c_void_p]
        self.lib = xlib
        self.dpy = xlib.XOpenDisplay(None)
        return self.lib, self.dpy

    def _get_ulong_prop(self, win, atom_name, max_len=1024):
        import ctypes
        xlib, dpy = self.get()
        if not xlib or not dpy:
            return None
        atom = self._atoms.get(atom_name)
        if atom is None:
            atom = xlib.XInternAtom(dpy, atom_name, False)
            self._atoms[atom_name] = atom
        act_type = ctypes.c_ulong()
        act_fmt = ctypes.c_int()
        nitems = ctypes.c_ulong()
        bytes_after = ctypes.c_ulong()
        prop_ptr = ctypes.c_void_p()
        rc = xlib.XGetWindowProperty(
            dpy, win, atom, 0, max_len, False, 0,
            ctypes.byref(act_type), ctypes.byref(act_fmt),
            ctypes.byref(nitems), ctypes.byref(bytes_after),
            ctypes.byref(prop_ptr),
        )
        if rc != 0 or not prop_ptr.value or act_fmt.value != 32:
            if prop_ptr.value:
                xlib.XFree(prop_ptr)
            return None
        try:
            arr = (ctypes.c_ulong * nitems.value).from_address(prop_ptr.value)
            return list(arr)
        finally:
            xlib.XFree(prop_ptr)

    def _intern_atom(self, xlib, dpy, name):
        atom = self._atoms.get(name)
        if atom is None:
            atom = xlib.XInternAtom(dpy, name, False)
            self._atoms[name] = atom
        return atom

    def _is_visible_on_ws(self, win, cur_ws, skip_atom, hidden_atom):
        ws = self._get_ulong_prop(win, b"_NET_WM_DESKTOP", 1)
        if ws and ws[0] != cur_ws and ws[0] != 0xFFFFFFFF:
            return False
        states = self._get_ulong_prop(win, b"_NET_WM_STATE", 32) or []
        return (skip_atom not in states) and (hidden_atom not in states)

    def count_workspace_windows(self):
        xlib, dpy = self.get()
        if not xlib or not dpy:
            return 0
        root = xlib.XDefaultRootWindow(dpy)
        cur = self._get_ulong_prop(root, b"_NET_CURRENT_DESKTOP", 1)
        if not cur:
            return 0
        clients = self._get_ulong_prop(root, b"_NET_CLIENT_LIST", 1024) or []
        skip_atom = self._intern_atom(xlib, dpy, b"_NET_WM_STATE_SKIP_TASKBAR")
        hidden_atom = self._intern_atom(xlib, dpy, b"_NET_WM_STATE_HIDDEN")
        return sum(1 for w in clients if self._is_visible_on_ws(w, cur[0], skip_atom, hidden_atom))


class Bar(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._configure_window()
        self._init_state()
        screen = self._install_css()
        self._build_layout()
        self.store.load(read_bytes(), time.strftime("%Y-%m-%d"), time.strftime("%Y-%m"), time.time())
        self._connect_events(screen)
        if not self._hidden:
            self._start_tick()

    def _configure_window(self):
        self.set_title("panel-bar")
        self.set_decorated(False)
        self.set_accept_focus(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.stick()
        self.set_size_request(-1, BAR_H)

    def _init_state(self):
        self.store = TrafficStore(TRAFFIC_FILE)
        self._badge_lbl, self._badge_col = _load_badge()
        self._sb_icons = _ensure_sb_icons()
        self._strut_sig = None
        self._ip_text = None
        self._ip_seq = -1
        self._width_tier = 0
        self._has_mem_limit = False
        self._last_d_str = ""
        self._last_day_tot = 0
        self._last_all_tot = 0
        self._ip_dot_cls = "dot-wait"
        self._ip_hover = False
        self._ip_spinning = False
        self._ip_poll_id = None
        self._ip_ok_id = None
        self._ip_spin_start_seq = -1
        self._time_text = None
        self._date_text = None
        self._time_sig = None
        self._net_markup = None
        self._total_text = None
        self._total_rows = None
        self._cpu_prev = _read_proc_stat()
        self._cpu_text = None
        self._cpu_cls = "cpu-ok"
        self._mem_level = 0
        self._mem_text = None
        self._mem_frac = -1.0
        self._mem_sig = None
        self._mem_tick = 0
        self._mem_notified = NOTIFY_NONE
        self._mem_notify_ts = 0.0
        self._hidden = os.path.exists(HIDDEN_FLAG)
        self._geom = None
        self._tick_id = None
        self._sync_queued = False
        self._last_tip_obj = None
        self._tip_roots = {}
        self._tip_grids = {}
        self.last_t = time.time()

    def _install_css(self):
        css = BAR_CSS_TEMPLATE.format(
            badge_bg=_hex_to_rgba(self._badge_col, 0.16),
            badge_border=_hex_to_rgba(self._badge_col, 0.55),
            badge_fg=self._badge_col,
        ).encode("utf-8")
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        screen = Gdk.Screen.get_default()
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        return screen

    def _make_section(self, cls, spacing=8, chip=True):
        b = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=spacing)
        b.set_valign(Gtk.Align.CENTER)
        if chip:
            b.get_style_context().add_class("chip")
        if cls:
            b.get_style_context().add_class(cls)
        return b

    def _make_vsep(self):
        s = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        s.get_style_context().add_class("vsep")
        return s

    def _make_tip_label(self, text, cls, xalign=0.0):
        lb = Gtk.Label(label=text)
        lb.set_xalign(xalign)
        lb.set_yalign(0.5)
        if cls:
            for c in cls.split():
                lb.get_style_context().add_class(c)
        return lb

    def _set_tip_cls(self, widget, new_cls):
        ctx = widget.get_style_context()
        for c in ("tip-title", "tip-sub", "tip-key", "tip-val", "tip-tot", "tip-muted",
                  "tip-up", "tip-dn", "tip-accent", "tip-ok", "tip-mid", "tip-warn", "tip-err",
                  "tip-dot-on", "tip-dot-off"):
            ctx.remove_class(c)
        for c in new_cls.split():
            ctx.add_class(c)

    def _make_tip_card(self, title, sub_text, sub_cls="tip-sub", col_spacing=12, row_spacing=4):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        lb_title = self._make_tip_label(title, "tip-title", 0.0)
        lb_sub = self._make_tip_label(sub_text, sub_cls, 1.0)
        hdr.pack_start(lb_title, False, False, 0)
        hdr.pack_end(lb_sub, False, False, 0)
        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        sep.get_style_context().add_class("tip-sep")
        grid = Gtk.Grid()
        grid.set_column_spacing(col_spacing)
        grid.set_row_spacing(row_spacing)
        root.pack_start(hdr, False, False, 0)
        root.pack_start(sep, False, False, 0)
        root.pack_start(grid, False, False, 0)
        return root, lb_sub, grid

    def _bind_custom_tooltip(self, widget, root):
        widget.set_has_tooltip(True)

        def _on_query(_w, _x, _y, _kbd, tooltip):
            parent = root.get_parent()
            if parent is not None and self._last_tip_obj is not tooltip:
                parent.remove(root)
            self._last_tip_obj = tooltip
            root.show_all()
            tooltip.set_custom(root)
            return True

        widget.connect("query-tooltip", _on_query)

    def _build_layout(self):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        box.set_margin_start(6)
        box.set_margin_end(6)
        box.set_valign(Gtk.Align.CENTER)
        self.add(box)
        if self._badge_lbl:
            badge = self._make_section("badge-chip", spacing=4, chip=False)
            lb = Gtk.Label(label="● " + self._badge_lbl)
            lb.get_style_context().add_class("badge-lbl")
            badge.pack_start(lb, False, False, 0)
            box.pack_start(badge, False, False, 0)
        box.pack_start(Gtk.Box(), True, True, 0)
        box.pack_start(self._build_net_box(), False, False, 0)
        box.pack_start(self._build_cpu_box(), False, False, 0)
        box.pack_start(self._build_mem_box(), False, False, 0)
        box.pack_start(self._build_time_box(), False, False, 0)
        box.pack_start(self._build_ip_box(), False, False, 0)

    def _build_net_box(self):
        self.netbox = self._make_section("net", spacing=6, chip=True)
        self.lb_net = Gtk.Label()
        self.net_vsep = self._make_vsep()
        self.net_vsep.set_no_show_all(True)
        self.lb_total = Gtk.Label()
        self.lb_total.get_style_context().add_class("total")
        self.lb_total.set_no_show_all(True)
        self.netbox.pack_start(self.lb_net, False, False, 0)
        self.netbox.pack_start(self.net_vsep, False, False, 0)
        self.netbox.pack_start(self.lb_total, False, False, 0)
        self.net_vsep.show()
        self.lb_total.show()

        root, _sub, grid = self._make_tip_card("Network Traffic", "tun0 · Local TZ", "tip-sub", col_spacing=12, row_spacing=4)
        self._net_tip_cells = []
        for r, name in enumerate(("Today", "Month", "Total")):
            c0 = self._make_tip_label(name, "tip-key", 0.0)
            c1 = self._make_tip_label("-", "tip-muted", 0.0)
            c2 = self._make_tip_label("↑ 0B", "tip-up", 1.0)
            c3 = self._make_tip_label("↓ 0B", "tip-dn", 1.0)
            c4 = self._make_tip_label("0B", "tip-tot", 1.0)
            for c, w in enumerate((c0, c1, c2, c3, c4)):
                grid.attach(w, c, r, 1, 1)
            self._net_tip_cells.append((c0, c1, c2, c3, c4))
        self._tip_roots["net"] = root
        self._tip_grids["net"] = grid
        self._bind_custom_tooltip(self.netbox, root)
        return self.netbox

    def _build_cpu_box(self):
        self.cpubox = self._make_section("cpu-box", spacing=4, chip=True)
        lb_lbl = Gtk.Label(label="CPU")
        lb_lbl.get_style_context().add_class("cpu-lbl")
        self.lb_cpu = Gtk.Label(label="0%")
        self.lb_cpu_ctx = self.lb_cpu.get_style_context()
        self.lb_cpu_ctx.add_class("cpu-val")
        self.lb_cpu_ctx.add_class("cpu-ok")
        self.cpubox.pack_start(lb_lbl, False, False, 0)
        self.cpubox.pack_start(self.lb_cpu, False, False, 0)

        root, _sub, grid = self._make_tip_card("CPU Usage", "Limit 6 cores", "tip-sub", col_spacing=16, row_spacing=4)
        grid.attach(self._make_tip_label("Current Load", "tip-key", 0.0), 0, 0, 1, 1)
        self._cpu_tip_val = self._make_tip_label("0%", "tip-ok", 1.0)
        grid.attach(self._cpu_tip_val, 1, 0, 1, 1)
        grid.attach(self._make_tip_label("Status", "tip-key", 0.0), 0, 1, 1, 1)
        self._cpu_tip_st = self._make_tip_label("Normal", "tip-ok", 1.0)
        grid.attach(self._cpu_tip_st, 1, 1, 1, 1)
        self._tip_roots["cpu"] = root
        self._tip_grids["cpu"] = grid
        self._bind_custom_tooltip(self.cpubox, root)
        return self.cpubox

    def _build_mem_box(self):
        self.membox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.membox.set_valign(Gtk.Align.CENTER)
        self.membox_ctx = self.membox.get_style_context()
        self.membox_ctx.add_class("mem-box")
        self.membox_ctx.add_class("mem-ok")
        self.lb_mem_lbl = Gtk.Label(label="RAM")
        self.lb_mem_lbl.get_style_context().add_class("mem-lbl")
        self.mem_bar = Gtk.ProgressBar()
        self.mem_bar.set_show_text(False)
        self.mem_bar.set_valign(Gtk.Align.CENTER)
        self.mem_bar.get_style_context().add_class("mem-bar")
        self.mem_bar.set_no_show_all(True)
        self.lb_mem_val = Gtk.Label()
        self.lb_mem_val.get_style_context().add_class("mem-val")
        self.membox.pack_start(self.lb_mem_lbl, False, False, 0)
        self.membox.pack_start(self.mem_bar, False, False, 0)
        self.membox.pack_start(self.lb_mem_val, False, False, 0)

        root, lb_sub, grid = self._make_tip_card("Container RAM", "● Healthy", "tip-ok", col_spacing=16, row_spacing=4)
        self._mem_tip_sub = lb_sub
        self._mem_tip_vals = {}
        for r, (key, label) in enumerate((
            ("active", "Active RAM"),
            ("anon", "Anon (processes)"),
            ("cache", "File Cache (A/I)"),
            ("total", "Total (incl.)"),
        )):
            grid.attach(self._make_tip_label(label, "tip-key", 0.0), 0, r, 1, 1)
            val_lb = self._make_tip_label("-", "tip-tot" if key == "active" else "tip-val", 1.0)
            grid.attach(val_lb, 1, r, 1, 1)
            self._mem_tip_vals[key] = val_lb
        lb_note = self._make_tip_label("Single-container limit only; WSL2 memory pool is shared.", "tip-muted", 0.0)
        root.pack_start(lb_note, False, False, 0)
        self._tip_roots["mem"] = root
        self._tip_grids["mem"] = grid
        self._bind_custom_tooltip(self.membox, root)
        return self.membox

    def _build_time_box(self):
        self.timebox = self._make_section("time", spacing=6, chip=True)
        self.lb_time = Gtk.Label()
        self.lb_time.get_style_context().add_class("time")
        self.time_vsep = self._make_vsep()
        self.time_vsep.set_no_show_all(True)
        self.lb_date = Gtk.Label()
        self.lb_date.get_style_context().add_class("date")
        self.lb_date.set_no_show_all(True)
        self.timebox.pack_start(self.lb_time, False, False, 0)
        self.timebox.pack_start(self.time_vsep, False, False, 0)
        self.timebox.pack_start(self.lb_date, False, False, 0)
        self.time_vsep.show()
        self.lb_date.show()

        root, lb_sub, grid = self._make_tip_card("World Timezones", "● UTC", "tip-accent", col_spacing=10, row_spacing=4)
        self._time_tip_sub = lb_sub
        self._zones = (
            ("Los Angeles", "America/Los_Angeles"),
            ("New York", "America/New_York"),
            ("Tokyo", "Asia/Tokyo"),
            ("Beijing", "Asia/Shanghai"),
            ("UTC", "UTC"),
        )
        self._time_tip_cells = []
        for r, (label, _zname) in enumerate(self._zones):
            c0 = self._make_tip_label("●", "tip-dot-off", 0.5)
            c1 = self._make_tip_label(label, "tip-key", 0.0)
            c2 = self._make_tip_label("--:--:--", "tip-val", 1.0)
            c3 = self._make_tip_label("--/--", "tip-muted", 1.0)
            for c, w in enumerate((c0, c1, c2, c3)):
                grid.attach(w, c, r, 1, 1)
            self._time_tip_cells.append((c0, c1, c2, c3))
        self._tip_roots["time"] = root
        self._tip_grids["time"] = grid
        self._bind_custom_tooltip(self.timebox, root)
        return self.timebox

    def _build_ip_box(self):
        self.ipbox = self._make_section("ip-box", spacing=5, chip=True)
        snap = get_ip_snapshot()
        self.lb_ip_dot = Gtk.Label(label="●")
        self.lb_ip_dot_ctx = self.lb_ip_dot.get_style_context()
        self.lb_ip_dot_ctx.add_class("ip-dot")
        self.lb_ip_dot_ctx.add_class("dot-wait")

        self.lb_ip = Gtk.Label()
        self.lb_ip.get_style_context().add_class("ip")
        self.lb_ip.set_text(snap["text"])
        self._ip_text = snap["text"]

        self.btn_refresh = Gtk.Button()
        self.btn_refresh.get_style_context().add_class("refresh")
        self.btn_refresh.set_can_focus(False)
        self.btn_refresh.set_relief(Gtk.ReliefStyle.NONE)
        self.btn_refresh.set_valign(Gtk.Align.CENTER)
        self.img_refresh = Gtk.Image.new_from_gicon(self._sb_icons["normal"], Gtk.IconSize.MENU)
        self.img_refresh.set_pixel_size(13)
        self.img_refresh.set_valign(Gtk.Align.CENTER)
        self.btn_refresh.add(self.img_refresh)
        self.btn_refresh.set_tooltip_text("Refresh exit IP")
        self.btn_refresh.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.btn_refresh.connect("enter-notify-event", self._on_refresh_enter)
        self.btn_refresh.connect("leave-notify-event", self._on_refresh_leave)
        self.btn_refresh.connect("clicked", self._click_refresh)

        self.ipbox.pack_start(self.lb_ip_dot, False, False, 0)
        self.ipbox.pack_start(self.lb_ip, False, False, 0)
        self.ipbox.pack_start(self._make_vsep(), False, False, 0)
        self.ipbox.pack_start(self.btn_refresh, False, False, 0)

        root, lb_sub, grid = self._make_tip_card("Proxy Exit", "● Locating…", "tip-warn", col_spacing=16, row_spacing=4)
        self._ip_tip_sub = lb_sub
        self._ip_tip_rows = {}
        for r, (key, label) in enumerate((
            ("ip", "Exit IP"),
            ("area", "Location"),
            ("tz_pos", "TZ / ZIP"),
            ("org", "ISP / Org"),
            ("host", "Hostname"),
        )):
            k_lb = self._make_tip_label(label, "tip-key", 0.0)
            v_lb = self._make_tip_label("-", "tip-accent" if key == "ip" else ("tip-sub" if key == "host" else "tip-val"), 1.0)
            grid.attach(k_lb, 0, r, 1, 1)
            grid.attach(v_lb, 1, r, 1, 1)
            self._ip_tip_rows[key] = (k_lb, v_lb)
        self._ip_tip_msg = self._make_tip_label("Querying proxy exit details…", "tip-muted", 0.0)
        self._ip_tip_msg.set_no_show_all(True)
        grid.attach(self._ip_tip_msg, 0, 5, 2, 1)
        self._ip_tip_rows["host"][0].set_no_show_all(True)
        self._ip_tip_rows["host"][1].set_no_show_all(True)
        self._tip_roots["ip"] = root
        self._tip_grids["ip"] = grid
        self._bind_custom_tooltip(self.ipbox, root)
        self._update_ip_tooltip(snap)
        return self.ipbox

    def _set_ip_dot_cls(self, cls):
        if cls == self._ip_dot_cls:
            return
        self.lb_ip_dot_ctx.remove_class(self._ip_dot_cls)
        self.lb_ip_dot_ctx.add_class(cls)
        self._ip_dot_cls = cls

    def _on_refresh_enter(self, *_):
        self._ip_hover = True
        if self._ip_ok_id is None:
            self.img_refresh.set_from_gicon(self._sb_icons["hover"], Gtk.IconSize.MENU)
            self.img_refresh.set_pixel_size(13)
        return False

    def _on_refresh_leave(self, *_):
        self._ip_hover = False
        if self._ip_ok_id is None:
            self.img_refresh.set_from_gicon(self._sb_icons["normal"], Gtk.IconSize.MENU)
            self.img_refresh.set_pixel_size(13)
        return False

    def _set_refresh_icon(self, key):
        self.img_refresh.set_from_gicon(self._sb_icons[key], Gtk.IconSize.MENU)
        self.img_refresh.set_pixel_size(13)

    def _restore_refresh_icon(self):
        self._ip_ok_id = None
        self._set_refresh_icon("hover" if self._ip_hover else "normal")
        return False

    def _poll_refresh_done(self):
        snap = get_ip_snapshot()
        if snap["seq"] > self._ip_spin_start_seq and not snap["busy"]:
            self._ip_poll_id = None
            self._ip_spinning = False
            self.btn_refresh.get_style_context().remove_class("spinning")
            self._apply_ip_snapshot(snap)
            if snap["ok"]:
                if self._ip_ok_id is not None:
                    GLib.source_remove(self._ip_ok_id)
                self._set_refresh_icon("ok")
                self._ip_ok_id = GLib.timeout_add(900, self._restore_refresh_icon)
            else:
                self._set_refresh_icon("hover" if self._ip_hover else "normal")
            return False
        return True

    def _click_refresh(self, *_):
        start_seq = trigger_ip_refresh(IP_HOVER_DEBOUNCE)
        if start_seq is None:
            return False
        self._ip_spin_start_seq = start_seq
        self._ip_spinning = True
        if self._ip_ok_id is not None:
            GLib.source_remove(self._ip_ok_id)
            self._ip_ok_id = None
        self._set_refresh_icon("hover" if self._ip_hover else "normal")
        self.btn_refresh.get_style_context().add_class("spinning")
        self._set_ip_dot_cls("dot-wait")
        if self._ip_poll_id is not None:
            GLib.source_remove(self._ip_poll_id)
        self._ip_poll_id = GLib.timeout_add(150, self._poll_refresh_done)
        return False

    def _update_ip_tooltip(self, snap):
        data = snap.get("data")
        if snap["ok"] and data:
            self._ip_tip_sub.set_text("● Transparent TUN Active")
            self._set_tip_cls(self._ip_tip_sub, "tip-ok")
            self._ip_tip_msg.hide()
            for key in ("ip", "area", "tz_pos", "org"):
                k_lb, v_lb = self._ip_tip_rows[key]
                k_lb.show()
                v_lb.set_text(data[key])
                v_lb.show()
            hk, hv = self._ip_tip_rows["host"]
            if data["host"]:
                hv.set_text(data["host"])
                hk.show()
                hv.show()
            else:
                hk.hide()
                hv.hide()
        else:
            for key in ("ip", "area", "tz_pos", "org", "host"):
                k_lb, v_lb = self._ip_tip_rows[key]
                k_lb.hide()
                v_lb.hide()
            if snap["busy"] and snap["seq"] == 0:
                self._ip_tip_sub.set_text("● Locating…")
                self._set_tip_cls(self._ip_tip_sub, "tip-warn")
                self._ip_tip_msg.set_text("Querying proxy exit details…")
            else:
                self._ip_tip_sub.set_text("● Lookup Failed")
                self._set_tip_cls(self._ip_tip_sub, "tip-err")
                self._ip_tip_msg.set_text("Retrying automatically, or click refresh.")
            self._ip_tip_msg.show()

    def _format_ip_display(self, snap):
        if self._width_tier >= 2 and snap.get("ok") and snap.get("data") and snap["data"].get("ip"):
            return snap["data"]["ip"]
        return snap["text"]

    def _format_total_display(self):
        if self._width_tier == 1:
            return "Today %s" % fmt_bytes(self._last_day_tot)
        return "Today %s · %s" % (fmt_bytes(self._last_day_tot), fmt_bytes(self._last_all_tot))

    def _format_date_display(self, d_str):
        if self._width_tier == 1 and len(d_str) >= 10:
            return d_str[5:]
        return d_str

    def _apply_width_tier(self, width):
        tier = _width_tier_for_width(width)
        if tier == self._width_tier:
            return
        self._width_tier = tier
        if tier < 2:
            self.net_vsep.show()
            self.lb_total.show()
            self.time_vsep.show()
            self.lb_date.show()
        else:
            self.net_vsep.hide()
            self.lb_total.hide()
            self.time_vsep.hide()
            self.lb_date.hide()
        if self._has_mem_limit and tier < 2:
            self.mem_bar.show()
        else:
            self.mem_bar.hide()
        if self._last_d_str:
            self._date_text = None
            d_disp = self._format_date_display(self._last_d_str)
            self._date_text = d_disp
            self.lb_date.set_text(d_disp)
        self._total_text = None
        tot_disp = self._format_total_display()
        self._total_text = tot_disp
        self.lb_total.set_text(tot_disp)
        self._ip_text = None
        self._apply_ip_snapshot(get_ip_snapshot())

    def _apply_ip_snapshot(self, snap):
        disp = self._format_ip_display(snap)
        if disp != self._ip_text:
            self._ip_text = disp
            self.lb_ip.set_text(disp)
        if snap["seq"] != self._ip_seq:
            self._ip_seq = snap["seq"]
            self._update_ip_tooltip(snap)
        if not self._ip_spinning:
            if snap["ok"]:
                self._set_ip_dot_cls("dot-ok")
            elif snap["busy"] and snap["seq"] == 0:
                self._set_ip_dot_cls("dot-wait")
            else:
                self._set_ip_dot_cls("dot-err")

    def _connect_events(self, screen):
        self.connect("realize", self._on_realize)
        screen.connect("size-changed", self._on_screen_event)
        screen.connect("monitors-changed", self._on_screen_event)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, self._on_sigusr1)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, self._on_quit)
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, self._on_quit)
        GLib.timeout_add_seconds(2, self.maintain)

    def _on_realize(self, *_):
        self._geom = None
        self._schedule_maintain()

    def _on_screen_event(self, *_):
        self._schedule_maintain()

    def _update_cpu(self):
        cur = _read_proc_stat()
        if cur is None or self._cpu_prev is None:
            self._cpu_prev = cur
            return
        dt_tot = cur[0] - self._cpu_prev[0]
        dt_idle = cur[1] - self._cpu_prev[1]
        self._cpu_prev = cur
        if dt_tot <= 0:
            return
        pct = max(0.0, min(100.0, ((dt_tot - dt_idle) * 100.0) / dt_tot))
        txt = "%.0f%%" % pct
        cls, tip_cls, st_t = _cpu_style_for_pct(pct)
        if cls != self._cpu_cls:
            self.lb_cpu_ctx.remove_class(self._cpu_cls)
            self.lb_cpu_ctx.add_class(cls)
            self._cpu_cls = cls
        if txt != self._cpu_text:
            self._cpu_text = txt
            self.lb_cpu.set_text(txt)
            self._cpu_tip_val.set_text(txt)
            self._cpu_tip_st.set_text(st_t)
            self._set_tip_cls(self._cpu_tip_val, tip_cls)
            self._set_tip_cls(self._cpu_tip_st, tip_cls)

    def _set_mem_level_class(self, level):
        if level == self._mem_level:
            return
        self.membox_ctx.remove_class(MEM_LEVEL_BY_ID[self._mem_level][3])
        self.membox_ctx.add_class(MEM_LEVEL_BY_ID[level][3])
        self._mem_level = level

    def _check_mem_notify(self, pct, active_gb, lim_gb):
        if pct < NOTIFY_HIGH_RESET:
            self._mem_notified = NOTIFY_NONE
            return
        if self._mem_notified == NOTIFY_CRIT and pct < NOTIFY_CRIT_DROP:
            self._mem_notified = NOTIFY_HIGH
            return
        now = time.time()
        target = NOTIFY_CRIT if pct >= NOTIFY_CRIT_ENTER else (NOTIFY_HIGH if pct >= NOTIFY_HIGH_ENTER else NOTIFY_NONE)
        if target > self._mem_notified and (now - self._mem_notify_ts) >= MEM_NOTIFY_COOLDOWN:
            self._mem_notified = target
            self._mem_notify_ts = now
            send_mem_notification(pct, active_gb, lim_gb, critical=(target == NOTIFY_CRIT))

    def _sync_mem_bar(self, view):
        show_bar = bool(view["has_limit"]) and self._width_tier < 2
        if not show_bar:
            if self.mem_bar.get_visible():
                self.mem_bar.hide()
            return
        if not self.mem_bar.get_visible():
            self.mem_bar.show()
        if view["frac"] != self._mem_frac:
            self._mem_frac = view["frac"]
            self.mem_bar.set_fraction(view["frac"])
        self._check_mem_notify(view["pct"], view["a_gb"], view["l_gb"])

    def _sync_mem_tooltip(self, view):
        if view["has_limit"]:
            act_str = "%.2f / %.2f GiB (%.1f%%)" % (view["a_gb"], view["l_gb"], view["pct"])
        else:
            act_str = "%.2f GiB" % view["a_gb"]
        sig = (view["st_lbl"], view["st_cls"], act_str, "%.2f" % view["anon_gb"],
               "%.2f" % view["act_file_gb"], "%.2f" % view["inact_gb"], "%.2f" % view["cur_gb"])
        if sig == self._mem_sig:
            return
        self._mem_sig = sig
        self._mem_tip_sub.set_text(view["st_lbl"])
        self._set_tip_cls(self._mem_tip_sub, view["st_cls"])
        self._mem_tip_vals["active"].set_text(act_str)
        self._mem_tip_vals["anon"].set_text("%.2f GiB" % view["anon_gb"])
        self._mem_tip_vals["cache"].set_text("%.2f / %.2f GiB" % (view["act_file_gb"], view["inact_gb"]))
        self._mem_tip_vals["total"].set_text("%.2f GiB" % view["cur_gb"])

    def _update_mem(self):
        sample = read_mem()
        if sample is None:
            return
        view = build_mem_view(sample, self._mem_level)
        self._set_mem_level_class(view["level"])
        self._has_mem_limit = bool(view["has_limit"])
        self._sync_mem_bar(view)
        if view["text"] != self._mem_text:
            self._mem_text = view["text"]
            self.lb_mem_val.set_text(view["text"])
        self._sync_mem_tooltip(view)

    def _apply_hidden(self, want_hidden):
        want_hidden = bool(want_hidden)
        if want_hidden == self._hidden:
            return
        self._hidden = want_hidden
        self._geom = None
        self._strut_sig = None
        if self._hidden:
            self._stop_tick()
            self.hide()
        else:
            self.show_all()
            self._start_tick()
        self._schedule_maintain()

    def _on_sigusr1(self):
        self._apply_hidden(os.path.exists(HIDDEN_FLAG))
        return True

    def _on_quit(self):
        self._stop_tick()
        self.store.save(time.time(), force=True)
        Gtk.main_quit()
        return False

    def _schedule_maintain(self):
        if self._sync_queued:
            return
        self._sync_queued = True
        GLib.idle_add(self._run_scheduled_maintain)

    def _run_scheduled_maintain(self):
        self._sync_queued = False
        self.maintain()
        return False

    def _start_tick(self):
        if self._tick_id is None:
            self.tick()
            self._tick_id = GLib.timeout_add_seconds(1, self.tick)

    def _stop_tick(self):
        if self._tick_id is not None:
            GLib.source_remove(self._tick_id)
            self._tick_id = None

    def maintain(self):
        try:
            display = Gdk.Display.get_default()
            if display is None:
                return True
            monitor = display.get_primary_monitor() or display.get_monitor(0)
            if monitor is None:
                return True
            flag_hidden = os.path.exists(HIDDEN_FLAG)
            if flag_hidden != self._hidden:
                self._apply_hidden(flag_hidden)
            g = monitor.get_geometry()
            scale = max(1, monitor.get_scale_factor())
            self._apply_width_tier(g.width)
            geom = (g.x, g.y, g.width, g.height)
            if not self._hidden:
                if geom != self._geom:
                    self._geom = geom
                    self.resize(g.width, BAR_H)
                    self.move(g.x, g.y + PANEL_H)
                    self.set_size_request(g.width, BAR_H)
                if not self.get_visible():
                    self.show_all()
            self._update_strut(g, scale)
        except Exception as exc:
            _log_err("maintain", exc)
        return True

    def _update_strut(self, g, scale=1):
        gw = self.get_window()
        if gw is None or not isinstance(gw, GdkX11.X11Window):
            return
        top_px = 0 if self._hidden else (PANEL_H + BAR_H) * scale
        start_x = g.x * scale
        end_x = (g.x + g.width) * scale - 1
        sig = (g.x, g.y, g.width, g.height, scale, top_px)
        if sig == self._strut_sig:
            return
        if not hasattr(self, "_x11"):
            self._x11 = _X11Client()
        xlib, dpy = self._x11.get()
        if not xlib or not dpy:
            return
        import ctypes
        xid = gw.get_xid()
        cardinal = xlib.XInternAtom(dpy, b"CARDINAL", False)
        arr12 = (ctypes.c_ulong * 12)(0, 0, top_px, 0, 0, 0, 0, 0, start_x, end_x, 0, 0)
        arr4 = (ctypes.c_ulong * 4)(0, 0, top_px, 0)
        xlib.XChangeProperty(dpy, xid, xlib.XInternAtom(dpy, b"_NET_WM_STRUT_PARTIAL", False),
                             cardinal, 32, 0, arr12, 12)
        xlib.XChangeProperty(dpy, xid, xlib.XInternAtom(dpy, b"_NET_WM_STRUT", False),
                             cardinal, 32, 0, arr4, 4)
        xlib.XFlush(dpy)
        self._strut_sig = sig

    def _resolve_current_tz(self):
        cur_tz = os.environ.get("TZ", "").strip()
        if cur_tz:
            return cur_tz
        try:
            with open("/etc/timezone", "r") as f:
                return f.read().strip() or "UTC"
        except OSError:
            return "UTC"

    def _update_zone_row(self, cells, dt_z, is_cur):
        c0, c1, c2, c3 = cells
        self._set_tip_cls(c0, "tip-dot-on" if is_cur else "tip-dot-off")
        self._set_tip_cls(c1, "tip-accent" if is_cur else "tip-key")
        c2.set_text(dt_z.strftime("%H:%M:%S"))
        self._set_tip_cls(c2, "tip-tot" if is_cur else "tip-val")
        c3.set_text(dt_z.strftime("%m-%d"))

    def _update_world_time_tip(self):
        cur_tz = self._resolve_current_tz()
        off = datetime.now().astimezone().strftime("%z")
        off_fmt = ("UTC%s:%s" % (off[:3], off[3:])) if len(off) == 5 else "UTC"
        self._time_tip_sub.set_text("● %s (%s)" % (cur_tz, off_fmt))
        if ZoneInfo is None:
            return
        now_utc = datetime.now(timezone.utc)
        for cells, (_label, zname) in zip(self._time_tip_cells, self._zones):
            self._update_zone_row(cells, now_utc.astimezone(ZoneInfo(zname)), zname == cur_tz)

    def _refresh_labels(self, delta_rx, delta_tx, dt, t_str, d_str):
        if t_str != self._time_text:
            self._time_text = t_str
            self.lb_time.set_text(t_str)
            self._update_world_time_tip()
        self._last_d_str = d_str
        d_disp = self._format_date_display(d_str)
        if d_disp != self._date_text:
            self._date_text = d_disp
            self.lb_date.set_text(d_disp)
        net_markup = '<span foreground="#e5c07b">↑ %s</span>  <span foreground="#98c379">↓ %s</span>' % (
            fmt_rate(delta_tx / dt), fmt_rate(delta_rx / dt)
        )
        if net_markup != self._net_markup:
            self._net_markup = net_markup
            self.lb_net.set_markup(net_markup)
        self._last_day_tot = self.store.day_rx + self.store.day_tx
        self._last_all_tot = self.store.all_rx + self.store.all_tx
        _full_str, total_rows = self.store.format_summary()
        tot_disp = self._format_total_display()
        if tot_disp != self._total_text:
            self._total_text = tot_disp
            self.lb_total.set_text(tot_disp)
        if total_rows != self._total_rows:
            self._total_rows = total_rows
            for cells, (name, scope, up_s, dn_s, tot_s) in zip(self._net_tip_cells, total_rows):
                cells[0].set_text(name)
                cells[1].set_text(scope)
                cells[2].set_text("↑ " + up_s)
                cells[3].set_text("↓ " + dn_s)
                cells[4].set_text(tot_s)
        self._apply_ip_snapshot(get_ip_snapshot())

    def tick(self):
        if self._hidden:
            self._tick_id = None
            return False
        now = time.time()
        t_str = time.strftime("%H:%M:%S")
        d_str = time.strftime("%Y-%m-%d")
        self.store.rollover(d_str, d_str[:7])
        if self._mem_tick % 2 == 0:
            self._update_mem()
            self._update_cpu()
        self._mem_tick += 1

        sample = read_bytes()
        dt = max(1.0, now - self.last_t)
        if sample is not None:
            delta_rx, delta_tx = self.store.apply_delta(sample[0], sample[1])
            self.last_t = now
        else:
            delta_rx = delta_tx = 0

        self._refresh_labels(delta_rx, delta_tx, dt, t_str, d_str)
        self.store.save(now, force=False)
        return True


if __name__ == "__main__":
    LOCK = _acquire_lock()
    threading.Thread(target=ip_worker, daemon=True).start()
    w = Bar()
    if not w._hidden:
        w.show_all()
    Gtk.main()
'''


def write_lf(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def set_xfconf_prop(xml_text, name, ptype, value):
    new_line = f'    <property name="{name}" type="{ptype}" value="{value}"/>'
    pat = re.compile(rf'^[ \t]*<property name="{re.escape(name)}"\s+[^>]*/>', re.MULTILINE)
    if pat.search(xml_text):
        return pat.sub(new_line, xml_text, count=1)
    return xml_text.replace("  </property>\n</channel>", f"{new_line}\n  </property>\n</channel>", 1)


def _update_xsettings(xfconf_dir, gtk_theme, icon_theme, cursor_theme):
    # 1. xsettings.xml
    os.makedirs(xfconf_dir, exist_ok=True)
    xset_path = os.path.join(xfconf_dir, "xsettings.xml")
    if os.path.isfile(xset_path):
        with open(xset_path, "r", encoding="utf-8") as f:
            xset = f.read()
    else:
        xset = '<?xml version="1.0" encoding="UTF-8"?>\n<channel name="xsettings" version="1.0">\n  <property name="Net" type="empty">\n  </property>\n</channel>\n' 
    for k, t, v in [
        ("ThemeName", "string", gtk_theme),
        ("IconThemeName", "string", icon_theme),
        ("CursorThemeName", "string", cursor_theme),
        ("CursorThemeSize", "int", "48"),
        ("DPI", "int", "96"),
        ("WindowScalingFactor", "int", "2"),
        ("FontName", "string", "Segoe UI 10"),
        ("MonospaceFontName", "string", "JetBrains Mono 10"),
        ("Antialias", "int", "1"),
        ("Hinting", "int", "1"),
        ("HintStyle", "string", "hintslight"),
        ("RGBA", "string", "rgb"),
    ]:
        xset = set_xfconf_prop(xset, k, t, v)
    write_lf(xset_path, xset)



def _update_xfwm4(xfconf_dir, xfwm4_theme):
    # 2. xfwm4.xml
    xfwm_path = os.path.join(xfconf_dir, "xfwm4.xml")
    if os.path.isfile(xfwm_path):
        with open(xfwm_path, "r", encoding="utf-8") as f:
            xfwm = f.read()
    else:
        xfwm = '<?xml version="1.0" encoding="UTF-8"?>\n<channel name="xfwm4" version="1.0">\n  <property name="general" type="empty">\n  </property>\n</channel>\n' 
    xfwm = set_xfconf_prop(xfwm, "theme", "string", xfwm4_theme)
    xfwm = set_xfconf_prop(xfwm, "use_compositing", "bool", "false")
    write_lf(xfwm_path, xfwm)



def _write_panel_config(data_dir, xfconf_dir):
    # 3. xfce4-panel.xml (确定性完整模板 + ElementTree 校验) + whiskermenu-1.rc + launcher-12
    import xml.etree.ElementTree as ET
    l11_dir = os.path.join(data_dir, ".config", "xfce4", "panel", "launcher-11")
    l11_files = sorted(f for f in os.listdir(l11_dir) if f.endswith(".desktop")) if os.path.isdir(l11_dir) else []
    l11_item = l11_files[0] if l11_files else "1.desktop"

    panel_xml = f"""<?xml version="1.1" encoding="UTF-8"?>

<channel name="xfce4-panel" version="1.0">
  <property name="configver" type="int" value="2"/>
  <property name="panels" type="array">
    <value type="int" value="1"/>
    <property name="dark-mode" type="bool" value="true"/>
    <property name="panel-1" type="empty">
      <property name="position" type="string" value="p=6;x=0;y=0"/>
      <property name="length" type="uint" value="100"/>
      <property name="position-locked" type="bool" value="true"/>
      <property name="icon-size" type="uint" value="18"/>
      <property name="size" type="uint" value="34"/>
      <property name="plugin-ids" type="array">
        <value type="int" value="1"/>
        <value type="int" value="2"/>
        <value type="int" value="3"/>
        <value type="int" value="4"/>
        <value type="int" value="5"/>
        <value type="int" value="6"/>
        <value type="int" value="7"/>
        <value type="int" value="12"/>
        <value type="int" value="11"/>
        <value type="int" value="10"/>
      </property>
    </property>
  </property>
  <property name="plugins" type="empty">
    <property name="plugin-1" type="string" value="whiskermenu">
      <property name="button-title" type="string" value="Apps"/>
      <property name="button-icon" type="string" value="/config/.local/share/icons/hicolor/goldcage-menu.png"/>
      <property name="show-button-title" type="bool" value="false"/>
      <property name="show-button-icon" type="bool" value="true"/>
      <property name="show-command-profile" type="bool" value="false"/>
      <property name="position-search-alternate" type="bool" value="true"/>
      <property name="position-commands-alternate" type="bool" value="true"/>
      <property name="menu-width" type="int" value="500"/>
      <property name="menu-height" type="int" value="540"/>
      <property name="favorites" type="array">
        <value type="string" value="google-chrome.desktop"/>
        <value type="string" value="com.anthropic.Claude.desktop"/>
        <value type="string" value="antigravity-ide.desktop"/>
        <value type="string" value="claude-code.desktop"/>
        <value type="string" value="xfce4-terminal.desktop"/>
        <value type="string" value="thunar.desktop"/>
      </property>
    </property>
    <property name="plugin-2" type="string" value="smarttasklist"/>
    <property name="plugin-3" type="string" value="separator">
      <property name="expand" type="bool" value="false"/>
      <property name="style" type="uint" value="0"/>
    </property>
    <property name="plugin-4" type="string" value="pager">
      <property name="rows" type="uint" value="1"/>
      <property name="workspace-scrolling" type="bool" value="true"/>
    </property>
    <property name="plugin-5" type="string" value="separator">
      <property name="style" type="uint" value="0"/>
    </property>
    <property name="plugin-6" type="string" value="systray">
      <property name="square-icons" type="bool" value="true"/>
      <property name="known-items" type="array">
        <value type="string" value="Claude_status_icon_1"/>
      </property>
    </property>
    <property name="plugin-7" type="string" value="separator">
      <property name="style" type="uint" value="0"/>
    </property>
    <property name="plugin-12" type="string" value="launcher">
      <property name="items" type="array">
        <value type="string" value="1.desktop"/>
      </property>
    </property>
    <property name="plugin-11" type="string" value="launcher">
      <property name="items" type="array">
        <value type="string" value="{l11_item}"/>
      </property>
    </property>
    <property name="plugin-10" type="string" value="actions"/>
  </property>
</channel>
"""
    ET.fromstring(panel_xml)
    write_lf(os.path.join(xfconf_dir, "xfce4-panel.xml"), panel_xml)
    write_lf(os.path.join(data_dir, ".config", "xfce4", "panel", "whiskermenu-1.rc"), WHISKERMENU_RC)

    # Generate 72x72 panel-tips.png icon matching statusbar-toggle.png style
    from PIL import Image, ImageDraw
    tips_icon_path = os.path.join(data_dir, ".local", "share", "icons", "hicolor", "panel-tips.png")
    os.makedirs(os.path.dirname(tips_icon_path), exist_ok=True)
    im = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    col = (216, 222, 233, 255)
    dr.ellipse([10, 10, 62, 62], outline=col, width=4)
    dr.ellipse([32, 20, 40, 28], fill=col)
    dr.rounded_rectangle([32, 33, 40, 52], radius=3, fill=col)
    im.save(tips_icon_path, "PNG")

    launcher12_desktop = (
        "[Desktop Entry]\n"
        "Version=1.0\n"
        "Type=Application\n"
        "Name=Setup & Style Guide\n"
        "Comment=Network, workspace, and personalization guide\n"
        "Exec=/config/.local/bin/panel-tips\n"
        "Icon=/config/.local/share/icons/hicolor/panel-tips.png\n"
        "Terminal=false\n"
        "StartupNotify=false\n"
        "Categories=Utility;\n"
    )
    write_lf(os.path.join(data_dir, ".config", "xfce4", "panel", "launcher-12", "1.desktop"), launcher12_desktop)
    with open(os.path.join(os.path.dirname(__file__), "panel_tips.py"), "r", encoding="utf-8") as tf:
        write_lf(os.path.join(data_dir, ".local", "bin", "panel-tips"), tf.read())



def _write_gtk_css(data_dir, accent):
    # 4. gtk-3.0/gtk.css
    gtk_css = f"""/* Panel dark theme styling (34px height) */
#xfce4-panel,
.xfce4-panel {{
    background-color: #1e2028;
    border-bottom: 1px solid #2e3240;
    color: #c0caf5;
}}
#xfce4-panel .plugin,
.xfce4-panel .plugin {{
    margin-left: 4px;
    margin-right: 4px;
}}
#whiskermenu-button,
#applicationmenu-button {{
    padding-left: 10px;
    padding-right: 10px;
    border-radius: 5px;
}}
#whiskermenu-button:hover,
#applicationmenu-button:hover {{
    background-color: rgba(255, 255, 255, 0.08);
}}
XfceTasklist {{
    -XfceTasklist-max-button-length: 155;
    -XfceTasklist-min-button-length: 56;
}}
.xfce4-panel .tasklist button,
#tasklist-button,
.smart-task-btn {{
    padding: 0 8px;
    margin: 2px 0px;
    border-radius: 5px;
    border-bottom: 2px solid transparent;
    background: transparent;
    color: #c0caf5;
    box-shadow: none;
    min-height: 0;
    min-width: 0;
}}
.xfce4-panel .tasklist button:hover,
#tasklist-button:hover,
.smart-task-btn:hover {{
    background-color: rgba(255, 255, 255, 0.08);
    color: #ffffff;
}}
.xfce4-panel .tasklist button:checked,
#tasklist-button:checked,
.smart-task-btn.active-win {{
    background-color: rgba(255, 255, 255, 0.11);
    border-bottom: 2px solid {accent};
    color: #f8f9fa;
}}
.smart-task-btn.minimized-win {{
    opacity: 0.58;
}}
.smart-task-btn.icon-only {{
    padding: 0 4px;
}}
#actions-button,
#actions-button:hover,
#actions-button:active,
#actions-button:checked {{
    min-width: 24px;
    min-height: 24px;
    padding: 3px 6px;
    margin: 2px 2px;
    border-radius: 5px;
    background-image: -gtk-scaled(url("file:///config/.local/share/icons/hicolor/user-avatar-22.png"), url("file:///config/.local/share/icons/hicolor/user-avatar-44.png"));
    background-size: 20px 20px;
    background-repeat: no-repeat;
    background-position: center;
}}
#actions-button:hover,
#actions-button:checked {{
    background-color: rgba(255, 255, 255, 0.10);
}}
#actions-button label {{
    font-size: 0px;
    color: transparent;
    min-width: 0;
    min-height: 0;
    padding: 0;
    margin: 0;
}}
menu,
.menu,
.context-menu {{
    background-color: #1e2028;
    border: 1px solid #3b4252;
    border-radius: 0px;
    padding: 4px 0;
}}
menu menuitem,
.menu menuitem {{
    color: #e5e9f0;
    padding: 5px 12px;
}}
menu menuitem image,
.menu menuitem image {{
    color: #e5e9f0;
    opacity: 1;
}}
menu menuitem:hover,
.menu menuitem:hover {{
    background-color: rgba(122, 162, 247, 0.24);
    color: #ffffff;
}}
menu menuitem:disabled,
.menu menuitem:disabled {{
    color: #7f849c;
}}
menu menuitem arrow,
.menu menuitem arrow {{
    color: #e5e9f0;
}}
menu menuitem:disabled image,
.menu menuitem:disabled image {{
    opacity: 0.55;
}}
menu separator {{
    background-color: #2e3240;
    margin: 4px 8px;
}}
wnck-pager {{
    background-color: #262936;
    border: 1px solid #3b4252;
    border-radius: 4px;
    padding: 2px;
}}
wnck-pager:selected {{
    background-color: {accent};
}}
wnck-pager:hover {{
    background-color: rgba(255, 255, 255, 0.14);
}}
tooltip,
tooltip.background {{
    background-color: #1e2028;
    border: 1px solid #3b4252;
    border-radius: 0px;
    color: #c0caf5;
}}
tooltip > box {{
    padding: 10px 14px;
}}
tooltip label {{
    font: 12px 'Segoe UI', sans-serif;
    font-feature-settings: "tnum";
    color: #e5e9f0;
}}
"""
    write_lf(os.path.join(data_dir, ".config", "gtk-3.0", "gtk.css"), gtk_css)



def _write_statusbar_bundle(data_dir, label, accent):
    # 5. badge + panel-statusbar
    old_badge = os.path.join(data_dir, ".config", "goldcage-badge.json")
    if os.path.exists(old_badge):
        os.remove(old_badge)
    write_lf(
        os.path.join(data_dir, ".config", "panel-badge.json"),
        json.dumps({"label": label, "color": accent}) + "\n",
    )
    write_lf(os.path.join(data_dir, ".local", "bin", "panel-statusbar"), PANEL_STATUSBAR_PY)

    # 6. terminalrc
    write_lf(os.path.join(data_dir, ".config", "xfce4", "terminal", "terminalrc"), TERMINAL_RC)



def _dir_size_bytes(path):
    total = 0
    for r, _ds, fs in os.walk(path):
        for fn in fs:
            try:
                total += os.path.getsize(os.path.join(r, fn))
            except OSError:
                pass
    return total


def _cleanup_entry(path):
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            size = _dir_size_bytes(path)
            shutil.rmtree(path, ignore_errors=True)
            return size
        size = os.path.getsize(path)
        os.remove(path)
        return size
    except OSError:
        return 0


def _cleanup_old_caches(data_dir):
    removed_old = 0
    for old_f in glob.glob(os.path.join(data_dir, ".local", "bin", "agy.*.old")):
        os.remove(old_f)
        removed_old += 1
    cache_dir = os.path.join(data_dir, ".cache")
    freed_bytes = 0
    if os.path.isdir(cache_dir):
        freed_bytes = sum(_cleanup_entry(os.path.join(cache_dir, e)) for e in os.listdir(cache_dir))
    return removed_old, freed_bytes


def apply_instance(data_dir, label, accent, gtk_theme, xfwm4_theme, icon_theme, cursor_theme):
    xfconf_dir = os.path.join(data_dir, ".config", "xfce4", "xfconf", "xfce-perchannel-xml")
    _update_xsettings(xfconf_dir, gtk_theme, icon_theme, cursor_theme)
    _update_xfwm4(xfconf_dir, xfwm4_theme)
    _write_panel_config(data_dir, xfconf_dir)
    _write_gtk_css(data_dir, accent)
    _write_statusbar_bundle(data_dir, label, accent)
    removed_old, freed_bytes = _cleanup_old_caches(data_dir)
    print(f"[{label}] Styling applied. Removed {removed_old} .old files, cleared {freed_bytes / (1024*1024):.1f} MB old .cache.")

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Apply Lyngvi dark theme, adaptive panel, and dual statusbar to a container data dir.")
    ap.add_argument("--data-dir", required=True, help="Path to the instance data/ directory (mounted as /config in container)")
    ap.add_argument("--label", default="Lyngvi", help="Badge label shown on the left of the second status row")
    ap.add_argument("--accent", default=DEFAULT_ACCENT, help="Hex accent color for badge and active workspace indicator")
    ap.add_argument("--gtk-theme", default="Orchis-Dark-Compact")
    ap.add_argument("--xfwm4-theme", default="Orchis-Dark-4K")
    ap.add_argument("--icon-theme", default="Papirus-Dark")
    ap.add_argument("--cursor-theme", default="Bibata-Modern-Classic")
    args = ap.parse_args()
    apply_instance(args.data_dir, args.label, args.accent, args.gtk_theme, args.xfwm4_theme, args.icon_theme, args.cursor_theme)
