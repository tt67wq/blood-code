#!/usr/bin/env python3
"""Unit tests for scripts/tui_lab.py (stdlib unittest only, no real pty).

Covers: tape encode/decode round trips (empty payload, multi-frame, truncated
tail), corruption handling, offline replay logic, resize grid semantics,
quiescence helper, screen_contains, golden diff reporting, key map.
"""

import contextlib
import io
import struct
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import tui_lab


def frame(delta, kind, payload):
    return (delta, kind, payload)


class TapeCodecTests(unittest.TestCase):
    def test_header_magic_and_dims(self):
        data = tui_lab.encode_tape(80, 24, [])
        self.assertTrue(data.startswith(tui_lab.MAGIC))
        self.assertEqual(len(tui_lab.MAGIC), 5)
        cols, rows = struct.unpack_from("<HH", data, len(tui_lab.MAGIC))
        self.assertEqual((cols, rows), (80, 24))

    def test_roundtrip_empty_payload(self):
        frames = [frame(0, tui_lab.KIND_OUT, b"")]
        cols, rows, got, truncated = tui_lab.decode_tape(tui_lab.encode_tape(10, 3, frames))
        self.assertEqual((cols, rows), (10, 3))
        self.assertEqual(got, frames)
        self.assertFalse(truncated)

    def test_roundtrip_multi_frame_all_kinds(self):
        frames = [
            frame(0, tui_lab.KIND_MARKER, b"home=/tmp/h"),
            frame(5, tui_lab.KIND_OUT, b"\x1b[2J\x1b[Hhello"),
            frame(120, tui_lab.KIND_IN, b"/help\r"),
            frame(3, tui_lab.KIND_RESIZE, struct.pack("<HH", 60, 24)),
            frame(250, tui_lab.KIND_OUT, "中文🙂".encode("utf-8")),
            frame(1, tui_lab.KIND_IN, b"\x04"),
        ]
        cols, rows, got, truncated = tui_lab.decode_tape(tui_lab.encode_tape(80, 24, frames))
        self.assertEqual(got, frames)
        self.assertFalse(truncated)

    def test_truncated_tail_frame_is_flagged_not_fatal(self):
        whole = tui_lab.encode_tape(80, 24, [
            frame(0, tui_lab.KIND_OUT, b"abc"),
            frame(10, tui_lab.KIND_OUT, b"defgh"),
        ])
        cut = whole[:-2]  # last frame payload incomplete
        cols, rows, got, truncated = tui_lab.decode_tape(cut)
        self.assertTrue(truncated)
        self.assertEqual(got, [frame(0, tui_lab.KIND_OUT, b"abc")])

    def test_truncated_frame_header_is_flagged(self):
        whole = tui_lab.encode_tape(80, 24, [frame(0, tui_lab.KIND_OUT, b"abc")])
        cut = whole[:-4]  # cut inside the single frame payload -> zero frames
        cols, rows, got, truncated = tui_lab.decode_tape(cut)
        self.assertTrue(truncated)
        self.assertEqual(got, [])
        # a dangling partial frame header after a complete frame
        dangling = whole + b"\x01\x00"
        cols, rows, got, truncated = tui_lab.decode_tape(dangling)
        self.assertTrue(truncated)
        self.assertEqual(len(got), 1)

    def test_bad_magic_raises(self):
        with self.assertRaises(tui_lab.TapeError):
            tui_lab.decode_tape(b"NOPE\x01" + struct.pack("<HH", 80, 24))

    def test_short_header_raises(self):
        with self.assertRaises(tui_lab.TapeError):
            tui_lab.decode_tape(b"BCT")

    def test_bad_kind_raises(self):
        data = tui_lab.encode_tape(80, 24, [frame(0, 9, b"x")])
        with self.assertRaises(tui_lab.TapeError):
            tui_lab.decode_tape(data)

    def test_resize_payload_len_checked(self):
        data = tui_lab.encode_tape(80, 24, [frame(0, tui_lab.KIND_RESIZE, b"\x01")])
        with self.assertRaises(tui_lab.TapeError):
            tui_lab.decode_tape(data)

    def test_zero_dims_raise(self):
        data = tui_lab.MAGIC + struct.pack("<HH", 0, 24)
        with self.assertRaises(tui_lab.TapeError):
            tui_lab.decode_tape(data)


