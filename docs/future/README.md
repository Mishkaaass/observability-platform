# Deferred Grafana integration
These examples are deliberately outside active provisioning. The bundled Loki
and Tempo plugins failed the fixable-HIGH Trivy gate. Restore examples only
after a fixed vendor plugin has passed image scanning and integration.
SRE Studio queries real Loki records directly; curated Grafana visualizes
Prometheus. No unsigned-plugin or vulnerability exception is configured.
