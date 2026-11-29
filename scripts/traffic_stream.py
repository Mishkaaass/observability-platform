#!/usr/bin/env python3
"""Generate bounded, real local order traffic until the deadline or Ctrl+C."""

import argparse
import http.client
import time

PATTERNS = {
    "healthy": ("healthy",),
    "mixed": (
        "healthy",
        "healthy",
        "slow",
        "healthy",
        "failure",
        "healthy",
        "healthy",
        "slow",
        "healthy",
        "healthy",
    ),
    "incident": ("failure", "healthy", "failure", "slow"),
}
EXPECTED = {"healthy": 200, "slow": 200, "failure": 503}


def request(path):
    connection = http.client.HTTPConnection("127.0.0.1", 18000, timeout=5)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        response.read(4096)
        return response.status
    finally:
        connection.close()


def stream(mode, seconds):
    if request("/ready") != 200:
        raise RuntimeError("Local Orders API is not ready")
    pattern = PATTERNS[mode]
    deadline = time.monotonic() + seconds
    count = 0
    print(f"Local {mode} traffic, up to {seconds}s. Ctrl+C stops.", flush=True)
    while time.monotonic() < deadline:
        kind = pattern[count % len(pattern)]
        status = request("/lab/order/" + kind)
        if status != EXPECTED[kind]:
            raise RuntimeError(f"Unexpected HTTP {status}; stopped traffic")
        count += 1
        print(f"{count:04d}  {kind:8s}  HTTP {status}", flush=True)
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(1, remaining))
    print(f"[PASS] {count} real local orders; session complete", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=PATTERNS)
    parser.add_argument("--seconds", type=int, default=600)
    args = parser.parse_args()
    if not 5 <= args.seconds <= 1800:
        parser.error("seconds must be between 5 and 1800")
    try:
        stream(args.mode, args.seconds)
    except KeyboardInterrupt:
        print("\nTraffic stopped by user.", flush=True)
    except (OSError, RuntimeError, http.client.HTTPException) as exc:
        raise SystemExit(f"[STOP] {exc}. Check the local lab.") from None


if __name__ == "__main__":
    main()
