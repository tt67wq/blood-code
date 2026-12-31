#!/usr/bin/env python3
"""tui_lab: real-PTY scenario lab with tape record/replay for bin/blood-code.

Stdlib only. Scenarios run the binary under pty.fork with an isolated
HOME/PWD (same SETTINGS_JSON as tui_golden.py), TERM=xterm-256color,
BLOOD_CODE_THEME=dark, COLUMNS/LINES, no NO_COLOR. Instead of sleeping a
fixed idle time, wait_stable() waits for output quiescence: no new bytes
for QUIET_MS and the rendered screen equal to the previous sample.

Every run can record a binary tape (magic BCTP\\x01 + cols/rows u16 LE,
then frames delta_ms i32 + kind u8 + len u32 + payload, LE):
  kind 1=out (pty bytes), 2=in (keys sent), 3=resize (cols u16 + rows u16),
  4=marker (label; home=/work= drive normalization).

CLI:
  python3 scripts/tui_lab.py                 run all scenarios (0/1/2)
  python3 scripts/tui_lab.py --list          list scenario names (steps:
      wait_stable / keys / key / resize / idle MS / assert_quiet /
      screen_contains / screen_not_contains / golden)
  python3 scripts/tui_lab.py --scenario NAME run one scenario (repeatable)
  python3 scripts/tui_lab.py --record        re-record tapes + goldens
  python3 scripts/tui_lab.py --replay TAPE   offline replay, no binary needed
  python3 scripts/tui_lab.py --bin PATH      binary (default bin/blood-code)

--replay feeds out frames to a VT grid, applies resize frames, ignores in
frames, and compares the final normalized screen to fixtures/tui_lab/<name>.txt.
A truncated tail frame is ignored with a notice; other corruption exits 2.
"""

from __future__ import annotations

import argparse
import codecs
import fcntl
import os
import pty
import re
import select
import signal
import struct
import sys
import tempfile
import termios
import time
from pathlib import Path

import tui_golden
from tui_golden import (
    Screen,
    ScenarioFailed,
    ScenarioTimeout,
    SETTINGS_JSON,
    normalize_screen,
    render_screen,
)

ROOT = Path(__file__).resolve().parent.parent
LAB_DIR = ROOT / "fixtures" / "tui_lab"
LEGACY_GOLDEN_DIR = ROOT / "fixtures" / "tui_golden"
DEFAULT_BIN = ROOT / "bin" / "blood-code"

QUIET_MS = 250
STABLE_TIMEOUT = 10.0
EXIT_TIMEOUT = 5.0

MAGIC = b"BCTP\x01"
KIND_OUT = 1
KIND_IN = 2
KIND_RESIZE = 3
KIND_MARKER = 4
KINDS = (KIND_OUT, KIND_IN, KIND_RESIZE, KIND_MARKER)
FRAME_HDR = struct.Struct("<iBI")  # delta_ms, kind, len

KEYS = {
    "enter": b"\r",
    "tab": b"\t",
    "esc": b"\x1b",
    "backspace": b"\x7f",
    "up": b"\x1b[A",
    "down": b"\x1b[B",
    "right": b"\x1b[C",
    "left": b"\x1b[D",
    "ctrl-c": b"\x03",
    "ctrl-d": b"\x04",
    "ctrl-u": b"\x15",
}


class TapeError(Exception):
    pass


# --------------------------------------------------------------------------
# tape codec


def encode_tape(cols: int, rows: int, frames) -> bytes:
    out = bytearray(MAGIC + struct.pack("<HH", cols, rows))
    for delta, kind, payload in frames:
        out.extend(FRAME_HDR.pack(int(delta), kind, len(payload)))
        out.extend(payload)
    return bytes(out)


