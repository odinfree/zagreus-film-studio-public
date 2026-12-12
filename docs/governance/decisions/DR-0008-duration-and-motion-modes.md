# DR-0008 — Resolve duration and motion language through explicit shot modes

Status: verified  
Date: 2026-08-24  
Requested by: project owner  
Approved by: project owner through the explicit instruction to fix the audited gaps before starting a real project  
Baseline: BL-0001  
Classification: extends  
Affected clauses: MAC-BRK-001, MAC-PRM-009, MAC-PRM-013, MAC-PRM-016, MAC-PRM-017, MAC-PRM-NOTE  
Affected stages: breakdown, shot prompt, generation  
Affected files: `docs/production-contract.md`, `scripts/audit-production.py`, `tooling/skills/zagreus-production-gate/`, project shot cards and compiled prompts

## Evidence or problem

The installed skills require 10–15-second clips with one action, while the article also specifies a 30-second four-beat one-shot. The article's positive-only constraint conflicts with its literal prohibition against frozen figures.

## Exact decision

Define two explicit duration modes:

- `atomic`: the default. Exactly one action, 10–15 seconds, with the working habit remaining 10 seconds.
- `one-shot-30`: an opt-in 30-second shot. It contains one continuous primary action or objective expressed through exactly four stages: 0–6 establish, 6–14 build, 14–24 turn, and 24–30 resolve. Each stage has one primary visible change and a verifiable end state. Camera movement may accompany that change but may not introduce a second story action.

Every shot card names its mode. A 30-second duration without `one-shot-30`, any other duration under that mode, or a four-stage sequence containing multiple primary actions fails before prompt compilation.

Resolve the frozen-figure conflict with positive observable wording. Every visible figure must have task-linked posture, breath, gaze, balance, or reaction behavior appropriate to the frame. Do not add a standing negative-prompt block. A provider-specific negative field is allowed only after measured model evidence, exact logging, and a later approved decision.

## Baseline behavior retained

One action per clip remains the default discipline. The article's exact four beat boundaries and positive-constraint preference are preserved.

## Behavior changed

Thirty-second shots become a deliberate typed mode rather than an unexplained contradiction. Living-background behavior is stated as a positive visual condition.

## Acceptance checks

- `atomic` rejects durations outside 10–15 seconds.
- `one-shot-30` rejects durations other than exactly 30 seconds.
- The 30-second mode requires the four exact boundaries, one primary change per stage, and one visible end state per stage.
- Every shot mode requires one primary action or continuous objective.
- The compiled prompt contains positive task-linked motion for every visible figure and no separate negative block.

## Risks

Thirty seconds is technically supported by the current Atlas schema but has not been creatively measured for this production. Static validation does not authorize a paid probe or guarantee aesthetic performance.

## Rollback

Supersede this record and return to `atomic` only. Existing 30-second cards remain historical evidence and cannot be silently reclassified.

## Implementation evidence

The project schema, shot-card templates, prompt gate, compiled-prompt checks, and overlay now distinguish `atomic` from `one-shot-30`, enforce their exact durations and beat boundaries, limit each shot to one primary action or continuous objective, and require positive task-linked motion for every visible figure.

## Verification evidence

On 2026-08-24, the duration/motion contract tests passed inside the 88-test suite, including rejection of invalid durations, missing four-beat structure, multiple actions, and non-canonical prompt content. Python compilation, overlay validation, and the staging governance audit also passed.

## Supersedes

The unresolved conflict in MAC-PRM-NOTE and the duration ambiguity between MAC-BRK-001 and MAC-PRM-017.
