#!/usr/bin/env python3
"""Restore and verify a Zagreus Film Studio workstation without exposing secrets."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VENDORED_SKILLS = ROOT / "tooling" / "skills"
SKILL_LOCK = ROOT / "tooling" / "skills.lock.json"
TERMINAL_DECISION_STATES = {"verified", "rejected", "superseded", "rolled-back"}


def tree_digest(root: Path) -> tuple[str, int]:
    hasher = hashlib.sha256()
    files = sorted(path for path in root.rglob("*") if path.is_file())
    for path in files:
        relative = path.relative_to(root).as_posix().encode("utf-8")
        hasher.update(relative)
        hasher.update(b"\0")
        hasher.update(path.read_bytes())
        hasher.update(b"\0")
    return hasher.hexdigest(), len(files)


def load_lock() -> dict[str, object]:
    try:
        data = json.loads(SKILL_LOCK.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"cannot read skill lock: {error}") from error
    if data.get("schema_version") != 1 or not isinstance(data.get("skills"), dict):
        raise RuntimeError("unsupported or incomplete tooling/skills.lock.json")
    return data


def restore_immutable_permissions() -> list[str]:
    targets = [
        ROOT / ".storm" / "active-baseline",
        *(ROOT / ".storm" / "baselines").glob("BL-*.json"),
        ROOT / "docs" / "governance" / "article-baseline-v1.0.md",
    ]
    decisions = ROOT / "docs" / "governance" / "decisions"
    for path in decisions.glob("DR-*.md"):
        file_content = path.read_text(encoding="utf-8")
        match = re.search(r"^Status:\s*([a-z-]+)\s*$", file_content, re.MULTILINE)
        if match and match.group(1) in TERMINAL_DECISION_STATES:
            targets.append(path)

    changed: list[str] = []
    for path in targets:
        if not path.is_file():
            raise RuntimeError(f"immutable governance file is missing: {path.relative_to(ROOT)}")
        mode = stat.S_IMODE(path.stat().st_mode)
        desired = mode & ~0o222
        if mode != desired:
            path.chmod(desired)
            changed.append(path.relative_to(ROOT).as_posix())
    return changed


def verify_vendored(lock: dict[str, object]) -> list[str]:
    verified: list[str] = []
    skills = lock["skills"]
    assert isinstance(skills, dict)
    for name, raw_entry in sorted(skills.items()):
        if not isinstance(raw_entry, dict):
            raise RuntimeError(f"invalid skill lock entry: {name}")
        source = VENDORED_SKILLS / name
        if not source.is_dir():
            raise RuntimeError(f"vendored skill is missing: {name}")
        observed, count = tree_digest(source)
        if observed != raw_entry.get("tree_sha256") or count != raw_entry.get("file_count"):
            raise RuntimeError(
                f"vendored skill drift: {name}; expected "
                f"{raw_entry.get('tree_sha256')} ({raw_entry.get('file_count')} files), "
                f"observed {observed} ({count} files)"
            )
        verified.append(name)
    return verified


def install_and_verify_skills(
    lock: dict[str, object], destination: Path, install_missing: bool
) -> tuple[list[str], list[str]]:
    installed: list[str] = []
    verified: list[str] = []
    destination.mkdir(parents=True, exist_ok=True)
    skills = lock["skills"]
    assert isinstance(skills, dict)

    for name, raw_entry in sorted(skills.items()):
        assert isinstance(raw_entry, dict)
        source = VENDORED_SKILLS / name
        target = destination / name
        if not target.exists():
            if not install_missing:
                raise RuntimeError(
                    f"required skill is missing: {target}; rerun with --install-skills"
                )
            temporary_parent = Path(
                tempfile.mkdtemp(prefix=f".{name}-install-", dir=destination)
            )
            temporary_target = temporary_parent / name
            try:
                shutil.copytree(source, temporary_target)
                observed, count = tree_digest(temporary_target)
                if (
                    observed != raw_entry.get("tree_sha256")
                    or count != raw_entry.get("file_count")
                ):
                    raise RuntimeError(
                        f"temporary skill copy failed integrity verification: {name}"
                    )
                os.replace(temporary_target, target)
            finally:
                shutil.rmtree(temporary_parent, ignore_errors=True)
            installed.append(name)
        elif not target.is_dir():
            raise RuntimeError(f"skill destination is not a directory: {target}")

        observed, count = tree_digest(target)
        expected = raw_entry.get("tree_sha256")
        expected_count = raw_entry.get("file_count")
        if observed != expected or count != expected_count:
            raise RuntimeError(
                f"installed skill differs and was not overwritten: {target}; "
                f"expected {expected} ({expected_count} files), observed {observed} ({count} files). "
                "Back up or move the conflicting directory deliberately, then rerun."
            )
        verified.append(name)
    return installed, verified


def command_version(command: str, arguments: list[str]) -> str | None:
    executable = shutil.which(command)
    if not executable:
        return None
    result = subprocess.run(
        [executable, *arguments],
        check=False,
        capture_output=True,
        text=True,
    )
    output = (result.stdout or result.stderr).strip().splitlines()
    return output[0] if output else f"{command}: present"


def verify_runtime() -> list[str]:
    checks = {
        "git": ["--version"],
        "node": ["--version"],
        "ffmpeg": ["-version"],
        "ffprobe": ["-version"],
        "atlas": ["--version"],
        "rsync": ["--version"],
    }
    missing: list[str] = []
    observed: list[str] = []
    for command, arguments in checks.items():
        version = command_version(command, arguments)
        if version is None:
            missing.append(command)
        else:
            observed.append(version)

    lfs = (
        subprocess.run(
            ["git", "lfs", "version"], check=False, capture_output=True, text=True
        )
        if shutil.which("git")
        else None
    )
    if lfs is None or lfs.returncode != 0:
        missing.append("git-lfs")
    else:
        observed.append(lfs.stdout.strip().splitlines()[0])

    if sys.version_info < (3, 11):
        missing.append("python>=3.11")
    else:
        observed.append(f"Python {sys.version.split()[0]}")

    node_line = next((line for line in observed if line.startswith("v")), "")
    if node_line:
        try:
            if int(node_line[1:].split(".", 1)[0]) < 18:
                missing.append("node>=18")
        except ValueError:
            pass

    if missing:
        raise RuntimeError(
            "missing or incompatible runtime dependencies: " + ", ".join(missing)
        )
    return observed


def verify_credentials() -> str:
    key_path = Path.home() / ".config" / "atlascloud" / "api_key"
    if not key_path.is_file() or key_path.stat().st_size == 0:
        raise RuntimeError(f"Atlas compatibility key is missing or empty: {key_path}")
    if os.name != "nt":
        mode = stat.S_IMODE(key_path.stat().st_mode)
        if mode & 0o077:
            raise RuntimeError(
                f"Atlas key permissions are too broad: {oct(mode)}; expected 0o600"
            )
    return f"Atlas compatibility key present with protected permissions: {key_path}"


def check_atlas_auth(skills_dir: Path) -> None:
    preflight = skills_dir / "atlas-cloud" / "scripts" / "preflight.py"
    if not preflight.is_file():
        raise RuntimeError(f"Atlas preflight is missing: {preflight}")
    result = subprocess.run([sys.executable, str(preflight), "--check-auth"], check=False)
    if result.returncode != 0:
        raise RuntimeError("Atlas read-only authentication preflight failed")


def run_governance_audit(skills_dir: Path) -> None:
    environment = os.environ.copy()
    environment["ZAGREUS_SKILLS_DIR"] = str(skills_dir)
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "audit-governance.py")],
        check=False,
        env=environment,
    )
    if result.returncode != 0:
        raise RuntimeError("governance integrity audit failed")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--install-skills",
        action="store_true",
        help="copy only missing locked skill snapshots into the destination",
    )
    parser.add_argument(
        "--skills-dir",
        type=Path,
        default=Path.home() / ".codex" / "skills",
        help="skill destination (default: ~/.codex/skills)",
    )
    parser.add_argument(
        "--skip-runtime",
        action="store_true",
        help="skip external executable checks, intended only for isolated CI",
    )
    parser.add_argument(
        "--skip-credentials",
        action="store_true",
        help="deprecated compatibility flag; credential checks are opt-in",
    )
    parser.add_argument(
        "--require-credentials",
        action="store_true",
        help="require a protected local Atlas key without contacting Atlas",
    )
    parser.add_argument(
        "--check-atlas-auth",
        action="store_true",
        help="perform one read-only Atlas credential preflight; never generates media",
    )
    parser.add_argument(
        "--skip-governance-audit",
        action="store_true",
        help="skip the final governance audit",
    )
    parser.add_argument(
        "--verify-media",
        action="store_true",
        help="run read-only git lfs fsck and fail if checked-out media is unavailable",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        lock = load_lock()
        changed = restore_immutable_permissions()
        print(f"PASS  immutable governance permissions restored ({len(changed)} changed)")
        vendored = verify_vendored(lock)
        print(f"PASS  vendored skill trees verified ({len(vendored)})")
        installed, verified = install_and_verify_skills(
            lock, args.skills_dir.expanduser().resolve(), args.install_skills
        )
        print(
            f"PASS  installed skill trees verified "
            f"({len(verified)}; {len(installed)} installed)"
        )
        if not args.skip_runtime:
            for version in verify_runtime():
                print(f"PASS  runtime: {version}")
        if args.require_credentials or args.check_atlas_auth:
            print(f"PASS  {verify_credentials()}")
        else:
            print("PASS  credential-free control-plane restore; provider execution remains unavailable")
        if args.check_atlas_auth:
            check_atlas_auth(args.skills_dir.expanduser().resolve())
            print("PASS  Atlas credential accepted by read-only preflight")
        if args.verify_media:
            media = subprocess.run(
                ["git", "lfs", "fsck"], cwd=ROOT, check=False
            )
            if media.returncode != 0:
                raise RuntimeError("Git LFS media verification failed")
            print("PASS  Git LFS media objects verified")
        if not args.skip_governance_audit:
            run_governance_audit(args.skills_dir.expanduser().resolve())
        print("\nWorkstation bootstrap verdict: PASS")
        return 0
    except (OSError, RuntimeError, ValueError) as error:
        print(f"FAIL  {error}", file=sys.stderr)
        print("\nWorkstation bootstrap verdict: FAIL", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