def decode_tape(data: bytes):
    """-> (cols, rows, frames, truncated). Truncated tail frame => flag True;
    bad magic/header/kind/resize payload => TapeError."""
    if len(data) < len(MAGIC) + 4 or data[:len(MAGIC)] != MAGIC:
        raise TapeError("bad tape magic/header")
    cols, rows = struct.unpack_from("<HH", data, len(MAGIC))
    if cols == 0 or rows == 0:
        raise TapeError("tape header has zero cols/rows")
    frames = []
    truncated = False
    i = len(MAGIC) + 4
    n = len(data)
    while i < n:
        if n - i < FRAME_HDR.size:
            truncated = True
            break
        delta, kind, length = FRAME_HDR.unpack_from(data, i)
        if kind not in KINDS:
            raise TapeError("bad frame kind %d at offset %d" % (kind, i))
        if kind == KIND_RESIZE and length != 4:
            raise TapeError("resize frame payload must be 4 bytes (got %d)" % length)
        start = i + FRAME_HDR.size
        if n - start < length:
            truncated = True
            break
        frames.append((delta, kind, data[start:start + length]))
        i = start + length
    return cols, rows, frames, truncated


# --------------------------------------------------------------------------
# VT grid with resize + chunk-safe UTF-8 feeding


class LabScreen(Screen):
    """tui_golden.Screen plus terminal-style resize (clip columns, keep the
    bottom rows when shrinking, clamp cursor, drop split wide pairs) and a
    carry buffer so escape sequences split across pty reads stay intact
    (tui_golden.feed drops an incomplete trailing ESC; live reads must not)."""

    def __init__(self, cols: int, rows: int):
        super().__init__(cols, rows)
        self._carry = ""

    def feed(self, text: str) -> None:
        s = self._carry + text
        self._carry = ""
        cut = self._incomplete_tail(s)
        if cut is not None:
            self._carry = s[cut:]
            s = s[:cut]
        super().feed(s)

    @staticmethod
    def _incomplete_tail(s: str):
        i = s.rfind("\x1b")
        if i < 0:
            return None
        rest = s[i:]
        if len(rest) == 1:
            return i
        nxt = rest[1]
        if nxt == "[":
            j = 2
            while j < len(rest) and 0x20 <= ord(rest[j]) <= 0x3F:
                j += 1
            return None if j < len(rest) else i  # CSI missing final byte
        if nxt == "]":
            j = 2
            while j < len(rest):
                if rest[j] == "\x07":
                    return None
                if rest[j] == "\x1b" and j + 1 < len(rest) and rest[j + 1] == "\\":
                    return None
                j += 1
            return i  # OSC unterminated
        if nxt in "()*+":
            return None if len(rest) >= 3 else i
        return None  # two-byte escapes complete

    def resize(self, cols: int, rows: int) -> None:
        cols = max(1, int(cols))
        rows = max(1, int(rows))
        old_rows = self.rows
        if rows < old_rows:
            self.grid = self.grid[old_rows - rows:]
        elif rows > old_rows:
            self.grid.extend([[" "] * self.cols for _ in range(rows - old_rows)])
        new_grid = []
        for row in self.grid:
            row = row[:cols]
            if row and (row[-1] == "" or tui_golden._is_wide(row[-1])):
                # wide pair cut in half: drop the orphan leader/placeholder
                row[-1] = " "
            if len(row) < cols:
                row = row + [" "] * (cols - len(row))
            new_grid.append(row)
        self.grid = new_grid
        self.cols = cols
        self.rows = rows
        self.row = min(self.row, rows - 1)
        self.col = min(self.col, cols - 1)
        self.wrap_pending = False


def screen_text(screen: LabScreen) -> str:
    return "\n".join(screen.lines()) + "\n"


def lab_normalize(text: str, home: str = "", work: str = "") -> str:
    """normalize_screen plus wrapped session ids: at narrow widths the
    16-hex id after '--resume ' splits across grid lines and the
    word-boundary regex misses the pieces. Rejoin that tail (hex chars and
    grid whitespace only) and blank it when it carries a full 16-hex id."""
    text = normalize_screen(text, home, work)
    def _join(m):
        hexish = re.sub(r"[^0-9a-f]", "", m.group(1))
        if len(hexish) >= 16:
            return "--resume <SESSION_ID>"
        return m.group(0)
    return re.sub(r"--resume ([0-9a-f\s]+)", _join, text)




