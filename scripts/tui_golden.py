#!/usr/bin/env python3
"""TUI golden snapshots: run bin/blood-code under a real pty and compare
normalized col/row screen grids against fixtures/tui_golden/<scenario>.txt.

Stdlib only (pty/os/select/termios/tempfile/unicodedata). Every scenario runs
with an isolated HOME/PWD, fixed TERM/theme/COLUMNS/LINES, no NO_COLOR, and
no network: only local slash commands (/help, /resume, /compact) are driven.
"""

from __future__ import annotations

import argparse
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
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_DIR = ROOT / "fixtures" / "tui_golden"
DEFAULT_BIN = ROOT / "bin" / "blood-code"
SCENARIO_TIMEOUT = 10.0
IDLE_WAIT = 0.2
SESSION_ID_RE = re.compile(r"\b[0-9a-f]{16}\b")


class ScenarioTimeout(Exception):
    pass


class ScenarioFailed(Exception):
    pass


def _is_wide(ch: str) -> bool:
    return unicodedata.east_asian_width(ch) in ("W", "F")


class Screen:
    """Minimal VT screen: printable cells, CR/LF/scroll, CSI H/f/A/B/C/D/J/K,
    autowrap, CJK/fullwidth two-column cells with a placeholder in column 2,
    backspace, and swallowed SGR/OSC/other escape sequences."""

    def __init__(self, cols: int, rows: int):
        self.cols = max(1, int(cols))
        self.rows = max(1, int(rows))
        self.grid = [[" "] * self.cols for _ in range(self.rows)]
        self.row = 0
        self.col = 0
        self.wrap_pending = False

    def _scroll(self) -> None:
        if self.rows <= 1:
            self.grid[0] = [" "] * self.cols
        else:
            del self.grid[0]
            self.grid.append([" "] * self.cols)
        self.row = self.rows - 1

    def _next_line(self) -> None:
        self.row += 1
        if self.row >= self.rows:
            self._scroll()

    def _clear_pair(self, row: int, col: int) -> None:
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            return
        if self.grid[row][col] == "" and col > 0:
            self.grid[row][col - 1] = " "
        elif col + 1 < self.cols and self.grid[row][col + 1] == "":
            self.grid[row][col + 1] = " "
        self.grid[row][col] = " "

    def _put(self, ch: str) -> None:
        if unicodedata.combining(ch):
            if self.col > 0:
                c = self.col - 1
                if self.grid[self.row][c] == "" and c > 0:
                    c -= 1
                if self.grid[self.row][c] != "":
                    self.grid[self.row][c] += ch
            return
        if self.wrap_pending:
            self.wrap_pending = False
            self.col = 0
            self._next_line()
        w = 2 if _is_wide(ch) else 1
        if self.col + w > self.cols:
            self.col = 0
            self._next_line()
        r = self.row
        c = self.col
        self._clear_pair(r, c)
        if w == 2:
            self._clear_pair(r, c + 1)
        self.grid[r][c] = ch
        if w == 2:
            self.grid[r][c + 1] = ""
        self.col += w
        if self.col >= self.cols:
            self.col = self.cols - 1
            self.wrap_pending = True

    def _blank_row(self, row: int) -> None:
        self.grid[row] = [" "] * self.cols

    def _erase_display(self, mode: int) -> None:
        if mode in (2, 3):
            for r in range(self.rows):
                self._blank_row(r)
        elif mode == 1:
            for r in range(self.row):
                self._blank_row(r)
            for c in range(min(self.col + 1, self.cols)):
                self._clear_pair(self.row, c)
        else:
            for c in range(self.col, self.cols):
                self._clear_pair(self.row, c)
            for r in range(self.row + 1, self.rows):
                self._blank_row(r)

    def _erase_line(self, mode: int) -> None:
        if mode == 2:
            self._blank_row(self.row)
        elif mode == 1:
            for c in range(min(self.col + 1, self.cols)):
                self._clear_pair(self.row, c)
        else:
            for c in range(self.col, self.cols):
                self._clear_pair(self.row, c)

    @staticmethod
    def _params(raw: str):
        p = raw.lstrip("?><=")
        # Ignore intermediate bytes (e.g. space) if any; keep numeric params.
        p = "".join(ch for ch in p if ch.isdigit() or ch in ";:")
        if p == "":
            return []
        out = []
        for part in p.split(";"):
            try:
                out.append(int(part) if part else 0)
            except ValueError:
                out.append(0)
        return out

    def _csi(self, raw: str, final: str) -> None:
        if final == "m":
            return
        if final in ("H", "f", "A", "B", "C", "D", "G", "d", "J", "K"):
            self.wrap_pending = False
        nums = self._params(raw)
        def arg(idx: int, default: int) -> int:
            if idx < len(nums) and nums[idx] > 0:
                return nums[idx]
            return default
        if final in ("H", "f"):
            r = arg(0, 1) - 1
            c = arg(1, 1) - 1
            self.row = max(0, min(self.rows - 1, r))
            self.col = max(0, min(self.cols - 1, c))
        elif final == "A":
            self.row = max(0, self.row - arg(0, 1))
        elif final == "B":
            self.row = min(self.rows - 1, self.row + arg(0, 1))
        elif final == "C":
            self.col = min(self.cols - 1, self.col + arg(0, 1))
        elif final == "D":
            self.col = max(0, self.col - arg(0, 1))
        elif final == "G":
            self.col = max(0, min(self.cols - 1, arg(0, 1) - 1))
        elif final == "d":
            self.row = max(0, min(self.rows - 1, arg(0, 1) - 1))
        elif final == "J":
            self._erase_display(arg(0, 0))
        elif final == "K":
            self._erase_line(arg(0, 0))
        # h/l/?h/?l (DEC modes), n, u, t, etc. are intentionally ignored.

    def feed(self, text: str) -> None:
        s = text
        i = 0
        n = len(s)
        saved = None
        while i < n:
            ch = s[i]
            if ch == "\x1b":
                if i + 1 >= n:
                    break
                nxt = s[i + 1]
                if nxt == "[":
                    j = i + 2
                    while j < n:
                        o = ord(s[j])
                        if 0x20 <= o <= 0x3F:
                            j += 1
                            continue
                        break
                    if j >= n:
                        break
                    final = s[j]
                    self._csi(s[i + 2:j], final)
                    i = j + 1
                    continue
                if nxt == "]":  # OSC ... BEL or ST (ESC \\)
                    j = i + 2
                    while j < n:
                        if s[j] == "\x07":
                            j += 1
                            break
                        if s[j] == "\x1b" and j + 1 < n and s[j + 1] == "\\":
                            j += 2
                            break
                        j += 1
                    i = j
                    continue
                if nxt in "()*+":
                    i += 3
                    continue
                if nxt == "7":
                    saved = (self.row, self.col)
                    i += 2
                    continue
                if nxt == "8":
                    if saved is not None:
                        self.row, self.col = saved
                    i += 2
                    continue
                i += 2
                continue
            if ch == "\r":
                self.wrap_pending = False
                self.col = 0
            elif ch == "\n":
                self.wrap_pending = False
                self._next_line()
            elif ch == "\b":
                self.wrap_pending = False
                self.col = max(0, self.col - 1)
            elif ch == "\t":
                self.wrap_pending = False
                spaces = 8 - (self.col % 8)
                for _ in range(spaces):
                    self._put(" ")
            elif ord(ch) < 32 or ord(ch) == 127:
                pass
            else:
                self._put(ch)
            i += 1

    def lines(self):
        out = []
        for row in self.grid:
            line = "".join(cell for cell in row if cell != "")
            out.append(line.rstrip(" "))
        return out


