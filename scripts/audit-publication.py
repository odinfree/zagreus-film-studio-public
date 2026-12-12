#!/usr/bin/env python3
"""Read-only exact-artifact publication preflight; never publishes anything."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


READY = 0
FAIL = 1
INCOMPLETE = 2
SHA = re.compile(r"[0-9a-f]{64}")
PUBLICATION_DIR = Path("docs/publication")
CANONICAL_DELIVERY_MANIFEST = "master/delivery-manifest.json"
ARTIFACT_ROLES = {"video", "subtitles", "thumbnail"}
SCOPE_FIELDS = {
    "schema_version",
    "record_type",
    "approval_id",
    "action",
    "platform",
    "account",
    "destination",
    "copy",
    "artifacts",
    "delivery_manifest",
    "clearances",
    "scope_sha256",
}
CLEARANCE_FIELDS = {
    "schema_version",
    "record_type",
    "clearance_id",
    "status",
    "action",
    "platform",
    "account",
    "destination",
    "artifact_sha256",
    "territory",
    "permitted_use",
    "cleared_by",
    "cleared_at",
    "valid_from",
    "expires_at",
}
SELF_AUTHORITY_FIELDS = {
    "status",
    "authorized_by",
    "authorized_at",
    "expires_at",
    "single_use",
    "consumed",
}
OWNER_DECISION_FIELDS = {
    "schema_version",
    "record_type",
    "decision_id",
    "decision",
    "approval",
    "scope_sha256",
    "authorization_source",
    "authority_identity",
    "authorized_at",
    "expires_at",
    "single_use",
    "grants",
}
OWNER_SOURCE_FIELDS = {
    "schema_version",
    "record_type",
    "authorization_id",
    "decision",
    "approval",
    "scope_sha256",
    "authority_identity",
    "authorized_at",
    "expires_at",
    "source",
}
AUTHORITY_IDENTITY_FIELDS = {"type", "identifier"}
AUTHORIZATION_ORIGIN_FIELDS = {"channel", "record_id"}
RECEIPT_FIELDS = {
    "schema_version",
    "record_type",
    "receipt_id",
    "scope",
    "owner_decision",
    "delivery_manifest",
    "clearances",
    "artifacts",
    "platform",
    "account",
    "destination",
    "external_receipt",
    "repost_authority",
}
EXTERNAL_RECEIPT_FIELDS = {
    "external_post_id",
    "external_url",
    "actor",
    "published_at",
    "platform_response",
}
PLATFORM_RESPONSE_FIELDS = {
    "schema_version",
    "record_type",
    "platform",
    "external_post_id",
    "external_url",
    "published_at",
    "actor",
}


def canonical_sha(value: Any) -> str:
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def is_https_url(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    parsed = urlsplit(value)
    return parsed.scheme == "https" and bool(parsed.netloc)


def scope_sha(approval: dict[str, Any]) -> str:
    unsigned = dict(approval)
    unsigned.pop("scope_sha256", None)
    return canonical_sha(unsigned)


class PublicationAudit:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.failures: list[str] = []
        self.approval: dict[str, Any] | None = None
        self.approval_path: Path | None = None
        self.decision_path: Path | None = None
        self.artifacts: dict[str, dict[str, Any]] = {}

    def fail(self, message: str) -> None:
        self.failures.append(message)

    def audit_publication_root(self) -> None:
        publication_root = self.root / PUBLICATION_DIR
        cursor = self.root
        for part in PUBLICATION_DIR.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                self.fail(
                    "publication control directory contains a symlink: "
                    f"{cursor.relative_to(self.root).as_posix()}"
                )
                return
        if publication_root.exists() and not publication_root.is_dir():
            self.fail("docs/publication must be a directory")
            return
        if not publication_root.exists():
            return
        static_files = {
            "README.md",
            "APPROVAL-TEMPLATE.json",
            "CLEARANCE-TEMPLATE.json",
            "OWNER-AUTHORIZATION-SOURCE-TEMPLATE.json",
            "OWNER-DECISION-TEMPLATE.json",
            "PLATFORM-RESPONSE-TEMPLATE.json",
            "PUBLICATION-RECEIPT-TEMPLATE.json",
        }
        versioned_patterns = (
            r"approval-v\d+\.json",
            r"owner-authorization-source-v\d+\.json",
            r"owner-decision-v\d+\.json",
            r"publication-receipt-v\d+\.json",
            r"platform-response-v\d+\.json",
        )
        for candidate in sorted(publication_root.rglob("*")):
            relative = candidate.relative_to(publication_root)
            repository_relative = candidate.relative_to(self.root).as_posix()
            if candidate.is_symlink():
                self.fail(
                    "publication control inventory contains a symlink: "
                    f"{repository_relative}"
                )
                continue
            if candidate.is_dir():
                self.fail(
                    "publication control inventory cannot contain nested directories: "
                    f"{repository_relative}"
                )
                continue
            if (
                len(relative.parts) != 1
                or candidate.name not in static_files
                and not any(
                    re.fullmatch(pattern, candidate.name) is not None
                    for pattern in versioned_patterns
                )
            ):
                self.fail(
                    "publication control inventory contains an ungoverned file: "
                    f"{repository_relative}"
                )

    def load_json(self, path: Path, label: str) -> dict[str, Any] | None:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            self.fail(f"cannot read {label}: {exc}")
            return None
        if not isinstance(value, dict):
            self.fail(f"{label} must be a JSON object")
            return None
        return value

    def control_file(self, raw: Path, label: str, pattern: str) -> Path | None:
        candidate = Path(os.path.abspath(raw))
        try:
            relative = candidate.relative_to(self.root)
        except ValueError:
            self.fail(f"{label} must remain inside the repository")
            return None
        cursor = self.root
        for part in relative.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                self.fail(f"{label} path contains a symlink")
                return None
        try:
            parent_relative = candidate.parent.relative_to(self.root)
        except ValueError:
            self.fail(f"{label} path escapes the repository")
            return None
        if parent_relative != PUBLICATION_DIR or re.fullmatch(pattern, candidate.name) is None:
            self.fail(f"{label} must use its versioned path under docs/publication/")
            return None
        if not candidate.is_file():
            self.fail(f"{label} is missing")
            return None
        return candidate

    def path(self, raw: Any, label: str) -> Path | None:
        if not isinstance(raw, str) or not raw or Path(raw).is_absolute():
            self.fail(f"{label} path must be repository-relative")
            return None
        candidate = Path(os.path.abspath(self.root / raw))
        try:
            relative = candidate.relative_to(self.root)
        except ValueError:
            self.fail(f"{label} path escapes the repository")
            return None
        cursor = self.root
        for part in relative.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                self.fail(f"{label} path contains a symlink")
                return None
        if not candidate.is_file():
            self.fail(f"{label} file is missing: {raw}")
            return None
        return candidate

    def binding(self, value: Any, label: str) -> Path | None:
        if not isinstance(value, dict) or set(value) != {"path", "sha256"}:
            self.fail(f"{label} must contain exactly path and sha256")
            return None
        path = self.path(value.get("path"), label)
        digest = value.get("sha256")
        if not isinstance(digest, str) or SHA.fullmatch(digest) is None:
            self.fail(f"{label} has an invalid SHA-256")
        elif path is not None and file_sha(path) != digest:
            self.fail(f"{label} bytes changed after approval")
        return path

    def audit_copy(self, value: Any) -> None:
        required = {"title", "caption", "links", "disclosures"}
        if not isinstance(value, dict) or set(value) != required:
            self.fail("publication copy has a non-canonical shape")
            return
        if not isinstance(value.get("title"), str) or not isinstance(
            value.get("caption"), str
        ):
            self.fail("publication title and caption must be exact strings")
        for field in ("links", "disclosures"):
            items = value.get(field)
            if not isinstance(items, list) or any(
                not isinstance(item, str) for item in items
            ):
                self.fail(f"publication {field} must be an exact string list")

    def audit_artifacts(self, values: Any) -> None:
        if not isinstance(values, list) or len(values) != len(ARTIFACT_ROLES):
            self.fail("publication scope must bind exactly video, subtitles, and thumbnail")
            return
        for index, value in enumerate(values, start=1):
            if not isinstance(value, dict) or set(value) != {"role", "path", "sha256"}:
                self.fail(f"publication artifact {index} has a non-canonical shape")
                continue
            role = value.get("role")
            if not isinstance(role, str) or role not in ARTIFACT_ROLES or role in self.artifacts:
                self.fail(f"publication artifact {index} has an invalid or duplicate role")
                continue
            self.artifacts[role] = value
            self.binding(
                {"path": value.get("path"), "sha256": value.get("sha256")},
                f"publication {role}",
            )
        if set(self.artifacts) != ARTIFACT_ROLES:
            self.fail("publication scope lacks one required exact artifact")

    def audit_delivery(self, value: Any) -> None:
        delivery_path = self.binding(value, "delivery manifest")
        if not isinstance(value, dict) or value.get("path") != CANONICAL_DELIVERY_MANIFEST:
            self.fail(
                "publication scope must bind the canonical "
                f"{CANONICAL_DELIVERY_MANIFEST}"
            )
        if delivery_path is None:
            return
        command = [
            sys.executable,
            str(Path(__file__).with_name("audit-production.py")),
            str(self.root),
            "--gate",
            "delivery-manifest",
        ]
        completed = subprocess.run(
            command, cwd=self.root, capture_output=True, text=True, check=False
        )
        if completed.returncode != 0:
            self.fail(
                "governed delivery manifest validation failed; run "
                "audit-production.py --gate delivery-manifest for details"
            )
            return
        delivery = self.load_json(delivery_path, "delivery manifest")
        if delivery is None:
            return
        by_kind = {
            item.get("kind"): item
            for item in delivery.get("deliverables", [])
            if isinstance(item, dict)
        }
        for kind, role in (("platform-encode", "video"), ("subtitles", "subtitles")):
            item = by_kind.get(kind)
            artifact = self.artifacts.get(role)
            if (
                not isinstance(item, dict)
                or item.get("disposition") != "delivered"
                or not isinstance(artifact, dict)
                or (item.get("path"), item.get("sha256"))
                != (artifact.get("path"), artifact.get("sha256"))
            ):
                self.fail(
                    f"delivery manifest does not deliver the exact publication {role}"
                )

    def audit_clearance(
        self, path: Path, index: int, reference_time: datetime | None = None
    ) -> None:
        value = self.load_json(path, f"publication clearance {index}")
        if value is None or self.approval is None:
            return
        if set(value) != CLEARANCE_FIELDS:
            self.fail(f"publication clearance {index} has a non-canonical schema")
        if (
            value.get("schema_version") != 1
            or value.get("record_type") != "publication-clearance"
            or value.get("status") != "active"
        ):
            self.fail(f"publication clearance {index} is not an active governed record")
        for field in (
            "clearance_id",
            "territory",
            "permitted_use",
            "cleared_by",
        ):
            if not isinstance(value.get(field), str) or not value[field].strip():
                self.fail(f"publication clearance {index} lacks {field}")
        for field in ("action", "platform", "account", "destination"):
            if value.get(field) != self.approval.get(field):
                self.fail(f"publication clearance {index} does not cover exact {field}")
        expected_artifacts = {
            item.get("sha256") for item in self.artifacts.values() if isinstance(item, dict)
        }
        cleared_artifacts = value.get("artifact_sha256")
        if (
            not isinstance(cleared_artifacts, list)
            or set(cleared_artifacts) != expected_artifacts
            or any(not isinstance(item, str) or SHA.fullmatch(item) is None for item in cleared_artifacts)
        ):
            self.fail(f"publication clearance {index} does not cover all exact artifacts")
        current = reference_time or datetime.now(timezone.utc)
        cleared_at = parse_time(value.get("cleared_at"))
        valid_from = parse_time(value.get("valid_from"))
        expires_at = parse_time(value.get("expires_at"))
        if (
            cleared_at is None
            or valid_from is None
            or expires_at is None
            or cleared_at > current
            or valid_from > current
            or expires_at <= current
            or expires_at <= valid_from
        ):
            self.fail(f"publication clearance {index} is not currently valid")

    def audit_clearances(
        self, values: Any, reference_time: datetime | None = None
    ) -> None:
        if not isinstance(values, list) or not values:
            self.fail("publication scope lacks current clearance evidence")
            return
        for index, value in enumerate(values, start=1):
            path = self.binding(value, f"publication clearance {index}")
            if path is not None:
                self.audit_clearance(path, index, reference_time)

    def find_owner_decision(self, explicit: Path | None) -> Path | None:
        if self.approval_path is None:
            return None
        if explicit is not None:
            return self.control_file(
                explicit, "publication owner decision", r"owner-decision-v\d+\.json"
            )
        candidates: list[Path] = []
        relative_approval = self.approval_path.relative_to(self.root).as_posix()
        approval_digest = file_sha(self.approval_path)
        for path in sorted((self.root / PUBLICATION_DIR).glob("owner-decision-v*.json")):
            value = self.load_json(path, f"publication owner decision {path.name}")
            if value is None:
                continue
            binding = value.get("approval")
            if isinstance(binding, dict) and (
                binding.get("path"), binding.get("sha256")
            ) == (relative_approval, approval_digest):
                candidates.append(path)
        if len(candidates) != 1:
            self.fail(
                "publication scope requires exactly one separate owner decision bound to its bytes"
            )
            return None
        return self.control_file(
            candidates[0], "publication owner decision", r"owner-decision-v\d+\.json"
        )

    def audit_authority_identity(self, value: Any, label: str) -> None:
        if not isinstance(value, dict) or set(value) != AUTHORITY_IDENTITY_FIELDS:
            self.fail(f"{label} must contain exactly type and identifier")
            return
        if value.get("type") != "project-owner":
            self.fail(f"{label} type must be project-owner")
        if not isinstance(value.get("identifier"), str) or not value["identifier"].strip():
            self.fail(f"{label} lacks a stable identifier")

    def audit_authorization_source(
        self,
        binding: Any,
        decision: dict[str, Any],
        reference_time: datetime,
    ) -> dict[str, Any] | None:
        source_path = self.binding(binding, "owner authorization source")
        if source_path is None:
            return None
        controlled = self.control_file(
            source_path,
            "owner authorization source",
            r"owner-authorization-source-v\d+\.json",
        )
        if controlled is None:
            return None
        source = self.load_json(controlled, "owner authorization source")
        if source is None:
            return None
        if set(source) != OWNER_SOURCE_FIELDS:
            self.fail("owner authorization source has a non-canonical schema")
        if (
            source.get("schema_version") != 1
            or source.get("record_type")
            != "publication-owner-authorization-source"
            or source.get("decision") != "approved"
        ):
            self.fail("owner authorization source is not an approved governed record")
        if not isinstance(source.get("authorization_id"), str) or not source[
            "authorization_id"
        ].strip():
            self.fail("owner authorization source lacks authorization_id")
        source_approval = source.get("approval")
        self.binding(source_approval, "owner authorization source approval")
        expected_approval = {
            "path": self.approval_path.relative_to(self.root).as_posix(),
            "sha256": file_sha(self.approval_path),
        } if self.approval_path is not None else None
        if source_approval != expected_approval:
            self.fail("owner authorization source does not bind the exact approval")
        if self.approval is not None and source.get("scope_sha256") != self.approval.get(
            "scope_sha256"
        ):
            self.fail("owner authorization source does not bind the canonical scope digest")
        self.audit_authority_identity(
            source.get("authority_identity"), "owner authorization source identity"
        )
        origin = source.get("source")
        if not isinstance(origin, dict) or set(origin) != AUTHORIZATION_ORIGIN_FIELDS:
            self.fail("owner authorization source origin must contain channel and record_id")
        else:
            for field in AUTHORIZATION_ORIGIN_FIELDS:
                if not isinstance(origin.get(field), str) or not origin[field].strip():
                    self.fail(f"owner authorization source origin lacks {field}")
        authorized = parse_time(source.get("authorized_at"))
        expires = parse_time(source.get("expires_at"))
        if (
            authorized is None
            or expires is None
            or authorized > reference_time
            or expires <= reference_time
            or expires <= authorized
        ):
            self.fail(
                "owner authorization source is future-dated, expired, or invalid "
                "for the publication action"
            )
        if any(
            decision.get(field) != source.get(field)
            for field in (
                "decision",
                "scope_sha256",
                "authority_identity",
                "authorized_at",
                "expires_at",
            )
        ):
            self.fail("publication owner decision differs from owner authorization source")
        return source

    def audit_owner_decision(
        self, explicit: Path | None, reference_time: datetime | None = None
    ) -> None:
        decision_path = self.find_owner_decision(explicit)
        if decision_path is None or self.approval is None or self.approval_path is None:
            return
        self.decision_path = decision_path
        value = self.load_json(decision_path, "publication owner decision")
        if value is None:
            return
        if set(value) != OWNER_DECISION_FIELDS:
            self.fail("publication owner decision has a non-canonical schema")
        if (
            value.get("schema_version") != 2
            or value.get("record_type") != "publication-owner-decision"
            or value.get("decision") != "approved"
        ):
            self.fail("publication owner decision is not an approved governed record")
        if not isinstance(value.get("decision_id"), str) or not value["decision_id"]:
            self.fail("publication owner decision lacks decision_id")
        binding = value.get("approval")
        self.binding(binding, "owner decision approval")
        expected_binding = {
            "path": self.approval_path.relative_to(self.root).as_posix(),
            "sha256": file_sha(self.approval_path),
        }
        if binding != expected_binding:
            self.fail("publication owner decision does not bind the exact scope bytes")
        if value.get("scope_sha256") != self.approval.get("scope_sha256"):
            self.fail("publication owner decision does not bind the canonical scope digest")
        self.audit_authority_identity(
            value.get("authority_identity"), "publication owner decision identity"
        )
        current = reference_time or datetime.now(timezone.utc)
        authorized = parse_time(value.get("authorized_at"))
        expires = parse_time(value.get("expires_at"))
        if (
            authorized is None
            or expires is None
            or authorized > current
            or expires <= current
            or expires <= authorized
        ):
            self.fail("publication owner decision is future-dated, expired, or invalid")
        self.audit_authorization_source(
            value.get("authorization_source"), value, current
        )
        if value.get("single_use") is not True or value.get("grants") != {
            "publication_once": True,
            "repost": False,
        }:
            self.fail("publication owner decision must grant one publication and no repost")

    def audit_scope(
        self,
        controlled: Path,
        approval: dict[str, Any],
        reference_time: datetime | None = None,
    ) -> None:
        self.approval_path = controlled
        self.approval = approval
        self.artifacts = {}
        if set(approval) != SCOPE_FIELDS:
            self.fail("publication scope has a non-canonical schema")
        if approval.get("schema_version") != 2 or approval.get(
            "record_type"
        ) != "publication-scope":
            self.fail("publication scope must use schema_version 2")
        self_authority = SELF_AUTHORITY_FIELDS.intersection(approval)
        if self_authority:
            self.fail(
                "publication scope cannot authorize itself; remove "
                + ", ".join(sorted(self_authority))
            )
        if approval.get("action") != "publish":
            self.fail("publication scope action must be exactly publish")
        for field in ("approval_id", "platform", "account", "destination"):
            if not isinstance(approval.get(field), str) or not approval[field].strip():
                self.fail(f"publication scope lacks {field}")
        self.audit_copy(approval.get("copy"))
        self.audit_artifacts(approval.get("artifacts"))
        self.audit_delivery(approval.get("delivery_manifest"))
        self.audit_clearances(approval.get("clearances"), reference_time)
        if approval.get("scope_sha256") != scope_sha(approval):
            self.fail(
                "publication scope digest changed; media, copy, destination, or "
                "approval bytes differ"
            )

    def audit_platform_response(
        self,
        binding: Any,
        external_receipt: dict[str, Any],
        receipt_platform: Any,
        label: str,
    ) -> None:
        response_path = self.binding(binding, label)
        if response_path is None:
            return
        controlled = self.control_file(
            response_path, label, r"platform-response-v\d+\.json"
        )
        if controlled is None:
            return
        response = self.load_json(controlled, label)
        if response is None:
            return
        if set(response) != PLATFORM_RESPONSE_FIELDS:
            self.fail(f"{label} has a non-canonical schema")
        if (
            response.get("schema_version") != 1
            or response.get("record_type") != "publication-platform-response"
        ):
            self.fail(f"{label} has an invalid header")
        for field in ("platform", "external_post_id", "external_url", "actor"):
            if not isinstance(response.get(field), str) or not response[field].strip():
                self.fail(f"{label} lacks {field}")
        if not is_https_url(response.get("external_url")):
            self.fail(f"{label} requires an HTTPS external_url")
        published = parse_time(response.get("published_at"))
        if published is None or published > datetime.now(timezone.utc):
            self.fail(f"{label} has an invalid or future published_at")
        if response.get("platform") != receipt_platform or any(
            response.get(field) != external_receipt.get(field)
            for field in ("external_post_id", "external_url", "published_at", "actor")
        ):
            self.fail(f"{label} differs from the publication receipt or scope platform")

    def audit_external_receipt(
        self, value: Any, receipt_platform: Any, label: str
    ) -> datetime | None:
        if not isinstance(value, dict) or set(value) != EXTERNAL_RECEIPT_FIELDS:
            self.fail(f"{label} must contain the exact external receipt fields")
            return None
        for field in ("external_post_id", "external_url", "actor"):
            if not isinstance(value.get(field), str) or not value[field].strip():
                self.fail(f"{label} lacks {field}")
        published = parse_time(value.get("published_at"))
        if published is None or published > datetime.now(timezone.utc):
            self.fail(f"{label} has an invalid or future published_at")
        if not is_https_url(value.get("external_url")):
            self.fail(f"{label} requires an HTTPS external_url")
        self.audit_platform_response(
            value.get("platform_response"),
            value,
            receipt_platform,
            f"{label} platform response",
        )
        return published

    def audit_receipt_chain(self, raw: Path) -> dict[str, Any] | None:
        controlled = self.control_file(
            raw, "publication receipt", r"publication-receipt-v\d+\.json"
        )
        if controlled is None:
            return None
        label = f"publication receipt {controlled.name}"
        value = self.load_json(controlled, label)
        if value is None:
            return None
        if set(value) != RECEIPT_FIELDS:
            self.fail(f"{label} has a non-canonical schema")
        if (
            value.get("schema_version") != 2
            or value.get("record_type") != "publication-receipt"
        ):
            self.fail(f"{label} has an invalid header")
        if not isinstance(value.get("receipt_id"), str) or not value[
            "receipt_id"
        ].strip():
            self.fail(f"{label} lacks receipt_id")
        published = self.audit_external_receipt(
            value.get("external_receipt"),
            value.get("platform"),
            f"{label} external receipt",
        )
        reference_time = published or datetime.now(timezone.utc)

        scope_binding = value.get("scope")
        scope_path = self.binding(scope_binding, f"{label} scope")
        scope_controlled = None
        if scope_path is not None:
            scope_controlled = self.control_file(
                scope_path, f"{label} scope", r"approval-v\d+\.json"
            )
        approval = (
            self.load_json(scope_controlled, f"{label} scope")
            if scope_controlled is not None
            else None
        )
        if approval is not None and scope_controlled is not None:
            self.audit_scope(scope_controlled, approval, reference_time)

        decision_binding = value.get("owner_decision")
        decision_path = self.binding(decision_binding, f"{label} owner decision")
        decision_controlled = None
        if decision_path is not None:
            decision_controlled = self.control_file(
                decision_path,
                f"{label} owner decision",
                r"owner-decision-v\d+\.json",
            )
        if approval is not None and decision_controlled is not None:
            self.audit_owner_decision(decision_controlled, reference_time)

        if approval is not None:
            for receipt_field, approval_field, description in (
                ("delivery_manifest", "delivery_manifest", "delivery manifest"),
                ("clearances", "clearances", "clearances"),
                ("artifacts", "artifacts", "artifacts"),
            ):
                if value.get(receipt_field) != approval.get(approval_field):
                    self.fail(f"{label} does not bind the exact scope {description}")
            for field in ("platform", "account", "destination"):
                if value.get(field) != approval.get(field):
                    self.fail(f"{label} differs from its exact scope on {field}")
        if value.get("repost_authority") is not False:
            self.fail(f"{label} improperly grants repost authority")
        return value

    def audit_consumption(self) -> None:
        publication_root = self.root / PUBLICATION_DIR
        for path in sorted(publication_root.glob("publication-receipt-v*.json")):
            controlled = self.control_file(
                path, "publication receipt", r"publication-receipt-v\d+\.json"
            )
            if controlled is not None:
                receipt_audit = PublicationAudit(self.root)
                value = receipt_audit.audit_receipt_chain(controlled)
                self.failures.extend(receipt_audit.failures)
                if (
                    value is not None
                    and self.approval_path is not None
                    and value.get("scope")
                    == {
                        "path": self.approval_path.relative_to(self.root).as_posix(),
                        "sha256": file_sha(self.approval_path),
                    }
                ):
                    self.fail(
                        f"publication approval is already consumed by {controlled.name}"
                    )

    def versioned_files(self, glob: str, pattern: str, label: str) -> list[Path]:
        paths: list[Path] = []
        for path in sorted((self.root / PUBLICATION_DIR).glob(glob)):
            controlled = self.control_file(path, label, pattern)
            if controlled is not None:
                paths.append(controlled)
        return paths

    @staticmethod
    def binding_key(value: Any) -> tuple[str, str] | None:
        if (
            not isinstance(value, dict)
            or set(value) != {"path", "sha256"}
            or not isinstance(value.get("path"), str)
            or not isinstance(value.get("sha256"), str)
        ):
            return None
        return value["path"], value["sha256"]

    def register_unique(
        self,
        seen: dict[Any, Path],
        key: Any,
        label: str,
        path: Path,
    ) -> None:
        if key is None:
            return
        previous = seen.get(key)
        if previous is not None:
            self.fail(
                f"duplicate {label}: {previous.name} and {path.name} "
                "must identify different publication actions"
            )
            return
        seen[key] = path

    @staticmethod
    def normalized_identifier(value: Any) -> str | None:
        if not isinstance(value, str) or not value.strip():
            return None
        return value.strip()

    def audit_inventory(self) -> None:
        self.audit_publication_root()
        if self.failures:
            return
        approvals = self.versioned_files(
            "approval-v*.json", r"approval-v\d+\.json", "publication scope"
        )
        sources = self.versioned_files(
            "owner-authorization-source-v*.json",
            r"owner-authorization-source-v\d+\.json",
            "owner authorization source",
        )
        decisions = self.versioned_files(
            "owner-decision-v*.json",
            r"owner-decision-v\d+\.json",
            "publication owner decision",
        )
        receipts = self.versioned_files(
            "publication-receipt-v*.json",
            r"publication-receipt-v\d+\.json",
            "publication receipt",
        )
        responses = self.versioned_files(
            "platform-response-v*.json",
            r"platform-response-v\d+\.json",
            "publication platform response",
        )

        def indexed(paths: list[Path]) -> dict[tuple[str, str], Path]:
            return {
                (path.relative_to(self.root).as_posix(), file_sha(path)): path
                for path in paths
            }

        approval_index = indexed(approvals)
        source_index = indexed(sources)
        decision_index = indexed(decisions)
        response_index = indexed(responses)
        sources_by_approval: dict[Path, list[Path]] = {path: [] for path in approvals}
        decisions_by_approval: dict[Path, list[Path]] = {path: [] for path in approvals}
        receipts_by_approval: dict[Path, list[Path]] = {path: [] for path in approvals}
        decisions_by_source: dict[Path, list[Path]] = {path: [] for path in sources}
        receipts_by_decision: dict[Path, list[Path]] = {path: [] for path in decisions}
        receipts_by_response: dict[Path, list[Path]] = {path: [] for path in responses}

        seen_scope_sha256: dict[str, Path] = {}
        seen_approval_ids: dict[str, Path] = {}
        seen_authorization_ids: dict[str, Path] = {}
        seen_owner_source_locators: dict[tuple[str, str], Path] = {}
        seen_decision_ids: dict[str, Path] = {}
        seen_receipt_ids: dict[str, Path] = {}
        seen_external_post_ids: dict[tuple[str, str], Path] = {}
        seen_external_urls: dict[str, Path] = {}

        for approval_path in approvals:
            value = self.load_json(
                approval_path, f"publication scope {approval_path.name}"
            )
            if value is None:
                continue
            self.register_unique(
                seen_scope_sha256,
                self.normalized_identifier(value.get("scope_sha256")),
                "scope_sha256",
                approval_path,
            )
            self.register_unique(
                seen_approval_ids,
                self.normalized_identifier(value.get("approval_id")),
                "approval_id",
                approval_path,
            )

        source_values: dict[Path, dict[str, Any]] = {}
        for source_path in sources:
            value = self.load_json(
                source_path, f"owner authorization source {source_path.name}"
            )
            if value is None:
                continue
            source_values[source_path] = value
            self.register_unique(
                seen_authorization_ids,
                self.normalized_identifier(value.get("authorization_id")),
                "authorization_id",
                source_path,
            )
            origin = value.get("source")
            if isinstance(origin, dict):
                channel = self.normalized_identifier(origin.get("channel"))
                record_id = self.normalized_identifier(origin.get("record_id"))
                locator = (
                    (channel.casefold(), record_id)
                    if channel is not None and record_id is not None
                    else None
                )
                self.register_unique(
                    seen_owner_source_locators,
                    locator,
                    "owner source locator",
                    source_path,
                )
            approval_path = approval_index.get(self.binding_key(value.get("approval")))
            if approval_path is None:
                self.fail(
                    f"owner authorization source {source_path.name} must bind "
                    "exactly one discovered approval"
                )
            else:
                sources_by_approval[approval_path].append(source_path)

        for decision_path in decisions:
            value = self.load_json(
                decision_path, f"publication owner decision {decision_path.name}"
            )
            if value is None:
                continue
            self.register_unique(
                seen_decision_ids,
                self.normalized_identifier(value.get("decision_id")),
                "decision_id",
                decision_path,
            )
            approval_path = approval_index.get(self.binding_key(value.get("approval")))
            if approval_path is None:
                self.fail(
                    f"publication owner decision {decision_path.name} must bind "
                    "exactly one discovered approval"
                )
            else:
                decisions_by_approval[approval_path].append(decision_path)
            source_path = source_index.get(
                self.binding_key(value.get("authorization_source"))
            )
            if source_path is None:
                self.fail(
                    f"publication owner decision {decision_path.name} must bind "
                    "exactly one discovered owner authorization source"
                )
            else:
                decisions_by_source[source_path].append(decision_path)
                source_approval = self.binding_key(
                    source_values.get(source_path, {}).get("approval")
                )
                if approval_path is not None and source_approval not in approval_index:
                    self.fail(
                        f"publication owner decision {decision_path.name} uses an "
                        "authorization source without an exact approval"
                    )
                elif (
                    approval_path is not None
                    and approval_index.get(source_approval) != approval_path
                ):
                    self.fail(
                        f"publication owner decision {decision_path.name} and its "
                        "authorization source bind different approvals"
                    )

        for receipt_path in receipts:
            value = self.load_json(receipt_path, f"publication receipt {receipt_path.name}")
            if value is not None:
                self.register_unique(
                    seen_receipt_ids,
                    self.normalized_identifier(value.get("receipt_id")),
                    "receipt_id",
                    receipt_path,
                )
                approval_path = approval_index.get(self.binding_key(value.get("scope")))
                if approval_path is None:
                    self.fail(
                        f"publication receipt {receipt_path.name} must bind exactly one "
                        "discovered approval"
                    )
                else:
                    receipts_by_approval[approval_path].append(receipt_path)
                decision_path = decision_index.get(
                    self.binding_key(value.get("owner_decision"))
                )
                if decision_path is None:
                    self.fail(
                        f"publication receipt {receipt_path.name} must bind exactly one "
                        "discovered owner decision"
                    )
                else:
                    receipts_by_decision[decision_path].append(receipt_path)
                external = value.get("external_receipt")
                if isinstance(external, dict):
                    platform = self.normalized_identifier(value.get("platform"))
                    external_post_id = self.normalized_identifier(
                        external.get("external_post_id")
                    )
                    external_url = self.normalized_identifier(
                        external.get("external_url")
                    )
                    post_key = (
                        (platform.casefold(), external_post_id)
                        if platform is not None and external_post_id is not None
                        else None
                    )
                    self.register_unique(
                        seen_external_post_ids,
                        post_key,
                        "platform external post ID",
                        receipt_path,
                    )
                    self.register_unique(
                        seen_external_urls,
                        external_url,
                        "platform external URL",
                        receipt_path,
                    )
                response_path = response_index.get(
                    self.binding_key(
                        external.get("platform_response")
                        if isinstance(external, dict)
                        else None
                    )
                )
                if response_path is None:
                    self.fail(
                        f"publication receipt {receipt_path.name} must bind exactly one "
                        "discovered platform response"
                    )
                else:
                    receipts_by_response[response_path].append(receipt_path)
            receipt_audit = PublicationAudit(self.root)
            receipt_audit.audit_receipt_chain(receipt_path)
            self.failures.extend(receipt_audit.failures)

        for source_path, bound_decisions in decisions_by_source.items():
            if len(bound_decisions) != 1:
                self.fail(
                    f"owner authorization source {source_path.name} must be bound by "
                    "exactly one owner decision"
                )
        for response_path, bound_receipts in receipts_by_response.items():
            if len(bound_receipts) != 1:
                self.fail(
                    f"platform response {response_path.name} must be bound by exactly "
                    "one publication receipt"
                )

        unconsumed_approvals: list[Path] = []
        for approval_path in approvals:
            bound_sources = sources_by_approval[approval_path]
            bound_decisions = decisions_by_approval[approval_path]
            bound_receipts = receipts_by_approval[approval_path]
            if len(bound_sources) != 1:
                self.fail(
                    f"publication scope {approval_path.name} must have exactly one "
                    "owner authorization source"
                )
            if len(bound_decisions) != 1:
                self.fail(
                    f"publication scope {approval_path.name} must have exactly one "
                    "owner decision"
                )
            if len(bound_receipts) > 1:
                self.fail(
                    f"publication scope {approval_path.name} is consumed by more than "
                    "one publication receipt"
                )
            if not bound_receipts and len(bound_decisions) == 1:
                unconsumed_approvals.append(approval_path)
                scope_audit = PublicationAudit(self.root)
                approval = scope_audit.load_json(
                    approval_path, f"publication scope {approval_path.name}"
                )
                if approval is not None:
                    scope_audit.audit_scope(approval_path, approval)
                    scope_audit.audit_owner_decision(bound_decisions[0])
                self.failures.extend(scope_audit.failures)
            if bound_receipts and len(bound_decisions) == 1:
                if receipts_by_decision[bound_decisions[0]] != bound_receipts:
                    self.fail(
                        f"publication scope {approval_path.name} receipt does not bind "
                        "its sole owner decision"
                    )
        if len(unconsumed_approvals) > 1:
            self.fail(
                "publication inventory has more than one unconsumed owner-approved scope"
            )

    def run(self, approval_path: Path, decision_path: Path | None = None) -> None:
        controlled = self.control_file(
            approval_path, "publication scope", r"approval-v\d+\.json"
        )
        if controlled is None:
            return
        approval = self.load_json(controlled, "publication scope")
        if approval is None:
            return
        self.audit_scope(controlled, approval)
        self.audit_owner_decision(decision_path)
        self.audit_consumption()
        inventory = PublicationAudit(self.root)
        inventory.audit_inventory()
        self.failures.extend(inventory.failures)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--approval", type=Path, help="exact publication-scope JSON; default discovers approval-v*.json"
    )
    parser.add_argument(
        "--decision", type=Path, help="separate exact owner-decision JSON; default discovers a matching record"
    )
    parser.add_argument(
        "--receipt",
        type=Path,
        help="validate one immutable publication receipt and its complete authority chain",
    )
    parser.add_argument(
        "--inventory",
        action="store_true",
        help="validate the complete publication authority and receipt graph",
    )
    parser.add_argument("--print-scope", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.root.expanduser().resolve()
    root_audit = PublicationAudit(root)
    root_audit.audit_publication_root()
    if root_audit.failures:
        for failure in root_audit.failures:
            print(f"FAIL  {failure}")
        verdict = "Publication inventory verdict" if args.inventory else "Publication gate verdict"
        print(f"{verdict}: FAIL")
        return FAIL
    if args.inventory:
        if (
            args.approval is not None
            or args.decision is not None
            or args.receipt is not None
            or args.print_scope
        ):
            print("FAIL  --inventory cannot be combined with other audit modes")
            return FAIL
        audit = PublicationAudit(root)
        audit.audit_inventory()
        if audit.failures:
            for failure in audit.failures:
                print(f"FAIL  {failure}")
            print("Publication inventory verdict: FAIL")
            return FAIL
        print("Publication inventory verdict: VALID")
        return READY
    if args.receipt is not None:
        if args.approval is not None or args.decision is not None or args.print_scope:
            print("FAIL  --receipt cannot be combined with preflight options")
            return FAIL
        receipt = args.receipt if args.receipt.is_absolute() else root / args.receipt
        audit = PublicationAudit(root)
        audit.audit_receipt_chain(receipt)
        inventory = PublicationAudit(root)
        inventory.audit_inventory()
        audit.failures.extend(inventory.failures)
        if audit.failures:
            for failure in audit.failures:
                print(f"FAIL  {failure}")
            print("Publication receipt verdict: FAIL")
            return FAIL
        print("Publication receipt verdict: VALID")
        return READY
    if args.approval:
        approval_paths = [
            args.approval if args.approval.is_absolute() else root / args.approval
        ]
    else:
        approval_paths = sorted((root / PUBLICATION_DIR).glob("approval-v*.json"))
    if not approval_paths:
        print("Publication gate verdict: INCOMPLETE — no exact-artifact scope exists")
        return INCOMPLETE
    if len(approval_paths) != 1:
        print("FAIL  publication preflight requires exactly one scope candidate")
        print("Publication gate verdict: FAIL")
        return FAIL
    if args.print_scope:
        try:
            value = json.loads(approval_paths[0].read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"FAIL  cannot read publication scope: {exc}", file=sys.stderr)
            return FAIL
        if not isinstance(value, dict):
            print("FAIL  publication scope must be a JSON object", file=sys.stderr)
            return FAIL
        print(scope_sha(value))
        return READY
    decision = None
    if args.decision is not None:
        decision = args.decision if args.decision.is_absolute() else root / args.decision
    audit = PublicationAudit(root)
    audit.run(approval_paths[0], decision)
    if audit.failures:
        for failure in audit.failures:
            print(f"FAIL  {failure}")
        print("Publication gate verdict: FAIL")
        return FAIL
    print(
        "PASS  exact artifacts, governed delivery, active clearance, copy, destination, "
        "separate owner authority, expiry, and unused single-action scope match"
    )
    print("Publication gate verdict: READY")
    return READY


if __name__ == "__main__":
    raise SystemExit(main())