def _markers(frames):
    home = work = ""
    for _, kind, payload in frames:
        if kind != KIND_MARKER:
            continue
        label = payload.decode("utf-8", "replace")
        if label.startswith("home="):
            home = label[5:]
        elif label.startswith("work="):
            work = label[5:]
    return home, work


def model_from_frames(cols: int, rows: int, frames) -> "TapeModel":
    """Rebuild the exact live model from decoded frames (markers included)."""
    model = TapeModel(cols, rows)
    model.events = []  # rebuilt text only; events not needed
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    home = work = ""
    for _, kind, payload in frames:
        if kind == KIND_OUT:
            model.screen.feed(decoder.decode(payload))
        elif kind == KIND_RESIZE:
            c, r = struct.unpack("<HH", payload)
            model.screen.resize(c, r)
            model.cols, model.rows = c, r
        elif kind == KIND_MARKER:
            label = payload.decode("utf-8", "replace")
            if label.startswith("home="):
                home = label[5:]
            elif label.startswith("work="):
                work = label[5:]
        # KIND_IN ignored for rendering
    model.home, model.work = home, work
    return model


def replay_tape(data: bytes):
    """Decode + rebuild + normalize. -> (screen_text, truncated)."""
    cols, rows, frames, truncated = decode_tape(data)
    model = model_from_frames(cols, rows, frames)
    return model.text(), truncated


class TapeModel:
    """Live record-side model: incremental UTF-8 decode into a LabScreen,
    event log for tape encoding, home/work markers for normalization."""

    def __init__(self, cols: int, rows: int):
        self.cols = cols
        self.rows = rows
        self.screen = LabScreen(cols, rows)
        self.decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self.events = []  # (kind, payload)
        self.home = ""
        self.work = ""
        self.last_ms = time.monotonic() * 1000.0

    def _delta(self) -> int:
        now = time.monotonic() * 1000.0
        d = int(now - self.last_ms)
        self.last_ms = now
        return max(0, min(d, 2 ** 31 - 1))

    def _log(self, kind: int, payload: bytes) -> None:
        self.events.append((kind, payload))

    def marker(self, label: str) -> None:
        payload = label.encode("utf-8")
        self._log(KIND_MARKER, payload)
        if label.startswith("home="):
            self.home = label[5:]
        elif label.startswith("work="):
            self.work = label[5:]

    def out(self, data: bytes) -> None:
        self._log(KIND_OUT, data)
        self.screen.feed(self.decoder.decode(data))

    def in_bytes(self, data: bytes) -> None:
        self._log(KIND_IN, data)

    def resize(self, cols: int, rows: int) -> None:
        self._log(KIND_RESIZE, struct.pack("<HH", cols, rows))
        self.screen.resize(cols, rows)
        self.cols, self.rows = cols, rows

    def snapshot(self):
        return tuple(self.screen.lines())

    def text(self) -> str:
        return lab_normalize(screen_text(self.screen), self.home, self.work)

    def tape_bytes(self, initial_cols: int, initial_rows: int) -> bytes:
        frames = []
        for kind, payload in self.events:
            frames.append((0, kind, payload))
        return encode_tape(initial_cols, initial_rows, frames)


def is_quiescent(now: float, last_byte: float, quiet_ms: int, prev, cur) -> bool:
    """Pure quiescence decision: no bytes for quiet_ms AND screen unchanged."""
    return (now - last_byte) * 1000.0 >= quiet_ms and prev == cur


def screen_contains(text: str, needle: str) -> bool:
    return needle in text


def compare_golden(name: str, actual: str, golden_path: Path) -> int:
    """0=PASS, 1=diff (first differing line printed), 2=missing golden."""
    if not golden_path.exists():
        print("missing golden %s; run with --record" % golden_path, file=sys.stderr)
        return 2
    expected = golden_path.read_bytes().splitlines()
    got = actual.encode("utf-8").splitlines()
    for idx in range(max(len(expected), len(got))):
        e = expected[idx] if idx < len(expected) else None
        g = got[idx] if idx < len(got) else None
        if e != g:
            print("FAIL %s: first difference at line %d" % (name, idx + 1))
            print("  golden: %s" % ("<EOF>" if e is None else e.decode("utf-8", "replace")))
            print("  actual: %s" % ("<EOF>" if g is None else g.decode("utf-8", "replace")))
            return 1
    print("PASS %s" % name)
    return 0


