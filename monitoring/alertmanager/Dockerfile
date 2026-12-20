# syntax=docker/dockerfile:1
# Candidate: stable upstream source, locally rebuilt with explicit security updates.
# No upstream runtime binary or moving branch is used.
FROM --platform=$BUILDPLATFORM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e AS build
ARG TARGETARCH
ENV GOTOOLCHAIN=local GOWORK=off CGO_ENABLED=0 GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
WORKDIR /src
RUN set -eux; git init; \
    git fetch --depth=1 https://github.com/prometheus/alertmanager.git cc2a702d3833dcdb115465827b2820cdef8a0a38; \
    git checkout --detach FETCH_HEAD; \
    test "$(git rev-parse HEAD)" = cc2a702d3833dcdb115465827b2820cdef8a0a38; \
    test "$(go env GOVERSION)" = go1.27.5
RUN set -eux; \
    mkdir -p "ui/app/dist"; \
    curl --fail --location --retry 3 --output /tmp/ui.tar.gz https://github.com/prometheus/alertmanager/releases/download/v0.35.1/alertmanager-web-ui-0.35.1.tar.gz; \
    echo 'c1d5fc13bcfe8acac52993ce77378f60507c04a933182feb99524f948d6b1dd4  /tmp/ui.tar.gz' | sha256sum -c -; \
    tar -xzf /tmp/ui.tar.gz -C "ui/app/dist"; \
    rm /tmp/ui.tar.gz
RUN --mount=type=cache,id=obs-stable-gomod,target=/go/pkg/mod,sharing=locked set -eux; \
    GOFLAGS=-mod=mod go get golang.org/x/net@v0.64.0; \
    go mod download; \
    case "$TARGETARCH" in amd64|arm64) ;; *) exit 2 ;; esac; \
    GOOS=linux GOARCH="$TARGETARCH" go list -mod=mod -tags 'netgo' -deps ./cmd/alertmanager ./cmd/amtool >/dev/null; \
    go mod verify; \
    mkdir -p /out; \
    git diff -- go.mod go.sum > /out/dependency-update.patch; \
    cp go.mod go.sum /out/; \
    printf '%s\n' 'cc2a702d3833dcdb115465827b2820cdef8a0a38' > /out/upstream-commit.txt
RUN --network=none --mount=type=cache,id=obs-stable-gomod,target=/go/pkg/mod,sharing=locked --mount=type=cache,id=obs-stable-gobuild,target=/root/.cache/go-build,sharing=locked set -eux; \
    export GOPROXY=off; \
    go mod verify; \
    GOOS=linux GOARCH="$TARGETARCH" go build -mod=readonly -trimpath -tags 'netgo' -ldflags '-X github.com/prometheus/common/version.Version=0.35.1-lab.1 -X github.com/prometheus/common/version.Revision=cc2a702d3833dcdb115465827b2820cdef8a0a38 -X github.com/prometheus/common/version.Branch=stable-source-security-rebuild' -o /out/alertmanager ./cmd/alertmanager; \
    go version -m /out/alertmanager > /out/alertmanager.build-info.txt; \
    grep -F 'go1.27.5' /out/alertmanager.build-info.txt; \
    grep -E 'golang.org/x/net[[:space:]]+v0\.64\.0([[:space:]]|$)' /out/alertmanager.build-info.txt; \
    GOOS=linux GOARCH="$TARGETARCH" go build -mod=readonly -trimpath -tags 'netgo' -ldflags '-X github.com/prometheus/common/version.Version=0.35.1-lab.1 -X github.com/prometheus/common/version.Revision=cc2a702d3833dcdb115465827b2820cdef8a0a38 -X github.com/prometheus/common/version.Branch=stable-source-security-rebuild' -o /out/amtool ./cmd/amtool; \
    go version -m /out/amtool > /out/amtool.build-info.txt; \
    grep -F 'go1.27.5' /out/amtool.build-info.txt; \
    grep -E 'golang.org/x/net[[:space:]]+v0\.64\.0([[:space:]]|$)' /out/amtool.build-info.txt; \
    install -d -m 0750 -o 65534 -g 65534 /out/data; \
    touch /out/data/.lab-volume; \
    chown 65534:65534 /out/data/.lab-volume

FROM gcr.io/distroless/static-debian13@sha256:4c2cd1dee442c9a99924a378c7c126fac8fef14771579ef567c3f2bdd7a5122a
LABEL org.opencontainers.image.source="https://github.com/prometheus/alertmanager" \
      org.opencontainers.image.revision="cc2a702d3833dcdb115465827b2820cdef8a0a38" \
      org.opencontainers.image.version="v0.35.1-lab.1" \
      org.opencontainers.image.licenses="Apache-2.0"
COPY --from=build /out/alertmanager /bin/alertmanager
COPY --from=build /out/alertmanager.build-info.txt /usr/share/lab-source/alertmanager.build-info.txt
COPY --from=build /out/amtool /bin/amtool
COPY --from=build /out/amtool.build-info.txt /usr/share/lab-source/amtool.build-info.txt
COPY --from=build /out/dependency-update.patch /out/go.mod /out/go.sum /out/upstream-commit.txt /usr/share/lab-source/
COPY --from=build /src/LICENSE /usr/share/licenses/alertmanager/LICENSE
COPY --from=build /src/NOTICE /usr/share/licenses/alertmanager/NOTICE
COPY --from=build --chown=65534:65534 /out/data/ /alertmanager/
COPY --from=build /src/examples/ha/alertmanager.yml /etc/alertmanager/alertmanager.yml
WORKDIR /alertmanager
USER 65534:65534
ENTRYPOINT ["/bin/alertmanager"]
