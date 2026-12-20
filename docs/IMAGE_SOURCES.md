# Reviewed image references — Metrics and Logs

The exact references in compose.yaml are selected by immutable registry digest.
The original stable Prometheus v3.16.0, Alertmanager v0.35.1 and Grafana 13.2
images failed the new security gate. Their compiled Go dependencies included
golang.org/x/net before v0.62.0 (CVE-2026-78661); Grafana also had additional
fixable HIGH findings in bundled Go/plugin binaries.

The diagnostic CI run [45816618215](https://github.com/Mishkaaass/observability-platform/actions/runs/45816618215/job/139898368688)
resolved the following upstream registry tags to exact digests and independently
scanned all three with the same Trivy policy. Each candidate scan passed on
the GitHub-hosted Linux/amd64 runner. The candidates must still pass the complete
integration pipeline before merging. These are official registry repositories,
not locally patched binaries, and no vulnerability finding is ignored.

| Component | Exact selected image |
| --- | --- |
| Prometheus | `prom/prometheus:main@sha256:ebe85a42acf97bd460779d5a332c26461faedca7a94a6b46d12abfe2ad8f2f63` |
| Alertmanager | `prom/alertmanager:main@sha256:7bba3a8a156f4199240c231fbbe3b4bba6831e9adf07d4c111d9df4e558a1d5b` |
| Grafana | `grafana/grafana:13.2.7-slim@sha256:54d236dc16b4be398c730f7dc2898758318decca6acd99ddade32108a39013e0` |

Prometheus and Alertmanager are **development snapshots**, not stable releases.
The upstream stable releases available at the time of review (2026-11-26)
still used the vulnerable dependency. The `main` tag is never followed
dynamically: the OCI digest is the authority. This is a temporary educational
lab tradeoff; review upstream stable releases and replace the snapshots with
fixed stable images before representing the lab as a production-ready baseline.
Grafana is a patch release. Recheck all three on update; CI scans current
vulnerability databases, so a formerly green image may become blocked.

Upstream release pages:
- https://github.com/prometheus/prometheus/releases
- https://github.com/prometheus/alertmanager/releases
- https://github.com/grafana/grafana/releases

The workload uses the pinned Python base and patch commands inherited from the
verified DevSecOps Starter Template commit 16936fcb2227c1f07b3479115c0696da7b120dce.
CI validates Linux/amd64; other architectures and native OS runtime behavior
need separate verification. Digest pinning is not signature verification.

Official configuration references:
- https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- https://prometheus.io/docs/alerting/latest/alertmanager/
- https://grafana.com/docs/grafana/latest/setup-grafana/installation/docker/
- https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/anonymous-auth/

## Phase 2 candidates: logs

| Component | Exact candidate image |
| --- | --- |
| Loki | `grafana/loki:3.7.10@sha256:b43c257ccfc925d4a50b8717cac61a3b51df8c48d01847936057e5c4075a24a7` |
| Alloy | `grafana/alloy:v1.22.0@sha256:9acc2529bc1edb7f5b2bd801dd8334ebc80c158e3a9e5526ecd7c9a273d43189` |

These stable release index digests were recorded from the vendor registry:
- https://hub.docker.com/layers/grafana/loki/3.7.10/images/sha256-a2a64cb6d64855d13a4578581de191bebce9e6722fdddaa22f0904e698d3697b
- https://hub.docker.com/layers/grafana/alloy/v1.22.0/images/sha256-f520f92be9ec37af83df426692d578411f039b0663e0456812c8f39015af8f8f

Their upstream go.mod files contain the fixed x/net version v0.62.0.
That alone does not prove the images are safe: the five monitoring images
must pass the actual Trivy gate before the phase is merged. Alloy's upstream
Docker image supports a non-root user but the upstream Dockerfile calls this
mode experimental; this lab explicitly tests it without host privileges.
No production or ARM64 runtime verification is claimed.

## Phase 2 Grafana plugin correction

Run [46249368997](https://github.com/Mishkaaass/observability-platform/actions/runs/46249368997)
proved 30 actual workload records and successful Alloy-to-Loki delivery, but
Grafana returned HTTP 404 from its datasource proxy. The previously selected
slim image omits bundled plugins, per the [official Docker documentation](https://grafana.com/docs/grafana/latest/setup-grafana/configure-docker/#slim-images).
Dashboard provisioning alone did not prove datasource query execution.

New candidate: `grafana/grafana:13.3@sha256:81556409ba48b2b922e0adb69a2511337d8ba7578f11962eefa6149a2d815101` (full bundled-plugin image;
[registry evidence](https://hub.docker.com/layers/grafana/grafana/13.3/images/sha256-1b8b4d34bde1e7c95dd639523a0dab6481f4d4e4b9727022c66f28cf3c708060)).
CI must scan this exact candidate before executing it. No runtime plugin downloads,
unsigned plugins, exceptions to the vulnerability policy, or admin enablement.
The healthy-stage verifier also now requires a real Prometheus query through
Grafana, not merely the presence of a dashboard. Candidate status remains
unverified until all checks succeed.


## Curated Grafana candidate — Phase 2

The full image failed CI run [46250841881](https://github.com/Mishkaaass/observability-platform/actions/runs/46250841881). Trivy identified fixable HIGH findings in multiple bundled plugins, including Loki and Tempo. The Prometheus plugin had zero blocking findings. The full image was not started. The official Loki v13.2.5 plugin still declares x/net v0.60.0. No vulnerability exception is added.

New build uses pinned 13.3-family images and copies only the original vendor Prometheus plugin directory, including its manifest. Slim base: `grafana/grafana:13.3-slim@sha256:d8e504e5126ca243ffa6a38dc12c26d90c01f2b77ce05e3a7c99e28dcb6b2362`.
[Vendor registry](https://hub.docker.com/layers/grafana/grafana/13.3-slim/images/sha256-6d1a22df341862589a70b247e1762db3f63148d060247b13aca7af0ec991feaa).
The entire resulting runtime must pass Trivy before execution, then prove real Prometheus datasource queries. Native Grafana Loki/Tempo provisioning is deferred. SRE Studio directly queries Loki using fixed LogQL and sanitized event fields.

## 2026-11-29 stable source review

The stable source dependencies reviewed for Prometheus, Alertmanager and
Tempo remain below the previously identified x/net fix threshold. See
[release readiness](RELEASE_READINESS.md) for the exact tags and source links.
Do not promote the development snapshots to a stable baseline. Exact image
scans and full integration remain required for any replacement.

## Current baseline clarification

The phase candidates above record historical decisions. The curated Grafana
image and nine-service runtime passed the seven gates on merged main `aef11f3`
([run 46265419788](https://github.com/Mishkaaass/observability-platform/actions/runs/46265419788)).
Native Loki/Tempo plugins are still excluded. The current pinned images
remain subject to the same scan policy on every integration run.

## 2026-12-06 Collector replacement candidate

The Alloy image recorded above is historical. GHSA-vf52-ppm4-c35w blocks it
under the existing fixed-HIGH policy. The replacement builds a shell-free image
from the official OpenTelemetry Collector Contrib 0.166.0 release archives
(pinned SHA-256 in monitoring/collector/fetch_release.py), with the same pinned
Python builder used elsewhere. Four direct pinned monitoring images and all
five locally built runtime images are scanned before execution. The upstream
OTLP receiver module requests configgrpc/confighttp v1.72.0. Actual binary
scans and full integration remain mandatory. No scanner exception or mutable
runtime tag is used. See [collector maintenance](COLLECTOR_MAINTENANCE.md).

## Grafana security candidate (2026-12-06)

Runs 47646386342 and 47646444140 passed the pinned monitoring-image scan but
blocked the previously reviewed Grafana runtime on newly fixable Alpine
busybox/OpenSSL findings and OpenFGA CVE-2026-137181 (v1.18.3; fixed v1.23.0).
Grafana upstream merged the dependency fix on 2026-12-01 in
[856bcd8](https://github.com/grafana/grafana/commit/856bcd8b1120ba2044ca9365eda0aad6e30441fc).
The latest stable v13.3.2 still declares v1.18.3. The replacement is a
**development snapshot**, not a stable release, using the pinned official
[nightly full index](https://hub.docker.com/layers/grafana/grafana/nightly/images/sha256-7ee24525bc6d5096bf0fd8fc08531dcb5989d8ba65565ec7a8dae785ba416517)
(52f9946b...) solely as a plugin source and the official
[nightly distroless-slim index](https://hub.docker.com/layers/grafana/grafana/nightly-distroless-slim/images/sha256-c66174bec95192b924a1569cd793000320b61f5263c493c51b63b9c3fb66768a)
(8b42675f...) as the runtime. The full digests are in the Dockerfile.
The vendor image build is newer than the upstream fix; its actual binary
and the single retained Prometheus plugin must pass the unchanged Trivy gate.
No Alpine package or embedded authorization library exception is allowed.
A fresh disposable lab must prove Grafana datasource queries and all prior
exercises. Existing Grafana databases may migrate; back up the stopped volume
before upgrading. Prefer a fixed stable vendor image when available.

## 2026-12-18 security refresh — unverified candidates

New scans flagged fixable HIGH findings in Go binaries. The official registry indexes are updated in compose.yaml and monitoring/grafana/Dockerfile. Pinning is not signature verification or proof that the binaries are fixed. Historical scan results above do not certify the new candidates.

- [Prometheus main](https://hub.docker.com/layers/prom/prometheus/main/images/sha256-93857b55f3f526b84ab0164c2ef4b95a36a09a4eef375f4c1f869a0e3a2a9c01)
- [Alertmanager main](https://hub.docker.com/layers/prom/alertmanager/main/images/sha256-f63a6c29a782cf103a804444c6139f7671ffb9b5179e0ad443af1c0526ddb9a0)
- [Grafana full](https://hub.docker.com/layers/grafana/grafana/nightly/images/sha256-6ffb89e28c641450ff32dd4dc48dc70513534cb2efb61f8cd65e0dc2ee26e550) and [slim](https://hub.docker.com/layers/grafana/grafana/nightly-distroless-slim/images/sha256-4540ae93b165c76645dac223f462dd0b4a332b98e6aa0e01b16a3f0b6d59fefe), paired from the same vendor publication.
- [Tempo snapshot](https://hub.docker.com/layers/grafana/tempo/main-37461db-2565-1/images/sha256-07fd3358131992818484f6884de7e724424e5ace4068bf7b19ea0a11ca2daba7)
- [Loki 4.0.0-rc.7](https://github.com/grafana/loki/releases/tag/v4.0.0-rc.7) ([registry](https://hub.docker.com/layers/grafana/loki/4.0.0-rc.7/images/sha256-596df5704a02cc1fe2cbdc36354a22693a3b9a1f64598fd2fd4b74afa63c1fe1)): a major-version release candidate with the upstream Go security update, not a stable release. Use a fresh disposable lab with separate volumes; do not reuse existing Loki state. Prefer a compatible fixed stable release when available.
- [Collector Contrib 0.167.0](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.167.0): exact release-API archive sizes and SHA-256 digests are pinned in the fetcher.

All original vulnerability gates and full integration must pass before merging. Development builds are for the isolated educational lab, not production. Back up stopped Grafana data and do not downgrade migrated volumes in place.

## 2026-12-20 — Tempo source rebuild candidate

The exact Tempo image selected above fails Trivy on six fixable HIGH findings in Go 1.27.4. Instead of changing the application release series, the local build uses the same upstream source revision `37461dbe98ded4457ab01bcc3bbf476a588e1a51` and its committed vendor tree (x/net v0.64.0), with the official digest-pinned Go 1.27.5 toolchain. The build compiles without network access after fetching and verifying the exact commit, and checks the executable's embedded Go version and dependency metadata. The vendor image supplies only the existing user/group, certificates and data-directory layout, not its vulnerable binary. The final base is the same upstream distroless runtime family. The local Dockerfile and [corresponding upstream source](https://github.com/grafana/tempo/tree/37461dbe98ded4457ab01bcc3bbf476a588e1a51) are available; Tempo retains its AGPL-3.0 license. No custom Tempo image is published to a registry by this workflow.

The Compose contract still has nine services. CI scans all three direct pinned runtime images and six local runtime images; the locally rebuilt Tempo is included in the blocking aggregate before startup and must also pass the trace and full integration exercises. This is a candidate, not a verified fix until CI succeeds. Grafana's separately signed Prometheus plugin remains a blocking vendor dependency; no unsigned-plugin allowance or signature bypass is introduced.

## 2026-12-20 — supported Grafana core datasource candidate

The prior 13.4-family nightly candidate passed its Grafana server scan but failed on the separate Prometheus plugin binary. Grafana's [official datasource documentation](https://grafana.com/docs/grafana/latest/datasources/prometheus/#plugin-updates) explains that the datasource was split into a standalone plugin in 13.2. The 13.1 maintenance series retains the compiled-in datasource. Candidate: [Grafana 13.1.12](https://github.com/grafana/grafana/releases/tag/v13.1.12), [official distroless-slim index](https://hub.docker.com/layers/grafana/grafana/13.1.12-distroless-slim/images/sha256-b3aaae4d2c4e9203410367437b5b0a8cb95cd4dffd3c29774a54228283d7062d) (sha256:72f520ceb10f61bcc1f348a693a7334f1dc71dae74aff103d4318fa830f71e87). The core datasource is explicitly selected, preinstallation stays disabled, and no unsigned-plugin allowance is introduced. Do not modify or reuse signed plugin files. All existing dashboard provisioning, real Prometheus queries, image scanning and integration requirements remain in force.

This is a candidate until all gates pass. A switch from 13.3/13.4 to 13.1 must be tested with a fresh disposable lab and separate Grafana volume; do not downgrade a migrated existing database in place. Back up stopped state first, preserve the previous volume, and use a separate checkout/project where necessary. The older security findings and evidence above refer to historical images.

## 2026-12-20 — verified shared Grafana source build

The official 13.1.12 candidate above failed ten HIGH findings and was rejected.
The subsequent OSS maintenance source build uses upstream commit
`e63407660e05599dab9b5226842a47d8ce9af7f0`, Go 1.26.12, OpenFGA 1.23.0,
and x/net 0.65.0. Both remaining Tempo fixes were verified in the exact
embedded pseudo-version: [query limit](https://github.com/grafana/tempo/commit/650eb1985a0776789c8564122990f588a742356f)
and [S3 key redaction](https://github.com/grafana/tempo/commit/bb8ca663db34a0980c9758b40d918fda3b4dbec3).
The raw scanner still reports these two HIGH findings due to pseudo-version
matching. Their local fixed disposition applies only to the exact locked
Grafana binary and filesystem; there is no global CVE ignore. All unrelated
findings retain the original policy, and scanner errors block. See
[review rationale and corresponding source recipe](https://github.com/Mishkaaass/event-driven-platform/tree/226f8a85014c6826e16f800668bef4f475cc815d).

[Successful source verification, both real integrations and publication](https://github.com/Mishkaaass/event-driven-platform/actions/runs/50633125205).
The exact published public image is:

```text
ghcr.io/mishkaaass/event-driven-platform/grafana-core-lab@sha256:9d16fafa5d82315c9877710aa5c46e882cce46b3e254e00b59d636ddeb9946f6
```

This custom image is a Linux/amd64 lab candidate, not an official Grafana
release or production certification. On ARM hosts use a Linux/amd64 virtual
machine with x86 emulation; native arm64 has not been verified. Do not reuse
Grafana volumes migrated by newer releases or prior Loki/Kafka release series.
Use fresh isolated lab volumes, preserve the old checkout, and stop it normally.
Prefer a compatible verified official image when one is available.

## Stable-source candidate

The candidate replaces three direct development/RC image references and the Tempo development-source build with stable-tag source rebuilds. See [exact source, build and acceptance boundaries](STABLE_SOURCE_CANDIDATE.md). The historical successful scans above do not certify these new binaries.
