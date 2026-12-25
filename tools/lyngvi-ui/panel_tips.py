#!/usr/bin/env python3
"""GoldCage top-bar Setup & Style Guide popup (single-instance toggle)."""
import fcntl
import json
import os
import subprocess
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gtk, Gdk, GdkPixbuf

LOCK_PATH = "/tmp/goldcage-panel-tips.lock"
STATE_PATH = "/tmp/avatar-state.json"
PREVIEW_PATH = "/tmp/avatar-preview.png"
BADGE_PATH = os.path.expanduser("~/.config/panel-badge.json")

CSS = b"""
window {
    background-color: #1e2028;
    border: 1px solid #3b4252;
    border-radius: 0px;
    color: #c0caf5;
}
.title {
    font: bold 14px 'Segoe UI', sans-serif;
    color: #f8f9fa;
}
.sub {
    font: 12px 'Segoe UI', sans-serif;
    color: #9aa5ce;
}
.card {
    background-color: #262936;
    border: 1px solid #323646;
    border-radius: 6px;
    padding: 10px 12px;
}
.sec-title {
    font: bold 12px 'Segoe UI', sans-serif;
    color: #7dcfff;
}
.body {
    font: 12px 'Segoe UI', sans-serif;
    color: #c0caf5;
}
.muted {
    font: 11px 'Segoe UI', sans-serif;
    color: #8c95a6;
}
button.act {
    background-color: #2e3446;
    color: #e5e9f0;
    border: 1px solid #434c5e;
    border-radius: 5px;
    padding: 5px 10px;
    font: bold 12px 'Segoe UI', sans-serif;
}
button.act:hover {
    background-color: #3b4252;
    border-color: #7aa2f7;
}
"""


def toggle_single_instance():
    fh = open(LOCK_PATH, "a+")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.seek(0)
        pid_str = fh.read().strip()
        if pid_str.isdigit():
            try:
                os.kill(int(pid_str), 15)
            except OSError:
                pass
        raise SystemExit(0)
    fh.seek(0)
    fh.truncate()
    fh.write(str(os.getpid()))
    fh.flush()
    return fh


def read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


