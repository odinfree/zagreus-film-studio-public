---
name: zagreus-production-gate
description: Enforce the governed Zagreus Film Studio overlay before initializing a film, compiling a shot, submitting generation, selecting a take, or completing edit, cleanup, color, sound, subtitle, master, delivery, and archive exits. Use automatically in a Zagreus workspace alongside the seven core film skills.
---

# Zagreus Production Gate

Use this overlay with—not instead of—the seven baseline skills:

`setup → studio-init → film-breakdown → reference-board → asset-passport → stress-test → shot-prompt`

The baseline skills author and review the film. This overlay makes their missing approval, hash, receipt, rights, and finishing boundaries fail closed.

## Start from governed state

1. Locate the studio repository root.
2. Read `AGENTS.md` or `CLAUDE.md`.
3. Read `.storm/active-baseline`, its manifest, `docs/governance/article-baseline-v1.0.md`, and every verified decision affecting the current stage.
4. Read `docs/production-contract.md` and the production project's `docs/README` when present.
5. Preserve the seven core skill snapshots. Implement an approved local extension through this overlay; never silently edit the baseline skill files.

If `docs/project.json` is absent, the production is uninitialized. Ask only for the project name if the owner has not supplied it, then run from the repository root:

```sh
python3 scripts/init-project.py --name "<owner-supplied project name>" .
python3 scripts/audit-production.py . --gate scaffold
```

The initializer preserves populated files and stops on an incompatible collision. It does not generate or upload media.

## Preserve the three folder laws

Apply these to every agent and stage:

1. Only `/selects/` is visible to the edit.
2. Nobody but the prompt engineer enters `/generations/`.
3. Reference files are never renamed; a new version is a new file.

Never move a raw attempt into edit. Never overwrite a locked reference or historical receipt.

## Mirror approvals explicitly

Markdown is the human review surface. JSON and JSONL are machine-readable mirrors.

- Do not infer approval, consent, clearance, or a stage exit.
- Record the source Markdown path and SHA-256 where the artifact contract requires it.
- If the records disagree, stop and ask for a written resolution; do not select whichever value would pass.
- A verbal decision becomes active only after it is written and mirrored.

See [artifact-contract.md](references/artifact-contract.md) for required fields and paths.

## Gate a shot before prompt compilation

Run:

```sh
python3 scripts/audit-production.py . --gate prompt --shot <shot-id>
```

`READY` requires all of the following:

- the shot card is written as `approved` and still matches its source record;
- it contains exactly the three baseline lanes and 22 fields;
- it names one primary action, an explicit duration mode, asset tags, voice tags, required boards, and applicable bans;
- its `text_task_ids` exactly match the approved, hash-bound `docs/text-tasks.md` / `docs/text-tasks.json` mirror for that scene and shot;
- every relevant asset board and every required style board is `approved`;
- every active reference states both what it controls and what it must not influence;
- every applicable ban has a positive observable condition;
- each asset tag has exactly one active locked version;
- passport, stress-test, source, and reference hashes match;
- a character passed 10/10; a location or prop passed every declared matrix row plus written approval;
- every visible figure has task-linked breath, gaze, posture, balance, or reaction behavior;
- every camera move names its path, the event it reveals or follows, and its stop;
- dialogue/reference voice tags resolve to complete authorized locked voice passports.

`revise` and `rejected` boards do not pass merely because a decision exists.

## Use one explicit duration mode

### Atomic

- Default and normally 10 seconds.
- One primary action.
- 10–15 seconds.
- Discrete changes use 0.3–0.8-second micro-beats.

### One-shot 30

- Mode name: `one-shot-30`.
- Exactly 30 seconds.
- One continuous primary action or objective.
- Exact stages: 0–6 establish, 6–14 build, 14–24 turn, 24–30 resolve.
- Each stage contains one primary visible change and one verifiable end state.

Do not convert a multi-action sequence into the 30-second mode just to avoid splitting it.

## Separate human sheets from model inputs

A neutral-grey turnaround contact sheet can remain the human approval record. Do not use a character collage as an identity input. Supply separate versioned face, full-body, and other required view files, each with its own role, forbidden influence, rights ID, and digest.

Never regenerate a locked reference to repair motion. Change the motion line. A different reference creates a new version and reruns affected gates.

## Compile without losing the fifteen blocks

The fixed fifteen-block prompt is authoritative. A Universal three-bucket view or Seedance request is derived transport.

