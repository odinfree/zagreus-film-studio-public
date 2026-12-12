# Zagreus production contract

This is the governed overlay for BL-0001. It closes the audited operational gaps without changing the seven upstream skill snapshots. The source skills still run in this order:

`setup → studio-init → film-breakdown → reference-board → asset-passport → stress-test → shot-prompt`

The overlay initializes companion records, checks gates, binds provider transactions to receipts, and carries the project through human finishing. Human-readable Markdown is the review surface. JSON and JSONL are explicit machine-readable mirrors; they never create or infer approval.

## Public commands

Initialize an existing checkout after the owner supplies the real project name:

```sh
python3 scripts/init-project.py --name "Project name" .
```

Check the scaffold or a production gate:

```sh
python3 scripts/audit-production.py . --gate scaffold
python3 scripts/audit-production.py . --gate prompt --shot SC001-SH001
python3 scripts/audit-production.py . --gate generation --shot SC001-SH001
python3 scripts/audit-production.py . --gate stage-exit --stage edit --scope SC001
```

Run the complete studio control-plane audit, validate a split v2 transaction,
or preflight an exact publication packet:

```sh
python3 scripts/audit-studio.py --profile full
python3 scripts/audit-transaction.py --gate transaction --receipt <transaction-receipt.json>
python3 scripts/audit-transaction.py --gate select --receipt <receipt> --review <review-decision> --promotion <select-promotion>
python3 scripts/audit-publication.py --root . --approval <publication-approval.json>
```

Verdicts are distinct:

- `READY` / exit 0 — the requested local gate passes.
- `FAIL` / exit 1 — an invalid, contradictory, unsafe, or falsely completed state exists.
- `INCOMPLETE` / exit 2 — required work or evidence is not present yet.

The auditor is read-only. It has no network, upload, generation, payment, publishing, or deletion path.

## End-to-end sequence

