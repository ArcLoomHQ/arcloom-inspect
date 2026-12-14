import unittest

from arcloom_inspect import public_view, render, summarize


def rows(kinds):
    return [dict(kind=k, sequence=n, timestamp="2026-12-14T00:00:00Z", run_id="sensitive",
                 details={"profile":"sensitive","step":1,"message":"sensitive","fields":["sensitive"]})
            for n,k in enumerate(kinds,1)]


class Integrity(unittest.TestCase):
    def test_assert_outcomes_even_if_sequence_is_continuous(self):
        data = rows(["run_started","child_started","model_dispatched","run_finished"])
        run = summarize(data)[0]
        self.assertIn("unsettled_child", run["issues"])
        self.assertIn("unsettled_model", run["issues"])
        self.assertFalse(run["complete"])

    def test_unknown_fields_and_untrusted_labels(self):
        data = rows(["run_started","sensitive","tool_started","tool_completed","run_finished"])
        for event in data:
            event["details"].update(model="sensitive",tool="sensitive",code="sensitive",status="sensitive")
        shared = summarize(public_view(data))
        self.assertNotIn("sensitive",render(shared))
        self.assertEqual(shared[0]["tools"],1)