class ReplayTests(unittest.TestCase):
    def _tape(self, frames, cols=20, rows=5):
        return tui_lab.encode_tape(cols, rows, frames)

    def test_clear_and_hello(self):
        data = self._tape([frame(0, tui_lab.KIND_OUT, b"\x1b[2J\x1b[Hhello")])
        text, truncated = tui_lab.replay_tape(data)
        self.assertFalse(truncated)
        lines = text.splitlines()
        self.assertEqual(lines[0], "hello")
        self.assertEqual(len(lines), 5)
        self.assertTrue(all(l == "" for l in lines[1:]))

    def test_in_frames_ignored(self):
        data = self._tape([
            frame(0, tui_lab.KIND_OUT, b"ab"),
            frame(1, tui_lab.KIND_IN, b"ZZZZ"),
            frame(1, tui_lab.KIND_OUT, b"cd"),
        ])
        text, _ = tui_lab.replay_tape(data)
        self.assertEqual(text.splitlines()[0], "abcd")

    def test_resize_frame_changes_grid(self):
        data = self._tape([
            frame(0, tui_lab.KIND_OUT, b"top\r\nx\r\ny\r\nmid\r\nbot"),
            frame(1, tui_lab.KIND_RESIZE, struct.pack("<HH", 10, 2)),
        ], cols=20, rows=5)
        text, _ = tui_lab.replay_tape(data)
        lines = text.splitlines()
        # shrinking rows keeps the bottom of the screen
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0], "mid")
        self.assertEqual(lines[1], "bot")

    def test_resize_then_out_uses_new_width(self):
        data = self._tape([
            frame(0, tui_lab.KIND_RESIZE, struct.pack("<HH", 4, 3)),
            frame(1, tui_lab.KIND_OUT, b"abcdef"),
        ], cols=20, rows=5)
        text, _ = tui_lab.replay_tape(data)
        lines = text.splitlines()
        self.assertEqual(lines[0], "abcd")
        self.assertEqual(lines[1], "ef")

    def test_markers_drive_normalization(self):
        data = self._tape([
            frame(0, tui_lab.KIND_MARKER, b"home=/tmp/lab-home-x"),
            frame(0, tui_lab.KIND_MARKER, b"work=/tmp/lab-work-x"),
            frame(0, tui_lab.KIND_OUT, b"/tmp/lab-home-x /tmp/lab-work-x 0123456789abcdef"),
        ], cols=60, rows=3)
        text, _ = tui_lab.replay_tape(data)
        self.assertIn("<HOME> <PWD> <SESSION_ID>", text)
        self.assertNotIn("/tmp/lab-home-x", text)

    def test_truncated_tail_replay_still_renders(self):
        whole = self._tape([
            frame(0, tui_lab.KIND_OUT, b"ok"),
            frame(1, tui_lab.KIND_OUT, b"tail"),
        ])
        text, truncated = tui_lab.replay_tape(whole[:-2])
        self.assertTrue(truncated)
        self.assertEqual(text.splitlines()[0], "ok")

    def test_record_replay_identity(self):
        # The live model and the decoded tape must rebuild the same screen.
        model = tui_lab.TapeModel(20, 5)
        model.marker("home=/tmp/h")
        model.out(b"\x1b[2J\x1b[Hhello ")
        model.out("世界".encode("utf-8"))
        model.in_bytes(b"x")
        model.resize(10, 3)
        model.out(b"\r\nbye")
        live = model.text()
        data = tui_lab.encode_tape(20, 5, [(0, k, p) for k, p in model.events])
        cols, rows, frames, truncated = tui_lab.decode_tape(data)
        rebuilt = tui_lab.model_from_frames(cols, rows, frames)
        self.assertFalse(truncated)
        self.assertEqual(rebuilt.text(), live)


class ScreenResizeTests(unittest.TestCase):
    def test_shrink_cols_truncates(self):
        s = tui_lab.LabScreen(10, 3)
        s.feed("abcdefghij")
        s.resize(5, 3)
        self.assertEqual(s.lines()[0], "abcde")

    def test_grow_cols_pads(self):
        s = tui_lab.LabScreen(5, 2)
        s.feed("ab")
        s.resize(8, 2)
        s.feed("cd")
        self.assertEqual(s.lines()[0], "abcd")

    def test_shrink_rows_keeps_bottom(self):
        s = tui_lab.LabScreen(5, 4)
        s.feed("a\r\nb\r\nc\r\nd")
        s.resize(5, 2)
        self.assertEqual(s.lines(), ["c", "d"])

    def test_grow_rows_appends_blank(self):
        s = tui_lab.LabScreen(5, 2)
        s.feed("a\r\nb")
        s.resize(5, 4)
        self.assertEqual(s.lines(), ["a", "b", "", ""])

    def test_cursor_clamped(self):
        s = tui_lab.LabScreen(10, 5)
        s.feed("\x1b[5;10H")
        s.resize(4, 2)
        self.assertLess(s.row, 2)
        self.assertLess(s.col, 4)
        s.feed("x")  # must not raise

    def test_wide_char_cut_at_boundary(self):
        s = tui_lab.LabScreen(6, 2)
        s.feed("ab中")  # a=col0 b=col1 中=cols2-3
        s.resize(3, 2)  # cuts the wide pair: leader alone must not survive
        line = s.lines()[0]
        self.assertEqual(len(line), 2)
        self.assertNotIn("中", line)