1. **Initialize.** Create the baseline folder tree, voice/reference extensions, machine mirrors, stage-exit ledger, and delivery/archive templates. Keep the three folder laws in `docs/README`.
2. **Break down the film.** Complete the scene table and one 22-field card per shot. Dialogue stays verbatim. Required in-frame text moves to the human-reviewed `docs/text-tasks.md` and its hash-bound `docs/text-tasks.json` mirror for post. Every task has a stable ID, exact text, scene/shot binding, placement, and edit/cleanup/subtitle destination; each shot card lists exactly its task IDs. The breakdown exit consumes both files.
3. **Approve references.** Build one asset board per tag and all seven style boards. Each reference states what it controls and what it must not influence. Record provenance and upload permission.
4. **Lock the visual bible.** Only `approved` relevant boards pass. `revise` and `rejected` remain useful decisions but close the affected shot. Attach every anti-reference to a specific ban and a positive observable condition. Lock one source-backed style paragraph if used.
5. **Passport assets.** Keep state variants as separate tags. A human-review contact sheet may show multiple angles, but model inputs for a person use separate face, full-body, and needed view files. Hash every input.
6. **Stress-test and register.** Characters require 10/10. Locations and props require every declared matrix row plus written approval. One tag may have only one active locked version; supersede the previous version before activating another.
7. **Approve the shot card.** Name the exact mode, asset tags, voice tags, required boards, and applicable bans. The approval sits outside the fixed 22 fields.
8. **Capture the revision governance snapshot.** Before compilation, create exactly one immutable `prompts/snapshots/<shot-id>-r<revision>.json`. It embeds the approved visual bible and rights ledger plus the selected locked asset registry/passport/stress-test and voice-passport state, with source-byte and canonical embedded-value hashes. Never overwrite it with different bytes. A change to the shot-relevant style lock, required boards, applicable bans, reachable rights rows, or selected asset/voice state requires a new shot revision; an unrelated board or rights row does not stale the shot.
9. **Compile the prompt.** Preserve the canonical fifteen blocks in fixed order and exact deterministic rendering. Bind each asset, voice, and reference individually. Store the shot-card, governance-snapshot, passport, reference, style, canonical prompt, compile-map, and compiled-prompt hashes. A provider compiler may translate only through a later verified mapping decision; it cannot silently omit, reorder, add, or paraphrase content.
10. **Create the non-billable run plan.** Capture live Atlas-hosted HTTPS catalog, exact model schema, and pricing evidence under the prescribed attempt directory. Bind the catalog to the governed resolver path and digest; retain the raw catalog IDs, every resolver-qualified complete canonical T2V/I2V/R2V family and capability-floor verdict, and the resolver-selected version and triplet. Write `submit-plan.json` for one run, binding the governed Atlas provider and route, the selected model for the compiled generation mode, prompt, governance snapshot, exact typed parameters and digest, reference-pack digest, asset/voice locks, evidence digests, cost, and currency. The plan also binds its predecessor, submission reason, exact change, retry decision or structural successor where applicable, and a generated-output provider-license packet whose evidence lives under `docs/rights/`. Evidence and the plan must be no more than 24 hours old at preflight, billable authorization, and provider submission; the snapshot cannot postdate the plan.
11. **Pass the local generation gate.** Validate the compiled prompt, current-state snapshot, current governed resolver bytes, selected compatible family, route/schema constraints, shot duration, native 1080p, route-compatible ratio, integer seed, and required native audio without submitting anything. The current creative profile remains `schema-verified / creative behavior unmeasured` until separately authorized probes are recorded.
12. **Obtain billable authorization.** A standing workflow decision, “continue,” or “fix the gaps” is not permission to submit. First preserve the direct owner's closed, versioned authorization-source record under `docs/transactions/authorizations/<transaction-id>/`, including its durable source channel and record ID, owner identity and statement, decision time, exact transaction and plan digest, one-run ceiling, currency and narrow grants. The attempt-local split v2 `authorization.json` must hash-bind that source and mirror the same transaction, plan, ceiling, currency and grants exactly. Controlled non-symlink paths, source-before-authorization-before-submission chronology and future-date rejection are mandatory. Authorization and source IDs are transaction-prefixed, and the source ID plus channel/durable-record pair are each repository-globally unique, so one durable owner decision cannot authorize another plan or transaction. No owner source means no paid authority.
13. **Submit and recover.** Create `submit-request-intent.json` exclusively before the HTTP call. Once that marker exists, missing prediction identity is `INDETERMINATE`, never permission to submit again. Persist the returned prediction ID in a digest-bound `submit-intent.json`, then poll that same ID through active states and resume it after interruption. Either exact terminal filename, current `transaction-receipt.json` or retained legacy `receipt.json`, closes the attempt to resubmission. A retry needs a terminal failure and a new explicit decision. Canonical event appends serialize processes with a POSIX lock held across chain loading, digest creation, atomic replacement and fsync. Provider capabilities stay in a protected local store and never enter Git authority records.
14. **Finalize the transaction.** Store one immutable v2 provider transaction receipt per attempt and append its digest to the canonical event chain. The receipt contains provider facts, costs, outputs, provenance and rights only. Its top level and nested status, cost, output, provenance and rights records have canonical closed shapes; undeclared fields fail. Every successful output is a unique, non-symlinked file inside that same attempt directory and binds a unique provider/route/model/prediction/output-index source ID plus active exact rights evidence. Successful receipts set `failure` to null. Failed or canceled receipts bind a nonempty `{code, reason}` record, carry no outputs, and can never enter select. Provider-specific submit-plan fields remain open, but the receipt must agree with the plan's provider, route, model, currency and estimated cost. A settled observed charge cannot exceed the separately authorized maximum. None of these checks authorizes spend.
15. **Review and promote separately.** First retain a direct, immutable owner-decision source that binds the immutable receipt, exact output, complete review manifest, owner identity, decision time, exact select decision and intended select path. Then write a versioned human review decision with explicit applicability and evidence kinds for reference match, artifacts, camera, dialogue, accent, lip-sync and neighboring cut. Dialogue, accent and lip-sync require the owner to play the exact native video; stills, transcripts, ASR, waveforms and extracted audio remain supporting evidence only. Review and promotion paths must remain non-symlinked, versioned records under `docs/reviews/`, and undeclared record or check fields fail. An accepted decision can authorize only a separate select-promotion receipt bound to the same owner source. The promotion binds identical source/select bytes under the owner-approved versioned `selects/` path. Review and promotion never rewrite the transaction receipt and never grant publication.
16. **Finish with written exits.** Edit only from receipt- and promotion-backed selects. Every downstream exit consumes a hash-bound output from each prerequisite. Complete cleanup, color, sound, subtitles, master, delivery, and archive checklists with exact paths, specifications, approvals, analyzer evidence and SHA-256 digests.
17. **Authorize publication separately.** Delivery and archive do not authorize a post. First create a non-authorizing scope that binds the exact final video, subtitles or burned-caption render, thumbnail, canonical governed delivery/QC record, platform, account, destination, action, complete copy and active scoped clearance evidence. Then preserve a separate immutable owner-authorization source and record the owner's expiring, single-use decision bound to both that source and the exact scope bytes/digest. Any byte, copy, destination, account or clearance change invalidates that authority. A later publication receipt consumes the decision once by binding the full chain and one sanitized, hash-bound platform-response record with an HTTPS external URL; it never authorizes a repost.