Before compilation, create exactly one immutable `prompts/snapshots/<shot-id>-r<revision>.json`. It embeds the approved visual bible and rights ledger, selected locked asset registry/passport/stress-test state, and selected locked voice-passport state. Every embedded JSON value has a canonical digest and retains its source path/byte digest. Never overwrite the path with different bytes. A change to the shot-relevant style lock, required boards, applicable bans, reachable rights rows, or selected asset/voice state requires a new shot revision; unrelated state for another shot does not.

Before generation, write a versioned compiled artifact that includes:

- the fifteen canonical blocks exactly once and in order;
- the source shot-card hash;
- the exact governance-snapshot path/hash;
- exact locked asset/passport/reference/style hashes;
- individual reference bindings;
- applicable positive ban conditions;
- a map from every canonical block to the provider destination;
- provider-specific additions separately;
- exact canonical and compiled prompt digests.

Render every block with the exact deterministic syntax defined in the artifact contract. Do not add explanatory or provider prose inside a canonical block. Bind every selected voice passport by path and digest alongside the asset locks.

Never silently drop, reorder, merge, or paraphrase canonical content to fit a provider. Stop for an approved split or simplification.

Run:

```sh
python3 scripts/audit-production.py . --gate generation --shot <shot-id>
```

This is a local preflight only. `READY` is not billable authorization.

## Direct the face, protect the words, state the restraint

DR-0071 governs every sentence-timed atomic dialogue shot card approved at or after `2026-09-02T19:48:03Z`. `scripts/template_law.py` is the single implementation; the prompt and generation gates apply it, and every governed prepare wrapper calls `template_law.all_complaints(card, prompt_text)` in its static validation and stops on any complaint.

- Face per beat. Every micro-beat carries a `face` direction naming at least two of brow, gaze, mouth, jaw and breath. Block 08 or block 12 carries each direction verbatim. A held pose, deadpan or stillness lives in the brows, lids, cheeks and breath while the lips keep shaping every word.
- Protected words. The card declares `protected_words`. Every spoken domain token is protected; brand and platform words are protected by the author's judgement under the owner's script lock. Exactly one micro-beat claims each protected word through `protected_word` and states `still_margin_seconds` of at least 0.15 seconds before and after, with at least 0.4 seconds of body between them. Move time, never words.
- Restraint clause. Block 15 carries exactly one `Restraint clause:` stating the body ceiling, the camera ceiling and the expression ceiling in positive constructions. There is still no negative-prompt block.

Cards approved before the effective instant are historical and receive no new complaints. Character-specific doctrine lives in private production documents.

## Keep the billable boundary explicit

Before any external upload or provider submission:

1. Resolve the live Atlas catalog and exact Seedance schemas read-only through the governed latest-stable-compatible resolver. Save only Atlas-hosted HTTPS source URLs, retrieval method/time, raw catalog IDs, the resolver path/digest, every complete family that passed the full capability floor, the selected version and exact T2V/I2V/R2V triplet, route constraints, and file digests in the attempt directory.
2. Fail closed unless the planned model is the selected ID for the compiled generation mode. Validate every parameter against the captured exact type and constraints, then independently require the approved shot duration, native `1080p`, a route-compatible ratio, an integer seed, and native audio for dialogue or voice shots.
3. Capture the pricing calculation for exactly one run and bind it to the model, canonical parameter digest, estimate, currency, and time.
4. Write `submit-plan.json` with provider `atlas-cloud`, route `atlas-rest`, the exact resolver-selected model, prompt hash, the compiled prompt's identical governance-snapshot path/hash, parameters/hash, reference pack/hash, asset/voice locks, and evidence paths/hashes. Bind the exact predecessor, submission reason, canonical change, retry decision or structural successor where applicable. Also capture the generated-output provider-license terms, upload permission, expiry, evidence path/hash under `docs/rights/`, and archive-suitability verdict before submission. The snapshot and rights evidence cannot postdate the plan.
5. State that the current creative profile is `schema-verified / creative behavior unmeasured` unless paid probes were actually completed and recorded.
6. Run the generation gate immediately before authorization and again immediately before submission. The plan and every catalog/schema/cost record must be no more than 24 hours old at each event. Obtain a fresh `authorization.json` that approves the exact submit-plan digest, one run, currency, and maximum cost.

