# Stable-source security rebuild candidate — 2026-12-20

This branch is a candidate, **not a passed scan, upstream vendor release, or production certification**. The owner supplied local Trivy 0.76.2 results for the exact stable vendor images: Prometheus 3.17.0, Alertmanager 0.35.1, Loki 3.7.11, Tempo 3.1.2 and Grafana 13.4.0 all failed the existing fixed-HIGH gate. No exception is introduced.

## Proposed stable-source backports

| Runtime | Exact upstream release | Exact source commit |
| --- | --- | --- |
| prometheus | [v3.17.0](https://github.com/prometheus/prometheus/releases/tag/v3.17.0) | [09044a3c117f](https://github.com/prometheus/prometheus/tree/09044a3c117f4690a75518ae0ef591a9c7181939) |
| alertmanager | [v0.35.1](https://github.com/prometheus/alertmanager/releases/tag/v0.35.1) | [cc2a702d3833](https://github.com/prometheus/alertmanager/tree/cc2a702d3833dcdb115465827b2820cdef8a0a38) |
| loki | [v3.7.11](https://github.com/grafana/loki/releases/tag/v3.7.11) | [56f8c86a518e](https://github.com/grafana/loki/tree/56f8c86a518e652c21f4d13db10e193b729115d8) |
| tempo | [v3.1.2](https://github.com/grafana/tempo/releases/tag/v3.1.2) | [91520114b4bf](https://github.com/grafana/tempo/tree/91520114b4bf77bb168c53c2e9f02ec4f3462035) |

Go 1.27.5 is the pinned official toolchain. All four builds explicitly request x/net 0.64.0; Tempo additionally requests the two fixed OpenTelemetry config modules at 1.71.0. Go module graph resolution can expose API incompatibilities; failure is blocking. The exact requested versions and binary build metadata are checked, the checksum database is enabled, and compilation is offline after verified module download. Build outputs include dependency diffs, go.mod/go.sum, source commit and binary build metadata. These are locally rebuilt candidates, not vendor-signed packages. The Prometheus and Alertmanager UIs use their checksum-pinned official release assets. No old vendor executables are copied into the final images. Keep all corresponding source and license obligations before distributing any derived binaries; these four local runtime images are not published by this workflow.

Grafana remains the previously verified exact shared OSS maintenance-source image from the 13.1 maintenance branch (not an official stable vendor release). The existing exact-binary review and strict scan rules are unchanged. Collector Contrib remains the existing pinned vendor release. No Grafana plugin signature exception or new scanner disposition is introduced.

## Gate sequence

The existing seven required GitHub checks, current ruleset, current scanner policy, exact nine-service boundary, nonroot identities, loopback ports, read-only mounts, internal trace network, resource caps and live exercises remain. The three formerly direct runtime services now use explicit local build contexts. Build all nine, scan each exact runtime image before any Compose service runs, then validate configuration and run the existing full integration. CI has a longer timeout for the source builds. No stable tag is created from this branch. The current main and existing release remain untouched until all checks and manual review pass.

The reference target is Linux/amd64. Loki is changing release series from a 4.0 RC to 3.7: **use fresh disposable volumes and never downgrade existing data in place**. Existing Grafana volumes and old checkouts must be preserved. Cross-platform support remains unverified. Fresh upstream releases remain preferable when they pass the full policy.

## Stable lab release criteria

1. All four source builds succeed with the requested security dependencies and complete binary scans. Verify the dependency graph/patches and the resulting image identities; no findings waived.
2. All nine runtime scans and the full live integration including real Grafana Prometheus query, logs, traces, alerts, on-call and recovery succeed. All seven required checks pass on the exact PR head and then on merged main.
3. Review the final Grafana upstream maintenance-source provenance and its existing exact finding disposition separately. Do not call it an official stable vendor release. A stable lab release requires an explicitly approved, documented maintained-source baseline (or replacement by fixed official releases), fresh local acceptance and verified publication. No automatic stable release or relaxation of the existing readiness policy is introduced here.

## First integration attempt and dependency alignment

[Run 50666694759](https://github.com/Mishkaaass/observability-platform/actions/runs/50666694759) passed the other six required checks and successfully built Prometheus, Alertmanager and Loki with the pinned Go toolchain. Tempo failed at compile time: old xconfmap, OTTL and OTLP receiver APIs were incompatible with the newer configgrpc/confighttp group. The aggregate build aborted before runtime-image scans or integration. No claim of passing scans is made for these newly built images.

The next candidate retains the exact stable Tempo application source but aligns the complete OpenTelemetry module group with the dependency versions selected by upstream [37461dbe98de](https://github.com/grafana/tempo/blob/37461dbe98ded4457ab01bcc3bbf476a588e1a51/go.mod), including its receiver, xconfmap, pdata, OTTL and contrib modules. The obsolete indirect pdatautil requirement is removed, not the application functionality. The explicit lock and resolved module graph are included in the build evidence; every locked module version is checked before compilation. No new scan exception is introduced. The CI loop builds and scans each service independently, but still blocks all runtime execution unless every build and scan succeeds. Compatibility remains a candidate until CI verifies it.

## Second integration attempt — OpenAPI/YAML compatibility

[Run 50668014957](https://github.com/Mishkaaass/observability-platform/actions/runs/50668014957) passed six required checks and eight runtime-image scan gates, including the rebuilt Prometheus, Alertmanager and Loki. Tempo reached compilation after its OpenTelemetry module lock checks passed, but libopenapi v0.38.7 referenced `yaml.Dumper.SetIndent`, which is absent from the resolved YAML API. Integration did not start. The next candidate also pins the six compatible OpenAPI/YAML companion module versions from the same upstream Tempo dependency graph: `github.com/pb33f/go-yaml@v0.1.1`, `github.com/pb33f/jsonpath@v0.8.4`, `github.com/pb33f/libopenapi@v0.41.6`, `github.com/pb33f/ordered-map/v2@v2.3.2`, `go.yaml.in/yaml/v2@v2.4.5`, `go.yaml.in/yaml/v3@v3.0.6`. In particular, [libopenapi v0.41.6](https://github.com/pb33f/libopenapi/blob/v0.41.6/datamodel/high/v3/document.go) imports the pb33f YAML package and uses the supported `WithIndent` option. Retain stable Tempo application source, the exact existing OpenTelemetry security lock, Go toolchain, module integrity checks, offline compilation, image scan policy and runtime gates. These are compatibility candidates until the new build and integration succeed.

## Third integration attempt — embedded Prometheus compatibility

[Run 50670883904](https://github.com/Mishkaaass/observability-platform/actions/runs/50670883904) again passed six required checks and eight runtime scan gates. Tempo advanced beyond the former libopenapi SetIndent failure, but its older embedded Prometheus v0.312.0 still constructed OpenAPI examples using `go.yaml.in/yaml/v4.Node`, incompatible with the `github.com/pb33f/go-yaml.Node` type now required by libopenapi v0.41.6. The standalone Prometheus runtime is not affected. This candidate aligns the Prometheus and go-openapi module families (30 entries) with the same pinned upstream Tempo dependency graph, including embedded Prometheus v0.316.0. The [upstream Prometheus v3.16.0 module file](https://github.com/prometheus/prometheus/blob/v3.16.0/go.mod) confirms its matching pb33f/go-yaml and libopenapi requirements. The existing locked OpenTelemetry and security dependencies, Go checksum verification, offline compilation and exact-version checks remain. No scan waiver, test skip, application source substitution or change to the other runtimes. The complete graph and integration still require verification by the next CI run.