# --------------------------------------------------------------------------
# live pty runner


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        n = os.write(fd, view)
        view = view[n:]


def _exit_code(status: int) -> int:
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    if os.WIFSIGNALED(status):
        return 128 + os.WTERMSIG(status)
    return 1


def _kill(pid: int) -> None:
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    try:
        os.waitpid(pid, 0)
    except ChildProcessError:
        pass


class Runner:
    """One scenario under a real pty; every byte in/out is taped."""

    def __init__(self, binary: Path, cols: int, rows: int,
                 quiet_ms: int = QUIET_MS, timeout: float = STABLE_TIMEOUT):
        self.quiet_ms = quiet_ms
        self.timeout = timeout
        self.cols = cols
        self.rows = rows
        self.initial = (cols, rows)
        self._tmp_home = tempfile.TemporaryDirectory(prefix="tui-lab-home-")
        self._tmp_work = tempfile.TemporaryDirectory(prefix="tui-lab-work-")
        self.home = self._tmp_home.name
        self.work = self._tmp_work.name
        os.makedirs(os.path.join(self.home, ".blood-code"), exist_ok=True)
        with open(os.path.join(self.home, ".blood-code", "settings.json"),
                  "w", encoding="utf-8") as f:
            f.write(SETTINGS_JSON)
        # T-165: one lab skill so /skills <Tab> completes a concrete name.
        skill_dir = os.path.join(self.home, ".claude", "skills", "conductor")
        os.makedirs(skill_dir, exist_ok=True)
        with open(os.path.join(skill_dir, "SKILL.md"), "w", encoding="utf-8") as f:
            f.write("---\nname: conductor\ndescription: lab skill\n---\n")
        env = {
            "HOME": self.home,
            "PWD": self.work,
            "TERM": "xterm-256color",
            "BLOOD_CODE_THEME": "dark",
            "COLUMNS": str(cols),
            "LINES": str(rows),
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "LANG": os.environ.get("LANG", "en_US.UTF-8"),
        }
        env.pop("NO_COLOR", None)
        self.model = TapeModel(cols, rows)
        self.model.marker("home=" + self.home)
        self.model.marker("work=" + self.work)
        pid, fd = pty.fork()
        if pid == 0:
            try:
                fcntl.ioctl(0, termios.TIOCSWINSZ,
                            struct.pack("HHHH", rows, cols, 0, 0))
                os.chdir(self.work)
                os.execvpe(str(binary), [str(binary)], env)
            except Exception:
                os._exit(127)
        self.pid = pid
        self.fd = fd
        self.eof = False
        self.reaped = False
        self.exit_status = None

    # -- steps ----------------------------------------------------------

    def keys(self, data: bytes) -> None:
        if self.eof:
            raise ScenarioFailed("pty at EOF; cannot send keys")
        try:
            _write_all(self.fd, data)
        except OSError as exc:
            raise ScenarioFailed("process closed pty before input: %s" % exc)
        self.model.in_bytes(data)

    def key(self, name: str) -> None:
        if name not in KEYS:
            raise ScenarioFailed("unknown key name %r" % name)
        self.keys(KEYS[name])

    def resize(self, cols: int, rows: int) -> None:
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ,
                    struct.pack("HHHH", rows, cols, 0, 0))
        try:
            os.killpg(self.pid, signal.SIGWINCH)
        except OSError:
            os.kill(self.pid, signal.SIGWINCH)
        self.model.resize(cols, rows)

    def _poll_read(self, wait: float):
        if self.eof:
            return None
        r, _, _ = select.select([self.fd], [], [], wait)
        if not r:
            return None
        try:
            chunk = os.read(self.fd, 65536)
        except OSError:
            self.eof = True
            return None
        if not chunk:
            self.eof = True
            return None
        self.model.out(chunk)
        return chunk

    def wait_stable(self) -> None:
        deadline = time.monotonic() + self.timeout
        last_byte = time.monotonic()
        prev = self.model.snapshot()
        while True:
            now = time.monotonic()
            if now >= deadline:
                raise ScenarioTimeout("no quiescence within %.1fs" % self.timeout)
            wait = min(0.05, max(0.0, self.quiet_ms / 1000.0 - (now - last_byte)))
            chunk = self._poll_read(wait)
            if chunk is not None:
                last_byte = time.monotonic()
                continue
            if self.eof:
                raise ScenarioFailed("pty hit EOF before screen stabilized")
            now = time.monotonic()
            cur = self.model.snapshot()
            if is_quiescent(now, last_byte, self.quiet_ms, prev, cur):
                return
            prev = cur

    def idle(self, ms: int) -> None:
        """T-159: drain out bytes for a fixed silent window; count them.

        No keys are sent. The byte count is kept for assert_quiet().
        """
        self._idle_bytes = 0
        deadline = time.monotonic() + ms / 1000.0
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                break
            chunk = self._poll_read(min(0.05, left))
            if chunk is not None:
                self._idle_bytes += len(chunk)
            if self.eof:
                raise ScenarioFailed("pty hit EOF during idle window")

    # -- assertions -----------------------------------------------------

    def assert_quiet(self) -> None:
        """T-159: the preceding idle(ms) window must contain zero out bytes."""
        n = getattr(self, "_idle_bytes", None)
        if n is None:
            raise ScenarioFailed("assert_quiet without a preceding idle step")
        if n != 0:
            raise ScenarioFailed("idle window wrote %d out bytes (want 0)" % n)

    def screen_contains(self, text: str) -> None:
        if not screen_contains(self.model.text(), text):
            raise ScenarioFailed("screen does not contain %r" % text)

    def screen_not_contains(self, text: str) -> None:
        if screen_contains(self.model.text(), text):
            raise ScenarioFailed("screen unexpectedly contains %r" % text)

    def golden(self, name: str, golden_dir: Path = LAB_DIR) -> int:
        return compare_golden(name, self.model.text(), golden_dir / (name + ".txt"))

    # -- teardown ---------------------------------------------------------

    def finish(self) -> int:
        """Ctrl+U (drop residual input: raw EOF would submit it) then Ctrl+D;
        drain until exit; the child must exit 0."""
        deadline = time.monotonic() + EXIT_TIMEOUT
        try:
            self.keys(KEYS["ctrl-u"] + KEYS["ctrl-d"])
        except ScenarioFailed:
            pass  # pty already closed; still reap below
        while self.exit_status is None:
            if time.monotonic() >= deadline:
                raise ScenarioTimeout("child did not exit after Ctrl+D")
            chunk = self._poll_read(0.05)
            if chunk is not None:
                continue
            done, status = os.waitpid(self.pid, os.WNOHANG)
            if done == self.pid:
                self.exit_status = _exit_code(status)
                self.reaped = True
        if self.exit_status != 0:
            raise ScenarioFailed("process exited with status %d" % self.exit_status)
        return self.exit_status

    def close(self) -> None:
        if not self.reaped:
            _kill(self.pid)
            self.reaped = True
        try:
            os.close(self.fd)
        except OSError:
            pass
        self._tmp_home.cleanup()
        self._tmp_work.cleanup()


