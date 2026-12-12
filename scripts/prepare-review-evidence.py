#!/usr/bin/env python3
"""Plan or prepare a complete review packet with tail-safe sampling."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from math import floor
from pathlib import Path

from transaction_state import atomic_write_json


ROOT = Path(__file__).resolve().parents[1]
MAXIMUM_FRAMES = 24
REGULAR_FRAME_COUNT = 23
TAIL_MARGIN_SECONDS = 0.18
FRAME_RECORD_FIELDS = {
    "requested_timestamp_s",
    "decoded_timestamp_s",
    "source_frame_index",
    "path",
    "frame_sha256",
}
FRAME_VERIFICATION = {
    "schema_version": 1,
    "timestamp_source": "ffprobe-best_effort_timestamp_time",
    "content_check": "ffmpeg-gray16-area-mae",
    "timestamp_tolerance_s": 0.001,
    "maximum_mean_absolute_error": 2.5,
}
ARTIFACT_PATH_FIELDS = (
    "hook_sheet",
    "contact_sheet",
    "audio",
    "waveform",
    "transcript",
    "creative_brief",
    "structured_analysis",
    "technical_qa",
)
PRODUCER = Path(
    os.environ.get(
        "ZAGREUS_REVIEW_PRODUCER",
        str(
            Path.home()
            / ".codex/skills/video-reference-analysis/scripts/prepare_reference.py"
        ),
    )
)


def sampling_plan(duration: float) -> dict[str, float | int]:
    if duration <= 0:
        raise ValueError("duration must be positive")
    last_regular = max(0.0, duration - TAIL_MARGIN_SECONDS)
    interval = max(0.001, last_regular / (REGULAR_FRAME_COUNT - 1))
    count = min(MAXIMUM_FRAMES, floor(last_regular / interval + 1e-9) + 1)
    return {
        "duration_s": round(duration, 6),
        "maximum_frames": MAXIMUM_FRAMES,
        "planned_frame_count": count,
        "fixed_interval_s": round(interval, 6),
        "last_regular_sample_s": round((count - 1) * interval, 6),
        "tail_margin_s": TAIL_MARGIN_SECONDS,
    }


def probe_duration(source: Path) -> float:
    completed = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(source),
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {completed.stderr.strip()}")
    try:
        return float(completed.stdout.strip())
    except ValueError as exc:
        raise RuntimeError("ffprobe returned no numeric duration") from exc


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def probe_frame_times(source: Path) -> list[float]:
    completed = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "frame=best_effort_timestamp_time",
            "-of",
            "json",
            str(source),
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError("ffprobe could not decode source frame timestamps")
    try:
        payload = json.loads(completed.stdout)
        frame_times = [
            float(frame["best_effort_timestamp_time"])
            for frame in payload["frames"]
        ]
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise RuntimeError("ffprobe returned incomplete source frame timestamps") from exc
    if not frame_times or frame_times != sorted(frame_times):
        raise RuntimeError("ffprobe returned no ordered source frame timestamps")
    return frame_times


def referenced_artifacts(artifacts: dict[str, object]) -> set[str]:
    paths = {
        record["path"]
        for group in ("hook_frames", "timeline_frames")
        for record in artifacts.get(group, [])
        if isinstance(record, dict) and isinstance(record.get("path"), str)
    }
    for field in ARTIFACT_PATH_FIELDS:
        value = artifacts.get(field)
        if isinstance(value, str):
            paths.add(value)
    return paths


def strengthen_frame_evidence(
    source: Path, output: Path, manifest: dict[str, object]
) -> None:
    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, dict):
        raise RuntimeError("review producer returned no artifacts record")
    frame_times = probe_frame_times(source)
    canonical_by_sha: dict[str, tuple[str, int, float, float]] = {}
    for group in ("hook_frames", "timeline_frames"):
        records = artifacts.get(group)
        if not isinstance(records, list) or not records:
            raise RuntimeError(f"review producer returned no {group}")
        for record in records:
            if not isinstance(record, dict):
                raise RuntimeError(f"review producer returned an invalid {group} item")
            raw = record.get("path")
            decoded = record.get("decoded_timestamp_s")
            requested = record.get("requested_timestamp_s")
            if (
                not isinstance(raw, str)
                or not isinstance(decoded, (int, float))
                or isinstance(decoded, bool)
                or not isinstance(requested, (int, float))
                or isinstance(requested, bool)
            ):
                raise RuntimeError(f"review producer returned incomplete {group} timing")
            frame_path = output / raw
            if not frame_path.is_file():
                raise RuntimeError(f"review producer omitted frame evidence: {raw}")
            frame_index = min(
                range(len(frame_times)),
                key=lambda index: abs(frame_times[index] - float(decoded)),
            )
            if abs(frame_times[frame_index] - float(decoded)) > FRAME_VERIFICATION["timestamp_tolerance_s"]:
                raise RuntimeError(
                    f"review producer timestamp does not resolve to an actual source frame: {raw}"
                )
            frame_sha = sha256_file(frame_path)
            prior = canonical_by_sha.get(frame_sha)
            if prior is not None:
                prior_path, prior_index, prior_requested, prior_decoded = prior
                if (
                    prior_index != frame_index
                    # Two sampling plans may legitimately request the same
                    # source frame with stamps differing below one frame
                    # period; identity is proven by frame index and decoded
                    # time, so requested stamps compare at half a frame
                    # (DR-0068).
                    or abs(prior_requested - float(requested)) > 0.05
                    or abs(prior_decoded - float(decoded)) > FRAME_VERIFICATION["timestamp_tolerance_s"]
                ):
                    raise RuntimeError(
                        f"duplicate frame bytes represent different extraction points: {prior_path} and {raw}"
                    )
                raw = prior_path
                record["path"] = raw
                frame_path = output / raw
                frame_sha = sha256_file(frame_path)
            else:
                canonical_by_sha[frame_sha] = (
                    raw,
                    frame_index,
                    float(requested),
                    float(decoded),
                )
            record["source_frame_index"] = frame_index
            record["frame_sha256"] = frame_sha
            if set(record) != FRAME_RECORD_FIELDS:
                raise RuntimeError(f"review producer returned unsupported {group} fields")

    manifest["frame_verification"] = dict(FRAME_VERIFICATION)
    paths = referenced_artifacts(artifacts)
    manifest["artifact_sha256"] = {
        raw: sha256_file(output / raw) for raw in sorted(paths)
    }


def prepare(source: Path, output: Path, force: bool, python: str) -> None:
    source = source.expanduser().resolve()
    output = output.expanduser().resolve()
    if not source.is_file():
        raise RuntimeError(f"source video is missing: {source}")
    try:
        source.relative_to(ROOT)
        output.relative_to(ROOT / "docs/reviews")
    except ValueError as exc:
        raise RuntimeError("source and review output must remain inside this repository") from exc
    if not PRODUCER.is_file():
        raise RuntimeError(
            f"review producer is unavailable: {PRODUCER}; set ZAGREUS_REVIEW_PRODUCER"
        )
    plan = sampling_plan(probe_duration(source))
    command = [
        python,
        str(PRODUCER),
        str(source),
        "--output",
        str(output),
        "--interval",
        str(plan["fixed_interval_s"]),
        "--max-frames",
        str(MAXIMUM_FRAMES),
    ]
    if force:
        command.append("--force")
    completed = subprocess.run(command, cwd=ROOT, check=False)
    if completed.returncode != 0:
        raise RuntimeError("review producer failed; packet was not accepted")
    manifest_path = output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["source"]["path"] = source.relative_to(ROOT).as_posix()
    manifest["sampling_plan"] = plan
    strengthen_frame_evidence(source, output, manifest)
    atomic_write_json(manifest_path, manifest)
    print(
        "PREPARED: machine review evidence covers the source tail; complete the eight-lens "
        "analysis and run audit-review-evidence.py before owner review"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--plan-duration", type=float)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        if args.plan_duration is not None:
            print(json.dumps(sampling_plan(args.plan_duration), sort_keys=True))
            return 0
        if args.source is None or args.output is None:
            raise RuntimeError("source and --output are required unless --plan-duration is used")
        prepare(args.source, args.output, args.force, args.python)
        return 0
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"FAIL  {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
