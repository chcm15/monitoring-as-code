# Runbook dos alertas

Cada alerta em `prometheus/rules/servico.yml` aponta para uma seção daqui.

## ServicoIndisponivel

A sonda do blackbox exporter não recebe 200 em `/health` há mais de 1 minuto. É crítico porque é o que o usuário vê.

1. Veja se o container está de pé: `docker compose ps app`.
2. Veja os logs: `docker compose logs --tail 50 app`.
3. Se o processo está de pé e a sonda falha, teste de dentro da rede: `docker compose exec blackbox wget -qO- http://app:8000/health`.

Enquanto este alerta está ativo, os avisos do mesmo serviço ficam silenciados pela regra de inibição do Alertmanager.

## AlvoDeColetaFora

O Prometheus não consegue ler `/metrics`. Sem métricas, os outros alertas do app ficam cegos.

1. Abra `http://localhost:9090/targets` e leia o erro do alvo `app`.
2. Se só a coleta falha e a sonda passa, o problema está no endpoint de métricas, não no serviço.

## TaxaDeErroAlta

Mais de 5% das requisições terminam em 5xx há 5 minutos.

1. No painel "Serviço demo", veja em "Requisições por status" quando o 5xx subiu.
2. Compare com o último deploy ou mudança de configuração.

## LatenciaAlta

O p95 passou de 500 ms há 5 minutos.

1. Veja se a latência subiu junto com o volume de requisições.
2. Veja se houve aumento de erro: timeouts costumam aparecer nos dois.
