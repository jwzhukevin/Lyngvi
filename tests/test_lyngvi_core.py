#!/usr/bin/env python3
"""Unit tests for Lyngvi core modules (pure logic, runs headless)."""
import importlib.util
import json
import os
import re
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent


def _install_gi_stubs():
    """Minimal gi/Gtk/Gdk stubs so headless test runners can import UI modules."""
    if "gi" in sys.modules:
        return
    gi = types.ModuleType("gi")
    gi.require_version = lambda *_a, **_k: None
    repo = types.ModuleType("gi.repository")
    for mod_name in ("Gdk", "GdkPixbuf", "GdkX11", "Gio", "GLib", "Gtk"):
        m = types.ModuleType(f"gi.repository.{mod_name}")
        m.Window = type("Window", (), {})
        m.Pixbuf = type("Pixbuf", (), {})
        m.Bytes = type("Bytes", (), {"new": staticmethod(lambda b: b)})
        m.Colorspace = types.SimpleNamespace(RGB=0)
        m.InterpType = types.SimpleNamespace(HYPER=3, BILINEAR=2)
        m.EventMask = types.SimpleNamespace(BUTTON_PRESS_MASK=1)
        m.WindowType = types.SimpleNamespace(TOPLEVEL=0)
        setattr(repo, mod_name, m)
    gi.repository = repo
    sys.modules["gi"] = gi
    sys.modules["gi.repository"] = repo


def _load_module(path: Path, name: str):
    _install_gi_stubs()
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_statusbar_module(apply_styling_path: Path = None):
    _install_gi_stubs()
    if apply_styling_path is None:
        apply_styling_path = REPO_ROOT / "tools" / "lyngvi-ui" / "apply_styling.py"
    src = apply_styling_path.read_text(encoding="utf-8")
    m = re.search(r"PANEL_STATUSBAR_PY = r'''(.*?)'''", src, re.S)
    assert m is not None, "PANEL_STATUSBAR_PY not found in apply_styling.py"
    mod = types.ModuleType("lyngvi_panel_statusbar")
    exec(compile(m.group(1), "<PANEL_STATUSBAR_PY>", "exec"), mod.__dict__)
    return mod