def render_screen(data, cols: int = 80, rows: int = 24) -> str:
    if isinstance(data, (bytes, bytearray)):
        text = bytes(data).decode("utf-8", errors="replace")
    else:
        text = data
    screen = Screen(cols, rows)
    screen.feed(text)
    return "\n".join(screen.lines()) + "\n"


def normalize_screen(text: str, home: str = "", work: str = "") -> str:
    # The fresh session id is timestamp-derived and appears in the banner and
    # exit notice; blank out any 16-hex token plus explicit temp paths.
    text = SESSION_ID_RE.sub("<SESSION_ID>", text)
    if home:
        text = text.replace(home, "<HOME>")
    if work:
        text = text.replace(work, "<PWD>")
    return text


# Deterministic local slash scenarios; keys are sent after startup quiesces.
SCENARIOS = [
    ("help", b"/help\r"),
    ("resume-empty", b"/resume\r"),
    ("compact-empty", b"/compact\r"),
]

SETTINGS_JSON = (
    '{"provider":"magpie",'
    '"providers":{"magpie":{"base_url":"http://127.0.0.1:1/v1"}},'
    '"models":{"magpie":"fake-model"}}'
)


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        n = os.write(fd, view)
        view = view[n:]


def _read_for(fd: int, deadline: float, idle: float = None,
              need_output: bool = False) -> bytes:
    """Read until EOF, deadline, or (when idle is set) output quiescence.

    need_output: wait (up to deadline) for the first chunk before the idle
    window starts. Without it a slow process start looks like quiescence and
    keys are typed before raw mode — the line discipline echoes them at row 0.
    """
    out = bytearray()
    last = time.monotonic()
    while True:
        now = time.monotonic()
        if now >= deadline:
            raise ScenarioTimeout()
        wait = 0.05
        quiet = idle is not None and (bool(out) or not need_output)
        if quiet:
            wait = min(wait, max(0.0, idle - (now - last)))
        r, _, _ = select.select([fd], [], [], wait)
        if r:
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            out.extend(chunk)
            last = time.monotonic()
        elif quiet and time.monotonic() - last >= idle:
            break
    return bytes(out)


