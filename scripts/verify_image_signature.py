#!/usr/bin/env python3
"""Fail-closed container image digest and Cosign keyless signature verifier."""

import argparse
import re
import subprocess
import sys
from typing import Callable

IMMUTABLE_DIGEST_RE = re.compile(r"^[^@\s]+@sha256:[a-f0-9]{64}$")
DEFAULT_OIDC_ISSUER = "https://token.actions.githubusercontent.com"


def validate_immutable_digest_ref(image_ref: str) -> None:
    """Reject mutable tag references; require an explicit @sha256:<64-hex> digest."""
    if not IMMUTABLE_DIGEST_RE.match(image_ref.strip()):
        raise ValueError(
            f"Image reference {image_ref!r} must be pinned to an immutable @sha256:<64-hex> digest"
        )


def verify_cosign_signature(
    image_ref: str,
    *,
    certificate_identity_regexp: str,
    oidc_issuer: str = DEFAULT_OIDC_ISSUER,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> tuple[bool, str]:
    """Verify keyless Cosign signature on an immutable digest reference (fail-closed)."""
    validate_immutable_digest_ref(image_ref)
    cmd = [
        "cosign",
        "verify",
        "--certificate-identity-regexp",
        certificate_identity_regexp,
        "--certificate-oidc-issuer",
        oidc_issuer,
        image_ref,
    ]
    proc = runner(cmd, capture_output=True, text=True)
    if proc.returncode == 0:
        return True, proc.stdout.strip()
    detail = (proc.stderr or proc.stdout or "cosign verify failed").strip()
    return False, detail


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify immutable digest and keyless Sigstore Cosign signature."
    )
    parser.add_argument("image_ref", help="Immutable image reference (<repo>@sha256:<digest>).")
    parser.add_argument(
        "--identity-regexp",
        required=True,
        help="Expected Fulcio OIDC certificate identity regexp.",
    )
    parser.add_argument(
        "--oidc-issuer",
        default=DEFAULT_OIDC_ISSUER,
        help="Expected OIDC issuer URL.",
    )
    args = parser.parse_args(argv)

    try:
        ok, detail = verify_cosign_signature(
            args.image_ref,
            certificate_identity_regexp=args.identity_regexp,
            oidc_issuer=args.oidc_issuer,
        )
    except ValueError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2

    if ok:
        print(f"[PASS] Verified Cosign signature for {args.image_ref}")
        return 0
    print(f"[FAIL] Signature verification rejected {args.image_ref}: {detail}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
