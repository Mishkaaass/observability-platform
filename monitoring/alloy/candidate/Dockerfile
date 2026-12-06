# Security remediation candidate only. Not referenced by the default Compose lab.
# Builder and runtime are the original Alloy v1.22.0 vendor images by digest.
FROM grafana/alloy-build-image:v0.1.37@sha256:716ebb596222e7d046384e7bcc908ad8db8e1eaf5efb89bef3183d8c9fdf6c54 AS build
ENV GOWORK=off \
    GOTOOLCHAIN=local \
    GOSUMDB=sum.golang.org \
    GOPROXY=https://proxy.golang.org,direct
WORKDIR /src
RUN git clone --depth 1 --branch v1.22.0 https://github.com/grafana/alloy.git alloy \
    && test "$(git -C alloy rev-parse HEAD)" = 3e1d273630813f778e360861019193863ab91b2e
WORKDIR /src/alloy
COPY confighttp-v1.71.0.patch /tmp/confighttp-v1.71.0.patch
RUN git apply --check /tmp/confighttp-v1.71.0.patch \
    && git apply /tmp/confighttp-v1.71.0.patch \
    && gofmt -w internal/component/otelcol/config_http.go \
         internal/component/otelcol/config_http_test.go \
         internal/component/otelcol/exporter/datadog/config/config_datadog.go \
         internal/component/otelcol/exporter/datadog/config/config_datadog_test.go
# Explicit fixed module versions in both modules. Retain module checksum verification.
RUN --mount=type=cache,target=/go/pkg/mod,sharing=locked \
    go get go.opentelemetry.io/collector/config/configgrpc@v1.71.0 \
           go.opentelemetry.io/collector/config/confighttp@v1.71.0 \
    && go mod verify \
    && cd collector \
    && go get go.opentelemetry.io/collector/config/configgrpc@v1.71.0 \
              go.opentelemetry.io/collector/config/confighttp@v1.71.0 \
    && go mod verify
RUN --mount=type=cache,target=/root/.npm,sharing=locked \
    cd internal/web/ui && npm ci --no-audit --no-fund && npm run build
# Resolve the exact production package graph, including transitive checksums,
# before the read-only build. The first candidate failed on missing go.sum
# entries for upgraded Envoy and OpenTelemetry indirect dependencies.
RUN --mount=type=cache,target=/go/pkg/mod,sharing=locked \
    cd collector \
    && go list -mod=mod -deps \
       -tags "gore2regex netgo embedalloyui promtail_journal_enabled" . > /tmp/alloy-packages.txt \
    && go list -mod=mod -test -deps \
       -tags "gore2regex netgo embedalloyui promtail_journal_enabled" \
       github.com/grafana/alloy/internal/component/otelcol \
       github.com/grafana/alloy/internal/component/otelcol/exporter/datadog/config \
       > /tmp/alloy-test-packages.txt \
    && go mod verify \
    && go list -mod=readonly -m all > /tmp/alloy-modules.txt \
    && cd .. \
    && git diff -- go.mod go.sum collector/go.mod collector/go.sum > /tmp/alloy-module-changes.patch

# Fail early on the changed API before spending resources on the full binary.
RUN --mount=type=cache,target=/root/.cache/go-build,sharing=locked \
    --mount=type=cache,target=/go/pkg/mod,sharing=locked \
    cd collector \
    && go test -mod=readonly -count=1 \
       -tags "gore2regex netgo embedalloyui promtail_journal_enabled" \
       -run '^(TestHTTP|TestKeepalive|TestLabSecurity)' \
       github.com/grafana/alloy/internal/component/otelcol \
       github.com/grafana/alloy/internal/component/otelcol/exporter/datadog/config

# The pinned release includes generated collector source. Do not regenerate
# it from the older upstream builder manifest and undo the security updates.
RUN --mount=type=cache,target=/root/.cache/go-build,sharing=locked \
    --mount=type=cache,target=/go/pkg/mod,sharing=locked \
    GOFLAGS=-mod=readonly RELEASE_BUILD=1 VERSION=v1.22.0-lab-security.1 \
    GO_TAGS="netgo embedalloyui promtail_journal_enabled" \
    SKIP_UI_BUILD=1 SKIP_CODE_GENERATION=1 make alloy \
    && go version -m build/alloy > /tmp/alloy-buildinfo.txt \
    && for module in configgrpc confighttp; do \
         awk -v module="go.opentelemetry.io/collector/config/$module" \
             '$1 == "dep" && $2 == module && $3 == "v1.71.0" && $4 ~ /^h1:/ { ok=1 } END { exit !ok }' \
             /tmp/alloy-buildinfo.txt || exit 1; \
       done \
    && ! grep -E '^[[:space:]]*=>[[:space:]].*collector/config/(configgrpc|confighttp)' /tmp/alloy-buildinfo.txt

FROM grafana/alloy:v1.22.0@sha256:9acc2529bc1edb7f5b2bd801dd8334ebc80c158e3a9e5526ecd7c9a273d43189 AS patched
COPY --from=build --chown=473:473 /src/alloy/build/alloy /bin/alloy
COPY --from=build /tmp/alloy-buildinfo.txt /usr/share/doc/alloy/lab-buildinfo.txt
COPY --from=build /tmp/alloy-modules.txt /usr/share/doc/alloy/lab-modules.txt
COPY --from=build /tmp/alloy-module-changes.patch /usr/share/doc/alloy/lab-module-changes.patch
COPY --from=build /src/alloy/LICENSE /usr/share/doc/alloy/LICENSE
COPY --from=build /tmp/confighttp-v1.71.0.patch /usr/share/doc/alloy/lab-confighttp-compat.patch

# Flatten the runtime so the superseded vulnerable binary is not shipped in
# an earlier layer. Preserve the vendor filesystem and existing UID/GID layout.
FROM scratch
COPY --from=patched / /
LABEL org.opencontainers.image.source="https://github.com/Mishkaaass/observability-platform"
LABEL org.opencontainers.image.version="v1.22.0-lab-security.1"
LABEL org.opencontainers.image.description="Unofficial isolated Alloy security remediation candidate"
LABEL org.opencontainers.image.licenses="Apache-2.0"
ENV PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    ALLOY_DEPLOY_MODE=docker
USER 473:473
ENTRYPOINT ["/bin/alloy"]
CMD ["run", "/etc/alloy/config.alloy", "--storage.path=/var/lib/alloy/data"]
