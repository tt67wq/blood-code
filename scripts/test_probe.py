#!/usr/bin/env python3
"""Unit tests for scripts/probe.py (stdlib unittest only)."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "fixtures" / "probe_sample.jsonl"
sys.path.insert(0, str(Path(__file__).resolve().parent))

import probe

EXPECTED_SAMPLE = {
    "assistant": 3,
    "tool_calls": 2,
    "tool_results": 1,
    "user": 2,
    "compactions": 1,
    "chars": 16,
    "elapsed_ms": 800,
    "turns": 2,
    "bad_lines": 0,
}


class ParseMetricsTests(unittest.TestCase):
    def test_sample_fixture_metrics(self):
        metrics = probe.parse_metrics(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(metrics, EXPECTED_SAMPLE)
        # 中文/emoji 按 Python str 字符数计，不是字节数：8 + 5 + 3 = 16
        self.assertEqual(metrics["chars"], len("好的，先看目录。") + len("调用工具中") + len("完成🙂"))

    def test_accepts_line_list(self):
        lines = FIXTURE.read_text(encoding="utf-8").splitlines()
        self.assertEqual(probe.parse_metrics(lines), EXPECTED_SAMPLE)

    def test_bad_lines_are_skipped_and_counted(self):
        lines = [
            json.dumps({"v": 1, "seq": 1, "ts": 10, "kind": "item", "turn": 1, "type": "user", "data": {"text": "hi"}}),
            "not json",
            "",
            "[1, 2, 3]",
            json.dumps({"v": 1, "seq": 2, "ts": 25, "kind": "item", "turn": 1, "type": "assistant", "data": {"text": "中文🙂abc"}}),
        ]
        metrics = probe.parse_metrics(lines)
        self.assertEqual(metrics["bad_lines"], 3)
        self.assertEqual(metrics["user"], 1)
        self.assertEqual(metrics["assistant"], 1)
        self.assertEqual(metrics["chars"], len("中文🙂abc"))
        self.assertEqual(metrics["chars"], 6)
        self.assertEqual(metrics["elapsed_ms"], 15)
        self.assertEqual(metrics["turns"], 1)

    def test_empty_log_is_all_zero(self):
        zero = {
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
        self.assertEqual(probe.parse_metrics(""), zero)
        self.assertEqual(probe.parse_metrics([]), zero)

    def test_elapsed_is_zero_for_one_frame_and_turns_is_max(self):
        line = json.dumps({"v": 1, "seq": 1, "ts": 123, "kind": "item", "turn": 4, "type": "assistant", "data": {"text": "x"}})
        metrics = probe.parse_metrics([line])
        self.assertEqual(metrics["elapsed_ms"], 0)
        self.assertEqual(metrics["turns"], 4)
        self.assertEqual(metrics["assistant"], 1)

    def test_tool_calls_sums_all_assistant_arrays(self):
        lines = [
            json.dumps({"ts": 1, "kind": "item", "type": "assistant", "turn": 1, "data": {"text": "a", "tool_calls": [{"id": "1"}, {"id": "2"}]}}),
            json.dumps({"ts": 2, "kind": "item", "type": "assistant", "turn": 1, "data": {"text": "b", "tool_calls": [{"id": "3"}]}}),
            json.dumps({"ts": 3, "kind": "item", "type": "assistant", "turn": 1, "data": {"text": "c"}}),
            json.dumps({"ts": 4, "kind": "item", "type": "tool_result", "turn": 1, "data": {"content": "r"}}),
            json.dumps({"ts": 5, "kind": "item", "type": "title", "turn": 0, "data": {"text": "t"}}),
        ]
        metrics = probe.parse_metrics(lines)
        self.assertEqual(metrics["assistant"], 3)
        self.assertEqual(metrics["tool_calls"], 3)
        self.assertEqual(metrics["tool_results"], 1)
        self.assertEqual(metrics["compactions"], 0)
        self.assertEqual(metrics["chars"], 3)

    def test_parse_cli_prints_json_metrics(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "probe.py"), "parse", str(FIXTURE)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), EXPECTED_SAMPLE)


if __name__ == "__main__":
    unittest.main()