Current preflight verifies the governed resolver file's live bytes. Historical receipts retain their digest-bound captured resolver provenance, so a later governed resolver upgrade does not rewrite or invalidate completed transaction history.

A standing workflow decision, “continue,” “fix the gaps,” or permission for a previous run does not authorize the next billable task.

Begin a production batch with one representative shot. Fan out only after its quality gate passes.

## Make generation recoverable

- Number attempts 01–15 per shot revision; never create attempt 16.
- Inventory every attempt directory and its plan, authorization, intent, and receipt. Never ignore an orphan packet.
- An active digest-bound intent with no receipt is a resume state for its prediction ID and returns `INCOMPLETE`; it never permits a new plan or task.
- A rejected terminal receipt without the exact next-attempt plan is `INCOMPLETE`. The next plan must name the actual predecessor and bind its submission reason and exact change before authorization.
- Attempts 02–14 change one controlled line or variable and retain unrelated prompt bytes and transaction invariants.
- Attempt 15 requires `split-shot`, `remove-action`, or `change-angle`, plus a successor revision or new shot IDs.
- Record the prediction ID immediately after submission.
- Persist it in a digest-bound `submit-intent.json` before normal polling proceeds.
- Poll the same ID through active states. An interrupted poll resumes; it does not retry.
- Only a terminal failure plus explicit retry authority creates another task. The retry plan retains prompt and parameters and binds the failed prediction plus a decision recorded after failure and before planning.
- Treat prediction IDs as project-global across active intents and receipts. Reuse is a failure even if neither packet has a completed receipt yet.
- Write one immutable receipt carrying the same governance-snapshot path/hash and attempt-transition fields as its compiled prompt and plan, and append its path/hash to the sequence- and hash-chained `docs/generation-log.jsonl`; never rewrite earlier production entries. The snapshot capture time cannot postdate submission.
- A successful terminal task has hashed outputs. A failed, timed-out, or canceled task has no claimed output and records a concrete failure code/reason.
- Each successful output carries a canonical source ID plus provider, route, model, prediction ID, output index, and the exact generated-output rights packet from the plan. Output metadata cannot self-authorize missing provider-license evidence.
- If a charge is not yet observable, record `pending` with a reason. Never invent zero.

An accepted output receives a versioned path under `selects/` only after the reference, artifact, camera, lip-sync, and neighboring-cut checks pass.

## Gate rights and voices

Unknown, expired, revoked, or out-of-scope permission blocks upload and generation.

Distinguish source-input rights from generated-output rights. Before submission, store the output provider-license terms and hash-bound evidence under `docs/rights/`; require allowed external use, an unexpired term, and `archive_suitable: true`. Archive this evidence with every receipt-backed generated asset.

A performer-derived voice needs consent evidence, allowed project/models/providers/media/territory/term, prohibited uses, revocation process, pronunciation guide, reference-audio transcript/language/hash, influence boundaries, handoff binding, and QA. `authorized` rights and `locked` technical identity are distinct. Built-in voices record the provider license and intended role instead of invented performer consent.

Do not generate a pronunciation sample during static verification.

## Preserve human finishing ownership

The overlay checks evidence; it does not perform or approve human edit, cleanup, color, sound, subtitle, master, delivery, or archive work.

Every completed stage consumes a hash-bound output from each prerequisite. The breakdown exit outputs both approved text-task records. Delivery requires both master and subtitle exits, and every delivered video records aspect ratio and positive duration alongside its other exact technical fields. Before archive, write the finalized through-delivery ledger snapshot required by the artifact contract; include both text-task records, every shot-revision governance snapshot under the existing `final-prompts` archive group, and all generated-output provider-license evidence under `rights-evidence`. Never try to include the live self-referential archive record inside its own manifest.

For a written exit, run:

```sh
python3 scripts/audit-production.py . --gate stage-exit --stage <stage> --scope <scene-or-film>
```

Keep the source cadence when dependencies permit: shot-list scene N+1, generate scene N, and edit scene N-1.

See [finishing-exits.md](references/finishing-exits.md) for the minimum checklists.

## Report honestly

Always report:

- requested gate and verdict;
- exact missing or invalid evidence;
- files changed, if any;
- whether any network, upload, billable, publishing, or deletion action occurred;
- the next in-scope action.

Do not call an initialized scaffold production-ready, a compiled prompt generated, a completed provider task selected, an encode cleared, or one archive copy durable.
