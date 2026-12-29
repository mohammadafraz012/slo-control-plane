# Design notes

## Decisions

| Decision | Alternative | Rationale / trade-off |
|---|---|---|
| Request-weighted availability | Average instance error ratios | Avoids weighting low-volume instances equally with high-volume ones. |
| Multi-window burn | Single 5m error threshold | Sustained impact plus recent confirmation; slower response than single spike. |
| Declarative SLO policy | Handwritten per-service alert rules | Fewer copy/paste errors, reviewable objective changes; compiler must be tested. |
| Explicit telemetry alert | Coalesce all missing data to zero | No false green when scrapes fail. |
| Commit generated manifests | Render on operator | GitOps review and reproducibility; drift check required. |
| Local, bounded demo | Managed cloud stack | No spend or credentials; no real multi-AZ resilience validation. |
| Existing Alertmanager | Embedded notification credentials | No secrets in repository; routing remains platform responsibility. |

## Budget math

A 99.9% target allows 0.1% of requests in the 30-day rolling window to be
bad. If the error ratio is 0.02%, 80% of the budget remains. At 2% errors
the burn rate is 20x. Under steady traffic, a 14.4x burn for one hour consumes
about 2% of a 30-day budget; a 6x burn for six hours consumes about 5%.
Variable traffic means these time-based approximations do not precisely
predict actual request-based budget consumption.

## Production scaling and validation

The generated recording rules query raw counters over 30 days every 30
seconds. For larger installations, retain per-service deltas at a bounded
interval and aggregate those in longer windows; carefully evaluate reset,
gap and extrapolation semantics, and compare against the raw SLI. Use a
long-term metrics store, separate slow-window evaluation groups and
load-test rule duration, ingestion, memory and cardinality. Keep rule
evaluation duration below its interval and alert on rule failures.

Ensure one logical observation per request. HA Prometheus replicas must be
deduplicated in a shared query layer. Regional SLO policy needs deliberate
traffic weighting and explicit region labels; this implementation does not
define regional objectives. Retention must exceed the objective duration
with adequate disk; the local 31-day retention is illustrative.

Check that the 30-day window has sufficient coverage before acting on budget
values. This compiler deliberately does not synthesize earlier history or
guarantee completeness. Scrape gaps may still bias request ratios even when
some metrics remain present. A missing-service alert detects total loss, not
partial loss of replicas; monitor scrape discovery and target counts separately.

A production rollout should include staging comparison with existing SLIs,
counter-reset and traffic discontinuity exercises, alert routing validation,
resource load tests and a documented rollback.
