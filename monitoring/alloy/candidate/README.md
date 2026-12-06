# Alloy security candidate — not a release

The current official Alloy v1.22.0 image and upstream main still contain the
affected OpenTelemetry configuration modules. The existing required Container
security job must remain blocked until a verified replacement is selected.

This isolated, read-only-permissions CI experiment builds Alloy from the exact
upstream v1.22.0 source commit (3e1d273630813f778e360861019193863ab91b2e),
using the vendor-pinned build and runtime images. It requests configgrpc and
confighttp v1.71.0 in both Go modules, verifies Go checksums, and checks the
compiled binary's dependency metadata. The complete resulting image is subject
to the unchanged Trivy policy before any configuration validation. No advisory
is ignored. The build may be resource-intensive and may reveal dependency
incompatibilities; it is intentionally not part of the learner's default start.

The candidate is unofficial, not yet verified, and is not published or used by
Compose. Do not merge the maintenance PR solely because this diagnostic passes.
Before switching the runtime, review the resolved module graph and license,
select an immutable scanned image, update the image-source documentation,
then rerun all seven protected gates, including full log/trace/on-call recovery
integration and exact-image publication. Prefer a verified official fixed
release when available. Upstream tracking: grafana/alloy#7857, #7858, #7859,
#7860; GHSA-vf52-ppm4-c35w.

Until remediation is verified, keep the existing lab isolated on localhost
and stop unused services. Do not expose the collector to untrusted traffic.

## Candidate build iteration 2

Run 47642835749 downloaded the requested fixed modules but the read-only
compile stopped because upgraded transitive dependencies lacked go.sum entries.
Resolve the exact tagged collector package graph with normal Go checksum
authentication before compilation; verify downloaded modules and retain the
resolved module graph and changes to upstream module manifests for review.
The compilation itself remains read-only and the final binary must still
contain the exact fixed versions. No checksum or vulnerability verification
is disabled. This is a candidate, not a verified security release.