When dependencies permit, use the source cadence: shot-list scene N+1, generate scene N, and edit scene N-1.

## Shot duration modes

### `atomic`

- Default mode and 10-second working habit.
- Exactly one primary action.
- Duration is 10–15 seconds.
- Discrete action changes use 0.3–0.8-second micro-beats.

### `one-shot-30`

- Explicit opt-in; exactly 30 seconds.
- One continuous primary action or objective, not four unrelated actions.
- Exact stages: 0–6 establish, 6–14 build, 14–24 turn, 24–30 resolve.
- Each stage has one primary visible change and a verifiable end state.

Every camera move names its physical path, the event it reveals or follows, and its stopping state. Every visible figure receives appropriate task-linked breath, gaze, posture, balance, or reaction. This resolves the frozen-figure issue positively; there is no standing negative-prompt block.

## Performance template law

DR-0071 applies to every sentence-timed atomic dialogue shot card approved at
or after `2026-09-02T19:48:03Z`. `scripts/template_law.py` implements it;
`audit-production.py` applies the card checks inside the prompt and
generation gates, and every governed prepare wrapper calls
`template_law.all_complaints(card, prompt_text)` before compilation.

- Every micro-beat carries a `face` direction naming at least two of brow,
  gaze, mouth, jaw and breath, and the compiled prompt carries it verbatim in
  block 08 or block 12. Stillness lives in the brows, lids, cheeks and breath
  while the lips keep shaping every word.
- The card declares `protected_words`. Every spoken domain token is
  protected. Exactly one micro-beat claims each protected word and states
  `still_margin_seconds` of at least 0.15 seconds before and after, with at
  least 0.4 seconds of body between them. Dialogue stays verbatim.
- Block 15 carries exactly one `Restraint clause:` stating the body, camera
  and expression ceilings positively. No negative-prompt block exists.

Cards approved before the effective instant are historical and receive no new
complaints. Character-specific doctrine lives in private production documents
that are not part of this public copy.

## Lock and reference rules

- A shot card must be written as `approved`.
- Every relevant asset board and all seven relevant style categories must be written as `approved`.
- Every asset tag resolves to exactly one locked version.
- Passport, stress-test, reference, shot-card, governance-snapshot, style, compiled-prompt, receipt, output, delivery, and archive digests must match.
- The compiled prompt, every run plan, and every receipt for one shot revision carry the identical immutable governance-snapshot path/hash.
- Never rename or overwrite a locked reference. Fix motion in the motion prompt. A different reference is a new version and requires affected tests again.
- Every reference has a non-empty control role and forbidden-influence boundary.
- Contact sheets are human-review evidence, not character identity inputs.
- Provider limits never justify silent omission. Split or simplify through a written decision.

## Attempt and receipt rules

