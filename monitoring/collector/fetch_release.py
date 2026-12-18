"""Fetch a fixed official Collector release archive and verify its bytes."""

import hashlib
import shutil
import sys
import tarfile
from pathlib import Path
from urllib.request import urlopen

VERSION = "0.167.0"
ASSETS = {
    "amd64": (
        115536258,
        "d18d46290e760f6bdd3bed1a5d867e3431609532f429976d70082f37418872b8",
    ),
    "arm64": (
        104339789,
        "2d5c09d39b8bfb3d5d86c6d5646388ffbd59c08262129e1efa0e24a969ee14ad",
    ),
}
ROOT = "https://github.com/open-telemetry/opentelemetry-collector-releases"


def fetch(arch):
    expected_size, expected_hash = ASSETS[arch]
    filename = f"otelcol-contrib_{VERSION}_linux_{arch}.tar.gz"
    archive = Path("/tmp") / filename
    digest = hashlib.sha256()
    received = 0
    url = f"{ROOT}/releases/download/v{VERSION}/{filename}"
    with urlopen(url, timeout=60) as response, archive.open("wb") as handle:
        while chunk := response.read(1024 * 1024):
            received += len(chunk)
            if received > expected_size:
                raise ValueError("Unexpected archive size")
            digest.update(chunk)
            handle.write(chunk)
    if received != expected_size or digest.hexdigest() != expected_hash:
        raise ValueError("Collector archive integrity verification failed")
    output = Path("/out")
    output.mkdir(exist_ok=True)
    with tarfile.open(archive, "r:gz") as bundle:
        matches = [
            item for item in bundle if item.name.removeprefix("./") == "otelcol-contrib"
        ]
        if (
            len(matches) != 1
            or not matches[0].isfile()
            or not 0 < matches[0].size < 500_000_000
        ):
            raise ValueError("Unexpected release archive content")
        stream = bundle.extractfile(matches[0])
        if stream is None:
            raise ValueError("Missing Collector executable")
        with stream, (output / "otelcol-contrib").open("wb") as handle:
            shutil.copyfileobj(stream, handle)
    (output / "otelcol-contrib").chmod(0o755)
    print(f"Verified official Collector {VERSION} for {arch}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ASSETS:
        raise SystemExit("Supported Linux architectures: amd64, arm64")
    fetch(sys.argv[1])
