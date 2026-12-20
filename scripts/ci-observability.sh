#!/usr/bin/env bash
# Mutations are restricted to a fresh project on a disposable GitHub CI runner.
set -Eeuo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]]
[[ "${GITHUB_RUN_ID:-}" =~ ^[0-9]+$ && "${GITHUB_RUN_ATTEMPT:-}" =~ ^[0-9]+$ ]]
export COMPOSE_PROJECT_NAME="obs-ci-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
[[ -z "$(docker compose ps -aq)" ]] || { echo 'Existing lab; refusing cleanup'; exit 2; }
cleanup() {
  rc=$?
  trap - EXIT
  if (( rc != 0 )); then
    echo '==== Disposable synthetic lab diagnostic (no external data) ===='
    docker compose ps -a || true
    docker compose logs --no-color --tail=60 prometheus alertmanager loki alloy grafana starter studio inventory tempo || true
  fi
  docker compose down -v --remove-orphans || {
    if (( rc == 0 )); then rc=1; fi
  }
  exit "$rc"
}
trap cleanup EXIT
python3 -m venv .venv
.venv/bin/python scripts/lab.py doctor
docker compose config --quiet
# Validate the actual CLI flag combinations before expensive image builds.
# `run` supports --pull never (and opt-in --build), not --no-build.
docker compose run --rm --no-deps --pull never --entrypoint /bin/promtool --help >/dev/null
docker compose up -d --no-build --pull never --help >/dev/null
docker compose exec -T --help >/dev/null
# Build and scan each runtime independently so a build failure cannot hide
# other scan results. No runtime starts unless every build and scan succeeds.
failed=0
services=(starter studio grafana inventory alloy prometheus alertmanager loki tempo)
declare -A scanned_images=()
for service in "${services[@]}"; do
  echo "Building exact candidate for service: $service"
  if ! docker compose --parallel 1 build "$service"; then
    failed=1
    echo "[FAIL] Runtime build: $service"
    continue
  fi
  echo "Checking exact locally built image for service: $service"
  if ! image="$(docker image inspect "$COMPOSE_PROJECT_NAME-$service" --format '{{.Id}}')" ||
     [[ -z "$image" ]] || ! sh scripts/scan-image.sh "$image"; then
    failed=1
    echo "[FAIL] Runtime scan: $service"
  else
    scanned_images["$service"]="$image"
    echo "[PASS] Runtime scan: $service"
  fi
done
test "$failed" -eq 0
# Guard all subsequent commands against accidentally using rebuilt or pulled images.
assert_scanned_images() {
  local service current
  for service in "${services[@]}"; do
    current="$(docker image inspect "$COMPOSE_PROJECT_NAME-$service" --format '{{.Id}}')"
    [[ "$current" == "${scanned_images[$service]}" ]] || {
      echo "[FAIL] Image identity changed: $service" >&2; return 1;
    }
  done
}
assert_scanned_images
docker compose run --rm --no-deps --pull never --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
docker compose run --rm --no-deps --pull never --entrypoint /bin/promtool prometheus test rules /etc/prometheus/rules-test.yml
docker compose run --rm --no-deps --pull never --entrypoint /bin/amtool alertmanager check-config /etc/alertmanager/alertmanager.yml
docker compose run --rm --no-deps --pull never loki -config.file=/etc/loki/local-config.yaml -verify-config=true
docker compose run --rm --no-deps --pull never alloy validate --config=/etc/otelcol/config.yaml
assert_scanned_images
docker compose up -d --no-build --pull never
# Check the actual containers, not only the local image tags.
assert_scanned_images
for service in "${services[@]}"; do
  container="$(docker compose ps -a -q "$service")"
  [[ -n "$container" && "$container" != *.venv/bin/python scripts/lab.py check
python3 scripts/integration-observability.py slo-empty
python3 scripts/traffic_stream.py healthy --seconds 12
python3 scripts/generate_traffic.py healthy --count 12
python3 scripts/integration-observability.py slo-healthy
python3 scripts/verify-live-session.py
python3 scripts/generate_traffic.py failure --count 12
python3 scripts/generate_traffic.py slow --count 6
python3 scripts/integration-observability.py metrics
python3 scripts/integration-observability.py slo-burn
# The vendor binary has a shell-free runtime. The workload file and its
# actual delivery to Loki are independently checked below.
docker compose exec -T alloy /otelcol-contrib --version
docker compose exec -T starter python3 - < scripts/verify-log-hops.py
python3 scripts/integration-observability.py logs
python3 scripts/verify-traces.py
python3 scripts/verify-hub.py
python3 scripts/verify-oncall.py
python3 scripts/incident_drill.py down
python3 scripts/incident_drill.py recover
\n'* ]]
  [[ "$(docker inspect --format '{{.Image}}' "$container")" == "${scanned_images[$service]}" ]] || {
    echo "[FAIL] Container image differs from scanned image: $service" >&2; exit 1;
  }
  echo "[PASS] Running candidate image identity: $service"
done
.venv/bin/python scripts/lab.py check
python3 scripts/integration-observability.py slo-empty
python3 scripts/traffic_stream.py healthy --seconds 12
python3 scripts/generate_traffic.py healthy --count 12
python3 scripts/integration-observability.py slo-healthy
python3 scripts/verify-live-session.py
python3 scripts/generate_traffic.py failure --count 12
python3 scripts/generate_traffic.py slow --count 6
python3 scripts/integration-observability.py metrics
python3 scripts/integration-observability.py slo-burn
# The vendor binary has a shell-free runtime. The workload file and its
# actual delivery to Loki are independently checked below.
docker compose exec -T alloy /otelcol-contrib --version
docker compose exec -T starter python3 - < scripts/verify-log-hops.py
python3 scripts/integration-observability.py logs
python3 scripts/verify-traces.py
python3 scripts/verify-hub.py
python3 scripts/verify-oncall.py
python3 scripts/incident_drill.py down
python3 scripts/incident_drill.py recover
