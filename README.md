# SLO Control Plane

[![Reliability policy CI](https://github.com/mohammadafraz012/slo-control-plane/actions/workflows/ci.yml/badge.svg)](https://github.com/mohammadafraz012/slo-control-plane/actions/workflows/ci.yml)

An availability SLO-as-code reference implementation for service owners and
platform teams. Define an objective once, generate consistent Prometheus rules
and review changes through Git. The result includes an error-budget dashboard,
multi-window burn alerts, and a reproducible local failure simulation.

## What this repository demonstrates

| Engineering concern | Implementation |
|---|---|
| Consistency | Declarative service policies and deterministic rule generation |
| Alert quality | Multi-window burn-rate alerts with a configurable traffic floor |
| Reliability measurement | Request-weighted SLIs, 30-day budgets and missing-telemetry checks |
| Delivery | CI validation, synthetic PromQL tests and a generated Kubernetes manifest |
| Operations | Dashboard, incident runbook and documented scaling trade-offs |

## Why

CPU and pod-health alerts are useful, but they do not tell an on-call engineer
how quickly a service is consuming its reliability budget. This project
implements request-weighted availability objectives rather than equating
infrastructure health with user-visible success.

## Architecture

```mermaid
flowchart LR
    A[Service policy JSON] --> B[Python policy compiler]
    B --> C[Prometheus recording and alert rules]
    B --> D[PrometheusRule for GitOps]
    E[Instrumented demo or workload] --> F[Prometheus]
    C --> F
    F --> G[Grafana reliability dashboard]
    F --> H[Page and ticket signals]
    D --> I[Prometheus Operator]
```

The compiler runs in CI or offline, not inside the production request path.
Rules share a 30-second evaluation group so dependent recording rules run in
order. Services are aggregated by a bounded label.

## SLI and SLO contract

- Metric: monotonic counter `http_requests_total{service,status}`. Each completed
  request increments exactly one status series. Do not mix duplicate scrapes
  or multiple observability pipelines for the same requests.
- Eligible requests: HTTP status 100–599. Bad requests: HTTP 5xx. Whether 4xx,
  timeouts, cancellations or client-side failures should count as bad is a
  service-specific contract; this reference deliberately counts only 5xx.
- Objective window: rolling 30 days. Checkout targets 99.9%, catalog 99.5%.
- Error ratio = sum of bad request increases / sum of eligible request increases.
  Apply increase before aggregation to tolerate individual counter resets.
- Error budget = 1 − objective; remaining budget = 1 − observed error ratio /
  error budget. A negative number means the budget is exhausted.
- Burn rate = observed error ratio / error budget. A 99.9% objective with a
  2% error ratio has a 20x burn rate.
- Zero traffic yields NaN; absent metrics generate a separate telemetry alert.
  Missing 5xx series is treated as zero only if eligible request data exists.

### Burn policy

| Severity | Long / short window | Burn rate | Persistence |
|---|---|---:|---|
| Page | 1h / 5m | 14.4x | 2m |
| Page | 6h / 30m | 6x | 2m |
| Ticket | 3d / 6h | 1x | 15m |
| Ticket | missing telemetry for 10m | n/a | 5m |

Both windows in a pair must breach. Either page pair activates the same
page alert. A configurable 5-minute request-volume floor reduces
low-volume noise, but trades off sensitivity for sparse workloads. Do not use
this guard for critical low-volume endpoints without additional synthetic checks.

## Try it locally

Prerequisites: Docker Compose v2 and Python 3.11+. No cloud account required.

```bash
git clone https://github.com/mohammadafraz012/slo-control-plane.git
cd slo-control-plane
python3 -m slo.compiler --check
python3 -m unittest discover -s tests -v

# Choose a local password (not used in production); avoid committing .env.
python3 -c 'import secrets; print("GRAFANA_ADMIN_PASSWORD=" + secrets.token_urlsafe(24))' > .env
chmod 600 .env
docker compose up -d
```

Open Grafana at http://localhost:3000 (user: admin, password in local .env).
Open Prometheus at http://localhost:9090/alerts.

Generate baseline traffic and then a 10% error rate:

```bash
python3 demo/load.py --service checkout --error-rate 0 --seconds 300
python3 demo/load.py --service checkout --error-rate 0.1 --seconds 900
```

Open the provisioned *Service reliability — availability SLO* dashboard.
The short-window burn rate rises as failures accumulate. Startup history is
partial; alert timing depends on scrape alignment, available samples and the
two-minute persistence. The demo does not represent a complete 30-day SLO
measurement. To observe a page under realistic long-window history, run
baseline traffic for at least an hour before intentionally introducing errors.

Cleanup with `docker compose down`. Add `-v` only if you intend to delete
local Prometheus and Grafana data. All published ports bind to localhost.

## Policy workflow

Edit `config/services.json`, then run:

```bash
python3 -m slo.compiler
python3 -m slo.compiler --check
python3 -m unittest discover -s tests -v
```

Commit the policy and both generated JSON files together. JSON is used
because it is deterministic and accepted as YAML by Prometheus. The CI
pipeline checks drift, tests the compiler across Python versions, and runs
promtool against synthetic metric scenarios.

## Kubernetes / GitOps integration

For clusters with Prometheus Operator installed, review the generated
`deploy/k8s/slo-rules.json` manifest and deploy via your usual GitOps process.
See [Kubernetes integration](docs/kubernetes.md). The manifest assumes the
operator CRD exists and rules are selected by the Prometheus instance; it
does not install a monitoring stack or modify cluster permissions.

## Operating the system

- [Incident response and error-budget policy](docs/runbook.md)
- [Design decisions, trade-offs and scaling](docs/design.md)
- CI uses local synthetic data; no private cluster names, credentials or
  production telemetry are included.

## Limitations

No production incidents, cost savings, or measured availability improvements
are claimed. The local Compose environment and Kubernetes integration are
reference deployments. Alertmanager delivery is intentionally left to an
existing platform; the demo shows pending/firing alerts in Prometheus.
The raw 30-day increase query is suitable only for a small reference workload;
high-cardinality production workloads require preaggregation and capacity
testing. No automatic remediation or deployment blocking is enabled.

## Related project

[Kube-Triage](https://github.com/mohammadafraz012/kube-triage) provides read-only
Kubernetes diagnostics to investigate workload failure signals when a reliability alert fires.
