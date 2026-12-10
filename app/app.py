"""Serviço de demonstração que expõe métricas no formato texto do Prometheus.

Só biblioteca padrão. Uma thread gera tráfego sintético com taxa de erro e
latência configuráveis, para os painéis e alertas terem o que mostrar.
"""

import os
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5)


class Metrics:
    def __init__(self):
        self._lock = threading.Lock()
        self.requests = {}  # (rota, status) -> contador
        self.bucket_counts = [0] * len(BUCKETS)
        self.duration_sum = 0.0
        self.duration_count = 0

    def observe(self, route: str, status: int, seconds: float) -> None:
        with self._lock:
            key = (route, str(status))
            self.requests[key] = self.requests.get(key, 0) + 1
            for i, bound in enumerate(BUCKETS):
                if seconds <= bound:
                    self.bucket_counts[i] += 1
            self.duration_sum += seconds
            self.duration_count += 1

    def render(self) -> str:
        with self._lock:
            lines = [
                "# HELP http_requests_total Requisições atendidas, por rota e status.",
                "# TYPE http_requests_total counter",
            ]
            for (route, status), value in sorted(self.requests.items()):
                lines.append(f'http_requests_total{{route="{route}",status="{status}"}} {value}')
            lines += [
                "# HELP http_request_duration_seconds Duração das requisições.",
                "# TYPE http_request_duration_seconds histogram",
            ]
            for bound, value in zip(BUCKETS, self.bucket_counts):
                lines.append(f'http_request_duration_seconds_bucket{{le="{bound}"}} {value}')
            lines.append(f'http_request_duration_seconds_bucket{{le="+Inf"}} {self.duration_count}')
            lines.append(f"http_request_duration_seconds_sum {self.duration_sum}")
            lines.append(f"http_request_duration_seconds_count {self.duration_count}")
            return "\n".join(lines) + "\n"


def simulate(metrics: Metrics, error_rate: float, mean_latency: float, rng: random.Random) -> None:
    """Uma requisição sintética: status 500 com a probabilidade pedida."""
    status = 500 if rng.random() < error_rate else 200
    latency = rng.expovariate(1 / mean_latency)
    metrics.observe("/pedidos", status, latency)


METRICS = Metrics()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/metrics":
            body, ctype = METRICS.render().encode(), "text/plain; version=0.0.4"
        elif self.path == "/health":
            body, ctype = b'{"status":"ok"}', "application/json"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def traffic_loop(error_rate: float, mean_latency: float) -> None:
    rng = random.Random()
    while True:
        simulate(METRICS, error_rate, mean_latency, rng)
        time.sleep(0.1)


if __name__ == "__main__":
    error_rate = float(os.environ.get("ERROR_RATE", "0.01"))
    mean_latency = float(os.environ.get("MEAN_LATENCY_SECONDS", "0.08"))
    threading.Thread(target=traffic_loop, args=(error_rate, mean_latency), daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()  # noqa: S104 (dentro do container)
