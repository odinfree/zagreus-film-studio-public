#!/usr/bin/env python3
"""Safely initialize a governed Zagreus Film Studio production project."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Mapping, MutableMapping, Sequence, TextIO, Tuple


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

STYLE_CATEGORIES = (
    "light",
    "color",
    "optics",
    "camera-movement",
    "texture",
    "cutting-tempo",
    "sound",
)

FOLDER_LAWS = (
    "Only /selects/ is visible to the edit.",
    "Nobody but the prompt engineer enters /generations/.",
    "Reference files are never renamed; a new version is a new file.",
)

REQUIRED_FILE_PATHS = (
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
    "prompts/README.md",
)

# macOS exposes these root-owned compatibility aliases by default. They are
# canonicalized before the project root is used. All other supplied symlink
# components are rejected.
SYSTEM_ROOT_ALIASES = {
    "/etc": "/private/etc",
    "/tmp": "/private/tmp",
    "/var": "/private/var",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class MutationJournal:
    """Tracks only paths created by one invocation for conservative rollback."""

    def __init__(self) -> None:
        # Open handles pin created inodes until commit/rollback so a replaced
        # regular file or directory is never mistaken for our creation.
        self.files: List[Tuple[Path, TextIO]] = []
        self.directories: List[Tuple[Path, int]] = []

    def create_directory(self, path: Path) -> None:
        path.mkdir()
        created = None
        try:
            created = path.lstat()
            flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(os.fspath(path), flags)
            opened = os.fstat(descriptor)
        except OSError:
            # Remove only if the path still names the inode observed directly
            # after mkdir. A replacement is never treated as invocation-owned.
            try:
                if created is not None and os.path.samestat(path.lstat(), created):
                    path.rmdir()
            except OSError:
                pass
            raise
        if not os.path.samestat(created, opened):
            os.close(descriptor)
            raise RuntimeError("created directory was replaced before it could be pinned: %s" % path)
        self.directories.append((path, descriptor))

    def create_text(self, path: Path, content: str) -> None:
        # Exclusive creation closes the preflight-to-write overwrite window.
        stream = path.open("x", encoding="utf-8")
        self.files.append((path, stream))
        try:
            stream.write(content)
            stream.flush()
        except Exception:
            raise

    def commit(self) -> None:
        for _, stream in self.files:
            stream.close()
        for _, descriptor in self.directories:
            os.close(descriptor)

    def rollback(self) -> List[str]:
        failures: List[str] = []
        for path, stream in reversed(self.files):
            try:
                if path.exists() or path.is_symlink():
                    observed = path.lstat()
                    created = os.fstat(stream.fileno())
                    if not os.path.samestat(observed, created):
                        failures.append("refused to unlink replaced path: %s" % path)
                    elif path.is_symlink():
                        failures.append("refused to unlink replaced symlink: %s" % path)
                    else:
                        path.unlink()
            except OSError as error:
                failures.append("could not remove created file %s: %s" % (path, error))
            finally:
                try:
                    stream.close()
                except OSError as error:
                    failures.append("could not close created file %s: %s" % (path, error))
        for path, descriptor in reversed(self.directories):
            try:
                if path.exists() or path.is_symlink():
                    observed = path.lstat()
                    created = os.fstat(descriptor)
                    if not os.path.samestat(observed, created):
                        failures.append("refused to remove replaced path: %s" % path)
                    elif path.is_symlink():
                        failures.append("refused to remove replaced symlink: %s" % path)
                    else:
                        path.rmdir()
            except OSError as error:
                failures.append("could not remove created directory %s: %s" % (path, error))
            finally:
                try:
                    os.close(descriptor)
                except OSError as error:
                    failures.append("could not close created directory %s: %s" % (path, error))
        return failures


def lexical_absolute(path: Path) -> Path:
    expanded = path.expanduser()
    if not expanded.is_absolute():
        expanded = Path.cwd() / expanded
    return Path(os.path.abspath(os.fspath(expanded)))


def allowed_system_alias(path: Path) -> bool:
    expected = SYSTEM_ROOT_ALIASES.get(path.as_posix())
    if expected is None:
        return False
    try:
        return path.resolve(strict=True) == Path(expected)
    except OSError:
        return False


def reject_supplied_symlinks(path: Path) -> None:
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current = current / part
        if current.is_symlink() and not allowed_system_alias(current):
            raise RuntimeError("project target or ancestor is a symlink: %s" % current)


def reject_internal_symlinks(root: Path) -> None:
    if not root.exists():
        return
    for current, directory_names, file_names in os.walk(os.fspath(root), followlinks=False):
        base = Path(current)
        for name in list(directory_names) + list(file_names):
            candidate = base / name
            if candidate.is_symlink():
                raise RuntimeError("project contains an internal symlink: %s" % candidate)


def protected_roots() -> Sequence[Path]:
    repository = Path(__file__).resolve().parents[1]
    home = Path.home().resolve()
    result = {
        repository,
        *repository.parents,
        home,
        home / "Desktop",
        home / "Documents",
        home / "Downloads",
        Path("/Applications"),
        Path("/Library"),
        Path("/System"),
        Path("/Users"),
        Path("/Users/Shared"),
        Path("/Volumes"),
        Path("/bin"),
        Path("/dev"),
        Path("/etc"),
        Path("/opt"),
        Path("/private"),
        Path("/private/etc"),
        Path("/private/tmp"),
        Path("/private/var"),
        Path("/private/var/folders"),
        Path("/sbin"),
        Path("/tmp"),
        Path("/usr"),
        Path("/var"),
    }
    return tuple(path.resolve() for path in result)


def is_trusted_studio_checkout(root: Path) -> bool:
    repository = Path(__file__).resolve().parents[1]
    if root.resolve(strict=False) != repository:
        return False
    required_files = (
        repository / ".git" / "HEAD",
        repository / ".storm" / "active-baseline",
        repository / ".storm" / "baselines" / "BL-0001.json",
        repository / "docs" / "governance" / "article-baseline-v1.0.md",
        repository / "scripts" / "bootstrap-workstation.py",
        repository / "scripts" / "audit-governance.py",
        repository / "scripts" / "audit-production.py",
        repository / "tooling" / "skills.lock.json",
    )
    if not all(path.is_file() and not path.is_symlink() for path in required_files):
        return False
    try:
        baseline_id = (repository / ".storm" / "active-baseline").read_text(encoding="utf-8").strip()
        manifest = json.loads((repository / ".storm" / "baselines" / "BL-0001.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return False
    return baseline_id == "BL-0001" and isinstance(manifest, dict) and manifest.get("id") == "BL-0001"


def resolve_safe_root(path: Path) -> Path:
    supplied = lexical_absolute(path)
    reject_supplied_symlinks(supplied)
    root = supplied.resolve(strict=False)
    repository = Path(__file__).resolve().parents[1]
    trusted_checkout = is_trusted_studio_checkout(root)
    if (root in protected_roots() and not trusted_checkout) or repository in root.parents:
        raise RuntimeError("refusing to initialize protected root: %s" % root)
    if root.exists() and not root.is_dir():
        raise RuntimeError("project root is not a directory: %s" % root)
    if not root.exists():
        if not root.parent.exists() or not root.parent.is_dir():
            raise RuntimeError("project root parent must already be a directory: %s" % root.parent)
    reject_internal_symlinks(root)
    return root


def validate_project_name(project_name: str) -> str:
    if not isinstance(project_name, str):
        raise RuntimeError("project name must be text")
    normalized = project_name.strip()
    if not normalized:
        raise RuntimeError("project name cannot be empty")
    if len(normalized) > 200:
        raise RuntimeError("project name is longer than 200 characters")
    if any(ord(character) < 32 or ord(character) == 127 for character in normalized):
        raise RuntimeError("project name cannot contain control characters")
    return normalized


def safe_relative(root: Path, raw: object, label: str) -> Path:
    if not isinstance(raw, str) or not raw.strip():
        raise RuntimeError("existing %s has no source path" % label)
    relative = Path(raw)
    if relative.is_absolute() or ".." in relative.parts:
        raise RuntimeError("existing %s source path escapes the project: %s" % (label, raw))
    candidate = root / relative
    try:
        candidate.resolve(strict=False).relative_to(root)
    except ValueError:
        raise RuntimeError("existing %s source path escapes the project: %s" % (label, raw))
    return candidate


def require_text_content(path: Path, content: str, needles: Sequence[str]) -> None:
    missing = [needle for needle in needles if needle not in content]
    if missing:
        raise RuntimeError(
            "existing file is incompatible and was preserved: %s; missing %s"
            % (path, ", ".join(missing))
        )


def load_existing_json(path: Path) -> Mapping[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("existing JSON is incompatible and was preserved: %s; %s" % (path, error))
    if not isinstance(value, dict):
        raise RuntimeError("existing JSON is incompatible and was preserved: %s; expected an object" % path)
    return value


def initial_stage_definitions() -> Dict[str, List[str]]:
    return {
        "breakdown": ["scene_table_complete", "shot_cards_complete", "dialogue_verbatim", "text_tasks_separated"],
        "references": ["asset_boards_complete", "style_boards_complete", "captions_complete", "rights_recorded"],
        "visual-bible-lock": ["relevant_boards_approved", "ban_list_complete", "style_paragraph_approved"],
        "asset-sheets": ["passports_complete", "state_variants_separate", "reference_hashes_recorded"],
        "library": ["stress_tests_passed", "one_active_lock_per_tag", "registry_hashes_verified"],
        "generation": ["approved_cards_only", "gates_passed", "receipts_complete", "selects_decided"],
        "edit": ["selects_only", "unstable_edges_trimmed", "pacing_approved", "continuity_checked"],
        "cleanup": ["repairs_versioned", "identity_preserved", "artifacts_reviewed"],
        "color": ["neighbors_balanced", "creative_grade_approved", "color_space_recorded", "legal_levels_checked"],
        "sound": ["dialogue_cleaned", "effects_rebuilt", "rights_checked", "loudness_measured"],
        "master": ["playback_qc_passed", "technical_specs_recorded", "deliverables_dispositioned", "checksums_verified"],
        "subtitles": ["text_verbatim", "spelling_checked", "timing_checked", "accessibility_reviewed", "format_verified"],
        "delivery": ["applicable_deliverables_present", "technical_specs_recorded", "playback_qc_passed", "checksums_verified"],
        "archive": ["control_plane_complete", "masters_complete", "checksums_verified", "rights_evidence_complete", "two_storage_locations_verified"],
    }


def build_scaffold_contents(root: Path, project_name: str) -> MutableMapping[str, str]:
    breakdown = """# Breakdown

