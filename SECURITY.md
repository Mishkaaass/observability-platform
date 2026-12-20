# Security model

This is a disposable, single-machine education lab. Never point it at company or
production endpoints. The API is stateless and intentionally small; the published
image has the simulated incidents disabled unless explicitly enabled. The traffic
script has a fixed localhost target, capped request count, sequential requests and
bounded timeout. Metrics labels are a finite route/status set; structured workload
logs do not contain request bodies, query strings, auth headers or credentials.

The Docker images are digest-pinned to reviewed registry references. All exposed
ports bind to 127.0.0.1. There are no host Docker socket mounts, privileged
containers, host networks, or cloud credentials. The app and monitoring containers
run with dropped capabilities, non-root users, read-only root filesystems and
bounded memory/process counts. Named data volumes persist until explicitly removed.
This is not an air gap: Docker's local bridge can permit outbound access. Never
mount production data or connect the stack to a production network.

Grafana is a local anonymous Viewer, not an authenticated public dashboard. The
Prometheus/Alertmanager web APIs are local and not authentication-hardened; anyone
with access to the lab's host loopback can inspect or interact with them. Do not
forward ports to other machines. There is no external alert integration. The local
viewer is not a privilege boundary against administrators of the host or Docker.

## Centralized log boundary

Only the app can write its dedicated workload log volume. Alloy runs non-root
with the app's read group and a read-only mount; it has no Docker socket, host
log directory or credentials. The collector forwards to a single internal Loki
endpoint. Both services have no published host ports. Grafana's allowlist permits only Prometheus. SRE Studio provides fixed bounded queries to Loki with sanitized response fields; no arbitrary proxy. The verified shared Grafana 13.1 OSS source build uses its original built-in Prometheus datasource, with external preinstallation disabled. The entire final image is scanned before execution. Never reuse a migrated newer Grafana database with the older maintenance series. The entire stack is
a trusted local educational environment, not a multi-tenant access boundary.

Log fields are fixed, with event timestamps in UTC. Raw request bodies,
query parameters, user identifiers and authentication headers are never added
to workload logs. Only bounded static labels are indexed. The app enables
file logging only in lab Compose and rotates at 256 KiB with three backups.
Docker's local logging driver has a separate 10 MB/two-file policy per service.
Loki's configured 24h retention and ingestion limits do not guarantee an
absolute disk bound, and file rotation or a collector outage can lose events.
Do not use this lab for sensitive or production logs.

## CI/CD

SHA-pinned actions, read-only CI permissions, Gitleaks, pip-audit, Ruff, Bandit,
Trivy, browser testing and isolated ZAP scans are inherited from the template.
ZAP tests the sample stateless JSON API on a disposable internal-network container,
not arbitrary endpoints or external services. Third-party monitoring images also
undergo Trivy scans: all CRITICAL and fixable HIGH findings block; unfixed HIGH
findings are reported and require review. Scanner errors block. A green check
proves only the stated policy, not absence of vulnerabilities. The current Prometheus, Alertmanager and Tempo images are digest-pinned upstream development snapshots chosen because the stable versions failed the gate. This is a documented temporary lab choice, not a production approval; see [image review](docs/IMAGE_SOURCES.md). Dependabot proposes
updates; each must be reviewed. No unverified or skipped gate enables CD.

The CD job publishes only a candidate workload image, scans/smokes the exact
registry digest with the same policy, verifies current protected main, then tags
the approved digest. Buildx SBOM/provenance are attestations, not a signature or
production certification. There is no automatic deployment. Each repo needs its
own ruleset and publication opt-in; these settings are not inherited by copying
Git files.

No public release until real CI/CD and local demo evidence have been reviewed.
Report vulnerabilities privately to the repository owner; do not post credentials
or raw sensitive logs in issues.

## Trace viewer candidate

Inventory and Tempo have no host ports. Trace lookup accepts only a nonzero 32-hex ID and a fixed internal endpoint; responses contain only the known operations, identifiers, durations and status. Raw attributes are excluded. No arbitrary network target or indexed trace ID.

## Studio overview boundary

The overview uses only fixed internal Prometheus and Alertmanager GET requests,
three-second socket timeouts and 256 KB response limits. It returns allowlisted
numeric metrics and known active lab alert names, not raw labels or annotations.
No command execution, arbitrary queries, user-selected destinations or alert
mutations. A backend error returns a partial snapshot with HTTP 503, not a
healthy empty result. This remains a trusted local lab, not a tenant boundary.