class TipsWindow(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_title("Setup & Style Guide")
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_resizable(False)
        self.set_default_size(520, -1)

        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self.connect("key-press-event", self._on_key)
        self.connect("realize", self._place_top_right)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.set_margin_top(12)
        root.set_margin_bottom(12)
        root.set_margin_start(14)
        root.set_margin_end(14)
        self.add(root)

        badge = read_json(BADGE_PATH, {"label": "Desktop", "color": "#7aa2f7"})
        host = os.uname().nodename
        tz = os.environ.get("TZ", "UTC")
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        hdr.get_style_context().add_class("card")

        vbox_h = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        lb_t = Gtk.Label(label=f"{badge.get('label', 'Desktop')}  ·  {host}")
        lb_t.set_xalign(0)
        lb_t.get_style_context().add_class("title")
        lb_s = Gtk.Label(label=f"Timezone: {tz}   |   Locale: en_US.UTF-8")
        lb_s.set_xalign(0)
        lb_s.get_style_context().add_class("sub")
        self.lb_av_status = Gtk.Label()
        self.lb_av_status.set_xalign(0)
        self.lb_av_status.get_style_context().add_class("muted")
        vbox_h.pack_start(lb_t, False, False, 0)
        vbox_h.pack_start(lb_s, False, False, 0)
        vbox_h.pack_start(self.lb_av_status, False, False, 0)

        self.img_preview = Gtk.Image()
        hdr.pack_start(vbox_h, True, True, 0)
        hdr.pack_start(self.img_preview, False, False, 0)
        root.pack_start(hdr, False, False, 0)

        c1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        c1.get_style_context().add_class("card")
        t1 = Gtk.Label(label="1. Network & Security Setup")
        t1.set_xalign(0)
        t1.get_style_context().add_class("sec-title")
        b1 = Gtk.Label(label=(
            "• Transparent Proxy: All TCP/UDP/DoH DNS traffic routes through sing-box TUN with kill-switch protection.\n"
            "• Upstream Port: Edit outbounds[0].server_port in host Cage/proxy/sing-box.json and reload net.\n"
            "• Multi-Instance Isolation: Assign a distinct upstream port and exit IP per container.\n"
            "• Hardening: Bound to 127.0.0.1 only; Selkies origin-restricted with remote command channel disabled."
        ))
        b1.set_xalign(0)
        b1.set_line_wrap(True)
        b1.get_style_context().add_class("body")
        c1.pack_start(t1, False, False, 0)
        c1.pack_start(b1, False, False, 0)
        root.pack_start(c1, False, False, 0)

        c2 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        c2.get_style_context().add_class("card")
        t2 = Gtk.Label(label="2. Personalization (Avatar, Wallpaper & Title)")
        t2.set_xalign(0)
        t2.get_style_context().add_class("sec-title")
        b2 = Gtk.Label(label=(
            "• Single-Source Folder: Host avatar/ is mounted live at /usr/local/share/avatar.\n"
            "• Custom Avatar: Drop one avatar.png (or icon.png) to update web icons, favicon.ico, top-right user icon, and menu avatar.\n"
            "• Custom Wallpaper: Drop background.jpg (or .png) to set the desktop wallpaper.\n"
            "• Window Title: Create title.txt in avatar/ to set the top browser window name (default: Lyngvi).\n"
            "• Default Theme: When avatar/ is empty, uses the built-in Lyngvi wallpaper, avatar, and title.\n"
            "• Quick Controls: Toggle the second status row with the eye button; type directly in the top-left menu."
        ))
        b2.set_xalign(0)
        b2.set_line_wrap(True)
        b2.get_style_context().add_class("body")
        c2.pack_start(t2, False, False, 0)
        c2.pack_start(b2, False, False, 0)
        root.pack_start(c2, False, False, 0)

        c3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        c3.get_style_context().add_class("card")
        t3 = Gtk.Label(label="3. Workspace Directory Structure")
        t3.set_xalign(0)
        t3.get_style_context().add_class("sec-title")
        b3 = Gtk.Label(label=(
            "• Host Shared Bridge (9p): /workspace/code, Desktop, and Downloads sync live with host folders.\n"
            "• Native Linux Volume (ext4): /workspace/projects is a fast persistent volume for IDEs & Claude Code.\n"
            "• Best Practice: Keep active dev repos in projects to avoid 9p watcher stalls; copy deliverables to code/Desktop/Downloads."
        ))
        b3.set_xalign(0)
        b3.set_line_wrap(True)
        b3.get_style_context().add_class("body")
        c3.pack_start(t3, False, False, 0)
        c3.pack_start(b3, False, False, 0)
        root.pack_start(c3, False, False, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_sync = Gtk.Button(label="Refresh Avatar, Wallpaper & Title")
        btn_sync.get_style_context().add_class("act")
        btn_sync.connect("clicked", self._on_sync)

        btn_chk = Gtk.Button(label="Run Self-Check (box-check)")
        btn_chk.get_style_context().add_class("act")
        btn_chk.connect("clicked", self._on_box_check)

        btn_close = Gtk.Button(label="Close")
        btn_close.get_style_context().add_class("act")
        btn_close.connect("clicked", lambda *_: Gtk.main_quit())

        btns.pack_start(btn_sync, False, False, 0)
        btns.pack_start(btn_chk, False, False, 0)
        btns.pack_end(btn_close, False, False, 0)
        root.pack_start(btns, False, False, 0)

        self._refresh_avatar_view()

    def _refresh_avatar_view(self):
        st = read_json(STATE_PATH, {})
        bg_m = "Custom (" + st.get("bg_file", "") + ")" if st.get("bg_mode") == "custom" else "Lyngvi Default"
        ic_m = "Custom (" + st.get("icon_file", "") + ")" if st.get("icon_mode") == "custom" else "Lyngvi Default"
        t_val = st.get("title") or "Lyngvi"
        t_mode = "Custom" if st.get("title_mode") == "custom" else "Default"
        self.lb_av_status.set_text(f"Avatar: {ic_m}   |   Wallpaper: {bg_m}   |   Title: {t_val} ({t_mode})")
        if os.path.exists(PREVIEW_PATH):
            pix = GdkPixbuf.Pixbuf.new_from_file_at_size(PREVIEW_PATH, 54, 54)
            self.img_preview.set_from_pixbuf(pix)

    def _on_sync(self, *_):
        subprocess.run(["sudo", "/usr/local/bin/sync-avatar"], check=False)
        subprocess.run(["/usr/local/bin/box-wallpaper", "--force", "/usr/share/backgrounds/desktop/wallpaper.jpg"], check=False)
        subprocess.Popen(["xfce4-panel", "-r"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._refresh_avatar_view()

    def _on_box_check(self, *_):
        subprocess.Popen([
            "xfce4-terminal", "--title=System Self-Check",
            "-e", "bash -lc 'sudo /usr/local/bin/box-check; echo; read -rp \"Press Enter to close...\" _'"
        ])

    def _place_top_right(self, *_):
        d = Gdk.Display.get_default()
        g = (d.get_primary_monitor() or d.get_monitor(0)).get_geometry()
        w, _h = self.get_size()
        self.move(g.x + g.width - w - 12, g.y + 40)

    def _on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            Gtk.main_quit()


if __name__ == "__main__":
    LOCK = toggle_single_instance()
    win = TipsWindow()
    win.show_all()
    Gtk.main()
