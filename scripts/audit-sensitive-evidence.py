#!/usr/bin/env python3
"""Scan repository text for credentials and durable provider capabilities."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlparse


TEXT_SUFFIXES = {
    ".cfg",
    ".ini",
    ".js",
    ".json",
    ".jsonl",
    ".md",
    ".mjs",
    ".py",
    ".sh",
    ".srt",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
    ".zsh",
}
SIGNED_KEYS = {
    "signature",
    "x-amz-signature",
    "x-tos-signature",
    "x-goog-signature",
    "access_token",
    "token",
    "sig",
}
KNOWN_CAPABILITY_HOSTS = (
    "atlas-img.oss-accelerate-overseas.aliyuncs.com",
    "tos-ap-southeast-1.volces.com",
)
PATTERNS = {
    "private key material": re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    "literal bearer credential": re.compile(
        r"(?i)authorization\s*[:=]\s*[\"']?bearer\s+[A-Za-z0-9._~+/=-]{20,}"
    ),
    "JWT-like credential": re.compile(
        r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}(?![A-Za-z0-9_-])"
    ),
    "Atlas environment credential": re.compile(
        r"(?i)\b(?:ATLASCLOUD_API_KEY|ATLAS_CLOUD_API_KEY)\s*[:=]\s*[\"']?[A-Za-z0-9._~+/=-]{20,}"
    ),
    "common API credential": re.compile(
        r"(?<![A-Za-z0-9_])(?:sk|apikey)-[A-Za-z0-9_-]{12,}"
    ),
}
URL = re.compile(r"https?://[^\s\"'<>]+")


def capability_url(value: str) -> bool:
    parsed = urlparse(value.rstrip(".,);]"))
    host = (parsed.hostname or "").lower()
    if any(fragment in host for fragment in KNOWN_CAPABILITY_HOSTS):
        # Vendored provider docs use a literal /xxx placeholder; it is not a
        # capability. Real provider object identifiers remain blocked.
        placeholder = any(
            Path(segment).stem.lower() == "xxx"
            for segment in parsed.path.split("/")
            if segment
        )
        return not placeholder
    keys = {key.lower() for key, _ in parse_qsl(parsed.query, keep_blank_values=True)}
    return bool(keys.intersection(SIGNED_KEYS))


def candidates(root: Path) -> list[Path]:
    result: list[Path] = []
    for path in root.rglob("*"):
        text_name = path.name == ".env" or path.name.startswith(".env.")
        if (
            not path.is_file()
            or (path.suffix.lower() not in TEXT_SUFFIXES and not text_name)
        ):
            continue
        try:
            relative = path.relative_to(root)
        except ValueError:
            continue
        if ".git" in relative.parts or any(
            part in {".venv", "venv", "node_modules", "__pycache__"}
            for part in relative.parts
        ):
            continue
        if path.is_symlink():
            continue
        result.append(path)
    return sorted(result)


def scan(root: Path) -> list[tuple[str, str]]:
    failures: list[tuple[str, str]] = []
    for path in candidates(root):
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        relative = path.relative_to(root).as_posix()
        for label, pattern in PATTERNS.items():
            if pattern.search(content):
                failures.append((relative, label))
        if any(capability_url(match.group(0)) for match in URL.finditer(content)):
            failures.append((relative, "temporary provider URL"))
    return failures


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(os.path.abspath(args.root.expanduser()))
    failures = scan(root)
    if failures:
        for path, category in failures:
            # Never echo the matched value.
            print(f"FAIL  {category} detected in {path}", file=sys.stderr)
        return 1
    print("PASS: repository text contains no detected credentials or provider capabilities")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