## Scenes

| Scene ID | Summary | Location | Time of day | Characters | Props | Shot-card file | Status |
|---|---|---|---|---|---|---|---|
"""
    text_tasks = """# In-frame text tasks

Signs, screens, titles, and other required in-frame text are authored in post, not generated into the production clip. Each approved machine task is mirrored here as one canonical `TextTask <canonical JSON>` line.

## Review

<!-- Example syntax only; this draft is not an approval:
Review [text-tasks]: status=approved; reviewer=<name>; at=<ISO-8601>
-->

## Tasks

"""
    bible = """# Visual Bible

## Asset boards

<!-- Example syntax only; this draft is not an approval:
Review [board:<board-id>]: status=approved; reviewer=<name>; at=<ISO-8601>
-->

## Style boards

## Locked style paragraph

<!-- Example syntax only; this draft is not an approval:
Review [style-lock]: status=approved; reviewer=<name>; at=<ISO-8601>; text_sha256=<sha256>
-->

## Ban list
"""
    registry = """# Asset Registry

| Tag | Type | Version | Seed file | Scenes | Status |
|---|---|---|---|---|---|

<!-- Example syntax only; this draft is not a lock:
Review [registry:<tag>:v<integer>]: status=locked
-->
"""
    generation_log = """# Generation Log