## Engineering Lab

Learning routes are read-only. They render fixed commands and answer choices,
never invoke a shell, accept a user-supplied destination or mutate containers.
Evidence uses the existing bounded backend queries. Quiz inputs select known
questions and choices; invalid values are rejected. No score or user identity
is stored. A passing evidence check is a snapshot, not a signed attestation.

## Resolved Compose safety contract

CI verifies the exact service, port, network and mount topology before runtime.
All nine services declare a non-root user explicitly. The checker does not
replace Trivy, image inspection, live integration or the trusted-host boundary.
See [release readiness](docs/RELEASE_READINESS.md) for unresolved supply-chain
and platform verification requirements.

## Unified Control Center

The hub renders bounded read-only data from the existing local stores and a
fixed Grafana datasource range query (six allowlisted series, five minutes,
five-second steps, 256 KB response cap). It uses no generic proxy, arbitrary
PromQL, iframe, inline script, Docker access or new port. Links select only
known filters, quiz choices, missions and validated trace IDs. Values from
backends are sanitized or encoded before HTML rendering. Missing series and
backend failures are distinct from zero. Native tool links retain the
original local-only trust boundary. The page is a refreshed snapshot, not
an automatic streaming dashboard.

## Continuous local exercises

The local UI explicitly starts one bounded traffic session with a fixed internal
Orders endpoint and three allowlisted patterns. The worker is sequential, pauses
between requests, times out requests, stops on unexpected status or transport
failure, and stops scheduling after at most 30 minutes. Its counters are actual HTTP
responses, not synthesized telemetry. A process restart ends the session.
The CLI stream is a separate alternative and should not run concurrently.

Only the hub permits same-origin form submission. The single POST control route
validates origin/fetch metadata, a random process token, bounded form size and
allowlisted parameters. All other viewer routes keep form submission disabled.
GET routes never start or stop sessions. No arbitrary request forwarding,
Docker access, script execution, extra service or new port is introduced.
This is a loopback-only lab, not multi-user authorization.

Live refresh is optional and fetches only the same-origin bounded telemetry
view. The hub alone allows its static local script and same-origin fetch under
CSP; there is no inline script, external script or eval. The script replaces
only designated server-rendered sections and never executes returned code.
Prometheus direct chart queries use the same fixed allowlist as Grafana.
The host incident helper requires a trusted local context, validates the exact
existing container's checkout and port, and refuses endpoint overrides. Linux
sudo is an explicit user option, not automatic privilege escalation. Stop
traffic before the outage exercise; recovery is best effort after interruption.

## Reviewer launcher and tool catalog

The launcher requires a virtual environment and non-root user. It selects the
trusted local Docker context (or authorized Linux sudo), resolves the explicit
Compose file, checks the repository-specific policy, and verifies existing
container checkout labels and expected named-resource ownership before acting.
It checks available resources before builds and serializes Compose operations.
Stop preserves volumes. These are accidental-misuse guards, not guarantees
against concurrent administrators, a compromised daemon or resource exhaustion.
The browser has no access to the launcher. The Grafana catalog reads two fixed
UIDs and compares expected panel metadata; Prometheus reads the fixed workload
target and allowlisted queries. Metadata presence is not a security scan or
proof of every panel's runtime; real datasource integration is tested separately.
The browser session must be stopped before a host-side outage. The CLI stream
must also be stopped by the operator; it is not managed by the browser.

## Direct scenario selection

The same validated POST form controls a single worker. The controller queues
at most one change and applies it between requests; Stop cancels a pending
change. Duplicate active selections and overlapping changes are rejected.
The optional JSON response uses the same origin, token, size and allowlist
checks as HTML form submission. Fast polling is read-only and fixed to the
same origin. No new credentials, external destination or concurrency in
synthetic orders. Session counters reset on a switch, not Prometheus history.


## Exact Grafana fixed-status review

The shared source build passed both integration suites in run 50633125205.
The two specific Tempo findings are reviewed as already fixed in the exact
embedded revision; the raw scan reports are retained. This local review is
bound to the published binary digest, full filesystem layers, upstream
revision, module version, severity and advisory IDs. Any other unresolved
blocking finding or scan failure remains blocking. No unsigned-plugin
allowance or global CVE exclusion is used. See [image sources](docs/IMAGE_SOURCES.md).
