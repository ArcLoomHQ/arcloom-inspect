from dataclasses import asdict
import unittest
from arcloom import Profile, RunControl
from arcloom.contracts import Decision, Reply, Task
from arcloom_inspect import compare, public_view, render, summarize, totals


class Accounting(unittest.TestCase):
    def test_cancelled_is_still_billed(self):
        signal, events = RunControl(), []

        class Model:
            name = "private"

            def decide(self, context):
                signal.cancel()
                return Decision(Reply("secret"), 17, 3)

        Profile("private", Model()).build(events.append).run(Task("private", "secret"), control=signal)
        log = [asdict(e) for e in events]
        runs = summarize(log)
        self.assertEqual((runs[0]["steps"], runs[0]["tokens"], runs[0]["missing"]), (1, 20, 0))
        self.assertEqual(totals(runs, {"private": [1, 2]})["known_main_cost"], "0.000023")
        clean = summarize(public_view(log))
        self.assertNotIn("private", render(clean))
        self.assertIsNotNone(compare(clean[0], runs[0]))
        self.assertIsNone(compare(runs[0], runs[0]))

    def test_detect_missing_outcomes(self):
        events = [dict(run_id="r", timestamp="2026-01-01T00:00:00Z", sequence=i, kind=kind,
                       details={"profile": "p", "steps": 1})
                  for i, kind in enumerate(["run_started", "tool_started", "run_finished"], 1)]
        result = summarize(events)[0]
        self.assertFalse(result["complete"])
        self.assertEqual(result["missing"], 1)
        self.assertIn("unsettled_tool", result["issues"])
