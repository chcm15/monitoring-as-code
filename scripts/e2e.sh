#!/usr/bin/env bash
# Falha simulada de ponta a ponta: sobe a stack, derruba o app e espera
# o alerta crítico chegar ao receptor, com o aviso derivado inibido.
set -euo pipefail

prom=http://127.0.0.1:9090
am=http://127.0.0.1:9093
grafana=http://127.0.0.1:3000

wait_for() {
  local description="$1" timeout="$2"
  shift 2
  for _ in $(seq "$timeout"); do
    if "$@" >/dev/null 2>&1; then
      echo "ok: $description"
      return 0
    fi
    sleep 1
  done
  echo "tempo esgotado: $description" >&2
  return 1
}

targets_up() {
  curl -sf "$prom/api/v1/targets" |
    jq -e '[.data.activeTargets[] | select(.health == "up")] | length == 3'
}

probe_ok() {
  curl -sf "$prom/api/v1/query?query=probe_success" | jq -e '.data.result[0].value[1] == "1"'
}

alert_state() {
  # $1 = nome do alerta, $2 = estado esperado (active ou suppressed)
  curl -sf "$am/api/v2/alerts?filter=alertname%3D%22$1%22" |
    jq -e --arg state "$2" 'length > 0 and all(.[]; .status.state == $state)'
}

sink_received() {
  docker compose logs alert-sink | grep -q "\[FIRING\] ServicoIndisponivel severidade=critical servico=demo"
}

docker compose up -d
wait_for "3 alvos coletados" 120 targets_up
wait_for "sonda com sucesso" 60 probe_ok
wait_for "painel provisionado no Grafana" 60 curl -sf "$grafana/api/dashboards/uid/servico-demo"

echo "derrubando o app para simular a falha"
docker compose stop app

wait_for "ServicoIndisponivel ativo no Alertmanager" 180 alert_state ServicoIndisponivel active
wait_for "AlvoDeColetaFora inibido pelo alerta crítico" 120 alert_state AlvoDeColetaFora suppressed
wait_for "notificação no receptor" 60 sink_received

echo "religando o app"
docker compose start app
wait_for "sonda recuperada" 90 probe_ok

docker compose logs alert-sink