| Shot ID | Prompt version | What changed | Result | Shot revision | Attempt | Model ID | Route | Parameters | References | Prediction ID | Submitted at | Completed at | Estimated cost | Observed charge | Transaction receipt | Review decision | Select promotion |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

`generation-log.jsonl` is the canonical production event chain. Every line
records `sequence`, `previous_entry_sha256`, `logged_at`, event type, stable
transaction identity, artifact path/hash and `entry_sha256`. Creative review and
select promotion are separate later events; neither rewrites the fact-only
transaction receipt. Never rewrite a production line.
"""
    docs_readme = """# {name} studio map

`assets/` holds versioned passports and references. `prompts/` holds approved shot cards, immutable shot-revision governance snapshots, and compiled prompts. `generations/` holds raw attempts. `selects/` holds accepted takes. `edit/`, `color/`, `sound/`, and `master/` hold human finishing work. `docs/` holds the production control plane.

## Folder laws

1. {law1}
2. {law2}
3. {law3}

`/generations/` holds raw attempts. `/selects/` holds approved takes.
""".format(name=project_name, law1=FOLDER_LAWS[0], law2=FOLDER_LAWS[1], law3=FOLDER_LAWS[2])

    checklist_doc = """# Production stage exits

Every exit is a written human decision with exact input/output paths and SHA-256 digests. Machine checks prove recorded consistency; they do not replace creative approval.

