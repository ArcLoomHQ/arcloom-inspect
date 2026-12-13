import json
from pathlib import Path
import tempfile
import unittest

from arcloom_inspect import read_events, render, summarize


def event(run_id, number, kind, **details):
    return dict(run_id=run_id, sequence=number, timestamp="2026-01-01T12:00:00+00:00", kind=kind, details=details)


class ReportTests(unittest.TestCase):
    def test_relationship_order_cost_and_html_escaping(self):
        rows = [
            event("a", 1, "run_started", profile="</script><script>bad()"),
            event("b", 1, "run_started", parent_run_id="a"),
            event("b", 2, "model_decided", input_tokens=5, output_tokens=3),
            event("c", 1, "run_started"),
            event("a", 3, "run_finished", status="completed"),
            event("a", 2, "model_failed", code="request_timeout"),
        ]
        runs = summarize(rows, "a")
        self.assertEqual({run["id"] for run in runs}, {"a", "b"})
        self.assertEqual(sum(run["tokens"] for run in runs), 8)
        self.assertEqual(sum(run["missing"] for run in runs), 1)
        self.assertEqual(sum(run["complete"] for run in runs), 1)
        self.assertNotIn("</script><script>bad()", render(runs))

    def test_invalid_lines_and_missing_runs(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.jsonl"
            path.write_text("bad", encoding="utf8")
            with self.assertRaisesRegex(ValueError, "line 1"):
                read_events(folder)
            path.write_text(json.dumps(event("a", 1, "tool_started")), encoding="utf8")
            with self.assertRaises(ValueError):
                summarize(read_events(path), "b")
