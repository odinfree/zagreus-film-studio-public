from __future__ import annotations

import hashlib
import json
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
AUDIT_SOURCE = REPO / "scripts" / "audit-governance.py"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_digest(root: Path) -> tuple[str, int]:
    hasher = hashlib.sha256()
    files = sorted(path for path in root.rglob("*") if path.is_file())
    for path in files:
        hasher.update(path.relative_to(root).as_posix().encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(path.read_bytes())
        hasher.update(b"\0")
    return hasher.hexdigest(), len(files)


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def make_read_only(path: Path) -> None:
    path.chmod(stat.S_IMODE(path.stat().st_mode) & ~0o222)


def decision_text(status: str) -> str:
    return f"""# DR-0001 — Test overlay

Status: {status}

## Exact decision

Add the test overlay.

## Acceptance checks

- Integrity behavior is deterministic.

## Implementation evidence

The fixture overlay exists.

## Verification evidence

The focused audit test records the result.

## Supersedes

None.
"""


class GovernanceDecisionStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "repo"
        (self.root / "scripts").mkdir(parents=True)
        shutil.copy2(AUDIT_SOURCE, self.root / "scripts" / "audit-governance.py")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def build_fixture(self, status: str) -> None:
        baseline = self.root / "docs" / "governance" / "article-baseline-v1.0.md"
        baseline.parent.mkdir(parents=True)
        baseline.write_text("# Test baseline\n", encoding="utf-8")

        active = self.root / ".storm" / "active-baseline"
        active.parent.mkdir(parents=True)
        active.write_text("BL-0001\n", encoding="utf-8")

        installed = self.root / "installed" / "core" / "SKILL.md"
        installed.parent.mkdir(parents=True)
        installed.write_text("# Core skill\n", encoding="utf-8")

        core = self.root / "tooling" / "skills" / "core"
        overlay = self.root / "tooling" / "skills" / "overlay"
        core.mkdir(parents=True)
        overlay.mkdir(parents=True)
        (core / "SKILL.md").write_text("# Core skill\n", encoding="utf-8")
        (overlay / "SKILL.md").write_text("# Overlay skill\n", encoding="utf-8")
        core_tree, core_count = tree_digest(core)
        overlay_tree, overlay_count = tree_digest(overlay)

        manifest = {
            "id": "BL-0001",
            "baseline_document": "docs/governance/article-baseline-v1.0.md",
            "baseline_document_sha256": digest(baseline),
            "skill_files": {
                "core": {"path": str(installed), "sha256": digest(installed)}
            },
        }
        manifest_path = self.root / ".storm" / "baselines" / "BL-0001.json"
        write_json(manifest_path, manifest)

        decision = (
            self.root
            / "docs"
            / "governance"
            / "decisions"
            / "DR-0001-test-overlay.md"
        )
        decision.parent.mkdir(parents=True)
        decision.write_text(decision_text(status), encoding="utf-8")

        lock = {
            "schema_version": 1,
            "skills": {
                "core": {
                    "tree_sha256": core_tree,
                    "skill_md_sha256": digest(core / "SKILL.md"),
                    "file_count": core_count,
                    "modifications": "none",
                },
                "overlay": {
                    "tree_sha256": overlay_tree,
                    "skill_md_sha256": digest(overlay / "SKILL.md"),
                    "file_count": overlay_count,
                    "modifications": "Created under DR-0001",
                },
            },
        }
        write_json(self.root / "tooling" / "skills.lock.json", lock)
        (self.root / "AGENTS.md").write_text("# Shared rules\n", encoding="utf-8")
        (self.root / "CLAUDE.md").write_text("# Shared rules\n", encoding="utf-8")

        make_read_only(active)
        make_read_only(manifest_path)
        make_read_only(baseline)
        if status == "verified":
            make_read_only(decision)

    def run_audit(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(self.root / "scripts" / "audit-governance.py"),
                *arguments,
            ],
            text=True,
            capture_output=True,
            check=False,
        )

    def assert_normal_audit_rejects(self, status: str) -> None:
        self.build_fixture(status)
        result = self.run_audit()
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        self.assertIn("verified status is required for active policy", output)
        self.assertIn("Integrity verdict: FAIL", output)

    def test_normal_audit_rejects_approved_modified_skill_decision(self) -> None:
        self.assert_normal_audit_rejects("approved")

    def test_normal_audit_rejects_implemented_modified_skill_decision(self) -> None:
        self.assert_normal_audit_rejects("implemented")

    def test_normal_audit_accepts_verified_modified_skill_decision(self) -> None:
        self.build_fixture("verified")
        result = self.run_audit()
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("Integrity verdict: PASS", output)

    def test_staging_audit_is_explicitly_not_active_policy(self) -> None:
        self.build_fixture("implemented")
        result = self.run_audit("--staging")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("STAGE modified skill overlay cites DR-0001 (implemented)", output)
        self.assertIn("Staging integrity verdict: PASS — NOT ACTIVE POLICY", output)
        self.assertNotIn("\nIntegrity verdict: PASS", output)


if __name__ == "__main__":
    unittest.main()
