#!/usr/bin/env python3
"""Single-source avatar, background & window title manager for GoldCage (native GdkPixbuf, zero PIL)."""
import argparse
import hashlib
import html
import json
import os
import pwd
import re
import shutil
import gi

gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gdk", "3.0")
from gi.repository import GdkPixbuf, GLib

BG_NAMES = ("background", "wallpaper")
ICON_NAMES = ("avatar", "icon", "icon-512")
TITLE_NAMES = ("title.txt", "title")
IMG_EXTS = (".png", ".jpg", ".jpeg", ".webp")
DEFAULT_TITLE = "Lyngvi"

DEFAULT_BG_RGB = (34, 36, 48)  # #222430
DEFAULT_BG_FILE = "/usr/local/share/lyngvi-defaults/background.jpg"
DEFAULT_AVATAR_FILE = "/usr/local/share/lyngvi-defaults/avatar.jpg"

DEFAULT_ICON_SVG = b"""<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
  <rect x="24" y="24" width="464" height="464" rx="88" ry="88" fill="#222430" stroke="#4c566a" stroke-width="12"/>
  <circle cx="256" cy="200" r="68" fill="none" stroke="#a9b1d6" stroke-width="18"/>
  <path d="M132 396 C132 320, 380 320, 380 396" fill="none" stroke="#a9b1d6" stroke-width="18" stroke-linecap="round"/>
</svg>"""


def find_file(src_dir, stems, exts):
    if not os.path.isdir(src_dir):
        return None
    entries = {e.lower(): e for e in os.listdir(src_dir) if os.path.isfile(os.path.join(src_dir, e))}
    for st in stems:
        for ext in exts:
            cand = st + ext
            if cand in entries:
                return os.path.join(src_dir, entries[cand])
    return None


def read_title(src_dir):
    if not os.path.isdir(src_dir):
        return DEFAULT_TITLE, "default", ""
    entries = {e.lower(): e for e in os.listdir(src_dir) if os.path.isfile(os.path.join(src_dir, e))}
    for name in TITLE_NAMES:
        if name in entries:
            orig = entries[name]
            fp = os.path.join(src_dir, orig)
            try:
                with open(fp, "r", encoding="utf-8-sig", errors="replace") as f:
                    for raw in f:
                        line = re.sub(r"[\r\n\t\x00-\x1f]+", " ", raw)
                        line = re.sub(r"\s+", " ", line).strip()
                        if line:
                            return line[:64], "custom", orig
            except OSError:
                pass
    return DEFAULT_TITLE, "default", ""


def make_default_bg(out_paths):
    if os.path.isfile(DEFAULT_BG_FILE):
        make_custom_bg(DEFAULT_BG_FILE, out_paths)
        return
    w, h = 1920, 1080
    r, g, b = DEFAULT_BG_RGB
    pb = GdkPixbuf.Pixbuf.new_from_bytes(
        GLib.Bytes.new(bytes([r, g, b]) * (w * h)),
        GdkPixbuf.Colorspace.RGB,
        False,
        8,
        w,
        h,
        w * 3,
    )
    for p in out_paths:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        pb.savev(p, "jpeg", ["quality"], ["95"])


def make_custom_bg(src_path, out_paths):
    if src_path.lower().endswith((".jpg", ".jpeg")):
        for p in out_paths:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            shutil.copyfile(src_path, p)
        return
    pb = GdkPixbuf.Pixbuf.new_from_file(src_path)
    for p in out_paths:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        pb.savev(p, "jpeg", ["quality"], ["98"])


def make_default_icon():
    if os.path.isfile(DEFAULT_AVATAR_FILE):
        return GdkPixbuf.Pixbuf.new_from_file(DEFAULT_AVATAR_FILE)
    loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
    loader.write(DEFAULT_ICON_SVG)
    loader.close()
    return loader.get_pixbuf()


