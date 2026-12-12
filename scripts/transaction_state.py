#!/usr/bin/env python3
"""Create-once transaction state and canonical append-only event helpers."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

try:
    import fcntl
except ImportError:  # pragma: no cover - this studio currently targets POSIX hosts
    fcntl = None  # type: ignore[assignment]


class TransactionStateError(RuntimeError):
    """The attempt cannot safely advance without reconciliation."""


def now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def _fsync_directory(path: Path) -> None:
    if os.name == "nt":
        return
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def atomic_write_bytes(path: Path, data: bytes, *, create_only: bool = False) -> None:
    """Durably create or replace one file; create_only never overwrites."""

    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if create_only:
            try:
                os.link(temporary, path)
            except FileExistsError as exc:
                raise TransactionStateError(f"create-once artifact already exists: {path}") from exc
            temporary.unlink()
        else:
            os.replace(temporary, path)
        _fsync_directory(path.parent)
    finally:
        if temporary.exists():
            temporary.unlink()


def atomic_write_json(path: Path, value: Any, *, create_only: bool = False) -> None:
    data = (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    atomic_write_bytes(path, data, create_only=create_only)


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TransactionStateError(f"cannot read transaction artifact {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise TransactionStateError(f"transaction artifact must be a JSON object: {path}")
    return value


def classify_attempt(attempt: Path) -> str:
    """Return the only safe recovery state for an attempt directory."""

    receipts = (attempt / "transaction-receipt.json", attempt / "receipt.json")
    intent = attempt / "submit-intent.json"
    request = attempt / "submit-request-intent.json"
    ambiguous = attempt / "ambiguous-submit.json"
    if any(receipt.exists() for receipt in receipts):
        return "terminal"
    if ambiguous.exists():
        return "ambiguous"
    if intent.exists():
        return "resume"
    if request.exists():
        return "indeterminate"
    return "ready"


def assert_can_submit(attempt: Path) -> None:
    state = classify_attempt(attempt)
    if state == "ready":
        return
    if state == "terminal":
        raise TransactionStateError("attempt already has a terminal receipt")
    if state == "resume":
        raise TransactionStateError("attempt has a prediction ID and must be resumed, not submitted")
    if state == "ambiguous":
        raise TransactionStateError("provider submission is ambiguous and must not be resubmitted")
    raise TransactionStateError(
        "submit request may already have reached the provider and must not be resubmitted"
    )


def create_request_intent(attempt: Path, value: dict[str, Any]) -> Path:
    assert_can_submit(attempt)
    path = attempt / "submit-request-intent.json"
    atomic_write_json(path, value, create_only=True)
    return path


def _parse_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


@contextmanager
def _event_log_lock(log: Path) -> Iterator[None]:
    """Serialize one log directory across processes on supported POSIX hosts.

    The directory inode is stable while ``atomic_write_bytes`` replaces the log
    inode. Locking the log itself would therefore admit a race after replacement.
    A persistent sidecar would also work, but would leave runtime lock artifacts
    beside governed repository logs. The parent-directory advisory lock avoids
    both failure modes while keeping the repository clean.
    """

    if fcntl is None:
        raise TransactionStateError(
            "cross-process event-log appends require POSIX fcntl locking"
        )
    log.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(log.parent, os.O_RDONLY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def append_event(
    log: Path, event: dict[str, Any], *, logged_at: str | None = None
) -> dict[str, Any]:
    """Append one canonical v2 event using the previous entry digest as the link."""

    with _event_log_lock(log):
        # Never extend a corrupted history. Validating only the new tail would
        # create a plausible chain tip on top of altered earlier evidence.
        verify_event_log(log)
        records = _load_event_records(log)
        prior = records[-1]["entry_sha256"] if records else None
        entry = dict(event)
        entry.update(
            {
                "schema_version": 2,
                "sequence": len(records) + 1,
                "previous_entry_sha256": prior,
                "logged_at": logged_at or now(),
            }
        )
        if _parse_timestamp(entry["logged_at"]) is None:
            raise TransactionStateError(
                "event log requires a timezone-aware logged_at timestamp"
            )
        entry["entry_sha256"] = sha256_bytes(canonical_bytes(entry))
        line = json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n"
        prior_bytes = log.read_bytes() if log.exists() else b""
        atomic_write_bytes(log, prior_bytes + line.encode("utf-8"))
        return entry


def _load_event_records(log: Path) -> list[dict[str, Any]]:
    if not log.exists():
        return []
    records: list[dict[str, Any]] = []
    for number, line in enumerate(log.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except json.JSONDecodeError as exc:
            raise TransactionStateError(f"invalid event-log line {number}: {exc}") from exc
        if not isinstance(value, dict):
            raise TransactionStateError(f"event-log line {number} is not an object")
        records.append(value)
    return records


def verify_event_log(log: Path) -> bool:
    previous: str | None = None
    for sequence, entry in enumerate(_load_event_records(log), start=1):
        if entry.get("schema_version") != 2 or entry.get("sequence") != sequence:
            raise TransactionStateError(f"event-log sequence {sequence} has an invalid header")
        if entry.get("previous_entry_sha256") != previous:
            raise TransactionStateError(f"event-log sequence {sequence} breaks the digest chain")
        if _parse_timestamp(entry.get("logged_at")) is None:
            raise TransactionStateError(f"event-log sequence {sequence} has an invalid timestamp")
        unsigned = dict(entry)
        recorded = unsigned.pop("entry_sha256", None)
        computed = sha256_bytes(canonical_bytes(unsigned))
        if recorded != computed:
            raise TransactionStateError(f"event-log sequence {sequence} has an invalid digest")
        previous = computed
    return True