class TestStatusbarPureLogic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sb = _load_statusbar_module()

    def test_width_tier_boundaries(self):
        self.assertEqual(self.sb._width_tier_for_width(1200), 0)
        self.assertEqual(self.sb._width_tier_for_width(910), 0)
        self.assertEqual(self.sb._width_tier_for_width(909), 1)
        self.assertEqual(self.sb._width_tier_for_width(780), 1)
        self.assertEqual(self.sb._width_tier_for_width(779), 2)
        self.assertEqual(self.sb._width_tier_for_width(0), 2)

    def test_cpu_style_boundaries(self):
        self.assertEqual(self.sb._cpu_style_for_pct(0.0), ("cpu-ok", "tip-ok", "Normal"))
        self.assertEqual(self.sb._cpu_style_for_pct(49.9), ("cpu-ok", "tip-ok", "Normal"))
        self.assertEqual(self.sb._cpu_style_for_pct(50.0), ("cpu-warn", "tip-warn", "Elevated"))
        self.assertEqual(self.sb._cpu_style_for_pct(79.9), ("cpu-warn", "tip-warn", "Elevated"))
        self.assertEqual(self.sb._cpu_style_for_pct(80.0), ("cpu-high", "tip-err", "High"))

    def test_fmt_bytes_and_rate(self):
        self.assertEqual(self.sb.fmt_bytes(0), "0B")
        self.assertEqual(self.sb.fmt_bytes(512), "512B")
        self.assertEqual(self.sb.fmt_bytes(1024), "1.0KB")
        self.assertEqual(self.sb.fmt_bytes(1024 ** 2 * 2), "2.0MB")
        self.assertEqual(self.sb.fmt_bytes(1024 ** 3 * 3), "3.00GB")
        self.assertEqual(self.sb.fmt_rate(0), "0B/s")
        self.assertEqual(self.sb.fmt_rate(2048), "2.0KB/s")

    def test_read_bytes_prefers_tun0_over_eth0(self):
        sample = (
            "Inter-|   Receive                                                |  Transmit\n"
            " face |bytes    packets errs drop fifo frame compressed multicast|bytes    packets errs drop fifo colls carrier compressed\n"
            "    lo: 9999999 100 0 0 0 0 0 0 9999999 100 0 0 0 0 0 0\n"
            "  eth0: 5000 10 0 0 0 0 0 0 6000 10 0 0 0 0 0 0\n"
            "  tun0: 1234 5 0 0 0 0 0 0 5678 5 0 0 0 0 0 0\n"
        )
        m = mock.mock_open(read_data=sample)
        with mock.patch("builtins.open", m):
            self.assertEqual(self.sb.read_bytes(), (1234, 5678))

    def test_read_bytes_falls_back_to_eth0(self):
        sample = (
            "Inter-|\n"
            " face |bytes\n"
            "    lo: 111 1 0 0 0 0 0 0 222 1 0 0 0 0 0 0\n"
            "  eth0: 300 1 0 0 0 0 0 0 400 1 0 0 0 0 0 0\n"
        )
        m = mock.mock_open(read_data=sample)
        with mock.patch("builtins.open", m):
            self.assertEqual(self.sb.read_bytes(), (300, 400))

    def test_read_bytes_missing_or_empty(self):
        with mock.patch("builtins.open", side_effect=OSError("missing")):
            self.assertIsNone(self.sb.read_bytes())
        with mock.patch("builtins.open", mock.mock_open(read_data="Inter-|\nface|\n")):
            self.assertIsNone(self.sb.read_bytes())

    def test_parse_ip_response_and_error(self):
        res = self.sb.parse_ip_response({
            "ip": "203.0.113.10",
            "city": "Example City",
            "region": "State",
            "country": "US",
            "timezone": "America/Los_Angeles",
            "postal": "90001",
            "org": "AS64500 ExampleNet",
            "hostname": "host.example.test",
        }, now=42.0)
        self.assertTrue(res["ok"])
        self.assertEqual(res["last"], 42.0)
        self.assertEqual(res["text"], "Example City, US · 203.0.113.10")
        self.assertEqual(res["data"]["area"], "Example City · State · US")
        self.assertEqual(res["data"]["tz_pos"], "America/Los_Angeles  90001")
        self.assertEqual(res["data"]["host"], "host.example.test")

        # Region-only fallback
        r2 = self.sb.parse_ip_response({"region": "Kanto", "ip": "198.51.100.5"}, now=50.0)
        self.assertEqual(r2["text"], "Kanto · 198.51.100.5")

        # Empty payload
        r3 = self.sb.parse_ip_response({}, now=60.0)
        self.assertEqual(r3["text"], "Unknown")
        self.assertEqual(r3["data"]["ip"], "-")
        self.assertEqual(r3["data"]["area"], "-")
        self.assertEqual(r3["data"]["tz_pos"], "-")
        self.assertEqual(r3["data"]["org"], "-")

        # Error formatting
        e1 = self.sb.format_ip_error("Locating…", now=70.0)
        self.assertFalse(e1["ok"])
        self.assertEqual(e1["text"], "Location unavailable")
        self.assertIsNone(e1["data"])
        e2 = self.sb.format_ip_error("Refreshing…", now=71.0)
        self.assertEqual(e2["text"], "Location unavailable")
        e3 = self.sb.format_ip_error("Example City, US · 203.0.113.10", now=72.0)
        self.assertEqual(e3["text"], "Example City, US · 203.0.113.10")

    def test_traffic_store_lifecycle_and_rollover(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "traffic.json")
            st = self.sb.TrafficStore(p)
            st.load((1000, 2000), "2026-12-25", "2026-12", 100.0)
            drx, dtx = st.apply_delta(1500, 2800)
            self.assertEqual((drx, dtx), (500, 800))
            self.assertEqual((st.day_rx, st.day_tx), (500, 800))
            # Counter reset (negative delta clamped to 0)
            drx, dtx = st.apply_delta(100, 200)
            self.assertEqual((drx, dtx), (0, 0))
            # Day rollover resets day only
            st.rollover("2026-12-26", "2026-12")
            st.apply_delta(150, 300)
            self.assertEqual((st.day_rx, st.day_tx), (50, 100))
            self.assertEqual((st.month_rx, st.month_tx), (550, 900))
            self.assertEqual((st.all_rx, st.all_tx), (550, 900))
            # Month rollover resets both day and month, preserves all
            st.rollover("2027-01-01", "2027-01")
            st.apply_delta(200, 400)
            self.assertEqual((st.day_rx, st.day_tx), (50, 100))
            self.assertEqual((st.month_rx, st.month_tx), (50, 100))
            self.assertEqual((st.all_rx, st.all_tx), (600, 1000))
            # Persist and reload
            self.assertTrue(st.save(150.0, force=True))
            st2 = self.sb.TrafficStore(p)
            st2.load((200, 400), "2027-01-01", "2027-01", 200.0)
            self.assertEqual((st2.all_rx, st2.all_tx), (600, 1000))
            label, rows = st2.format_summary()
            self.assertIn("Today 150B", label)
            self.assertEqual(len(rows), 3)

            # Corrupt file recovery
            Path(p).write_text("{not-json", encoding="utf-8")
            st3 = self.sb.TrafficStore(p)
            st3.load((10, 20), "2027-01-01", "2027-01", 300.0)
            self.assertEqual((st3.all_rx, st3.all_tx), (0, 0))

    def test_build_mem_view_with_and_without_limit(self):
        gib = 1024 ** 3
        sample = (4 * gib, 5 * gib, int(4.5 * gib), 3 * gib, gib, gib // 2)
        v = self.sb.build_mem_view(sample, 0)
        self.assertTrue(v["has_limit"])
        self.assertAlmostEqual(v["pct"], 80.0, places=2)
        self.assertIn("/5G", v["text"])
        v_nolim = self.sb.build_mem_view((4 * gib, None, int(4.5 * gib), 3 * gib, gib, gib // 2), 0)
        self.assertFalse(v_nolim["has_limit"])
        self.assertEqual(v_nolim["text"], "4.0G")


class TestSyncAvatar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sa = _load_module(REPO_ROOT / "desktop" / "smarttasklist" / "sync_avatar.py", "sync_avatar")

    def test_find_file_case_insensitive_and_priority(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertIsNone(self.sa.find_file(os.path.join(td, "missing"), ("avatar",), (".png",)))
            Path(td, "ICON.JPG").write_bytes(b"a")
            Path(td, "Avatar.PNG").write_bytes(b"b")
            found = self.sa.find_file(td, ("avatar", "icon"), (".png", ".jpg"))
            self.assertEqual(os.path.basename(found), "Avatar.PNG")

    def test_read_title_variants(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(self.sa.read_title(os.path.join(td, "nope")), ("Lyngvi", "default", ""))
            self.assertEqual(self.sa.read_title(td), ("Lyngvi", "default", ""))
            Path(td, "title.txt").write_text("\n\n  Hello\t\x00World  \nSecond Line\n", encoding="utf-8-sig")
            self.assertEqual(self.sa.read_title(td), ("Hello World", "custom", "title.txt"))
            Path(td, "title.txt").write_text("X" * 100, encoding="utf-8")
            title, mode, fname = self.sa.read_title(td)
            self.assertEqual(len(title), 64)
            self.assertEqual(mode, "custom")
            self.assertEqual(fname, "title.txt")

    def test_resolve_targets_and_write_state(self):
        with tempfile.TemporaryDirectory() as td:
            bg, web, prev, st = self.sa._resolve_targets(td)
            self.assertEqual(len(bg), 1)
            self.assertEqual(web, [td])
            self.sa._write_state(st, "custom", "default", "/a/bg.jpg", None, "Demo", "custom", "title.txt")
            data = json.loads(Path(st).read_text(encoding="utf-8"))
            self.assertEqual(data["bg_mode"], "custom")
            self.assertEqual(data["bg_file"], "bg.jpg")
            self.assertEqual(data["icon_mode"], "default")
            self.assertEqual(data["icon_file"], "")
            self.assertEqual(data["title"], "Demo")
        bg, web, prev, st = self.sa._resolve_targets(None)
        self.assertEqual(len(bg), 2)
        self.assertEqual(len(web), 4)
        self.assertEqual(st, "/tmp/avatar-state.json")

    def test_update_manifest_and_index_html(self):
        with tempfile.TemporaryDirectory() as td:
            mf = Path(td, "manifest.json")
            mf.write_text(json.dumps({"name": "Old", "short_name": "Old", "icons": [{"src": "icon.png"}]}), encoding="utf-8")
            self.sa.update_manifest(td, "Lyngvi", "abc123")
            out = json.loads(mf.read_text(encoding="utf-8"))
            self.assertEqual(out["name"], "Lyngvi")
            self.assertEqual(out["short_name"], "Lyngvi")
            self.assertIn("abc123", out["icons"][0]["src"])

            ih = Path(td, "index.html")
            ih.write_text("<html><head><title>Old</title></head><body><img src=\"icon.png\"></body></html>", encoding="utf-8")
            self.sa.update_index_html(td, "Lyngvi <Test>", "abc123")
            txt = ih.read_text(encoding="utf-8")
            self.assertIn("<title>Lyngvi &lt;Test&gt;</title>", txt)
            self.assertIn("gc-title-lock", txt)
            self.assertIn("icon.png?v=abc123", txt)


class TestFixIcons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fi = _load_module(REPO_ROOT / "desktop" / "smarttasklist" / "fix_icons.py", "fix_icons")

    def test_recolor_svg_file_and_materialize_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            real_dir = Path(td, "real")
            real_dir.mkdir()
            dark_svg = real_dir / "a.svg"
            dark_svg.write_text("<svg fill=\"#444444\"/>", encoding="utf-8")
            light_svg = real_dir / "b.svg"
            light_svg.write_text("<svg fill=\"#ffffff\"/>", encoding="utf-8")
            link = Path(td, "symbolic")
            os.symlink(real_dir, link)
            self.assertEqual(self.fi._materialize_symbolic_dir(str(link)), 1)
            self.assertFalse(os.path.islink(link))
            self.assertEqual((link / "a.svg").read_text(encoding="utf-8"), "<svg fill=\"#e5e9f0\"/>")
            self.assertEqual((link / "b.svg").read_text(encoding="utf-8"), "<svg fill=\"#ffffff\"/>")
            # Second call on non-symlink returns 0
            self.assertEqual(self.fi._materialize_symbolic_dir(str(link)), 0)

    def test_write_icon_pack_creates_all_14_icons(self):
        with tempfile.TemporaryDirectory() as td:
            dest = os.path.join(td, "actions")
            self.fi._write_icon_pack(dest)
            files = sorted(os.listdir(dest))
            self.assertEqual(len(files), len(self.fi.SVGS) * 2)
            self.assertEqual(len(self.fi.SVGS), 14)


class TestApplyStyling(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ap = _load_module(REPO_ROOT / "tools" / "lyngvi-ui" / "apply_styling.py", "apply_styling")

    def test_set_xfconf_prop_replace_and_append(self):
        xml = "<?xml version=\"1.0\"?>\n<channel name=\"x\">\n  <property name=\"Net\">\n    <property name=\"ThemeName\" type=\"string\" value=\"Old\"/>\n  </property>\n</channel>\n"
        out = self.ap.set_xfconf_prop(xml, "ThemeName", "string", "New")
        self.assertIn("value=\"New\"", out)
        self.assertNotIn("value=\"Old\"", out)
        out2 = self.ap.set_xfconf_prop(out, "IconThemeName", "string", "Papirus-Dark")
        self.assertIn("name=\"IconThemeName\"", out2)

    def test_apply_instance_end_to_end(self):
        with tempfile.TemporaryDirectory() as td:
            old_bin = Path(td, ".local", "bin")
            old_bin.mkdir(parents=True)
            (old_bin / "agy.123.old").write_text("old", encoding="utf-8")
            cache_sub = Path(td, ".cache", "sub")
            cache_sub.mkdir(parents=True)
            (cache_sub / "junk.bin").write_bytes(b"12345")
            (Path(td, ".cache") / "top.tmp").write_bytes(b"ab")

            self.ap.apply_instance(td, "TestBadge", "#7aa2f7", "Orchis-Dark-Compact", "Orchis-Dark-4K", "Papirus-Dark", "Bibata-Modern-Classic")

            panel_xml = Path(td, ".config", "xfce4", "xfconf", "xfce-perchannel-xml", "xfce4-panel.xml")
            ET.parse(panel_xml)
            badge = json.loads(Path(td, ".config", "panel-badge.json").read_text(encoding="utf-8"))
            self.assertEqual(badge, {"label": "TestBadge", "color": "#7aa2f7"})
            sb_path = Path(td, ".local", "bin", "panel-statusbar")
            compile(sb_path.read_text(encoding="utf-8"), str(sb_path), "exec")
            self.assertFalse((old_bin / "agy.123.old").exists())
            self.assertEqual(os.listdir(Path(td, ".cache")), [])


if __name__ == "__main__":
    unittest.main()