def make_rounded_badge(base_pb, size):
    """Center-crop square, scale to size, apply circular anti-aliased alpha mask."""
    w, h = base_pb.get_width(), base_pb.get_height()
    side = min(w, h)
    x0 = (w - side) // 2
    y0 = (h - side) // 2
    if w != h:
        sq = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, side, side)
        sq.fill(0x00000000)
        base_pb.copy_area(x0, y0, side, side, sq, 0, 0)
    else:
        sq = base_pb
    sc = sq.scale_simple(size, size, GdkPixbuf.InterpType.HYPER)
    if not sc.get_has_alpha():
        sc = sc.add_alpha(False, 0, 0, 0)
    pixels = bytearray(sc.get_pixels())
    rs = sc.get_rowstride()
    nc = sc.get_n_channels()
    cx = (size - 1) / 2.0
    cy = (size - 1) / 2.0
    rad = size / 2.0 - 0.5
    for y in range(size):
        row_off = y * rs
        dy = y - cy
        for x in range(size):
            dx = x - cx
            dist = (dx * dx + dy * dy) ** 0.5
            idx = row_off + x * nc + 3
            if dist <= rad - 0.6:
                continue
            elif dist >= rad + 0.6:
                pixels[idx] = 0
            else:
                cov = (rad + 0.6 - dist) / 1.2
                pixels[idx] = int(pixels[idx] * max(0.0, min(1.0, cov)))
    return GdkPixbuf.Pixbuf.new_from_bytes(
        GLib.Bytes.new(bytes(pixels)),
        GdkPixbuf.Colorspace.RGB,
        True,
        8,
        size,
        size,
        rs,
    )


def _chown_user_path(path, user="abc"):
    try:
        pw = pwd.getpwnam(user)
        os.chown(path, pw.pw_uid, pw.pw_gid)
    except Exception:
        pass