class EscapeCarryTests(unittest.TestCase):
    def test_csi_split_across_feeds(self):
        s = tui_lab.LabScreen(10, 2)
        s.feed("abc\x1b[3")
        s.feed("Dx")  # CSI 3D: col 3 -> 0, then x overwrites a
        self.assertEqual(s.lines()[0], "xbc")

    def test_lone_esc_held_then_completed(self):
        s = tui_lab.LabScreen(10, 2)
        s.feed("hi\x1b")
        s.feed("[K")  # erase to EOL, no visible change but must not print "[K"
        self.assertEqual(s.lines()[0], "hi")

    def test_osc_split_across_feeds(self):
        s = tui_lab.LabScreen(10, 2)
        s.feed("a\x1b]2;tit")
        s.feed("le\x07b")
        self.assertEqual(s.lines()[0], "ab")

    def test_osc_st_terminator_split(self):
        s = tui_lab.LabScreen(10, 2)
        s.feed("a\x1b]7501;state=clear\x1b")
        s.feed("\\b")
        self.assertEqual(s.lines()[0], "ab")

    def test_plain_text_unaffected(self):
        s = tui_lab.LabScreen(10, 2)
        s.feed("hello ")
        s.feed("world")
        self.assertEqual(s.lines()[0], "hello worl")  # 10 cols wrap


class ModelTests(unittest.TestCase):
    def test_utf8_split_across_out_chunks(self):
        model = tui_lab.TapeModel(10, 2)
        raw = "中文".encode("utf-8")
        model.out(raw[:2])
        model.out(raw[2:])
        self.assertEqual(model.text().splitlines()[0], "中文")

    def test_escape_split_across_out_chunks(self):
        model = tui_lab.TapeModel(10, 2)
        model.out(b"\x1b[2")
        model.out(b"J\x1b[Hhi")
        self.assertEqual(model.text().splitlines()[0], "hi")


class NormalizeTests(unittest.TestCase):
    def test_wrapped_session_id_rejoined(self):
        text = ("  ❯   Continue session with: blood-code --resume 18f6060a1c6\n"
                "4d\n  e40\n")
        got = tui_lab.lab_normalize(text)
        self.assertIn("--resume <SESSION_ID>", got)
        self.assertNotIn("18f6060a1c6", got)
        self.assertNotIn("4d", got.replace("<SESSION_ID>", ""))

    def test_plain_words_untouched(self):
        text = "  abcd ef face\n"
        self.assertEqual(tui_lab.lab_normalize(text), text)

    def test_whole_id_and_paths(self):
        text = "/tmp/h /tmp/w 0123456789abcdef\n"
        got = tui_lab.lab_normalize(text, home="/tmp/h", work="/tmp/w")
        self.assertEqual(got, "<HOME> <PWD> <SESSION_ID>\n")


class QuiescenceTests(unittest.TestCase):
    def test_quiet_and_same_screen_is_stable(self):
        self.assertTrue(tui_lab.is_quiescent(10.0, 9.5, 250, ("a",), ("a",)))

    def test_recent_byte_not_stable(self):
        self.assertFalse(tui_lab.is_quiescent(10.0, 9.9, 250, ("a",), ("a",)))

    def test_changed_screen_not_stable(self):
        self.assertFalse(tui_lab.is_quiescent(10.0, 9.0, 250, ("a",), ("b",)))

    def test_exact_quiet_boundary_is_stable(self):
        self.assertTrue(tui_lab.is_quiescent(10.0, 9.75, 250, (), ()))


class ContainsTests(unittest.TestCase):
    def test_positive(self):
        self.assertTrue(tui_lab.screen_contains("unknown command /nosuch", "unknown command"))

    def test_negative(self):
        self.assertFalse(tui_lab.screen_contains("all good", "unknown command"))

    def test_empty_needle(self):
        self.assertTrue(tui_lab.screen_contains("anything", ""))


