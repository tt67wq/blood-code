#!/usr/bin/env python3
"""blood-code probe metrics and fixed-task runner (stdlib only).

`parse_metrics` turns session log.jsonl lines into counters; the `run`
subcommand executes one non-interactive `bin/blood-code <prompt>` turn,
locates the newly created session directory under
`~/.blood-code/sessions/v2`, and records the metrics plus wall/exit details
under `.agents/probes/<UTC timestamp>.json`.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PROMPT_PATH = ROOT / "fixtures" / "probe_prompt.txt"
DEFAULT_OUT_DIR = ROOT / ".agents" / "probes"
DEFAULT_TIMEOUT = 300.0
BINARY = ROOT / "bin" / "blood-code"


def _empty_metrics() -> dict:
    return {
        "assistant": 0,
        "tool_calls": 0,
        "tool_results": 0,
        "user": 0,
        "compactions": 0,
        "chars": 0,
        "elapsed_ms": 0,
        "turns": 0,
        "bad_lines": 0,
    }


def _numeric_ts(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    return None


def _int_turn(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return None


def parse_metrics(lines) -> dict:
    """Parse log.jsonl lines (str text or an iterable of lines) into metrics.

    Malformed/non-JSON/non-object lines are skipped and counted in bad_lines.
    Item frames are kind == "item": assistant/tool_result/user counters follow
    data.type; tool_calls sums assistant data.tool_calls arrays; chars sums
    Python str lengths of assistant data.text. Compaction frames are the real
    session format: item + type context_checkpoint (legacy kind checkpoints
    are tolerated too). elapsed_ms is last valid ts minus first valid ts when
    at least two frames exist; turns is the max numeric turn.
    """
    metrics = _empty_metrics()
    if isinstance(lines, str):
        raw_lines = lines.splitlines()
    elif isinstance(lines, (bytes, bytearray)):
        raw_lines = lines.decode("utf-8", errors="replace").splitlines()
    else:
        raw_lines = lines

    first_ts = None
    last_ts = None
    frame_count = 0
    ts_count = 0
    for raw in raw_lines:
        if isinstance(raw, (bytes, bytearray)):
            raw = raw.decode("utf-8", errors="replace")
        try:
            obj = json.loads(raw)
        except (TypeError, ValueError, json.JSONDecodeError):
            metrics["bad_lines"] += 1
            continue
        if not isinstance(obj, dict):
            metrics["bad_lines"] += 1
            continue
        frame_count += 1
        ts = _numeric_ts(obj.get("ts"))
        if ts is not None:
            if first_ts is None:
                first_ts = ts
            last_ts = ts
            ts_count += 1
        turn = _int_turn(obj.get("turn"))
        if turn is not None and turn > metrics["turns"]:
            metrics["turns"] = turn

        kind = obj.get("kind")
        typ = obj.get("type")
        data = obj.get("data")
        if not isinstance(data, dict):
            data = {}
        is_item = kind == "item" or kind is None
        if is_item:
            if typ == "assistant":
                metrics["assistant"] += 1
                text = data.get("text")
                if isinstance(text, str):
                    metrics["chars"] += len(text)
                calls = data.get("tool_calls")
                if isinstance(calls, list):
                    metrics["tool_calls"] += len(calls)
            elif typ == "tool_result":
                metrics["tool_results"] += 1
            elif typ == "user":
                metrics["user"] += 1
            elif typ == "context_checkpoint":
                metrics["compactions"] += 1
        elif typ == "context_checkpoint" or kind in ("context_checkpoint", "compaction"):
            metrics["compactions"] += 1

    if frame_count >= 2 and ts_count >= 2 and first_ts is not None and last_ts is not None:
        metrics["elapsed_ms"] = last_ts - first_ts
    return metrics


def sessions_root() -> Path:
    """Session store root (HOME-respecting)."""
    return Path(os.path.expanduser("~/.blood-code/sessions/v2"))


def _session_dir_names(root: Path) -> set:
    try:
        return {entry.name for entry in root.iterdir() if entry.is_dir()}
    except OSError:
        return set()


def _new_session_dir(root: Path, before: set):
    try:
        candidates = [
            entry
            for entry in root.iterdir()
            if entry.is_dir() and entry.name not in before and (entry / "log.jsonl").exists()
        ]
    except OSError:
        return None
    if not candidates:
        return None

    def rank(path: Path):
        try:
            return (path.stat().st_mtime_ns, path.name)
        except OSError:
            return (0, path.name)

    return max(candidates, key=rank)


def run_probe(
    prompt: str,
    model: str = "",
    effort: str = "",
    timeout: float = DEFAULT_TIMEOUT,
    out_dir=DEFAULT_OUT_DIR,
    binary=BINARY,
    sessions_dir=None,
) -> int:
    """Run one probe turn and persist its metrics; returns a CLI exit code."""
    root = Path(sessions_dir) if sessions_dir is not None else sessions_root()
    before = _session_dir_names(root)
    cmd = [str(binary), prompt]
    if model:
        cmd.extend(["--model", model])
    if effort:
        cmd.extend(["--effort", effort])

    start = time.monotonic()
    timed_out = False
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except OSError as exc:
        print(f"probe: failed to start {binary}: {exc}", file=sys.stderr)
        return 2
    try:
        proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        proc.communicate()
    wall_ms = int(round((time.monotonic() - start) * 1000))
    exit_code = proc.returncode

    session_dir = _new_session_dir(root, before)
    if session_dir is None:
        print("probe: no new session directory found", file=sys.stderr)
        return 2
    log_path = session_dir / "log.jsonl"
    try:
        log_text = log_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"probe: cannot read {log_path}: {exc}", file=sys.stderr)
        return 2
    metrics = parse_metrics(log_text)

    payload = {
        "metrics": metrics,
        "prompt": prompt,
        "exit_code": exit_code,
        "wall_ms": wall_ms,
        "session_id": session_dir.name,
        "timeout": timed_out,
    }
    out_dir = Path(out_dir)
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        target = out_dir / f"{stamp}.json"
        if target.exists():
            seq = 1
            while (out_dir / f"{stamp}-{seq}.json").exists():
                seq += 1
            target = out_dir / f"{stamp}-{seq}.json"
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"probe: cannot write output under {out_dir}: {exc}", file=sys.stderr)
        return 2

    print(
        f"probe: session={session_dir.name} turns={metrics['turns']} tool_calls={metrics['tool_calls']} "
        f"tool_results={metrics['tool_results']} elapsed_ms={metrics['elapsed_ms']} compactions={metrics['compactions']} "
        f"chars={metrics['chars']} wall_ms={wall_ms} exit_code={exit_code} "
        f"timeout={str(timed_out).lower()} out={target}"
    )
    return 0


def _cmd_parse(log_path: str) -> int:
    try:
        text = Path(log_path).read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"probe: cannot read {log_path}: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(parse_metrics(text), ensure_ascii=False, indent=2))
    return 0


def _cmd_run(args) -> int:
    if args.prompt is None:
        try:
            prompt = DEFAULT_PROMPT_PATH.read_text(encoding="utf-8").strip()
        except OSError as exc:
            print(f"probe: cannot read prompt {DEFAULT_PROMPT_PATH}: {exc}", file=sys.stderr)
            return 2
        if not prompt:
            print(f"probe: empty prompt file {DEFAULT_PROMPT_PATH}", file=sys.stderr)
            return 2
    else:
        prompt = args.prompt
    out_dir = args.out if args.out is not None else DEFAULT_OUT_DIR
    return run_probe(
        prompt,
        model=args.model or "",
        effort=args.effort or "",
        timeout=args.timeout,
        out_dir=out_dir,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="probe.py", description="blood-code probe metrics and runner")
    sub = parser.add_subparsers(dest="command", required=True)
    p_parse = sub.add_parser("parse", help="parse a session log.jsonl and print metrics JSON")
    p_parse.add_argument("log", help="path to log.jsonl")
    p_run = sub.add_parser("run", help="run one fixed task with bin/blood-code and record metrics")
    p_run.add_argument("--prompt", default=None, help="prompt text (default: fixtures/probe_prompt.txt)")
    p_run.add_argument("--model", default="", help="optional --model value")
    p_run.add_argument("--effort", default="", help="optional --effort level")
    p_run.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="child timeout in seconds (default 300)")
    p_run.add_argument("--out", default=None, help="output directory (default .agents/probes/)")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "parse":
        return _cmd_parse(args.log)
    return _cmd_run(args)


if __name__ == "__main__":
    sys.exit(main())
