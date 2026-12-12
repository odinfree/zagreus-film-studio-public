#!/usr/bin/env python3
"""Read-only integrity checks for the active Zagreus Film Studio governance baseline."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Optional


ROOT = Path(__file__).resolve().parents[1]
SKILL_LOCK = ROOT / "tooling" / "skills.lock.json"
VENDORED_SKILLS = ROOT / "tooling" / "skills"
ALLOWED_DECISION_STATES = {
    "proposed",
    "approved",
    "implemented",
    "verified",
    "rejected",
    "superseded",
    "rolled-back",
}
ACTIVE_POLICY_STATES = {"verified"}
STAGING_IMPLEMENTATION_STATES = {"approved", "implemented", "verified"}


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def tree_digest(root: Path) -> tuple[str, int]:
    hasher = hashlib.sha256()
    files = sorted(path for path in root.rglob("*") if path.is_file())
    for path in files:
        hasher.update(path.relative_to(root).as_posix().encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(path.read_bytes())
        hasher.update(b"\0")
    return hasher.hexdigest(), len(files)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--staging",
        action="store_true",
        help=(
            "validate work covered by approved or implemented decisions without "
            "claiming that it is active policy"
        ),
    )
    return parser.parse_args()


def main(*, staging: bool = False) -> int:
    checks: list[str] = []
    failures: list[str] = []
    staged_references: list[str] = []

    active_path = ROOT / ".storm" / "active-baseline"
    if not active_path.is_file():
        failures.append("missing .storm/active-baseline")
        return finish(checks, failures, staging, staged_references)

    baseline_id = active_path.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"BL-[0-9]{4}", baseline_id):
        failures.append(f"invalid active baseline ID: {baseline_id!r}")
        return finish(checks, failures, staging, staged_references)
    checks.append(f"active baseline ID: {baseline_id}")
    if active_path.stat().st_mode & 0o222:
        failures.append("active baseline pointer is writable")
    else:
        checks.append("active baseline pointer is read-only")

    manifest_path = ROOT / ".storm" / "baselines" / f"{baseline_id}.json"
    if not manifest_path.is_file():
        failures.append(f"missing manifest: {manifest_path.relative_to(ROOT)}")
        return finish(checks, failures, staging, staged_references)

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        failures.append(f"invalid manifest: {error}")
        return finish(checks, failures, staging, staged_references)

    if manifest_path.stat().st_mode & 0o222:
        failures.append("active baseline manifest is writable")
    else:
        checks.append("active baseline manifest is read-only")

    if manifest.get("id") != baseline_id:
        failures.append("manifest ID does not match .storm/active-baseline")
    else:
        checks.append("manifest ID matches")

    relative_baseline = Path(str(manifest.get("baseline_document", "")))
    baseline_path = (ROOT / relative_baseline).resolve()
    try:
        baseline_path.relative_to(ROOT.resolve())
    except ValueError:
        failures.append("baseline document escapes the project root")
    else:
        if not baseline_path.is_file():
            failures.append(f"missing baseline document: {relative_baseline}")
        else:
            observed = digest(baseline_path)
            expected = manifest.get("baseline_document_sha256")
            if observed != expected:
                failures.append(
                    f"baseline document hash mismatch: expected {expected}, observed {observed}"
                )
            else:
                checks.append(f"baseline document hash matches: {observed}")
            if baseline_path.stat().st_mode & 0o222:
                failures.append("baseline document is writable")
            else:
                checks.append("baseline document is read-only")

    skill_files = manifest.get("skill_files")
    skills_override = os.environ.get("ZAGREUS_SKILLS_DIR")
    if not isinstance(skill_files, dict) or not skill_files:
        failures.append("manifest has no skill_files map")
    else:
        for name, entry in sorted(skill_files.items()):
            if not isinstance(entry, dict):
                failures.append(f"invalid skill entry: {name}")
                continue
            path = (
                Path(skills_override).expanduser() / name / "SKILL.md"
                if skills_override
                else Path(str(entry.get("path", ""))).expanduser()
            )
            expected = entry.get("sha256")
            if not path.is_file():
                failures.append(f"missing skill file for {name}: {path}")
                continue
            observed = digest(path)
            if observed != expected:
                failures.append(
                    f"skill hash mismatch for {name}: expected {expected}, observed {observed}"
                )
            else:
                checks.append(f"skill hash matches: {name}")

    claude_path = ROOT / "CLAUDE.md"
    agents_path = ROOT / "AGENTS.md"
    if not claude_path.is_file() or not agents_path.is_file():
        failures.append("CLAUDE.md or AGENTS.md is missing")
    elif claude_path.read_bytes() != agents_path.read_bytes():
        failures.append("CLAUDE.md and AGENTS.md differ")
    else:
        checks.append("CLAUDE.md and AGENTS.md are identical")

    decisions_dir = ROOT / "docs" / "governance" / "decisions"
    decision_paths = sorted(decisions_dir.glob("DR-[0-9][0-9][0-9][0-9]-*.md"))
    if not decision_paths:
        failures.append("no decision records found")
    decision_states: dict[str, str] = {}
    for path in decision_paths:
        content = path.read_text(encoding="utf-8")
        match = re.search(r"^Status:\s*([a-z-]+)\s*$", content, re.MULTILINE)
        if not match:
            failures.append(f"missing Status field: {path.relative_to(ROOT)}")
            continue
        status = match.group(1)
        decision_id = path.name.split("-", 2)
        if len(decision_id) >= 2:
            decision_states["-".join(decision_id[:2])] = status
        if status not in ALLOWED_DECISION_STATES:
            failures.append(f"invalid decision state {status!r}: {path.relative_to(ROOT)}")
            continue
        required_sections = (
            "## Exact decision",
            "## Acceptance checks",
            "## Implementation evidence",
            "## Verification evidence",
            "## Supersedes",
        )
        missing = [heading for heading in required_sections if heading not in content]
        if missing:
            failures.append(
                f"decision {path.name} lacks required sections: {', '.join(missing)}"
            )
        else:
            checks.append(f"decision record valid: {path.name} ({status})")
        if status in {"verified", "rejected", "superseded", "rolled-back"}:
            if path.stat().st_mode & 0o222:
                failures.append(f"historical decision is writable: {path.relative_to(ROOT)}")
            else:
                checks.append(f"historical decision is read-only: {path.name}")

    try:
        skill_lock = json.loads(SKILL_LOCK.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        failures.append(f"invalid tooling/skills.lock.json: {error}")
        skill_lock = None
    if isinstance(skill_lock, dict):
        entries = skill_lock.get("skills")
        if skill_lock.get("schema_version") != 1 or not isinstance(entries, dict):
            failures.append("unsupported or incomplete tooling/skills.lock.json")
        else:
            for name, entry in sorted(entries.items()):
                if not isinstance(entry, dict):
                    failures.append(f"invalid skill lock entry: {name}")
                    continue
                skill_root = VENDORED_SKILLS / name
                skill_md = skill_root / "SKILL.md"
                if not skill_md.is_file():
                    failures.append(f"vendored skill is missing: {name}")
                    continue
                observed_tree, observed_count = tree_digest(skill_root)
                if (
                    observed_tree != entry.get("tree_sha256")
                    or observed_count != entry.get("file_count")
                ):
                    failures.append(
                        f"vendored skill tree mismatch: {name}; expected "
                        f"{entry.get('tree_sha256')} ({entry.get('file_count')} files), "
                        f"observed {observed_tree} ({observed_count} files)"
                    )
                elif digest(skill_md) != entry.get("skill_md_sha256"):
                    failures.append(f"vendored SKILL.md hash mismatch: {name}")
                else:
                    checks.append(f"current packaged skill tree matches lock: {name}")

                modifications = entry.get("modifications")
                if not isinstance(modifications, str) or not modifications.strip():
                    failures.append(f"skill lock lacks modification provenance: {name}")
                    continue
                if modifications != "none":
                    references = sorted(set(re.findall(r"DR-[0-9]{4}", modifications)))
                    if not references:
                        failures.append(
                            f"modified skill lacks a decision reference: {name}"
                        )
                    for decision_id in references:
                        state = decision_states.get(decision_id)
                        allowed_states = (
                            STAGING_IMPLEMENTATION_STATES
                            if staging
                            else ACTIVE_POLICY_STATES
                        )
                        if state not in allowed_states:
                            requirement = (
                                "approved, implemented, or verified"
                                if staging
                                else "verified"
                            )
                            failures.append(
                                f"modified skill {name} cites decision {decision_id} "
                                f"({state or 'missing'}); {requirement} status is required "
                                f"for {'staging' if staging else 'active policy'}"
                            )
                        elif staging and state != "verified":
                            staged_references.append(
                                f"modified skill {name} cites {decision_id} ({state})"
                            )

            baseline_skills = manifest.get("skill_files")
            if isinstance(baseline_skills, dict):
                for name, baseline_entry in sorted(baseline_skills.items()):
                    current_entry = entries.get(name)
                    if not isinstance(current_entry, dict):
                        failures.append(f"baseline skill is absent from current lock: {name}")
                        continue
                    if (
                        not isinstance(baseline_entry, dict)
                        or current_entry.get("skill_md_sha256")
                        != baseline_entry.get("sha256")
                        or current_entry.get("modifications") != "none"
                    ):
                        failures.append(
                            f"baseline skill provenance changed instead of using an overlay: {name}"
                        )
                if not any(
                    failure.startswith("baseline skill provenance changed")
                    or failure.startswith("baseline skill is absent")
                    for failure in failures
                ):
                    checks.append("seven BL-0001 skill snapshots remain unmodified")

    secret_patterns = (
        re.compile(r"(?<![A-Za-z0-9_])sk-[A-Za-z0-9_-]{12,}"),
        re.compile(r"(?<![A-Za-z0-9_])apikey-[A-Za-z0-9_-]{12,}"),
    )
    governance_files = sorted((ROOT / "docs" / "governance").rglob("*.md"))
    for path in governance_files:
        content = path.read_text(encoding="utf-8")
        if any(pattern.search(content) for pattern in secret_patterns):
            failures.append(f"possible secret in governance file: {path.relative_to(ROOT)}")
    if not any("possible secret" in failure for failure in failures):
        checks.append("governance secret scan clean")

    return finish(checks, failures, staging, staged_references)


def finish(
    checks: list[str],
    failures: list[str],
    staging: bool = False,
    staged_references: Optional[list[str]] = None,
) -> int:
    for check in checks:
        print(f"PASS  {check}")
    for reference in staged_references or []:
        print(f"STAGE {reference}; not active policy")
    for failure in failures:
        print(f"FAIL  {failure}")
    if staging:
        verdict = "FAIL" if failures else "PASS — NOT ACTIVE POLICY"
        print(f"\nStaging integrity verdict: {verdict}")
    else:
        print(f"\nIntegrity verdict: {'FAIL' if failures else 'PASS'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(staging=parse_args().staging))
