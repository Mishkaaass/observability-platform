# syntax=docker/dockerfile:1
# Candidate: stable upstream source, locally rebuilt with explicit security updates.
# No upstream runtime binary or moving branch is used.
FROM --platform=$BUILDPLATFORM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e AS build
ARG TARGETARCH
ENV GOTOOLCHAIN=local GOWORK=off CGO_ENABLED=0 GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
WORKDIR /src
RUN set -eux; git init; \
    git fetch --depth=1 https://github.com/grafana/loki.git 56f8c86a518e652c21f4d13db10e193b729115d8; \
    git checkout --detach FETCH_HEAD; \
    test "$(git rev-parse HEAD)" = 56f8c86a518e652c21f4d13db10e193b729115d8; \
    test "$(go env GOVERSION)" = go1.27.5
RUN --mount=type=cache,id=obs-stable-gomod,target=/go/pkg/mod,sharing=locked set -eux; \
    GOFLAGS=-mod=mod go get golang.org/x/net@v0.64.0; \
    go mod download; \
    case "$TARGETARCH" in amd64|arm64) ;; *) exit 2 ;; esac; \
    GOOS=linux GOARCH="$TARGETARCH" go list -mod=mod -tags 'netgo' -deps ./cmd/loki >/dev/null; \
    go mod verify; \
    mkdir -p /out; \
    git diff -- go.mod go.sum > /out/dependency-update.patch; \
    cp go.mod go.sum /out/; \
    printf '%s\n' '56f8c86a518e652c21f4d13db10e193b729115d8' > /out/upstream-commit.txt
RUN --network=none --mount=type=cache,id=obs-stable-gomod,target=/go/pkg/mod,sharing=locked --mount=type=cache,id=obs-stable-gobuild,target=/root/.cache/go-build,sharing=locked set -eux; \
    export GOPROXY=off; \
    go mod verify; \
    GOOS=linux GOARCH="$TARGETARCH" go build -mod=readonly -trimpath -tags 'netgo' -o /out/loki ./cmd/loki; \
    go version -m /out/loki > /out/loki.build-info.txt; \
    grep -F 'go1.27.5' /out/loki.build-info.txt; \
    grep -E 'golang.org/x/net[[:space:]]+v0\.64\.0([[:space:]]|$)' /out/loki.build-info.txt; \
    install -d -m 0750 -o 10001 -g 10001 /out/data; \
    touch /out/data/.lab-volume; \
    chown 10001:10001 /out/data/.lab-volume

FROM gcr.io/distroless/static-debian13@sha256:4c2cd1dee442c9a99924a378c7c126fac8fef14771579ef567c3f2bdd7a5122a
LABEL org.opencontainers.image.source="https://github.com/grafana/loki" \
      org.opencontainers.image.revision="56f8c86a518e652c21f4d13db10e193b729115d8" \
      org.opencontainers.image.version="v3.7.11-lab.1" \
      org.opencontainers.image.licenses="AGPL-3.0-only"
COPY --from=build /out/loki /usr/bin/loki
COPY --from=build /out/loki.build-info.txt /usr/share/lab-source/loki.build-info.txt
COPY --from=build /out/dependency-update.patch /out/go.mod /out/go.sum /out/upstream-commit.txt /usr/share/lab-source/
COPY --from=build /src/LICENSE /usr/share/licenses/loki/LICENSE
COPY --from=build --chown=10001:10001 /out/data/ /loki/
COPY --from=build /src/cmd/loki/loki-docker-config.yaml /etc/loki/local-config.yaml
WORKDIR /loki
USER 10001:10001
ENTRYPOINT ["/usr/bin/loki"]