# --------------------------------------------------------------------------
# scenarios


class Scenario:
    def __init__(self, name, steps, cols=80, rows=24, legacy=False):
        self.name = name
        self.steps = steps
        self.cols = cols
        self.rows = rows
        self.legacy = legacy  # also compare against fixtures/tui_golden/<name>.txt


def _legacy_steps(cmd: bytes):
    # golden checked on the final post-teardown screen (matches tui_golden)
    return [
        ("wait_stable",),
        ("keys", cmd),
        ("wait_stable",),
    ]


SCENARIOS = [
    Scenario("help", _legacy_steps(b"/help\r"), legacy=True),
    Scenario("resume-empty", _legacy_steps(b"/resume\r"), legacy=True),
    Scenario("compact-empty", _legacy_steps(b"/compact\r"), legacy=True),
    # vt.blood has no SIGWINCH redraw yet: resize alone emits nothing, so a
    # second /help proves the app picks up the new winsize (60-col wrap).
    # /clear before it resets the screen so the final grid does not depend
    # on how far the first help listing happened to scroll.
    Scenario("help-resize", [
        ("wait_stable",),
        ("keys", b"/help\r"),
        ("wait_stable",),
        ("resize", 60, 24),
        ("wait_stable",),
        ("keys", b"/clear\r"),
        ("wait_stable",),
        ("keys", b"/help\r"),
        ("wait_stable",),
        ("golden",),
    ]),
    Scenario("unknown-slash", [
        ("wait_stable",),
        ("keys", b"/nosuch\r"),
        ("wait_stable",),
        ("screen_contains", "unknown command"),
        ("golden",),
    ]),
    Scenario("type-no-enter", [
        ("wait_stable",),
        ("keys", b"hello tui lab"),
        ("wait_stable",),
        ("screen_contains", "hello tui lab"),
        ("screen_not_contains", "you:"),
    ]),
    # T-159: idle zero-write. After /help settles, a >=1s silent window must
    # contain no out bytes at all (no redraw spam while nothing changes).
    Scenario("idle", [
        ("wait_stable",),
        ("keys", b"/help\r"),
        ("wait_stable",),
        ("idle", 1000),
        ("assert_quiet",),
        ("screen_contains", "/help"),
    ]),
    # T-165: a keystroke after a Tab completion must end that Tab rotation.
    # Older driver only reset the rotation on an edit event; plain characters
    # are .Continue (never queued), so the stale origin clobbered the typed
    # text: "/skills" Tab -> "/skills ", type "con", Tab -> "/skills " again.
    Scenario("skills-tab", [
        ("wait_stable",),
        ("keys", b"/sk\t"),
        ("wait_stable",),
        ("screen_contains", "/skills"),
        ("keys", b"con"),
        ("wait_stable",),
        ("screen_contains", "/skills con"),
        ("keys", b"\t"),
        ("wait_stable",),
        ("screen_contains", "/skills conductor"),
    ]),
]


