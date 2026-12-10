import pathlib
import random
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "alert-sink"))

from app import Metrics, simulate  # noqa: E402
from sink import summarize  # noqa: E402


class MetricsTests(unittest.TestCase):
    def test_histogram_is_cumulative_and_consistent(self):
        metrics = Metrics()
        for seconds in (0.04, 0.2, 0.7, 3.0):
            metrics.observe("/pedidos", 200, seconds)
        text = metrics.render()
        buckets = [int(v) for v in re.findall(r'_bucket\{le="[^"]+"\} (\d+)', text)]
        self.assertEqual(buckets, sorted(buckets), "buckets precisam ser cumulativos")
        self.assertEqual(buckets[-1], 4)
        self.assertIn("http_request_duration_seconds_count 4", text)

    def test_counter_by_route_and_status(self):
        metrics = Metrics()
        metrics.observe("/pedidos", 200, 0.1)
        metrics.observe("/pedidos", 500, 0.1)
        metrics.observe("/pedidos", 500, 0.1)
        text = metrics.render()
        self.assertIn('http_requests_total{route="/pedidos",status="500"} 2', text)
        self.assertIn('http_requests_total{route="/pedidos",status="200"} 1', text)

    def test_simulated_error_rate_follows_setting(self):
        metrics = Metrics()
        rng = random.Random(42)
        for _ in range(5000):
            simulate(metrics, error_rate=0.1, mean_latency=0.05, rng=rng)
        errors = metrics.requests[("/pedidos", "500")]
        self.assertAlmostEqual(errors / 5000, 0.1, delta=0.02)


class SinkTests(unittest.TestCase):
    def test_summarize_alertmanager_payload(self):
        payload = {
            "alerts": [
                {
                    "status": "firing",
                    "labels": {"alertname": "ServicoIndisponivel", "severity": "critical", "servico": "demo"},
                    "annotations": {"summary": "Serviço indisponível"},
                }
            ]
        }
        self.assertEqual(
            summarize(payload),
            ["[FIRING] ServicoIndisponivel severidade=critical servico=demo: Serviço indisponível"],
        )


if __name__ == "__main__":
    unittest.main()