def _icon_version(web_dir):
    icon_p = os.path.join(web_dir, "icon.png")
    if not os.path.isfile(icon_p):
        return ""
    try:
        with open(icon_p, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()[:8]
    except OSError:
        return ""


def _apply_icon_ver(text, ver):
    if not ver:
        return text
    return re.sub(
        r'(icon\.png|icon-512\.png|favicon\.ico)(\?v=[0-9a-f]+)?"',
        lambda m: f'{m.group(1)}?v={ver}"',
        text,
    )


def update_manifest(web_dir, title, ver=""):
    mf = os.path.join(web_dir, "manifest.json")
    if not os.path.isfile(mf):
        return
    try:
        with open(mf, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["name"] = title
        data["short_name"] = title
        data["theme_color"] = "#1e2028"
        data["background_color"] = "#1e2028"
        out = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        out = _apply_icon_ver(out, ver)
        with open(mf, "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
        try:
            os.chmod(mf, 0o644)
        except OSError:
            pass
    except Exception:
        pass


def update_index_html(web_dir, title, ver=""):
    ih = os.path.join(web_dir, "index.html")
    if not os.path.isfile(ih):
        return
    try:
        with open(ih, "r", encoding="utf-8") as f:
            text = f.read()
        text = re.sub(r'<script id="gc-title-lock">.*?</script>', "", text, flags=re.S)
        js_t = json.dumps(title, ensure_ascii=False).replace("</", "<\\/")
        lock_tag = (
            '<script id="gc-title-lock">/*gc-title*/(function(){var t='
            + js_t
            + ';document.title=t;try{Object.defineProperty(document,"title",{get:function(){return t},set:function(){},configurable:true})}catch(e){}})()/*/gc-title*/</script>'
        )
        esc_t = html.escape(title)
        if re.search(r"<title>.*?</title>", text, flags=re.S | re.I):
            text = re.sub(
                r"<title>.*?</title>",
                lambda _m: f"<title>{esc_t}</title>{lock_tag}",
                text,
                count=1,
                flags=re.S | re.I,
            )
        text = _apply_icon_ver(text, ver)
        with open(ih, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        try:
            os.chmod(ih, 0o644)
        except OSError:
            pass
    except Exception:
        pass


def sync(src_dir, test_out=None):
    bg_src = find_file(src_dir, BG_NAMES, IMG_EXTS)
    icon_src = find_file(src_dir, ICON_NAMES, IMG_EXTS)
    ico_src = find_file(src_dir, ("favicon",), (".ico",))
    title, title_mode, title_file = read_title(src_dir)

    if test_out:
        os.makedirs(test_out, exist_ok=True)
        bg_targets = [os.path.join(test_out, "wallpaper.jpg")]
        web_dirs = [test_out]
        preview_path = os.path.join(test_out, "avatar-preview.png")
        state_path = os.path.join(test_out, "avatar-state.json")
    else:
        bg_targets = [
            "/usr/share/backgrounds/desktop/wallpaper.jpg",
            "/usr/local/share/notice/wallpaper.jpg",
        ]
        web_dirs = [
            "/usr/share/selkies/web",
            "/usr/share/selkies/www",
            "/usr/share/selkies/web-notice",
            "/usr/share/selkies/web-fixed",
        ]
        preview_path = "/tmp/avatar-preview.png"
        state_path = "/tmp/avatar-state.json"

    if bg_src:
        make_custom_bg(bg_src, bg_targets)
        bg_mode = "custom"
    else:
        make_default_bg(bg_targets)
        bg_mode = "default"

    if icon_src:
        base_pb = GdkPixbuf.Pixbuf.new_from_file(icon_src)
        icon_mode = "custom"
    else:
        base_pb = make_default_icon()
        icon_mode = "default"

    pb_512 = base_pb.scale_simple(512, 512, GdkPixbuf.InterpType.HYPER)
    pb_256 = base_pb.scale_simple(256, 256, GdkPixbuf.InterpType.HYPER)
    pb_128 = base_pb.scale_simple(128, 128, GdkPixbuf.InterpType.HYPER)
    pb_64 = base_pb.scale_simple(64, 64, GdkPixbuf.InterpType.HYPER)

    pb_128.savev(preview_path, "png", [], [])
    try:
        os.chmod(preview_path, 0o644)
    except OSError:
        pass

    badge_22 = make_rounded_badge(base_pb, 22)
    badge_44 = make_rounded_badge(base_pb, 44)
    if test_out:
        pb_128.savev(os.path.join(test_out, "face.png"), "png", [], [])
        badge_22.savev(os.path.join(test_out, "user-avatar-22.png"), "png", [], [])
        badge_44.savev(os.path.join(test_out, "user-avatar-44.png"), "png", [], [])
    elif os.path.isdir("/config"):
        face_path = "/config/.face"
        pb_128.savev(face_path, "png", [], [])
        try:
            os.chmod(face_path, 0o644)
        except OSError:
            pass
        _chown_user_path(face_path)
        icon_dir = "/config/.local/share/icons/hicolor"
        os.makedirs(icon_dir, exist_ok=True)
        for d in (
            "/config/.local",
            "/config/.local/share",
            "/config/.local/share/icons",
            icon_dir,
        ):
            _chown_user_path(d)
        for sz, pb_b in ((22, badge_22), (44, badge_44)):
            bp = os.path.join(icon_dir, f"user-avatar-{sz}.png")
            pb_b.savev(bp, "png", [], [])
            try:
                os.chmod(bp, 0o644)
            except OSError:
                pass
            _chown_user_path(bp)

    for wd in web_dirs:
        if not os.path.isdir(wd):
            continue
        pb_256.savev(os.path.join(wd, "icon.png"), "png", [], [])
        if wd != "/usr/share/selkies/www":
            pb_512.savev(os.path.join(wd, "icon-512.png"), "png", [], [])
        ico_dst = os.path.join(wd, "favicon.ico")
        if ico_src and icon_mode == "custom":
            shutil.copyfile(ico_src, ico_dst)
        else:
            pb_64.savev(ico_dst, "ico", [], [])
        ver = _icon_version(wd)
        update_manifest(wd, title, ver)
        update_index_html(wd, title, ver)
        for fn in ("icon.png", "icon-512.png", "favicon.ico"):
            fp = os.path.join(wd, fn)
            if os.path.exists(fp):
                try:
                    os.chmod(fp, 0o644)
                except OSError:
                    pass

    state = {
        "bg_mode": bg_mode,
        "icon_mode": icon_mode,
        "bg_file": os.path.basename(bg_src) if bg_src else "",
        "icon_file": os.path.basename(icon_src) if icon_src else "",
        "title": title,
        "title_mode": title_mode,
        "title_file": title_file,
    }
    with open(state_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(state, f, ensure_ascii=False)
    try:
        os.chmod(state_path, 0o644)
    except OSError:
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="/usr/local/share/avatar")
    ap.add_argument("--test-out", default="")
    args = ap.parse_args()
    sync(args.src, args.test_out or None)
