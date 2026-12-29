# Integration with an existing Kubernetes monitoring platform

This repo ships a generated PrometheusRule, not a complete Kubernetes
monitoring stack. Prerequisites:

- Prometheus Operator and monitoring.coreos.com/v1 PrometheusRule CRD.
- A Prometheus instance scraping the workload counter described in README.
- Appropriate rule namespace and ruleSelector/ruleNamespaceSelector.
- Existing Alertmanager routes for page/ticket severity, team and service.
- Enough retention and capacity for the 30-day window.

Before applying, inspect the Prometheus selector and label requirements.
Adapt the manifest via a reviewed GitOps overlay rather than editing the
generated base. Confirm the target namespace is authorized.

```bash
kubectl --context my-test-cluster get crd prometheusrules.monitoring.coreos.com
kubectl --context my-test-cluster -n monitoring get prometheus
kubectl --context my-test-cluster -n monitoring apply --dry-run=server \
  -f deploy/k8s/slo-rules.json
```

Use your normal Argo CD or other GitOps promotion process to deploy the
reviewed manifest. Inspect Prometheus /rules and /alerts after sync. Create
a staging failure simulation on a disposable service only, and confirm the
alert owner and severity routing. For rollback, revert the policy and
generated manifest together and sync. No changes to application workloads
are necessary.
