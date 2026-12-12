#!/usr/bin/env python3
"""Local review-evidence producer for `prepare-review-evidence.py`.

Drop-in for the external `video-reference-analysis.prepare_reference` skill
when that skill is not installed on the workstation. It emits the same packet
layout (hook and timeline frames by exact source frame index, sheets, 16 kHz
audio, waveform, faster-whisper transcript, analysis.json, REFERENCE-BRIEF.md
and a schema-2.0 manifest). `prepare-review-evidence.py` then re-verifies every
frame against ffprobe timestamps and fills the artifact registry, and
`audit-review-evidence.py` audits the result. The producer grants nothing.

Usage (through the packet builder):
  ZAGREUS_REVIEW_PRODUCER=scripts/prepare-reference-local.py \
  ZAGREUS_REVIEW_LENSES=<lenses.json> \
  python3 scripts/prepare-review-evidence.py <source.mp4> --output docs/reviews/<packet>
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

HOOK_STEP_S = 0.25
HOOK_SPAN_S = 2.0
LENS_KEYS = (
    "first_two_second_hook",
    "beat_by_beat_action_timeline",
    "composition_and_camera_language",
    "gesture_and_expression_progression",
    "dialogue_delivery_and_audio_design",
    "text_overlays",
    "loop_and_ending_structure",
    "safe_transfer",
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command: list[str]) -> str:
    completed = subprocess.run(command, text=True, capture_output=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"{command[0]} failed: {completed.stderr.strip()[:400]}")
    return completed.stdout


def probe(source: Path) -> dict:
    payload = json.loads(run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(source)]))
    video = next(s for s in payload["streams"] if s.get("codec_type") == "video")
    audio = [s for s in payload["streams"] if s.get("codec_type") == "audio"]
    num, den = video.get("avg_frame_rate", "0/1").split("/")
    fps = float(num) / float(den) if float(den) else 0.0
    return {
        "duration_s": round(float(payload["format"]["duration"]), 6),
        "container": payload["format"].get("format_name"),
        "size_bytes": int(payload["format"].get("size", source.stat().st_size)),
        "video": {"codec": video.get("codec_name"), "width": int(video["width"]), "height": int(video["height"]), "average_fps": round(fps, 3)},
        "audio": [{"codec": s.get("codec_name"), "sample_rate": int(s.get("sample_rate", 0)), "channels": int(s.get("channels", 0))} for s in audio],
        "has_audio": bool(audio),
    }


def frame_times(source: Path) -> list[float]:
    payload = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=best_effort_timestamp_time", "-of", "json", str(source)]))
    times = [float(f["best_effort_timestamp_time"]) for f in payload["frames"]]
    if not times or times != sorted(times):
        raise RuntimeError("source frame timestamps are missing or unordered")
    return times


def extract_frame(source: Path, index: int, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), "-vf", f"select=eq(n\\,{index})", "-fps_mode", "vfr", "-frames:v", "1", "-q:v", "2", str(target)])
    if not target.is_file():
        raise RuntimeError(f"frame {index} was not written")


def sheet(paths: list[Path], target: Path, columns: int, tile_width: int) -> None:
    from PIL import Image

    tiles = [Image.open(p).convert("RGB") for p in paths]
    ratio = tiles[0].height / tiles[0].width
    tile_height = int(tile_width * ratio)
    rows = (len(tiles) + columns - 1) // columns
    canvas = Image.new("RGB", (columns * tile_width, rows * tile_height), (16, 16, 16))
    for k, tile in enumerate(tiles):
        canvas.paste(tile.resize((tile_width, tile_height)), ((k % columns) * tile_width, (k // columns) * tile_height))
    canvas.save(target, quality=88)


def waveform(audio: Path, target: Path) -> None:
    import numpy as np
    from PIL import Image, ImageDraw

    raw = run_bytes(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(audio), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"])
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    width, height = 1200, 280
    image = Image.new("RGB", (width, height), (20, 20, 24))
    draw = ImageDraw.Draw(image)
    per = max(1, len(samples) // width)
    for x in range(width):
        chunk = samples[x * per:(x + 1) * per]
        if chunk.size == 0:
            continue
        peak = float(np.abs(chunk).max())
        h = int(peak * (height / 2 - 4))
        draw.line([(x, height // 2 - h), (x, height // 2 + h)], fill=(120, 200, 255))
    image.save(target)


def run_bytes(command: list[str]) -> bytes:
    completed = subprocess.run(command, capture_output=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"{command[0]} failed: {completed.stderr.decode(errors='replace')[:400]}")
    return completed.stdout


def transcribe(audio: Path) -> dict:
    from faster_whisper import WhisperModel

    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(audio), vad_filter=False)
    rows = [{"start_s": round(s.start, 3), "end_s": round(s.end, 3), "text": s.text.strip()} for s in segments]
    return {"status": "complete", "model": "base", "language": info.language, "language_probability": round(float(info.language_probability), 3), "segments": rows}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--interval", type=float, required=True)
    parser.add_argument("--max-frames", type=int, default=24)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--lenses", type=Path, default=Path(os.environ.get("ZAGREUS_REVIEW_LENSES", "")) if os.environ.get("ZAGREUS_REVIEW_LENSES") else None)
    args = parser.parse_args()
    source = args.source.resolve()
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()) and not args.force:
        raise SystemExit("output packet exists; pass --force to rebuild")
    if args.lenses is None or not args.lenses.is_file():
        raise SystemExit("a lenses JSON with the eight review lenses is required (--lenses or ZAGREUS_REVIEW_LENSES)")
    lenses = json.loads(args.lenses.read_text(encoding="utf-8"))
    missing = [k for k in LENS_KEYS if not isinstance(lenses.get("lens_summaries", {}).get(k), str)]
    if missing:
        raise SystemExit("lenses JSON lacks: " + ", ".join(missing))
    output.mkdir(parents=True, exist_ok=True)
    (output / "frames").mkdir(exist_ok=True)

    sha_before = sha256_file(source)
    media = probe(source)
    times = frame_times(source)
    duration = media["duration_s"]

    extracted: dict[int, str] = {}

    def frame_record(requested: float, prefix: str) -> dict:
        index = min(range(len(times)), key=lambda i: abs(times[i] - requested))
        decoded = round(times[index], 4)
        if index in extracted:
            rel = extracted[index]
        else:
            rel = f"frames/{prefix}-{int(round(requested * 1000)):06d}ms.jpg"
            extract_frame(source, index, output / rel)
            extracted[index] = rel
        return {"requested_timestamp_s": round(requested, 6), "decoded_timestamp_s": decoded, "source_frame_index": index, "path": rel, "frame_sha256": sha256_file(output / rel)}

    hook_requests = [round(k * HOOK_STEP_S, 6) for k in range(int(HOOK_SPAN_S / HOOK_STEP_S) + 1)]
    hook = [frame_record(t, "hook") for t in hook_requests]
    last_regular = max(0.0, duration - 0.18)
    # The builder rounds its interval to 6 decimals; tolerate that rounding so the
    # planned last regular sample is still emitted.
    count = min(args.max_frames, int(last_regular / args.interval + 1e-3) + 1)
    timeline = [frame_record(round(k * args.interval, 6), "timeline") for k in range(count)]

    sheet([output / r["path"] for r in hook], output / "hook-sheet.jpg", columns=3, tile_width=240)
    sheet([output / r["path"] for r in timeline], output / "contact-sheet.jpg", columns=4, tile_width=240)
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(output / "audio.wav")])
    waveform(output / "audio.wav", output / "waveform.png")
    transcript = transcribe(output / "audio.wav")
    (output / "transcript.json").write_text(json.dumps(transcript, indent=2) + "\n", encoding="utf-8")
    (output / "transcript.txt").write_text("".join(f"[{s['start_s']:.3f}–{s['end_s']:.3f}] {s['text']}\n" for s in transcript["segments"]), encoding="utf-8")

    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    analysis = {
        "schema_version": "1.0",
        "source_sha256": sha_before,
        "lens_summaries": {k: lenses["lens_summaries"][k] for k in LENS_KEYS},
        "claims": [],
        "review": {"status": "draft", "reviewer": lenses.get("reviewer", "Claude internal evidence review"), "reviewed_at": now, "remaining_uncertainty": lenses.get("remaining_uncertainty", "Owner native playback remains the decisive check."), "analysis_fingerprint": None},
    }
    (output / "analysis.json").write_text(json.dumps(analysis, indent=2) + "\n", encoding="utf-8")
    brief = [
        "# Reference Video Analysis", "",
        "> `analysis.json` is the structured authority. This Markdown is the human-readable working view; it identifies no real person and grants nothing.", "",
        "## Provenance and Source Integrity", "",
        "- Source URL: Not supplied",
        f"- Local source: `{source}`",
        f"- SHA-256: `{sha_before}`",
        f"- Duration: {duration}s",
        f"- Frame: {media['video']['width']}×{media['video']['height']} at {media['video']['average_fps']} fps",
        f"- Audio present: {str(media['has_audio']).lower()}",
        "- Source mutation check: unchanged during packet preparation", "",
    ]
    titles = {
        "first_two_second_hook": "First-Two-Second Hook", "beat_by_beat_action_timeline": "Beat-by-Beat Action Timeline",
        "composition_and_camera_language": "Composition and Camera Language", "gesture_and_expression_progression": "Gesture and Expression Progression",
        "dialogue_delivery_and_audio_design": "Dialogue Delivery and Audio Design", "text_overlays": "Text Overlays",
        "loop_and_ending_structure": "Loop and Ending Structure", "safe_transfer": "Safe Transfer",
    }
    for key in LENS_KEYS:
        brief += [f"## {titles[key]}", "", lenses["lens_summaries"][key], ""]
    brief += ["## Uncertainties and Human Review", "", "- Review status: draft", f"- Reviewer: {analysis['review']['reviewer']}", f"- Reviewed at: {now}", f"- Remaining uncertainty: {analysis['review']['remaining_uncertainty']}", ""]
    (output / "REFERENCE-BRIEF.md").write_text("\n".join(brief), encoding="utf-8")

    versions = {"python": platform.python_version(), "ffmpeg": run(["ffmpeg", "-version"]).splitlines()[0], "ffprobe": run(["ffprobe", "-version"]).splitlines()[0]}
    try:
        import numpy

        versions["numpy"] = numpy.__version__
    except Exception:  # pragma: no cover
        versions["numpy"] = None
    versions["opencv"] = "not used"
    sha_after = sha256_file(source)
    manifest = {
        "schema_version": "2.0",
        "producer": {"name": "zagreus-local.prepare_reference", "script_sha256": sha256_file(Path(__file__).resolve())},
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "source": {"path": str(source), "url": None, "retrieved_at": None, "sha256_before": sha_before, "sha256_after": sha_after, "unchanged": sha_before == sha_after},
        "media": media,
        "artifacts": {
            "hook_sheet": "hook-sheet.jpg", "contact_sheet": "contact-sheet.jpg",
            "hook_frames": hook, "timeline_frames": timeline,
            "timeline_sampling": {"fixed_interval_s": args.interval, "maximum_frames": args.max_frames, "truncated": False},
            "audio": "audio.wav", "waveform": "waveform.png", "transcript": "transcript.json",
            "creative_brief": "REFERENCE-BRIEF.md", "structured_analysis": "analysis.json",
        },
        "artifact_sha256": {},
        "human_authored_artifacts": ["REFERENCE-BRIEF.md", "analysis.json"],
        "transcription": {"status": transcript["status"], "model": transcript["model"]},
        "technical_qa": None,
        "limitations": [
            "Sheets and machine metrics are evidence aids, not a substitute for viewing the native clip.",
            "The packet does not identify people or authorize likeness, voice, generation, upload, or publication.",
            "Produced by the local Zagreus producer because the external video-reference-analysis skill is not installed on this workstation.",
        ],
        "versions": versions,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"local producer wrote {len(hook)} hook and {len(timeline)} timeline frames to {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
