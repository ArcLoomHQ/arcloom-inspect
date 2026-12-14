from unittest import TestCase
from arcloom_inspect import monitor, summarize, totals


class Metrics(TestCase):
    def test_cached_price_and_missing_breakdown(self):
        row = dict(kind="model_decided", run_id="x", sequence=1, timestamp="2026-01-01",
                   details=dict(model="chat",input_tokens=100,output_tokens=10,cached_input_tokens=64))
        price = {"chat": (2,4,1)}
        self.assertEqual(totals(summarize([row]), price)["known_main_cost"], "0.000176")
        del row["details"]["cached_input_tokens"]
        self.assertEqual(totals(summarize([row]), price)["unpriced_requests"], 1)

    def test_missing_latency_and_threshold(self):
        self.assertIsNone(monitor([])["p95_ms"])
        args = [{"status":"failed","elapsed":31},{"status":"completed","elapsed":1}]
        self.assertEqual(monitor(args,max_ms=30,max_failure_rate=.3)["alerts"],["p95_ms","failure_rate"])
