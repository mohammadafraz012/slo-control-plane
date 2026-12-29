"""Compile service-level objectives into Prometheus rules and operator manifests."""

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

WINDOWS = ("5m", "30m", "1h", "6h", "3d", "30d")
METRIC = 'http_requests_total{service!="",status=~"[1-5][0-9][0-9]"}'
BAD_METRIC = 'http_requests_total{service!="",status=~"5[0-9][0-9]"}'
IDENTIFIER = re.compile(r"^[a-z][a-z0-9-]{0,62}$")
RULE_PATH = Path("prometheus/slo-rules.json")
CR_PATH = Path("deploy/k8s/slo-rules.json")


def load_policy(path):
    raw = json.loads(path.read_text())
    if not isinstance(raw, dict) or not isinstance(raw.get("services"), list) or not raw["services"]:
        raise ValueError("Expected a nonempty services array")
    seen = set()
    services = []
    for item in raw["services"]:
        if not isinstance(item, dict) or set(item) != {"name", "team", "objective", "min_requests_5m"}:
            raise ValueError("Each service requires name, team, objective, min_requests_5m")
        name, team = item["name"], item["team"]
        if not all(isinstance(x, str) and IDENTIFIER.fullmatch(x) for x in (name, team)):
            raise ValueError("Service and team must be lowercase identifiers")
        if name in seen:
            raise ValueError(f"Duplicate service: {name}")
        seen.add(name)
        try:
            if not isinstance(item["objective"], str):
                raise ValueError("Objective must be a decimal string")
            objective = Decimal(item["objective"])
            if not objective.is_finite() or not Decimal("0.9") <= objective < 1:
                raise ValueError("Objective must be between 0.9 and 1 (exclusive)")
        except InvalidOperation:
            raise ValueError("Invalid objective") from None
        minimum = item["min_requests_5m"]
        if type(minimum) is not int or minimum < 0:
            raise ValueError("min_requests_5m must be a nonnegative integer")
        services.append((name, team, objective, minimum))
    return sorted(services)


def metric(kind, window):
    return f"slo:http_{kind}:{window}"


def recording_rules():
    rules = []
    for w in WINDOWS:
        total = metric("requests", w)
        bad = metric("errors", w)
        ratio = metric("error_ratio", w)
        # Aggregate after increase() so counter resets are handled per series.
        rules.extend([
            {"record": total, "expr": f"sum by (service) (increase({METRIC}[{w}]))"},
            {"record": bad, "expr": f"sum by (service) (increase({BAD_METRIC}[{w}])) or on (service) (0 * {total})"},
            {"record": ratio, "expr": f"{bad} / {total}"},
        ])
    return rules


def selector(kind, window, name):
    return f'{metric(kind, window)}{{service="{name}"}}'


def alerts(name, team, objective, minimum):
    budget = Decimal(1) - objective
    def pair(long, short, factor):
        threshold = format(budget * Decimal(factor), "f")
        return (f"({selector('error_ratio', long, name)} > {threshold}"
                f" and on (service) {selector('error_ratio', short, name)} > {threshold})")

    volume_guard = (f" and on (service) {selector('requests', '5m', name)} >= {minimum}"
                    if minimum else "")
    def alert(rule, expr, severity, duration, summary, detail):
        return {"alert": rule, "expr": expr, "for": duration,
                "labels": {"service": name, "team": team, "severity": severity},
                "annotations": {"summary": summary, "description": detail,
                                "runbook": "docs/runbook.md"}}

    return [
        {"record": "slo:availability:objective", "expr": f"vector({objective:f})",
         "labels": {"service": name, "team": team}},
        {"record": "slo:availability:remaining_budget_ratio",
         "expr": f"1 - ({selector('error_ratio', '30d', name)} / {budget:f})",
         "labels": {"service": name, "team": team}},
        alert("SLOBurnRatePage",
              f"({pair('1h','5m','14.4')} or on (service) {pair('6h','30m','6')}){volume_guard}",
              "page", "2m", f"{name}: availability budget burning rapidly",
              "Check recent deployments, upstream dependencies and request errors. Both windows must breach."),
        alert("SLOBurnRateTicket", f"{pair('3d','6h','1')}{volume_guard}",
              "ticket", "15m", f"{name}: sustained availability budget consumption",
              "Review slow burn and prioritize reliability work. Page takes precedence."),
        alert("SLOTelemetryMissing",
              f'absent_over_time(http_requests_total{{service="{name}",status=~"[1-5][0-9][0-9]"}}[10m])',
              "ticket", "5m", f"{name}: request telemetry missing",
              "Check target discovery, scrape health and metric instrumentation. Do not assume availability."),
    ]


def compile_rules(services):
    rules = recording_rules()
    for service in services:
        rules.extend(alerts(*service))
    # One group ensures recording rules are evaluated in dependency order.
    return {"groups": [{"name": "availability-slo", "interval": "30s", "rules": rules}]}


def render(obj):
    return json.dumps(obj, indent=2, ensure_ascii=True) + "\n"


def outputs(services):
    rules = compile_rules(services)
    manifest = {"apiVersion": "monitoring.coreos.com/v1", "kind": "PrometheusRule",
                "metadata": {"name": "availability-slo", "labels": {"app": "slo-control-plane"}},
                "spec": rules}
    return {RULE_PATH: render(rules), CR_PATH: render(manifest)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/services.json"))
    parser.add_argument("--check", action="store_true", help="Fail if tracked generated rules differ")
    args = parser.parse_args(argv)
    try:
        rendered = outputs(load_policy(args.config))
        if args.check:
            stale = [str(p) for p, data in rendered.items() if not p.exists() or p.read_text() != data]
            if stale:
                print("Stale generated rules: " + ", ".join(stale), file=sys.stderr)
                return 1
        else:
            for p, data in rendered.items():
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(data)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Invalid policy or IO error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
