# syntax=docker/dockerfile:1
# Local-only rebuild of the existing upstream Tempo revision with patched Go.
FROM grafana/tempo:main-37461db-2565-1@sha256:a9604329c8f9f1303e60d38b8982860d9d8d3a5497e88dda066d159f1381dc53 AS vendor
FROM --platform=$BUILDPLATFORM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e AS build
ARG TARGETARCH
ENV GOTOOLCHAIN=local CGO_ENABLED=0 GOPROXY=off
WORKDIR /src
RUN set -eux; git init; \
    git fetch --depth=1 https://github.com/grafana/tempo.git 37461dbe98ded4457ab01bcc3bbf476a588e1a51; \
    git checkout --detach FETCH_HEAD; \
    test "$(git rev-parse HEAD)" = 37461dbe98ded4457ab01bcc3bbf476a588e1a51; \
    test -f vendor/modules.txt; \
    grep -Fx '# golang.org/x/net v0.64.0' vendor/modules.txt; \
    test "$(go env GOVERSION)" = go1.27.5
RUN --network=none set -eux; \
    case "$TARGETARCH" in amd64|arm64) ;; *) exit 2 ;; esac; \
    mkdir -p /out; \
    GOOS=linux GOARCH="$TARGETARCH" go build -mod=vendor -trimpath \
      -ldflags '-X main.Version=local-security-rebuild -X main.Revision=37461dbe98ded4457ab01bcc3bbf476a588e1a51' \
      -o /out/tempo ./cmd/tempo; \
    go version -m /out/tempo > /out/build-info.txt; \
    grep -F 'go1.27.5' /out/build-info.txt; \
    grep -E 'golang.org/x/net[[:space:]]+v0\.64\.0([[:space:]]|$)' /out/build-info.txt

FROM gcr.io/distroless/static-debian13@sha256:4c2cd1dee442c9a99924a378c7c126fac8fef14771579ef567c3f2bdd7a5122a
LABEL org.opencontainers.image.source="https://github.com/grafana/tempo" \
      org.opencontainers.image.revision="37461dbe98ded4457ab01bcc3bbf476a588e1a51" \
      org.opencontainers.image.licenses="AGPL-3.0-only"
COPY --from=vendor /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
COPY --from=vendor /etc/passwd /etc/passwd
COPY --from=vendor /etc/group /etc/group
COPY --from=vendor --chown=10001:10001 --chmod=0700 /var/tempo /var/tempo
COPY --from=build /out/tempo /tempo
COPY --from=build /out/build-info.txt /usr/share/tempo/build-info.txt
COPY --from=build /src/LICENSE /usr/share/licenses/tempo/LICENSE
USER 10001:10001
ENTRYPOINT ["/tempo"]
