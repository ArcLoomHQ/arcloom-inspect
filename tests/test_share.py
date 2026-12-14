import json
from unittest import TestCase
from arcloom.contracts import Task, State, Feedback
from arcloom_inspect import export_review


class ShareTests(TestCase):
    def test_no_secret_from_state_extension_or_error(self):
        state = State(Task("sensitive","sensitive"), (Feedback("sensitive"),))
        rows = [dict(kind=kind, sequence=seq, run_id="sensitive", timestamp="2026-01-01T00:00:00Z",
                     details=dict(task="sensitive", profile="sensitive",code="sensitive",
                                  extra={"content":"sensitive"},fields=["sensitive"]))
                for seq,kind in enumerate(["run_started","sensitive","component_error","run_finished"],1)]
        with self.assertRaises(PermissionError):
            export_review(rows,state,authorize=lambda:False)
        bundle = export_review(rows,state,authorize=lambda:True)
        self.assertNotIn("sensitive",json.dumps(bundle))
        self.assertEqual(bundle["state"], {"history_entries":1})