def _kill(pid: int) -> None:
    for sig in (signal.SIGKILL,):
        try:
            os.killpg(pid, sig)
        except OSError:
            try:
                os.kill(pid, sig)
            except OSError:
                pass
    try:
        os.waitpid(pid, 0)
    except ChildProcessError:
        pass


def _exit_code(status: int) -> int:
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    if os.WIFSIGNALED(status):
        return 128 + os.WTERMSIG(status)
    return 1


def _wait_exit(pid: int, deadline: float) -> int:
    while True:
        done, status = os.waitpid(pid, os.WNOHANG)
        if done == pid:
            return _exit_code(status)
        if time.monotonic() >= deadline:
            raise ScenarioTimeout()
        time.sleep(0.01)


def run_scenario(binary: Path, cols: int, rows: int, keys: bytes):
    timeout = SCENARIO_TIMEOUT
    with tempfile.TemporaryDirectory(prefix="tui-golden-home-") as home, \
         tempfile.TemporaryDirectory(prefix="tui-golden-work-") as work:
        os.makedirs(os.path.join(home, ".blood-code"), exist_ok=True)
        with open(os.path.join(home, ".blood-code", "settings.json"), "w", encoding="utf-8") as f:
            f.write(SETTINGS_JSON)
        env = {
            "HOME": home,
            "PWD": work,
            "TERM": "xterm-256color",
            "BLOOD_CODE_THEME": "dark",
            "COLUMNS": str(cols),
            "LINES": str(rows),
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "LANG": os.environ.get("LANG", "en_US.UTF-8"),
        }
        env.pop("NO_COLOR", None)
        pid, fd = pty.fork()
        if pid == 0:
            try:
                fcntl.ioctl(0, termios.TIOCSWINSZ,
                            struct.pack("HHHH", rows, cols, 0, 0))
                os.chdir(work)
                os.execvpe(str(binary), [str(binary)], env)
            except Exception:
                os._exit(127)
        deadline = time.monotonic() + timeout
        raw = bytearray()
        reaped = False
        status = None
        try:
            raw.extend(_read_for(fd, deadline, idle=IDLE_WAIT, need_output=True))
            try:
                _write_all(fd, keys)
            except OSError as exc:
                raise ScenarioFailed("process closed pty before input: %s" % exc)
            raw.extend(_read_for(fd, deadline, idle=IDLE_WAIT))
            try:
                _write_all(fd, b"\x04")
            except OSError as exc:
                raise ScenarioFailed("process closed pty before Ctrl+D: %s" % exc)
            # After Ctrl+D drain until child exit/EOF, bounded by scenario timeout.
            while status is None:
                if time.monotonic() >= deadline:
                    raise ScenarioTimeout()
                r, _, _ = select.select([fd], [], [], 0.05)
                if r:
                    try:
                        chunk = os.read(fd, 65536)
                    except OSError:
                        status = _wait_exit(pid, deadline)
                        reaped = True
                        break
                    if not chunk:
                        status = _wait_exit(pid, deadline)
                        reaped = True
                        break
                    raw.extend(chunk)
                else:
                    done, raw_status = os.waitpid(pid, os.WNOHANG)
                    if done == pid:
                        status = _exit_code(raw_status)
                        reaped = True
                        break
            if status != 0:
                raise ScenarioFailed("process exited with status %d" % status)
        except ScenarioTimeout:
            if not reaped:
                _kill(pid)
            raise
        except ScenarioFailed:
            if not reaped:
                _kill(pid)
            raise
        except Exception as exc:
            if not reaped:
                _kill(pid)
            raise ScenarioFailed(str(exc))
        finally:
            try:
                os.close(fd)
            except OSError:
                pass
        screen = render_screen(bytes(raw), cols, rows)
        return normalize_screen(screen, home, work)


