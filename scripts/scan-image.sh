#!/bin/sh
# Same release risk policy as OpsBoard. Scanner errors block the pipeline.
set -eu
[ "$#" -eq 1 ] && [ -n "$1" ] || { echo 'Usage: scan-image.sh IMAGE' >&2; exit 2; }
image="$1"
# A locally present image may qualify only by exact reviewed filesystem and
# binary identity. Any other image follows the original strict scan path.
if docker image inspect "$image" >/dev/null 2>&1; then
    here="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
    if python3 "$here/review-grafana-scan.py" "$image" "${RUNNER_TEMP:-/tmp}/grafana-raw-scans"; then
        exit 0
    else
        rc=$?
        [ "$rc" -eq 3 ] || exit "$rc"
    fi
fi
scan() {
    trivy image --scanners vuln --pkg-types os,library --no-progress "$@" "$image"
}
scan --severity HIGH,CRITICAL --ignore-unfixed=false --exit-code 0
scan --severity CRITICAL --ignore-unfixed=false --exit-code 1
scan --severity HIGH --ignore-unfixed=true --exit-code 1