def _golden_names(scenario: Scenario):
    names = [step[1] if len(step) > 1 else scenario.name
             for step in scenario.steps if step[0] == "golden"]
    if scenario.legacy and scenario.name not in names:
        names.append(scenario.name)
    return names


def _run_steps(runner: Runner, scenario: Scenario, record: bool) -> int:
    rc = 0
    for step in scenario.steps:
        op = step[0]
        if op == "wait_stable":
            runner.wait_stable()
        elif op == "keys":
            runner.keys(step[1])
        elif op == "key":
            runner.key(step[1])
        elif op == "resize":
            runner.resize(step[1], step[2])
        elif op == "idle":
            runner.idle(step[1])
        elif op == "assert_quiet":
            runner.assert_quiet()
        elif op == "screen_contains":
            runner.screen_contains(step[1])
        elif op == "screen_not_contains":
            runner.screen_not_contains(step[1])
        elif op == "golden":
            # marks the scenario for golden comparison; the comparison itself
            # runs on the final post-teardown screen (what the tape rebuilds)
            pass
        else:
            raise ScenarioFailed("unknown step %r" % (op,))
    return rc


def run_one(scenario: Scenario, binary: Path, record: bool) -> int:
    runner = Runner(binary, scenario.cols, scenario.rows)
    golden_names = _golden_names(scenario)
    try:
        rc = _run_steps(runner, scenario, record)
        runner.finish()
        final = runner.model.text()
        if record:
            LAB_DIR.mkdir(parents=True, exist_ok=True)
            (LAB_DIR / (scenario.name + ".tape")).write_bytes(
                runner.model.tape_bytes(*runner.initial))
            for name in golden_names:
                (LAB_DIR / (name + ".txt")).write_bytes(final.encode("utf-8"))
                print("UPDATE %s" % name)
            if scenario.legacy:
                # final screen must still equal the untouched tui_golden file
                rc = max(rc, compare_golden(scenario.name, final,
                                            LEGACY_GOLDEN_DIR / (scenario.name + ".txt")))
            if rc == 0:
                print("RECORD %s" % scenario.name)
            return rc
        for name in golden_names:
            got = compare_golden(name, final, LAB_DIR / (name + ".txt"))
            if got == 2:
                return 2
            rc = max(rc, got)
        # hard invariant: the recorded tape rebuilds the exact live screen
        tape_path = LAB_DIR / (scenario.name + ".tape")
        if tape_path.exists():
            replayed, truncated = replay_tape(tape_path.read_bytes())
            if truncated:
                print("note: %s has a truncated tail frame (ignored)" % tape_path.name)
            if replayed != final:
                print("FAIL %s: tape replay screen != live screen" % scenario.name)
                rc = 1
        if scenario.legacy:
            rc = max(rc, compare_golden(scenario.name, final,
                                        LEGACY_GOLDEN_DIR / (scenario.name + ".txt")))
        return rc
    except ScenarioTimeout as exc:
        print("FAIL %s: timed out (%s)" % (scenario.name, exc))
        return 1
    except ScenarioFailed as exc:
        print("FAIL %s: %s" % (scenario.name, exc))
        return 1
    finally:
        runner.close()


