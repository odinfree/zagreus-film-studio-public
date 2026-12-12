#!/usr/bin/env python3
"""Audit split v2 transaction, human review, and select-promotion records."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


READY = 0
FAIL = 1
INCOMPLETE = 2
SHA = re.compile(r"[0-9a-f]{64}")
EXPLICIT_SHORT_OWNER_APPROVALS = {"approve", "approved", "ok", "yes", "go", "again", "yes go"}
REQUIRED_CHECKS = {
    "reference_match",
    "artifacts",
    "camera",
    "dialogue",
    "accent",
    "lip_sync",
    "neighboring_cut",
}
CONDITIONAL_CHECKS = {"dialogue", "accent", "lip_sync"}
NATIVE_PLAYBACK_CHECKS = {"dialogue", "accent", "lip_sync"}
VIDEO_SUFFIXES = {".mp4", ".mov", ".mxf", ".mkv", ".webm", ".m4v"}
CHECK_EVIDENCE_POLICY = {
    "reference_match": {
        "allowed": {"structured_analysis", "native_playback"},
        "required": {"structured_analysis"},
    },
    "artifacts": {
        "allowed": {
            "structured_analysis",
            "hook_frame",
            "timeline_frame",
            "contact_sheet",
            "native_playback",
        },
        "required": {"native_playback"},
    },
    "camera": {
        "allowed": {"structured_analysis", "timeline_frame", "native_playback"},
        "required": {"native_playback"},
    },
    "dialogue": {
        "allowed": {"native_playback", "audio_playback", "transcript"},
        "required": {"native_playback"},
    },
    "accent": {
        "allowed": {"native_playback", "audio_playback"},
        "required": {"native_playback"},
    },
    "lip_sync": {
        "allowed": {"native_playback"},
        "required": {"native_playback"},
    },
    "neighboring_cut": {
        "allowed": {"creative_brief", "native_playback"},
        "required": {"native_playback"},
    },
}
SELECT_GRANTS = {
    "select": True,
    "production_lock": False,
    "upload": False,
    "paid_generation": False,
    "publication": False,
}
RECEIPT_FIELDS = {
    "schema_version",
    "record_type",
    "transaction_id",
    "project_name",
    "shot_id",
    "shot_revision",
    "attempt",
    "plan",
    "authorization",
    "intent",
    "provider",
    "route",
    "model_id",
    "prediction_id",
    "submitted_at",
    "completed_at",
    "terminal_status",
    "failure",
    "status_history",
    "cost",
    "outputs",
}
STATUS_EVENT_FIELDS = {"status", "at"}
COST_FIELDS = {
    "estimated",
    "currency",
    "charge_status",
    "observed_charge",
    "pending_reason",
}
OUTPUT_FIELDS = {"path", "sha256", "size_bytes", "provenance", "rights"}
PROVENANCE_FIELDS = {
    "source_id",
    "provider",
    "route",
    "model_id",
    "prediction_id",
    "output_index",
}
OUTPUT_RIGHTS_FIELDS = {"status", "evidence_path", "evidence_sha256"}
REVIEW_FIELDS = {
    "schema_version",
    "record_type",
    "decision_id",
    "scope",
    "status",
    "receipt",
    "output",
    "review_manifest",
    "human_review_surface",
    "decision_source",
    "applicability",
    "checks",
    "reviewer",
    "reviewed_at",
    "grants",
}
REVIEW_CHECK_FIELDS = {"status", "rationale", "evidence"}
PROMOTION_FIELDS = {
    "schema_version",
    "record_type",
    "promotion_id",
    "receipt",
    "review_decision",
    "decision_source",
    "source_output",
    "select",
    "byte_identical",
    "promoted_by",
    "promoted_at",
}
TERMINAL_STATUSES = {"completed", "succeeded", "failed", "canceled", "cancelled"}
SUCCESS_TERMINAL_STATUSES = {"completed", "succeeded"}
FAILURE_FIELDS = {"code", "reason"}
PAID_AUTHORIZATION_FIELDS = {
    "schema_version",
    "record_type",
    "authorization_id",
    "decision",
    "authorization_source",
    "transaction_id",
    "plan",
    "authorized_at",
    "expires_at",
    "run_count",
    "max_cost",
    "currency",
    "grants",
}
OWNER_PAID_SOURCE_FIELDS = {
    "schema_version",
    "record_type",
    "authorization_source_id",
    "authority_kind",
    "source_channel",
    "durable_record_id",
    "owner_identity",
    "source_statement",
    "decided_at",
    "transaction_id",
    "plan",
    "run_count",
    "max_cost",
    "currency",
    "grants",
}
PAID_GRANT_FIELDS = {
    "upload",
    "paid_generation",
    "retry",
    "extra_take",
    "production_lock",
    "publication",
}
FORBIDDEN_RECEIPT_FIELDS = {
    "verdict",
    "review_state",
    "accepted_select_path",
    "select_path",
    "publication_approved",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if result.tzinfo is None:
        return None
    return result.astimezone(timezone.utc)


def decimal_money(value: Any) -> Decimal | None:
    if not isinstance(value, str) or re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]{1,8})?", value) is None:
        return None
    try:
        result = Decimal(value)
    except InvalidOperation:
        return None
    return result if result.is_finite() and result >= 0 else None


class TransactionAudit:
    def __init__(self, root: Path) -> None:
        self.invocation_root = Path(os.path.abspath(root.expanduser()))
        self.root = self.invocation_root.resolve()
        self.failures: list[str] = []
        self.receipt: dict[str, Any] | None = None
        self.receipt_path: Path | None = None

    def fail(self, message: str) -> None:
        self.failures.append(message)

    def file(self, raw: Any, expected: Any, label: str) -> Path | None:
        if not isinstance(raw, str) or not raw or Path(raw).is_absolute():
            self.fail(f"{label} path must be repository-relative")
            return None
        path = Path(os.path.abspath(self.root / raw))
        try:
            relative = path.relative_to(self.root)
        except ValueError:
            self.fail(f"{label} path escapes the repository")
            return None
        cursor = self.root
        for part in relative.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                self.fail(f"{label} path contains a symlink")
                return None
        if not path.is_file():
            self.fail(f"{label} file is missing: {raw}")
            return None
        if not isinstance(expected, str) or SHA.fullmatch(expected) is None:
            self.fail(f"{label} has an invalid SHA-256")
        elif digest(path) != expected:
            self.fail(f"{label} bytes differ from the bound SHA-256")
        return path

    def binding(self, value: Any, label: str) -> Path | None:
        if not isinstance(value, dict) or set(value) != {"path", "sha256"}:
            self.fail(f"{label} must contain exactly path and sha256")
            return None
        return self.file(value.get("path"), value.get("sha256"), label)

    def evidence_binding(self, value: Any, label: str) -> Path | None:
        if not isinstance(value, dict) or set(value) != {"path", "sha256", "kind"}:
            self.fail(f"{label} must contain exactly path, sha256, and kind")
            return None
        if not isinstance(value.get("kind"), str) or not value["kind"]:
            self.fail(f"{label} has no evidence kind")
        return self.file(value.get("path"), value.get("sha256"), label)

    def owner_decision_source(
        self,
        binding: Any,
        review: dict[str, Any],
        receipt_binding: Any,
        output_binding: Any,
        manifest_binding: Any,
    ) -> tuple[dict[str, Any] | None, Path | None]:
        path = self.binding(binding, "owner decision source")
        if path is None:
            return None, None
        try:
            path.relative_to(self.root / "docs" / "reviews")
        except ValueError:
            self.fail("owner decision source must remain under docs/reviews/")
        if re.fullmatch(r"owner-decision-source-v\d{3}\.json", path.name) is None:
            self.fail("owner decision source must be an immutable JSON artifact, not prose")
            return None, path
        source = self.json(path, "owner decision source")
        if source is None:
            return None, path
        decided_at = parse_time(source.get("decided_at"))
        required_fields = {
            "schema_version",
            "record_type",
            "decision_source_id",
            "authority_kind",
            "owner_identity",
            "source_statement",
            "decided_at",
            "transaction_id",
            "receipt",
            "output",
            "review_manifest",
            "decision",
            "native_playback",
            "grants",
        }
        if set(source) != required_fields:
            self.fail("owner decision source has missing or ungoverned fields")
        if (
            source.get("schema_version") != 1
            or source.get("record_type") != "owner-review-decision-source"
            or source.get("authority_kind") != "direct-owner-decision"
            or not isinstance(source.get("decision_source_id"), str)
            or not source.get("decision_source_id")
            or not isinstance(source.get("owner_identity"), str)
            or not source.get("owner_identity")
            or not isinstance(source.get("source_statement"), str)
            or len(source.get("source_statement", "").strip()) < 8
            or decided_at is None
        ):
            self.fail("owner decision source identity, statement, or timestamp is invalid")
        completed_at = parse_time(self.receipt.get("completed_at"))
        if (
            decided_at is not None
            and (
                decided_at > datetime.now(timezone.utc)
                or (completed_at is not None and decided_at < completed_at)
            )
        ):
            self.fail(
                "owner decision source is future-dated or predates transaction completion"
            )
        if source.get("transaction_id") != self.receipt.get("transaction_id"):
            self.fail("owner decision source transaction differs from the receipt")
        if source.get("receipt") != receipt_binding:
            self.fail("owner decision source receipt differs from the review")
        if source.get("output") != output_binding:
            self.fail("owner decision source output differs from the review")
        if source.get("review_manifest") != manifest_binding:
            self.fail("owner decision source manifest differs from the review")
        decision = source.get("decision")
        intended_select_path = (
            decision.get("intended_select_path") if isinstance(decision, dict) else None
        )
        if (
            not isinstance(decision, dict)
            or set(decision)
            != {"scope", "value", "review_decision_id", "intended_select_path"}
            or decision.get("scope") != "select"
            or decision.get("value") != "accept-output-for-select"
            or not isinstance(decision.get("review_decision_id"), str)
            or not decision.get("review_decision_id")
            or decision.get("review_decision_id") != review.get("decision_id")
            or not isinstance(intended_select_path, str)
            or not intended_select_path
            or Path(intended_select_path).is_absolute()
            or not intended_select_path.startswith("selects/")
        ):
            self.fail("owner decision source does not record the exact review/select decision")
        native = source.get("native_playback")
        applicability = review.get("applicability")
        expected_lenses = (
            sorted(name for name in NATIVE_PLAYBACK_CHECKS if applicability.get(name) is True)
            if isinstance(applicability, dict)
            else []
        )
        if (
            not isinstance(native, dict)
            or set(native) != {"completed", "media", "lenses"}
            or native.get("completed") is not True
            or native.get("media") != output_binding
            or native.get("lenses") != expected_lenses
        ):
            self.fail("owner decision source lacks exact native-playback evidence and lenses")
        if source.get("grants") != SELECT_GRANTS:
            self.fail("owner decision source grants more than select promotion")
        return source, path

    def owner_paid_authorization_source(
        self,
        binding: Any,
        *,
        transaction_id: Any,
        plan_binding: Any,
        submitted: datetime | None,
    ) -> tuple[dict[str, Any] | None, Path | None]:
        path = self.binding(binding, "owner paid authorization source")
        if path is None:
            return None, None
        paid_source_root = self.root / "docs" / "transactions" / "authorizations"
        try:
            relative = path.relative_to(paid_source_root)
        except ValueError:
            self.fail(
                "owner paid authorization source must remain under "
                "docs/transactions/authorizations/<transaction-id>/"
            )
            return None, path
        if (
            len(relative.parts) != 2
            or relative.parts[0] != transaction_id
            or re.fullmatch(
                r"owner-paid-authorization-source-v\d{3}\.json", path.name
            )
            is None
        ):
            self.fail(
                "owner paid authorization source must use the canonical versioned "
                "transaction path"
            )
            return None, path
        source = self.json(path, "owner paid authorization source")
        if source is None:
            return None, path
        if set(source) != OWNER_PAID_SOURCE_FIELDS:
            self.fail(
                "owner paid authorization source has missing or ungoverned fields"
            )
        decided_at = parse_time(source.get("decided_at"))
        source_statement = source.get("source_statement")
        source_statement_valid = isinstance(source_statement, str) and (
            len(source_statement.strip()) >= 16
            or source_statement.strip().casefold() in EXPLICIT_SHORT_OWNER_APPROVALS
        )
        if (
            source.get("schema_version") != 1
            or source.get("record_type")
            != "owner-paid-transaction-authorization-source"
            or source.get("authority_kind") != "direct-owner-decision"
            or not isinstance(source.get("authorization_source_id"), str)
            or not source["authorization_source_id"].strip()
            or not isinstance(source.get("source_channel"), str)
            or re.fullmatch(r"[a-z][a-z0-9-]{1,63}", source["source_channel"])
            is None
            or not isinstance(source.get("durable_record_id"), str)
            or len(source["durable_record_id"].strip()) < 8
            or not isinstance(source.get("owner_identity"), str)
            or not source["owner_identity"].strip()
            or not source_statement_valid
            or decided_at is None
        ):
            self.fail(
                "owner paid authorization source identity, channel, durable record, "
                "statement, or timestamp is invalid"
            )
        if decided_at is not None and (
            decided_at > datetime.now(timezone.utc)
            or (submitted is not None and decided_at > submitted)
        ):
            self.fail(
                "owner paid authorization source is future-dated or postdates submission"
            )
        if source.get("transaction_id") != transaction_id:
            self.fail("owner paid authorization source transaction differs from receipt")
        if source.get("plan") != plan_binding:
            self.fail("owner paid authorization source does not bind the exact plan")
        self.validate_paid_grants(source.get("grants"), "owner paid authorization source")
        return source, path

    def validate_paid_grants(self, value: Any, label: str) -> bool:
        valid = (
            isinstance(value, dict)
            and set(value) == PAID_GRANT_FIELDS
            and isinstance(value.get("upload"), bool)
            and value.get("paid_generation") is True
            and value.get("retry") is False
            and value.get("extra_take") is False
            and value.get("production_lock") is False
            and value.get("publication") is False
        )
        if not valid:
            self.fail(f"{label} grants exceed one paid run")
        return valid

    def audit_owner_paid_source_inventory(self) -> None:
        inventory_root = self.root / "docs" / "transactions" / "authorizations"
        if not inventory_root.exists():
            return
        source_ids: dict[str, Path] = {}
        durable_records: dict[tuple[str, str], Path] = {}
        for path in sorted(inventory_root.rglob("*.json")):
            if (
                re.fullmatch(
                    r"owner-paid-authorization-source-v\d{3}\.json", path.name
                )
                is None
            ):
                continue
            relative = path.relative_to(self.root)
            cursor = self.root
            linked = False
            for part in relative.parts:
                cursor = cursor / part
                if cursor.is_symlink():
                    self.fail("owner paid authorization inventory contains a symlink")
                    linked = True
                    break
            if linked:
                continue
            source = self.json(path, "owner paid authorization inventory record")
            if source is None:
                continue
            source_relative = path.relative_to(inventory_root)
            transaction_id = source.get("transaction_id")
            source_id = source.get("authorization_source_id")
            channel = source.get("source_channel")
            durable_id = source.get("durable_record_id")
            if (
                len(source_relative.parts) != 2
                or set(source) != OWNER_PAID_SOURCE_FIELDS
                or source.get("schema_version") != 1
                or source.get("record_type")
                != "owner-paid-transaction-authorization-source"
                or source.get("authority_kind") != "direct-owner-decision"
                or not isinstance(transaction_id, str)
                or not transaction_id
                or source_relative.parts[0] != transaction_id
                or not isinstance(source_id, str)
                or re.fullmatch(
                    re.escape(transaction_id) + r"-OWNER-PAID-SOURCE-\d{3}",
                    source_id,
                )
                is None
                or not isinstance(channel, str)
                or re.fullmatch(r"[a-z][a-z0-9-]{1,63}", channel) is None
                or not isinstance(durable_id, str)
                or len(durable_id.strip()) < 8
            ):
                self.fail(
                    "owner paid authorization inventory contains a malformed or "
                    "non-transaction-prefixed source"
                )
                continue
            if source_id in source_ids:
                self.fail(
                    "owner paid authorization_source_id is reused across repository "
                    f"records: {source_ids[source_id].relative_to(self.root)} and "
                    f"{path.relative_to(self.root)}"
                )
            else:
                source_ids[source_id] = path
            durable_key = (channel, durable_id)
            if durable_key in durable_records:
                self.fail(
                    "owner paid source channel and durable record ID are reused across "
                    f"repository records: {durable_records[durable_key].relative_to(self.root)} "
                    f"and {path.relative_to(self.root)}"
                )
            else:
                durable_records[durable_key] = path

    def control_receipt(self, raw: Path) -> Path | None:
        candidate = Path(os.path.abspath(raw))
        try:
            relative = candidate.relative_to(self.root / "generations")
        except ValueError:
            self.fail("transaction receipt must remain inside generations/")
            return None
        cursor = self.root / "generations"
        for part in relative.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                self.fail("transaction receipt path contains a symlink")
                return None
        if candidate.name != "transaction-receipt.json" or not candidate.is_file():
            self.fail("transaction receipt must be an existing transaction-receipt.json")
            return None
        return candidate

    def control_review_record(
        self, raw: Path, *, pattern: str, label: str
    ) -> Path | None:
        lexical = Path(os.path.abspath(raw))
        candidate: Path | None = None
        for base in (self.invocation_root, self.root):
            try:
                relative = lexical.relative_to(base)
            except ValueError:
                continue
            candidate = self.root / relative
            break
        if candidate is None:
            self.fail(f"{label} must remain inside docs/reviews/")
            return None
        review_root = self.root / "docs" / "reviews"
        try:
            candidate.relative_to(review_root)
            root_relative = candidate.relative_to(self.root)
        except ValueError:
            self.fail(f"{label} must remain inside docs/reviews/")
            return None
        cursor = self.root
        for part in root_relative.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                self.fail(f"{label} path contains a symlink")
                return None
        if re.fullmatch(pattern, candidate.name) is None or not candidate.is_file():
            self.fail(f"{label} must be an existing versioned JSON record")
            return None
        return candidate

    def json(self, path: Path, label: str) -> dict[str, Any] | None:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            self.fail(f"cannot read {label}: {exc}")
            return None
        if not isinstance(value, dict):
            self.fail(f"{label} must be a JSON object")
            return None
        return value

    def transaction(self, receipt_path: Path) -> None:
        controlled = self.control_receipt(receipt_path)
        if controlled is None:
            return
        receipt_path = controlled
        value = self.json(receipt_path, "transaction receipt")
        if value is None:
            return
        self.receipt = value
        self.receipt_path = receipt_path
        self.audit_owner_paid_source_inventory()
        if (
            value.get("schema_version") != 2
            or value.get("record_type") != "provider-transaction-receipt"
        ):
            self.fail("transaction receipt must use the split v2 schema")
        if set(value) != RECEIPT_FIELDS:
            self.fail("transaction receipt top-level shape contains missing or ungoverned fields")
        forbidden = FORBIDDEN_RECEIPT_FIELDS.intersection(value)
        if forbidden:
            self.fail(
                "immutable transaction receipt contains creative/publication fields: "
                + ", ".join(sorted(forbidden))
            )
        for field in (
            "transaction_id",
            "project_name",
            "shot_id",
            "provider",
            "route",
            "model_id",
            "prediction_id",
            "terminal_status",
        ):
            if not isinstance(value.get(field), str) or not value[field]:
                self.fail(f"transaction receipt lacks {field}")
        if (
            not isinstance(value.get("shot_revision"), int)
            or isinstance(value.get("shot_revision"), bool)
            or value["shot_revision"] < 1
            or not isinstance(value.get("attempt"), int)
            or isinstance(value.get("attempt"), bool)
            or not 1 <= value["attempt"] <= 15
        ):
            self.fail("transaction receipt has an invalid revision or attempt")
        plan_path = self.binding(value.get("plan"), "transaction plan")
        authorization_path = self.binding(
            value.get("authorization"), "transaction authorization"
        )
        intent_path = self.binding(value.get("intent"), "transaction intent")
        plan = self.json(plan_path, "transaction plan") if plan_path else None
        authorization = (
            self.json(authorization_path, "transaction authorization")
            if authorization_path
            else None
        )
        if authorization_path is not None and authorization_path != receipt_path.parent / "authorization.json":
            self.fail("transaction authorization must be authorization.json in its attempt directory")
        intent = self.json(intent_path, "transaction intent") if intent_path else None
        plan_sha = value.get("plan", {}).get("sha256") if isinstance(value.get("plan"), dict) else None
        auth_sha = value.get("authorization", {}).get("sha256") if isinstance(value.get("authorization"), dict) else None
        submitted = parse_time(value.get("submitted_at"))
        completed = parse_time(value.get("completed_at"))
        if (
            submitted is None
            or completed is None
            or completed < submitted
            or submitted > datetime.now(timezone.utc)
            or completed > datetime.now(timezone.utc)
        ):
            self.fail("transaction submission/completion chronology is invalid")
        cost = value.get("cost")
        receipt_estimate = (
            decimal_money(cost.get("estimated")) if isinstance(cost, dict) else None
        )
        receipt_currency = cost.get("currency") if isinstance(cost, dict) else None
        if isinstance(plan, dict) and any(
            plan.get(field) != expected
            for field, expected in (
                ("transaction_id", value.get("transaction_id")),
                ("project_name", value.get("project_name")),
                ("provider", value.get("provider")),
                ("route", value.get("route")),
                ("model_id", value.get("model_id")),
                (
                    "estimated_cost",
                    cost.get("estimated") if isinstance(cost, dict) else None,
                ),
                (
                    "currency",
                    cost.get("currency") if isinstance(cost, dict) else None,
                ),
            )
        ):
            self.fail("transaction plan identity, route, model, or cost differs from receipt")
        if isinstance(plan, dict) and (
            decimal_money(plan.get("estimated_cost")) is None
            or decimal_money(plan.get("estimated_cost")) != receipt_estimate
        ):
            self.fail("transaction plan estimated cost is not canonically bound to the receipt")
        authorization_ceiling: Decimal | None = None
        if not isinstance(authorization, dict):
            pass
        else:
            if set(authorization) != PAID_AUTHORIZATION_FIELDS:
                self.fail("transaction authorization has missing or ungoverned fields")
            if (
                authorization.get("schema_version") != 2
                or authorization.get("record_type") != "paid-transaction-authorization"
                or not isinstance(authorization.get("authorization_id"), str)
                or re.fullmatch(
                    re.escape(str(value.get("transaction_id")))
                    + r"-PAID-AUTHORIZATION-\d{3}",
                    authorization["authorization_id"],
                )
                is None
                or authorization.get("decision") != "approved"
                or authorization.get("transaction_id") != value.get("transaction_id")
                or authorization.get("plan") != value.get("plan")
                or not isinstance(authorization.get("run_count"), int)
                or isinstance(authorization.get("run_count"), bool)
                or authorization.get("run_count") != 1
                or authorization.get("currency") != receipt_currency
            ):
                self.fail(
                    "authorization does not bind the exact transaction, one-run plan, "
                    "currency, and transaction-prefixed authorization ID"
                )
            self.validate_paid_grants(
                authorization.get("grants"), "transaction authorization"
            )
            source, _ = self.owner_paid_authorization_source(
                authorization.get("authorization_source"),
                transaction_id=value.get("transaction_id"),
                plan_binding=value.get("plan"),
                submitted=submitted,
            )
            authorized = parse_time(authorization.get("authorized_at"))
            expires = parse_time(authorization.get("expires_at"))
            if (
                authorized is None
                or expires is None
                or submitted is None
                or authorized > datetime.now(timezone.utc)
                or authorized > submitted
                or expires <= submitted
                or expires <= authorized
            ):
                self.fail(
                    "authorization is future-dated or does not predate and remain "
                    "active at provider submission"
                )
            authorization_ceiling = decimal_money(authorization.get("max_cost"))
            if authorization_ceiling is None or receipt_estimate is None:
                self.fail("authorization or receipt cost is not a canonical finite decimal")
            elif authorization_ceiling < receipt_estimate:
                self.fail("estimated cost exceeds exact authorization ceiling")
            if isinstance(source, dict):
                source_decided = parse_time(source.get("decided_at"))
                if (
                    source_decided is not None
                    and authorized is not None
                    and source_decided > authorized
                ):
                    self.fail("transaction authorization predates its direct-owner source")
                for field in ("run_count", "max_cost", "currency", "grants"):
                    if source.get(field) != authorization.get(field):
                        self.fail(
                            "transaction authorization differs from its direct-owner "
                            f"source for {field}"
                        )
        if not isinstance(intent, dict):
            pass
        elif (
            intent.get("state") != "prediction-id-persisted"
            or intent.get("plan_sha256") != plan_sha
            or intent.get("authorization_sha256") != auth_sha
            or intent.get("prediction_id") != value.get("prediction_id")
        ):
            self.fail("submit intent does not bind plan, authorization, and prediction ID")
        else:
            started = parse_time(intent.get("submission_started_at"))
            persisted = parse_time(intent.get("prediction_persisted_at"))
            if (
                started is None
                or persisted is None
                or persisted < started
                or submitted is None
                or started != submitted
            ):
                self.fail("submit intent chronology differs from the receipt")
        status_history = value.get("status_history")
        status_times: list[datetime] = []
        if not isinstance(status_history, list) or not status_history:
            self.fail("transaction receipt lacks status history")
        elif any(
            not isinstance(item, dict)
            or set(item) != STATUS_EVENT_FIELDS
            or not isinstance(item.get("status"), str)
            or not item.get("status")
            or parse_time(item.get("at")) is None
            for item in status_history
        ):
            self.fail("transaction status history contains an invalid event")
        else:
            status_times = [parse_time(item["at"]) for item in status_history]  # type: ignore[list-item]
            if (
                value.get("terminal_status") not in TERMINAL_STATUSES
                or status_history[-1].get("status") != value.get("terminal_status")
                or status_times != sorted(status_times)
                or submitted is None
                or completed is None
                or status_times[0] < submitted
                or status_times[-1] != completed
            ):
                self.fail("transaction status history chronology or terminal state is invalid")
        if (
            not isinstance(cost, dict)
            or set(cost) != COST_FIELDS
            or cost.get("charge_status") not in {
                "observed",
                "pending",
            }
        ):
            self.fail("transaction cost record is incomplete")
        else:
            if (
                decimal_money(cost.get("estimated")) is None
                or not isinstance(cost.get("currency"), str)
                or re.fullmatch(r"[A-Z]{3}", cost["currency"]) is None
            ):
                self.fail("transaction cost estimate or currency is invalid")
            if cost.get("charge_status") == "pending" and (
                cost.get("observed_charge") is not None
                or not isinstance(cost.get("pending_reason"), str)
                or not cost.get("pending_reason")
            ):
                self.fail("pending transaction cost lacks a truthful pending reason")
            if cost.get("charge_status") == "observed" and (
                decimal_money(cost.get("observed_charge")) is None
                or cost.get("pending_reason") is not None
            ):
                self.fail("observed transaction cost lacks one canonical settled amount")
            observed_charge = decimal_money(cost.get("observed_charge"))
            if (
                cost.get("charge_status") == "observed"
                and observed_charge is not None
                and authorization_ceiling is not None
                and observed_charge > authorization_ceiling
            ):
                self.fail("observed transaction charge exceeds exact authorization ceiling")
        outputs = value.get("outputs")
        success = value.get("terminal_status") in SUCCESS_TERMINAL_STATUSES
        failure = value.get("failure")
        if success and failure is not None:
            self.fail("successful transaction must set failure to null")
        if not success and (
            not isinstance(failure, dict)
            or set(failure) != FAILURE_FIELDS
            or not isinstance(failure.get("code"), str)
            or not failure["code"].strip()
            or not isinstance(failure.get("reason"), str)
            or not failure["reason"].strip()
        ):
            self.fail("failed or canceled transaction lacks a canonical failure code and reason")
        if not isinstance(outputs, list) or (success and not outputs):
            self.fail("successful transaction lacks outputs")
            outputs = []
        elif not success and outputs:
            self.fail("failed or canceled transaction must not carry selectable outputs")
        output_paths: set[Path] = set()
        source_ids: set[str] = set()
        for index, output in enumerate(outputs, start=1):
            if not isinstance(output, dict):
                self.fail(f"transaction output {index} is invalid")
                continue
            if set(output) != OUTPUT_FIELDS:
                self.fail(f"transaction output {index} contains missing or ungoverned fields")
            output_path = self.file(
                output.get("path"), output.get("sha256"), f"transaction output {index}"
            )
            if output_path is not None:
                try:
                    output_path.relative_to(receipt_path.parent)
                except ValueError:
                    self.fail(
                        f"transaction output {index} is outside its governed attempt directory"
                    )
                if output_path in output_paths:
                    self.fail("transaction outputs reuse one path")
                output_paths.add(output_path)
                if (
                    not isinstance(output.get("size_bytes"), int)
                    or isinstance(output.get("size_bytes"), bool)
                    or output.get("size_bytes") != output_path.stat().st_size
                ):
                    self.fail(f"transaction output {index} size differs")
            provenance = output.get("provenance")
            expected_source = "%s:%s:output:%02d" % (
                value.get("provider"),
                value.get("prediction_id"),
                index,
            )
            if isinstance(provenance, dict) and isinstance(
                provenance.get("source_id"), str
            ):
                if provenance["source_id"] in source_ids:
                    self.fail("transaction outputs reuse one provenance source ID")
                else:
                    source_ids.add(provenance["source_id"])
            if (
                not isinstance(provenance, dict)
                or set(provenance) != PROVENANCE_FIELDS
                or provenance.get("source_id") != expected_source
                or provenance.get("provider") != value.get("provider")
                or provenance.get("route") != value.get("route")
                or provenance.get("model_id") != value.get("model_id")
                or provenance.get("prediction_id") != value.get("prediction_id")
                or not isinstance(provenance.get("output_index"), int)
                or isinstance(provenance.get("output_index"), bool)
                or provenance.get("output_index") != index
            ):
                self.fail(f"transaction output {index} provenance is invalid")
            rights = output.get("rights")
            if (
                not isinstance(rights, dict)
                or set(rights) != OUTPUT_RIGHTS_FIELDS
                or rights.get("status") != "active"
            ):
                self.fail(f"transaction output {index} lacks active rights evidence")
            else:
                rights_path = self.file(
                    rights.get("evidence_path"),
                    rights.get("evidence_sha256"),
                    f"transaction output {index} rights",
                )
                rights_value = (
                    self.json(rights_path, f"transaction output {index} rights")
                    if rights_path is not None
                    else None
                )
                if not isinstance(rights_value, dict) or any(
                    rights_value.get(field) != expected
                    for field, expected in (
                        ("schema_version", 1),
                        ("record_type", "provider-output-rights"),
                        ("status", "active"),
                        ("provider", value.get("provider")),
                        ("model_id", value.get("model_id")),
                        ("project_name", value.get("project_name")),
                    )
                ):
                    self.fail(f"transaction output {index} rights scope differs")
                elif (
                    not isinstance(rights_value.get("permitted_use"), str)
                    or not rights_value["permitted_use"].strip()
                    or parse_time(rights_value.get("valid_from")) is None
                    or parse_time(rights_value.get("expires_at")) is None
                    or submitted is None
                    or completed is None
                    or parse_time(rights_value.get("valid_from")) > submitted
                    or parse_time(rights_value.get("expires_at")) < completed
                ):
                    self.fail(f"transaction output {index} rights are not active for the transaction window")

    def select(self, review_path: Path, promotion_path: Path) -> None:
        if self.receipt is None or self.receipt_path is None:
            return
        if self.receipt.get("terminal_status") not in SUCCESS_TERMINAL_STATUSES:
            self.fail("select requires a successfully completed provider transaction")
        controlled_review = self.control_review_record(
            review_path,
            pattern=r"review-decision-v\d{3}\.json",
            label="human review decision",
        )
        controlled_promotion = self.control_review_record(
            promotion_path,
            pattern=r"select-promotion-v\d{3}\.json",
            label="select promotion",
        )
        if controlled_review is None or controlled_promotion is None:
            return
        review_path = controlled_review
        promotion_path = controlled_promotion
        review = self.json(review_path, "human review decision")
        promotion = self.json(promotion_path, "select promotion")
        if review is None or promotion is None:
            return
        if set(review) != REVIEW_FIELDS:
            self.fail("human review decision contains missing or ungoverned fields")
        if (
            review.get("schema_version") != 1
            or review.get("record_type") != "human-review-decision"
            or not isinstance(review.get("decision_id"), str)
            or not review.get("decision_id")
            or review.get("scope") != "select"
            or review.get("status") != "accepted"
        ):
            self.fail("select requires one accepted human review decision")
        receipt_binding = review.get("receipt")
        self.binding(receipt_binding, "review receipt")
        if not isinstance(receipt_binding, dict) or (
            receipt_binding.get("path"), receipt_binding.get("sha256")
        ) != (
            self.receipt_path.relative_to(self.root).as_posix(),
            digest(self.receipt_path),
        ):
            self.fail("human review does not bind the audited transaction receipt")
        output_binding = review.get("output")
        reviewed_output = self.binding(output_binding, "reviewed output")
        output_pairs = {
            (item.get("path"), item.get("sha256"))
            for item in self.receipt.get("outputs", [])
            if isinstance(item, dict)
        }
        if not isinstance(output_binding, dict) or (
            output_binding.get("path"), output_binding.get("sha256")
        ) not in output_pairs:
            self.fail("human review output is not one transaction output")
        manifest_path = self.binding(review.get("review_manifest"), "review evidence manifest")
        human_surface = review.get("human_review_surface")
        self.binding(human_surface, "human review surface")
        evidence_kinds: dict[tuple[str, str], set[str]] = {}

        def register_evidence(raw: Any, evidence_sha: Any, kind: str) -> None:
            if not isinstance(raw, str) or not isinstance(evidence_sha, str):
                return
            path = manifest_path.parent / raw if manifest_path is not None else None
            if path is None:
                return
            try:
                relative = path.relative_to(self.root).as_posix()
            except ValueError:
                return
            evidence_kinds.setdefault((relative, evidence_sha), set()).add(kind)

        if manifest_path is not None:
            completed = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).with_name("audit-review-evidence.py")),
                    "--root",
                    str(self.root),
                    "--manifest",
                    manifest_path.relative_to(self.root).as_posix(),
                ],
                cwd=self.root,
                capture_output=True,
                text=True,
                check=False,
            )
            if completed.returncode != 0:
                self.fail("select review manifest fails the governed review-evidence audit")
            manifest_value = self.json(manifest_path, "review evidence manifest")
            if isinstance(manifest_value, dict):
                registry = manifest_value.get("artifact_sha256")
                artifacts = manifest_value.get("artifacts")
                if isinstance(registry, dict) and isinstance(artifacts, dict):
                    for role, kind in (
                        ("structured_analysis", "structured_analysis"),
                        ("creative_brief", "creative_brief"),
                        ("audio", "audio_playback"),
                        ("transcript", "transcript"),
                        ("contact_sheet", "contact_sheet"),
                        ("hook_sheet", "contact_sheet"),
                    ):
                        raw = artifacts.get(role)
                        register_evidence(raw, registry.get(raw), kind)
                    for record in artifacts.get("hook_frames", []):
                        if isinstance(record, dict):
                            raw = record.get("path")
                            register_evidence(raw, registry.get(raw), "hook_frame")
                    for record in artifacts.get("timeline_frames", []):
                        if isinstance(record, dict):
                            raw = record.get("path")
                            register_evidence(raw, registry.get(raw), "timeline_frame")
        if (
            reviewed_output is not None
            and isinstance(output_binding, dict)
            and reviewed_output.suffix.lower() in VIDEO_SUFFIXES
        ):
            evidence_kinds.setdefault(
                (str(output_binding.get("path")), str(output_binding.get("sha256"))), set()
            ).add("native_playback")

        applicability = review.get("applicability")
        if (
            not isinstance(applicability, dict)
            or set(applicability) != CONDITIONAL_CHECKS
            or any(not isinstance(value, bool) for value in applicability.values())
        ):
            self.fail(
                "human review applicability must explicitly classify dialogue, accent, and lip_sync"
            )
            applicability = {}
        elif applicability["accent"] and not applicability["dialogue"]:
            self.fail("accent cannot be applicable when dialogue is not applicable")
        elif applicability["lip_sync"] and not applicability["dialogue"]:
            self.fail("lip_sync cannot be applicable when dialogue is not applicable")

        checks = review.get("checks")
        if not isinstance(checks, dict) or set(checks) != REQUIRED_CHECKS:
            self.fail("human review lacks the seven canonical checks")
        else:
            for name, check in checks.items():
                applicable = name not in CONDITIONAL_CHECKS or applicability.get(name) is True
                if not isinstance(check, dict):
                    self.fail(f"human review check {name} is invalid")
                    continue
                if set(check) != REVIEW_CHECK_FIELDS:
                    self.fail(
                        f"human review check {name} contains missing or ungoverned fields"
                    )
                if not isinstance(check.get("rationale"), str) or len(check["rationale"].strip()) < 12:
                    self.fail(f"human review check {name} lacks a substantive rationale")
                evidence = check.get("evidence")
                if not applicable:
                    if check.get("status") != "not_applicable" or evidence != []:
                        self.fail(
                            f"human review check {name} must be not_applicable with no evidence"
                        )
                    continue
                if check.get("status") != "pass":
                    self.fail(f"human review check {name} is not pass")
                if not isinstance(evidence, list) or not evidence:
                    self.fail(f"human review check {name} lacks evidence")
                else:
                    observed_kinds: set[str] = set()
                    for index, item in enumerate(evidence, start=1):
                        self.evidence_binding(
                            item, f"review check {name} evidence {index}"
                        )
                        if not isinstance(item, dict):
                            continue
                        key = (str(item.get("path")), str(item.get("sha256")))
                        declared_kind = item.get("kind")
                        actual_kinds = evidence_kinds.get(key, set())
                        if declared_kind not in actual_kinds:
                            self.fail(
                                f"review check {name} evidence {index} kind is not proven by the audited packet"
                            )
                        if declared_kind not in CHECK_EVIDENCE_POLICY[name]["allowed"]:
                            self.fail(
                                f"review check {name} evidence {index} has a disallowed kind"
                            )
                        if isinstance(declared_kind, str):
                            observed_kinds.add(declared_kind)
                    missing = CHECK_EVIDENCE_POLICY[name]["required"] - observed_kinds
                    if missing:
                        self.fail(
                            f"human review check {name} lacks required evidence kind: "
                            + ", ".join(sorted(missing))
                        )
        if (
            isinstance(applicability, dict)
            and any(applicability.get(name) is True for name in NATIVE_PLAYBACK_CHECKS)
            and (
                reviewed_output is None
                or reviewed_output.suffix.lower() not in VIDEO_SUFFIXES
            )
        ):
            self.fail("dialogue, accent, and lip_sync require the reviewed video itself")
        reviewed_at = parse_time(review.get("reviewed_at"))
        transaction_completed = parse_time(self.receipt.get("completed_at"))
        if (
            not isinstance(review.get("reviewer"), str)
            or not review["reviewer"]
            or reviewed_at is None
            or reviewed_at > datetime.now(timezone.utc)
            or (
                transaction_completed is not None
                and reviewed_at < transaction_completed
            )
        ):
            self.fail("human review lacks reviewer or timestamp")
        grants = review.get("grants")
        if grants != SELECT_GRANTS:
            self.fail("human review select grant is missing or improperly grants publication")
        decision_source_binding = review.get("decision_source")
        decision_source, _ = self.owner_decision_source(
            decision_source_binding,
            review,
            receipt_binding,
            output_binding,
            review.get("review_manifest"),
        )
        if isinstance(decision_source, dict) and (
            review.get("reviewer") != decision_source.get("owner_identity")
            or review.get("reviewed_at") != decision_source.get("decided_at")
        ):
            self.fail("human review actor/timestamp differ from the owner decision source")
        if set(promotion) != PROMOTION_FIELDS:
            self.fail("select promotion contains missing or ungoverned fields")
        if (
            promotion.get("schema_version") != 1
            or promotion.get("record_type") != "select-promotion"
            or not isinstance(promotion.get("promotion_id"), str)
            or not promotion.get("promotion_id")
            or promotion.get("byte_identical") is not True
        ):
            self.fail("select promotion header or byte-equality claim is invalid")
        promotion_receipt = promotion.get("receipt")
        self.binding(promotion_receipt, "promotion receipt")
        if not isinstance(promotion_receipt, dict) or promotion_receipt != receipt_binding:
            self.fail("promotion receipt differs from human review")
        review_binding = promotion.get("review_decision")
        self.binding(review_binding, "promotion review decision")
        if not isinstance(review_binding, dict) or review_binding != {
            "path": review_path.relative_to(self.root).as_posix(),
            "sha256": digest(review_path),
        }:
            self.fail("promotion does not bind the accepted review bytes")
        promotion_decision_source = promotion.get("decision_source")
        self.binding(promotion_decision_source, "promotion owner decision source")
        if (
            not isinstance(promotion_decision_source, dict)
            or promotion_decision_source != decision_source_binding
        ):
            self.fail("promotion owner decision source differs from human review")
        source_binding = promotion.get("source_output")
        source_path = self.binding(source_binding, "promotion source output")
        if not isinstance(source_binding, dict) or source_binding != output_binding:
            self.fail("promotion source differs from reviewed output")
        select_binding = promotion.get("select")
        select_path = self.binding(select_binding, "promoted select")
        if select_path is not None:
            try:
                select_path.relative_to(self.root / "selects")
            except ValueError:
                self.fail("promoted select is outside selects/")
            if re.search(r"-v\d+\.[A-Za-z0-9]+$", select_path.name) is None:
                self.fail("promoted select path is not versioned")
            if (
                isinstance(decision_source, dict)
                and (
                    decision_source.get("decision", {}).get("intended_select_path")
                    if isinstance(decision_source.get("decision"), dict)
                    else None
                )
                != select_binding.get("path")
            ):
                self.fail("promoted select path differs from the exact owner decision")
        if (
            source_path is not None
            and select_path is not None
            and digest(source_path) != digest(select_path)
        ):
            self.fail("promoted select bytes differ from the reviewed output")
        promoted_at = parse_time(promotion.get("promoted_at"))
        decided_at = (
            parse_time(decision_source.get("decided_at"))
            if isinstance(decision_source, dict)
            else None
        )
        if (
            not isinstance(promotion.get("promoted_by"), str)
            or not promotion["promoted_by"]
            or promoted_at is None
            or promoted_at > datetime.now(timezone.utc)
        ):
            self.fail("select promotion lacks actor or timestamp")
        elif isinstance(decision_source, dict) and (
            decided_at is None or promoted_at < decided_at
        ):
            self.fail("select promotion predates the owner decision")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--gate", choices=("transaction", "select"), default="transaction")
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--promotion", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    audit = TransactionAudit(args.root)
    root = audit.root
    receipt = args.receipt if args.receipt.is_absolute() else root / args.receipt
    audit.transaction(receipt)
    if args.gate == "select" and (args.review is None or args.promotion is None):
        if audit.failures:
            for failure in audit.failures:
                print(f"FAIL  {failure}")
            return FAIL
        print("Select gate verdict: REVIEW_REQUIRED")
        return INCOMPLETE
    if args.gate == "select":
        review = args.review if args.review.is_absolute() else root / args.review
        promotion = (
            args.promotion if args.promotion.is_absolute() else root / args.promotion
        )
        audit.select(review, promotion)
    if audit.failures:
        for failure in audit.failures:
            print(f"FAIL  {failure}")
        print("Transaction gate verdict: FAIL")
        return FAIL
    if args.gate == "select":
        print("Transaction gate verdict: SELECT_READY")
    else:
        print("Transaction gate verdict: TRANSACTION_VALID; creative review remains separate")
    return READY


if __name__ == "__main__":
    raise SystemExit(main())