- Attempts are `01` through `15` per shot revision; there is no attempt 16.
- Every attempt packet on disk is inventoried. An authorization or intent without a plan fails; an active intent without a receipt returns `INCOMPLETE` with the prediction ID to resume; a rejected terminal receipt without the correct next plan returns `INCOMPLETE`.
- Every plan names its predecessor, submission reason, and exact canonical change before authorization. Attempts 02–14 change one controlled prompt line or provider variable and preserve unrelated fields. A provider retry instead preserves prompt and parameters and carries an explicit decision bound to the failed prediction between failure and planning.
- Attempt 15 requires one structural action: split the shot, remove an action, or change the angle. It creates a successor revision or new shot IDs; the old revision closes.
- A v2 transaction receipt records the exact governance-snapshot, run-plan, authorization and submit-intent digests, model ID, execution route, captured schema and pricing evidence, full parameters, references and hashes, asset/voice locks, prediction ID, status history, timestamps, observed charge or a truthful pending reason, outputs and hashes, and exact plan-bound change/retry/successor fields. Quality verdicts and select paths belong only to later review and promotion records.
- Successful terminal tasks require real hashed outputs. Failed, timed-out, and canceled tasks require an empty output list plus a concrete failure code/reason and cannot be accepted.
- Every successful output records exact generated-asset provenance and repeats the plan's provider-license rights packet. Provider-license evidence must predate the event, permit the governed external workflow, remain unexpired, and be archive-suitable.
- Every v2 transaction receipt on disk appears exactly once in the sequence- and hash-chained production log. Prediction IDs are project-global and never reused across request intents, active intents or receipts.
- An interrupted poll resumes the same prediction. Only terminal failure plus explicit retry authority can create another provider task.
- Test one representative paid shot before any fan-out. Paid calibration and production remain separately authorized actions.
- Earlier one-off runners and the upstream direct Atlas adapters are retired submission paths. They may report already-completed artifacts but cannot create another provider task. Until a separately verified manifest-driven executor uses the shared create-once state machine, protected capability store, v2 receipt, canonical event log, active exact rights and fresh plan-bound owner authorization, paid execution remains fail-closed.

## Rights and voice

Every externally processed source has a rights-ledger entry covering source, rights holder, basis, permitted use, upload permission, restrictions, expiry, evidence, and digest. Unknown or expired permission blocks upload.

Generated output rights are a separate pre-submit record. `submit-plan.json` captures the project/provider/model, rights holder, provider-license basis and terms reference, permitted use, external-upload status, restrictions, expiry, evidence time/path/hash under `docs/rights/`, and archive-suitability verdict. Each output repeats this exact record inside transaction-bound provenance; self-consistent output metadata cannot grant rights absent the planned evidence.

A performer-derived voice passport additionally records consent, purpose, allowed models/providers, territory, term, prohibited uses, revocation process, pronunciation guide, reference-audio transcript/language/hash, allowed transformations, handoff binding, and QA. `authorized` rights and `locked` technical identity are separate gates. Built-in voices record the provider license and role instead of invented performer consent.

## Dialogue-performance calibration

For short-form generated speech, the studio keeps a private tactics note; the
rules that bind every run are these. Comparable native-audio runs keep one exact
fictional voice block and change only the declared performance variable. Budget
the exact words inside the model window, separate short cues with timed silent
physical actions, stop mouth motion during each pause, and preserve breath,
scene-appropriate room tone and residual air without music or studio polish.

Prompt timings are targets, not evidence. Review the returned artifact with
normalized word-order checks, ASR timing, measured silence, frames through each
intended gap and a visual comparison against the predecessor. The owner must
play the exact native video before approving accent, inflection, breath, room
tone or fine lip sync. A speaking improvement never inherits a visual pass.

If native dialogue remains unusable, an audio-reference route is a separate
governed revision with an approved fictional voice candidate, rights evidence,
exact audio-input bytes and duration, current schema and cost evidence, fresh
execution authority and a new review. Never silently replace the native track,
clone a real person's voice or prompt a recognizable-person imitation.

## Human finishing exits

