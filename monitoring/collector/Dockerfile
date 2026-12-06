# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM python:3.14-slim@sha256:22eafb370920ad8b429e0aec3fff433e0669968519f5d60469d83729c138b28b AS fetch
ARG TARGETARCH
COPY fetch_release.py /tmp/fetch_release.py
RUN python /tmp/fetch_release.py "$TARGETARCH" \
    && install -d -m 0770 -o 473 -g 473 /out/var/lib/alloy/data \
    && touch /out/var/lib/alloy/data/.collector-state \
    && chown 473:473 /out/var/lib/alloy/data/.collector-state
FROM scratch
LABEL org.opencontainers.image.source="https://github.com/open-telemetry/opentelemetry-collector-releases"
LABEL org.opencontainers.image.version="0.166.0"
COPY --from=fetch /out/otelcol-contrib /otelcol-contrib
COPY --from=fetch /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY --from=fetch /out/var/ /var/
COPY --chmod=444 config.yaml /etc/otelcol/config.yaml
USER 473:473
ENTRYPOINT ["/otelcol-contrib"]
CMD ["--config=/etc/otelcol/config.yaml"]
