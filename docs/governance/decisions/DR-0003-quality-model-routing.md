# DR-0003 — Prefer the strongest suitable model route

Status: verified  
Date: 2026-08-23  
Requested by: project owner  
Approved by: project owner's instruction to use the best option unless otherwise stated  
Baseline: BL-0001  
Classification: extends  
Affected clauses: MAC-ENG-002, MAC-ENG-004, MAC-HUM-003, MAC-DEL-003  
Affected stages: setup, references, generation, sound  
Affected files: `CLAUDE.md`, `AGENTS.md`

## Evidence or problem

The article names one temporary video engine but leaves image and standalone voice routing unspecified.

## Exact decision

Keep Seedance 2.5 as the single primary video model. Permit explicitly configured image and audio specialists when their role is recorded. Optimize for production quality unless the owner requests a faster or cheaper route.

Current configured roles are:

- Nano Banana 2 for primary still generation and identity-preserving edits.
- Nano Banana Pro and GPT Image as configured still-image specialists.
- ElevenLabs v3 for expressive built-in narration voices.
- Seed Audio 1.0 for recurring characters using authorized reference voices.

## Baseline behavior retained

The production still learns one primary video-model grammar and uses images as reference assets for film generation.

## Behavior changed

Standalone voice models and quality-based image specialists are explicit extensions. Their use must be logged; changing the routing policy requires another decision.

## Acceptance checks

- One primary video model remains configured.
- Every specialist has a named purpose.
- Live model schemas are verified before use.
- Exact model IDs and generation parameters are logged.
- Reference voices are used only with explicit performer authorization.

## Risks

The present asset-passport schema has no voice-rights fields, and the exact reference-audio handoff into video generation remains incomplete. Those gaps are not silently resolved by this decision.

## Rollback

Return to a smaller model set through a new approved decision that supersedes this record.

## Implementation evidence

See the model and audio sections in `CLAUDE.md` and `AGENTS.md`.

## Verification evidence

The configured public Atlas model IDs and access method were audited on 2026-08-23.

## Supersedes

None.
