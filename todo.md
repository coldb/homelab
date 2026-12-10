# Homelab TODO

## Alertmanager

- [ ] Configure cluster-wide Alertmanager routing, receivers/contact points, and `PrometheusRule` alerts (Alertmanager is enabled in `monitoring/controllers/base/kube-prometheus-stack/release.yaml` with the default `null` receiver until rules and receivers are configured).

## Media Manager performance monitoring

- [ ] Create a Grafana Service Account with annotation-write permission and store its token as the `GRAFANA_ANNOTATIONS_TOKEN` secret on `coldb/media-manager` in Forgejo.
- [ ] Configure Grafana Unified Alerting rules on the **Media Manager Performance** dashboard for sustained regressions and failed benchmark runs (`media_manager_perf_run_success == 0`).
