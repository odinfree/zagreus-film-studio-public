# Human finishing exits

These are minimum evidence gates. The responsible human reviews and approves the craft result.

## Edit

- Inputs point only under `selects/`.
- Unstable generated edges are trimmed.
- Intended pacing is approved.
- Continuity with neighboring shots is checked.
- Cut decisions and output digest are recorded.

## Cleanup

- Repairs are versioned and never overwrite their sources.
- Locked identity and story state remain unchanged.
- Anatomy, material, edge, temporal, and unwanted-text artifacts are reviewed.
- Cleaned output and digest are recorded.

## Color

- Neighboring shots are balanced before the creative grade.
- Input/output color space and viewing transform are recorded.
- The approved creative grade and legal-level check are recorded.
- Graded output and digest are recorded.

## Sound

- Synchronized dialogue is cleaned.
- Generated effects are treated as timing scaffolding; effects are rebuilt as needed.
- Voice, music, and effect rights are complete.
- Channel layout, sample rate, bit depth, loudness target, and measured loudness are recorded.
- Mix output and digest are recorded.

## Subtitles

- Dialogue/text is verbatim and spelling-reviewed.
- Timing, speaker attribution, line breaks, safe area, language, and accessibility are reviewed.
- Applicable output formats and digests are recorded.

## Master and delivery

- DCP, ProRes archive master, platform encodes, and subtitles each have `required`, `delivered`, or owner-approved `not-applicable` disposition.
- Frame rate, raster, aspect, codec, color, audio, duration, file size, and checksum are recorded as applicable.
- Full playback/QC is written, not inferred from encode success.

## Archive

- Final shot cards, every immutable shot-revision governance snapshot, canonical/compiled prompts, logs, receipts, registry, passports, references, rights evidence, selects, project files, subtitles, and masters are included.
- The checksum manifest verifies.
- Two independently readable copies in owner-approved locations are verified and timestamped.
- No storage service, upload, deletion, or retention purge is implied by the checklist.