- **Edit:** inputs are accepted selects only; trim unstable edges, approve pacing, and check continuity.
- **Cleanup:** version repairs, preserve identity/story state, and review artifacts shot by shot. Under DR-0019, AI-mark tooling defaults to read-only identification. Removal requires source ownership, an immutable original and hash, current terms/disclosure review, exact written authorization, a new output path, before/after provenance and human QC. Third-party marks, required disclosures, in-place overwrite and invisible/diffusion removal are prohibited.
- **Color:** balance neighboring shots before the creative grade; record color space, viewing transform, and legal-level check.
- **Sound:** clean dialogue, rebuild effects, verify music/voice rights, and record format plus measured loudness.
- **Subtitles:** verify verbatim text, spelling, timing, speaker attribution, safe areas, accessibility, language, and format. When using the DR-0018 Claude-to-SRT/PyCaps path, timings come from local Whisper analysis of the final audio; Claude may correct text and cue structure without inventing times; the reviewed SRT is rendered with the exact PyCaps fork revision pinned in `tooling/third-party/pycaps.json`.
- **Master/delivery:** disposition DCP, ProRes archive master, platform encodes, and subtitles as required, delivered, or owner-approved not applicable. Delivery consumes both the master and subtitle exits. Every delivered video records exactly container, video codec, resolution, aspect ratio, frame rate, positive duration in seconds, color space, and audio format; subtitles record format, language, and encoding. Record file sizes, playback/QC, and hashes.
- **Archive:** snapshot the stage ledger exactly through delivery at `docs/stage-exits/finalized-through-delivery.json`, then include that detached snapshot, both text-task records, shot cards, every revision governance snapshot, compiled prompts, run plans, evidence, authorization/intent/receipts, registry, passports, all references, source and generated-output rights/consent/storage evidence, selects, project files, subtitles, and masters. Verify an exact checksum manifest and two independently readable owner-approved storage locations. The live archive record stays outside its own manifest to avoid a hash cycle. No external storage service or upload is selected by this contract.
- **Publication:** run `audit-publication.py` only after finishing and clearance. Delivery, archive, select, voice approval and subtitle approval are inputs, not publication authority. Execution remains external and requires separate current authorization.

An encode or successful model response alone never completes a human finishing exit.

## Machine-readable artifacts

- `docs/project.json`
- `docs/text-tasks.md`
- `docs/text-tasks.json`
- `docs/visual-bible.json`
- `docs/registry.json`
- `docs/rights-ledger.json`
- `docs/generation-log.jsonl`
- `docs/current-state.json`
- `docs/transactions/authorizations/<transaction-id>/owner-paid-authorization-source-v<version>.json`
- `docs/stage-exits.json`
- `prompts/shot-cards/<shot-id>-r<revision>.json`
- `prompts/snapshots/<shot-id>-r<revision>.json`
- `prompts/compiled/<shot-id>-r<revision>-v<version>.json`
- `assets/<type>/<tag>/<version>/passport.json`
- `assets/<type>/<tag>/<version>/stress-test.json`
- `generations/<shot-id>/r<revision>/attempt-<attempt>/submit-plan.json`
- `generations/<shot-id>/r<revision>/attempt-<attempt>/authorization.json`
- `generations/<shot-id>/r<revision>/attempt-<attempt>/submit-intent.json`
- `generations/<shot-id>/r<revision>/attempt-<attempt>/transaction-receipt.json`
- `docs/reviews/<transaction-id>/owner-decision-source-v<version>.json`
- `docs/reviews/<transaction-id>/review-decision-v<version>.json`
- `docs/reviews/<transaction-id>/select-promotion-v<version>.json`
- `docs/publication/approval-v<version>.json`
- `docs/publication/owner-authorization-source-v<version>.json`
- `docs/publication/owner-decision-v<version>.json`
- `docs/rights/publication-clearance-v<version>.json`
- `docs/publication/platform-response-v<version>.json`
- `docs/publication/publication-receipt-v<version>.json`
- `master/delivery-manifest.json`
- `master/archive-manifest.json`

Earlier versions, governance snapshots, transaction receipts, human decisions,
promotions and publication receipts are append-only evidence. The audit reports
divergence; it never rewrites them to make a gate pass. Receipt schema v1 is
retained only inside prior production fixtures; new governed transactions use the split v2 contract.
