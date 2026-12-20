# syntax=docker/dockerfile:1
# Candidate: stable upstream source, locally rebuilt with explicit security updates.
# No upstream runtime binary or moving branch is used.
FROM --platform=$BUILDPLATFORM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e AS build
ARG TARGETARCH
ENV GOTOOLCHAIN=local GOWORK=off CGO_ENABLED=0 GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
WORKDIR /src
RUN set -eux; git init; \
    git fetch --depth=1 https://github.com/grafana/tempo.git 91520114b4bf77bb168c53c2e9f02ec4f3462035; \
    git checkout --detach FETCH_HEAD; \
    test "$(git rev-parse HEAD)" = 91520114b4bf77bb168c53c2e9f02ec4f3462035; \
    test "$(go env GOVERSION)" = go1.27.5
# Use the coherent OpenTelemetry graph selected by Tempo upstream at 37461dbe98ded4457ab01bcc3bbf476a588e1a51.
# Do not mix the old v0.153 receiver/OTTL/xconfmap modules with v1.71 config APIs.
# Include upstream's compatible libopenapi, pb33f YAML and companion modules.
# v0.38.7 uses the removed yaml.Dumper.SetIndent API; v0.41.6 uses WithIndent.
# Align the embedded Prometheus and go-openapi families with that same graph;
# Prometheus v0.312.0 uses the incompatible go.yaml.in/yaml/v4 Node type.
# Upstream receiver compatibility fix: dfe21cec83d249c8e3244446e1a5678df9eecfc2 (PR #8219).
# Backport the three field accesses and upstream HTTP metadata regression test.
COPY receiver-metadata-backport.patch /tmp/receiver-metadata-backport.patch
RUN set -eux; git apply --check /tmp/receiver-metadata-backport.patch; \
    git apply /tmp/receiver-metadata-backport.patch; \
    git diff --check
# Upstream automemlimit v1 compatibility and regression test: 2c8a1965a7bc21d4ded26fb62ae3e3760ea4b38f (PR #8344).
COPY automemlimit-backport.patch /tmp/automemlimit-backport.patch
RUN set -eux; git apply --check /tmp/automemlimit-backport.patch; \
    git apply /tmp/automemlimit-backport.patch; \
    git diff --check
COPY otel-module-versions.txt /tmp/otel-module-versions.txt
RUN --mount=type=cache,id=obs-stable-gomod,target=/go/pkg/mod,sharing=locked set -eux; \
    go mod edit -droprequire=github.com/open-telemetry/opentelemetry-collector-contrib/pkg/pdatautil; \
    while read -r module version; do go mod edit -require="$module@$version"; done < /tmp/otel-module-versions.txt; \
    go mod edit -require=golang.org/x/net@v0.64.0; \
    go mod download; \
    case "$TARGETARCH" in amd64|arm64) ;; *) exit 2 ;; esac; \
    GOOS=linux GOARCH="$TARGETARCH" go list -mod=mod -tags 'netgo' -deps ./cmd/tempo >/dev/null; \
    GOOS=linux GOARCH="$(go env GOHOSTARCH)" go list -mod=mod -tags 'netgo' -test -deps ./modules/distributor/receiver >/dev/null; \
    GOOS=linux GOARCH="$(go env GOHOSTARCH)" go list -mod=mod -tags 'netgo' -test -deps ./cmd/tempo/app >/dev/null; \
    go mod verify; \
    mkdir -p /out; \
    go list -mod=readonly -m all > /out/resolved-modules.txt; \
    cp /tmp/otel-module-versions.txt /out/; \
    while read -r module version; do grep -Fx "$module $version" /out/resolved-modules.txt; done < /tmp/otel-module-versions.txt; \
    git diff -- go.mod go.sum > /out/dependency-update.patch; \
    cp go.mod go.sum /out/; \
    printf '%s\n' '91520114b4bf77bb168c53c2e9f02ec4f3462035' > /out/upstream-commit.txt
RUN --network=none --mount=type=cache,id=obs-stable-gomod,target=/go/pkg/mod,sharing=locked --mount=type=cache,id=obs-stable-gobuild,target=/root/.cache/go-build,sharing=locked set -eux; \
    export GOPROXY=off; \
    go mod verify; \
    GOOS=linux GOARCH="$(go env GOHOSTARCH)" go test -mod=readonly -tags 'netgo' -count=1 -timeout=120s -run '^TestShim_HTTPMetadata$' ./modules/distributor/receiver; \
    GOOS=linux GOARCH="$(go env GOHOSTARCH)" go test -mod=readonly -tags 'netgo' -count=1 -timeout=120s -run '^TestInitAutoMemLimit$' ./cmd/tempo/app; \
    GOOS=linux GOARCH="$TARGETARCH" go build -mod=readonly -trimpath -tags 'netgo' -ldflags '-X main.Version=3.1.2-lab.1 -X main.Revision=91520114b4bf77bb168c53c2e9f02ec4f3462035' -o /out/tempo ./cmd/tempo; \
    go version -m /out/tempo > /out/tempo.build-info.txt; \
    grep -F 'go1.27.5' /out/tempo.build-info.txt; \
    grep -E 'golang.org/x/net[[:space:]]+v0\.64\.0([[:space:]]|$)' /out/tempo.build-info.txt; \
    grep -E 'go.opentelemetry.io/collector/config/configgrpc[[:space:]]+v1\.71\.0([[:space:]]|$)' /out/tempo.build-info.txt; \
    grep -E 'go.opentelemetry.io/collector/config/confighttp[[:space:]]+v1\.71\.0([[:space:]]|$)' /out/tempo.build-info.txt; \
    install -d -m 0750 -o 10001 -g 10001 /out/data; \
    touch /out/data/.lab-volume; \
    chown 10001:10001 /out/data/.lab-volume

FROM gcr.io/distroless/static-debian13@sha256:4c2cd1dee442c9a99924a378c7c126fac8fef14771579ef567c3f2bdd7a5122a
LABEL org.opencontainers.image.source="https://github.com/grafana/tempo" \
      org.opencontainers.image.revision="91520114b4bf77bb168c53c2e9f02ec4f3462035" \
      org.opencontainers.image.version="v3.1.2-lab.1" \
      org.opencontainers.image.licenses="AGPL-3.0-only"
COPY --from=build /out/tempo /tempo
COPY --from=build /out/tempo.build-info.txt /usr/share/lab-source/tempo.build-info.txt
COPY --from=build /out/dependency-update.patch /out/go.mod /out/go.sum /out/upstream-commit.txt /out/otel-module-versions.txt /out/resolved-modules.txt /usr/share/lab-source/
COPY --from=build /tmp/receiver-metadata-backport.patch /usr/share/lab-source/receiver-metadata-backport.patch
COPY --from=build /tmp/automemlimit-backport.patch /usr/share/lab-source/automemlimit-backport.patch
COPY --from=build /src/LICENSE /usr/share/licenses/tempo/LICENSE
COPY --from=build --chown=10001:10001 /out/data/ /var/tempo/
WORKDIR /var/tempo
USER 10001:10001
ENTRYPOINT ["/tempo"]