## Eleven article stages

1. Breakdown — scene table, complete 22-field cards, verbatim dialogue, and an approved hash-bound `docs/text-tasks.md` / `docs/text-tasks.json` pair whose stable task IDs exactly match each shot card.
2. References — asset/style boards, precise captions, influence boundaries, and rights records.
3. Visual-bible lock — every relevant board approved, applicable bans translated to positive conditions, style paragraph locked.
4. Asset sheets — one versioned passport per asset/state; contact sheets are human-review evidence only.
5. Library — characters pass 10/10; locations and props pass every declared matrix row plus written approval.
6. Generation — approved cards and locked hashes only; one immutable governance snapshot per shot revision; digest-bound live catalog/schema/cost run plan with exact attempt transition and generated-output provider-license evidence; exact per-run authorization; project-unique prediction-ID intent; complete provenance/rights-bound receipts; and select decisions. An active intent is resumed, never replaced.
7. Edit — accepted selects only; trim unstable edges, approve pacing, and check neighboring continuity.
8. Cleanup — version repairs, preserve locked identity/story state, and inspect artifacts shot by shot.
9. Color — balance neighbors before the creative grade; record color space, viewing transform, and legal-level check.
10. Sound — clean dialogue, rebuild effects, verify voice/music rights, and record format plus measured loudness.
11. Master — playback/QC, technical specifications, deliverable dispositions, and verified checksums.

## Finishing extensions

- Subtitles: exact text, spelling, timing, speaker attribution, safe areas, accessibility, language, and output format.
- Delivery: DCP, ProRes archive master, platform encodes, and subtitles are each `required`, `delivered`, or owner-approved `not-applicable`. Every delivered video records exact aspect ratio and positive duration in addition to its other technical fields.
- Archive: first snapshot the finalized ledger through delivery under `docs/stage-exits/`, then include both text-task records, shot-revision governance snapshots, prompts, run plans/evidence/authorizations/intents/receipts, registry, passports, image/voice references, source and generated-output rights/consent/storage evidence, project files, selects, subtitles, and masters; verify exact checksums and two independently readable owner-approved storage locations.

## Parallel cadence

