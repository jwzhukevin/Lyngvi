#!/usr/bin/env python3
"""Install bright #e5e9f0 window/menu action icons and fix Papirus-Dark symbolic symlinks."""
import os
import shutil
import subprocess

SVGS = {
    "window-minimize": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <rect x="3" y="10.5" width="10" height="2" rx="1" fill="#e5e9f0"/>\n'
        '</svg>\n'
    ),
    "window-maximize": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <rect x="3.5" y="3.5" width="9" height="9" rx="1.5" fill="none" stroke="#e5e9f0" stroke-width="1.8"/>\n'
        '</svg>\n'
    ),
    "window-restore": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <path d="M5.5 5.5 V3.8 C5.5 3.36 5.86 3 6.3 3 H12.2 C12.64 3 13 3.36 13 3.8 V9.7 C13 10.14 12.64 10.5 12.2 10.5 H10.5" fill="none" stroke="#e5e9f0" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>\n'
        '  <rect x="3" y="5.5" width="7.5" height="7.5" rx="1.3" fill="none" stroke="#e5e9f0" stroke-width="1.7"/>\n'
        '</svg>\n'
    ),
    "window-close": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <path d="M4.2 4.2 L11.8 11.8 M11.8 4.2 L4.2 11.8" fill="none" stroke="#e5e9f0" stroke-width="1.9" stroke-linecap="round"/>\n'
        '</svg>\n'
    ),
    "list-add": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <path d="M8 3.2 V12.8 M3.2 8 H12.8" fill="none" stroke="#e5e9f0" stroke-width="1.9" stroke-linecap="round"/>\n'
        '</svg>\n'
    ),
    "window-new": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <path d="M8 3.2 V12.8 M3.2 8 H12.8" fill="none" stroke="#e5e9f0" stroke-width="1.9" stroke-linecap="round"/>\n'
        '</svg>\n'
    ),
    "transform-move": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <g fill="none" stroke="#e5e9f0" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">\n'
        '    <path d="M8 2.2 V13.8 M2.2 8 H13.8"/>\n'
        '    <path d="M6.2 4 L8 2.2 L9.8 4"/>\n'
        '    <path d="M6.2 12 L8 13.8 L9.8 12"/>\n'
        '    <path d="M4 6.2 L2.2 8 L4 9.8"/>\n'
        '    <path d="M12 6.2 L13.8 8 L12 9.8"/>\n'
        '  </g>\n'
        '</svg>\n'
    ),
    "gc-window-resize": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <g fill="none" stroke="#e5e9f0" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">\n'
        '    <path d="M3.2 12.8 L12.8 3.2"/>\n'
        '    <path d="M8.8 3.2 H12.8 V7.2"/>\n'
        '    <path d="M7.2 12.8 H3.2 V8.8"/>\n'
        '  </g>\n'
        '</svg>\n'
    ),
    "go-previous": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <g fill="none" stroke="#e5e9f0" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">\n'
        '    <path d="M13 8 H3.2"/>\n'
        '    <path d="M7.2 4 L3.2 8 L7.2 12"/>\n'
        '  </g>\n'
        '</svg>\n'
    ),
    "go-next": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <g fill="none" stroke="#e5e9f0" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">\n'
        '    <path d="M3 8 H12.8"/>\n'
        '    <path d="M8.8 4 L12.8 8 L8.8 12"/>\n'
        '  </g>\n'
        '</svg>\n'
    ),
    "go-up": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <g fill="none" stroke="#e5e9f0" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">\n'
        '    <path d="M8 13 V3.2"/>\n'
        '    <path d="M4 7.2 L8 3.2 L12 7.2"/>\n'
        '  </g>\n'
        '</svg>\n'
    ),
    "go-down": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <g fill="none" stroke="#e5e9f0" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">\n'
        '    <path d="M8 3 V12.8"/>\n'
        '    <path d="M4 8.8 L8 12.8 L12 8.8"/>\n'
        '  </g>\n'
        '</svg>\n'
    ),
    "view-grid": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <g fill="none" stroke="#e5e9f0" stroke-width="1.55" stroke-linejoin="round">\n'
        '    <rect x="2.5" y="2.5" width="4.4" height="4.4" rx="1"/>\n'
        '    <rect x="9.1" y="2.5" width="4.4" height="4.4" rx="1"/>\n'
        '    <rect x="2.5" y="9.1" width="4.4" height="4.4" rx="1"/>\n'
        '    <rect x="9.1" y="9.1" width="4.4" height="4.4" rx="1"/>\n'
        '  </g>\n'
        '</svg>\n'
    ),
    "pan-end": (
        '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
        '  <path d="M6 3.5 L10.5 8 L6 12.5" fill="none" stroke="#e5e9f0" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>\n'
        '</svg>\n'
    ),
}


