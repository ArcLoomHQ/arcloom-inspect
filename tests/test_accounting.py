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

    def test_context_totals_are_counted_once_and_redacted(self):
        for kind in ("context_built", "context_rejected"):
            with self.subTest(kind=kind):
                events = [dict(run_id="r", sequence=i, timestamp="2026-01-01T00:00:00Z",
                               kind=name, details={}) for i, name in enumerate(
                                   ("run_started", kind, "run_finished"), 1)]
                events[1]["details"]["budget"] = {
                    "summary_model": {"input_tokens": 4, "output_tokens": 3, "missing_usage": 0},
                    "auxiliary_usage": {"input_tokens": 50, "output_tokens": 8,
                                        "missing_usage": 2, "source": "private"},
                }
                for log in (events, public_view(events)):
                    row, = summarize(log)
                    self.assertEqual((row["auxiliary"], row["missing"]), (58, 2))
                self.assertNotIn("private", repr(public_view(events)))
                del events[1]["details"]["budget"]["auxiliary_usage"]
                self.assertEqual(summarize(public_view(events))[0]["auxiliary"], 7)

    def test_detect_missing_outcomes(self):
        events = [dict(run_id="r", timestamp="2026-01-01T00:00:00Z", sequence=i, kind=kind,
                       details={"profile": "p", "steps": 1})
                  for i, kind in enumerate(["run_started", "tool_started", "run_finished"], 1)]
        result = summarize(events)[0]
        self.assertFalse(result["complete"])
        self.assertEqual(result["missing"], 1)
        self.assertIn("unsettled_tool", result["issues"])
