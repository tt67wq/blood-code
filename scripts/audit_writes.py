#!/usr/bin/env python3
"""Audit direct terminal writes in product Blood code (stdlib only).

Locks the P1 vt.blood consolidation: every direct `Stdio.write_*` /
`Stdio.eprintln` call site in `blood-code/**/*.blood` (excluding
`*_tests.blood` and `spike_*` dirs) must match an allowlist entry at
file+function granularity (optionally narrowed by primitive).

Exit codes: 0 = all sites allowlisted, 1 = unlisted sites, 2 = path/config error.

Comments (`//`, `///`) and string literals do not count as call sites.
Blood refuses `/* */` block comments, so no block-comment handling exists;
a hit on such a line still counts (covered by tests).
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

# Write-side Stdio methods (blood show --sig std.sys.Stdio + host.blood);
# read_in / read_in_max / read_all_bytes / is_tty / stdin_stat are not writes.
WRITE_PRIMITIVES = (
    "write_out_or_broken_pipe",
    "write_out_no_sigpipe",
    "write_out_progress",
    "write_err_bytes_no_sigpipe",
    "write_err_bytes",
    "write_out",
    "write_err",
    "eprintln",
)

_CALL_RE = re.compile(
    r"Stdio\.(" + "|".join(sorted(WRITE_PRIMITIVES, key=len, reverse=True)) + r")\s*\("
)
_FN_RE = re.compile(r"\b(?:pub\s+|priv\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\s*\(")
_CLAUSE_RE = re.compile(r"\b(?:needs|fails)\s*\{")


class Site(NamedTuple):
    file: str
    line: int
    function: str
    primitive: str


def strip_code(line, in_triple):
    """Remove // comments and string-literal contents; return (code, in_triple).

    Tracks triple-quoted (`\"\"\"`) strings across lines. Handles raw strings
    (r\"...\") and backslash escapes in ordinary strings.
    """
    out = []
    i = 0
    n = len(line)
    while i < n:
        if in_triple:
            end = line.find('"""', i)
            if end < 0:
                return "".join(out), True
            i = end + 3
            in_triple = False
            continue
        c = line[i]
        if c == "/" and line.startswith("//", i):
            break
        if line.startswith('"""', i):
            in_triple = True
            i += 3
            continue
        if c == '"' or (c == "r" and i + 1 < n and line[i + 1] == '"'
                        and (i == 0 or not (line[i - 1].isalnum() or line[i - 1] == "_"))):
            raw = c == "r"
            i += 2 if raw else 1
            while i < n:
                if line[i] == "\\" and not raw:
                    i += 2
                    continue
                if line[i] == '"':
                    i += 1
                    break
                i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out), in_triple


def scan_file(rel, text):
    """Yield Site hits for one file; enclosing fn via brace-depth tracking.

    A `fn` declaration may span lines (the `needs {...}` / `fails {...}`
    clauses sit between the signature and the body `{`); its scope starts
    at the body brace, and clause braces are excluded from fn scope.
    """
    sites = []
    depth = 0
    active = None   # (fn name, body depth); None outside any fn
    pending = None  # fn name seen, body `{` not reached yet
    clause_depth = None  # depth inside a needs/fails clause, else None
    in_triple = False
    for lineno, raw in enumerate(text.splitlines(), 1):
        code, in_triple = strip_code(raw, in_triple)
        fn = _FN_RE.search(code)
        if fn:
            pending = fn.group(1)
        # Drop needs/fails clause text (incl. braces) before balancing depth.
        kept = []
        i = 0
        while i < len(code):
            if clause_depth is None:
                m = _CLAUSE_RE.match(code, i)
                if m and (i == 0 or not (code[i - 1].isalnum() or code[i - 1] == "_")):
                    clause_depth = 1
                    i = m.end()
                    continue
                kept.append(code[i])
                i += 1
                continue
            if code[i] == "{":
                clause_depth += 1
            elif code[i] == "}":
                clause_depth -= 1
                if clause_depth == 0:
                    clause_depth = None
            i += 1
        code = "".join(kept)
        for m in _CALL_RE.finditer(code):
            sites.append(Site(rel, lineno,
                              active[0] if active else "<top-level>",
                              m.group(1)))
        for ch in code:
            if ch == "{":
                depth += 1
                if pending is not None:
                    active = (pending, depth)
                    pending = None
            elif ch == "}":
                depth -= 1
                if active and depth < active[1]:
                    active = None
    return sites


def collect_files(root):
    """Return (product .blood files, skipped count) under root/blood-code."""
    base = root / "blood-code"
    files, skipped = [], 0
    for p in sorted(base.rglob("*.blood")):
        if not p.is_file():  # e.g. the .blood/ store dir also matches *.blood
            continue
        rel = p.relative_to(root)
        if p.name.endswith("_tests.blood") or any(
                part.startswith("spike_") for part in rel.parts[:-1]):
            skipped += 1
            continue
        files.append(p)
    return files, skipped


def scan_repo(root):
    """Scan root/blood-code for direct-write sites (tests/spikes skipped)."""
    root = Path(root)
    files, _ = collect_files(root)
    sites = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        sites.extend(scan_file(rel, p.read_text(encoding="utf-8")))
    return sites


def load_allowlist(path):
    """Load and validate the allowlist; raise ValueError on any config error."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("allowlist must be a JSON array")
    for i, entry in enumerate(data):
        if not isinstance(entry, dict):
            raise ValueError(f"allowlist entry {i} must be an object")
        for key in ("file", "function", "reason"):
            if not isinstance(entry.get(key), str) or not entry[key]:
                raise ValueError(f"allowlist entry {i} needs a non-empty {key!r}")
        if "primitive" in entry and not isinstance(entry["primitive"], str):
            raise ValueError(f"allowlist entry {i} 'primitive' must be a string")
    return data


def is_allowed(site, allowlist):
    for entry in allowlist:
        if entry["file"] != site.file:
            continue
        if entry["function"] not in ("*", site.function):
            continue
        if "primitive" in entry and entry["primitive"] != site.primitive:
            continue
        return True
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=str(Path(__file__).resolve().parent.parent),
                        help="repo root (default: script's parent's parent)")
    parser.add_argument("--allowlist", default=None,
                        help="allowlist JSON (default: <root>/scripts/audit_writes_allowlist.json)")
    args = parser.parse_args(argv)
    root = Path(args.root)
    allowlist_path = Path(args.allowlist) if args.allowlist else \
        root / "scripts" / "audit_writes_allowlist.json"
    if not (root / "blood-code").is_dir():
        print(f"audit_writes: no blood-code/ directory under {root}", file=sys.stderr)
        return 2
    try:
        allowlist = load_allowlist(allowlist_path)
    except (OSError, ValueError) as exc:
        print(f"audit_writes: bad allowlist {allowlist_path}: {exc}", file=sys.stderr)
        return 2
    files, skipped = collect_files(root)
    print(f"audit_writes: skipped {skipped} test/spike files, scanned {len(files)} files")
    sites = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        sites.extend(scan_file(rel, p.read_text(encoding="utf-8")))
    unlisted = [s for s in sites if not is_allowed(s, allowlist)]
    for s in unlisted:
        print(f"UNLISTED {s.file}:{s.line} {s.function} {s.primitive}")
    print(f"audit_writes: {len(sites)} sites, "
          f"{len(sites) - len(unlisted)} allowlisted, {len(unlisted)} unlisted")
    return 1 if unlisted else 0


if __name__ == "__main__":
    sys.exit(main())