def compare_golden(name: str, actual: str, golden_path: Path):
    if not golden_path.exists():
        print("missing golden %s; run with --update" % golden_path, file=sys.stderr)
        return 2
    expected_bytes = golden_path.read_bytes()
    actual_bytes = actual.encode("utf-8")
    expected = expected_bytes.splitlines()
    got = actual_bytes.splitlines()
    limit = max(len(expected), len(got))
    for idx in range(limit):
        e = expected[idx] if idx < len(expected) else None
        g = got[idx] if idx < len(got) else None
        if e != g:
            print("FAIL %s: first difference at line %d" % (name, idx + 1))
            print("  golden: %s" % ("<EOF>" if e is None else e.decode("utf-8", "replace")))
            print("  actual: %s" % ("<EOF>" if g is None else g.decode("utf-8", "replace")))
            return 1
    print("PASS %s" % name)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update", action="store_true", help="rewrite golden files")
    parser.add_argument("--cols", type=int, default=80, help="terminal columns (default 80)")
    parser.add_argument("--rows", type=int, default=24, help="terminal rows (default 24)")
    parser.add_argument("--bin", default=str(DEFAULT_BIN),
                        help="path to blood-code binary (default bin/blood-code)")
    args = parser.parse_args(argv)
    binary = Path(args.bin)
    if not binary.exists() or not binary.is_file():
        print("binary not found: %s; run 'make build' first" % binary, file=sys.stderr)
        return 2
    binary = binary.resolve()
    if args.cols <= 0 or args.rows <= 0:
        print("--cols and --rows must be positive", file=sys.stderr)
        return 2
    if args.update:
        GOLDEN_DIR.mkdir(parents=True, exist_ok=True)
    else:
        for name, _ in SCENARIOS:
            golden_path = GOLDEN_DIR / (name + ".txt")
            if not golden_path.exists():
                print("missing golden %s; run with --update" % golden_path, file=sys.stderr)
                return 2
    for name, keys in SCENARIOS:
        try:
            screen = run_scenario(binary, args.cols, args.rows, keys)
        except ScenarioTimeout:
            print("FAIL %s: timed out after %ss" % (name, SCENARIO_TIMEOUT))
            return 1
        except ScenarioFailed as exc:
            print("FAIL %s: %s" % (name, exc))
            return 1
        golden_path = GOLDEN_DIR / (name + ".txt")
        if args.update:
            golden_path.write_bytes(screen.encode("utf-8"))
            print("UPDATE %s" % name)
            continue
        rc = compare_golden(name, screen, golden_path)
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
