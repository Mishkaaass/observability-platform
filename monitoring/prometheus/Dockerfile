# syntax=docker/dockerfile:1
# Candidate: stable upstream source, locally rebuilt with explicit security updates.
# No upstream runtime binary or moving branch is used.
FROM --platform=$BUILDPLATFORM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e AS build
ARG TARGETARCH
ENV GOTOOLCHAIN=local GOWORK=off CGO_ENABLED=0 GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
WORKDIR /src
RUN set -eux; git init; \
    git fetch --depth=1 https://github.com/prometheus/prometheus.git 09044a3c117f4690a75518ae0ef591a9c7181939; \
    git checkout --detach FETCH_HEAD; \
    test "$(git rev-parse HEAD)" = 09044a3c117f4690a75518ae0ef591a9c7181939; \
    test "$(go env GOVERSION)" = go1.27.5
RUN set -eux; \
    mkdir -p "web/ui"; \
    curl --fail --location --retry 3 --output /tmp/ui.tar.gz https://github.com/prometheus/prometheus/releases/download/v3.17.0/prometheus-web-ui-3.17.0.tar.gz; \
    echo '7ccce00ce1179e1b9efb28c82b63b6bed11b6503be9a371cb364f6be9cb84d01  /tmp/ui.tar.gz' | sha256sum -c -; \
    tar -xzf /tmp/ui.tar.gz -C "web/ui"; \
    rm /tmp/ui.tar.gz; \
    bash scripts/compress_assets.sh
RUN --mount=type=cache,id=obs-stable-gomod,target=/go/pkg/mod,sharing=locked set -eux; \
    GOFLAGS=-mod=mod go get golang.org/x/net@v0.64.0; \
    go mod download; \
    case "$TARGETARCH" in amd64|arm64) ;; *) exit 2 ;; esac; \
    GOOS=linux GOARCH="$TARGETARCH" go list -mod=mod -tags 'netgo,builtinassets' -deps ./cmd/prometheus ./cmd/promtool >/dev/null; \
    go mod verify; \
    mkdir -p /out; \
    git diff -- go.mod go.sum > /out/dependency-update.patch; \
    cp go.mod go.sum /out/; \
    printf '%s\n' '09044a3c117f4690a75518ae0ef591a9c7181939' > /out/upstream-commit.txt
RUN --network=none --mount=type=cache,id=obs-stable-gomod,target=/go/pkg/mod,sharing=locked --mount=type=cache,id=obs-stable-gobuild,target=/root/.cache/go-build,sharing=locked set -eux; \
    export GOPROXY=off; \
    go mod verify; \
    GOOS=linux GOARCH="$TARGETARCH" go build -mod=readonly -trimpath -tags 'netgo,builtinassets' -ldflags '-X github.com/prometheus/common/version.Version=3.17.0-lab.1 -X github.com/prometheus/common/version.Revision=09044a3c117f4690a75518ae0ef591a9c7181939 -X github.com/prometheus/common/version.Branch=stable-source-security-rebuild' -o /out/prometheus ./cmd/prometheus; \
    go version -m /out/prometheus > /out/prometheus.build-info.txt; \
    grep -F 'go1.27.5' /out/prometheus.build-info.txt; \
    grep -E 'golang.org/x/net[[:space:]]+v0\.64\.0([[:space:]]|$)' /out/prometheus.build-info.txt; \
    GOOS=linux GOARCH="$TARGETARCH" go build -mod=readonly -trimpath -tags 'netgo,builtinassets' -ldflags '-X github.com/prometheus/common/version.Version=3.17.0-lab.1 -X github.com/prometheus/common/version.Revision=09044a3c117f4690a75518ae0ef591a9c7181939 -X github.com/prometheus/common/version.Branch=stable-source-security-rebuild' -o /out/promtool ./cmd/promtool; \
    go version -m /out/promtool > /out/promtool.build-info.txt; \
    grep -F 'go1.27.5' /out/promtool.build-info.txt; \
    grep -E 'golang.org/x/net[[:space:]]+v0\.64\.0([[:space:]]|$)' /out/promtool.build-info.txt; \
    install -d -m 0750 -o 65534 -g 65534 /out/data; \
    touch /out/data/.lab-volume; \
    chown 65534:65534 /out/data/.lab-volume

FROM gcr.io/distroless/static-debian13@sha256:4c2cd1dee442c9a99924a378c7c126fac8fef14771579ef567c3f2bdd7a5122a
LABEL org.opencontainers.image.source="https://github.com/prometheus/prometheus" \
      org.opencontainers.image.revision="09044a3c117f4690a75518ae0ef591a9c7181939" \
      org.opencontainers.image.version="v3.17.0-lab.1" \
      org.opencontainers.image.licenses="Apache-2.0"
COPY --from=build /out/prometheus /bin/prometheus
COPY --from=build /out/prometheus.build-info.txt /usr/share/lab-source/prometheus.build-info.txt
COPY --from=build /out/promtool /bin/promtool
COPY --from=build /out/promtool.build-info.txt /usr/share/lab-source/promtool.build-info.txt
COPY --from=build /out/dependency-update.patch /out/go.mod /out/go.sum /out/upstream-commit.txt /usr/share/lab-source/
COPY --from=build /src/LICENSE /usr/share/licenses/prometheus/LICENSE
COPY --from=build /src/NOTICE /usr/share/licenses/prometheus/NOTICE
COPY --from=build --chown=65534:65534 /out/data/ /prometheus/
COPY --from=build /src/documentation/examples/prometheus.yml /etc/prometheus/prometheus.yml
WORKDIR /prometheus
USER 65534:65534
ENTRYPOINT ["/bin/prometheus"]
