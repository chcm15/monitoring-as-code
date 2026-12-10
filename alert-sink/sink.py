"""Recebe os webhooks do Alertmanager e imprime um resumo por alerta.

Faz o papel do canal de notificação (chat, plantão) sem depender de serviço externo.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def summarize(payload: dict) -> list[str]:
    lines = []
    for alert in payload.get("alerts", []):
        labels = alert.get("labels", {})
        lines.append(
            f"[{alert.get('status', '?').upper()}] {labels.get('alertname', '?')} "
            f"severidade={labels.get('severity', '?')} servico={labels.get('servico', '?')}: "
            f"{alert.get('annotations', {}).get('summary', '')}"
        )
    return lines


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        size = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(size) or b"{}")
        for line in summarize(payload):
            print(line, flush=True)
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 9095), Handler).serve_forever()  # noqa: S104 (dentro do container)