When dependencies permit: shot-list scene N+1, generate scene N, and edit scene N-1. A downstream exit never passes without its own evidence.
"""
    project = {
        "schema_version": 1,
        "project_name": project_name,
        "baseline": "BL-0001",
        "created_at": utc_now(),
        "provider_policy": "atlas-cloud",
        "primary_video_family": "seedance-latest-stable",
        "creative_profile_status": "schema-verified-creative-behavior-unmeasured",
        "duration_modes": {
            "default": "atomic",
            "atomic": {"minimum_seconds": 10, "maximum_seconds": 15, "one_primary_action": True},
            "one-shot-30": {
                "seconds": 30,
                "one_continuous_primary_action": True,
                "beats": [[0, 6, "establish"], [6, 14, "build"], [14, 24, "turn"], [24, 30, "resolve"]],
            },
        },
        "billable_runs_require_current_explicit_owner_authorization": True,
    }

    bible_bytes = (
        (root / "docs" / "bible.md").read_bytes()
        if (root / "docs" / "bible.md").is_file()
        else bible.encode("utf-8")
    )
    registry_bytes = (
        (root / "docs" / "registry.md").read_bytes()
        if (root / "docs" / "registry.md").is_file()
        else registry.encode("utf-8")
    )
    text_tasks_bytes = (
        (root / "docs" / "text-tasks.md").read_bytes()
        if (root / "docs" / "text-tasks.md").is_file()
        else text_tasks.encode("utf-8")
    )

    visual_bible = {
        "schema_version": 1,
        "source_markdown_path": "docs/bible.md",
        "source_markdown_sha256": hashlib.sha256(bible_bytes).hexdigest(),
        "required_style_categories": list(STYLE_CATEGORIES),
        "style_lock": {"status": "draft", "text": "", "sha256": None, "approved_by": None, "approved_at": None, "source_rights_ids": []},
        "boards": [],
        "ban_list": [],
    }

    registry_json = {
        "schema_version": 1,
        "source_markdown_path": "docs/registry.md",
        "source_markdown_sha256": hashlib.sha256(registry_bytes).hexdigest(),
        "assets": [],
    }

    delivery_manifest = {
        "schema_version": 1,
        "deliverables": [
            {
                "kind": kind,
                "disposition": "pending",
                "path": None,
                "sha256": None,
                "size_bytes": None,
                "technical_specification": None,
                "playback_qc": {
                    "status": "pending",
                    "reviewer": None,
                    "at": None,
                    "evidence_path": None,
                    "evidence_sha256": None,
                },
                "reason": None,
                "approved_by": None,
                "approved_at": None,
            }
            for kind in ("dcp", "prores-archive", "platform-encode", "subtitles")
        ],
        "checksums_verified": False,
    }
    archive_manifest = {
        "schema_version": 1,
        "required_artifact_groups": [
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
        ],
        "artifacts": [],
        "checksums_verified": False,
        "checksum_manifest_path": None,
        "checksum_manifest_sha256": None,
        "storage_locations": [],
    }
    prompt_readme = """# Prompt artifacts

Human-approved shot cards are mirrored under `shot-cards/`. Before compilation, capture one immutable `snapshots/<shot-id>-r<revision>.json` containing the revision-bound visual bible, rights ledger, selected asset registry/passport/stress state, and selected voice-passport state. The authoritative fifteen-block prompt and its lossless provider mapping are versioned under `compiled/`.

The compiled prompt, every run plan, and every receipt carry the identical `governance_snapshot_path` and `governance_snapshot_sha256`. Never overwrite a snapshot after any compiled prompt, plan, or receipt binds it; a changed governance state requires a new shot revision and snapshot.

Every canonical block uses the deterministic rendering `Canonical <name>: <source values>\\nCONTRACT <canonical JSON>`. A governed provider prompt cannot contain silent additions, reordering, or paraphrase.

Before any billable attempt, place `catalog-evidence.json`, `schema-evidence.json`, `calculate-evidence.json`, and digest-bound `submit-plan.json` in `generations/<shot>/r<revision>/attempt-<attempt>/`. Catalog evidence binds the governed resolver path/digest, raw catalog IDs, resolver-qualified complete canonical families and capability verdicts, and the selected version/triplet. Schema evidence records exact parameter types and constraints. `submit-plan.json` repeats the compiled prompt's snapshot path/hash, selects the governed Atlas model for its generation mode, binds the predecessor/reason/exact change and any retry or structural successor, and captures generated-output provider-license evidence under `docs/rights/`. The plan and every evidence record must still be no more than 24 hours old at preflight, authorization, and submission. `authorization.json`, `submit-intent.json`, and `receipt.json` bind that exact plan digest. An active intent is a resume state. The receipt repeats the same snapshot and transition fields, and every successful output binds provider/route/model/prediction/index provenance plus the plan's exact output-rights record.

The source Markdown carries the human decision. Use this exact normalized syntax only after review; this example is not an approval:

<!-- Review [shot-card:<shot-id>]: status=approved; reviewer=<name>; at=<ISO-8601> -->

Asset passport and stress-test source Markdown use these normalized examples; neither line below records a real lock:

<!-- Review [passport:<tag>:v<integer>]: status=locked; reviewer=<name>; at=<ISO-8601>; descriptor_sha256=<sha256> -->
<!-- Review [stress-test:<tag>:v<integer>]: status=passed; reviewer=<name>; at=<ISO-8601>; result=10/10 -->
<!-- ApprovalScope [stress-test:<tag>:v<integer>]: sha256=<sha256> -->
<!-- Review [voice-passport:<tag>:v<integer>]: status=locked; authorization=authorized; reviewer=<name>; at=<ISO-8601> -->