# --------------------------------------------------------------------------
# CLI


def _replay_cli(tape_path: Path) -> int:
    if not tape_path.is_file():
        print("tape not found: %s" % tape_path, file=sys.stderr)
        return 2
    name = tape_path.stem
    try:
        actual, truncated = replay_tape(tape_path.read_bytes())
    except TapeError as exc:
        print("corrupt tape %s: %s" % (tape_path, exc), file=sys.stderr)
        return 2
    if truncated:
        print("note: truncated tail frame ignored in %s" % tape_path.name)
    golden_path = LAB_DIR / (name + ".txt")
    if not golden_path.exists() and name in {s.name for s in SCENARIOS if s.legacy}:
        golden_path = LEGACY_GOLDEN_DIR / (name + ".txt")
    return compare_golden(name, actual, golden_path)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="list scenario names")
    parser.add_argument("--scenario", action="append", metavar="NAME",
                        help="run only this scenario (repeatable)")
    parser.add_argument("--replay", metavar="TAPE",
                        help="offline tape replay against fixtures/tui_lab/<name>.txt")
    parser.add_argument("--record", "--update", action="store_true",
                        help="re-record tapes and goldens into fixtures/tui_lab/")
    parser.add_argument("--bin", default=str(DEFAULT_BIN),
                        help="path to blood-code binary (default bin/blood-code)")
    args = parser.parse_args(argv)

    if args.list:
        for s in SCENARIOS:
            print(s.name)
        return 0
    if args.replay:
        return _replay_cli(Path(args.replay))

    by_name = {s.name: s for s in SCENARIOS}
    selected = SCENARIOS
    if args.scenario:
        unknown = [n for n in args.scenario if n not in by_name]
        if unknown:
            print("unknown scenario(s): %s (see --list)" % ", ".join(unknown),
                  file=sys.stderr)
            return 2
        selected = [by_name[n] for n in args.scenario]

    binary = Path(args.bin)
    if not binary.is_file():
        print("binary not found: %s; run 'make build' first" % binary, file=sys.stderr)
        return 2
    binary = binary.resolve()

    if not args.record:
        for s in selected:
            for name in _golden_names(s):
                if not (LAB_DIR / (name + ".txt")).exists():
                    print("missing golden %s; run with --record" % (LAB_DIR / (name + ".txt")),
                          file=sys.stderr)
                    return 2

    rc = 0
    for s in selected:
        got = run_one(s, binary, args.record)
        if got == 2:
            return 2
        rc = max(rc, got)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())

