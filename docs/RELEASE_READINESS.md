# Release readiness — security and reproducible evidence

The target is a portfolio-grade **local training lab**, not production
certification. Do not call this a stable release before the remaining gates
have been independently verified. No vulnerability exception was introduced.

## Verified engineering phases

| Phase | CI evidence |
| --- | --- |
| Metrics and alerting | [PR 5](https://github.com/Mishkaaass/observability-platform/pull/5) |
| Centralized logging | [Run 46251451379](https://github.com/Mishkaaass/observability-platform/actions/runs/46251451379) |
| Distributed tracing | [Run 46252313899](https://github.com/Mishkaaass/observability-platform/actions/runs/46252313899) |
| SLO and budget | [Run 46252501808](https://github.com/Mishkaaass/observability-platform/actions/runs/46252501808) |
| Engineering Lab | [Run 46253872172](https://github.com/Mishkaaass/observability-platform/actions/runs/46253872172) — seven gates passed |
| Final hardening and dependency consolidation | [Main run 46254949740](https://github.com/Mishkaaass/observability-platform/actions/runs/46254949740) — seven gates passed |
| Unified Control Center | [Main run 46258040488](https://github.com/Mishkaaass/observability-platform/actions/runs/46258040488) — seven gates passed |
| Responsive Control Center redesign | [Main run 46259496156](https://github.com/Mishkaaass/observability-platform/actions/runs/46259496156) — seven gates passed |
| Dedicated tool navigation and CLI traffic | [PR #15](https://github.com/Mishkaaass/observability-platform/pull/15) — seven gates passed |
| Interactive live traffic and in-place refresh | [Main run 46265419788](https://github.com/Mishkaaass/observability-platform/actions/runs/46265419788) — seven gates passed |

Each link refers to a particular revision, not proof of every later commit.
The candidate must pass all seven gates on its own revision. A real browser
test of quiz navigation is added separately from live telemetry integration.

## Deployment boundary

The Compose policy checker reads the actual resolved Compose configuration
before CI starts a container. It requires the known nine services,
loopback-only public interfaces, the exact mount allowlist, non-root users,
read-only roots, dropped capabilities, memory/PID limits, pinned upstream
images, trace-network isolation and bounded Docker logs. The checker
is deliberately repository-specific, not a general Compose security scanner.
Regression tests exercise unsafe ports and mounts. Trivy and actual runtime
integration remain separate requirements.

To inspect your own lab without starting containers:

```bash
docker compose config --format json | python3 scripts/verify-compose-policy.py
```

This command is a local configuration check, not proof of a trusted engine.
On Windows use a compatible Python invocation, or run the command in WSL.

## Supply-chain review, 2026-11-29

Upstream release source review:

| Component | Stable tag reviewed | x/net source dependency |
| --- | --- | --- |
| Prometheus | [v3.16.0](https://github.com/prometheus/prometheus/blob/v3.16.0/go.mod) | v0.61.0 |
| Alertmanager | [v0.35.1](https://github.com/prometheus/alertmanager/blob/v0.35.1/go.mod) | v0.61.0 |
| Tempo | [v3.1.1](https://github.com/grafana/tempo/blob/v3.1.1/go.mod) | v0.60.0 |

The earlier image review identified the fix threshold v0.62.0 for
CVE-2026-78661. These reviewed stable tags do not demonstrate that fix at
source level. This is not a fresh image vulnerability scan and does not rule
out all future stable tags. Keep the existing pinned, scanned development
snapshots for the educational candidate; do not replace them blindly.
Recheck upstream releases and resolve exact registry digests, then run the
same Trivy policy and the complete integration suite before any replacement.

Native Grafana Loki/Tempo plugins remain excluded after blocking findings.
Loki and Tempo themselves are real running stores, accessed via Studio.
Do not add a vulnerability waiver or disable any test to restore a plugin.

## Local acceptance — 2026-11-29

The owner supplied terminal output from a fresh Linux checkout, followed by
an in-place Studio-only update. This is reported local evidence, not a
separately witnessed audit or a screenshot of the browser.

| Verification | Result | Revision |
| --- | --- | --- |
| Nine services built and started; five initial health checks | PASS | `8a747997` |
| 30 healthy, 30 slow and 30 failing HTTP requests; metrics, logs and SLO | PASS | `8a747997` |
| Three real orders, four linked spans each and matching Loki events | PASS | `8a747997` |
| Controlled service stop, four incident checks, restart and four recovery checks | PASS | `8a747997` |
| Compose safety contract, Studio-only rebuild, fresh traffic, SLO and tracing | PASS | `11d1ebe` Studio on existing lab |
| Real Grafana range data and unified log-to-trace/learning view | PASS | `11d1ebe` Studio on existing lab |

See [PR #11](https://github.com/Mishkaaass/observability-platform/pull/11) and
[its main CI run](https://github.com/Mishkaaass/observability-platform/actions/runs/46258040488).
The CI run builds the complete stack from the merged source. The local update
preserved the existing monitoring volumes and did not rebuild every service.
The owner recovered the workload and left the lab running; safe shutdown and
manual visual walkthrough are still reviewer actions, not claimed evidence.

## Repository and supply-chain acceptance

At the functional acceptance revision `11d1ebe`, main was protected and no PRs
were open. The active ruleset required all seven GitHub Actions checks, PRs,
up-to-date branches, no deletion or force-push, and no bypass actors. It does
not require an independent reviewer approval (solo portfolio). Optional CD was
skipped; no GHCR publication is claimed.

The hardening review [PR #10](https://github.com/Mishkaaass/observability-platform/pull/10)
recorded 53 HIGH package findings without available fixes in the Python base
scan, and no CRITICAL findings in that scan. This is residual risk, not a claim
that the findings are non-exploitable or that every image is vulnerability-free.
The gate blocks CRITICAL and fixable HIGH findings and reports unfixed HIGH.

## Remaining release gates

- Replace the three temporary development snapshots with verified stable
  images before declaring the planned stable baseline. Resolve exact digests
  and repeat all scans and live integration; never waive findings.
- Review current scanner reports and re-evaluate unfixed HIGH findings on any
  image change. No production authentication or security certification claim.
- Independently verify Windows and macOS/Apple silicon runtime behavior before
  representing those platforms as tested. Linux is the verified reference.
- Optional GHCR publication has not been enabled or verified. Do not publish a
  stable release automatically from a learning or diagnostic run.

Residual risks include trusted local viewers without production auth,
best-effort telemetry, single-node storage, retention not being a hard disk
quota, and no external alert delivery. See [SECURITY.md](../SECURITY.md).

## Dependabot consolidation

PRs #1–#4 each passed the seven-gate CI on their earlier branch heads. Their
patches were reviewed and applied together on the hardening candidate: pinned
Buildx action 4.4.1, build-push action 7.4.0, pytest 9.2.0 and Uvicorn 0.54.0.
The newer build-push action includes a workflow-command injection mitigation.
The old successful CI does not prove the combined updates or optional CD.
The combined candidate passed all seven gates in [PR #10](https://github.com/Mishkaaass/observability-platform/pull/10).
The exact versions and action SHAs were verified in merged main `8a747997`.
PRs #1–#4 were then closed as superseded, not individually merged. The optional
CD job remained skipped.

## Visual review

The owner supplied a screenshot of the redesigned Overview on the local Linux
lab, showing the sidebar, current reliability values and real metric graphs.
This confirms that the Overview rendered on the user's machine; it is not
independent visual certification of every screen or operating system.

The README preview is a real Chromium capture of the redesigned Control Center
with illustrative test fixtures, not the owner's private desktop or operational
measurements. It was captured in the browser job for PR #15. For an optional
regeneration on the development machine, set `RUN_BROWSER_SECURITY=1` and
`CAPTURE_PREVIEW=1` when running `tests/test_studio_browser.py` with pytest and
its documented browser dependencies. CI does not publish repository changes.

## Verified baseline before reviewer finalization

Main `aef11f3` passed the seven required gates in run 46265419788. PR #16
verified actual 200/503 session responses, increasing Prometheus counter,
fresh Loki log, four Tempo spans, active burn alert and stopped traffic.
The owner reported an idle local counter (306 to 306) before installing
that version, followed by a terminal closure during a later update attempt.
The cause of the closure is not established; no successful latest local
acceptance is claimed. The final reviewer candidate needs its own CI and
local acceptance evidence. Older passes do not certify later revisions.

The updated reviewer preview (`docs/assets/reviewer-final.jpg`) was captured
from the actual Chromium browser regression on PR #17, run 46266549552.
It uses explicitly illustrative fixture values, not live operational telemetry.
Regenerate the current preview with the optional CAPTURE_PREVIEW flag.

## Presentation-only redesign

The user reported successful local doctor, Studio-only update and end-to-end
verify on main `45abe76`: all nine services running, actual 200/503 responses,
increasing Prometheus counter, fresh Loki log, linked Tempo spans, burn alert,
and no further responses after Stop. PR #18 changes presentation and browser
regressions only; no telemetry, session, Compose, image or security-policy
change. Its current README preview (`docs/assets/control-center-dark.jpg`)
is an actual Chromium capture with illustrative fixture values from run
46268282368, not live operational measurements. The earlier preview remains
historical evidence. Final CI on the new revision is required before merge.

## Verified delivery baseline and responsive control follow-up

On main `a3ef9f9`, the owner reported successful Studio-only update and all
five live health checks. [Run 46269317798](https://github.com/Mishkaaass/observability-platform/actions/runs/46269317798)
passed all seven required gates and the optional application-image publication
with SBOM and provenance. The exact tested and promoted candidate was
`ghcr.io/mishkaaass/observability-platform@sha256:9523c49af157f848e67964d420c39f628804b0951e1d702767f317aa53600ec9`.
The scan reported 53 unfixed HIGH findings and zero CRITICAL findings in its
Debian package scan. This is verified delivery, not a production release.

PR #19 addresses the owner's subsequent feedback on switching scenarios and
presentation. One worker applies a bounded pending change after its current
request. Session response counts are read independently of chart refresh;
the existing rolling SLO and alert rules are unchanged. The light workspace
preview (`docs/assets/control-center-light.jpg`) was captured by actual
Chromium with illustrative fixture values in run 46271329120. The new revision
requires its own passing CI/CD and local acceptance. The older image digest
above does not certify this revision.

## On-call lab pre-release gate

The new on-call exercise must pass the existing seven gates, the live Compose
verification (including actual warning receipt, diagnosis, repair and recovery),
and the existing exact-image CD scan. Only then may the versioned teaching-lab
pre-release be created. This does not certify a production deployment.

## Collector security maintenance gate

The vendor Collector binary is a candidate until the exact archive digest,
final runtime image scan, real log delivery, linked traces, alerting and full
on-call recovery pass on the maintenance revision. Earlier Alloy verification
is historical; it does not certify the new runtime.

All five built runtime images now receive an individual scan result in CI.
A failure in any of them prevents the stack from starting. Grafana's
new official development snapshot must pass the same policy and real
Prometheus query before the maintenance PR is eligible to merge.

## 2026-12-20 stable-source candidate

See [stable-source candidate](STABLE_SOURCE_CANDIDATE.md) for the owner-reported failed stable image audit and the proposed source rebuilds. This is a candidate and does not supersede the remaining release gates. Do not promote until the exact runtime scans and integration pass.