def install_user_icons():
    base = "/config/.local/share/icons/Papirus-Dark"
    subdirs = [
        "16x16/actions",
        "16x16/symbolic/actions",
        "16x16@2x/symbolic/actions",
        "22x22/actions",
        "22x22/symbolic/actions",
        "24x24/actions",
        "24x24/symbolic/actions",
        "24x24@2x/symbolic/actions",
        "32x32/actions",
        "32x32/symbolic/actions",
    ]
    for sd in subdirs:
        d = os.path.join(base, sd)
        os.makedirs(d, exist_ok=True)
        for name, svg in SVGS.items():
            for fn in (f"{name}.svg", f"{name}-symbolic.svg"):
                p = os.path.join(d, fn)
                with open(p, "w", encoding="utf-8", newline="\n") as f:
                    f.write(svg)
    sys_idx = "/usr/share/icons/Papirus-Dark/index.theme"
    usr_idx = os.path.join(base, "index.theme")
    if os.path.isfile(sys_idx) and not os.path.exists(usr_idx):
        shutil.copyfile(sys_idx, usr_idx)
    subprocess.run(["chown", "-R", "1000:1000", "/config/.local/share/icons"], check=False)


def fix_system_papirus_dark():
    root = "/usr/share/icons/Papirus-Dark"
    if not os.path.isdir(root):
        return
    for entry in os.listdir(root):
        sub = os.path.join(root, entry)
        if not os.path.isdir(sub):
            continue
        sym = os.path.join(sub, "symbolic")
        if os.path.islink(sym):
            target = os.path.realpath(sym)
            os.unlink(sym)
            if os.path.isdir(target):
                shutil.copytree(target, sym, symlinks=False)
                for r, _ds, fs in os.walk(sym):
                    for fn in fs:
                        if fn.endswith(".svg"):
                            fp = os.path.join(r, fn)
                            try:
                                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                                    txt = f.read()
                                if "#444444" in txt:
                                    txt = txt.replace("#444444", "#e5e9f0")
                                    with open(fp, "w", encoding="utf-8", newline="\n") as f:
                                        f.write(txt)
                            except OSError:
                                pass
    for sd in ("16x16/symbolic/actions", "22x22/symbolic/actions", "24x24/symbolic/actions", "32x32/symbolic/actions"):
        d = os.path.join(root, sd)
        if os.path.isdir(d):
            for name, svg in SVGS.items():
                for fn in (f"{name}.svg", f"{name}-symbolic.svg"):
                    p = os.path.join(d, fn)
                    with open(p, "w", encoding="utf-8", newline="\n") as f:
                        f.write(svg)
    subprocess.run(["gtk-update-icon-cache", "-f", root], check=False)
    subprocess.run(["gtk-update-icon-cache", "-f", "/config/.local/share/icons/Papirus-Dark"], check=False)


if __name__ == "__main__":
    install_user_icons()
    fix_system_papirus_dark()
    print("Icon fix complete (14 bright icons).")
