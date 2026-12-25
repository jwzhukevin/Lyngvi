#!/usr/bin/env python3
"""Automated mutation testing harness for Lyngvi core Python & C logic.

Operates strictly on temporary copies under /tmp; never edits repository files.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TEST_PY = REPO_ROOT / "tests" / "test_lyngvi_core.py"
TEST_C = REPO_ROOT / "tests" / "test_tasklist_layout.c"
HEADER_C = REPO_ROOT / "desktop" / "smarttasklist" / "tasklist_layout.h"
APPLY_PY = REPO_ROOT / "tools" / "lyngvi-ui" / "apply_styling.py"
SYNC_PY = REPO_ROOT / "desktop" / "smarttasklist" / "sync_avatar.py"
FIX_PY = REPO_ROOT / "desktop" / "smarttasklist" / "fix_icons.py"


def _run_c_mutants():
    src = HEADER_C.read_text(encoding="utf-8")
    mutants = [
        ("n<=0 -> n<0", "if (n <= 0)", "if (n < 0)"),
        ("avail<0 -> avail<1", "if (avail < 0)", "if (avail < 1)"),
        ("per_btn<enter -> <=", "per_btn < (double)enter_w", "per_btn <= (double)enter_w"),
        ("per_btn>=exit -> >", "per_btn >= (double)exit_w", "per_btn > (double)exit_w"),
        ("sum_nat<=avail -> <", "smart_task_sum_array(nat_w, n) <= avail", "smart_task_sum_array(nat_w, n) < avail"),
        ("sum_capped<cap -> <=", "(nat_w[i] < cap) ? nat_w[i] : cap", "(nat_w[i] > cap) ? nat_w[i] : cap"),
        ("compress best=mid -> min_w", "best = mid;", "best = min_w;"),
        ("compress rem loop -> <", "out_w[i] < nat_w[i]", "out_w[i] > nat_w[i]"),
        ("rem>0 -> rem>1", "rem > 0; i++", "rem > 1; i++"),
        ("next_idx count<=0 -> <0", "if (count <= 0)", "if (count < 0)"),
        ("next_idx active+1 -> +2", "(active_idx + 1) % count", "(active_idx + 2) % count"),
        ("next_idx active<=0 -> <0", "(active_idx <= 0)", "(active_idx < 0)"),
        ("clamp v<lo -> v>lo", "if (v < lo) return lo;", "if (v > lo) return lo;"),
        ("clamp v>hi -> v>=hi", "if (v > hi) return hi;", "if (v < hi) return hi;"),
        ("desktop id NULL check", "if (low_id == NULL || low_id[0] == '\\0')", "if (low_id == NULL)"),
        ("desktop id strcmp == -> !=", "if (strcmp(low_id, table[i].alias) == 0)", "if (strcmp(low_id, table[i].alias) != 0)"),
        ("mode name ICON_ONLY", "if (mode == SMART_LAYOUT_ICON_ONLY)", "if (mode == SMART_LAYOUT_COMPRESS)"),
        ("mode name COMPRESS", "if (mode == SMART_LAYOUT_COMPRESS)", "if (mode == SMART_LAYOUT_HUG)"),
    ]
    killed = 0
    survived = []
    with tempfile.TemporaryDirectory(prefix="lyngvi_cmut_") as td:
        for name, old, new in mutants:
            assert old in src, f"C mutant anchor missing: {name}"
            mut_hdr = Path(td, "tasklist_layout.h")
            mut_hdr.write_text(src.replace(old, new, 1), encoding="utf-8")
            mut_c = Path(td, "test_tasklist_layout.c")
            mut_c.write_text(
                TEST_C.read_text(encoding="utf-8").replace(
                    "\"../desktop/smarttasklist/tasklist_layout.h\"", "\"tasklist_layout.h\""
                ),
                encoding="utf-8",
            )
            exe = Path(td, "test_bin")
            comp = subprocess.run(
                ["gcc", "-O2", "-w", "-o", str(exe), str(mut_c)],
                capture_output=True,
                text=True,
            )
            if comp.returncode != 0:
                killed += 1
                continue
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5)
            if run.returncode != 0:
                killed += 1
            else:
                survived.append(name)
    return killed, len(mutants), survived


def _run_py_mutants_for_file(label, target_path, mutants, test_cmd_builder):
    src = target_path.read_text(encoding="utf-8")
    killed = 0
    survived = []
    with tempfile.TemporaryDirectory(prefix="lyngvi_pymut_") as td:
        for name, old, new in mutants:
            assert old in src, f"{label} mutant anchor missing: {name}"
            mut_file = Path(td, target_path.name)
            mut_file.write_text(src.replace(old, new, 1), encoding="utf-8")
            cmd, env = test_cmd_builder(mut_file)
            run = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=15)
            if run.returncode != 0:
                killed += 1
            else:
                survived.append(name)
    return killed, len(mutants), survived


def main():
    base_py = subprocess.run([sys.executable, str(TEST_PY)], capture_output=True, text=True)
    if base_py.returncode != 0:
        print("BASELINE PYTHON TESTS FAILED:\n", base_py.stderr)
        return 1
    with tempfile.TemporaryDirectory(prefix="lyngvi_cbase_") as td:
        exe = Path(td, "base_bin")
        c_comp = subprocess.run(
            ["gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-o", str(exe), str(TEST_C)],
            capture_output=True,
            text=True,
        )
        if c_comp.returncode != 0:
            print("BASELINE C COMPILE FAILED:\n", c_comp.stderr)
            return 1
        c_run = subprocess.run([str(exe)], capture_output=True, text=True)
        if c_run.returncode != 0:
            print("BASELINE C TESTS FAILED:\n", c_run.stderr)
            return 1

    c_k, c_t, c_s = _run_c_mutants()

    sb_mutants = [
        ("tier>=910 -> >910", "if width >= 910:", "if width > 910:"),
        ("tier>=780 -> >780", "if width >= 780:", "if width > 780:"),
        ("cpu>=80 -> >80", "if pct >= 80.0:", "if pct > 80.0:"),
        ("cpu>=50 -> >50", "if pct >= 50.0:", "if pct > 50.0:"),
        ("read_bytes tun0 priority", "if \"tun0\" in ifaces:", "if \"eth0\" in ifaces:"),
        ("read_bytes fallback eth0", "return ifaces.get(\"eth0\")", "return None"),
        ("ip city and cc -> or", "if city and cc:", "if city or cc:"),
        ("ip err Locating check", "if \"Locating\" in prev_text or \"Refreshing\" in prev_text:", "if \"Locating\" in prev_text and \"Refreshing\" in prev_text:"),
        ("traffic reset guard", "delta_rx = max(0, rx - self.last_rx) if rx >= self.last_rx else 0", "delta_rx = max(0, rx - self.last_rx) if rx > self.last_rx else 0"),
        ("traffic day rollover", "if self.day != cur_day:", "if self.day == cur_day:"),
        ("traffic month rollover", "if self.month != cur_month:", "if self.month == cur_month:"),
        ("xfconf prop replace", "if pat.search(xml_text):", "if not pat.search(xml_text):"),
        ("cleanup dir vs file", "if os.path.isdir(path) and not os.path.islink(path):", "if os.path.isdir(path) and os.path.islink(path):"),
    ]

    def sb_runner(mut_file):
        code = (
            "import sys, unittest; "
            f"sys.path.insert(0, {str(REPO_ROOT / "tests")!r}); "
            "import test_lyngvi_core as t; "
            f"from pathlib import Path; "
            f"t.TestStatusbarPureLogic.sb = t._load_statusbar_module(Path({str(mut_file)!r})); "
            f"t.TestApplyStyling.ap = t._load_module(Path({str(mut_file)!r}), mut_apply); "
            "s = unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(t.TestStatusbarPureLogic), "
            "unittest.defaultTestLoader.loadTestsFromTestCase(t.TestApplyStyling)]); "
            "r = unittest.TextTestRunner(verbosity=0).run(s); "
            "sys.exit(0 if r.wasSuccessful() else 1)"
        )
        return [sys.executable, "-c", code], os.environ.copy()

    sb_k, sb_t, sb_s = _run_py_mutants_for_file("apply_styling+statusbar", APPLY_PY, sb_mutants, sb_runner)

    sa_mutants = [
        ("find_file exists check", "if cand in entries:", "if cand not in entries:"),
        ("title truncate 64->32", "return line[:64]", "return line[:32]"),
        ("title custom vs default", "return cleaned, \"custom\", orig", "return cleaned, \"default\", orig"),
        ("resolve_targets test_out", "if test_out:", "if not test_out:"),
        ("manifest short_name", 'data["short_name"] = title', "pass"),
        ("index html escape", "esc_t = html.escape(title)", "esc_t = title"),
    ]

    def sa_runner(mut_file):
        code = (
            "import sys, unittest; "
            f"sys.path.insert(0, {str(REPO_ROOT / "tests")!r}); "
            "import test_lyngvi_core as t; "
            "from pathlib import Path; "
            f"t.TestSyncAvatar.sa = t._load_module(Path({str(mut_file)!r}), mut_sa); "
            "s = unittest.defaultTestLoader.loadTestsFromTestCase(t.TestSyncAvatar); "
            "r = unittest.TextTestRunner(verbosity=0).run(s); "
            "sys.exit(0 if r.wasSuccessful() else 1)"
        )
        return [sys.executable, "-c", code], os.environ.copy()

    sa_k, sa_t, sa_s = _run_py_mutants_for_file("sync_avatar.py", SYNC_PY, sa_mutants, sa_runner)

    fi_mutants = [
        ("recolor target match", "if \"#444444\" in txt:", "if \"#444444\" not in txt:"),
        ("recolor color value", "txt.replace(\"#444444\", \"#e5e9f0\")", "txt.replace(\"#444444\", \"#000000\")"),
        ("symlink guard", "if not os.path.islink(sym):", "if os.path.islink(sym):"),
        ("svg ext filter", "if fn.endswith(\".svg\")", "if fn.endswith(\".png\")"),
    ]

    def fi_runner(mut_file):
        code = (
            "import sys, unittest; "
            f"sys.path.insert(0, {str(REPO_ROOT / "tests")!r}); "
            "import test_lyngvi_core as t; "
            "from pathlib import Path; "
            f"t.TestFixIcons.fi = t._load_module(Path({str(mut_file)!r}), mut_fi); "
            "s = unittest.defaultTestLoader.loadTestsFromTestCase(t.TestFixIcons); "
            "r = unittest.TextTestRunner(verbosity=0).run(s); "
            "sys.exit(0 if r.wasSuccessful() else 1)"
        )
        return [sys.executable, "-c", code], os.environ.copy()

    fi_k, fi_t, fi_s = _run_py_mutants_for_file("fix_icons.py", FIX_PY, fi_mutants, fi_runner)

    rows = [
        ("tasklist_layout.h (C)", c_k, c_t, c_s),
        ("apply_styling + statusbar (Py)", sb_k, sb_t, sb_s),
        ("sync_avatar.py (Py)", sa_k, sa_t, sa_s),
        ("fix_icons.py (Py)", fi_k, fi_t, fi_s),
    ]
    total_k = sum(r[1] for r in rows)
    total_t = sum(r[2] for r in rows)
    overall = (total_k * 100.0) / total_t if total_t else 0.0
    print("=== MUTATION TEST REPORT ===")
    for label, k, t, s in rows:
        pct = (k * 100.0) / t if t else 0.0
        print(f"  {label:32s}  {k:2d}/{t:2d} killed ({pct:5.1f}%)")
        for name in s:
            print(f"    SURVIVED: {name}")
    print(f"  {"TOTAL":32s}  {total_k:2d}/{total_t:2d} killed ({overall:5.1f}%)")
    return 0 if overall >= 85.0 else 1


if __name__ == "__main__":
    sys.exit(main())
