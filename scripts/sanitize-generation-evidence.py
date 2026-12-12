#!/usr/bin/env python3
"""Find capability URLs and sanitize only non-authoritative derived evidence.

Transaction plans, authorizations, intents, receipts, and logs are create-once
authority records. This command never rewrites them. Future executors must keep
provider capabilities outside Git before authorization is recorded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlparse

from transaction_state import atomic_write_json


PROTECTED_TRANSACTION_FILES = {
    "submit-plan.json",
    "authorization.json",
    "submit-request-intent.json",
    "submit-intent.json",
    "submit-response.json",
    "ambiguous-submit.json",
    "receipt.json",
    "transaction-receipt.json",
}
PROTECTED_TRANSACTION_NAME = re.compile(
    r"(?:^|[-_])(?:plan|authorization|intent|request|response|receipt|event|log)(?:[-_.]|$)"
)
KNOWN_CAPABILITY_HOST_FRAGMENTS = (
    "atlas-img.oss-accelerate-overseas.aliyuncs.com",
    "tos-ap-southeast-1.volces.com",
)
SIGNED_QUERY_KEYS = {
    "signature",
    "x-amz-signature",
    "x-tos-signature",
    "x-goog-signature",
    "sig",
    "token",
    "access_token",
    "se",
    "sp",
    "sv",
}


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def is_temporary_provider_url(value: str) -> bool:
    if not value.startswith(("http://", "https://")):
        return False
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    if any(fragment in host for fragment in KNOWN_CAPABILITY_HOST_FRAGMENTS):
        return True
    query_keys = {
        key.lower() for key, _ in parse_qsl(parsed.query, keep_blank_values=True)
    }
    if query_keys.intersection(SIGNED_QUERY_KEYS):
        return True
    return bool(
        parsed.query
        and re.search(
            r"(?:^|[.-])(upload|download|object|private|signed)(?:[.-]|$)", host
        )
    )


def root_relative(value: str, root: Path) -> str | None:
    path = Path(value)
    if not path.is_absolute():
        return None
    try:
        return path.resolve(strict=False).relative_to(root).as_posix()
    except ValueError:
        return None


def transform(value: Any, root: Path) -> tuple[Any, int, int]:
    if isinstance(value, dict):
        output: dict[str, Any] = {}
        urls = 0
        paths = 0
        for key, item in value.items():
            clean, found_urls, found_paths = transform(item, root)
            output[key] = clean
            urls += found_urls
            paths += found_paths
        return output, urls, paths
    if isinstance(value, list):
        output_list: list[Any] = []
        urls = 0
        paths = 0
        for item in value:
            clean, found_urls, found_paths = transform(item, root)
            output_list.append(clean)
            urls += found_urls
            paths += found_paths
        return output_list, urls, paths
    if isinstance(value, str):
        if is_temporary_provider_url(value):
            return (
                f"redacted://temporary-provider-object/sha256/{sha(value.encode('utf-8'))}",
                1,
                0,
            )
        relative = root_relative(value, root)
        if relative is not None:
            return relative, 0, 1
    return value, 0, 0


def protected(path: Path) -> bool:
    return (
        path.name in PROTECTED_TRANSACTION_FILES
        or PROTECTED_TRANSACTION_NAME.search(path.name.lower()) is not None
    )


def legacy_protected_exclusions(root: Path) -> set[str]:
    """Return only exact DR-0020 receipt bytes with disclosed local probe paths."""

    manifest_path = root / "docs/calibration/legacy-transaction-compatibility.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    if (
        not isinstance(manifest, dict)
        or manifest.get("schema_version") != 1
        or manifest.get("classification")
        != "private-calibration-historical-nonconforming"
        or manifest.get("decision") != "DR-0020"
        or "machine_local_probe_path"
        not in manifest.get("known_nonconformities", {})
    ):
        return set()
    grants = manifest.get("grants")
    if (
        not isinstance(grants, dict)
        or not grants
        or any(value is not False for value in grants.values())
    ):
        return set()
    exclusions: set[str] = set()
    for transaction in manifest.get("transactions", []):
        if not isinstance(transaction, dict):
            continue
        raw = transaction.get("receipt_path")
        expected = transaction.get("receipt_sha256")
        if not isinstance(raw, str) or Path(raw).is_absolute():
            continue
        candidate = (root / raw).resolve()
        try:
            candidate.relative_to(root / "generations")
        except ValueError:
            continue
        if (
            candidate.is_file()
            and isinstance(expected, str)
            and sha(candidate.read_bytes()) == expected
        ):
            exclusions.add(candidate.relative_to(root).as_posix())
    return exclusions


def inspect_file(path: Path, root: Path) -> tuple[dict[str, Any], int, int]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"cannot inspect {path.relative_to(root)}: {exc}") from exc
    if not isinstance(value, dict):
        raise RuntimeError(f"JSON object required: {path.relative_to(root)}")
    clean, urls, paths = transform(value, root)
    assert isinstance(clean, dict)
    return clean, urls, paths


def run(root: Path, check: bool) -> int:
    root = root.expanduser().resolve()
    generation_root = root / "generations"
    legacy_exclusions = legacy_protected_exclusions(root)
    failures: list[str] = []
    changed: list[str] = []
    candidates = (
        sorted(generation_root.rglob("*.json")) if generation_root.exists() else []
    )
    for path in candidates:
        clean, url_count, path_count = inspect_file(path, root)
        relative = path.relative_to(root).as_posix()
        if url_count or path_count:
            if protected(path):
                if not url_count and path_count and relative in legacy_exclusions:
                    continue
                defect = []
                if url_count:
                    defect.append("temporary provider URL")
                if path_count:
                    defect.append("machine-local absolute path")
                failures.append(
                    f"{' and '.join(defect)} in create-once transaction authority {relative}; "
                    "do not rewrite it—quarantine and reconcile"
                )
                continue
            if check:
                defect = (
                    "temporary provider URL"
                    if url_count
                    else "machine-local absolute path"
                )
                failures.append(f"{defect} in {relative}")
                continue
        if not check and (url_count or (path_count and not protected(path))):
            original_sha = sha(path.read_bytes())
            clean["_repository_redaction"] = {
                "schema_version": 2,
                "performed_at": timestamp(),
                "original_file_sha256": original_sha,
                "redacted_url_count": url_count,
                "normalized_repository_path_count": path_count,
                "authority_rebound": False,
                "reason": "derived evidence sanitized before any authorization binding",
            }
            atomic_write_json(path, clean)
            changed.append(relative)
    if failures:
        for failure in failures:
            print(f"FAIL  {failure}", file=sys.stderr)
        return 1
    action = "verified" if check else f"sanitized {len(changed)} derived file(s)"
    print(
        "PASS: durable generation evidence %s; create-once authority records were not rewritten"
        % action
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--check", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    try:
        raise SystemExit(run(arguments.root, arguments.check))
    except RuntimeError as exc:
        print(f"FAIL  {exc}", file=sys.stderr)
        raise SystemExit(1)
