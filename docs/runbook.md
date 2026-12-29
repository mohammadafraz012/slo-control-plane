# Availability SLO incident runbook

## Page: SLOBurnRatePage

1. Confirm the service and active long/short burn pair in Prometheus, along
   with the current request denominator. Check whether an instrumentation
   change or missing scrape could have distorted the ratio.
2. Establish blast radius: affected region, endpoint, tenant and customer
   journey using existing dashboards and traces. The SLO intentionally
   aggregates by service, so it cannot determine those dimensions itself.
3. Inspect the latest deploy, configuration change, dependency latency,
   upstream 5xx, resource saturation and Kubernetes deployment health.
4. If a recent release is strongly correlated, use the team's approved
   rollback procedure; otherwise mitigate the established bottleneck.
   Never roll back or restart solely because a threshold fired.
5. Confirm sustained recovery in both windows, inspect customer impact,
   record decisions and publish a post-incident review if required.

## Ticket: SLOBurnRateTicket

Review the three-day and six-hour signal, identify recurring errors, create
a reliability backlog item with owner and due date, and track until budget
consumption improves. If a page also fires, treat the page as primary and
configure Alertmanager inhibition in the organization's routing policy.

## Ticket: SLOTelemetryMissing

Inspect target discovery and scrape status, the metric endpoint and status
labels, instrumentation changes, relabeling, and recording rule health.
Missing data is not good availability. If the service has no traffic,
use synthetic probes as a separate availability signal.

## Example error-budget operating policy

Review the rolling budget in a weekly service review. When projected
consumption threatens the target, prioritize corrective work ahead of risky
changes. When exhausted, consider pausing feature launches pending approval
from service owners; security fixes and emergency mitigation are exceptions.
There is no automatic change freeze implemented. The policy requires
organizational agreement and an adequate history before enforcement.

## Recovery checklist

- Normalized request errors confirmed in the application and SLI.
- Customer impact and timeframe recorded.
- Monitoring gaps tracked.
- Follow-up owners and deadlines documented.