class GoldenCompareTests(unittest.TestCase):
    def test_pass(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "g.txt"
            p.write_text("line1\nline2\n", encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = tui_lab.compare_golden("x", "line1\nline2\n", p)
            self.assertEqual(rc, 0)
            self.assertIn("PASS x", buf.getvalue())

    def test_diff_reports_first_line(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "g.txt"
            p.write_text("line1\nGOLD\n", encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = tui_lab.compare_golden("x", "line1\nACTUAL\n", p)
            self.assertEqual(rc, 1)
            out = buf.getvalue()
            self.assertIn("line 2", out)
            self.assertIn("GOLD", out)
            self.assertIn("ACTUAL", out)

    def test_missing_golden_is_2(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "nope.txt"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc = tui_lab.compare_golden("x", "a\n", p)
            self.assertEqual(rc, 2)

    def test_eof_difference(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "g.txt"
            p.write_text("a\nb\n", encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = tui_lab.compare_golden("x", "a\n", p)
            self.assertEqual(rc, 1)
            self.assertIn("<EOF>", buf.getvalue())


class KeyMapTests(unittest.TestCase):
    def test_required_keys_present(self):
        required = ["enter", "tab", "esc", "backspace", "up", "down", "left",
                    "right", "ctrl-c", "ctrl-d", "ctrl-u"]
        for name in required:
            self.assertIn(name, tui_lab.KEYS)
            self.assertIsInstance(tui_lab.KEYS[name], bytes)
            self.assertTrue(len(tui_lab.KEYS[name]) >= 1)

    def test_specific_bytes(self):
        self.assertEqual(tui_lab.KEYS["enter"], b"\r")
        self.assertEqual(tui_lab.KEYS["ctrl-d"], b"\x04")
        self.assertEqual(tui_lab.KEYS["ctrl-u"], b"\x15")
        self.assertEqual(tui_lab.KEYS["up"], b"\x1b[A")


class ScenarioSetTests(unittest.TestCase):
    def test_required_scenarios_listed(self):
        names = [s.name for s in tui_lab.SCENARIOS]
        for want in ["help", "resume-empty", "compact-empty", "help-resize",
                     "unknown-slash", "type-no-enter"]:
            self.assertIn(want, names)
        self.assertEqual(len(names), len(set(names)))

    def test_legacy_scenarios_flagged(self):
        by_name = {s.name: s for s in tui_lab.SCENARIOS}
        for name in ("help", "resume-empty", "compact-empty"):
            self.assertTrue(by_name[name].legacy)





class IdleQuietTests(unittest.TestCase):
    """T-159: idle(ms)/assert_quiet accounting is pure byte counting."""

    class _FakeRunner:
        """Minimal stand-in exercising Runner.idle/assert_quiet logic."""

        def __init__(self, chunks):
            self._chunks = list(chunks)
            self.eof = False

        def _poll_read(self, wait):
            if self._chunks:
                return self._chunks.pop(0)
            time.sleep(min(wait, 0.01))
            return None

    def test_idle_counts_out_bytes_and_assert_quiet_fails(self):
        r = self._FakeRunner([b"abc", b"de"])
        tui_lab.Runner.idle(r, 30)
        self.assertEqual(r._idle_bytes, 5)
        with self.assertRaises(tui_lab.ScenarioFailed):
            tui_lab.Runner.assert_quiet(r)

    def test_idle_zero_bytes_assert_quiet_passes(self):
        r = self._FakeRunner([])
        tui_lab.Runner.idle(r, 30)
        self.assertEqual(r._idle_bytes, 0)
        tui_lab.Runner.assert_quiet(r)  # must not raise

    def test_assert_quiet_without_idle_fails(self):
        r = self._FakeRunner([])
        with self.assertRaises(tui_lab.ScenarioFailed):
            tui_lab.Runner.assert_quiet(r)

    def test_idle_scenario_registered(self):
        names = [s.name for s in tui_lab.SCENARIOS]
        self.assertIn("idle", names)
        idle = next(s for s in tui_lab.SCENARIOS if s.name == "idle")
        ops = [step[0] for step in idle.steps]
        self.assertIn("idle", ops)
        self.assertIn("assert_quiet", ops)
        ms = next(step[1] for step in idle.steps if step[0] == "idle")
        self.assertGreaterEqual(ms, 1000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
