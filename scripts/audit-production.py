#!/usr/bin/env python3
"""Read-only production gates for a governed Zagreus Film Studio project."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple
from urllib.parse import urlparse

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import template_law  # noqa: E402


READY = 0
FAIL = 1
INCOMPLETE = 2

REQUIRED_DIRECTORIES = (
    "assets/characters",
    "assets/locations",
    "assets/props",
    "assets/voices",
    "assets/references",
    "prompts/shot-cards",
    "prompts/compiled",
    "prompts/snapshots",
    "generations",
    "selects",
    "edit/cleanup",
    "color",
    "sound",
    "master/subtitles",
    "docs/stage-exits",
    "docs/rights",
)

REQUIRED_FILES = (
    "docs/project.json",
    "docs/breakdown.md",
    "docs/text-tasks.md",
    "docs/text-tasks.json",
    "docs/bible.md",
    "docs/visual-bible.json",
    "docs/registry.md",
    "docs/registry.json",
    "docs/generation-log.md",
    "docs/generation-log.jsonl",
    "docs/rights-ledger.json",
    "docs/stage-exits.json",
    "docs/production-checklists.md",
    "docs/README",
    "master/delivery-manifest.json",
    "master/archive-manifest.json",
)

FOLDER_LAWS = (
    "Only /selects/ is visible to the edit.",
    "Nobody but the prompt engineer enters /generations/.",
    "Reference files are never renamed; a new version is a new file.",
)

IDENTITY_FIELDS = (
    "scene_shot_id",
    "location",
    "time_of_day",
    "characters",
    "props",
    "description",
    "verbatim_dialogue",
    "running_time",
    "complexity",
)
DIRECTION_FIELDS = (
    "shot_goal",
    "task",
    "dramaturgy",
    "blocking",
    "acting",
    "style_device",
)
CAMERA_FIELDS = (
    "size",
    "movement",
    "lens",
    "angle",
    "cut_type",
    "pace",
    "transition",
)
STYLE_CATEGORIES = (
    "light",
    "color",
    "optics",
    "camera-movement",
    "texture",
    "cutting-tempo",
    "sound",
)
BLOCK_NAMES = (
    "scene-context",
    "active-references",
    "location-map",
    "first-frame-blocking",
    "format-mode",
    "optics",
    "camera-body",
    "action-timing",
    "physics",
    "lighting",
    "audio",
    "character-acting",
    "style-prefix",
    "quality-bar",
    "positive-constraints",
)
GOVERNED_PROVIDER = "atlas-cloud"
GOVERNED_ROUTE = "atlas-rest"
SEEDANCE_RESOLVER_PATH = (
    "tooling/skills/seedance-2-5-skill/scripts/providers/seedance-latest.mjs"
)
SEEDANCE_ROUTES = (
    "text-to-video",
    "image-to-video",
    "reference-to-video",
)
SEEDANCE_COMPATIBILITY_CHECKS = (
    "complete_public_canonical_triplet",
    "schema_model_ids_exact",
    "duration_30_seconds",
    "native_1080p",
    "output_mp4_mov",
    "synchronized_audio",
    "last_frame_return",
    "i2v_first_last_images",
    "i2v_adaptive_ratio",
    "r2v_image_video_audio_references",
    "r2v_reference_edit_extend",
)
SEEDANCE_MODEL_ID = re.compile(
    r"^bytedance/seedance-(\d+(?:\.\d+)*)/"
    r"(text-to-video|image-to-video|reference-to-video)$"
)
STAGE_CHECKS = {
    "breakdown": ("scene_table_complete", "shot_cards_complete", "dialogue_verbatim", "text_tasks_separated"),
    "references": ("asset_boards_complete", "style_boards_complete", "captions_complete", "rights_recorded"),
    "visual-bible-lock": ("relevant_boards_approved", "ban_list_complete", "style_paragraph_approved"),
    "asset-sheets": ("passports_complete", "state_variants_separate", "reference_hashes_recorded"),
    "library": ("stress_tests_passed", "one_active_lock_per_tag", "registry_hashes_verified"),
    "generation": ("approved_cards_only", "gates_passed", "receipts_complete", "selects_decided"),
    "edit": ("selects_only", "unstable_edges_trimmed", "pacing_approved", "continuity_checked"),
    "cleanup": ("repairs_versioned", "identity_preserved", "artifacts_reviewed"),
    "color": ("neighbors_balanced", "creative_grade_approved", "color_space_recorded", "legal_levels_checked"),
    "sound": ("dialogue_cleaned", "effects_rebuilt", "rights_checked", "loudness_measured"),
    "master": ("playback_qc_passed", "technical_specs_recorded", "deliverables_dispositioned", "checksums_verified"),
    "subtitles": ("text_verbatim", "spelling_checked", "timing_checked", "accessibility_reviewed", "format_verified"),
    "delivery": ("applicable_deliverables_present", "technical_specs_recorded", "playback_qc_passed", "checksums_verified"),
    "archive": ("control_plane_complete", "masters_complete", "checksums_verified", "rights_evidence_complete", "two_storage_locations_verified"),
}
STAGE_PREREQUISITES = {
    "references": ("breakdown",),
    "visual-bible-lock": ("references",),
    "asset-sheets": ("visual-bible-lock",),
    "library": ("asset-sheets",),
    "generation": ("library",),
    "edit": ("generation",),
    "cleanup": ("edit",),
    "color": ("cleanup",),
    "sound": ("edit",),
    "subtitles": ("edit",),
    "master": ("color", "sound"),
    "delivery": ("master", "subtitles"),
    "archive": ("delivery",),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(value: str) -> str:
    return sha256_bytes(value.encode("utf-8"))


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def canonical_json_sha256(value: Any) -> str:
    return sha256_text(canonical_json(value))


STRESS_APPROVAL_EXCLUDED_FIELDS = frozenset(
    {
        "source_markdown_path",
        "source_markdown_sha256",
        "approved_by",
        "approved_at",
        "approval_scope_sha256",
    }
)


def stress_approval_scope_sha256(value: Dict[str, Any]) -> str:
    return canonical_json_sha256(
        {
            key: item
            for key, item in value.items()
            if key not in STRESS_APPROVAL_EXCLUDED_FIELDS
        }
    )


def canonical_block_text(name: str, source_values: List[str], contract: Dict[str, Any]) -> str:
    return "Canonical %s: %s\nCONTRACT %s" % (
        name,
        " | ".join(source_values),
        canonical_json(contract),
    )


def nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def valid_sha256(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def parse_timestamp(value: Any) -> Optional[datetime]:
    if not nonempty(value):
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def allowed_by_scope(values: Any, requested: str) -> bool:
    return (
        isinstance(values, list)
        and all(nonempty(item) for item in values)
        and ("*" in values or requested in values)
    )


def flatten_json(value: Any, prefix: str = "") -> Dict[str, Any]:
    if not isinstance(value, dict):
        return {prefix: value}
    result: Dict[str, Any] = {}
    for key in sorted(value):
        path = "%s.%s" % (prefix, key) if prefix else str(key)
        child = value[key]
        if isinstance(child, dict):
            result.update(flatten_json(child, path))
        else:
            result[path] = child
    return result


def numeric_version_key(value: str) -> Tuple[int, ...]:
    return tuple(int(part) for part in value.split("."))


def complete_seedance_families(model_ids: Any) -> Dict[str, Dict[str, str]]:
    if not isinstance(model_ids, list):
        return {}
    families: Dict[str, Dict[str, str]] = {}
    for model_id in model_ids:
        if not nonempty(model_id):
            continue
        match = SEEDANCE_MODEL_ID.fullmatch(str(model_id))
        if match is None:
            continue
        families.setdefault(match.group(1), {})[match.group(2)] = str(model_id)
    return {
        version: routes
        for version, routes in families.items()
        if set(routes) == set(SEEDANCE_ROUTES)
    }


def value_has_json_type(value: Any, expected_type: str) -> bool:
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "object":
        return isinstance(value, dict)
    return False


def atlas_https_url(value: Any) -> bool:
    if not nonempty(value):
        return False
    parsed = urlparse(str(value))
    host = (parsed.hostname or "").lower()
    return (
        parsed.scheme == "https"
        and (host == "atlascloud.ai" or host.endswith(".atlascloud.ai"))
    )


class Auditor:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.project_name: Optional[str] = None
        self.passes: List[str] = []
        self.incomplete: List[str] = []
        self.failures: List[str] = []
        self.voice_passports: Dict[str, Tuple[Path, Dict[str, Any]]] = {}

    def passed(self, message: str) -> None:
        self.passes.append(message)

    def missing(self, message: str) -> None:
        self.incomplete.append(message)

    def failed(self, message: str) -> None:
        self.failures.append(message)

    def secure_path(self, path: Path, label: str, absent_ok: bool = True) -> Optional[Path]:
        """Return a lexically-contained path only when no component is a symlink."""
        candidate = Path(os.path.abspath(str(path)))
        try:
            relative = candidate.relative_to(self.root)
        except ValueError:
            self.failed("%s path escapes the project root: %s" % (label, path))
            return None
        cursor = self.root
        for part in relative.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                self.failed("%s path contains a symlink: %s" % (label, relative.as_posix()))
                return None
            if not cursor.exists():
                if absent_ok:
                    break
                self.failed("missing %s: %s" % (label, relative.as_posix()))
                return None
        try:
            candidate.resolve(strict=False).relative_to(self.root)
        except ValueError:
            self.failed("%s path resolves outside the project root: %s" % (label, relative.as_posix()))
            return None
        return candidate

    def safe_path(self, relative: Any, label: str) -> Optional[Path]:
        if not nonempty(relative):
            self.failed("%s path is missing" % label)
            return None
        candidate_text = str(relative)
        candidate = Path(candidate_text)
        if candidate.is_absolute():
            self.failed("%s path must be project-relative: %s" % (label, candidate_text))
            return None
        return self.secure_path(self.root / candidate, label)

    def load_json_path(self, path: Path, label: str, absent_is_incomplete: bool = True) -> Optional[Dict[str, Any]]:
        secured = self.secure_path(path, label)
        if secured is None:
            return None
        path = secured
        if not path.is_file():
            if absent_is_incomplete:
                self.missing("missing %s: %s" % (label, path.relative_to(self.root)))
            else:
                self.failed("missing %s: %s" % (label, path.relative_to(self.root)))
            return None
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            self.failed("invalid %s: %s" % (label, error))
            return None
        if not isinstance(value, dict):
            self.failed("%s must be a JSON object" % label)
            return None
        return value

    def load_json(self, relative: str, label: str, absent_is_incomplete: bool = True) -> Optional[Dict[str, Any]]:
        return self.load_json_path(self.root / relative, label, absent_is_incomplete)

    def verify_file(self, relative: Any, expected: Any, label: str, absent_is_incomplete: bool = False) -> Optional[Path]:
        path = self.safe_path(relative, label)
        if path is None:
            return None
        if not path.is_file():
            if absent_is_incomplete:
                self.missing("missing %s file: %s" % (label, relative))
            else:
                self.failed("missing %s file: %s" % (label, relative))
            return None
        if not valid_sha256(expected):
            self.failed("%s has no valid SHA-256" % label)
            return None
        observed = sha256_file(path)
        if observed != expected:
            self.failed("%s hash mismatch: %s" % (label, relative))
            return None
        return path

    def verify_source_mirror(self, value: Dict[str, Any], label: str) -> Optional[Path]:
        return self.verify_file(
            value.get("source_markdown_path"),
            value.get("source_markdown_sha256"),
            "%s source Markdown" % label,
        )

    def verify_text_tasks(
        self,
        shot: Optional[Dict[str, Any]] = None,
        require_approved: bool = False,
    ) -> Optional[Dict[str, Any]]:
        mirror_relative = "docs/text-tasks.json"
        extended = False
        if shot is not None:
            mirror_shot_id = shot.get("shot_id")
            mirror_revision = shot.get("shot_revision")
            if (
                nonempty(mirror_shot_id)
                and isinstance(mirror_revision, int)
                and not isinstance(mirror_revision, bool)
            ):
                candidate = "docs/text-tasks-%s-r%02d.json" % (mirror_shot_id, mirror_revision)
                if (self.root / candidate).is_file():
                    mirror_relative = candidate
                    extended = True
        value = self.load_json(mirror_relative, "text-task mirror", False)
        if value is None:
            return None
        required_top = {
            "schema_version",
            "source_markdown_path",
            "source_markdown_sha256",
            "status",
            "approved_by",
            "approved_at",
            "tasks",
        }
        observed_top = set(value)
        if extended:
            observed_top -= {"image_source_manifest", "social_caption"}
        if observed_top != required_top or value.get("schema_version") != 1:
            self.failed("text-task mirror has an unsupported or non-canonical schema")
        source = self.verify_source_mirror(value, "text-task mirror")
        status = value.get("status")
        if status not in ("draft", "approved"):
            self.failed("text-task mirror status must be draft or approved")
        if require_approved and status != "approved":
            self.failed("text-task mirror is not written as approved")
        if status == "approved":
            if not nonempty(value.get("approved_by")) or not nonempty(value.get("approved_at")):
                self.failed("approved text-task mirror lacks reviewer or timestamp")
            else:
                self.require_timestamp(value.get("approved_at"), "text-task approval")
                self.require_review_marker(
                    source,
                    "Review [text-tasks]: status=approved; reviewer=%s; at=%s"
                    % (value.get("approved_by"), value.get("approved_at")),
                    "text-task mirror",
                )
        elif value.get("approved_by") is not None or value.get("approved_at") is not None:
            self.failed("draft text-task mirror may not claim approval metadata")

        tasks_value = value.get("tasks")
        if not isinstance(tasks_value, list):
            self.failed("text-task mirror tasks must be a list")
            tasks_value = []
        tasks: Dict[str, Dict[str, Any]] = {}
        expected_task_fields = {
            "task_id",
            "scene_id",
            "shot_id",
            "exact_text",
            "placement",
            "post_stage",
        }
        source_lines: List[str] = []
        if source is not None:
            try:
                source_lines = source.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError) as error:
                self.failed("cannot read text-task review surface: %s" % error)
        for index, task in enumerate(tasks_value, start=1):
            observed_fields = set(task) if isinstance(task, dict) else set()
            if extended and "image_source" in observed_fields:
                image_source = task.get("image_source")
                if (
                    not isinstance(image_source, dict)
                    or set(image_source) != {"path", "sha256"}
                    or any(not nonempty(image_source.get(field)) for field in ("path", "sha256"))
                ):
                    self.failed("text task %d has an invalid image_source binding" % index)
                observed_fields -= {"image_source"}
            if not isinstance(task, dict) or observed_fields != expected_task_fields:
                self.failed("text task %d has an invalid shape" % index)
                continue
            if any(not nonempty(task.get(field)) for field in expected_task_fields):
                self.failed("text task %d has an empty governed field" % index)
                continue
            task_id = str(task["task_id"])
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", task_id):
                self.failed("text task %d has an invalid stable task_id" % index)
            if task_id in tasks:
                self.failed("text-task mirror repeats task_id: %s" % task_id)
                continue
            if task.get("post_stage") not in ("edit", "cleanup", "subtitles"):
                self.failed("text task %s names an unsupported post stage" % task_id)
            tasks[task_id] = task
            marker = "TextTask %s" % canonical_json(task)
            if source_lines.count(marker) != 1:
                self.failed(
                    "text-task Markdown lacks exactly one canonical task record: %s"
                    % task_id
                )

        if shot is not None:
            expected_ids = shot.get("text_task_ids")
            if (
                not isinstance(expected_ids, list)
                or any(not nonempty(item) for item in expected_ids)
                or len(expected_ids) != len(set(str(item) for item in expected_ids))
            ):
                self.failed("shot card text_task_ids must be a unique stable-ID list")
                expected_ids = []
            observed_ids = {
                task_id
                for task_id, task in tasks.items()
                if task.get("shot_id") == shot.get("shot_id")
            }
            if set(str(item) for item in expected_ids) != observed_ids:
                self.failed("shot card text_task_ids differ from the approved text-task mirror")
            for task_id in observed_ids:
                if tasks[task_id].get("scene_id") != shot.get("scene_id"):
                    self.failed("text task %s has the wrong scene binding" % task_id)
        return value

    def require_review_marker(self, source: Optional[Path], marker: str, label: str) -> None:
        if source is None:
            return
        try:
            lines = source.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as error:
            self.failed("cannot read %s review surface: %s" % (label, error))
            return
        if lines.count(marker) != 1:
            self.failed("%s Markdown lacks exactly one normalized review record: %s" % (label, marker))

    def require_timestamp(self, value: Any, label: str) -> Optional[datetime]:
        parsed = parse_timestamp(value)
        if parsed is None:
            self.failed("%s has an invalid ISO-8601 timestamp" % label)
        return parsed

    def audit_scaffold(self) -> None:
        if not self.root.is_dir():
            self.missing("project root does not exist: %s" % self.root)
            return
        project_path = self.root / "docs" / "project.json"
        if not project_path.is_file():
            self.missing("production is uninitialized: docs/project.json is absent")
            return
        for relative in REQUIRED_DIRECTORIES:
            path = self.secure_path(self.root / relative, "required directory %s" % relative)
            if path is None:
                continue
            if not path.is_dir():
                self.missing("missing required directory: %s" % relative)
        for relative in REQUIRED_FILES:
            path = self.secure_path(self.root / relative, "required file %s" % relative)
            if path is None:
                continue
            if not path.is_file():
                self.missing("missing required file: %s" % relative)

        project = self.load_json("docs/project.json", "project configuration")
        if project is not None:
            if project.get("schema_version") != 1:
                self.failed("docs/project.json has unsupported schema_version")
            if not nonempty(project.get("project_name")):
                self.failed("docs/project.json has no project_name")
            else:
                self.project_name = str(project["project_name"])
            modes = project.get("duration_modes")
            if not isinstance(modes, dict) or modes.get("default") != "atomic" or "one-shot-30" not in modes:
                self.failed("docs/project.json lacks the governed duration modes")
            if project.get("billable_runs_require_current_explicit_owner_authorization") is not True:
                self.failed("docs/project.json weakens per-run billable authorization")

        laws_path = self.root / "docs" / "README"
        if laws_path.is_file():
            try:
                content = laws_path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as error:
                self.failed("cannot read docs/README: %s" % error)
            else:
                for law in FOLDER_LAWS:
                    if law not in content:
                        self.failed("docs/README lacks folder law: %s" % law)

        for relative, label in (
            ("docs/visual-bible.json", "visual bible"),
            ("docs/registry.json", "asset registry"),
        ):
            value = self.load_json(relative, label)
            if value is not None:
                if value.get("schema_version") != 1:
                    self.failed("%s has unsupported schema_version" % relative)
                self.verify_source_mirror(value, label)
                if relative == "docs/visual-bible.json":
                    if value.get("required_style_categories") != list(STYLE_CATEGORIES):
                        self.failed("visual bible required_style_categories differ from the governed contract")
                    if not isinstance(value.get("boards"), list) or not isinstance(value.get("ban_list"), list):
                        self.failed("visual bible boards and ban_list must be lists")
                    style_lock = value.get("style_lock")
                    if not isinstance(style_lock, dict) or style_lock.get("status") not in ("draft", "approved"):
                        self.failed("visual bible style_lock has an invalid shape or status")
                elif not isinstance(value.get("assets"), list):
                    self.failed("asset registry assets must be a list")
        for relative, label in (
            ("docs/rights-ledger.json", "rights ledger"),
            ("docs/stage-exits.json", "stage exits"),
            ("master/delivery-manifest.json", "delivery manifest"),
            ("master/archive-manifest.json", "archive manifest"),
        ):
            value = self.load_json(relative, label)
            if value is not None and value.get("schema_version") != 1:
                self.failed("%s has unsupported schema_version" % relative)
        rights_ledger = self.load_json("docs/rights-ledger.json", "rights ledger")
        if rights_ledger is not None and not isinstance(rights_ledger.get("entries"), list):
            self.failed("rights ledger entries must be a list")
        text_tasks = self.load_json("docs/text-tasks.json", "text-task mirror")
        if text_tasks is not None:
            if text_tasks.get("status") not in ("draft", "approved"):
                self.failed("text-task mirror has an invalid status")
            if not isinstance(text_tasks.get("tasks"), list):
                self.failed("text-task mirror tasks must be a list")
            self.verify_source_mirror(text_tasks, "text-task mirror")
        stage_ledger = self.load_json("docs/stage-exits.json", "stage exits")
        expected_stage_checks = {key: list(value) for key, value in STAGE_CHECKS.items()}
        if stage_ledger is not None:
            if stage_ledger.get("required_checks") != expected_stage_checks:
                self.failed("stage-exit required_checks differ from the governed scaffold")
            if not isinstance(stage_ledger.get("records"), list):
                self.failed("stage-exit records must be a list")
            else:
                for index, record in enumerate(stage_ledger.get("records", []), start=1):
                    if (
                        not isinstance(record, dict)
                        or record.get("schema_version") != 1
                        or record.get("stage") not in STAGE_CHECKS
                        or not nonempty(record.get("scope"))
                        or record.get("status") not in ("draft", "pending", "in-progress", "complete")
                    ):
                        self.failed("stage-exit record %d has a hollow or invalid core shape" % index)
        delivery = self.load_json("master/delivery-manifest.json", "delivery manifest")
        if delivery is not None:
            deliverables = delivery.get("deliverables")
            by_kind = {item.get("kind"): item for item in deliverables if isinstance(item, dict) and nonempty(item.get("kind"))} if isinstance(deliverables, list) else {}
            if not isinstance(deliverables, list) or len(by_kind) != len(deliverables) or set(by_kind) != {"dcp", "prores-archive", "platform-encode", "subtitles"}:
                self.failed("delivery manifest must contain exactly the four governed deliverables")
            elif any(item.get("disposition") not in ("pending", "delivered", "not-applicable") for item in deliverables):
                self.failed("delivery manifest contains an invalid disposition")
            if not isinstance(delivery.get("checksums_verified"), bool):
                self.failed("delivery manifest checksums_verified must be boolean")
        archive = self.load_json("master/archive-manifest.json", "archive manifest")
        required_groups = ["control-plane", "final-prompts", "generation-log", "registry", "passports", "references", "rights-evidence", "project-files", "selects", "masters"]
        if archive is not None:
            if archive.get("required_artifact_groups") != required_groups:
                self.failed("archive required_artifact_groups differ from the governed scaffold")
            if not isinstance(archive.get("artifacts"), list) or not isinstance(archive.get("storage_locations"), list) or not isinstance(archive.get("checksums_verified"), bool):
                self.failed("archive manifest has malformed artifact, storage, or checksum fields")
        if not self.failures and not self.incomplete:
            self.passed("production scaffold is complete and internally readable")

    def load_rights(self) -> Dict[str, Dict[str, Any]]:
        ledger = self.load_json("docs/rights-ledger.json", "rights ledger", False)
        if ledger is None:
            return {}
        entries = ledger.get("entries")
        if not isinstance(entries, list):
            self.failed("rights ledger entries must be a list")
            return {}
        result: Dict[str, Dict[str, Any]] = {}
        for entry in entries:
            if not isinstance(entry, dict) or not nonempty(entry.get("rights_id")):
                self.failed("rights ledger contains an entry without rights_id")
                continue
            rights_id = str(entry["rights_id"])
            if rights_id in result:
                self.failed("duplicate rights_id: %s" % rights_id)
                continue
            result[rights_id] = entry
        return result

    def snapshot_artifact(
        self,
        value: Any,
        label: str,
        expected_source_path: Optional[str] = None,
        verify_live_source: bool = False,
    ) -> Optional[Dict[str, Any]]:
        required = {"source_path", "source_sha256", "value", "value_sha256"}
        if not isinstance(value, dict) or set(value) != required:
            self.failed("%s must contain exactly source_path, source_sha256, value, and value_sha256" % label)
            return None
        source_path = value.get("source_path")
        if expected_source_path is not None and source_path != expected_source_path:
            self.failed("%s points to the wrong source path" % label)
        secured = self.safe_path(source_path, "%s source" % label)
        source_sha256 = value.get("source_sha256")
        if not valid_sha256(source_sha256):
            self.failed("%s source_sha256 is invalid" % label)
        embedded = value.get("value")
        if not isinstance(embedded, dict):
            self.failed("%s value must be a JSON object" % label)
            return None
        if value.get("value_sha256") != canonical_json_sha256(embedded):
            self.failed("%s embedded value digest is invalid" % label)
        if verify_live_source and secured is not None:
            live_path = self.verify_file(source_path, source_sha256, "%s live source" % label)
            live_value = self.load_json_path(live_path, "%s live source" % label, False) if live_path else None
            if live_value is not None and live_value != embedded:
                self.failed("%s embedded value differs from the current live source" % label)
        return value

    def rights_from_snapshot(self, ledger: Any) -> Dict[str, Dict[str, Any]]:
        if not isinstance(ledger, dict) or ledger.get("schema_version") != 1:
            self.failed("governance snapshot rights ledger has an invalid schema")
            return {}
        entries = ledger.get("entries")
        if not isinstance(entries, list):
            self.failed("governance snapshot rights ledger entries must be a list")
            return {}
        result: Dict[str, Dict[str, Any]] = {}
        for entry in entries:
            if not isinstance(entry, dict) or not nonempty(entry.get("rights_id")):
                self.failed("governance snapshot rights ledger contains an entry without rights_id")
                continue
            rights_id = str(entry["rights_id"])
            if rights_id in result:
                self.failed("governance snapshot repeats rights_id: %s" % rights_id)
                continue
            result[rights_id] = entry
        return result

    def relevant_bible_state(
        self, bible: Any, shot: Dict[str, Any]
    ) -> Dict[str, Any]:
        if not isinstance(bible, dict):
            return {}
        required_board_ids = [
            str(item) for item in shot.get("required_board_ids", []) if nonempty(item)
        ]
        board_by_id = {
            str(item.get("board_id")): item
            for item in bible.get("boards", [])
            if isinstance(item, dict) and nonempty(item.get("board_id"))
        } if isinstance(bible.get("boards"), list) else {}
        applicable_ban_ids = [
            str(item) for item in shot.get("applicable_ban_ids", []) if nonempty(item)
        ]
        ban_by_id = {
            str(item.get("ban_id")): item
            for item in bible.get("ban_list", [])
            if isinstance(item, dict) and nonempty(item.get("ban_id"))
        } if isinstance(bible.get("ban_list"), list) else {}
        return {
            "schema_version": bible.get("schema_version"),
            "required_style_categories": bible.get("required_style_categories"),
            "style_lock": bible.get("style_lock"),
            "boards": [board_by_id.get(board_id) for board_id in required_board_ids],
            "ban_list": [ban_by_id.get(ban_id) for ban_id in applicable_ban_ids],
        }

    def relevant_rights_ids(
        self,
        assets: Dict[str, Dict[str, Any]],
        bible: Any,
        shot: Dict[str, Any],
        voices: Dict[str, Dict[str, Any]],
    ) -> Set[str]:
        result: Set[str] = set()

        def add_reference(reference: Any) -> None:
            if isinstance(reference, dict) and nonempty(reference.get("rights_id")):
                result.add(str(reference["rights_id"]))

        for asset in assets.values():
            if isinstance(asset, dict):
                for reference in asset.get("reference_inputs", []):
                    add_reference(reference)
        if isinstance(bible, dict):
            board_by_id = {
                item.get("board_id"): item
                for item in bible.get("boards", [])
                if isinstance(item, dict)
            }
            for board_id in shot.get("required_board_ids", []):
                board = board_by_id.get(board_id)
                if isinstance(board, dict):
                    for reference in board.get("references", []):
                        add_reference(reference)
            style_lock = bible.get("style_lock")
            if isinstance(style_lock, dict):
                for rights_id in style_lock.get("source_rights_ids", []):
                    if nonempty(rights_id):
                        result.add(str(rights_id))
        for voice in voices.values():
            if not isinstance(voice, dict):
                continue
            if nonempty(voice.get("rights_id")):
                result.add(str(voice["rights_id"]))
            consent = voice.get("consent")
            if isinstance(consent, dict) and nonempty(consent.get("rights_id")):
                result.add(str(consent["rights_id"]))
            for reference in voice.get("reference_audio", []):
                add_reference(reference)
        return result

    def verify_governance_snapshot(
        self,
        snapshot_path_value: Any,
        snapshot_sha256: Any,
        shot: Dict[str, Any],
        require_current_state: bool,
    ) -> Optional[Dict[str, Any]]:
        shot_id = shot.get("shot_id")
        revision = shot.get("shot_revision")
        expected_relative = (
            "prompts/snapshots/%s-r%02d.json" % (shot_id, revision)
            if nonempty(shot_id) and isinstance(revision, int) and not isinstance(revision, bool)
            else None
        )
        if expected_relative is None or snapshot_path_value != expected_relative:
            self.failed("governance snapshot is not at the exact shot-revision path")
        snapshot_path = self.verify_file(
            snapshot_path_value,
            snapshot_sha256,
            "governance snapshot",
        )
        snapshot = self.load_json_path(snapshot_path, "governance snapshot", False) if snapshot_path else None
        if snapshot is None:
            return None
        required_top = {
            "schema_version",
            "shot_id",
            "shot_revision",
            "captured_at",
            "visual_bible",
            "rights_ledger",
            "assets",
            "voices",
        }
        if set(snapshot) != required_top or snapshot.get("schema_version") != 1:
            self.failed("governance snapshot has an unsupported or non-canonical top-level schema")
        if snapshot.get("shot_id") != shot_id or snapshot.get("shot_revision") != revision:
            self.failed("governance snapshot identity differs from the shot revision")
        captured_at = self.require_timestamp(
            snapshot.get("captured_at"), "governance snapshot capture"
        )

        bible_record = self.snapshot_artifact(
            snapshot.get("visual_bible"),
            "governance snapshot visual bible",
            "docs/visual-bible.json",
            False,
        )
        rights_record = self.snapshot_artifact(
            snapshot.get("rights_ledger"),
            "governance snapshot rights ledger",
            "docs/rights-ledger.json",
            False,
        )
        bible = bible_record.get("value") if isinstance(bible_record, dict) else None
        if not isinstance(bible, dict) or bible.get("schema_version") != 1:
            self.failed("governance snapshot visual bible has an invalid schema")
            bible = None
        rights_ledger = rights_record.get("value") if isinstance(rights_record, dict) else None
        rights = self.rights_from_snapshot(rights_ledger)

        assets_value = snapshot.get("assets")
        asset_tags = [str(item) for item in shot.get("asset_tags", []) if nonempty(item)]
        asset_states = shot.get("asset_states") if isinstance(shot.get("asset_states"), dict) else {}
        assets: Dict[str, Dict[str, Any]] = {}
        asset_passports: Dict[str, Dict[str, Any]] = {}
        if not isinstance(assets_value, list):
            self.failed("governance snapshot assets must be a list")
            assets_value = []
        for index, item in enumerate(assets_value, start=1):
            required_asset = {
                "tag",
                "version",
                "state_variant",
                "registry_entry",
                "registry_entry_sha256",
                "passport",
                "stress_test",
            }
            if not isinstance(item, dict) or set(item) != required_asset:
                self.failed("governance snapshot asset %d has a non-canonical schema" % index)
                continue
            tag = item.get("tag")
            if not nonempty(tag) or str(tag) in assets:
                self.failed("governance snapshot asset %d has a missing or duplicate tag" % index)
                continue
            tag = str(tag)
            registry_entry = item.get("registry_entry")
            if not isinstance(registry_entry, dict) or item.get("registry_entry_sha256") != canonical_json_sha256(registry_entry):
                self.failed("governance snapshot asset %s has an invalid registry-entry digest" % tag)
                continue
            if (
                registry_entry.get("tag") != tag
                or registry_entry.get("version") != item.get("version")
                or registry_entry.get("state_variant") != item.get("state_variant")
                or registry_entry.get("status") != "locked"
            ):
                self.failed("governance snapshot asset %s identity differs from its locked registry entry" % tag)
            passport_record = self.snapshot_artifact(
                item.get("passport"),
                "governance snapshot asset %s passport" % tag,
                str(registry_entry.get("passport_path")) if nonempty(registry_entry.get("passport_path")) else None,
                require_current_state,
            )
            stress_record = self.snapshot_artifact(
                item.get("stress_test"),
                "governance snapshot asset %s stress test" % tag,
                str(registry_entry.get("stress_test_path")) if nonempty(registry_entry.get("stress_test_path")) else None,
                require_current_state,
            )
            if isinstance(passport_record, dict):
                if passport_record.get("source_sha256") != registry_entry.get("passport_sha256"):
                    self.failed("governance snapshot asset %s passport digest differs from its registry entry" % tag)
                passport = passport_record.get("value")
                if not isinstance(passport, dict) or passport.get("tag") != tag or passport.get("version") != item.get("version"):
                    self.failed("governance snapshot asset %s passport identity is invalid" % tag)
                elif passport.get("state_variant") != item.get("state_variant") or passport.get("status") != "locked":
                    self.failed("governance snapshot asset %s passport is not the locked state" % tag)
                else:
                    asset_passports[tag] = passport
            if isinstance(stress_record, dict):
                if stress_record.get("source_sha256") != registry_entry.get("stress_test_sha256"):
                    self.failed("governance snapshot asset %s stress-test digest differs from its registry entry" % tag)
                stress = stress_record.get("value")
                if not isinstance(stress, dict) or stress.get("tag") != tag or stress.get("version") != item.get("version"):
                    self.failed("governance snapshot asset %s stress-test identity is invalid" % tag)
            assets[tag] = registry_entry
        if set(assets) != set(asset_tags) or any(asset_states.get(tag) != assets.get(tag, {}).get("state_variant") for tag in asset_tags):
            self.failed("governance snapshot asset locks differ from the shot asset states")

        voices_value = snapshot.get("voices")
        voice_tags = [str(item) for item in shot.get("voice_tags", []) if nonempty(item)]
        voices: Dict[str, Dict[str, Any]] = {}
        if not isinstance(voices_value, list):
            self.failed("governance snapshot voices must be a list")
            voices_value = []
        for index, item in enumerate(voices_value, start=1):
            if not isinstance(item, dict) or set(item) != {"tag", "version", "passport"}:
                self.failed("governance snapshot voice %d has a non-canonical schema" % index)
                continue
            tag = item.get("tag")
            if not nonempty(tag) or str(tag) in voices:
                self.failed("governance snapshot voice %d has a missing or duplicate tag" % index)
                continue
            tag = str(tag)
            passport_record = self.snapshot_artifact(
                item.get("passport"),
                "governance snapshot voice %s passport" % tag,
                verify_live_source=require_current_state,
            )
            if isinstance(passport_record, dict):
                passport = passport_record.get("value")
                if not isinstance(passport, dict) or passport.get("tag") != tag or passport.get("version") != item.get("version"):
                    self.failed("governance snapshot voice %s passport identity is invalid" % tag)
                elif passport.get("status") != "locked" or passport.get("authorization_status") != "authorized" or passport.get("revoked") is not False:
                    self.failed("governance snapshot voice %s is not locked, authorized, and unrevoked" % tag)
                else:
                    voices[tag] = item
        if set(voices) != set(voice_tags):
            self.failed("governance snapshot voice locks differ from the shot voice tags")

        return {
            "path": snapshot_path,
            "sha256": snapshot_sha256,
            "value": snapshot,
            "bible": bible,
            "rights": rights,
            "assets": assets,
            "asset_passports": asset_passports,
            "voices": voices,
            "captured_at": captured_at,
        }

    def verify_rights(
        self,
        rights_id: Any,
        rights: Dict[str, Dict[str, Any]],
        label: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        medium: str = "video",
        territory: str = "worldwide",
        verification_time: Optional[datetime] = None,
    ) -> None:
        if not nonempty(rights_id) or rights_id not in rights:
            self.failed("%s has no rights-ledger entry" % label)
            return
        entry = rights[str(rights_id)]
        if entry.get("status") != "active" or entry.get("revoked") is not False:
            self.failed("%s rights are not active and unrevoked" % label)
        for field in ("source_id", "rights_holder", "basis", "permitted_use", "restrictions"):
            if not nonempty(entry.get(field)):
                self.failed("%s rights entry lacks %s" % (label, field))
        if entry.get("external_upload") != "allowed":
            self.failed("%s is not cleared for external upload" % label)
        if self.project_name is None or not allowed_by_scope(entry.get("project_names"), self.project_name):
            self.failed("%s rights are outside this project" % label)
        if not allowed_by_scope(entry.get("media"), medium):
            self.failed("%s rights do not allow %s use" % (label, medium))
        if not allowed_by_scope(entry.get("territories"), territory):
            self.failed("%s rights do not allow territory %s" % (label, territory))
        providers = entry.get("providers")
        models = entry.get("models")
        if not isinstance(providers, list) or not providers or any(not nonempty(item) for item in providers):
            self.failed("%s rights lack provider scope" % label)
        elif provider is not None and not allowed_by_scope(providers, provider):
            self.failed("%s rights do not allow provider %s" % (label, provider))
        if not isinstance(models, list) or not models or any(not nonempty(item) for item in models):
            self.failed("%s rights lack model scope" % label)
        elif model is not None and not allowed_by_scope(models, model):
            self.failed("%s rights do not allow model %s" % (label, model))
        self.verify_file(entry.get("evidence_path"), entry.get("evidence_sha256"), "%s rights evidence" % label)
        expires_at = entry.get("expires_at")
        if expires_at is not None:
            if not nonempty(expires_at):
                self.failed("%s has an invalid rights expiry" % label)
            else:
                try:
                    expiry = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
                    if expiry.tzinfo is None:
                        raise ValueError("expiry has no timezone")
                    if expiry <= (verification_time or datetime.now(timezone.utc)):
                        self.failed("%s rights have expired" % label)
                except ValueError:
                    self.failed("%s has an unparsable rights expiry" % label)

    def verify_reference(
        self,
        reference: Any,
        rights: Dict[str, Dict[str, Any]],
        label: str,
        require_output_count: bool = False,
        verification_time: Optional[datetime] = None,
    ) -> None:
        if not isinstance(reference, dict):
            self.failed("%s must be an object" % label)
            return
        if not nonempty(reference.get("reference_id")):
            self.failed("%s lacks reference_id" % label)
        if not nonempty(reference.get("controls")):
            self.failed("%s lacks controls" % label)
        if not nonempty(reference.get("must_not_influence")):
            self.failed("%s lacks must_not_influence" % label)
        self.verify_file(reference.get("path"), reference.get("sha256"), label)
        self.verify_rights(
            reference.get("rights_id"),
            rights,
            label,
            verification_time=verification_time,
        )
        if require_output_count and reference.get("output_count") != 1:
            self.failed("%s must bind exactly one intended output" % label)

    def load_shot(self, shot_id: str) -> Tuple[Optional[Dict[str, Any]], Optional[Path]]:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", shot_id):
            self.failed("invalid shot ID: %s" % shot_id)
            return None, None
        candidates: List[Tuple[int, Path, Dict[str, Any]]] = []
        pattern = re.compile(r"^%s-r(\d+)\.json$" % re.escape(shot_id))
        for path in sorted((self.root / "prompts" / "shot-cards").glob("%s-r*.json" % shot_id)):
            match = pattern.fullmatch(path.name)
            if match is None:
                self.failed("shot-card filename has an invalid revision form: %s" % path.name)
                continue
            value = self.load_json_path(path, "shot card %s" % shot_id)
            if value is None:
                continue
            revision = int(match.group(1))
            if value.get("shot_revision") != revision:
                self.failed("shot-card filename revision differs from its JSON revision: %s" % path.name)
                continue
            candidates.append((revision, path, value))
        if not candidates:
            self.missing("missing versioned shot card: prompts/shot-cards/%s-rNN.json" % shot_id)
            return None, None
        revisions = [item[0] for item in candidates]
        if len(revisions) != len(set(revisions)):
            self.failed("duplicate shot-card revision exists for %s" % shot_id)
        _, path, shot = max(candidates, key=lambda item: item[0])
        return shot, path

    def verify_shot_card(self, shot: Dict[str, Any], shot_path: Path, shot_id: str) -> None:
        if shot.get("schema_version") != 1:
            self.failed("shot card has unsupported schema_version")
        if shot.get("shot_id") != shot_id:
            self.failed("shot card ID does not match requested shot")
        if not nonempty(shot.get("scene_id")):
            self.failed("shot card lacks scene_id")
        if not isinstance(shot.get("shot_revision"), int) or shot.get("shot_revision", 0) < 1:
            self.failed("shot card has invalid shot_revision")
        source = self.verify_source_mirror(shot, "shot card")
        approval = shot.get("approval")
        if not isinstance(approval, dict) or approval.get("status") != "approved":
            self.failed("shot card is not written as approved")
        elif not nonempty(approval.get("by")) or not nonempty(approval.get("at")):
            self.failed("shot-card approval lacks reviewer or timestamp")
        else:
            self.require_timestamp(approval.get("at"), "shot-card approval")
            marker = "Review [shot-card:%s]: status=%s; reviewer=%s; at=%s" % (
                shot_id,
                approval.get("status"),
                approval.get("by"),
                approval.get("at"),
            )
            self.require_review_marker(source, marker, "shot card")

        lanes = shot.get("lanes")
        if not isinstance(lanes, dict) or set(lanes) != {"identity", "direction", "camera_edit"}:
            self.failed("shot card must contain exactly identity, direction, and camera_edit lanes")
            lanes = {}
        expected = {
            "identity": set(IDENTITY_FIELDS),
            "direction": set(DIRECTION_FIELDS),
            "camera_edit": set(CAMERA_FIELDS),
        }
        for lane, fields in expected.items():
            observed = lanes.get(lane)
            if not isinstance(observed, dict) or set(observed) != fields:
                self.failed("shot-card %s lane does not contain its exact baseline fields" % lane)

        identity = lanes.get("identity") if isinstance(lanes.get("identity"), dict) else {}
        direction = lanes.get("direction") if isinstance(lanes.get("direction"), dict) else {}
        camera_edit = lanes.get("camera_edit") if isinstance(lanes.get("camera_edit"), dict) else {}
        for field in ("scene_shot_id", "time_of_day", "description", "complexity"):
            if not nonempty(identity.get(field)):
                self.failed("shot-card identity.%s must be non-empty" % field)
        if identity.get("scene_shot_id") != shot_id:
            self.failed("shot-card identity.scene_shot_id must equal the stable shot ID")
        if not isinstance(identity.get("characters"), list) or any(not nonempty(item) for item in identity.get("characters", [])):
            self.failed("shot-card identity.characters must be a stable-tag list")
        if identity.get("location") not in (None, "") and not nonempty(identity.get("location")):
            self.failed("shot-card identity.location must be empty or a stable tag")
        if not isinstance(identity.get("props"), list) or any(not nonempty(item) for item in identity.get("props", [])):
            self.failed("shot-card identity.props must be a stable-tag list")
        dialogue = identity.get("verbatim_dialogue")
        if not isinstance(dialogue, str):
            self.failed("shot-card identity.verbatim_dialogue must be a string")
        elif re.match(r"^\s*(?:UNRESOLVED|TODO|TBD)\b", dialogue):
            self.failed("verbatim dialogue contains an unresolved placeholder")
        for field in DIRECTION_FIELDS:
            if not nonempty(direction.get(field)):
                self.failed("shot-card direction.%s must be non-empty" % field)
        for field in CAMERA_FIELDS:
            if not nonempty(camera_edit.get(field)):
                self.failed("shot-card camera_edit.%s must be non-empty" % field)

        if shot.get("action_count") != 1 or not nonempty(shot.get("primary_action")):
            self.failed("shot card must contain exactly one named primary action")
        mode = shot.get("duration_mode")
        duration = shot.get("duration_seconds")
        timing_type = shot.get("action_timing_type")
        running_time = lanes.get("identity", {}).get("running_time") if isinstance(lanes.get("identity"), dict) else None
        if duration != running_time:
            self.failed("shot duration and identity running_time differ")
        if mode == "atomic":
            identity_lane = lanes.get("identity") if isinstance(lanes.get("identity"), dict) else {}
            duration_ceiling = 30 if nonempty(identity_lane.get("verbatim_dialogue")) else 15
            if not isinstance(duration, (int, float)) or duration < 10 or duration > duration_ceiling:
                self.failed("atomic duration must be 10–15 seconds, or up to the 30-second provider window with verbatim dialogue")
            micro_beats = shot.get("micro_beats")
            if timing_type == "discrete":
                if not isinstance(micro_beats, list) or not micro_beats:
                    self.failed("discrete atomic shot requires at least one 0.3–0.8-second micro-beat")
                    micro_beats = []
                for index, beat in enumerate(micro_beats, start=1):
                    if not isinstance(beat, dict):
                        self.failed("atomic micro-beat %d must be an object" % index)
                        continue
                    start = beat.get("start")
                    end = beat.get("end")
                    if (
                        not isinstance(start, (int, float))
                        or isinstance(start, bool)
                        or not isinstance(end, (int, float))
                        or isinstance(end, bool)
                        or not 0.3 <= end - start <= 0.8
                        or start < 0
                        or end > duration
                    ):
                        self.failed("atomic micro-beat %d must span 0.3–0.8 seconds inside the shot" % index)
                    if not nonempty(beat.get("primary_change")) or not nonempty(beat.get("end_state")):
                        self.failed("atomic micro-beat %d lacks a change or end state" % index)
            elif timing_type == "continuous":
                motion = shot.get("continuous_motion")
                if not isinstance(motion, dict) or any(not nonempty(motion.get(field)) for field in ("start_state", "progression", "end_state")):
                    self.failed("continuous atomic shot requires start, progression, and end states")
                if micro_beats not in (None, []):
                    self.failed("continuous atomic shot cannot also declare discrete micro-beats")
            elif timing_type in ("continuous-sentence", "continuous-with-sentence-resets"):
                if not isinstance(micro_beats, list) or not micro_beats:
                    self.failed("sentence-timed atomic shot requires ordered micro-beat windows")
                    micro_beats = []
                previous_end = 0.0
                for index, beat in enumerate(micro_beats, start=1):
                    if not isinstance(beat, dict):
                        self.failed("sentence micro-beat %d must be an object" % index)
                        continue
                    start = beat.get("start_seconds")
                    end = beat.get("end_seconds")
                    if (
                        not isinstance(start, (int, float))
                        or isinstance(start, bool)
                        or not isinstance(end, (int, float))
                        or isinstance(end, bool)
                        or start != previous_end
                        or end <= start
                        or end > duration
                    ):
                        self.failed("sentence micro-beat %d must continue seamlessly inside the shot window" % index)
                        continue
                    previous_end = end
                    if not nonempty(beat.get("action")):
                        self.failed("sentence micro-beat %d lacks an action" % index)
                if micro_beats and isinstance(duration, (int, float)) and previous_end != duration:
                    self.failed("sentence micro-beats must cover the full shot window")
                for complaint in template_law.card_complaints(shot):
                    self.failed(complaint)
            else:
                self.failed("atomic shot must declare discrete or continuous action_timing_type")
        elif mode == "one-shot-30":
            if timing_type != "continuous":
                self.failed("one-shot-30 action_timing_type must be continuous")
            if shot.get("continuous_objective") != shot.get("primary_action"):
                self.failed("one-shot-30 must bind every beat to its one continuous primary objective")
            if duration != 30:
                self.failed("one-shot-30 duration must be exactly 30 seconds")
            beats = shot.get("beats")
            expected_beats = ((0, 6, "establish"), (6, 14, "build"), (14, 24, "turn"), (24, 30, "resolve"))
            if not isinstance(beats, list) or len(beats) != 4:
                self.failed("one-shot-30 must contain exactly four beats")
            else:
                for index, expected_beat in enumerate(expected_beats):
                    beat = beats[index]
                    if not isinstance(beat, dict):
                        self.failed("one-shot-30 beat %d must be an object" % (index + 1))
                        continue
                    observed = (beat.get("start"), beat.get("end"), beat.get("stage"))
                    if observed != expected_beat:
                        self.failed("one-shot-30 beat %d has the wrong boundary or stage" % (index + 1))
                    if not nonempty(beat.get("primary_change")) or not nonempty(beat.get("end_state")):
                        self.failed("one-shot-30 beat %d lacks a primary change or end state" % (index + 1))
                    if beat.get("objective_link") != shot.get("primary_action"):
                        self.failed("one-shot-30 beat %d is not bound to the continuous objective" % (index + 1))
        else:
            self.failed("shot card has unknown duration_mode")

        camera_event = shot.get("camera_event")
        if not isinstance(camera_event, dict) or any(not nonempty(camera_event.get(field)) for field in ("path", "event", "stop")):
            self.failed("camera move must name path, in-frame event, and stop")
        figures = shot.get("visible_figures")
        if not isinstance(figures, list):
            self.failed("visible_figures must be a list")
        else:
            for figure in figures:
                required_figure_fields = ("tag", "life_behavior", "task_link", "posture", "gesture", "breath", "gaze", "balance", "reaction")
                if not isinstance(figure, dict) or any(not nonempty(figure.get(field)) for field in required_figure_fields):
                    self.failed("every visible figure needs structured task-linked living behavior")
                    continue
                if figure.get("task_link") != shot.get("primary_action"):
                    self.failed("visible figure behavior is not linked to the shot's primary action")
                if re.search(r"\b(frozen|motionless|static|lifeless)\b", str(figure.get("life_behavior")), re.IGNORECASE):
                    self.failed("visible figure life_behavior is written as a negative/static state")

        for field in ("asset_tags", "voice_tags", "required_board_ids", "applicable_ban_ids"):
            value = shot.get(field)
            if not isinstance(value, list) or any(not nonempty(item) for item in value):
                self.failed("shot card %s must be a list of stable IDs" % field)
            elif len(value) != len(set(value)):
                self.failed("shot card %s contains duplicates" % field)

    def verify_visual_bible(
        self,
        shot: Dict[str, Any],
        rights: Dict[str, Dict[str, Any]],
    ) -> Tuple[Optional[Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        bible = self.load_json("docs/visual-bible.json", "visual bible", False)
        if bible is None:
            return None, {}, {}
        source = self.verify_source_mirror(bible, "visual bible")
        boards_value = bible.get("boards")
        if not isinstance(boards_value, list):
            self.failed("visual-bible boards must be a list")
            return bible, {}, {}
        boards: Dict[str, Dict[str, Any]] = {}
        for board in boards_value:
            if not isinstance(board, dict) or not nonempty(board.get("board_id")):
                self.failed("visual bible contains a board without board_id")
                continue
            board_id = str(board["board_id"])
            if board_id in boards:
                self.failed("duplicate board_id: %s" % board_id)
                continue
            boards[board_id] = board

        required_ids = set(str(item) for item in shot.get("required_board_ids", []) if nonempty(item))
        reference_index: Dict[str, Dict[str, Any]] = {}
        for board_id, board in boards.items():
            for reference in board.get("references", []) if isinstance(board.get("references"), list) else []:
                if not isinstance(reference, dict) or not nonempty(reference.get("reference_id")):
                    continue
                reference_id = str(reference["reference_id"])
                if reference_id in reference_index:
                    self.failed("reference_id is duplicated across visual-bible boards: %s" % reference_id)
                else:
                    reference_index[reference_id] = reference
        applicable_ids: Set[str] = set()
        for board_id, board in boards.items():
            applies = board.get("applies_to")
            if isinstance(applies, list) and any(
                item in {"*", shot.get("shot_id"), shot.get("scene_id")} for item in applies
            ):
                applicable_ids.add(board_id)
        missing_applicable = applicable_ids - required_ids
        if missing_applicable:
            self.failed("applicable boards are absent from the shot card: %s" % ", ".join(sorted(missing_applicable)))
        categories: Set[str] = set()
        for board_id in sorted(required_ids):
            board = boards.get(board_id)
            if board is None:
                self.failed("required board is missing: %s" % board_id)
                continue
            if board.get("decision") != "approved":
                self.failed("required board is not approved: %s" % board_id)
            if not nonempty(board.get("approved_by")) or not nonempty(board.get("approved_at")):
                self.failed("approved board lacks reviewer or timestamp: %s" % board_id)
            else:
                self.require_timestamp(board.get("approved_at"), "%s approval" % board_id)
                self.require_review_marker(
                    source,
                    "Review [board:%s]: status=%s; reviewer=%s; at=%s"
                    % (board_id, board.get("decision"), board.get("approved_by"), board.get("approved_at")),
                    "visual bible board %s" % board_id,
                )
            applies = board.get("applies_to")
            if not isinstance(applies, list) or not any(
                item in ["*", shot.get("shot_id"), shot.get("scene_id")] for item in applies
            ):
                self.failed("required board does not apply to this shot: %s" % board_id)
            if board.get("kind") == "style":
                category = board.get("category")
                if category not in STYLE_CATEGORIES:
                    self.failed("style board has unknown category: %s" % board_id)
                else:
                    categories.add(str(category))
            references = board.get("references")
            if not isinstance(references, list) or not references:
                self.failed("required board has no references: %s" % board_id)
            else:
                for index, reference in enumerate(references, start=1):
                    self.verify_reference(reference, rights, "%s reference %d" % (board_id, index))
                if board.get("kind") == "asset":
                    role = board.get("asset_role")
                    count = len(references)
                    if not nonempty(board.get("asset_tag")) or role not in ("lead-character", "key-location", "prop"):
                        self.failed("asset board %s lacks a stable tag or governed asset role" % board_id)
                    if role == "lead-character" and not 10 <= count <= 20:
                        self.failed("lead-character board %s requires 10–20 references" % board_id)
                    if role == "key-location" and not 8 <= count <= 15:
                        self.failed("key-location board %s requires 8–15 references" % board_id)
                    if role == "prop" and not 3 <= count <= 5:
                        self.failed("prop board %s requires 3–5 references" % board_id)
        missing_categories = set(STYLE_CATEGORIES) - categories
        if missing_categories:
            self.failed("shot lacks approved required style boards: %s" % ", ".join(sorted(missing_categories)))

        style_lock = bible.get("style_lock")
        if not isinstance(style_lock, dict) or style_lock.get("status") != "approved":
            self.failed("visual bible requires one approved non-empty style lock")
        else:
            text = style_lock.get("text")
            if not nonempty(text) or sha256_text(str(text)) != style_lock.get("sha256"):
                self.failed("approved style paragraph is empty or has a hash mismatch")
            source_rights = style_lock.get("source_rights_ids")
            if not isinstance(source_rights, list) or not source_rights:
                self.failed("approved style paragraph lacks source rights")
            else:
                for rights_id in source_rights:
                    self.verify_rights(rights_id, rights, "style paragraph source")
            if not nonempty(style_lock.get("approved_by")) or not nonempty(style_lock.get("approved_at")):
                self.failed("approved style paragraph lacks reviewer or timestamp")
            else:
                self.require_timestamp(style_lock.get("approved_at"), "style-lock approval")
                self.require_review_marker(
                    source,
                    "Review [style-lock]: status=approved; reviewer=%s; at=%s; text_sha256=%s"
                    % (style_lock.get("approved_by"), style_lock.get("approved_at"), style_lock.get("sha256")),
                    "visual bible style lock",
                )

        bans_value = bible.get("ban_list")
        if not isinstance(bans_value, list):
            self.failed("visual-bible ban_list must be a list")
            return bible, boards, {}
        bans: Dict[str, Dict[str, Any]] = {}
        for ban in bans_value:
            if not isinstance(ban, dict) or not nonempty(ban.get("ban_id")):
                self.failed("ban list contains a rule without ban_id")
                continue
            ban_id = str(ban["ban_id"])
            if ban_id in bans:
                self.failed("duplicate ban_id: %s" % ban_id)
                continue
            bans[ban_id] = ban
        card_bans = set(str(item) for item in shot.get("applicable_ban_ids", []) if nonempty(item))
        computed: Set[str] = set()
        applicable_values = {"*", shot.get("shot_id"), shot.get("scene_id")}
        applicable_values.update(shot.get("asset_tags", []))
        for ban_id, ban in bans.items():
            applies = ban.get("applies_to")
            if isinstance(applies, list) and any(item in applicable_values for item in applies):
                computed.add(ban_id)
        for ban_id in sorted(computed | card_bans):
            ban = bans.get(ban_id)
            if ban is None:
                self.failed("shot names missing ban: %s" % ban_id)
                continue
            if ban_id not in card_bans:
                self.failed("applicable ban is absent from the shot card: %s" % ban_id)
            if not nonempty(ban.get("forbidden_property")) or not nonempty(ban.get("positive_condition")):
                self.failed("ban lacks forbidden property or positive condition: %s" % ban_id)
            if not nonempty(ban.get("source_reference_id")):
                self.failed("ban lacks its source reference: %s" % ban_id)
            else:
                source_reference = reference_index.get(str(ban.get("source_reference_id")))
                if source_reference is None:
                    self.failed("ban source reference does not exist: %s" % ban_id)
                elif source_reference.get("role") != "anti-reference":
                    self.failed("ban source reference is not explicitly classified as an anti-reference: %s" % ban_id)
        return bible, boards, bans

    def verify_stress_test(self, stress: Dict[str, Any], asset: Dict[str, Any], shot: Dict[str, Any]) -> None:
        if stress.get("schema_version") != 1:
            self.failed("stress test has unsupported schema_version for %s" % asset.get("tag"))
        if stress.get("tag") != asset.get("tag") or stress.get("version") != asset.get("version"):
            self.failed("stress-test identity does not match registry asset %s" % asset.get("tag"))
        if stress.get("status") != "passed":
            self.failed("stress test is not passed for %s" % asset.get("tag"))
        source = self.verify_source_mirror(stress, "stress test %s" % asset.get("tag"))
        if not nonempty(stress.get("approved_by")) or not nonempty(stress.get("approved_at")):
            self.failed("stress test lacks written approval for %s" % asset.get("tag"))
        else:
            self.require_timestamp(stress.get("approved_at"), "stress-test approval")
        asset_type = asset.get("type")
        coverage = stress.get("coverage_requirements")
        expected_co_present = sorted(str(tag) for tag in shot.get("asset_tags", []) if nonempty(tag) and tag != asset.get("tag"))
        if not isinstance(coverage, dict):
            self.failed("stress test lacks coverage requirements for %s" % asset.get("tag"))
            coverage = {}
        angles = coverage.get("angles")
        shot_sizes = coverage.get("shot_sizes")
        scene_lights = coverage.get("scene_lights")
        if not isinstance(angles, list) or len(set(angles)) < 3 or any(not nonempty(item) for item in angles):
            self.failed("stress test needs at least three governed angles for %s" % asset.get("tag"))
        if not isinstance(shot_sizes, list) or len(set(shot_sizes)) < 3 or any(not nonempty(item) for item in shot_sizes):
            self.failed("stress test needs at least three governed shot sizes for %s" % asset.get("tag"))
        if not nonempty(shot.get("scene_light_id")):
            self.failed("shot lacks a non-empty governed scene_light_id")
        if (
            not isinstance(scene_lights, list)
            or not scene_lights
            or any(not nonempty(item) for item in scene_lights)
            or shot.get("scene_light_id") not in scene_lights
        ):
            self.failed("stress test does not cover the shot's actual scene light for %s" % asset.get("tag"))
        if coverage.get("co_present_tags") != expected_co_present:
            self.failed("stress-test co-presence requirements differ from the shot for %s" % asset.get("tag"))
        if asset_type == "character":
            if stress.get("asset_type") != "character" or stress.get("trials") != 10 or stress.get("passes") != 10:
                self.failed("character %s must pass exactly 10/10" % asset.get("tag"))
            results = stress.get("results")
            if not isinstance(results, list) or len(results) != 10:
                self.failed("character %s must attach exactly ten trial results" % asset.get("tag"))
            else:
                trial_ids = []
                trial_paths: Set[str] = set()
                trial_hashes: Set[str] = set()
                for index, item in enumerate(results, start=1):
                    if not isinstance(item, dict):
                        self.failed("character %s trial result %d is invalid" % (asset.get("tag"), index))
                        continue
                    trial_ids.append(item.get("trial"))
                    if item.get("result") != "pass":
                        self.failed("character %s trial %d is not passed" % (asset.get("tag"), index))
                    result_path = self.verify_file(item.get("path"), item.get("sha256"), "%s stress trial %d" % (asset.get("tag"), index))
                    if result_path is not None:
                        relative_result = result_path.relative_to(self.root).as_posix()
                        if relative_result in trial_paths or str(item.get("sha256")) in trial_hashes:
                            self.failed("character %s stress trials must use ten independent artifacts" % asset.get("tag"))
                        trial_paths.add(relative_result)
                        trial_hashes.add(str(item.get("sha256")))
                    if item.get("angle") not in (angles or []) or item.get("shot_size") not in (shot_sizes or []) or item.get("scene_light_id") not in (scene_lights or []) or not isinstance(item.get("co_present_tags"), list):
                        self.failed("character %s trial %d lacks governed coverage fields" % (asset.get("tag"), index))
                if trial_ids != list(range(1, 11)):
                    self.failed("character %s trial results are not exactly 1 through 10" % asset.get("tag"))
                if isinstance(angles, list) and not set(angles).issubset({item.get("angle") for item in results if isinstance(item, dict)}):
                    self.failed("character %s trials omit a required angle" % asset.get("tag"))
                if isinstance(shot_sizes, list) and not set(shot_sizes).issubset({item.get("shot_size") for item in results if isinstance(item, dict)}):
                    self.failed("character %s trials omit a required shot size" % asset.get("tag"))
                if isinstance(scene_lights, list) and not set(scene_lights).issubset({item.get("scene_light_id") for item in results if isinstance(item, dict)}):
                    self.failed("character %s trials omit a required scene light" % asset.get("tag"))
                covered_co_present = {tag for item in results if isinstance(item, dict) for tag in item.get("co_present_tags", []) if nonempty(tag)}
                if not set(expected_co_present).issubset(covered_co_present):
                    self.failed("character %s trials omit a co-present asset" % asset.get("tag"))
            marker_result = "10/10"
        elif asset_type in {"location", "prop"}:
            required = stress.get("required_rows")
            matrix = stress.get("matrix")
            if not isinstance(required, list) or not required or not isinstance(matrix, list):
                self.failed("%s stress test lacks a declared matrix" % asset.get("tag"))
            else:
                rows = [row for row in matrix if isinstance(row, dict) and nonempty(row.get("row_id"))]
                row_ids = [str(row["row_id"]) for row in rows]
                if len(rows) != len(matrix) or len(row_ids) != len(set(row_ids)) or set(row_ids) != set(required):
                    self.failed("%s matrix rows must exactly equal required_rows" % asset.get("tag"))
                if any(row.get("result") != "pass" for row in rows):
                    self.failed("%s has an incomplete or failing stress-test row" % asset.get("tag"))
                for index, row in enumerate(rows, start=1):
                    self.verify_file(row.get("path"), row.get("sha256"), "%s matrix row %d" % (asset.get("tag"), index))
                    if row.get("angle") not in (angles or []) or row.get("shot_size") not in (shot_sizes or []) or row.get("scene_light_id") not in (scene_lights or []) or not isinstance(row.get("co_present_tags"), list):
                        self.failed("%s matrix row %d lacks governed coverage fields" % (asset.get("tag"), index))
                covered_angles = {row.get("angle") for row in rows}
                covered_sizes = {row.get("shot_size") for row in rows}
                covered_lights = {row.get("scene_light_id") for row in rows}
                covered_co_present = {tag for row in rows for tag in row.get("co_present_tags", []) if nonempty(tag)}
                if not set(angles or []).issubset(covered_angles) or not set(shot_sizes or []).issubset(covered_sizes) or not set(scene_lights or []).issubset(covered_lights) or not set(expected_co_present).issubset(covered_co_present):
                    self.failed("%s stress matrix does not cover all required dimensions" % asset.get("tag"))
            if not nonempty(stress.get("approved_by")) or not nonempty(stress.get("approved_at")):
                self.failed("%s matrix lacks written approval" % asset.get("tag"))
            marker_result = "all-required-rows-pass"
        else:
            self.failed("registry asset has unsupported type: %s" % asset_type)
            marker_result = "unsupported"
        if nonempty(stress.get("approved_by")) and nonempty(stress.get("approved_at")):
            approval_scope_sha256 = stress_approval_scope_sha256(stress)
            if stress.get("approval_scope_sha256") != approval_scope_sha256:
                self.failed("stress-test approval scope digest mismatch for %s" % asset.get("tag"))
            else:
                self.require_review_marker(
                    source,
                    "ApprovalScope [stress-test:%s:v%s]: sha256=%s"
                    % (asset.get("tag"), asset.get("version"), approval_scope_sha256),
                    "stress test approval scope %s" % asset.get("tag"),
                )
            self.require_review_marker(
                source,
                "Review [stress-test:%s:v%s]: status=%s; reviewer=%s; at=%s; result=%s"
                % (
                    asset.get("tag"),
                    asset.get("version"),
                    stress.get("status"),
                    stress.get("approved_by"),
                    stress.get("approved_at"),
                    marker_result,
                ),
                "stress test %s" % asset.get("tag"),
            )

    def verify_assets(
        self,
        shot: Dict[str, Any],
        rights: Dict[str, Dict[str, Any]],
        boards: Dict[str, Dict[str, Any]],
    ) -> Tuple[Optional[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        registry = self.load_json("docs/registry.json", "asset registry", False)
        if registry is None:
            return None, {}
        registry_source = self.verify_source_mirror(registry, "asset registry")
        assets_value = registry.get("assets")
        if not isinstance(assets_value, list):
            self.failed("registry assets must be a list")
            return registry, {}
        active: Dict[str, List[Dict[str, Any]]] = {}
        active_variants: Dict[Tuple[str, str], str] = {}
        for asset in assets_value:
            if not isinstance(asset, dict) or not nonempty(asset.get("tag")):
                self.failed("registry contains an asset without tag")
                continue
            if asset.get("status") == "locked":
                active.setdefault(str(asset["tag"]), []).append(asset)
                base_tag = asset.get("base_asset_tag")
                state_variant = asset.get("state_variant")
                if not nonempty(base_tag) or not nonempty(state_variant):
                    self.failed("locked asset %s lacks base_asset_tag or state_variant" % asset.get("tag"))
                else:
                    variant_key = (str(base_tag), str(state_variant))
                    if variant_key in active_variants:
                        self.failed("multiple locked tags reuse state variant %s/%s" % variant_key)
                    active_variants[variant_key] = str(asset["tag"])
                    if state_variant == "base" and base_tag != asset.get("tag"):
                        self.failed("base-state asset tag must equal base_asset_tag: %s" % asset.get("tag"))
                    if state_variant != "base" and base_tag == asset.get("tag"):
                        self.failed("a changed state requires its own distinct stable tag")
        for tag, rows in active.items():
            if len(rows) > 1:
                self.failed("multiple active locked versions exist for %s" % tag)

        result: Dict[str, Dict[str, Any]] = {}
        required_boards = set(str(item) for item in shot.get("required_board_ids", []) if nonempty(item))
        project_reference_ids: Set[str] = set()
        for tag in shot.get("asset_tags", []):
            rows = active.get(str(tag), [])
            if len(rows) != 1:
                self.failed("shot asset %s does not resolve to exactly one locked version" % tag)
                continue
            asset = rows[0]
            result[str(tag)] = asset
            scenes = asset.get("scenes")
            if not isinstance(scenes, list) or not scenes or shot.get("scene_id") not in scenes or any(not nonempty(item) for item in scenes):
                self.failed("asset %s is not locked for the current scene" % tag)
            reference_inputs = asset.get("reference_inputs")
            reference_ids = {item.get("reference_id") for item in reference_inputs if isinstance(item, dict)} if isinstance(reference_inputs, list) else set()
            if not nonempty(asset.get("seed_reference_id")) or asset.get("seed_reference_id") not in reference_ids:
                self.failed("asset %s lacks a stable seed reference in its locked input pack" % tag)
            self.require_review_marker(
                registry_source,
                "Review [registry:%s:v%s]: status=locked" % (tag, asset.get("version")),
                "registry asset %s" % tag,
            )
            board_id = asset.get("board_id")
            if board_id not in required_boards or board_id not in boards:
                self.failed("asset %s lacks its approved required board" % tag)
            else:
                board = boards[board_id]
                if board.get("kind") != "asset" or board.get("asset_tag") != tag:
                    self.failed("asset %s registry board is not its matching asset board" % tag)
                expected_role = {"character": "lead-character", "location": "key-location", "prop": "prop"}.get(asset.get("type"))
                if board.get("asset_role") != expected_role:
                    self.failed("asset %s board role does not match registry type" % tag)
            passport_path = self.verify_file(asset.get("passport_path"), asset.get("passport_sha256"), "%s passport" % tag)
            stress_path = self.verify_file(asset.get("stress_test_path"), asset.get("stress_test_sha256"), "%s stress test" % tag)
            passport = self.load_json_path(passport_path, "%s passport" % tag, False) if passport_path else None
            stress = self.load_json_path(stress_path, "%s stress test" % tag, False) if stress_path else None
            if passport is not None:
                if passport.get("schema_version") != 1:
                    self.failed("passport has unsupported schema_version for %s" % tag)
                if passport.get("tag") != tag or passport.get("type") != asset.get("type") or passport.get("version") != asset.get("version"):
                    self.failed("passport identity does not match registry asset %s" % tag)
                if passport.get("status") != "locked":
                    self.failed("passport is not locked for %s" % tag)
                if passport.get("base_asset_tag") != asset.get("base_asset_tag") or passport.get("state_variant") != asset.get("state_variant"):
                    self.failed("passport state identity diverges from registry for %s" % tag)
                descriptor = passport.get("canonical_descriptor")
                if not nonempty(descriptor) or sha256_text(str(descriptor)) != passport.get("canonical_descriptor_sha256"):
                    self.failed("passport descriptor is empty or hash-mismatched for %s" % tag)
                self.verify_source_mirror(passport, "%s passport" % tag)
                if not nonempty(passport.get("approved_by")) or not nonempty(passport.get("approved_at")):
                    self.failed("passport lacks written lock approval for %s" % tag)
                else:
                    self.require_timestamp(passport.get("approved_at"), "%s passport approval" % tag)
                    passport_source = self.verify_source_mirror(passport, "%s passport" % tag)
                    self.require_review_marker(
                        passport_source,
                        "Review [passport:%s:v%s]: status=locked; reviewer=%s; at=%s; descriptor_sha256=%s"
                        % (tag, asset.get("version"), passport.get("approved_by"), passport.get("approved_at"), passport.get("canonical_descriptor_sha256")),
                        "%s passport" % tag,
                    )
                inputs = passport.get("model_inputs")
                if not isinstance(inputs, list) or not inputs:
                    self.failed("passport has no model inputs for %s" % tag)
                    inputs = []
                seen_paths: Set[str] = set()
                seen_reference_ids: Set[str] = set()
                seen_reference_hashes: Set[str] = set()
                kinds: Set[str] = set()
                for index, reference in enumerate(inputs, start=1):
                    self.verify_reference(reference, rights, "%s model input %d" % (tag, index), True)
                    if isinstance(reference, dict):
                        path = reference.get("path")
                        if isinstance(path, str):
                            if path in seen_paths:
                                self.failed("passport repeats one model-input file for %s" % tag)
                            seen_paths.add(path)
                        reference_id = reference.get("reference_id")
                        if nonempty(reference_id):
                            if str(reference_id) in seen_reference_ids:
                                self.failed("passport repeats reference_id %s for %s" % (reference_id, tag))
                            if str(reference_id) in project_reference_ids:
                                self.failed("reference_id is reused across locked asset passports: %s" % reference_id)
                            seen_reference_ids.add(str(reference_id))
                            project_reference_ids.add(str(reference_id))
                        digest = reference.get("sha256")
                        if valid_sha256(digest):
                            if str(digest) in seen_reference_hashes:
                                self.failed("passport repeats one model-input digest for %s" % tag)
                            seen_reference_hashes.add(str(digest))
                        kind = reference.get("kind")
                        if nonempty(kind):
                            kinds.add(str(kind))
                        if kind in {"contact-sheet", "turnaround", "collage"}:
                            self.failed("human-review composite used as model input for %s" % tag)
                if asset.get("type") == "character" and not {"face", "full-body"}.issubset(kinds):
                    self.failed("character %s needs separate face and full-body model inputs" % tag)
                if asset.get("type") == "character":
                    review_sheet = self.verify_file(passport.get("human_review_sheet"), passport.get("human_review_sheet_sha256"), "%s human-review sheet" % tag)
                    views = passport.get("human_review_views")
                    if review_sheet is None or views != ["front", "three-quarter", "profile", "back", "close"]:
                        self.failed("character %s human-review sheet lacks the five required views" % tag)
                if asset.get("type") == "location":
                    for field in ("scene_palette", "lighting_character", "built_in_grade"):
                        if not nonempty(passport.get(field)):
                            self.failed("location passport %s lacks %s" % (tag, field))
                    if not isinstance(passport.get("motivated_light_sources"), list) or not passport.get("motivated_light_sources") or any(not nonempty(item) for item in passport.get("motivated_light_sources", [])):
                        self.failed("location passport %s lacks motivated_light_sources" % tag)
                if asset.get("reference_inputs") != inputs:
                    self.failed("registry reference inputs diverge from passport for %s" % tag)
            if stress is not None:
                self.verify_stress_test(stress, asset, shot)
        identity = shot.get("lanes", {}).get("identity", {}) if isinstance(shot.get("lanes"), dict) else {}
        characters = identity.get("characters") if isinstance(identity, dict) else None
        location = identity.get("location") if isinstance(identity, dict) else None
        props = identity.get("props") if isinstance(identity, dict) else None
        expected_tags: Set[str] = set()
        if not isinstance(characters, list) or any(not nonempty(tag) for tag in characters):
            self.failed("identity characters must be a list of stable asset tags")
        else:
            expected_tags.update(str(tag) for tag in characters)
        if location not in (None, ""):
            if not nonempty(location):
                self.failed("identity location must be empty or one stable asset tag")
            else:
                expected_tags.add(str(location))
        if not isinstance(props, list) or any(not nonempty(tag) for tag in props):
            self.failed("identity props must be a list of stable asset tags")
        else:
            expected_tags.update(str(tag) for tag in props)
        declared_tags = set(str(tag) for tag in shot.get("asset_tags", []) if nonempty(tag))
        if declared_tags != expected_tags:
            self.failed("shot asset_tags must exactly match identity characters, location, and props")
        asset_states = shot.get("asset_states")
        expected_states = {tag: result[tag].get("state_variant") for tag in expected_tags if tag in result}
        if not isinstance(asset_states, dict) or asset_states != expected_states:
            self.failed("shot asset_states must exactly bind every selected passport state")
        for tag in expected_tags:
            asset = result.get(tag)
            expected_type = "character" if tag in set(characters or []) else ("location" if tag == location else "prop")
            if asset is not None and asset.get("type") != expected_type:
                self.failed("shot identity uses %s as %s but registry type is %s" % (tag, expected_type, asset.get("type")))
        visible_tags = {
            str(item.get("tag"))
            for item in shot.get("visible_figures", [])
            if isinstance(item, dict) and nonempty(item.get("tag"))
        }
        if not visible_tags.issubset(set(characters or [])):
            self.failed("visible figure tags must resolve to identity characters")
        return registry, result

    def verify_voices(
        self, shot: Dict[str, Any], rights: Dict[str, Dict[str, Any]]
    ) -> None:
        lanes = shot.get("lanes") if isinstance(shot.get("lanes"), dict) else {}
        identity = lanes.get("identity") if isinstance(lanes.get("identity"), dict) else {}
        dialogue = identity.get("verbatim_dialogue")
        voice_tags = shot.get("voice_tags") if isinstance(shot.get("voice_tags"), list) else []
        if nonempty(dialogue) and not voice_tags:
            self.failed("verbatim dialogue requires at least one locked voice tag or explicit recorded-voice passport")
        passports: Dict[str, Tuple[Path, Dict[str, Any]]] = {}
        for path in sorted((self.root / "assets" / "voices").glob("**/passport.json")):
            value = self.load_json_path(path, "voice passport", False)
            if value is not None and nonempty(value.get("tag")):
                tag = str(value["tag"])
                if tag in passports and value.get("status") == "locked" and passports[tag][1].get("status") == "locked":
                    self.failed("multiple locked voice passports exist for %s" % tag)
                if value.get("status") == "locked":
                    passports[tag] = (path, value)
        self.voice_passports = passports
        for tag in voice_tags:
            voice_entry = passports.get(str(tag))
            if voice_entry is None:
                self.failed("shot voice %s has no locked passport" % tag)
                continue
            _, voice = voice_entry
            if voice.get("schema_version") != 1:
                self.failed("voice %s has unsupported schema_version" % tag)
            if not isinstance(voice.get("version"), int) or voice.get("version", 0) < 1:
                self.failed("voice %s has invalid version" % tag)
            if voice.get("status") != "locked" or voice.get("authorization_status") != "authorized":
                self.failed("voice %s must be separately locked and authorized" % tag)
            if voice.get("revoked") is not False:
                self.failed("voice %s is revoked or lacks an explicit unrevoked state" % tag)
            self.verify_rights(voice.get("rights_id"), rights, "voice %s" % tag, medium="audio")
            voice_source = self.verify_source_mirror(voice, "voice %s" % tag)
            if not nonempty(voice.get("approved_by")) or not nonempty(voice.get("approved_at")):
                self.failed("voice %s lacks written lock approval" % tag)
            else:
                self.require_timestamp(voice.get("approved_at"), "voice %s approval" % tag)
                self.require_review_marker(
                    voice_source,
                    "Review [voice-passport:%s:v%s]: status=locked; authorization=authorized; reviewer=%s; at=%s"
                    % (tag, voice.get("version"), voice.get("approved_by"), voice.get("approved_at")),
                    "voice %s" % tag,
                )
            if not isinstance(voice.get("allowed_transformations"), list) or not voice.get("allowed_transformations") or any(not nonempty(item) for item in voice.get("allowed_transformations", [])):
                self.failed("voice %s lacks allowed transformations" % tag)
            kind = voice.get("source_kind")
            if kind == "performer-reference":
                consent = voice.get("consent")
                if not isinstance(consent, dict) or consent.get("status") != "authorized" or consent.get("revoked") is not False:
                    self.failed("performer voice %s lacks approved consent" % tag)
                else:
                    self.verify_file(consent.get("evidence_path"), consent.get("evidence_sha256"), "%s consent" % tag)
                    if consent.get("rights_id") != voice.get("rights_id"):
                        self.failed("performer voice %s consent is not linked to its rights entry" % tag)
                    consent_at = self.require_timestamp(consent.get("authorized_at"), "%s consent" % tag)
                    consent_expiry = consent.get("expires_at")
                    if consent_expiry is not None:
                        parsed_expiry = self.require_timestamp(consent_expiry, "%s consent expiry" % tag)
                        if parsed_expiry is not None and parsed_expiry <= datetime.now(timezone.utc):
                            self.failed("performer voice %s consent has expired" % tag)
                        if consent_at is not None and parsed_expiry is not None and parsed_expiry <= consent_at:
                            self.failed("performer voice %s consent expiry precedes authorization" % tag)
                for field in (
                    "performer",
                    "permitted_use",
                    "territory",
                    "term",
                    "revocation_process",
                    "handoff_binding",
                ):
                    if not nonempty(voice.get(field)):
                        self.failed("performer voice %s lacks %s" % (tag, field))
                if not isinstance(voice.get("prohibited_uses"), list) or not voice.get("prohibited_uses"):
                    self.failed("performer voice %s lacks prohibited uses" % tag)
                if not isinstance(voice.get("models"), list) or not voice.get("models"):
                    self.failed("performer voice %s lacks allowed models" % tag)
                if not isinstance(voice.get("providers"), list) or not voice.get("providers"):
                    self.failed("performer voice %s lacks allowed providers" % tag)
                if not isinstance(voice.get("media"), list) or not voice.get("media"):
                    self.failed("performer voice %s lacks allowed media" % tag)
                if not isinstance(voice.get("pronunciation_guide"), dict) or not voice.get("pronunciation_guide") or any(not nonempty(key) or not nonempty(value) for key, value in voice.get("pronunciation_guide", {}).items()):
                    self.failed("performer voice %s lacks pronunciation guide" % tag)
            elif kind == "built-in-licensed":
                if not nonempty(voice.get("provider_license")) or not nonempty(voice.get("intended_role")):
                    self.failed("built-in voice %s lacks provider license or intended role" % tag)
            else:
                self.failed("voice %s has unsupported source_kind" % tag)
            references = voice.get("reference_audio")
            if kind == "performer-reference" and (not isinstance(references, list) or not references):
                self.failed("performer voice %s lacks reference audio" % tag)
            elif isinstance(references, list):
                for index, reference in enumerate(references, start=1):
                    if not isinstance(reference, dict):
                        self.failed("voice %s reference %d is invalid" % (tag, index))
                        continue
                    self.verify_file(reference.get("path"), reference.get("sha256"), "%s audio reference %d" % (tag, index))
                    for field in ("transcript", "language", "controls", "must_not_influence"):
                        if not nonempty(reference.get(field)):
                            self.failed("voice %s reference %d lacks %s" % (tag, index, field))
            if voice.get("qa_status") != "passed" or not nonempty(voice.get("qa_by")) or not nonempty(voice.get("qa_at")):
                self.failed("voice %s has not passed QA" % tag)
            else:
                self.require_timestamp(voice.get("qa_at"), "voice %s QA" % tag)

    def audit_prompt(self, shot_id: Optional[str]) -> Tuple[Optional[Dict[str, Any]], Optional[Path], Dict[str, Dict[str, Any]], Optional[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        self.audit_scaffold()
        if shot_id is None:
            self.failed("--shot is required for the prompt gate")
            return None, None, {}, None, {}
        shot, shot_path = self.load_shot(shot_id)
        if shot is None or shot_path is None:
            return None, None, {}, None, {}
        self.verify_shot_card(shot, shot_path, shot_id)
        self.verify_text_tasks(shot, require_approved=True)
        rights = self.load_rights()
        bible, boards, _ = self.verify_visual_bible(shot, rights)
        registry, assets = self.verify_assets(shot, rights, boards)
        self.verify_voices(shot, rights)
        if not self.failures and not self.incomplete:
            self.passed("prompt gate passes for %s" % shot_id)
        return shot, shot_path, assets, bible, rights

    def find_compiled(self, shot: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[Path]]:
        shot_id = str(shot.get("shot_id"))
        revision = shot.get("shot_revision")
        candidates: List[Tuple[int, Path, Dict[str, Any]]] = []
        for path in sorted((self.root / "prompts" / "compiled").glob("%s-r*-v*.json" % shot_id)):
            value = self.load_json_path(path, "compiled prompt", False)
            if value is None:
                continue
            if value.get("shot_id") == shot_id and value.get("shot_revision") == revision:
                version = value.get("prompt_version")
                if isinstance(version, int) and version > 0:
                    candidates.append((version, path, value))
                else:
                    self.failed("compiled prompt has invalid prompt_version: %s" % path.relative_to(self.root))
        if not candidates:
            self.missing("no compiled prompt exists for %s revision %s" % (shot_id, revision))
            return None, None
        versions = [item[0] for item in candidates]
        if len(versions) != len(set(versions)):
            self.failed("duplicate compiled prompt version for %s" % shot_id)
        _, path, value = max(candidates, key=lambda item: item[0])
        return value, path

    def canonical_source_values(
        self,
        shot: Dict[str, Any],
        assets: Dict[str, Dict[str, Any]],
        bible: Optional[Dict[str, Any]],
        asset_passports: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Dict[int, List[str]]:
        lanes = shot.get("lanes") if isinstance(shot.get("lanes"), dict) else {}
        identity = lanes.get("identity") if isinstance(lanes.get("identity"), dict) else {}
        direction = lanes.get("direction") if isinstance(lanes.get("direction"), dict) else {}
        camera = lanes.get("camera_edit") if isinstance(lanes.get("camera_edit"), dict) else {}
        descriptors: List[str] = []
        reference_ids: List[str] = []
        for tag in shot.get("asset_tags", []):
            asset = assets.get(str(tag))
            if not isinstance(asset, dict):
                continue
            passport = asset_passports.get(str(tag)) if isinstance(asset_passports, dict) else None
            if passport is None:
                passport_path = self.safe_path(asset.get("passport_path"), "%s passport" % tag)
                passport = self.load_json_path(passport_path, "%s passport" % tag, False) if passport_path else None
            if passport is not None and nonempty(passport.get("canonical_descriptor")):
                descriptors.append(str(passport["canonical_descriptor"]))
            for reference in asset.get("reference_inputs", []):
                if isinstance(reference, dict) and nonempty(reference.get("reference_id")):
                    reference_ids.append(str(reference["reference_id"]))
        style_lock = bible.get("style_lock") if isinstance(bible, dict) else None
        style_text = str(style_lock.get("text")) if isinstance(style_lock, dict) and nonempty(style_lock.get("text")) else "<no-style-lock>"
        board_ids = [str(item) for item in shot.get("required_board_ids", []) if nonempty(item)]
        board_by_id = {
            item.get("board_id"): item
            for item in (bible.get("boards", []) if isinstance(bible, dict) else [])
            if isinstance(item, dict)
        }
        style_board_ids = [item for item in board_ids if isinstance(board_by_id.get(item), dict) and board_by_id[item].get("kind") == "style"]
        light_board_ids = [item for item in style_board_ids if board_by_id[item].get("category") == "light"]
        sound_board_ids = [item for item in style_board_ids if board_by_id[item].get("category") == "sound"]
        ban_values: List[str] = []
        if isinstance(bible, dict):
            by_id = {
                item.get("ban_id"): item
                for item in bible.get("ban_list", [])
                if isinstance(item, dict)
            }
            for ban_id in shot.get("applicable_ban_ids", []):
                ban = by_id.get(ban_id)
                if isinstance(ban, dict) and nonempty(ban.get("positive_condition")):
                    ban_values.append(str(ban["positive_condition"]))
        timing_values: List[str] = [str(direction.get("task")), str(shot.get("primary_action"))]
        for beat in shot.get("micro_beats", []) or shot.get("beats", []):
            if isinstance(beat, dict):
                timing_values.extend([str(beat.get("primary_change")), str(beat.get("end_state"))])
        life_values = [
            str(item.get("life_behavior"))
            for item in shot.get("visible_figures", [])
            if isinstance(item, dict) and nonempty(item.get("life_behavior"))
        ]
        characters = [str(item) for item in identity.get("characters", []) if nonempty(item)]
        dialogue = identity.get("verbatim_dialogue")
        return {
            1: [str(shot.get("scene_id")), str(shot.get("shot_id")), str(identity.get("description")), str(direction.get("shot_goal"))],
            2: [str(item) for item in shot.get("asset_tags", [])] + descriptors + reference_ids,
            3: [str(identity.get("location") or "<no-location-lock>"), str(direction.get("blocking"))],
            4: [str(shot.get("primary_action")), str(direction.get("blocking"))],
            5: [str(shot.get("duration_mode")), str(shot.get("duration_seconds"))],
            6: [str(camera.get("lens")), str(camera.get("angle"))],
            7: [str(camera.get("size")), str(camera.get("movement")), str(shot.get("camera_event", {}).get("path")), str(shot.get("camera_event", {}).get("event")), str(shot.get("camera_event", {}).get("stop"))],
            8: timing_values,
            9: [str(direction.get("dramaturgy")), str(identity.get("description"))],
            10: [style_text] + light_board_ids,
            11: [str(dialogue) if nonempty(dialogue) else "<no-dialogue>"] + sound_board_ids,
            12: characters + [str(direction.get("acting"))] + life_values,
            13: [style_text] + style_board_ids,
            14: [str(identity.get("complexity")), str(direction.get("shot_goal"))],
            15: ban_values + life_values,
        }

    def verify_block_contracts(
        self,
        blocks: List[Dict[str, Any]],
        shot: Dict[str, Any],
        assets: Dict[str, Dict[str, Any]],
        bible: Optional[Dict[str, Any]],
        asset_passports: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> None:
        by_id = {item.get("id"): item for item in blocks if isinstance(item, dict)}
        lanes = shot.get("lanes") if isinstance(shot.get("lanes"), dict) else {}
        identity = lanes.get("identity") if isinstance(lanes.get("identity"), dict) else {}
        camera = lanes.get("camera_edit") if isinstance(lanes.get("camera_edit"), dict) else {}
        characters = [str(item) for item in identity.get("characters", []) if nonempty(item)]
        props = [str(item) for item in identity.get("props", []) if nonempty(item)]

        def contract(block_id: int, required: Set[str]) -> Dict[str, Any]:
            value = by_id.get(block_id, {}).get("contract")
            if not isinstance(value, dict) or set(value) != required:
                self.failed("canonical block %d contract must contain exactly: %s" % (block_id, ", ".join(sorted(required))))
                return {}
            return value

        scene = contract(1, {"scene_id", "shot_id", "character_count", "duplicate_character_policy"})
        if scene.get("scene_id") != shot.get("scene_id") or scene.get("shot_id") != shot.get("shot_id") or scene.get("character_count") != len(characters) or scene.get("duplicate_character_policy") != "exactly-listed-once":
            self.failed("scene-context contract does not enforce exact character count and no duplicates")
        if len(characters) != len(set(characters)):
            self.failed("shot identity contains duplicate characters")

        active = contract(2, {"descriptors", "references"})
        expected_descriptors: Dict[str, str] = {}
        expected_references: List[Dict[str, Any]] = []
        for tag, asset in assets.items():
            passport = asset_passports.get(str(tag)) if isinstance(asset_passports, dict) else None
            if passport is None:
                passport_path = self.safe_path(asset.get("passport_path"), "%s passport" % tag)
                passport = self.load_json_path(passport_path, "%s passport" % tag, False) if passport_path else None
            if passport is not None:
                expected_descriptors[tag] = str(passport.get("canonical_descriptor"))
            for reference in asset.get("reference_inputs", []):
                if isinstance(reference, dict):
                    expected_references.append({
                        "reference_id": reference.get("reference_id"),
                        "controls": reference.get("controls"),
                        "must_not_influence": reference.get("must_not_influence"),
                    })
        if active.get("descriptors") != expected_descriptors or active.get("references") != expected_references:
            self.failed("active-reference contract diverges from locked descriptors or influence boundaries")

        location = contract(3, {"distances_m", "camera_line", "no_cross_line"})
        distances = location.get("distances_m")
        if not isinstance(distances, list) or not distances:
            self.failed("location-map contract lacks spatial distances in metres")
        else:
            for item in distances:
                if not isinstance(item, dict) or set(item) != {"from", "to", "metres"} or not nonempty(item.get("from")) or not nonempty(item.get("to")) or not isinstance(item.get("metres"), (int, float)) or isinstance(item.get("metres"), bool) or item.get("metres") <= 0:
                    self.failed("location-map distance is incomplete or non-positive")
        if not nonempty(location.get("camera_line")) or location.get("no_cross_line") is not True:
            self.failed("location-map contract lacks a protected camera line")

        blocking = contract(4, {"subjects"})
        subjects = blocking.get("subjects")
        expected_subjects = set(characters + props + ["camera"])
        if not isinstance(subjects, list):
            self.failed("first-frame contract lacks subject positions")
        else:
            subject_tags = [item.get("tag") for item in subjects if isinstance(item, dict)]
            if len(subject_tags) != len(subjects) or set(subject_tags) != expected_subjects or len(subject_tags) != len(set(subject_tags)) or any(not nonempty(item.get("position")) for item in subjects if isinstance(item, dict)):
                self.failed("first-frame contract must place every character, prop, and camera exactly once")

        format_mode = contract(5, {"output_format", "generation_mode"})
        if format_mode.get("output_format") != "video" or format_mode.get("generation_mode") not in ("text-to-video", "image-to-video", "reference-to-video"):
            self.failed("format-mode contract lacks exact video generation mode")
        optics = contract(6, {"lens", "fov_change_rule"})
        if optics.get("lens") != camera.get("lens") or optics.get("fov_change_rule") != "hard-cut-only":
            self.failed("optics contract does not preserve one lens and hard-cut-only FOV changes")
        camera_body = contract(7, {"position", "height_m", "angle", "support", "movement", "path", "stop"})
        camera_event = shot.get("camera_event") if isinstance(shot.get("camera_event"), dict) else {}
        if (
            not nonempty(camera_body.get("position"))
            or not isinstance(camera_body.get("height_m"), (int, float))
            or isinstance(camera_body.get("height_m"), bool)
            or camera_body.get("height_m") <= 0
            or camera_body.get("angle") != camera.get("angle")
            or not nonempty(camera_body.get("support"))
            or camera_body.get("movement") != camera.get("movement")
            or camera_body.get("path") != camera_event.get("path")
            or camera_body.get("stop") != camera_event.get("stop")
        ):
            self.failed("camera-body contract lacks bound position, height, support, movement, path, or stop")

        timing = contract(8, {"action", "timing_type", "beats"})
        expected_beats = shot.get("micro_beats") if shot.get("duration_mode") == "atomic" else shot.get("beats")
        if timing.get("action") != shot.get("primary_action") or timing.get("timing_type") != shot.get("action_timing_type") or timing.get("beats") != expected_beats:
            self.failed("action-timing contract diverges from the approved shot action and beats")
        physics = contract(9, {"initial_state", "damage", "debris", "consequences"})
        if any(not nonempty(physics.get(field)) for field in ("initial_state", "damage", "debris", "consequences")):
            self.failed("physics contract lacks state, damage, debris, or physical consequences")
        lighting = contract(10, {"location_sources", "shape", "palette", "grade"})
        if not isinstance(lighting.get("location_sources"), list) or not lighting.get("location_sources") or any(not nonempty(item) for item in lighting.get("location_sources", [])) or any(not nonempty(lighting.get(field)) for field in ("shape", "palette", "grade")):
            self.failed("lighting contract lacks motivated sources, shape, palette, or grade")
        location_tag = identity.get("location")
        location_asset = assets.get(str(location_tag)) if nonempty(location_tag) else None
        if isinstance(location_asset, dict):
            location_passport = asset_passports.get(str(location_tag)) if isinstance(asset_passports, dict) else None
            if location_passport is None:
                location_passport_path = self.safe_path(location_asset.get("passport_path"), "location passport")
                location_passport = self.load_json_path(location_passport_path, "location passport", False) if location_passport_path else None
            if isinstance(location_passport, dict) and (
                lighting.get("location_sources") != location_passport.get("motivated_light_sources")
                or lighting.get("shape") != location_passport.get("lighting_character")
                or lighting.get("palette") != location_passport.get("scene_palette")
                or lighting.get("grade") != location_passport.get("built_in_grade")
            ):
                self.failed("lighting contract diverges from the locked location passport")
        audio = contract(11, {"ambience", "in_frame_sound", "dialogue"})
        if not nonempty(audio.get("ambience")) or not nonempty(audio.get("in_frame_sound")) or audio.get("dialogue") != identity.get("verbatim_dialogue"):
            self.failed("audio contract lacks ambience, in-frame sound, or exact dialogue")
        acting = contract(12, {"characters"})
        acting_rows = acting.get("characters")
        if not isinstance(acting_rows, list):
            self.failed("character-acting contract lacks character directions")
        else:
            acting_tags = [item.get("tag") for item in acting_rows if isinstance(item, dict)]
            required_acting = {"tag", "posture", "gesture", "breath", "gaze", "reaction", "living_eyes"}
            if set(acting_tags) != set(characters) or len(acting_tags) != len(characters) or any(set(item) != required_acting or any(not nonempty(item.get(field)) for field in ("tag", "posture", "gesture", "breath", "gaze", "reaction")) or item.get("living_eyes") is not True for item in acting_rows if isinstance(item, dict)):
                self.failed("character-acting contract lacks posture, gesture, breath, gaze, reaction, or living eyes")
            expected_acting = [
                {
                    "tag": figure.get("tag"),
                    "posture": figure.get("posture"),
                    "gesture": figure.get("gesture"),
                    "breath": figure.get("breath"),
                    "gaze": figure.get("gaze"),
                    "reaction": figure.get("reaction"),
                    "living_eyes": True,
                }
                for figure in shot.get("visible_figures", [])
                if isinstance(figure, dict) and figure.get("tag") in characters
            ]
            if acting_rows != expected_acting:
                self.failed("character-acting contract diverges from the approved visible-figure directions")
        style = contract(13, {"locked_style", "colors"})
        style_lock = bible.get("style_lock") if isinstance(bible, dict) else {}
        if style.get("locked_style") != style_lock.get("text") or style.get("colors") != {"dominant": 60, "secondary": 30, "accent": 10}:
            self.failed("style-prefix contract lacks locked style or exact 60:30:10 allocation")
        quality = contract(14, {"checks"})
        required_quality = ["reference_match", "anatomy", "materials", "motion", "continuity", "lip_sync", "artifacts"]
        if quality.get("checks") != required_quality:
            self.failed("quality-bar contract lacks the exact seven review checks")
        positive = contract(15, {"positive_conditions", "failure_clause"})
        bible_conditions: List[str] = []
        if isinstance(bible, dict):
            ban_by_id = {item.get("ban_id"): item for item in bible.get("ban_list", []) if isinstance(item, dict)}
            for ban_id in shot.get("applicable_ban_ids", []):
                item = ban_by_id.get(ban_id)
                if isinstance(item, dict) and nonempty(item.get("positive_condition")):
                    bible_conditions.append(str(item["positive_condition"]))
        if positive.get("positive_conditions") != bible_conditions or not nonempty(positive.get("failure_clause")):
            self.failed("positive-constraints contract lacks exact visible conditions or a concrete failure clause")

    def verify_compiled(
        self,
        compiled: Dict[str, Any],
        compiled_path: Path,
        shot: Dict[str, Any],
        shot_path: Path,
        assets: Dict[str, Dict[str, Any]],
        bible: Optional[Dict[str, Any]],
        rights: Dict[str, Dict[str, Any]],
        snapshot_context: Optional[Dict[str, Any]] = None,
        historical: bool = False,
        verification_time: Optional[datetime] = None,
    ) -> None:
        if snapshot_context is None:
            snapshot_context = self.verify_governance_snapshot(
                compiled.get("governance_snapshot_path"),
                compiled.get("governance_snapshot_sha256"),
                shot,
                require_current_state=not historical,
            )
        snapshot_assets = snapshot_context.get("assets") if isinstance(snapshot_context, dict) else None
        snapshot_bible = snapshot_context.get("bible") if isinstance(snapshot_context, dict) else None
        snapshot_rights = snapshot_context.get("rights") if isinstance(snapshot_context, dict) else None
        asset_passports = snapshot_context.get("asset_passports") if isinstance(snapshot_context, dict) else None
        if isinstance(snapshot_context, dict):
            snapshot_path = snapshot_context.get("path")
            expected_snapshot_path = (
                snapshot_path.relative_to(self.root).as_posix()
                if isinstance(snapshot_path, Path)
                else None
            )
            if (
                compiled.get("governance_snapshot_path") != expected_snapshot_path
                or compiled.get("governance_snapshot_sha256") != snapshot_context.get("sha256")
            ):
                self.failed("compiled prompt governance snapshot binding differs from the verified snapshot")
        if not historical and isinstance(snapshot_context, dict):
            if snapshot_assets != assets:
                self.failed("current governance snapshot asset state differs from the live locked registry")
            if self.relevant_bible_state(snapshot_bible, shot) != self.relevant_bible_state(bible, shot):
                self.failed("current governance snapshot visual bible relevant state differs from the live approved bible")
            snapshot_voice_values = {
                str(tag): item.get("passport", {}).get("value")
                for tag, item in snapshot_context.get("voices", {}).items()
                if isinstance(item, dict) and isinstance(item.get("passport"), dict)
            } if isinstance(snapshot_context.get("voices"), dict) else {}
            live_voice_values = {
                str(tag): self.voice_passports[str(tag)][1]
                for tag in shot.get("voice_tags", [])
                if str(tag) in self.voice_passports
            }
            snapshot_rights_ids = self.relevant_rights_ids(
                snapshot_assets if isinstance(snapshot_assets, dict) else {},
                snapshot_bible,
                shot,
                snapshot_voice_values,
            )
            live_rights_ids = self.relevant_rights_ids(
                assets,
                bible,
                shot,
                live_voice_values,
            )
            rights_ids = snapshot_rights_ids | live_rights_ids
            snapshot_rights_projection = {
                rights_id: snapshot_rights.get(rights_id)
                for rights_id in rights_ids
            } if isinstance(snapshot_rights, dict) else {}
            live_rights_projection = {
                rights_id: rights.get(rights_id)
                for rights_id in rights_ids
            }
            if snapshot_rights_projection != live_rights_projection:
                self.failed("current governance snapshot relevant rights state differs from the live rights ledger")
        if compiled.get("schema_version") != 1:
            self.failed("compiled prompt has unsupported schema_version")
        if compiled.get("shot_id") != shot.get("shot_id") or compiled.get("shot_revision") != shot.get("shot_revision"):
            self.failed("compiled prompt identity does not match shot card")
        expected_shot_path = shot_path.relative_to(self.root).as_posix()
        if compiled.get("source_shot_card_path") != expected_shot_path:
            self.failed("compiled prompt points to the wrong shot card")
        self.verify_file(compiled.get("source_shot_card_path"), compiled.get("source_shot_card_sha256"), "compiled source shot card")
        snapshot_bible_record = (
            snapshot_context.get("value", {}).get("visual_bible")
            if isinstance(snapshot_context, dict) and isinstance(snapshot_context.get("value"), dict)
            else None
        )
        if (
            not isinstance(snapshot_bible_record, dict)
            or compiled.get("source_visual_bible_path") != snapshot_bible_record.get("source_path")
            or compiled.get("source_visual_bible_sha256") != snapshot_bible_record.get("source_sha256")
        ):
            self.failed("compiled prompt is not bound to its revision governance snapshot visual bible")
        if isinstance(bible, dict):
            board_by_id = {item.get("board_id"): item for item in bible.get("boards", []) if isinstance(item, dict)}
            expected_boards = [
                {
                    "board_id": board_id,
                    "sha256": sha256_text(json.dumps(board_by_id.get(board_id), sort_keys=True, separators=(",", ":"), ensure_ascii=False)),
                }
                for board_id in shot.get("required_board_ids", [])
                if board_id in board_by_id
            ]
            if compiled.get("source_boards") != expected_boards:
                self.failed("compiled prompt board provenance differs from the approved required boards")

        source_assets = compiled.get("source_assets")
        if not isinstance(source_assets, list):
            self.failed("compiled prompt source_assets must be a list")
            source_assets = []
        source_by_tag = {item.get("tag"): item for item in source_assets if isinstance(item, dict)}
        if len(source_by_tag) != len(source_assets) or set(source_by_tag) != set(assets):
            self.failed("compiled prompt source assets differ from the shot's locked assets")
        for tag, asset in assets.items():
            source = source_by_tag.get(tag)
            if (
                not isinstance(source, dict)
                or set(source) != {"tag", "version", "state_variant", "passport_sha256"}
                or source.get("version") != asset.get("version")
                or source.get("state_variant") != asset.get("state_variant")
                or source.get("passport_sha256") != asset.get("passport_sha256")
            ):
                self.failed("compiled prompt has stale or missing asset lock for %s" % tag)

        expected_voices: List[Dict[str, Any]] = []
        voice_tags = shot.get("voice_tags") if isinstance(shot.get("voice_tags"), list) else []
        if len(voice_tags) != len(set(str(item) for item in voice_tags)):
            self.failed("shot repeats a voice tag")
        for tag in voice_tags:
            snapshot_voice = (
                snapshot_context.get("voices", {}).get(str(tag))
                if isinstance(snapshot_context, dict) and isinstance(snapshot_context.get("voices"), dict)
                else None
            )
            if isinstance(snapshot_voice, dict) and isinstance(snapshot_voice.get("passport"), dict):
                passport_record = snapshot_voice["passport"]
                expected_voices.append(
                    {
                        "tag": str(tag),
                        "version": snapshot_voice.get("version"),
                        "passport_path": passport_record.get("source_path"),
                        "passport_sha256": passport_record.get("source_sha256"),
                    }
                )
            else:
                voice_entry = self.voice_passports.get(str(tag))
                if voice_entry is None:
                    continue
                voice_path, voice = voice_entry
                expected_voices.append(
                    {
                        "tag": str(tag),
                        "version": voice.get("version"),
                        "passport_path": voice_path.relative_to(self.root).as_posix(),
                        "passport_sha256": sha256_file(voice_path),
                    }
                )
        if compiled.get("source_voices") != expected_voices:
            self.failed("compiled prompt source voices differ from the shot's locked voice passports")

        if bible is not None:
            style_lock = bible.get("style_lock")
            if isinstance(style_lock, dict) and style_lock.get("status") == "approved":
                if compiled.get("style_lock_sha256") != style_lock.get("sha256"):
                    self.failed("compiled prompt has stale style lock")

        blocks = compiled.get("canonical_blocks")
        if not isinstance(blocks, list) or len(blocks) != 15:
            self.failed("compiled prompt must contain exactly fifteen canonical blocks")
            blocks = []
        else:
            observed = [(item.get("id"), item.get("name")) for item in blocks if isinstance(item, dict)]
            expected = list(enumerate(BLOCK_NAMES, start=1))
            if observed != expected:
                self.failed("canonical blocks are missing, duplicated, renamed, or out of order")
            if any(not isinstance(item, dict) or not nonempty(item.get("text")) for item in blocks):
                self.failed("every canonical block requires text")
            expected_sources = self.canonical_source_values(
                shot,
                assets,
                bible,
                asset_passports if isinstance(asset_passports, dict) else None,
            )
            for item in blocks:
                if not isinstance(item, dict) or not isinstance(item.get("id"), int):
                    continue
                block_id = int(item["id"])
                expected_values = expected_sources.get(block_id, [])
                if item.get("source_values") != expected_values:
                    self.failed("canonical block %d is not bound to the exact governed source values" % block_id)
                contract_value = item.get("contract")
                if not isinstance(contract_value, dict):
                    self.failed("canonical block %d lacks a structured contract" % block_id)
                    continue
                expected_text = canonical_block_text(str(item.get("name")), expected_values, contract_value)
                if item.get("text") != expected_text:
                    self.failed("canonical block %d is not the exact deterministic rendering" % block_id)
            self.verify_block_contracts(
                blocks,
                shot,
                assets,
                bible,
                asset_passports if isinstance(asset_passports, dict) else None,
            )
        if blocks:
            canonical = "\n".join(str(item.get("text", "")) for item in blocks)
            if compiled.get("canonical_prompt") != canonical or compiled.get("canonical_prompt_sha256") != sha256_text(canonical):
                self.failed("canonical prompt text or digest does not match its blocks")
            block_two = str(blocks[1].get("text", ""))
            for tag, asset in assets.items():
                passport = asset_passports.get(str(tag)) if isinstance(asset_passports, dict) else None
                if passport is None:
                    passport_path = self.safe_path(asset.get("passport_path"), "%s passport" % tag)
                    passport = self.load_json_path(passport_path, "%s passport" % tag, False) if passport_path else None
                if passport is not None and str(passport.get("canonical_descriptor")) not in block_two:
                    self.failed("canonical descriptor was omitted or paraphrased for %s" % tag)

        references = compiled.get("references")
        if not isinstance(references, list) or not references:
            self.failed("compiled prompt has no individually bound references")
        else:
            observed_references: Set[Tuple[Any, Any]] = set()
            observed_ids: Set[Any] = set()
            observed_paths: Set[Any] = set()
            for index, reference in enumerate(references, start=1):
                self.verify_reference(
                    reference,
                    rights,
                    "compiled reference %d" % index,
                    True,
                    verification_time,
                )
                if isinstance(reference, dict):
                    observed_references.add(
                        (reference.get("reference_id"), reference.get("sha256"))
                    )
                    observed_ids.add(reference.get("reference_id"))
                    observed_paths.add(reference.get("path"))
            expected_reference_rows = [
                reference
                for asset in assets.values()
                for reference in asset.get("reference_inputs", [])
                if isinstance(reference, dict)
            ]
            if isinstance(bible, dict):
                board_by_id = {item.get("board_id"): item for item in bible.get("boards", []) if isinstance(item, dict)}
                for board_id in shot.get("required_board_ids", []):
                    board = board_by_id.get(board_id)
                    if isinstance(board, dict) and board.get("kind") == "style":
                        expected_reference_rows.extend(reference for reference in board.get("references", []) if isinstance(reference, dict))
            reference_keys = ("reference_id", "path", "sha256", "kind", "controls", "must_not_influence", "output_count", "rights_id")
            expected_reference_map = {
                reference.get("reference_id"): {key: reference.get(key) for key in reference_keys}
                for reference in expected_reference_rows
            }
            observed_reference_map = {
                reference.get("reference_id"): {key: reference.get(key) for key in reference_keys}
                for reference in references
                if isinstance(reference, dict)
            }
            if observed_reference_map != expected_reference_map:
                self.failed("compiled references differ from the locked model-input pack")
            if len(observed_ids) != len(references) or len(observed_references) != len(references) or len(observed_paths) != len(references):
                self.failed("compiled references contain duplicate IDs, hashes, or paths")

        compile_info = compiled.get("compile")
        if not isinstance(compile_info, dict) or not nonempty(compile_info.get("target")):
            self.failed("compiled prompt lacks a target compiler record")
        else:
            mapping = compile_info.get("mapping")
            if not isinstance(mapping, list):
                self.failed("compile mapping must be a list")
            else:
                block_ids = [item.get("block_id") for item in mapping if isinstance(item, dict)]
                if block_ids != list(range(1, 16)) or any(not nonempty(item.get("destination")) for item in mapping if isinstance(item, dict)):
                    self.failed("compile mapping does not account for all fifteen blocks in order")
            additions = compile_info.get("model_specific_additions")
            if additions != []:
                self.failed("model-specific additions are closed until a later verified decision defines their semantics")

        conditions = compiled.get("ban_conditions")
        condition_by_id = {
            item.get("ban_id"): item.get("positive_condition")
            for item in conditions
            if isinstance(item, dict)
        } if isinstance(conditions, list) else {}
        for ban_id in shot.get("applicable_ban_ids", []):
            if not nonempty(condition_by_id.get(ban_id)):
                self.failed("compiled prompt lacks positive condition for %s" % ban_id)
            elif isinstance(bible, dict):
                bible_bans = {
                    item.get("ban_id"): item.get("positive_condition")
                    for item in bible.get("ban_list", [])
                    if isinstance(item, dict)
                }
                if condition_by_id.get(ban_id) != bible_bans.get(ban_id):
                    self.failed("compiled positive condition diverges from %s" % ban_id)
        if compiled.get("negative_prompt") is not None and compiled.get("negative_prompt") != "":
            self.failed("standing negative-prompt blocks are not approved")
        prompt = compiled.get("compiled_prompt")
        if not nonempty(prompt) or sha256_text(str(prompt)) != compiled.get("compiled_prompt_sha256"):
            self.failed("compiled prompt text is empty or hash-mismatched")
        elif blocks and prompt != compiled.get("canonical_prompt"):
            self.failed("compiled prompt must equal the ordered canonical rendering while model-specific additions are closed")

    def load_generation_log(self) -> List[Tuple[int, Dict[str, Any]]]:
        path = self.root / "docs" / "generation-log.jsonl"
        if not path.is_file():
            self.missing("generation log is absent")
            return []
        records: List[Tuple[int, Dict[str, Any]]] = []
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as error:
            self.failed("cannot read generation log: %s" % error)
            return []
        previous_digest: Optional[str] = None
        expected_sequence = 1
        for number, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as error:
                self.failed("invalid generation-log line %d: %s" % (number, error))
                continue
            if not isinstance(value, dict):
                self.failed("generation-log line %d is not an object" % number)
                continue
            if value.get("sequence") != expected_sequence:
                self.failed("generation-log line %d has a broken append sequence" % number)
            if value.get("previous_entry_sha256") != previous_digest:
                self.failed("generation-log line %d breaks the hash chain" % number)
            logged_at = parse_timestamp(value.get("logged_at"))
            if logged_at is None:
                self.failed("generation-log line %d lacks a valid logged_at timestamp" % number)
            recorded_digest = value.get("entry_sha256")
            unsigned = dict(value)
            unsigned.pop("entry_sha256", None)
            computed_digest = canonical_json_sha256(unsigned)
            if recorded_digest != computed_digest:
                self.failed("generation-log line %d has an invalid entry digest" % number)
            previous_digest = str(recorded_digest) if valid_sha256(recorded_digest) else computed_digest
            expected_sequence += 1
            records.append((number, value))
        return records

    def verify_generated_output_rights(
        self,
        rights: Any,
        provider: Any,
        model_id: Any,
        event_time: Optional[datetime],
        event_label: str,
    ) -> Optional[Dict[str, Any]]:
        required = {
            "project_name",
            "provider",
            "model_id",
            "rights_holder",
            "basis",
            "terms_reference",
            "permitted_use",
            "external_upload",
            "restrictions",
            "expires_at",
            "evidence_captured_at",
            "evidence_path",
            "evidence_sha256",
            "archive_suitable",
        }
        if not isinstance(rights, dict) or set(rights) != required:
            self.failed("generated-output rights have an invalid or non-canonical shape")
            return None
        if (
            rights.get("project_name") != self.project_name
            or rights.get("provider") != provider
            or rights.get("model_id") != model_id
        ):
            self.failed("generated-output rights are not bound to the planned transaction")
        for field in (
            "rights_holder",
            "terms_reference",
            "permitted_use",
            "restrictions",
        ):
            if not nonempty(rights.get(field)):
                self.failed("generated-output rights lack %s" % field)
        if rights.get("basis") != "provider-license-terms":
            self.failed("generated-output rights lack captured provider-license terms")
        if rights.get("external_upload") != "allowed":
            self.failed("generated outputs are not cleared for the governed external workflow")
        if rights.get("archive_suitable") is not True:
            self.failed("generated-output rights are not suitable for the governed archive")
        captured_at = self.require_timestamp(
            rights.get("evidence_captured_at"), "generated-output rights evidence"
        )
        if (
            captured_at is not None
            and event_time is not None
            and captured_at > event_time
        ):
            self.failed("generated-output rights evidence postdates %s" % event_label)
        expires_at_value = rights.get("expires_at")
        if expires_at_value is not None:
            expires_at = self.require_timestamp(
                expires_at_value, "generated-output rights expiry"
            )
            if (
                expires_at is not None
                and event_time is not None
                and expires_at <= event_time
            ):
                self.failed("generated-output rights have expired at %s" % event_label)
        evidence_path = self.verify_file(
            rights.get("evidence_path"),
            rights.get("evidence_sha256"),
            "generated-output provider-license evidence",
        )
        if evidence_path is not None:
            try:
                evidence_path.relative_to(self.root / "docs" / "rights")
            except ValueError:
                self.failed("generated-output provider-license evidence is outside docs/rights/")
        return rights

    def verify_run_plan(
        self,
        plan_path: Path,
        shot: Dict[str, Any],
        attempt: int,
        compiled_path: Path,
        compiled: Dict[str, Any],
        historical: bool = False,
        snapshot_context: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Verify the exact non-billable packet that must precede one provider call."""
        revision = shot.get("shot_revision")
        expected_path = (
            self.root
            / "generations"
            / str(shot.get("shot_id"))
            / ("r%02d" % revision if isinstance(revision, int) else "r-invalid")
            / ("attempt-%02d" % attempt)
            / "submit-plan.json"
        )
        secured = self.secure_path(plan_path, "run plan", absent_ok=False)
        if secured is None:
            return None
        if secured != expected_path:
            self.failed("run plan is outside its prescribed attempt directory")
        plan = self.load_json_path(secured, "run plan", False)
        if plan is None:
            return None
        identity = {
            "project_name": self.project_name,
            "scene_id": shot.get("scene_id"),
            "shot_id": shot.get("shot_id"),
            "shot_revision": revision,
            "attempt": attempt,
            "run_count": 1,
        }
        if plan.get("schema_version") != 1:
            self.failed("run plan has unsupported schema_version")
        for field, expected in identity.items():
            if plan.get(field) != expected:
                self.failed("run plan is not bound to %s" % field)
        change = plan.get("change")
        if not isinstance(change, dict) or set(change) != {
            "kind",
            "path",
            "before",
            "after",
        } or not nonempty(change.get("kind")) or change.get("after") is None:
            self.failed("run plan lacks an exact canonical change record")
            change = {}
        if attempt == 1:
            if (
                plan.get("previous_attempt") is not None
                or plan.get("submission_reason") != "initial"
                or change
                != {
                    "kind": "initial",
                    "path": None,
                    "before": None,
                    "after": "initial submission",
                }
                or plan.get("retry_authorization") is not None
                or plan.get("structural_action") is not None
                or plan.get("successor_revision") is not None
                or plan.get("successor_shot_ids") is not None
            ):
                self.failed("attempt-01 run plan is not a canonical initial submission")
        elif 2 <= attempt <= 14:
            if plan.get("previous_attempt") != attempt - 1:
                self.failed("run plan does not name the immediately preceding attempt")
            reason = plan.get("submission_reason")
            if reason == "creative-iteration":
                if change.get("kind") not in ("provider-variable", "prompt-line"):
                    self.failed("creative run plan lacks one supported controlled change")
                if plan.get("retry_authorization") is not None:
                    self.failed("creative run plan may not claim retry authorization")
            elif reason == "provider-retry":
                retry = plan.get("retry_authorization")
                if (
                    change.get("kind") != "provider-retry"
                    or not isinstance(retry, dict)
                    or set(retry)
                    != {
                        "retry_of_prediction_id",
                        "reference",
                        "authorized_by",
                        "authorized_at",
                    }
                    or any(
                        not nonempty(retry.get(field))
                        for field in (
                            "retry_of_prediction_id",
                            "reference",
                            "authorized_by",
                            "authorized_at",
                        )
                    )
                ):
                    self.failed("provider-retry run plan lacks a canonical explicit retry decision")
            else:
                self.failed("run plan has an unsupported submission reason")
            if (
                plan.get("structural_action") is not None
                or plan.get("successor_revision") is not None
                or plan.get("successor_shot_ids") is not None
            ):
                self.failed("non-structural run plan claims structural successor fields")
        elif attempt == 15:
            if (
                plan.get("previous_attempt") != 14
                or plan.get("submission_reason") != "structural"
                or change.get("kind") != "structural"
                or plan.get("structural_action")
                not in ("split-shot", "remove-action", "change-angle")
                or plan.get("retry_authorization") is not None
            ):
                self.failed("attempt-15 run plan lacks its governed structural decision")
        for field in ("provider", "route", "model_id"):
            if not nonempty(plan.get(field)):
                self.failed("run plan lacks %s" % field)
        if (
            plan.get("provider") != GOVERNED_PROVIDER
            or plan.get("route") != GOVERNED_ROUTE
        ):
            self.failed("run plan provider/route is outside governed Atlas policy")
        model_match = (
            SEEDANCE_MODEL_ID.fullmatch(str(plan.get("model_id")))
            if nonempty(plan.get("model_id"))
            else None
        )
        blocks = compiled.get("canonical_blocks")
        format_contract = next(
            (
                item.get("contract")
                for item in blocks
                if isinstance(item, dict) and item.get("id") == 5
            ),
            None,
        ) if isinstance(blocks, list) else None
        generation_mode = (
            format_contract.get("generation_mode")
            if isinstance(format_contract, dict)
            else None
        )
        if model_match is None:
            self.failed("planned model is outside the canonical Seedance family")
        else:
            if model_match.group(2) != generation_mode:
                self.failed(
                    "planned Seedance route does not match the compiled generation mode"
                )
        expected_prompt_path = compiled_path.relative_to(self.root).as_posix()
        if plan.get("prompt_path") != expected_prompt_path or plan.get("prompt_sha256") != sha256_file(compiled_path):
            self.failed("run plan is not bound to the selected compiled prompt bytes")
        parameters = plan.get("parameters")
        if not isinstance(parameters, dict) or not parameters:
            self.failed("run plan parameters must be a non-empty object")
            parameters = {}
        if plan.get("parameters_sha256") != canonical_json_sha256(parameters):
            self.failed("run plan parameter digest is invalid")
        references = plan.get("references")
        expected_references = compiled.get("references")
        if references != expected_references:
            self.failed("run plan reference pack differs from the compiled prompt")
        if plan.get("reference_pack_sha256") != canonical_json_sha256(references):
            self.failed("run plan reference-pack digest is invalid")
        if plan.get("source_assets") != compiled.get("source_assets"):
            self.failed("run plan asset locks differ from the compiled prompt")
        if plan.get("source_voices") != compiled.get("source_voices"):
            self.failed("run plan voice locks differ from the compiled prompt")
        if (
            plan.get("governance_snapshot_path")
            != compiled.get("governance_snapshot_path")
            or plan.get("governance_snapshot_sha256")
            != compiled.get("governance_snapshot_sha256")
        ):
            self.failed("run plan governance snapshot binding differs from the compiled prompt")

        if snapshot_context is None:
            snapshot_context = self.verify_governance_snapshot(
                plan.get("governance_snapshot_path"),
                plan.get("governance_snapshot_sha256"),
                shot,
                require_current_state=False,
            )

        planned_at = self.require_timestamp(plan.get("planned_at"), "run plan")
        captured_at = (
            snapshot_context.get("captured_at")
            if isinstance(snapshot_context, dict)
            else None
        )
        if (
            isinstance(captured_at, datetime)
            and isinstance(planned_at, datetime)
            and captured_at > planned_at
        ):
            self.failed("governance snapshot capture postdates the run plan")
        self.verify_generated_output_rights(
            plan.get("generated_output_rights"),
            plan.get("provider"),
            plan.get("model_id"),
            planned_at,
            "run planning",
        )
        evidence_specs = (
            ("catalog", "catalog_evidence_path", "catalog_evidence_sha256"),
            ("schema", "schema_evidence_path", "schema_evidence_sha256"),
            ("calculate", "calculate_evidence_path", "calculate_evidence_sha256"),
        )
        evidence: Dict[str, Dict[str, Any]] = {}
        for label, path_field, hash_field in evidence_specs:
            evidence_path = self.verify_file(plan.get(path_field), plan.get(hash_field), "%s evidence" % label)
            value = self.load_json_path(evidence_path, "%s evidence" % label, False) if evidence_path else None
            if value is None:
                continue
            evidence[label] = value
            if value.get("schema_version") != 1:
                self.failed("%s evidence has unsupported schema_version" % label)
            if value.get("retrieval_method") != "atlas-live-read-only":
                self.failed("%s evidence is not a captured live read-only Atlas response" % label)
            source_url = value.get("source_url")
            if not atlas_https_url(source_url):
                self.failed("%s evidence URL is not Atlas-hosted HTTPS" % label)
            time_field = "calculated_at" if label == "calculate" else "retrieved_at"
            evidence_time = self.require_timestamp(value.get(time_field), "%s evidence" % label)
            if evidence_time is not None and planned_at is not None:
                age_seconds = (planned_at - evidence_time).total_seconds()
                if age_seconds < 0:
                    self.failed("%s evidence postdates the run plan" % label)
                elif age_seconds > 86400:
                    self.failed("%s evidence is more than 24 hours old at planning time" % label)

        model_id = plan.get("model_id")
        catalog = evidence.get("catalog", {})
        model_ids = catalog.get("model_ids")
        if not isinstance(model_ids, list) or model_id not in model_ids or len(model_ids) != len(set(str(item) for item in model_ids)):
            self.failed("catalog evidence does not uniquely include the planned model")
        raw_families = complete_seedance_families(model_ids)
        qualified_value = catalog.get("qualified_families")
        qualified: Dict[str, Dict[str, str]] = {}
        if not isinstance(qualified_value, list) or not qualified_value:
            self.failed("catalog evidence has no resolver-qualified Seedance family")
        else:
            for index, family in enumerate(qualified_value, start=1):
                if not isinstance(family, dict) or set(family) != {
                    "version",
                    "models",
                    "compatibility_floor",
                }:
                    self.failed("qualified Seedance family %d has an invalid shape" % index)
                    continue
                version = family.get("version")
                models = family.get("models")
                compatibility = family.get("compatibility_floor")
                expected_models = {
                    route: "bytedance/seedance-%s/%s" % (version, route)
                    for route in SEEDANCE_ROUTES
                } if isinstance(version, str) and re.fullmatch(r"\d+(?:\.\d+)*", version) else None
                if (
                    expected_models is None
                    or models != expected_models
                    or version not in raw_families
                    or raw_families.get(version) != expected_models
                ):
                    self.failed("qualified Seedance family %d is not a complete canonical catalog triplet" % index)
                    continue
                if (
                    not isinstance(compatibility, dict)
                    or set(compatibility) != set(SEEDANCE_COMPATIBILITY_CHECKS)
                    or any(
                        compatibility.get(check) is not True
                        for check in SEEDANCE_COMPATIBILITY_CHECKS
                    )
                ):
                    self.failed("qualified Seedance family %d lacks a passing capability floor" % index)
                    continue
                if version in qualified:
                    self.failed("qualified Seedance family repeats version %s" % version)
                    continue
                qualified[version] = models
        if qualified:
            latest_version = max(qualified, key=numeric_version_key)
            selected_version = catalog.get("selected_version")
            selected_models = catalog.get("selected_models")
            if (
                selected_version != latest_version
                or selected_models != qualified[latest_version]
                or model_id
                != (
                    selected_models.get(model_match.group(2))
                    if isinstance(selected_models, dict) and model_match is not None
                    else None
                )
            ):
                self.failed(
                    "planned model is not the latest resolver-qualified canonical Seedance family"
                )
        if catalog.get("resolver_policy") != "latest-stable-compatible-public":
            self.failed("catalog evidence lacks the governed Seedance resolver policy")
        if catalog.get("resolver_path") != SEEDANCE_RESOLVER_PATH:
            self.failed("catalog evidence is not bound to the governed Seedance resolver")
        elif historical:
            if not valid_sha256(catalog.get("resolver_sha256")):
                self.failed("historical catalog evidence lacks a valid resolver digest")
        else:
            self.verify_file(
                catalog.get("resolver_path"),
                catalog.get("resolver_sha256"),
                "Seedance resolver implementation",
            )
        schema = evidence.get("schema", {})
        if schema.get("model_id") != model_id:
            self.failed("schema evidence is for a different model")
        allowed = schema.get("allowed_parameters")
        required = schema.get("required_parameters")
        parameter_keys = set(parameters)
        if not isinstance(allowed, list) or any(not nonempty(item) for item in allowed) or not parameter_keys.issubset(set(allowed)):
            self.failed("run plan contains a parameter absent from the captured schema")
        if not isinstance(required, list) or any(not nonempty(item) for item in required) or not set(required).issubset(parameter_keys):
            self.failed("run plan omits a parameter required by the captured schema")
        parameter_schema = schema.get("parameter_schema")
        if (
            not isinstance(parameter_schema, dict)
            or not isinstance(allowed, list)
            or set(parameter_schema) != set(allowed)
        ):
            self.failed("schema evidence lacks exact constraints for every allowed parameter")
            parameter_schema = {}
        for name, value in parameters.items():
            constraint = parameter_schema.get(name)
            if not isinstance(constraint, dict):
                self.failed("schema evidence lacks constraints for parameter %s" % name)
                continue
            expected_type = constraint.get("type")
            if not nonempty(expected_type) or not value_has_json_type(value, str(expected_type)):
                self.failed("run plan parameter %s has the wrong captured type" % name)
                continue
            enum = constraint.get("enum")
            if enum is not None and (not isinstance(enum, list) or value not in enum):
                self.failed("run plan parameter %s is outside the captured enum" % name)
            minimum = constraint.get("minimum")
            maximum = constraint.get("maximum")
            if minimum is not None and (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not isinstance(minimum, (int, float))
                or isinstance(minimum, bool)
                or value < minimum
            ):
                self.failed("run plan parameter %s is below the captured minimum" % name)
            if maximum is not None and (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not isinstance(maximum, (int, float))
                or isinstance(maximum, bool)
                or value > maximum
            ):
                self.failed("run plan parameter %s exceeds the captured maximum" % name)

        duration = parameters.get("duration")
        if (
            not isinstance(duration, int)
            or isinstance(duration, bool)
            or duration != shot.get("duration_seconds")
        ):
            self.failed("run plan duration does not match the approved shot")
        if parameters.get("resolution") != "1080p":
            self.failed("run plan resolution must be native 1080p")
        ratio = parameters.get("ratio")
        governed_ratios = {"16:9", "9:16", "1:1", "4:3", "3:4", "21:9"}
        if generation_mode == "image-to-video":
            if ratio != "adaptive":
                self.failed("run plan ratio must be adaptive for Seedance image-to-video")
        elif ratio not in governed_ratios:
            self.failed("run plan ratio is outside the governed Seedance envelope")
        seed = parameters.get("seed")
        if not isinstance(seed, int) or isinstance(seed, bool):
            self.failed("run plan seed must be an integer")
        dialogue = shot.get("lanes", {}).get("identity", {}).get("verbatim_dialogue") if isinstance(shot.get("lanes"), dict) else None
        if (nonempty(dialogue) or bool(shot.get("voice_tags"))) and parameters.get("generate_audio") is not True:
            self.failed("run plan must enable native audio for a dialogue or voice shot")
        calculate = evidence.get("calculate", {})
        estimated = plan.get("estimated_cost")
        currency = plan.get("currency")
        if not isinstance(estimated, (int, float)) or isinstance(estimated, bool) or estimated < 0:
            self.failed("run plan estimated_cost must be a non-negative number")
        if not isinstance(currency, str) or re.fullmatch(r"[A-Z]{3}", currency) is None:
            self.failed("run plan currency must be a three-letter code")
        if (
            calculate.get("model_id") != model_id
            or calculate.get("parameters_sha256") != plan.get("parameters_sha256")
            or calculate.get("run_count") != 1
            or calculate.get("currency") != currency
            or calculate.get("estimated_total") != estimated
        ):
            self.failed("calculate evidence does not reproduce the exact planned transaction")
        if plan.get("creative_profile_status") not in (
            "schema-verified-creative-behavior-unmeasured",
            "calibrated",
        ):
            self.failed("run plan lacks an honest creative-profile status")
        return plan

    def verify_run_plan_freshness(
        self,
        plan: Dict[str, Any],
        event_time: Optional[datetime],
        event_label: str,
    ) -> None:
        if event_time is None:
            return
        self.verify_generated_output_rights(
            plan.get("generated_output_rights"),
            plan.get("provider"),
            plan.get("model_id"),
            event_time,
            event_label,
        )
        planned_at = parse_timestamp(plan.get("planned_at"))
        if planned_at is not None:
            plan_age = (event_time - planned_at).total_seconds()
            if plan_age < 0:
                self.failed("run plan postdates %s" % event_label)
            elif plan_age > 86400:
                self.failed("run plan is more than 24 hours old at %s" % event_label)
        for label, path_field, time_field in (
            ("catalog", "catalog_evidence_path", "retrieved_at"),
            ("schema", "schema_evidence_path", "retrieved_at"),
            ("calculate", "calculate_evidence_path", "calculated_at"),
        ):
            evidence_path = self.safe_path(plan.get(path_field), "%s evidence" % label)
            evidence = (
                self.load_json_path(evidence_path, "%s evidence" % label, False)
                if evidence_path is not None
                else None
            )
            evidence_time = parse_timestamp(evidence.get(time_field)) if evidence else None
            if evidence_time is None:
                continue
            age = (event_time - evidence_time).total_seconds()
            if age < 0:
                self.failed("run-plan evidence postdates %s: %s" % (event_label, label))
            elif age > 86400:
                self.failed(
                    "run-plan evidence is more than 24 hours old at %s: %s"
                    % (event_label, label)
                )

    def verify_packet_authorization(
        self,
        plan: Dict[str, Any],
        plan_path: Path,
        authorization_path: Optional[Path],
        submission_time: Optional[datetime] = None,
    ) -> Optional[datetime]:
        """Validate a pre-receipt billable decision against its exact plan."""
        if authorization_path is None:
            self.failed("active provider task lacks its billable authorization artifact")
            return None
        secured = self.secure_path(
            authorization_path, "pending billable authorization", absent_ok=False
        )
        if secured is None:
            return None
        if secured != plan_path.parent / "authorization.json":
            self.failed("pending billable authorization is outside the attempt directory")
        authorization = self.load_json_path(
            secured, "pending billable authorization", False
        )
        if authorization is None:
            return None
        required = {
            "schema_version",
            "decision",
            "plan_path",
            "plan_sha256",
            "run_count",
            "max_cost",
            "currency",
            "authorized_by",
            "authorized_at",
        }
        if set(authorization) != required or authorization.get("schema_version") != 1:
            self.failed("pending billable authorization has a non-canonical schema")
        plan_relative = plan_path.relative_to(self.root).as_posix()
        max_cost = authorization.get("max_cost")
        estimate = plan.get("estimated_cost")
        if (
            authorization.get("decision") != "approved"
            or authorization.get("plan_path") != plan_relative
            or authorization.get("plan_sha256") != sha256_file(plan_path)
            or authorization.get("run_count") != 1
            or authorization.get("currency") != plan.get("currency")
            or not nonempty(authorization.get("authorized_by"))
            or not isinstance(max_cost, (int, float))
            or isinstance(max_cost, bool)
            or max_cost < 0
            or not isinstance(estimate, (int, float))
            or isinstance(estimate, bool)
            or max_cost < estimate
        ):
            self.failed(
                "pending billable authorization is not bound to the exact run-plan digest and cost"
            )
        authorized_at = self.require_timestamp(
            authorization.get("authorized_at"), "pending billable authorization"
        )
        if (
            authorized_at is not None
            and submission_time is not None
            and authorized_at > submission_time
        ):
            self.failed("pending billable authorization postdates provider submission")
        self.verify_run_plan_freshness(
            plan, authorized_at, "billable authorization"
        )
        return authorized_at

    def verify_active_attempt_packet(
        self,
        packet: Dict[str, Any],
        plan: Dict[str, Any],
        plan_path: Path,
    ) -> None:
        intent_path = packet.get("intent_path")
        intent = (
            self.load_json_path(intent_path, "active submit intent", False)
            if isinstance(intent_path, Path)
            else None
        )
        if intent is None:
            return
        started_at = self.require_timestamp(
            intent.get("submission_started_at"), "active submit intent start"
        )
        persisted_at = self.require_timestamp(
            intent.get("prediction_persisted_at"), "active submit intent persistence"
        )
        if (
            started_at is not None
            and persisted_at is not None
            and persisted_at < started_at
        ):
            self.failed("active prediction persistence predates provider submission")
        self.verify_packet_authorization(
            plan, plan_path, packet.get("authorization_path"), started_at
        )
        self.verify_run_plan_freshness(plan, started_at, "provider submission")


    def verify_receipt_v2(
        self,
        entry: Dict[str, Any],
        receipt: Dict[str, Any],
        receipt_path: Path,
        assets: Dict[str, Dict[str, Any]],
        shot: Dict[str, Any],
        compiled: Dict[str, Any],
        compiled_path: Path,
        rights: Dict[str, Dict[str, Any]],
    ) -> None:
        if receipt.get("schema_version") != 1:
            self.failed("generation receipt has unsupported schema_version")
        receipt_compiled_path = self.safe_path(receipt.get("prompt_path"), "receipt compiled prompt")
        receipt_compiled: Optional[Dict[str, Any]] = None
        historic_shot: Optional[Dict[str, Any]] = None
        historic_snapshot: Optional[Dict[str, Any]] = None
        historic_rights: Dict[str, Dict[str, Any]] = {}
        if receipt_compiled_path is not None:
            try:
                receipt_compiled_path.relative_to(self.root / "prompts" / "compiled")
            except ValueError:
                self.failed("receipt prompt is not under prompts/compiled/")
            if receipt_compiled_path.is_file() and valid_sha256(receipt.get("prompt_sha256")) and sha256_file(receipt_compiled_path) == receipt.get("prompt_sha256"):
                receipt_compiled = self.load_json_path(receipt_compiled_path, "receipt compiled prompt", False)
            else:
                self.failed("receipt compiled prompt is missing or hash-mismatched")
        if receipt_compiled is not None:
            source_path = self.verify_file(
                receipt_compiled.get("source_shot_card_path"),
                receipt_compiled.get("source_shot_card_sha256"),
                "receipt source shot card",
            )
            historic_shot = self.load_json_path(source_path, "receipt source shot card", False) if source_path else None
            if (
                receipt_compiled.get("schema_version") != 1
                or receipt_compiled.get("shot_id") != receipt.get("shot_id")
                or receipt_compiled.get("shot_revision") != receipt.get("shot_revision")
            ):
                self.failed("receipt compiled prompt identity differs from the receipt")
            blocks = receipt_compiled.get("canonical_blocks")
            if not isinstance(blocks, list) or [(item.get("id"), item.get("name")) for item in blocks if isinstance(item, dict)] != list(enumerate(BLOCK_NAMES, start=1)):
                self.failed("historical receipt prompt lacks the canonical fifteen blocks")
            elif any(not nonempty(item.get("text")) for item in blocks):
                self.failed("historical receipt prompt has an empty canonical block")
            else:
                canonical = "\n".join(str(item.get("text")) for item in blocks)
                if receipt_compiled.get("canonical_prompt") != canonical or receipt_compiled.get("canonical_prompt_sha256") != sha256_text(canonical):
                    self.failed("historical receipt canonical prompt is hash-inconsistent")
                compiled_text = receipt_compiled.get("compiled_prompt")
                if (
                    not nonempty(compiled_text)
                    or receipt_compiled.get("compiled_prompt_sha256") != sha256_text(str(compiled_text))
                    or compiled_text != canonical
                ):
                    self.failed("historical receipt provider prompt is not the exact canonical compilation")
            if historic_shot is not None and source_path is not None:
                historic_snapshot = self.verify_governance_snapshot(
                    receipt.get("governance_snapshot_path"),
                    receipt.get("governance_snapshot_sha256"),
                    historic_shot,
                    require_current_state=False,
                )
                if isinstance(historic_snapshot, dict):
                    historic_rights = historic_snapshot.get("rights", {})
                    self.verify_compiled(
                        receipt_compiled,
                        receipt_compiled_path,
                        historic_shot,
                        source_path,
                        historic_snapshot.get("assets", {}),
                        historic_snapshot.get("bible"),
                        historic_rights,
                        snapshot_context=historic_snapshot,
                        historical=True,
                        verification_time=parse_timestamp(receipt.get("submitted_at")),
                    )
        if historic_shot is None:
            historic_shot = shot
        if (
            receipt.get("project_name") != self.project_name
            or receipt.get("scene_id") != historic_shot.get("scene_id")
            or receipt.get("shot_id") != entry.get("shot_id")
            or receipt.get("shot_revision") != entry.get("shot_revision")
            or receipt.get("attempt") != entry.get("attempt")
        ):
            self.failed("receipt identity differs from its project, shot card, or generation-log entry")
        attempt = receipt.get("attempt")
        revision = receipt.get("shot_revision")
        if not isinstance(attempt, int) or isinstance(attempt, bool) or not 1 <= attempt <= 15:
            self.failed("attempt must be between 1 and 15")
            return
        if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
            self.failed("receipt has an invalid shot revision")
            return
        expected_receipt = self.root / "generations" / str(receipt.get("shot_id")) / ("r%02d" % revision) / ("attempt-%02d" % attempt) / "receipt.json"
        if receipt_path != expected_receipt:
            self.failed("generation receipt is outside its prescribed attempt directory")
        self.verify_file(receipt.get("prompt_path"), receipt.get("prompt_sha256"), "receipt prompt")

        plan: Optional[Dict[str, Any]] = None
        run_plan_path = self.verify_file(
            receipt.get("run_plan_path"),
            receipt.get("run_plan_sha256"),
            "receipt run plan",
        )
        if (
            run_plan_path is not None
            and receipt_compiled is not None
            and receipt_compiled_path is not None
            and historic_shot is not None
        ):
            plan = self.verify_run_plan(
                run_plan_path,
                historic_shot,
                attempt,
                receipt_compiled_path,
                receipt_compiled,
                historical=True,
                snapshot_context=historic_snapshot,
            )
        if plan is not None:
            bound_fields = (
                "project_name",
                "scene_id",
                "shot_id",
                "shot_revision",
                "attempt",
                "provider",
                "route",
                "model_id",
                "prompt_path",
                "prompt_sha256",
                "parameters",
                "references",
                "source_assets",
                "source_voices",
                "governance_snapshot_path",
                "governance_snapshot_sha256",
                "creative_profile_status",
                "change",
                "previous_attempt",
                "submission_reason",
                "retry_authorization",
                "structural_action",
                "successor_revision",
                "successor_shot_ids",
            )
            for field in bound_fields:
                if receipt.get(field) != plan.get(field):
                    self.failed("receipt diverges from its authorized run plan: %s" % field)

        change = receipt.get("change")
        if not isinstance(change, dict) or not nonempty(change.get("kind")) or change.get("after") is None:
            self.failed("receipt lacks an exact change record")
        elif attempt == 1:
            if change.get("kind") != "initial" or receipt.get("previous_attempt") is not None or receipt.get("submission_reason") != "initial":
                self.failed("attempt 1 must be initial with no predecessor")
        elif 2 <= attempt <= 14:
            if change.get("kind") not in ("prompt-line", "provider-variable", "provider-retry") or receipt.get("previous_attempt") != attempt - 1:
                self.failed("attempt %d must name one controlled change and its predecessor" % attempt)
        else:
            if change.get("kind") != "structural" or receipt.get("submission_reason") != "structural":
                self.failed("attempt 15 must be recorded as a structural decision")
            if receipt.get("structural_action") not in ("split-shot", "remove-action", "change-angle"):
                self.failed("attempt 15 requires an approved structural action")
            if receipt.get("successor_revision") != revision + 1 and not receipt.get("successor_shot_ids"):
                self.failed("attempt 15 requires a successor revision or new shot IDs")

        if receipt.get("duration_mode") != historic_shot.get("duration_mode"):
            self.failed("receipt duration mode differs from its shot card")
        if receipt.get("creative_profile_status") not in ("schema-verified-creative-behavior-unmeasured", "calibrated"):
            self.failed("receipt lacks an honest creative-profile status")
        source_assets = receipt.get("source_assets")
        source_by_tag = {item.get("tag"): item for item in source_assets if isinstance(item, dict)} if isinstance(source_assets, list) else {}
        compiled_assets = receipt_compiled.get("source_assets") if isinstance(receipt_compiled, dict) else None
        compiled_asset_by_tag = {item.get("tag"): item for item in compiled_assets if isinstance(item, dict)} if isinstance(compiled_assets, list) else {}
        if not isinstance(source_assets, list) or len(source_by_tag) != len(source_assets) or source_by_tag != compiled_asset_by_tag:
            self.failed("receipt source assets differ from its compiled prompt locks")
        source_voices = receipt.get("source_voices")
        compiled_voices = receipt_compiled.get("source_voices") if isinstance(receipt_compiled, dict) else None
        if not isinstance(source_voices, list) or source_voices != compiled_voices:
            self.failed("receipt source voices differ from its compiled prompt locks")
            source_voices = []
        for index, voice_source in enumerate(source_voices, start=1):
            if not isinstance(voice_source, dict):
                self.failed("receipt voice source %d is invalid" % index)
                continue
            snapshot_voice = (
                historic_snapshot.get("voices", {}).get(str(voice_source.get("tag")))
                if isinstance(historic_snapshot, dict)
                and isinstance(historic_snapshot.get("voices"), dict)
                else None
            )
            passport_record = snapshot_voice.get("passport") if isinstance(snapshot_voice, dict) else None
            voice = passport_record.get("value") if isinstance(passport_record, dict) else None
            if (
                not isinstance(passport_record, dict)
                or voice_source.get("passport_path") != passport_record.get("source_path")
                or voice_source.get("passport_sha256") != passport_record.get("source_sha256")
                or not isinstance(voice, dict)
            ):
                self.failed("receipt voice passport %d differs from the historical governance snapshot" % index)
                continue
            if voice.get("tag") != voice_source.get("tag") or voice.get("version") != voice_source.get("version"):
                self.failed("receipt voice source %d identity differs from its passport" % index)
            if not allowed_by_scope(voice.get("providers"), str(receipt.get("provider"))):
                self.failed("receipt voice %s does not allow provider %s" % (voice.get("tag"), receipt.get("provider")))
            if not allowed_by_scope(voice.get("models"), str(receipt.get("model_id"))):
                self.failed("receipt voice %s does not allow model %s" % (voice.get("tag"), receipt.get("model_id")))
            if not allowed_by_scope(voice.get("media"), "audio"):
                self.failed("receipt voice %s does not allow audio processing" % voice.get("tag"))
            self.verify_rights(
                voice.get("rights_id"),
                historic_rights,
                "receipt voice %s" % voice.get("tag"),
                provider=str(receipt.get("provider")),
                model=str(receipt.get("model_id")),
                medium="audio",
                verification_time=parse_timestamp(receipt.get("submitted_at")),
            )

        for field in ("provider", "route", "model_id", "prediction_id", "submitted_at"):
            if not nonempty(receipt.get(field)):
                self.failed("receipt lacks %s" % field)
        submitted_at = self.require_timestamp(receipt.get("submitted_at"), "receipt submission")
        snapshot_captured_at = (
            historic_snapshot.get("captured_at")
            if isinstance(historic_snapshot, dict)
            else None
        )
        if (
            isinstance(snapshot_captured_at, datetime)
            and isinstance(submitted_at, datetime)
            and snapshot_captured_at > submitted_at
        ):
            self.failed("governance snapshot capture postdates provider submission")
        if plan is not None:
            self.verify_run_plan_freshness(plan, submitted_at, "provider submission")
        completed_at = None
        if receipt.get("completed_at") is not None:
            completed_at = self.require_timestamp(receipt.get("completed_at"), "receipt completion")
            if submitted_at is not None and completed_at is not None and completed_at < submitted_at:
                self.failed("receipt completion precedes submission")
        schema = receipt.get("schema")
        if not isinstance(schema, dict) or not nonempty(schema.get("source")):
            self.failed("receipt lacks live schema source or retrieval time")
        else:
            retrieved_at = self.require_timestamp(schema.get("retrieved_at"), "live schema retrieval")
            if retrieved_at is not None and submitted_at is not None and retrieved_at > submitted_at:
                self.failed("live schema was retrieved after submission")
            if plan is not None:
                schema_path = self.verify_file(
                    plan.get("schema_evidence_path"),
                    plan.get("schema_evidence_sha256"),
                    "receipt schema evidence",
                )
                schema_evidence = self.load_json_path(schema_path, "receipt schema evidence", False) if schema_path else None
                expected_schema_record = {
                    "source": schema_evidence.get("source_url") if schema_evidence else None,
                    "retrieved_at": schema_evidence.get("retrieved_at") if schema_evidence else None,
                    "evidence_path": plan.get("schema_evidence_path"),
                    "evidence_sha256": plan.get("schema_evidence_sha256"),
                }
                if schema != expected_schema_record:
                    self.failed("receipt schema record differs from the captured run-plan evidence")
        parameters = receipt.get("parameters")
        if not isinstance(parameters, dict) or not parameters:
            self.failed("receipt lacks full parameters")

        references = receipt.get("references")
        if not isinstance(references, list) or not references:
            self.failed("receipt lacks references")
        else:
            for index, reference in enumerate(references, start=1):
                if not isinstance(reference, dict):
                    self.failed("receipt reference %d is invalid" % index)
                    continue
                for field in ("reference_id", "path", "sha256", "controls", "must_not_influence", "rights_id"):
                    if not nonempty(reference.get(field)):
                        self.failed("receipt reference %d lacks %s" % (index, field))
                self.verify_file(reference.get("path"), reference.get("sha256"), "receipt reference %d" % index)
                self.verify_rights(
                    reference.get("rights_id"),
                    historic_rights,
                    "receipt reference %d" % index,
                    provider=str(receipt.get("provider")),
                    model=str(receipt.get("model_id")),
                    verification_time=parse_timestamp(receipt.get("submitted_at")),
                )
            keys = ("reference_id", "path", "sha256", "controls", "must_not_influence", "rights_id", "output_count")
            expected_references = [{key: item.get(key) for key in keys} for item in (receipt_compiled.get("references", []) if isinstance(receipt_compiled, dict) else []) if isinstance(item, dict)]
            observed_references = [{key: item.get(key) for key in keys} for item in references if isinstance(item, dict)]
            if observed_references != expected_references:
                self.failed("receipt reference pack differs from the selected compiled prompt")

        cost = receipt.get("cost")
        if not isinstance(cost, dict):
            self.failed("receipt lacks cost record")
            cost = {}
        estimated = cost.get("estimated")
        if not isinstance(estimated, (int, float)) or isinstance(estimated, bool) or estimated < 0:
            self.failed("receipt cost estimate must be a non-negative number")
        if not isinstance(cost.get("currency"), str) or re.fullmatch(r"[A-Z]{3}", str(cost.get("currency"))) is None:
            self.failed("receipt cost currency must be a three-letter code")
        self.require_timestamp(cost.get("priced_at"), "receipt pricing")
        if plan is not None:
            calculate_path = self.verify_file(
                plan.get("calculate_evidence_path"),
                plan.get("calculate_evidence_sha256"),
                "receipt calculate evidence",
            )
            calculate_evidence = self.load_json_path(calculate_path, "receipt calculate evidence", False) if calculate_path else None
            if (
                estimated != plan.get("estimated_cost")
                or cost.get("currency") != plan.get("currency")
                or cost.get("priced_at") != (calculate_evidence.get("calculated_at") if calculate_evidence else None)
                or cost.get("evidence_path") != plan.get("calculate_evidence_path")
                or cost.get("evidence_sha256") != plan.get("calculate_evidence_sha256")
            ):
                self.failed("receipt cost record differs from the captured calculation")
        charge_status = cost.get("charge_status")
        if charge_status not in ("observed", "pending"):
            self.failed("receipt charge_status must be observed or pending")
        elif charge_status == "observed":
            observed = cost.get("observed_charge")
            if not isinstance(observed, (int, float)) or isinstance(observed, bool) or observed < 0:
                self.failed("observed charge must be a non-negative number")
        else:
            if not nonempty(cost.get("pending_reason")):
                self.failed("pending charge status lacks a reason")
            self.missing("provider charge remains pending for attempt %d" % attempt)

        authorization = receipt.get("authorization")
        if not isinstance(authorization, dict):
            self.failed("receipt lacks explicit billable authorization evidence")
        else:
            expected_auth = {
                "project_name": receipt.get("project_name"),
                "shot_id": receipt.get("shot_id"),
                "shot_revision": receipt.get("shot_revision"),
                "attempt": receipt.get("attempt"),
                "currency": cost.get("currency"),
            }
            for field, expected in expected_auth.items():
                if authorization.get(field) != expected:
                    self.failed("billable authorization is not bound to receipt %s" % field)
            for field in ("reference", "authorized_by"):
                if not nonempty(authorization.get(field)):
                    self.failed("billable authorization lacks %s" % field)
            authorized_at = self.require_timestamp(authorization.get("authorized_at"), "billable authorization")
            if authorized_at is not None and submitted_at is not None and authorized_at > submitted_at:
                self.failed("billable authorization postdates submission")
            if plan is not None:
                self.verify_run_plan_freshness(
                    plan, authorized_at, "billable authorization"
                )
            max_cost = authorization.get("max_cost")
            if not isinstance(max_cost, (int, float)) or isinstance(max_cost, bool) or max_cost < 0 or isinstance(estimated, (int, float)) and max_cost < estimated:
                self.failed("billable authorization does not cover the estimated cost")
            authorization_path = self.verify_file(
                authorization.get("artifact_path"),
                authorization.get("artifact_sha256"),
                "billable authorization artifact",
            )
            expected_authorization_path = receipt_path.parent / "authorization.json"
            if authorization_path is not None and authorization_path != expected_authorization_path:
                self.failed("billable authorization artifact is outside the attempt directory")
            authorization_artifact = self.load_json_path(
                authorization_path,
                "billable authorization artifact",
                False,
            ) if authorization_path else None
            if authorization_artifact is not None:
                plan_relative = run_plan_path.relative_to(self.root).as_posix() if run_plan_path else None
                plan_digest = sha256_file(run_plan_path) if run_plan_path else None
                if (
                    authorization_artifact.get("schema_version") != 1
                    or authorization_artifact.get("decision") != "approved"
                    or authorization_artifact.get("plan_path") != plan_relative
                    or authorization_artifact.get("plan_sha256") != plan_digest
                    or authorization_artifact.get("run_count") != 1
                    or authorization_artifact.get("currency") != cost.get("currency")
                    or authorization_artifact.get("max_cost") != max_cost
                    or authorization_artifact.get("authorized_by") != authorization.get("authorized_by")
                    or authorization_artifact.get("authorized_at") != authorization.get("authorized_at")
                ):
                    self.failed("billable authorization artifact is not bound to the exact run-plan digest")
                if authorization.get("plan_path") != plan_relative or authorization.get("plan_sha256") != plan_digest:
                    self.failed("receipt authorization does not name the exact run-plan digest")

        intent_path = self.verify_file(
            receipt.get("submit_intent_path"),
            receipt.get("submit_intent_sha256"),
            "submit intent",
        )
        expected_intent_path = receipt_path.parent / "submit-intent.json"
        if intent_path is not None and intent_path != expected_intent_path:
            self.failed("submit intent is outside the attempt directory")
        intent = self.load_json_path(intent_path, "submit intent", False) if intent_path else None
        intent_persisted_at: Optional[datetime] = None
        if intent is not None:
            plan_relative = run_plan_path.relative_to(self.root).as_posix() if run_plan_path else None
            plan_digest = sha256_file(run_plan_path) if run_plan_path else None
            if (
                intent.get("schema_version") != 1
                or intent.get("state") != "prediction-id-persisted"
                or intent.get("plan_path") != plan_relative
                or intent.get("plan_sha256") != plan_digest
                or intent.get("prediction_id") != receipt.get("prediction_id")
            ):
                self.failed("submit intent does not prove prediction-ID persistence for the exact run plan")
            intent_started_at = self.require_timestamp(intent.get("submission_started_at"), "submit intent start")
            intent_persisted_at = self.require_timestamp(intent.get("prediction_persisted_at"), "submit intent persistence")
            if (
                intent_started_at is not None
                and submitted_at is not None
                and intent_started_at > submitted_at
            ):
                self.failed("submit intent started after receipt submission")
            if (
                submitted_at is not None
                and intent_persisted_at is not None
                and intent_persisted_at < submitted_at
            ):
                self.failed("prediction persistence predates provider submission")

        history = receipt.get("status_history")
        terminal = None
        if not isinstance(history, list) or not history:
            self.failed("receipt lacks status history")
        else:
            state_times: List[datetime] = []
            allowed_states = {"queued", "starting", "processing", "running", "completed", "succeeded", "failed", "timeout", "canceled"}
            for state in history:
                if not isinstance(state, dict) or state.get("status") not in allowed_states:
                    self.failed("receipt status history contains an invalid state")
                    continue
                parsed = self.require_timestamp(state.get("at"), "receipt status history")
                if parsed is not None:
                    state_times.append(parsed)
            if state_times != sorted(state_times):
                self.failed("receipt status history is not chronological")
            if state_times and intent_persisted_at is not None and state_times[0] < intent_persisted_at:
                self.failed("provider status was recorded before prediction-ID persistence")
            terminal = history[-1].get("status") if isinstance(history[-1], dict) else None
            if terminal not in ("completed", "succeeded", "failed", "timeout", "canceled"):
                self.missing("attempt %d is still active; resume prediction %s" % (attempt, receipt.get("prediction_id")))
            elif completed_at is None:
                self.failed("terminal receipt lacks completed_at")

        outputs = receipt.get("outputs")
        if not isinstance(outputs, list):
            self.failed("receipt outputs must be a list")
            outputs = []
        success_terminal = terminal in ("completed", "succeeded")
        failure_terminal = terminal in ("failed", "timeout", "canceled")
        if success_terminal and not outputs:
            self.failed("successful provider receipt lacks output paths and hashes")
        if failure_terminal and outputs:
            self.failed("failed provider receipt may not claim generated outputs")
        failure_record = receipt.get("failure")
        if failure_terminal:
            if not isinstance(failure_record, dict) or not nonempty(failure_record.get("code")) or not nonempty(failure_record.get("reason")):
                self.failed("failed provider receipt lacks a concrete failure code and reason")
        elif failure_record not in (None, {}):
            self.failed("non-failed provider receipt contains a failure record")
        if outputs:
            for index, output in enumerate(outputs, start=1):
                if not isinstance(output, dict):
                    self.failed("receipt output %d is invalid" % index)
                    continue
                output_path = self.verify_file(output.get("path"), output.get("sha256"), "receipt output %d" % index)
                if output_path is not None:
                    try:
                        output_path.relative_to(receipt_path.parent)
                    except ValueError:
                        self.failed("receipt output %d is outside its attempt directory" % index)
                    if output.get("size_bytes") != output_path.stat().st_size:
                        self.failed("receipt output %d size does not match" % index)
                provenance = output.get("provenance")
                provenance_fields = {
                    "source_id",
                    "provider",
                    "route",
                    "model_id",
                    "prediction_id",
                    "output_index",
                    "rights",
                }
                if not isinstance(provenance, dict) or set(provenance) != provenance_fields:
                    self.failed(
                        "receipt output %d lacks generated-asset provenance" % index
                    )
                    continue
                expected_source_id = "%s:%s:output:%02d" % (
                    receipt.get("provider"),
                    receipt.get("prediction_id"),
                    index,
                )
                if (
                    provenance.get("source_id") != expected_source_id
                    or provenance.get("provider") != receipt.get("provider")
                    or provenance.get("route") != receipt.get("route")
                    or provenance.get("model_id") != receipt.get("model_id")
                    or provenance.get("prediction_id") != receipt.get("prediction_id")
                    or provenance.get("output_index") != index
                ):
                    self.failed(
                        "receipt output %d provenance is not bound to its provider transaction"
                        % index
                    )
                planned_rights = (
                    plan.get("generated_output_rights")
                    if isinstance(plan, dict)
                    else None
                )
                if provenance.get("rights") != planned_rights:
                    self.failed(
                        "receipt output %d rights differ from the pre-submit run plan"
                        % index
                    )
                self.verify_generated_output_rights(
                    provenance.get("rights"),
                    receipt.get("provider"),
                    receipt.get("model_id"),
                    completed_at,
                    "provider completion",
                )

        verdict = receipt.get("verdict")
        if not isinstance(verdict, dict) or verdict.get("status") not in ("accepted", "rejected"):
            self.failed("receipt lacks an accepted/rejected quality verdict")
        else:
            for field in ("reason", "reviewer"):
                if not nonempty(verdict.get(field)):
                    self.failed("receipt verdict lacks %s" % field)
            self.require_timestamp(verdict.get("reviewed_at"), "receipt verdict")
            checks = verdict.get("acceptance_checks")
            required_checks = {"reference_match", "artifacts", "camera", "lip_sync", "neighboring_cut"}
            if not isinstance(checks, dict) or set(checks) != required_checks or any(not isinstance(checks.get(key), bool) for key in required_checks):
                self.failed("receipt verdict lacks exact boolean acceptance checks")
            if verdict.get("status") == "accepted":
                if not success_terminal:
                    self.failed("only a successful terminal provider task can be accepted")
                select_path = self.safe_path(verdict.get("select_path"), "accepted select")
                if select_path is not None:
                    try:
                        select_path.relative_to(self.root / "selects")
                    except ValueError:
                        self.failed("accepted take is not under selects/")
                    if not select_path.is_file():
                        self.failed("accepted select file is missing")
                    if not re.search(r"-v\d+\.[A-Za-z0-9]+$", select_path.name):
                        self.failed("accepted select path is not immutable/versioned")
                    if not valid_sha256(verdict.get("select_sha256")) or select_path.is_file() and sha256_file(select_path) != verdict.get("select_sha256"):
                        self.failed("accepted select digest is absent or mismatched")
                source_output = self.verify_file(verdict.get("source_output_path"), verdict.get("source_output_sha256"), "accepted select source output")
                output_pairs = {(item.get("path"), item.get("sha256")) for item in outputs if isinstance(item, dict)} if isinstance(outputs, list) else set()
                if (verdict.get("source_output_path"), verdict.get("source_output_sha256")) not in output_pairs:
                    self.failed("accepted select is not bound to one receipt output")
                if source_output is not None and select_path is not None and select_path.is_file() and sha256_file(source_output) != sha256_file(select_path):
                    self.failed("accepted select bytes differ from the bound source output")
                if isinstance(checks, dict) and not all(checks.get(key) is True for key in required_checks):
                    self.failed("accepted take has a failing acceptance check")
            elif failure_terminal and verdict.get("status") != "rejected":
                self.failed("failed provider tasks must have a rejected quality verdict")

    def verify_structural_successor(self, previous: Dict[str, Any], current: Dict[str, Any]) -> None:
        action = current.get("structural_action")
        shot_id = str(current.get("shot_id"))
        revision = current.get("shot_revision")
        if current.get("previous_attempt") != 14:
            self.failed("attempt 15 must name attempt 14 as its predecessor")
        if action == "change-angle":
            successor_revision = current.get("successor_revision")
            if not isinstance(revision, int) or successor_revision != revision + 1:
                self.failed("change-angle escalation requires the next shot revision")
                return
            successor_path = self.root / "prompts" / "shot-cards" / ("%s-r%02d.json" % (shot_id, successor_revision))
            successor = self.load_json_path(successor_path, "attempt-15 successor shot card", False)
            if successor is None:
                return
            self.verify_shot_card(successor, successor_path, shot_id)
            previous_prompt_path = self.safe_path(previous.get("prompt_path"), "attempt-14 compiled prompt")
            previous_prompt = self.load_json_path(previous_prompt_path, "attempt-14 compiled prompt", False) if previous_prompt_path else None
            previous_shot_path = self.safe_path(previous_prompt.get("source_shot_card_path"), "attempt-14 shot card") if previous_prompt else None
            previous_shot = self.load_json_path(previous_shot_path, "attempt-14 shot card", False) if previous_shot_path else None
            previous_angle = previous_shot.get("lanes", {}).get("camera_edit", {}).get("angle") if isinstance(previous_shot, dict) else None
            successor_angle = successor.get("lanes", {}).get("camera_edit", {}).get("angle") if isinstance(successor.get("lanes"), dict) else None
            if not nonempty(successor_angle) or successor_angle == previous_angle:
                self.failed("change-angle successor does not actually change the approved camera angle")
        elif action == "split-shot":
            successor_ids = current.get("successor_shot_ids")
            if not isinstance(successor_ids, list) or len(successor_ids) < 2 or len(successor_ids) != len(set(str(item) for item in successor_ids)):
                self.failed("split-shot escalation requires at least two unique successor shot IDs")
                return
            for successor_id in successor_ids:
                successor, successor_path = self.load_shot(str(successor_id))
                if successor is None or successor_path is None:
                    continue
                self.verify_shot_card(successor, successor_path, str(successor_id))
                if successor.get("structural_parent") != {"shot_id": shot_id, "shot_revision": revision, "action": "split-shot"}:
                    self.failed("split-shot successor %s lacks its structural-parent binding" % successor_id)
        elif action == "remove-action":
            successor_revision = current.get("successor_revision")
            if not isinstance(revision, int) or successor_revision != revision + 1:
                self.failed("remove-action escalation requires the next shot revision")
                return
            successor_path = self.root / "prompts" / "shot-cards" / ("%s-r%02d.json" % (shot_id, successor_revision))
            successor = self.load_json_path(successor_path, "attempt-15 successor shot card", False)
            if successor is None:
                return
            self.verify_shot_card(successor, successor_path, shot_id)
            if successor.get("structural_parent") != {"shot_id": shot_id, "shot_revision": revision, "action": "remove-action"} or not nonempty(successor.get("removed_action")):
                self.failed("remove-action successor lacks an exact structural-parent and removed-action record")

    def verify_attempt_chain(self, receipts: List[Tuple[Dict[str, Any], Dict[str, Any], Path]]) -> None:
        ordered = sorted(receipts, key=lambda item: item[1].get("attempt", 0))
        for index in range(1, len(ordered)):
            previous = ordered[index - 1][1]
            current = ordered[index][1]
            attempt = current.get("attempt")
            if not isinstance(attempt, int):
                continue
            previous_history = previous.get("status_history")
            previous_terminal = previous_history[-1].get("status") if isinstance(previous_history, list) and previous_history and isinstance(previous_history[-1], dict) else None
            if previous_terminal not in ("completed", "succeeded", "failed", "timeout", "canceled"):
                self.failed("attempt %s replaced a non-terminal prediction instead of resuming it" % attempt)
                continue
            previous_verdict = previous.get("verdict") if isinstance(previous.get("verdict"), dict) else {}
            if previous_verdict.get("status") == "accepted":
                self.failed("attempt %s continues after an accepted predecessor" % attempt)
            if current.get("previous_attempt") != previous.get("attempt"):
                self.failed("attempt %s does not name its actual predecessor" % attempt)
            invariant_fields = (
                "project_name",
                "scene_id",
                "shot_id",
                "shot_revision",
                "duration_mode",
                "provider",
                "route",
                "model_id",
                "references",
                "source_assets",
                "source_voices",
                "governance_snapshot_path",
                "governance_snapshot_sha256",
                "creative_profile_status",
            )
            changed_invariants = [field for field in invariant_fields if current.get(field) != previous.get(field)]
            previous_schema = previous.get("schema") if isinstance(previous.get("schema"), dict) else {}
            current_schema = current.get("schema") if isinstance(current.get("schema"), dict) else {}
            for schema_field in ("source", "retrieved_at", "evidence_sha256"):
                if previous_schema.get(schema_field) != current_schema.get(schema_field):
                    changed_invariants.append("schema-%s" % schema_field)
            previous_cost = previous.get("cost") if isinstance(previous.get("cost"), dict) else {}
            current_cost = current.get("cost") if isinstance(current.get("cost"), dict) else {}
            if previous_cost.get("estimated") != current_cost.get("estimated") or previous_cost.get("currency") != current_cost.get("currency"):
                changed_invariants.append("cost-estimate")
            if changed_invariants:
                self.failed("attempt %s changes unrelated governed fields: %s" % (attempt, ", ".join(changed_invariants)))
            if attempt == 15:
                if previous.get("attempt") != 14 or current.get("submission_reason") != "structural" or current.get("change", {}).get("kind") != "structural":
                    self.failed("attempt 15 must directly follow attempt 14 as a structural decision")
                self.verify_structural_successor(previous, current)
                continue
            reason = current.get("submission_reason")
            change = current.get("change") if isinstance(current.get("change"), dict) else {}
            same_prompt = current.get("prompt_sha256") == previous.get("prompt_sha256")
            previous_parameters = flatten_json(previous.get("parameters", {}))
            current_parameters = flatten_json(current.get("parameters", {}))
            changed_parameters = [key for key in sorted(set(previous_parameters) | set(current_parameters)) if previous_parameters.get(key) != current_parameters.get(key)]
            if reason == "provider-retry":
                if previous_terminal not in ("failed", "timeout", "canceled") or not same_prompt or changed_parameters:
                    self.failed("provider retry must follow terminal failure with the exact same prompt and parameters")
                retry = current.get("retry_authorization")
                if not isinstance(retry, dict) or retry.get("retry_of_prediction_id") != previous.get("prediction_id") or not nonempty(retry.get("reference")) or not nonempty(retry.get("authorized_by")) or parse_timestamp(retry.get("authorized_at")) is None:
                    self.failed("provider retry lacks a new explicit retry decision bound to the failed prediction")
                if change.get("kind") != "provider-retry":
                    self.failed("provider retry change record has the wrong kind")
            elif reason == "creative-iteration":
                if change.get("kind") == "provider-variable":
                    if not same_prompt or len(changed_parameters) != 1:
                        self.failed("creative attempt %s must change exactly one provider variable" % attempt)
                    elif change.get("path") != changed_parameters[0] or change.get("before") != previous_parameters.get(changed_parameters[0]) or change.get("after") != current_parameters.get(changed_parameters[0]):
                        self.failed("creative attempt %s change record does not match the actual provider-variable diff" % attempt)
                elif change.get("kind") == "prompt-line":
                    if changed_parameters:
                        self.failed("prompt-line attempt %s also changes provider parameters" % attempt)
                    previous_path = self.safe_path(previous.get("prompt_path"), "previous compiled prompt")
                    current_path = self.safe_path(current.get("prompt_path"), "current compiled prompt")
                    previous_prompt = self.load_json_path(previous_path, "previous compiled prompt", False) if previous_path else None
                    current_prompt = self.load_json_path(current_path, "current compiled prompt", False) if current_path else None
                    before_lines = str(previous_prompt.get("compiled_prompt", "")).splitlines() if previous_prompt else []
                    after_lines = str(current_prompt.get("compiled_prompt", "")).splitlines() if current_prompt else []
                    diffs = [position for position in range(max(len(before_lines), len(after_lines))) if (before_lines[position] if position < len(before_lines) else None) != (after_lines[position] if position < len(after_lines) else None)]
                    line_number = change.get("line")
                    if len(diffs) != 1 or line_number != diffs[0] + 1:
                        self.failed("creative attempt %s must change exactly the recorded prompt line" % attempt)
                    elif change.get("before") != before_lines[diffs[0]] or change.get("after") != after_lines[diffs[0]]:
                        self.failed("creative attempt %s prompt-line diff is inaccurately recorded" % attempt)
                else:
                    self.failed("creative attempt %s does not name a supported one-variable change" % attempt)
            else:
                self.failed("attempt %s has an unsupported submission reason" % attempt)

    def verify_pending_attempt_transition(
        self,
        previous: Dict[str, Any],
        plan: Dict[str, Any],
    ) -> None:
        attempt = plan.get("attempt")
        if not isinstance(attempt, int) or isinstance(attempt, bool):
            return
        previous_history = previous.get("status_history")
        previous_terminal = (
            previous_history[-1].get("status")
            if isinstance(previous_history, list)
            and previous_history
            and isinstance(previous_history[-1], dict)
            else None
        )
        if previous_terminal not in (
            "completed",
            "succeeded",
            "failed",
            "timeout",
            "canceled",
        ):
            self.failed(
                "pending attempt %s would replace a non-terminal prediction" % attempt
            )
            return
        previous_verdict = (
            previous.get("verdict")
            if isinstance(previous.get("verdict"), dict)
            else {}
        )
        if previous_verdict.get("status") == "accepted":
            self.failed("pending attempt %s continues after an accepted predecessor" % attempt)
        if plan.get("previous_attempt") != previous.get("attempt"):
            self.failed("pending attempt %s does not name its actual predecessor" % attempt)

        invariant_fields = (
            "project_name",
            "scene_id",
            "shot_id",
            "shot_revision",
            "provider",
            "route",
            "model_id",
            "references",
            "source_assets",
            "source_voices",
            "governance_snapshot_path",
            "governance_snapshot_sha256",
            "creative_profile_status",
        )
        changed_invariants = [
            field
            for field in invariant_fields
            if plan.get(field) != previous.get(field)
        ]
        if changed_invariants:
            self.failed(
                "pending attempt %s changes unrelated governed fields: %s"
                % (attempt, ", ".join(changed_invariants))
            )

        if attempt == 15:
            self.verify_structural_successor(previous, plan)
            return

        reason = plan.get("submission_reason")
        change = plan.get("change") if isinstance(plan.get("change"), dict) else {}
        same_prompt = plan.get("prompt_sha256") == previous.get("prompt_sha256")
        previous_parameters = flatten_json(previous.get("parameters", {}))
        current_parameters = flatten_json(plan.get("parameters", {}))
        changed_parameters = [
            key
            for key in sorted(set(previous_parameters) | set(current_parameters))
            if previous_parameters.get(key) != current_parameters.get(key)
        ]
        failed_terminal = previous_terminal in ("failed", "timeout", "canceled")
        if failed_terminal and reason != "provider-retry":
            self.failed(
                "pending attempt %s after terminal provider failure requires explicit retry authority"
                % attempt
            )
        if reason == "provider-retry":
            if not failed_terminal or not same_prompt or changed_parameters:
                self.failed(
                    "pending provider retry must retain the failed prompt and parameters"
                )
            retry = (
                plan.get("retry_authorization")
                if isinstance(plan.get("retry_authorization"), dict)
                else {}
            )
            if retry.get("retry_of_prediction_id") != previous.get("prediction_id"):
                self.failed(
                    "pending provider retry is not bound to the failed prediction"
                )
            if change != {
                "kind": "provider-retry",
                "path": "prediction_id",
                "before": previous.get("prediction_id"),
                "after": "new prediction pending",
            }:
                self.failed("pending provider retry has an invalid change record")
            retry_at = parse_timestamp(retry.get("authorized_at"))
            completed_at = parse_timestamp(previous.get("completed_at"))
            planned_at = parse_timestamp(plan.get("planned_at"))
            if (
                retry_at is None
                or completed_at is None
                or retry_at < completed_at
                or planned_at is not None
                and retry_at > planned_at
            ):
                self.failed(
                    "pending provider retry authority is not between failure and planning"
                )
        elif reason == "creative-iteration":
            if change.get("kind") == "provider-variable":
                if not same_prompt or len(changed_parameters) != 1:
                    self.failed(
                        "pending creative attempt %s must change exactly one provider variable"
                        % attempt
                    )
                elif (
                    change.get("path") != changed_parameters[0]
                    or change.get("before")
                    != previous_parameters.get(changed_parameters[0])
                    or change.get("after")
                    != current_parameters.get(changed_parameters[0])
                ):
                    self.failed(
                        "pending attempt %s change record does not match the provider-variable diff"
                        % attempt
                    )
            elif change.get("kind") == "prompt-line":
                if changed_parameters:
                    self.failed(
                        "pending prompt-line attempt %s also changes provider parameters"
                        % attempt
                    )
                previous_path = self.safe_path(
                    previous.get("prompt_path"), "previous compiled prompt"
                )
                current_path = self.safe_path(
                    plan.get("prompt_path"), "pending compiled prompt"
                )
                previous_prompt = (
                    self.load_json_path(
                        previous_path, "previous compiled prompt", False
                    )
                    if previous_path
                    else None
                )
                current_prompt = (
                    self.load_json_path(current_path, "pending compiled prompt", False)
                    if current_path
                    else None
                )
                before_lines = (
                    str(previous_prompt.get("compiled_prompt", "")).splitlines()
                    if previous_prompt
                    else []
                )
                after_lines = (
                    str(current_prompt.get("compiled_prompt", "")).splitlines()
                    if current_prompt
                    else []
                )
                diffs = [
                    position
                    for position in range(max(len(before_lines), len(after_lines)))
                    if (
                        before_lines[position]
                        if position < len(before_lines)
                        else None
                    )
                    != (
                        after_lines[position]
                        if position < len(after_lines)
                        else None
                    )
                ]
                line_number = change.get("line")
                if len(diffs) != 1 or line_number != diffs[0] + 1:
                    self.failed(
                        "pending creative attempt %s must change exactly the recorded prompt line"
                        % attempt
                    )
                elif (
                    change.get("before") != before_lines[diffs[0]]
                    or change.get("after") != after_lines[diffs[0]]
                ):
                    self.failed(
                        "pending creative attempt %s prompt-line diff is inaccurate"
                        % attempt
                    )
            else:
                self.failed(
                    "pending creative attempt %s lacks one supported controlled change"
                    % attempt
                )

    def legacy_calibration_exclusions(self) -> Tuple[Set[Path], Set[str]]:
        """Return exact DR-0020 quarantines; malformed records fail closed."""
        path = self.root / "docs" / "calibration" / "legacy-transaction-compatibility.json"
        if not path.is_file():
            return set(), set()
        record = self.load_json_path(path, "legacy calibration compatibility", False)
        if record is None:
            return set(), set()
        if (
            record.get("schema_version") != 1
            or record.get("classification")
            != "private-calibration-historical-nonconforming"
            or record.get("decision") != "DR-0020"
        ):
            self.failed("legacy calibration compatibility header is invalid")
            return set(), set()
        grants = record.get("grants")
        if (
            not isinstance(grants, dict)
            or not grants
            or any(value is not False for value in grants.values())
        ):
            self.failed("legacy calibration quarantine grants production authority")
            return set(), set()
        attempts: Set[Path] = set()
        receipts: Set[str] = set()
        transactions = record.get("transactions")
        if not isinstance(transactions, list) or not transactions:
            self.failed("legacy calibration compatibility has no transactions")
            return set(), set()
        for index, transaction in enumerate(transactions, start=1):
            if not isinstance(transaction, dict):
                self.failed("legacy calibration transaction %d is invalid" % index)
                continue
            receipt = self.verify_file(
                transaction.get("receipt_path"),
                transaction.get("receipt_sha256"),
                "legacy calibration receipt %d" % index,
            )
            if receipt is None:
                continue
            try:
                receipt.relative_to(self.root / "generations")
            except ValueError:
                self.failed("legacy calibration receipt is outside generations/")
                continue
            receipts.add(receipt.relative_to(self.root).as_posix())
            attempts.add(receipt.parent)
        return attempts, receipts

    def inventory_attempt_packets(
        self, excluded_attempts: Optional[Set[Path]] = None
    ) -> Dict[Tuple[str, int, int], Dict[str, Any]]:
        packets: Dict[Tuple[str, int, int], Dict[str, Any]] = {}
        exclusions = excluded_attempts or set()
        generations = self.root / "generations"
        if not generations.is_dir():
            return packets
        for candidate in sorted(generations.glob("*/r*/attempt-*")):
            secured = self.secure_path(candidate, "attempt packet", absent_ok=False)
            if secured is None or not secured.is_dir():
                continue
            if secured in exclusions:
                continue
            try:
                relative = secured.relative_to(generations)
            except ValueError:
                self.failed("attempt packet escapes generations/")
                continue
            if len(relative.parts) != 3:
                self.failed("attempt packet has an invalid directory depth")
                continue
            shot_id, revision_name, attempt_name = relative.parts
            revision_match = re.fullmatch(r"r(\d+)", revision_name)
            attempt_match = re.fullmatch(r"attempt-(\d+)", attempt_name)
            if (
                not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", shot_id)
                or revision_match is None
                or attempt_match is None
            ):
                self.failed("attempt packet has an invalid shot/revision/attempt path")
                continue
            revision = int(revision_match.group(1))
            attempt = int(attempt_match.group(1))
            if revision < 1 or revision_name != "r%02d" % revision:
                self.failed("attempt packet has a non-canonical revision directory")
            if attempt < 1 or attempt_name != "attempt-%02d" % attempt:
                self.failed("attempt packet has a non-canonical attempt directory")
            if attempt > 15:
                self.failed(
                    "attempt packet exceeds the 01-15 limit: %s"
                    % relative.as_posix()
                )
            key = (shot_id, revision, attempt)
            if key in packets:
                self.failed("duplicate attempt packet identity exists: %s" % (key,))
                continue
            plan_path = secured / "submit-plan.json"
            authorization_path = secured / "authorization.json"
            intent_path = secured / "submit-intent.json"
            receipt_path = secured / "receipt.json"
            packet = {
                "path": secured,
                "plan_path": plan_path if plan_path.is_file() else None,
                "authorization_path": (
                    authorization_path if authorization_path.is_file() else None
                ),
                "intent_path": intent_path if intent_path.is_file() else None,
                "receipt_path": receipt_path if receipt_path.is_file() else None,
                "active_prediction_id": None,
                "plan": None,
            }
            packets[key] = packet
            if all(
                packet[field] is None
                for field in (
                    "plan_path",
                    "authorization_path",
                    "intent_path",
                    "receipt_path",
                )
            ):
                self.failed("attempt packet contains no governed transaction artifact")
            if packet["authorization_path"] is not None and packet["plan_path"] is None:
                self.failed("attempt authorization exists without a run plan")
            if packet["intent_path"] is not None and packet["plan_path"] is None:
                self.failed("submit intent exists without a run plan")
            if packet["plan_path"] is not None:
                packet_plan = self.load_json_path(
                    packet["plan_path"], "attempt packet run plan", False
                )
                packet["plan"] = packet_plan
                if packet_plan is not None and (
                    packet_plan.get("schema_version") != 1
                    or packet_plan.get("shot_id") != shot_id
                    or packet_plan.get("shot_revision") != revision
                    or packet_plan.get("attempt") != attempt
                    or packet_plan.get("provider") != GOVERNED_PROVIDER
                    or packet_plan.get("route") != GOVERNED_ROUTE
                ):
                    self.failed(
                        "attempt packet run plan identity or provider route differs from its directory"
                    )
            if packet["intent_path"] is not None and packet["receipt_path"] is None:
                intent = self.load_json_path(
                    packet["intent_path"], "orphan submit intent", False
                )
                if intent is None:
                    continue
                plan_path = packet["plan_path"]
                expected_plan_path = (
                    plan_path.relative_to(self.root).as_posix()
                    if isinstance(plan_path, Path)
                    else None
                )
                if (
                    intent.get("schema_version") != 1
                    or intent.get("state") != "prediction-id-persisted"
                    or intent.get("plan_path") != expected_plan_path
                    or not isinstance(plan_path, Path)
                    or intent.get("plan_sha256") != sha256_file(plan_path)
                    or not nonempty(intent.get("prediction_id"))
                    or parse_timestamp(intent.get("submission_started_at")) is None
                    or parse_timestamp(intent.get("prediction_persisted_at")) is None
                ):
                    self.failed("orphan submit intent is malformed or not bound to its plan")
                else:
                    packet["active_prediction_id"] = str(intent["prediction_id"])
                    self.missing(
                        "active provider task has no receipt; resume prediction %s"
                        % intent.get("prediction_id")
                    )
        return packets

    def audit_generation(self, shot_id: Optional[str]) -> None:
        shot, shot_path, assets, bible, rights = self.audit_prompt(shot_id)
        if shot is None or shot_path is None:
            return
        compiled, compiled_path = self.find_compiled(shot)
        if compiled is not None and compiled_path is not None:
            self.verify_compiled(compiled, compiled_path, shot, shot_path, assets, bible, rights)

        excluded_attempts, excluded_receipts = self.legacy_calibration_exclusions()
        attempt_packets = self.inventory_attempt_packets(excluded_attempts)

        log_records = self.load_generation_log()
        logged_receipt_paths: Set[str] = set()
        prediction_owners: Dict[str, str] = {}
        for packet_key, packet in attempt_packets.items():
            prediction_id = packet.get("active_prediction_id")
            if nonempty(prediction_id):
                owner = "%s/%s/%s active intent" % packet_key
                prior = prediction_owners.get(str(prediction_id))
                if prior is not None:
                    self.failed(
                        "prediction ID %s is reused by %s and %s"
                        % (prediction_id, prior, owner)
                    )
                prediction_owners[str(prediction_id)] = owner
        globally_seen_attempts: Set[Tuple[Any, Any, Any]] = set()
        loaded_receipts: Dict[str, Tuple[Dict[str, Any], Path]] = {}
        for _, entry in log_records:
            global_key = (entry.get("shot_id"), entry.get("shot_revision"), entry.get("attempt"))
            if global_key in globally_seen_attempts:
                self.failed("generation log repeats project attempt %s/%s/%s" % global_key)
            globally_seen_attempts.add(global_key)
            receipt_path = self.verify_file(entry.get("receipt_path"), entry.get("receipt_sha256"), "generation receipt")
            if receipt_path is None:
                continue
            relative_receipt = receipt_path.relative_to(self.root).as_posix()
            if relative_receipt in logged_receipt_paths:
                self.failed("generation log lists one receipt more than once: %s" % relative_receipt)
            logged_receipt_paths.add(relative_receipt)
            receipt = self.load_json_path(receipt_path, "generation receipt", False)
            if receipt is None:
                continue
            loaded_receipts[relative_receipt] = (receipt, receipt_path)
            prediction_id = receipt.get("prediction_id")
            if nonempty(prediction_id):
                owner = "%s/%s/%s" % global_key
                prior = prediction_owners.get(str(prediction_id))
                if prior is not None:
                    self.failed("prediction ID %s is reused by %s and %s" % (prediction_id, prior, owner))
                prediction_owners[str(prediction_id)] = owner

        disk_receipts: Set[str] = set()
        for candidate in sorted((self.root / "generations").glob("*/r*/attempt-*/receipt.json")):
            secured = self.secure_path(candidate, "receipt inventory", absent_ok=False)
            if secured is not None and secured.is_file():
                relative = secured.relative_to(self.root).as_posix()
                if relative not in excluded_receipts:
                    disk_receipts.add(relative)
        if disk_receipts != logged_receipt_paths:
            for orphan in sorted(disk_receipts - logged_receipt_paths):
                self.failed("receipt exists outside the append-only generation log: %s" % orphan)
            for missing_receipt in sorted(logged_receipt_paths - disk_receipts):
                self.failed("generation log names a missing receipt: %s" % missing_receipt)

        entries = [entry for _, entry in log_records if entry.get("shot_id") == shot.get("shot_id")]
        seen: Set[Tuple[Any, Any]] = set()
        by_revision: Dict[Any, List[int]] = {}
        receipts_by_revision: Dict[Any, List[Tuple[Dict[str, Any], Dict[str, Any], Path]]] = {}
        for entry in entries:
            key = (entry.get("shot_revision"), entry.get("attempt"))
            if key in seen:
                self.failed("duplicate generation-log attempt: revision %s attempt %s" % key)
            seen.add(key)
            if isinstance(entry.get("attempt"), int):
                by_revision.setdefault(entry.get("shot_revision"), []).append(entry["attempt"])
            loaded = loaded_receipts.get(str(entry.get("receipt_path")))
            if loaded is None:
                continue
            receipt, receipt_path = loaded
            verdict = receipt.get("verdict") if isinstance(receipt.get("verdict"), dict) else {}
            if entry.get("verdict") != verdict.get("status"):
                self.failed("generation-log verdict differs from receipt verdict")
            self.verify_receipt_v2(
                entry,
                receipt,
                receipt_path,
                assets,
                shot,
                compiled if compiled is not None else {},
                compiled_path if compiled_path is not None else shot_path,
                rights,
            )
            receipts_by_revision.setdefault(entry.get("shot_revision"), []).append((entry, receipt, receipt_path))
        for revision, attempts in by_revision.items():
            ordered_attempts = sorted(attempts)
            if ordered_attempts and ordered_attempts != list(range(1, max(ordered_attempts) + 1)):
                self.failed("attempts are not contiguous for revision %s" % revision)
            self.verify_attempt_chain(receipts_by_revision.get(revision, []))

        revision = shot.get("shot_revision")
        shot_key = str(shot.get("shot_id"))
        current_receipts = sorted(
            (
                receipt
                for _, receipt, _ in receipts_by_revision.get(revision, [])
                if isinstance(receipt.get("attempt"), int)
            ),
            key=lambda receipt: int(receipt["attempt"]),
        )
        pending_packets = {
            attempt: packet
            for (packet_shot, packet_revision, attempt), packet in attempt_packets.items()
            if packet_shot == shot_key
            and packet_revision == revision
            and packet.get("receipt_path") is None
            and packet.get("intent_path") is None
            and packet.get("plan_path") is not None
        }
        active_packets = {
            attempt: packet
            for (packet_shot, packet_revision, attempt), packet in attempt_packets.items()
            if packet_shot == shot_key
            and packet_revision == revision
            and packet.get("receipt_path") is None
            and packet.get("intent_path") is not None
        }
        active_attempts = set(active_packets)
        if compiled is not None and compiled_path is not None and active_attempts:
            previous = current_receipts[-1] if current_receipts else None
            previous_verdict = (
                previous.get("verdict")
                if isinstance(previous, dict)
                and isinstance(previous.get("verdict"), dict)
                else {}
            )
            expected_attempt = (
                int(previous.get("attempt")) + 1
                if isinstance(previous, dict)
                and isinstance(previous.get("attempt"), int)
                else 1
            )
            for unexpected in sorted(
                attempt for attempt in active_attempts if attempt != expected_attempt
            ):
                self.failed(
                    "active attempt-%02d skips or duplicates the required attempt-%02d"
                    % (unexpected, expected_attempt)
                )
            if pending_packets:
                self.failed("active prediction has a concurrent pending run plan")
            if previous is not None and previous_verdict.get("status") == "accepted":
                self.failed("accepted shot revision has an unauthorized active provider task")
            elif expected_attempt > 15:
                self.failed("shot revision cannot continue beyond attempt 15")
            else:
                packet = active_packets.get(expected_attempt)
                if packet is not None and isinstance(packet.get("plan_path"), Path):
                    plan = self.verify_run_plan(
                        packet["plan_path"],
                        shot,
                        expected_attempt,
                        compiled_path,
                        compiled,
                        historical=True,
                    )
                    if plan is not None:
                        if previous is not None:
                            self.verify_pending_attempt_transition(previous, plan)
                        self.verify_active_attempt_packet(
                            packet, plan, packet["plan_path"]
                        )
        if compiled is not None and compiled_path is not None and not active_attempts:
            previous = current_receipts[-1] if current_receipts else None
            previous_verdict = (
                previous.get("verdict")
                if isinstance(previous, dict)
                and isinstance(previous.get("verdict"), dict)
                else {}
            )
            if previous is not None and previous_verdict.get("status") == "accepted":
                if pending_packets:
                    self.failed("accepted shot revision has an unauthorized later run plan")
            else:
                expected_attempt = (
                    int(previous.get("attempt")) + 1
                    if isinstance(previous, dict)
                    and isinstance(previous.get("attempt"), int)
                    else 1
                )
                unexpected_attempts = sorted(
                    attempt for attempt in pending_packets if attempt != expected_attempt
                )
                for unexpected in unexpected_attempts:
                    self.failed(
                        "pending attempt-%02d plan skips or duplicates the required attempt-%02d"
                        % (unexpected, expected_attempt)
                    )
                packet = pending_packets.get(expected_attempt)
                if expected_attempt > 15:
                    self.failed("shot revision cannot continue beyond attempt 15")
                elif packet is None:
                    if previous is None:
                        self.missing(
                            "current revision has no validated attempt-01 run plan"
                        )
                    else:
                        self.missing(
                            "rejected attempt %d has no attempt-%02d run plan"
                            % (previous.get("attempt"), expected_attempt)
                        )
                else:
                    plan = self.verify_run_plan(
                        packet["plan_path"],
                        shot,
                        expected_attempt,
                        compiled_path,
                        compiled,
                    )
                    if plan is not None:
                        if previous is not None:
                            self.verify_pending_attempt_transition(previous, plan)
                        if packet.get("authorization_path") is not None:
                            self.verify_packet_authorization(
                                plan,
                                packet["plan_path"],
                                packet.get("authorization_path"),
                            )
                        self.verify_run_plan_freshness(
                            plan, datetime.now(timezone.utc), "generation preflight"
                        )
        if not self.failures and not self.incomplete:
            self.passed("generation gate passes for %s; no provider task was created" % shot.get("shot_id"))


    def validate_delivery_manifest(self) -> None:
        manifest = self.load_json("master/delivery-manifest.json", "delivery manifest", False)
        if manifest is None:
            return
        if manifest.get("schema_version") != 1:
            self.failed("delivery manifest has unsupported schema_version")
        deliverables = manifest.get("deliverables")
        required_kinds = {"dcp", "prores-archive", "platform-encode", "subtitles"}
        if not isinstance(deliverables, list):
            self.failed("delivery manifest deliverables must be a list")
            return
        by_kind = {item.get("kind"): item for item in deliverables if isinstance(item, dict) and nonempty(item.get("kind"))}
        if len(by_kind) != len(deliverables) or set(by_kind) != required_kinds:
            self.failed("delivery manifest must disposition exactly DCP, ProRes archive, platform encode, and subtitles")
        for kind in sorted(required_kinds):
            item = by_kind.get(kind)
            if not isinstance(item, dict):
                continue
            disposition = item.get("disposition")
            if disposition == "delivered":
                path = self.verify_file(item.get("path"), item.get("sha256"), "delivery %s" % kind)
                if path is not None and item.get("size_bytes") != path.stat().st_size:
                    self.failed("delivery %s size does not match" % kind)
                specification = item.get("technical_specification")
                expected_spec_fields = {
                    "dcp": {"container", "video_codec", "resolution", "aspect_ratio", "frame_rate", "duration_seconds", "color_space", "audio_format"},
                    "prores-archive": {"container", "video_codec", "resolution", "aspect_ratio", "frame_rate", "duration_seconds", "color_space", "audio_format"},
                    "platform-encode": {"container", "video_codec", "resolution", "aspect_ratio", "frame_rate", "duration_seconds", "color_space", "audio_format"},
                    "subtitles": {"format", "language", "encoding"},
                }[kind]
                text_spec_fields = expected_spec_fields - {"duration_seconds"}
                if (
                    not isinstance(specification, dict)
                    or set(specification) != expected_spec_fields
                    or any(not nonempty(specification.get(field)) for field in text_spec_fields)
                    or (
                        "duration_seconds" in expected_spec_fields
                        and (
                            not isinstance(specification.get("duration_seconds"), (int, float))
                            or isinstance(specification.get("duration_seconds"), bool)
                            or specification.get("duration_seconds") <= 0
                        )
                    )
                ):
                    self.failed("delivery %s lacks exact technical specifications" % kind)
                qc = item.get("playback_qc")
                if not isinstance(qc, dict) or qc.get("status") != "passed" or not nonempty(qc.get("reviewer")):
                    self.failed("delivery %s lacks passed playback QC" % kind)
                else:
                    self.require_timestamp(qc.get("at"), "delivery %s playback QC" % kind)
                    self.verify_file(qc.get("evidence_path"), qc.get("evidence_sha256"), "delivery %s playback-QC evidence" % kind)
            elif disposition == "not-applicable":
                if not nonempty(item.get("reason")) or not nonempty(item.get("approved_by")):
                    self.failed("delivery %s not-applicable disposition lacks owner approval and reason" % kind)
                self.require_timestamp(item.get("approved_at"), "delivery %s not-applicable approval" % kind)
            else:
                self.failed("delivery %s is neither delivered nor owner-approved not-applicable" % kind)
        if manifest.get("checksums_verified") is not True:
            self.failed("delivery manifest checksums are not verified")

    def validate_storage_locations(self, locations: Any, label: str) -> None:
        if not isinstance(locations, list) or len(locations) < 2:
            self.failed("%s requires at least two verified storage locations" % label)
            return
        location_ids: Set[str] = set()
        evidence_paths: Set[str] = set()
        for index, item in enumerate(locations, start=1):
            if not isinstance(item, dict):
                self.failed("%s storage location %d is invalid" % (label, index))
                continue
            for field in ("location_id", "medium", "owner_approved_by"):
                if not nonempty(item.get(field)):
                    self.failed("%s storage location %d lacks %s" % (label, index, field))
            if item.get("independently_readable") is not True:
                self.failed("%s storage location %d is not independently readable" % (label, index))
            self.require_timestamp(item.get("owner_approved_at"), "%s storage location %d owner approval" % (label, index))
            self.require_timestamp(item.get("verified_at"), "%s storage location %d verification" % (label, index))
            evidence = self.verify_file(item.get("evidence_path"), item.get("evidence_sha256"), "%s storage location %d evidence" % (label, index))
            if nonempty(item.get("location_id")):
                location_ids.add(str(item["location_id"]))
            if evidence is not None:
                evidence_paths.add(evidence.relative_to(self.root).as_posix())
        if len(location_ids) < 2 or len(evidence_paths) < 2:
            self.failed("%s storage locations are not independently evidenced" % label)

    def validate_archive_manifest(self) -> None:
        manifest = self.load_json("master/archive-manifest.json", "archive manifest", False)
        if manifest is None:
            return
        if manifest.get("schema_version") != 1:
            self.failed("archive manifest has unsupported schema_version")
        artifacts = manifest.get("artifacts")
        required_groups = {
            "control-plane",
            "final-prompts",
            "generation-log",
            "registry",
            "passports",
            "references",
            "rights-evidence",
            "project-files",
            "selects",
            "masters",
        }
        if not isinstance(artifacts, list) or not artifacts:
            self.failed("archive manifest has no artifacts")
        else:
            groups: Set[str] = set()
            seen_paths: Set[str] = set()
            for index, item in enumerate(artifacts, start=1):
                if not isinstance(item, dict) or item.get("group") not in required_groups:
                    self.failed("archive artifact %d has an invalid group" % index)
                    continue
                groups.add(str(item["group"]))
                path = self.verify_file(item.get("path"), item.get("sha256"), "archive artifact %d" % index)
                if path is not None:
                    relative = path.relative_to(self.root).as_posix()
                    if relative in seen_paths:
                        self.failed("archive manifest repeats artifact path: %s" % relative)
                    seen_paths.add(relative)
                    if item.get("size_bytes") != path.stat().st_size:
                        self.failed("archive artifact %d size does not match" % index)
            if groups != required_groups:
                self.failed("archive manifest lacks required groups: %s" % ", ".join(sorted(required_groups - groups)))
            artifact_groups = {
                str(item.get("path")): str(item.get("group"))
                for item in artifacts
                if isinstance(item, dict) and nonempty(item.get("path")) and nonempty(item.get("group"))
            }
            expected: Dict[str, Set[str]] = {group: set() for group in required_groups}

            def collect_files(group: str, base: Path, pattern: str = "*") -> None:
                if not base.is_dir():
                    return
                for candidate in base.rglob(pattern):
                    secured = self.secure_path(candidate, "archive expected artifact")
                    if secured is not None and secured.is_file():
                        expected[group].add(secured.relative_to(self.root).as_posix())

            expected["control-plane"].update(
                {
                    "docs/project.json",
                    "docs/breakdown.md",
                    "docs/text-tasks.md",
                    "docs/text-tasks.json",
                    "docs/bible.md",
                    "docs/visual-bible.json",
                    "docs/stage-exits/finalized-through-delivery.json",
                    "docs/rights-ledger.json",
                    "docs/production-checklists.md",
                    "docs/README",
                }
            )
            stage_snapshot = self.load_json(
                "docs/stage-exits/finalized-through-delivery.json",
                "archive stage-exit snapshot",
                False,
            )
            live_stage_ledger = self.load_json("docs/stage-exits.json", "live stage-exit ledger", False)
            if isinstance(stage_snapshot, dict) and isinstance(live_stage_ledger, dict):
                expected_snapshot_records = [
                    item
                    for item in live_stage_ledger.get("records", [])
                    if isinstance(item, dict) and item.get("stage") != "archive"
                ]
                if (
                    stage_snapshot.get("schema_version") != 1
                    or stage_snapshot.get("required_checks") != live_stage_ledger.get("required_checks")
                    or stage_snapshot.get("records") != expected_snapshot_records
                ):
                    self.failed("archive stage-exit snapshot is not the exact finalized ledger through delivery")
            collect_files("final-prompts", self.root / "prompts" / "compiled", "*.json")
            collect_files("final-prompts", self.root / "prompts" / "shot-cards", "*.json")
            collect_files("final-prompts", self.root / "prompts" / "snapshots", "*.json")
            collect_files("final-prompts", self.root / "prompts", "*.md")
            expected["generation-log"].update({"docs/generation-log.jsonl", "docs/generation-log.md"})
            for _, entry in self.load_generation_log():
                if nonempty(entry.get("receipt_path")):
                    expected["generation-log"].add(str(entry["receipt_path"]))
                    receipt_path = self.safe_path(
                        entry.get("receipt_path"), "archive generated-output receipt"
                    )
                    receipt = (
                        self.load_json_path(
                            receipt_path, "archive generated-output receipt", False
                        )
                        if receipt_path
                        else None
                    )
                    if isinstance(receipt, dict):
                        for output in receipt.get("outputs", []):
                            provenance = (
                                output.get("provenance")
                                if isinstance(output, dict)
                                else None
                            )
                            output_rights = (
                                provenance.get("rights")
                                if isinstance(provenance, dict)
                                else None
                            )
                            if isinstance(output_rights, dict) and nonempty(
                                output_rights.get("evidence_path")
                            ):
                                expected["rights-evidence"].add(
                                    str(output_rights["evidence_path"])
                                )
            collect_files("generation-log", self.root / "generations", "*.json")
            expected["registry"].update({"docs/registry.json", "docs/registry.md"})
            for kind in ("characters", "locations", "props", "voices"):
                base = self.root / "assets" / kind
                for name in ("passport.json", "passport.md", "stress-test.json", "stress-test.md"):
                    collect_files("passports", base, name)
            collect_files("references", self.root / "assets" / "references")
            registry = self.load_json("docs/registry.json", "archive registry", False)
            if isinstance(registry, dict):
                for asset in registry.get("assets", []):
                    if not isinstance(asset, dict):
                        continue
                    passport_path = self.safe_path(asset.get("passport_path"), "archive passport")
                    passport = self.load_json_path(passport_path, "archive passport", False) if passport_path else None
                    if isinstance(passport, dict):
                        for reference in passport.get("model_inputs", []):
                            if isinstance(reference, dict) and nonempty(reference.get("path")):
                                expected["references"].add(str(reference["path"]))
                        if nonempty(passport.get("human_review_sheet")):
                            expected["references"].add(str(passport["human_review_sheet"]))
            rights = self.load_json("docs/rights-ledger.json", "archive rights ledger", False)
            if isinstance(rights, dict):
                for entry in rights.get("entries", []):
                    if isinstance(entry, dict) and nonempty(entry.get("evidence_path")):
                        expected["rights-evidence"].add(str(entry["evidence_path"]))
            visual_bible = self.load_json("docs/visual-bible.json", "archive visual bible", False)
            if isinstance(visual_bible, dict):
                for board in visual_bible.get("boards", []):
                    if not isinstance(board, dict):
                        continue
                    for reference in board.get("references", []):
                        if isinstance(reference, dict) and nonempty(reference.get("path")):
                            expected["references"].add(str(reference["path"]))
            for voice_path in sorted((self.root / "assets" / "voices").glob("**/passport.json")):
                voice = self.load_json_path(voice_path, "archive voice passport", False)
                if not isinstance(voice, dict):
                    continue
                for reference in voice.get("reference_audio", []):
                    if isinstance(reference, dict) and nonempty(reference.get("path")):
                        expected["references"].add(str(reference["path"]))
                consent = voice.get("consent")
                if isinstance(consent, dict) and nonempty(consent.get("evidence_path")):
                    expected["rights-evidence"].add(str(consent["evidence_path"]))
            for location in manifest.get("storage_locations", []):
                if isinstance(location, dict) and nonempty(location.get("evidence_path")):
                    expected["rights-evidence"].add(str(location["evidence_path"]))
            for folder in ("edit", "color", "sound"):
                collect_files("project-files", self.root / folder)
            collect_files("selects", self.root / "selects")
            if (self.root / "master").is_dir():
                for candidate in (self.root / "master").rglob("*"):
                    if candidate.is_file() and candidate.name not in ("archive-manifest.json", "archive-checksums.sha256"):
                        expected["masters"].add(candidate.relative_to(self.root).as_posix())
            for group, paths in expected.items():
                for path in paths:
                    if artifact_groups.get(path) != group:
                        self.failed("archive manifest omits or misclassifies required %s artifact: %s" % (group, path))
        if manifest.get("checksums_verified") is not True:
            self.failed("archive manifest checksums are not verified")
        checksum_path = self.verify_file(manifest.get("checksum_manifest_path"), manifest.get("checksum_manifest_sha256"), "archive checksum manifest")
        if checksum_path is not None and isinstance(artifacts, list):
            checksum_entries: Dict[str, str] = {}
            try:
                lines = checksum_path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError) as error:
                self.failed("cannot read archive checksum manifest: %s" % error)
                lines = []
            for line_number, line in enumerate(lines, start=1):
                match = re.fullmatch(r"([0-9a-f]{64})  ([^\r\n]+)", line)
                if match is None or match.group(2) in checksum_entries:
                    self.failed("archive checksum line %d is invalid or duplicated" % line_number)
                    continue
                checksum_entries[match.group(2)] = match.group(1)
            artifact_entries = {
                str(item.get("path")): str(item.get("sha256"))
                for item in artifacts
                if isinstance(item, dict) and nonempty(item.get("path")) and valid_sha256(item.get("sha256"))
            }
            if checksum_entries != artifact_entries:
                self.failed("archive checksum manifest does not exactly enumerate archive artifacts")
        self.validate_storage_locations(manifest.get("storage_locations"), "archive manifest")

    def accepted_select_owners(self) -> Dict[Tuple[str, str], List[str]]:
        accepted: Dict[Tuple[str, str], List[str]] = {}
        for _, entry in self.load_generation_log():
            if entry.get("verdict") != "accepted":
                continue
            receipt_path = self.verify_file(
                entry.get("receipt_path"),
                entry.get("receipt_sha256"),
                "accepted select receipt",
            )
            receipt = self.load_json_path(receipt_path, "accepted select receipt", False) if receipt_path else None
            verdict = receipt.get("verdict") if isinstance(receipt, dict) and isinstance(receipt.get("verdict"), dict) else {}
            if (
                verdict.get("status") == "accepted"
                and nonempty(verdict.get("select_path"))
                and valid_sha256(verdict.get("select_sha256"))
            ):
                accepted.setdefault(
                    (str(verdict["select_path"]), str(verdict["select_sha256"])),
                    [],
                ).append(str(receipt.get("shot_id")))
        return accepted

    def validate_stage_record(
        self,
        record: Dict[str, Any],
        records: List[Dict[str, Any]],
        visited: Set[Tuple[str, str]],
    ) -> None:
        stage = record.get("stage")
        scope = record.get("scope")
        key = (str(stage), str(scope))
        if key in visited:
            return
        visited.add(key)
        if record.get("schema_version") != 1 or stage not in STAGE_CHECKS or not nonempty(scope):
            self.failed("stage exit has invalid schema, stage, or scope")
            return
        if record.get("status") != "complete":
            if record.get("status") in ("draft", "pending", "in-progress"):
                self.missing("%s exit for %s is not complete" % (stage, scope))
            else:
                self.failed("%s exit for %s has an invalid status" % (stage, scope))
            return
        checklist = record.get("checklist")
        required_checks = set(STAGE_CHECKS[str(stage)])
        if not isinstance(checklist, dict) or set(checklist) != required_checks or any(checklist.get(check) is not True for check in required_checks):
            self.failed("%s exit checklist is incomplete or has ungoverned fields" % stage)
        if record.get("unresolved_issues") != []:
            self.failed("completed %s exit still has unresolved issues" % stage)
        if record.get("decision") != "approved" or not nonempty(record.get("reviewer")):
            self.failed("completed %s exit lacks written approval and reviewer" % stage)
        self.require_timestamp(record.get("completed_at"), "%s exit completion" % stage)
        for group in ("inputs", "outputs"):
            values = record.get(group)
            if not isinstance(values, list) or not values:
                self.failed("stage exit %s must be a non-empty evidence list" % group)
                continue
            seen: Set[str] = set()
            for index, item in enumerate(values, start=1):
                if not isinstance(item, dict):
                    self.failed("stage exit %s item %d is invalid" % (group, index))
                    continue
                path = self.verify_file(item.get("path"), item.get("sha256"), "stage %s %d" % (group, index))
                if path is not None:
                    relative = path.relative_to(self.root).as_posix()
                    if relative in seen:
                        self.failed("stage exit %s repeats %s" % (group, relative))
                    seen.add(relative)

        technical = record.get("technical")
        if stage == "breakdown":
            self.verify_text_tasks(require_approved=True)
            output_paths = {
                item.get("path")
                for item in record.get("outputs", [])
                if isinstance(item, dict)
            }
            if not {"docs/text-tasks.md", "docs/text-tasks.json"}.issubset(
                output_paths
            ):
                self.failed(
                    "breakdown exit does not output the approved text-task mirror"
                )
        if stage in ("generation", "edit"):
            accepted = self.accepted_select_owners()
            evidence_items = record.get("outputs", []) if stage == "generation" else record.get("inputs", [])
            audited_shots: Set[str] = set()
            for item in evidence_items:
                if not isinstance(item, dict):
                    continue
                owners = accepted.get((str(item.get("path")), str(item.get("sha256"))), [])
                if len(owners) != 1:
                    self.failed("%s evidence is not one uniquely accepted hash-bound receipt select: %s" % (stage, item.get("path")))
                    continue
                owner = owners[0]
                if owner not in audited_shots:
                    self.audit_generation(owner)
                    audited_shots.add(owner)
        if stage == "edit":
            for item in record.get("inputs", []):
                if isinstance(item, dict):
                    path = self.safe_path(item.get("path"), "edit input")
                    if path is not None:
                        try:
                            path.relative_to(self.root / "selects")
                        except ValueError:
                            self.failed("edit input is not under selects/: %s" % item.get("path"))
        elif stage == "color":
            required = ("input_color_space", "output_color_space", "viewing_transform", "legal_levels_result")
            if not isinstance(technical, dict) or any(not nonempty(technical.get(field)) for field in required):
                self.failed("color exit lacks color spaces, viewing transform, or legal-level result")
        elif stage == "sound":
            if (
                not isinstance(technical, dict)
                or not isinstance(technical.get("sample_rate_hz"), int)
                or not isinstance(technical.get("bit_depth"), int)
                or not nonempty(technical.get("channels"))
                or not isinstance(technical.get("loudness_target_lufs"), (int, float))
                or not isinstance(technical.get("measured_lufs"), (int, float))
            ):
                self.failed("sound exit lacks exact format and loudness measurements")
        elif stage == "subtitles":
            required = ("language", "format", "speaker_attribution", "safe_area_result", "accessibility_review")
            if not isinstance(technical, dict) or any(not nonempty(technical.get(field)) for field in required):
                self.failed("subtitle exit lacks language, format, attribution, safe-area, or accessibility evidence")
        elif stage == "delivery":
            self.validate_delivery_manifest()
            output_paths = {item.get("path") for item in record.get("outputs", []) if isinstance(item, dict)}
            if "master/delivery-manifest.json" not in output_paths:
                self.failed("delivery exit does not output the governed delivery manifest")
        elif stage == "archive":
            self.validate_archive_manifest()
            input_paths = {item.get("path") for item in record.get("inputs", []) if isinstance(item, dict)}
            output_paths = {item.get("path") for item in record.get("outputs", []) if isinstance(item, dict)}
            if "master/delivery-manifest.json" not in input_paths or "master/archive-manifest.json" not in output_paths:
                self.failed("archive exit is not bound to delivery and archive manifests")
            self.validate_storage_locations(record.get("storage_locations"), "archive exit")
            manifest = self.load_json("master/archive-manifest.json", "archive manifest", False)
            if isinstance(manifest, dict) and record.get("storage_locations") != manifest.get("storage_locations"):
                self.failed("archive exit storage evidence differs from the archive manifest")

        for prerequisite in STAGE_PREREQUISITES.get(str(stage), ()):
            matches = [item for item in records if isinstance(item, dict) and item.get("stage") == prerequisite and item.get("scope") == scope]
            if len(matches) != 1:
                self.failed("completed %s exit requires exactly one %s prerequisite for %s" % (stage, prerequisite, scope))
            else:
                prerequisite_record = matches[0]
                self.validate_stage_record(prerequisite_record, records, visited)
                current_inputs = {
                    (str(item.get("path")), str(item.get("sha256")))
                    for item in record.get("inputs", [])
                    if isinstance(item, dict)
                }
                prerequisite_outputs = {
                    (str(item.get("path")), str(item.get("sha256")))
                    for item in prerequisite_record.get("outputs", [])
                    if isinstance(item, dict)
                }
                if not current_inputs.intersection(prerequisite_outputs):
                    self.failed("completed %s exit does not consume any hash-bound %s output" % (stage, prerequisite))
                current_time = parse_timestamp(record.get("completed_at"))
                prerequisite_time = parse_timestamp(prerequisite_record.get("completed_at"))
                if current_time is not None and prerequisite_time is not None and current_time < prerequisite_time:
                    self.failed("completed %s exit predates its %s prerequisite" % (stage, prerequisite))

    def audit_stage_exit(self, stage: Optional[str], scope: Optional[str]) -> None:
        self.audit_scaffold()
        if stage is None or stage not in STAGE_CHECKS:
            self.failed("--stage must name a governed stage for stage-exit")
            return
        if not nonempty(scope):
            self.failed("--scope is required for stage-exit")
            return
        ledger = self.load_json("docs/stage-exits.json", "stage exits", False)
        if ledger is None:
            return
        if ledger.get("schema_version") != 1:
            self.failed("stage-exit ledger has unsupported schema_version")
        raw_records = ledger.get("records")
        if not isinstance(raw_records, list):
            self.failed("stage-exit records must be a list")
            return
        records = [item for item in raw_records if isinstance(item, dict)]
        if len(records) != len(raw_records):
            self.failed("stage-exit ledger contains a non-object record")
        matches = [record for record in records if record.get("stage") == stage and record.get("scope") == scope]
        if not matches:
            self.missing("no %s exit exists for scope %s" % (stage, scope))
            return
        if len(matches) != 1:
            self.failed("multiple %s exits exist for scope %s" % (stage, scope))
            return
        self.validate_stage_record(matches[0], records, set())
        if not self.failures and not self.incomplete:
            self.passed("%s exit passes for scope %s" % (stage, scope))

    def finish(self) -> int:
        for item in self.passes:
            print("PASS  %s" % item)
        for item in self.incomplete:
            print("INCOMPLETE  %s" % item)
        for item in self.failures:
            print("FAIL  %s" % item)
        if self.failures:
            verdict = "FAIL"
            code = FAIL
        elif self.incomplete:
            verdict = "INCOMPLETE"
            code = INCOMPLETE
        else:
            verdict = "READY"
            code = READY
        print("\nProduction gate verdict: %s" % verdict)
        return code


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", nargs="?", type=Path, default=Path.cwd(), help="project root; default is current directory")
    parser.add_argument(
        "--gate",
        choices=(
            "scaffold",
            "prompt",
            "generation",
            "stage-exit",
            "delivery-manifest",
        ),
        default="scaffold",
    )
    parser.add_argument("--shot", help="stable shot ID for prompt or generation gates")
    parser.add_argument("--stage", choices=tuple(STAGE_CHECKS), help="stage for the stage-exit gate")
    parser.add_argument("--scope", help="scene, sequence, or film scope for the stage-exit gate")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    auditor = Auditor(args.project.expanduser().resolve())
    try:
        if args.gate == "scaffold":
            auditor.audit_scaffold()
        elif args.gate == "prompt":
            auditor.audit_prompt(args.shot)
        elif args.gate == "generation":
            auditor.audit_generation(args.shot)
        elif args.gate == "delivery-manifest":
            auditor.validate_delivery_manifest()
            if not auditor.failures and not auditor.incomplete:
                auditor.passed("governed delivery manifest is complete and hash-bound")
        else:
            auditor.audit_stage_exit(args.stage, args.scope)
    except (OSError, UnicodeDecodeError, ValueError, TypeError) as error:
        auditor.failed("audit could not complete safely: %s" % error)
    return auditor.finish()


if __name__ == "__main__":
    sys.exit(main())
