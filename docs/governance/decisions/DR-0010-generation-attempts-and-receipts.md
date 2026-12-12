# DR-0010 — Cap attempts and make every generation transaction recoverable

Status: verified  
Date: 2026-08-24  
Requested by: project owner  
Approved by: project owner through the explicit instruction to fix the audited gaps before starting a real project  
Baseline: BL-0001  
Classification: extends  
Affected clauses: MAC-ENG-001, MAC-RULE-003, MAC-RULE-004, MAC-ITER-001, MAC-ITER-002, MAC-ITER-003, MAC-ACC-001, MAC-ACC-002, MAC-ACC-003  
Affected stages: generation, selection, edit handoff  
Affected files: `docs/production-contract.md`, `scripts/audit-production.py`, `tooling/skills/zagreus-production-gate/`, project generation logs and receipts

## Evidence or problem

The seeded log omits attempt number, model, route, parameters, references, prediction ID, timestamps, and cost. The phrase “after 10–15 iterations” does not enforce the article's attempt-15 structural simplification. Provider jobs can be accidentally duplicated when polling is interrupted.

## Exact decision

Number attempts `01` through `15` per shot revision. Attempts 01–14 change exactly one controlled prompt line or provider variable and retain all unrelated bytes. No attempt 16 exists under the same shot revision.

Attempt 15 is permitted only with a recorded structural action: split the shot, remove an action, or change the angle. The structural action creates a new shot revision or new shot IDs before further generation; continuing the old revision is forbidden.

Use a Markdown summary plus one JSON receipt per attempted provider transaction. Record, before submission where knowable and immediately after submission for the prediction ID:

- shot ID, shot revision, attempt number, prompt path and digest, exact changed line, previous attempt, and structural action;
- provider, execution route, exact model ID, live schema source and retrieval time, full parameters, references and their digests;
- cost estimate, currency, owner authorization reference for the billable run, prediction ID, submission time, polling status history, terminal time, observed charge, output paths and digests;
- quality verdict, reason, acceptance checks, select path when accepted, and receipt digest in the append-only log.

Resolve the live model and schema, calculate cost, verify the gate, and obtain explicit owner authorization before a paid submission. Record the prediction ID immediately, poll that same ID through non-terminal states, and resume it after interruption. A replacement task requires a terminal failure plus a new explicit retry decision. The first production batch begins with one representative shot; fan-out follows only after its quality gate passes.

## Baseline behavior retained

One-line iteration, complete logging, acceptance criteria, and selects-only edit access remain required.

## Behavior changed

The attempt cap becomes exact, every provider call becomes recoverable, and cost/authorization evidence is part of the transaction rather than chat memory.

## Acceptance checks

- The audit rejects missing or duplicate attempt numbers and any attempt above 15.
- Attempts 02–14 identify exactly one changed line or variable and their predecessor.
- Attempt 15 requires an allowed structural action and a successor revision or new shot IDs.
- A receipt missing any required identity, model, schema, parameter, reference, prediction, time, cost, output, or verdict field fails.
- An accepted take has a verified output digest and a final path under `selects/`; raw generations never enter edit.
- Tests exercise interrupted polling and retry-state rules without creating a paid task.

## Risks

Observed charge may arrive later than the media result. Such a receipt remains incomplete, not fabricated as zero. Explicit billable authorization remains per run and cannot be inferred from this standing workflow decision.

## Rollback

Supersede this record with another append-only receipt contract. Preserve every existing receipt and generation-log entry.

## Implementation evidence

The generation gate now validates digest-bound run plans, live qualified Atlas model/schema evidence, fresh preflight and billable authorization, submit intents, prediction IDs, terminal receipts, costs, outputs, and selects. A project-wide attempt inventory enforces canonical attempts 01–15, exact one-variable transitions, create-once receipts, global prediction-ID uniqueness, orphan-task resume behavior, and the required structural successor after attempt 15.

## Verification evidence

On 2026-08-24, the 88-test suite passed retry, interrupted polling, orphan intent, duplicate prediction, stale authorization, stale route/schema, forged parameter, receipt binding, attempt-16, and structural-successor cases without submitting a provider task or incurring a charge.

## Supersedes

None.
