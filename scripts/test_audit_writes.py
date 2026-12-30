#!/usr/bin/env python3
"""Unit tests for scripts/audit_writes.py (stdlib unittest only).

The auditor locks direct terminal writes (Stdio.write_out/eprintln/...) in
product code: every hit must match an allowlist entry (file + function,
optionally primitive). New unlisted write sites fail with exit 1.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "audit_writes.py"
sys.path.insert(0, str(Path(__file__).resolve().parent))

import audit_writes


def run_cli(root, allowlist=None, extra=()):
    cmd = [sys.executable, str(SCRIPT), "--root", str(root)]
    if allowlist is not None:
        cmd += ["--allowlist", str(allowlist)]
    cmd += list(extra)
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


class TempRepo:
    """A tiny blood-code/ tree plus an allowlist file under a temp dir."""

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "blood-code").mkdir()
        self.allowlist_path = self.root / "allow.json"
        self.set_allowlist([])

    def close(self):
        self._tmp.cleanup()

    def add_file(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def set_allowlist(self, entries):
        self.allowlist_path.write_text(json.dumps(entries), encoding="utf-8")

    def run(self, extra=()):
        return run_cli(self.root, self.allowlist_path, extra)


SAMPLE = """\
pub fn alpha(s: str) needs { std.sys.Host } {
    std.sys.Stdio.write_out(std.bytes.of_str(s).view_of())?
    std.sys.Stdio.eprintln("warn")
}

priv fn beta() {
    std.sys.Stdio.write_err_bytes(b.view_of())?
}

fn gamma() {
    // std.sys.Stdio.write_out("commented out")
    std.sys.Stdio.write_out_or_broken_pipe(b.view_of())?
    let _ = std.sys.Stdio.is_tty(1)
}
"""


class TempRepoCase(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo()
        self.addCleanup(self.repo.close)


class ScanTests(TempRepoCase):
    def test_catches_all_write_primitives(self):
        self.repo.add_file("blood-code/cli/a.blood", SAMPLE)
        sites = audit_writes.scan_repo(self.repo.root)
        got = [(s.file, s.line, s.function, s.primitive) for s in sites]
        self.assertEqual(got, [
            ("blood-code/cli/a.blood", 2, "alpha", "write_out"),
            ("blood-code/cli/a.blood", 3, "alpha", "eprintln"),
            ("blood-code/cli/a.blood", 7, "beta", "write_err_bytes"),
            ("blood-code/cli/a.blood", 12, "gamma", "write_out_or_broken_pipe"),
        ])

    def test_comments_do_not_count(self):
        self.repo.add_file("blood-code/c.blood", """\
fn f() {
    // std.sys.Stdio.write_out("x")
    /// std.sys.Stdio.eprintln("doc")
    let s = "ok" // std.sys.Stdio.write_err_bytes(b)
}
""")
        self.assertEqual(audit_writes.scan_repo(self.repo.root), [])

    def test_block_comments_are_refused_by_blood_so_not_special(self):
        # Blood has no /* */ comments; a hit on such a line still counts.
        self.repo.add_file("blood-code/c.blood",
                           'fn f() {\n    /* std.sys.Stdio.write_out("x") */\n}\n')
        sites = audit_writes.scan_repo(self.repo.root)
        self.assertEqual(len(sites), 1)
        self.assertEqual(sites[0].primitive, "write_out")

    def test_skips_tests_and_spike_dirs(self):
        self.repo.add_file("blood-code/cli/a_tests.blood",
                           'fn t() { std.sys.Stdio.write_out(b)? }\n')
        self.repo.add_file("blood-code/spike_tui/s.blood",
                           'fn t() { std.sys.Stdio.eprintln("x") }\n')
        self.repo.add_file("blood-code/spike_http/deep/s.blood",
                           'fn t() { std.sys.Stdio.write_out(b)? }\n')
        self.repo.add_file("blood-code/cli/ok.blood", "")
        self.assertEqual(audit_writes.scan_repo(self.repo.root), [])
        proc = self.repo.run()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("skip", (proc.stdout + proc.stderr).lower())

    def test_dot_blood_directory_is_not_scanned(self):
        # main has a blood-code/.blood/ store dir; rglob("*.blood") matches it.
        (self.repo.root / "blood-code" / ".blood").mkdir()
        (self.repo.root / "blood-code" / ".blood" / "cache").mkdir()
        self.repo.add_file("blood-code/real.blood",
                           'fn f() {\n    std.sys.Stdio.write_out(a)?\n}\n')
        sites = audit_writes.scan_repo(self.repo.root)
        self.assertEqual([(s.file, s.function) for s in sites],
                         [("blood-code/real.blood", "f")])
        self.repo.set_allowlist([
            {"file": "blood-code/real.blood", "function": "f", "reason": "r"},
        ])
        proc = self.repo.run()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_enclosing_fn_pub_priv_indent_multiple_hits(self):
        self.repo.add_file("blood-code/d.blood", """\
pub fn outer() {
    std.sys.Stdio.write_out(a)?
    if cond {
        std.sys.Stdio.eprintln("x")
        std.sys.Stdio.write_out(b)?
    }
}
priv fn inner() {
    std.sys.Stdio.write_err_bytes(c)?
}
std.sys.Stdio.eprintln("top level")
""")
        sites = audit_writes.scan_repo(self.repo.root)
        self.assertEqual([(s.line, s.function) for s in sites],
                         [(2, "outer"), (4, "outer"), (5, "outer"),
                          (9, "inner"), (11, "<top-level>")])

    def test_dotted_method_names_are_enclosing_fn(self):
        self.repo.add_file("blood-code/m.blood", """\
