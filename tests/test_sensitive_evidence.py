from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
AUDIT = REPO / "scripts/audit-sensitive-evidence.py"


class SensitiveEvidenceTests(unittest.TestCase):
    def run_scan(self, root: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(AUDIT), "--root", str(root)],
            text=True,
            capture_output=True,
            check=False,
        )

    def test_unknown_signed_provider_url_is_rejected_without_echoing_secret(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "future/evidence.json"
            path.parent.mkdir(parents=True)
            secret = "do-not-print-this-signature-123456789"
            path.write_text(
                '{"url":"https://new-provider.invalid/object?'
                + "X-Goog-Signature="
                + secret
                + '"}\n',
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(AUDIT), "--root", str(root)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("temporary provider URL", result.stderr)
            self.assertNotIn(secret, result.stdout + result.stderr)

    def test_shell_and_dotenv_credentials_are_scanned_without_echoing_them(self) -> None:
        bearer = "do-not-print-this-bearer-123456789"
        atlas_key = "do-not-print-this-atlas-key-123456789"
        for relative, content in (
            ("tools/leaky.sh", 'curl -H "Authorization: ' + "Bearer " + bearer + '"\n'),
            (".env", "ATLASCLOUD_API_KEY=" + atlas_key + "\n"),
        ):
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
                result = self.run_scan(root)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(relative, result.stdout + result.stderr)
                self.assertNotIn("do-not-print", result.stdout + result.stderr)

    def test_current_repository_is_clean(self) -> None:
        result = subprocess.run(
            [sys.executable, str(AUDIT), "--root", str(REPO)],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)


if __name__ == "__main__":
    unittest.main()
