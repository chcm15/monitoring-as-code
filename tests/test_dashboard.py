"""Confere o painel como código contra as regras e a fonte de dados provisionada."""

import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DASHBOARD = json.loads((ROOT / "grafana/dashboards/servico-demo.json").read_text(encoding="utf-8"))
DATASOURCE = (ROOT / "grafana/provisioning/datasources/prometheus.yml").read_text(encoding="utf-8")
RULES = (ROOT / "prometheus/rules/servico.yml").read_text(encoding="utf-8")

RECORDED = set(re.findall(r"record:\s*(\S+)", RULES))
EXPORTED = {"http_requests_total", "http_request_duration_seconds_bucket", "probe_success", "up", "ALERTS"}


class DashboardTests(unittest.TestCase):
    def test_has_stable_uid_and_is_read_only(self):
        self.assertEqual(DASHBOARD["uid"], "servico-demo")
        self.assertIs(DASHBOARD["editable"], False)

    def test_every_target_uses_provisioned_datasource(self):
        uid = re.search(r"uid:\s*(\S+)", DATASOURCE).group(1)
        for panel in DASHBOARD["panels"]:
            for target in panel["targets"]:
                self.assertEqual(target["datasource"]["uid"], uid, panel["title"])

    def test_every_expression_uses_known_metrics(self):
        for panel in DASHBOARD["panels"]:
            for target in panel["targets"]:
                expr = target["expr"]
                recorded = set(re.findall(r"\b[a-z_]+:[a-z0-9_:]+", expr))
                self.assertLessEqual(recorded, RECORDED, f"regra de gravação inexistente em {panel['title']}")
                names = set(re.findall(r"[A-Za-z_:][A-Za-z0-9_:]*", expr))
                self.assertTrue(names & (EXPORTED | RECORDED), f"nenhuma métrica conhecida em {panel['title']}")

    def test_panel_ids_unique_and_grid_inside_24_columns(self):
        ids = [p["id"] for p in DASHBOARD["panels"]]
        self.assertEqual(len(ids), len(set(ids)))
        for panel in DASHBOARD["panels"]:
            grid = panel["gridPos"]
            self.assertLessEqual(grid["x"] + grid["w"], 24, panel["title"])


class RuleTests(unittest.TestCase):
    def test_every_alert_has_severity_summary_and_runbook(self):
        blocks = RULES.split("- alert: ")[1:]
        self.assertGreaterEqual(len(blocks), 4)
        for block in blocks:
            name = block.splitlines()[0]
            self.assertRegex(block, r"severity: (critical|warning)", name)
            self.assertIn("summary:", block, name)
            self.assertIn(f"runbook: docs/runbook.md#{name.lower()}", block, name)

    def test_every_alert_has_runbook_section(self):
        runbook = (ROOT / "docs/runbook.md").read_text(encoding="utf-8")
        for name in re.findall(r"- alert: (\S+)", RULES):
            self.assertIn(f"## {name}", runbook)


if __name__ == "__main__":
    unittest.main()
