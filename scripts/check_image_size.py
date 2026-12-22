#!/usr/bin/env python3
"""Fail-closed compressed OCI image size gate (<30 MiB default)."""

import argparse
import os
import subprocess
import sys
import zlib

DEFAULT_MAX_MB = 30.0


def measure_compressed_image_bytes(image_ref: str, *, popen=subprocess.Popen) -> int:
    """Export image via `docker save` and stream through gzip (zlib) to measure compressed size."""
    proc = popen(
        ["docker", "save", image_ref],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdout is not None
    assert proc.stderr is not None

    compressed_total = 0
    compressor = zlib.compressobj(level=6, method=zlib.DEFLATED, wbits=16 + zlib.MAX_WBITS)
    while True:
        chunk = proc.stdout.read(65536)
        if not chunk:
            break
        compressed_total += len(compressor.compress(chunk))
    compressed_total += len(compressor.flush())

    stderr_output = proc.stderr.read().decode("utf-8", errors="replace")
    return_code = proc.wait()
    if return_code != 0:
        raise RuntimeError(f"docker save failed for {image_ref!r}: {stderr_output.strip()}")
    return compressed_total


def evaluate_size_budget(size_bytes: int, max_mb: float = DEFAULT_MAX_MB) -> tuple[bool, float]:
    size_mb = size_bytes / (1024 * 1024)
    return size_mb < max_mb, size_mb


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify compressed container image size budget.")
    parser.add_argument("image", help="Local Docker image reference to measure.")
    parser.add_argument(
        "--max-mb",
        type=float,
        default=DEFAULT_MAX_MB,
        help="Maximum allowed compressed size in MiB (default: 30.0).",
    )
    args = parser.parse_args(argv)

    size_bytes = measure_compressed_image_bytes(args.image)
    passed, size_mb = evaluate_size_budget(size_bytes, max_mb=args.max_mb)
    status = "PASS" if passed else "FAIL"
    msg = f"[{status}] {args.image}: compressed size = {size_mb:.2f} MiB (limit: < {args.max_mb:.2f} MiB)"
    print(msg)
    if os.getenv("GITHUB_ACTIONS") == "true":
        level = "notice" if passed else "error"
        print(f"::{level} title=Image Size Gate::{msg}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
