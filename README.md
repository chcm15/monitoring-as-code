# monitoring-as-code

Prometheus, Alertmanager e Grafana em Docker Compose, com alertas, sonda de disponibilidade e painel versionados no repositório e testados contra falhas simuladas no CI.

Projeto de estudo pessoal, com dados sintéticos.

## Problema

Alertas costumam ser criados na interface e só são testados no dia do incidente: limiar errado, `for` longo demais, anotação quebrada, aviso duplicado que acorda o plantão à toa. Aqui alertas, roteamento, sonda e painel são arquivos revisados em pull request. Cada regra tem teste com série simulada (`promtool test rules`), e o CI ainda sobe a stack, derruba o serviço e espera o alerta certo chegar ao receptor.

## Arquitetura

```mermaid
flowchart LR
    app["app: serviço demo com /metrics e /health"]
    bb["blackbox exporter: sonda HTTP"]
    prom["Prometheus: coleta, regras de gravação e alertas"]
    am["Alertmanager: agrupamento e inibição"]
    sink["alert-sink: receptor de webhook"]
    graf["Grafana: painel provisionado"]

    prom -->|"coleta /metrics"| app
    prom -->|"/probe?target=http://app:8000/health"| bb
    bb -->|"GET /health"| app
    prom -->|"alertas"| am
    am -->|"webhook"| sink
    graf -->|"PromQL"| prom
```

- [app/app.py](app/app.py): serviço só com biblioteca padrão, que gera tráfego sintético com taxa de erro e latência configuráveis (`ERROR_RATE`, `MEAN_LATENCY_SECONDS`).
- [prometheus/rules/servico.yml](prometheus/rules/servico.yml): duas regras de gravação (taxa de erro e p95) e quatro alertas, cada um com `severity`, resumo e link para o [runbook](docs/runbook.md).
- [alertmanager/alertmanager.yml](alertmanager/alertmanager.yml): agrupa por alerta e serviço; o crítico de um serviço inibe os avisos do mesmo serviço.
- [grafana/dashboards/servico-demo.json](grafana/dashboards/servico-demo.json): painel provisionado como arquivo, somente leitura na interface.
- [alert-sink/sink.py](alert-sink/sink.py): faz o papel do canal de plantão, imprimindo cada notificação.

## Como rodar

Requisitos: Docker com Compose. Para os testes, Python 3.12.

```bash
docker compose up -d
# Grafana:      http://localhost:3000  (leitura anônima; admin com GRAFANA_ADMIN_PASSWORD do .env)
# Prometheus:   http://localhost:9090
# Alertmanager: http://localhost:9093

docker compose stop app              # simula a queda; em cerca de 1 min o alerta dispara
docker compose logs -f alert-sink    # a notificação chega aqui
docker compose start app

ERROR_RATE=0.1 docker compose up -d app   # taxa de erro alta: TaxaDeErroAlta em cerca de 6 min
docker compose down -v
```

Validações sem subir a stack:

```bash
docker run --rm --entrypoint promtool -v "$PWD/prometheus:/etc/prometheus:ro" prom/prometheus:v2.55.1 test rules /etc/prometheus/tests/servico_test.yml
python -m unittest discover -s tests -v
bash scripts/e2e.sh   # a falha simulada completa, igual ao CI
```

## Decisões

- **Sonda de fora, além das métricas de dentro.** O blackbox exporter faz o mesmo GET que um usuário faria. Um processo travado pode continuar exportando métricas antigas, mas não responde à sonda.
- **Indisponibilidade é crítica; o resto é aviso.** O plantão é acordado pelo que o usuário sente. Coleta falhando, erro e latência entram como aviso.
- **Inibição pelo serviço.** Com o serviço fora, "coleta falhando" é consequência, não causa. O rótulo `servico` vem da configuração de coleta, então a sonda e o alvo do app compartilham o mesmo valor e a regra `equal: [servico]` funciona.
- **Regras de gravação para taxa de erro e p95.** O alerta e o painel usam a mesma expressão, então o que o gráfico mostra é o que dispara o alerta.
- **`for` em todo alerta.** Um ponto ruim isolado não dispara nada. O teste prova os dois lados: em 1 min a sonda falhando ainda não alerta; em 2 min alerta.
- **Testes com séries simuladas.** `promtool test rules` roda as regras sobre séries escritas à mão: sonda caindo, alvo sem coleta, 9% e 1% de erro, latência alta. Inclui o texto exato das anotações, para template quebrado falhar no CI.
- **Painel somente leitura, gerado do repositório.** `allowUiUpdates: false` e `editable: false`: ajuste na interface que não volta para o repositório se perde no próximo deploy, e isso é intencional.
- **Versões de imagem fixas e portas só em localhost.**

## Testes e validações

O CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)):

- `promtool check config`, `promtool check rules` e `promtool test rules` com 6 cenários de falha e de normalidade.
- `amtool check-config` e `docker compose config`.
- 10 testes em Python: formato das métricas, histograma cumulativo, taxa de erro simulada, resumo do receptor, painel apontando só para métricas e regras que existem, todo alerta com severidade, resumo e seção no runbook.
- Ponta a ponta ([scripts/e2e.sh](scripts/e2e.sh)): sobe a stack, espera os alvos e o painel, derruba o app, espera `ServicoIndisponivel` ativo, `AlvoDeColetaFora` inibido e a notificação no receptor, religa e espera a sonda voltar.
- `gitleaks` em todo o histórico.

## Limitações e próximos passos

- Painel escrito como JSON. Próximo passo: gerar com Grafonnet ou o SDK de painéis, com revisão por diff legível.
- Sem armazenamento de longo prazo nem alta disponibilidade do Prometheus e do Alertmanager.
- Alertas por limiar fixo. Próximo passo: alertas por SLO com burn rate em duas janelas.
- O receptor só imprime. Num ambiente real, o webhook iria para o sistema de plantão, com silêncios gerenciados pela API do Alertmanager.

## Licença

[MIT](LICENSE)