Compute the stress approval scope from canonical JSON after excluding only
`source_markdown_path`, `source_markdown_sha256`, `approved_by`, `approved_at`,
and `approval_scope_sha256`. Store the digest in `approval_scope_sha256` and in
the exact `ApprovalScope` line. Any in-scope change requires fresh review.

For location or prop matrices, replace `result=10/10` with `result=all-required-rows-pass`.
"""

    values: MutableMapping[str, object] = {
        "docs/breakdown.md": breakdown,
        "docs/text-tasks.md": text_tasks,
        "docs/text-tasks.json": {
            "schema_version": 1,
            "source_markdown_path": "docs/text-tasks.md",
            "source_markdown_sha256": hashlib.sha256(text_tasks_bytes).hexdigest(),
            "status": "draft",
            "approved_by": None,
            "approved_at": None,
            "tasks": [],
        },
        "docs/bible.md": bible,
        "docs/registry.md": registry,
        "docs/generation-log.md": generation_log,
        "docs/README": docs_readme,
        "docs/production-checklists.md": checklist_doc,
        "docs/project.json": project,
        "docs/visual-bible.json": visual_bible,
        "docs/registry.json": registry_json,
        "docs/rights-ledger.json": {"schema_version": 1, "entries": []},
        "docs/stage-exits.json": {"schema_version": 1, "required_checks": initial_stage_definitions(), "records": []},
        "master/delivery-manifest.json": delivery_manifest,
        "master/archive-manifest.json": archive_manifest,
        "docs/generation-log.jsonl": "",
        "prompts/README.md": prompt_readme,
    }
    contents: MutableMapping[str, str] = {}
    for relative, value in values.items():
        if isinstance(value, str):
            contents[relative] = value
        else:
            contents[relative] = json.dumps(value, indent=2, sort_keys=True) + "\n"
    if set(contents) != set(REQUIRED_FILE_PATHS):
        raise RuntimeError("initializer file manifest does not match the governed scaffold")
    return contents


def intended_directory_paths(root: Path) -> List[Path]:
    paths = {root}
    for relative in REQUIRED_DIRECTORIES:
        candidate = root / relative
        while candidate != root:
            paths.add(candidate)
            candidate = candidate.parent
    for relative in REQUIRED_FILE_PATHS:
        candidate = (root / relative).parent
        while candidate != root:
            paths.add(candidate)
            candidate = candidate.parent
    return sorted(paths, key=lambda value: (len(value.parts), value.as_posix()))


def preflight_path_collisions(root: Path) -> None:
    for path in intended_directory_paths(root):
        if path.is_symlink():
            raise RuntimeError("required directory path is a symlink: %s" % path)
        if path.exists() and not path.is_dir():
            raise RuntimeError("required directory path is not a directory: %s" % path)
    for relative in REQUIRED_FILE_PATHS:
        path = root / relative
        if path.is_symlink():
            raise RuntimeError("required file path is a symlink: %s" % path)
        if path.exists() and not path.is_file():
            raise RuntimeError("required file path is not a file: %s" % path)


def reject_partial_control_plane(root: Path) -> None:
    project_identity = root / "docs" / "project.json"
    if project_identity.is_file():
        return
    collisions = [relative for relative in REQUIRED_FILE_PATHS if (root / relative).exists()]
    if collisions:
        raise RuntimeError(
            "existing controlled file is an incompatible partial scaffold without project identity: %s"
            % ", ".join(collisions)
        )
    if root.is_dir() and any(root.iterdir()) and not is_trusted_studio_checkout(root):
        raise RuntimeError(
            "refusing to modify a non-empty uninitialized root without docs/project.json: %s" % root
        )


def future_bytes(root: Path, contents: Mapping[str, str], path: Path, label: str) -> bytes:
    if path.is_file():
        return path.read_bytes()
    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        raise RuntimeError("existing %s source path escapes the project" % label)
    if relative not in contents:
        raise RuntimeError("existing %s source file is absent: %s" % (label, relative))
    return contents[relative].encode("utf-8")


def validate_source_mirror(
    root: Path,
    contents: Mapping[str, str],
    value: Mapping[str, object],
    label: str,
) -> None:
    source = safe_relative(root, value.get("source_markdown_path"), label)
    expected = value.get("source_markdown_sha256")
    if not isinstance(expected, str) or len(expected) != 64:
        raise RuntimeError("existing %s has no valid source Markdown SHA-256" % label)
    try:
        int(expected, 16)
    except ValueError:
        raise RuntimeError("existing %s has no valid source Markdown SHA-256" % label)
    observed = hashlib.sha256(future_bytes(root, contents, source, label)).hexdigest()
    if observed != expected:
        raise RuntimeError("existing %s source Markdown hash mismatch" % label)


def preflight_existing_contents(root: Path, project_name: str, contents: Mapping[str, str]) -> None:
    text_requirements = {
        "docs/breakdown.md": ("## Scenes", "Shot-card file", "Status"),
        "docs/text-tasks.md": ("## Review", "## Tasks"),
        "docs/bible.md": ("## Asset boards", "## Style boards", "## Ban list"),
        "docs/registry.md": ("Tag", "Type", "Version", "Seed file", "Scenes", "Status"),
        "docs/generation-log.md": ("Shot ID", "Prompt version", "What changed", "Result", "Attempt", "Transaction receipt", "Review decision", "Select promotion"),
        "docs/README": FOLDER_LAWS,
    }
    for relative, needles in text_requirements.items():
        path = root / relative
        if path.is_file():
            try:
                content = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as error:
                raise RuntimeError("existing file is incompatible and was preserved: %s; %s" % (path, error))
            require_text_content(path, content, needles)

    existing_json: Dict[str, Mapping[str, object]] = {}
    for relative in REQUIRED_FILE_PATHS:
        if not relative.endswith(".json"):
            continue
        path = root / relative
        if not path.is_file():
            continue
        value = load_existing_json(path)
        existing_json[relative] = value
        if value.get("schema_version") != 1:
            raise RuntimeError("existing JSON has unsupported schema_version: %s" % path)

    project = existing_json.get("docs/project.json")
    if project is not None:
        if project.get("project_name") != project_name:
            raise RuntimeError(
                "existing project name %r does not match requested project name %r"
                % (project.get("project_name"), project_name)
            )
        modes = project.get("duration_modes")
        if not isinstance(modes, dict) or modes.get("default") != "atomic" or "one-shot-30" not in modes:
            raise RuntimeError("existing project configuration lacks governed duration modes")
        if project.get("billable_runs_require_current_explicit_owner_authorization") is not True:
            raise RuntimeError("existing project configuration weakens billable-run authorization")

    visual_bible = existing_json.get("docs/visual-bible.json")
    if visual_bible is not None:
        categories = visual_bible.get("required_style_categories")
        if categories is not None and categories != list(STYLE_CATEGORIES):
            raise RuntimeError("existing visual bible has incompatible required style categories")
        if not isinstance(visual_bible.get("style_lock"), dict):
            raise RuntimeError("existing visual bible style_lock must be an object")
        if not isinstance(visual_bible.get("boards"), list) or not isinstance(visual_bible.get("ban_list"), list):
            raise RuntimeError("existing visual bible boards and ban_list must be lists")

    registry = existing_json.get("docs/registry.json")
    if registry is not None and not isinstance(registry.get("assets"), list):
        raise RuntimeError("existing asset registry assets must be a list")

    rights = existing_json.get("docs/rights-ledger.json")
    if rights is not None and not isinstance(rights.get("entries"), list):
        raise RuntimeError("existing rights ledger entries must be a list")

    text_tasks = existing_json.get("docs/text-tasks.json")
    if text_tasks is not None:
        if text_tasks.get("status") not in {"draft", "approved"}:
            raise RuntimeError("existing text-task mirror has an invalid status")
        if not isinstance(text_tasks.get("tasks"), list):
            raise RuntimeError("existing text-task mirror tasks must be a list")

    stage_exits = existing_json.get("docs/stage-exits.json")
    if stage_exits is not None:
        if stage_exits.get("required_checks") != initial_stage_definitions():
            raise RuntimeError("existing stage-exit required_checks do not match the governed scaffold")
        if not isinstance(stage_exits.get("records"), list):
            raise RuntimeError("existing stage-exit records must be a list")

    delivery = existing_json.get("master/delivery-manifest.json")
    if delivery is not None:
        deliverables = delivery.get("deliverables")
        if not isinstance(deliverables, list):
            raise RuntimeError("existing delivery manifest deliverables must be a list")
        expected_kinds = {"dcp", "prores-archive", "platform-encode", "subtitles"}
        by_kind = {
            item.get("kind"): item
            for item in deliverables
            if isinstance(item, dict) and isinstance(item.get("kind"), str)
        }
        if len(by_kind) != len(deliverables) or set(by_kind) != expected_kinds:
            raise RuntimeError("existing delivery manifest must contain exactly the four governed deliverables")
        for item in deliverables:
            if item.get("disposition") not in {"pending", "delivered", "not-applicable"}:
                raise RuntimeError("existing delivery manifest contains an invalid disposition")
        if not isinstance(delivery.get("checksums_verified"), bool):
            raise RuntimeError("existing delivery manifest checksums_verified must be boolean")

    archive = existing_json.get("master/archive-manifest.json")
    if archive is not None:
        required_groups = [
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
        ]
        if archive.get("required_artifact_groups") != required_groups:
            raise RuntimeError("existing archive manifest required_artifact_groups are incompatible")
        if not isinstance(archive.get("artifacts"), list):
            raise RuntimeError("existing archive manifest artifacts must be a list")
        if not isinstance(archive.get("checksums_verified"), bool):
            raise RuntimeError("existing archive manifest checksums_verified must be boolean")
        if not isinstance(archive.get("storage_locations"), list):
            raise RuntimeError("existing archive manifest storage_locations must be a list")

    for relative, label in (
        ("docs/visual-bible.json", "visual bible"),
        ("docs/registry.json", "asset registry"),
        ("docs/text-tasks.json", "text-task mirror"),
    ):
        value = existing_json.get(relative)
        if value is not None:
            validate_source_mirror(root, contents, value, label)


def apply_scaffold(root: Path, contents: Mapping[str, str], journal: MutationJournal) -> Tuple[List[str], List[str]]:
    created: List[str] = []
    preserved: List[str] = []
    for path in intended_directory_paths(root):
        if path.is_dir():
            if path != root or root.exists():
                preserved.append(path.as_posix())
            continue
        journal.create_directory(path)
        created.append(path.as_posix())
    for relative, content in contents.items():
        path = root / relative
        if path.is_file():
            preserved.append(path.as_posix())
            continue
        journal.create_text(path, content)
        created.append(path.as_posix())
    return created, preserved


def run_scaffold_audit(root: Path) -> str:
    auditor = Path(__file__).resolve().with_name("audit-production.py")
    result = subprocess.run(
        [sys.executable, os.fspath(auditor), os.fspath(root), "--gate", "scaffold"],
        text=True,
        capture_output=True,
        check=False,
    )
    output = result.stdout + result.stderr
    if result.returncode != 0:
        raise RuntimeError("post-initialization scaffold audit did not pass:\n%s" % output.rstrip())
    return output


def initialize(root: Path, project_name: str) -> Tuple[List[str], List[str], str]:
    project_name = validate_project_name(project_name)
    root = resolve_safe_root(root)
    preflight_path_collisions(root)
    reject_partial_control_plane(root)
    contents = build_scaffold_contents(root, project_name)
    preflight_existing_contents(root, project_name, contents)
    journal = MutationJournal()
    try:
        created, preserved = apply_scaffold(root, contents, journal)
        audit_output = run_scaffold_audit(root)
    except Exception as error:
        rollback_failures = journal.rollback()
        if rollback_failures:
            raise RuntimeError("%s; rollback warnings: %s" % (error, "; ".join(rollback_failures)))
        raise
    journal.commit()
    return created, preserved, audit_output


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", nargs="?", type=Path, default=Path.cwd(), help="project root; default is the current directory")
    parser.add_argument("--name", required=True, help="human-readable film project name")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        name = validate_project_name(args.name)
        root = resolve_safe_root(args.project)
        created, preserved, audit_output = initialize(root, name)
        print("PASS  project root: %s" % root)
        print("PASS  created %d paths; preserved %d existing paths" % (len(created), len(preserved)))
        for law in FOLDER_LAWS:
            print("PASS  folder law: %s" % law)
        print(audit_output.rstrip())
        print("\nProduction scaffold verdict: READY")
        return 0
    except Exception as error:
        print("FAIL  %s" % error, file=sys.stderr)
        print("\nProduction scaffold verdict: FAIL", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
