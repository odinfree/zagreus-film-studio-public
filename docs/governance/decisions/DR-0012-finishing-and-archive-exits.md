# DR-0012 — Require written finishing, delivery, and archive exits

Status: verified  
Date: 2026-08-24  
Requested by: project owner  
Approved by: project owner through the explicit instruction to fix the audited gaps before starting a real project  
Baseline: BL-0001  
Classification: extends  
Affected clauses: MAC-STG-007, MAC-STG-008, MAC-STG-009, MAC-STG-010, MAC-STG-011, MAC-STG-012, MAC-GATE-EXIT, MAC-HUM-001, MAC-HUM-002, MAC-HUM-003, MAC-HUM-004, MAC-DEL-001, MAC-DEL-002, MAC-DEL-003  
Affected stages: all eleven stages, edit, cleanup, color, sound, subtitles, master, delivery, archive  
Affected files: `docs/production-contract.md`, `scripts/audit-production.py`, `tooling/skills/zagreus-production-gate/`, project stage exits and delivery manifest

## Evidence or problem

The source requires a written exit for every stage, but the installed skills stop at a generation-ready prompt and do not define persistent finishing, delivery, or archive checklists. Encode success alone does not establish editorial, visual, audio, clearance, delivery, or recovery readiness.

## Exact decision

Create one written, evidenced exit record for each of the eleven article stages. Preserve the human-owned boundary for edit, cleanup, color, sound, and master. The overlay audits evidence but never claims to perform or approve those crafts automatically.

The finishing contract requires:

- edit: only accepted selects, unstable edges trimmed, intended pacing and continuity checked against neighboring shots;
- cleanup: artifacts repaired shot by shot without changing locked identity or story state;
- color: neighboring shots balanced before the approved creative grade, with legal levels and viewing transform recorded;
- sound: dialogue cleaned, generated effects treated as scaffolding, effects rebuilt, music and voice rights checked, mix target and measured loudness recorded;
- subtitles: verbatim text, timing, speaker attribution, spelling, safe areas, language and accessibility review;
- master/delivery: applicable DCP, ProRes archive master, platform encodes, subtitles, playback/QC evidence, exact technical specifications, file sizes, and SHA-256 digests;
- archive: final prompts, complete logs and receipts, registry, locked passports, references, rights evidence, selects, project files, masters, checksums, and at least two verified storage locations. Selecting an external storage provider remains a separate future decision.

Use the article's parallel cadence when dependencies permit: shot-list scene N+1, generate scene N, and edit scene N-1. No downstream stage may mark an exit complete while its prerequisite evidence is missing.

## Baseline behavior retained

Human finishing ownership, selects-only edit access, required deliverable families, and complete archive contents remain unchanged.

## Behavior changed

Every stage gains a persisted checklist, finishing QA becomes explicit, and delivery/archive completeness is verified through manifests and digests.

## Acceptance checks

- The initializer creates a stage-exit ledger and delivery-manifest template covering all required stages and finishing checks.
- The audit rejects a completed exit with unchecked items, missing evidence, or incomplete prerequisites.
- Edit evidence points only to files under `selects/`.
- Delivery entries contain technical specifications, sizes, and matching digests.
- Archive cannot pass without the required control-plane artifacts, masters, checksum manifest, and two verified storage-location records.
- No test or static audit claims human creative approval or performs publishing.

## Risks

Two storage-location records do not guarantee durable backup unless their verification is repeated. The audit proves recorded consistency at a point in time, not future media survival.

## Rollback

Supersede the checklist schema while retaining completed exit and delivery records. Never delete historical evidence to make a new schema pass.

## Implementation evidence

The initializer now creates all eleven stage exits plus edit, cleanup, color, sound, subtitle, delivery, and archive records. The audit enforces prerequisite order, receipt-backed selects, written human approvals, exact delivery specifications and hashes, complete control-plane/archive inventories, generated-output terms evidence, and two independently verified storage-location records.

## Verification evidence

On 2026-08-24, the complete delivery/archive chain and false-ready finishing cases passed inside the 88-test suite. Tests rejected raw or unreceipted edit inputs, incomplete exits, missing subtitle review, incomplete video specifications, missing snapshots or license evidence, and insufficient storage verification; no publishing action was performed.

## Supersedes

None.
