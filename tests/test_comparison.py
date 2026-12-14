import unittest

from arcloom_inspect.comparison import render_pair
from arcloom_inspect import public_view


def rows(key):
    kinds = ("run_started", "model_decided", "tool_completed", "run_finished")
    return [dict(sequence=n, run_id=key, kind=kind, timestamp="2026-01-01T00:00:00Z",
                 details={"message": "<script>canary</script>"}) for n, kind in enumerate(kinds, 1)]


class Pairs(unittest.TestCase):
    def test_private_sidecars_and_missing_events(self):
        left, right = rows("a"), rows("b")
        right[1]["details"].update(action="canary", cost_units=2)
        right[2]["details"].update(evidence_id="canary", result_sha256="canary")
        page = render_pair(left, right, authorize=lambda: True)
        self.assertIn("第 2 条事件", page)
        self.assertIn("决策、费用", page)
        self.assertIn("证据、结果", page)
        self.assertNotIn("canary", page)
        self.assertNotIn("<script", page)
        with self.assertRaises(ValueError):
            render_pair(left[1:], right, authorize=lambda: True)

    def test_authorization_and_sequence_types(self):
        with self.assertRaises(PermissionError):
            render_pair([], [], authorize=lambda: False)
        bad = rows("a")
        bad[0]["sequence"] = "canary"
        with self.assertRaises(ValueError):
            public_view(bad)
