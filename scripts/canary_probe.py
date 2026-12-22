#!/usr/bin/env python3
"""Aurora Serverless v2 warm-up probe and 5-minute synthetic canary SLO evaluator."""

import argparse
from dataclasses import dataclass
import math
import os
import sys
import time
from typing import Callable
import urllib.error
import urllib.request


@dataclass(frozen=True)
class ProbeSummary:
    total_requests: int
    error_count: int
    error_rate: float
    p99_latency_ms: float
    passed: bool
    reason: str


def default_http_probe(url: str, timeout: float = 5.0) -> tuple[int, float]:
    """Perform a single HTTP GET and return (status_code, latency_ms)."""
    start = time.monotonic()
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
            status_code = resp.status
    except urllib.error.HTTPError as exc:
        status_code = exc.code
    except Exception:  # noqa: BLE001
        status_code = 599
    latency_ms = (time.monotonic() - start) * 1000.0
    return status_code, latency_ms


def calculate_p99(latencies_ms: list[float]) -> float:
    """Compute nearest-rank p99 latency in milliseconds."""
    if not latencies_ms:
        return 0.0
    ordered = sorted(latencies_ms)
    index = max(0, min(len(ordered) - 1, math.ceil(0.99 * len(ordered)) - 1))
    return ordered[index]


def warmup_readyz(
    base_url: str,
    *,
    timeout_seconds: float = 90.0,
    interval_seconds: float = 3.0,
    probe_fn: Callable[[str, float], tuple[int, float]] = default_http_probe,
    sleep_fn: Callable[[float], None] = time.sleep,
    clock_fn: Callable[[], float] = time.monotonic,
) -> bool:
    """Poll /readyz until Aurora Serverless v2 resumes from 0 ACU and returns HTTP 200."""
    url = base_url.rstrip("/") + "/readyz"
    deadline = clock_fn() + timeout_seconds
    attempt = 0
    while True:
        attempt += 1
        status_code, latency_ms = probe_fn(url, 5.0)
        if status_code == 200:
            print(f"[warmup] /readyz ready on attempt {attempt} ({latency_ms:.1f} ms)")
            return True
        if clock_fn() >= deadline:
            print(
                f"[FAIL] /readyz did not become ready within {timeout_seconds:.0f}s "
                f"(last status: {status_code})",
                file=sys.stderr,
            )
            return False
        sleep_fn(interval_seconds)


def run_synthetic_probe(
    base_url: str,
    *,
    path: str = "/api/v1/artifacts",
    duration_seconds: float = 300.0,
    interval_seconds: float = 1.0,
    max_error_rate: float = 0.01,
    max_p99_ms: float = 1000.0,
    early_abort_min_samples: int = 20,
    probe_fn: Callable[[str, float], tuple[int, float]] = default_http_probe,
    sleep_fn: Callable[[float], None] = time.sleep,
    clock_fn: Callable[[], float] = time.monotonic,
) -> ProbeSummary:
    """Execute synthetic HTTP traffic over the canary bake window and enforce SLOs fail-closed."""
    url = base_url.rstrip("/") + path
    deadline = clock_fn() + duration_seconds
    latencies: list[float] = []
    errors = 0

    while True:
        status_code, latency_ms = probe_fn(url, 5.0)
        latencies.append(latency_ms)
        if status_code >= 500 or status_code == 0:
            errors += 1

        total = len(latencies)
        err_rate = errors / total
        p99 = calculate_p99(latencies)

        if total >= early_abort_min_samples and err_rate > max_error_rate:
            return ProbeSummary(
                total_requests=total,
                error_count=errors,
                error_rate=err_rate,
                p99_latency_ms=p99,
                passed=False,
                reason=(
                    f"Early rollback: error rate {err_rate:.2%} exceeded "
                    f"{max_error_rate:.2%} after {total} requests"
                ),
            )

        if clock_fn() >= deadline:
            break
        sleep_fn(interval_seconds)

    total = len(latencies)
    err_rate = errors / total if total else 1.0
    p99 = calculate_p99(latencies)

    if total == 0:
        return ProbeSummary(0, 0, 1.0, 0.0, False, "No synthetic requests completed")
    if err_rate > max_error_rate:
        return ProbeSummary(
            total,
            errors,
            err_rate,
            p99,
            False,
            f"Error rate {err_rate:.2%} exceeded limit {max_error_rate:.2%}",
        )
    if p99 > max_p99_ms:
        return ProbeSummary(
            total,
            errors,
            err_rate,
            p99,
            False,
            f"p99 latency {p99:.1f} ms exceeded limit {max_p99_ms:.1f} ms",
        )
    return ProbeSummary(
        total,
        errors,
        err_rate,
        p99,
        True,
        f"Canary SLOs met ({total} reqs, error_rate={err_rate:.2%}, p99={p99:.1f} ms)",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Warm up Aurora Serverless v2 (/readyz) and run 5-minute synthetic canary checks."
    )
    parser.add_argument("--base-url", required=True, help="ALB base URL (e.g. https://alb.example.com)")
    parser.add_argument("--path", default="/api/v1/artifacts", help="Synthetic probe endpoint path")
    parser.add_argument("--warmup-timeout", type=float, default=90.0, help="Seconds to wait for /readyz")
    parser.add_argument("--duration", type=float, default=300.0, help="Canary evaluation window (default 300s)")
    parser.add_argument("--interval", type=float, default=1.0, help="Seconds between probe requests")
    parser.add_argument("--max-error-rate", type=float, default=0.01, help="Maximum allowed 5xx error rate (0.01 = 1%)")
    parser.add_argument("--max-p99-ms", type=float, default=1000.0, help="Maximum allowed p99 latency in ms")
    args = parser.parse_args(argv)

    if not warmup_readyz(args.base_url, timeout_seconds=args.warmup_timeout):
        if os.getenv("GITHUB_ACTIONS") == "true":
            print("::error title=Canary Warm-Up Failed::Aurora /readyz probe timed out")
        return 1

    summary = run_synthetic_probe(
        args.base_url,
        path=args.path,
        duration_seconds=args.duration,
        interval_seconds=args.interval,
        max_error_rate=args.max_error_rate,
        max_p99_ms=args.max_p99_ms,
    )
    tag = "PASS" if summary.passed else "FAIL"
    print(f"[{tag}] {summary.reason}")
    if os.getenv("GITHUB_ACTIONS") == "true":
        level = "notice" if summary.passed else "error"
        print(f"::{level} title=Canary Synthetic Probe::{summary.reason}")
    return 0 if summary.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