pub fn BusyView.clear(mut v: BusyView) {
    std.sys.Stdio.write_out(a)?
}
priv fn Vt.Out.flush(mut o: Vt.Out) {
    std.sys.Stdio.eprintln("x")
}
fn plain() {
    std.sys.Stdio.write_err_bytes(b)?
}
""")
        sites = audit_writes.scan_repo(self.repo.root)
        self.assertEqual([(s.line, s.function) for s in sites],
                         [(2, "BusyView.clear"), (5, "Vt.Out.flush"),
                          (8, "plain")])

    def test_multiline_fn_with_needs_fails_clauses(self):
        self.repo.add_file("blood-code/n.blood", """\
fn outer(mut t: Turn) -> u8
    needs { std.sys.Stdio, std.sys.Fs }
    fails { std.sys.IoError, std.Malformed }
{
    std.sys.Stdio.write_out(a)?
    std.sys.Stdio.eprintln("x")
}
fn after() {
    std.sys.Stdio.write_out(b)?
}
std.sys.Stdio.eprintln("really top level")
""")
        sites = audit_writes.scan_repo(self.repo.root)
        self.assertEqual([(s.line, s.function) for s in sites],
                         [(5, "outer"), (6, "outer"), (9, "after"),
                          (11, "<top-level>")])

    def test_string_literal_containing_call_does_not_count(self):
        self.repo.add_file("blood-code/s.blood",
                           'fn f() {\n    let msg = "Stdio.write_out(x)"\n}\n')
        self.assertEqual(audit_writes.scan_repo(self.repo.root), [])

    def test_extra_write_variants_are_detected(self):
        self.repo.add_file("blood-code/v.blood", """\
fn f() {
    std.sys.Stdio.write_out_no_sigpipe(a)?
    std.sys.Stdio.write_err_bytes_no_sigpipe(b)?
    std.sys.Stdio.write_err(c)?
}
""")
        sites = audit_writes.scan_repo(self.repo.root)
        self.assertEqual([s.primitive for s in sites],
                         ["write_out_no_sigpipe",
                          "write_err_bytes_no_sigpipe", "write_err"])


class AllowlistCliTests(TempRepoCase):
    def setUp(self):
        super().setUp()
        self.repo.add_file("blood-code/cli/a.blood", SAMPLE)

    def test_unlisted_exits_1_with_lines(self):
        proc = self.repo.run()
        self.assertEqual(proc.returncode, 1, proc.stderr)
        out = proc.stdout
        self.assertIn("audit_writes: 4 sites, 0 allowlisted, 4 unlisted", out)
        self.assertIn("UNLISTED blood-code/cli/a.blood:2 alpha write_out", out)
        self.assertIn("UNLISTED blood-code/cli/a.blood:7 beta write_err_bytes", out)

    def test_file_plus_function_entries_exit_0(self):
        self.repo.set_allowlist([
            {"file": "blood-code/cli/a.blood", "function": "alpha", "reason": "r"},
            {"file": "blood-code/cli/a.blood", "function": "beta", "reason": "r"},
            {"file": "blood-code/cli/a.blood", "function": "gamma", "reason": "r"},
        ])
        proc = self.repo.run()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("audit_writes: 4 sites, 4 allowlisted, 0 unlisted", proc.stdout)

    def test_wrong_function_does_not_match(self):
        self.repo.set_allowlist([
            {"file": "blood-code/cli/a.blood", "function": "alpha", "reason": "r"},
            {"file": "blood-code/cli/a.blood", "function": "other", "reason": "r"},
        ])
        proc = self.repo.run()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("2 allowlisted, 2 unlisted", proc.stdout)

    def test_star_matches_whole_file(self):
        self.repo.set_allowlist([
            {"file": "blood-code/cli/a.blood", "function": "*", "reason": "r"},
        ])
        proc = self.repo.run()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_primitive_field_narrows_match(self):
        self.repo.set_allowlist([
            {"file": "blood-code/cli/a.blood", "function": "*",
             "primitive": "write_out", "reason": "r"},
        ])
        proc = self.repo.run()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("1 allowlisted, 3 unlisted", proc.stdout)

    def test_missing_allowlist_exits_2(self):
        proc = run_cli(self.repo.root, self.repo.root / "nope.json")
        self.assertEqual(proc.returncode, 2)

    def test_bad_json_allowlist_exits_2(self):
        self.repo.allowlist_path.write_text("{ not json", encoding="utf-8")
        proc = self.repo.run()
        self.assertEqual(proc.returncode, 2)

    def test_non_array_allowlist_exits_2(self):
        self.repo.allowlist_path.write_text('{"file": "x"}', encoding="utf-8")
        proc = self.repo.run()
        self.assertEqual(proc.returncode, 2)

    def test_missing_blood_code_dir_exits_2(self):
        empty = tempfile.TemporaryDirectory()
        self.addCleanup(empty.cleanup)
        al = Path(empty.name) / "allow.json"
        al.write_text("[]", encoding="utf-8")
        proc = run_cli(empty.name, al)
        self.assertEqual(proc.returncode, 2)


class RealRepoTests(unittest.TestCase):
    def test_real_repo_exits_0_with_default_allowlist(self):
        proc = subprocess.run([sys.executable, str(SCRIPT)],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertRegex(proc.stdout,
                         r"audit_writes: \d+ sites, \d+ allowlisted, 0 unlisted")


if __name__ == "__main__":
    unittest.main()
