# syntax=docker/dockerfile:1
# The full image is a build source only. Never execute it.
FROM grafana/grafana:13.3@sha256:81556409ba48b2b922e0adb69a2511337d8ba7578f11962eefa6149a2d815101 AS vendor
FROM grafana/grafana:13.3-slim@sha256:d8e504e5126ca243ffa6a38dc12c26d90c01f2b77ce05e3a7c99e28dcb6b2362
# Keep only the original vendor Prometheus plugin, including its manifest.
COPY --from=vendor --chown=472:0 /usr/share/grafana/data/plugins-bundled/prometheus/ /usr/share/grafana/data/plugins-bundled/prometheus/
USER 472:0
