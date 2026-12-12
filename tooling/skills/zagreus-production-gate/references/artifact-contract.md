# Machine-readable artifact contract

Use schema version 1 until a verified decision changes it. All paths are project-relative, must stay inside the root, and pair with SHA-256 when they identify locked or attempted bytes.

## Visual bible

`docs/visual-bible.json` mirrors `docs/bible.md` and contains:

- source Markdown path/hash;
- seven style categories;
- one approved non-empty locked style paragraph, approval, sources, and hash before a shot can pass;
- boards with stable ID, kind, asset tag or style category, applicable shots, decision, reviewer/time, and references;
- references with stable ID, path/hash, kind, control role, forbidden-influence boundary, and rights ID;
- bans with stable ID, applicability, forbidden property, positive condition, and source reference.

Only relevant `approved` boards pass. Lead-character boards target 10–20 supplied references, key locations 8–15, and props 3–5.

## Registry and passports

`docs/registry.json` mirrors `docs/registry.md`. Each asset row contains exact tag, type, version, status, board ID, passport path/hash, stress-test path/hash, model-input references, and scenes.

At most one row per exact tag is actively `locked`. A new active version requires the prior row to be `superseded` in writing.

Passports live under `assets/<type>/<tag>/<version>/passport.json` and contain the exhaustive descriptor plus its hash, a source-review record, separately versioned model inputs, and approval. Character contact sheets are human-review-only.

Stress tests live beside passports. Characters record 10 trials and 10 passes. Locations and props record the complete required matrix, all passing results, and written approval.

## Text-task mirror

`docs/text-tasks.md` is the human review surface. Its exact machine mirror, `docs/text-tasks.json`, contains only `schema_version`, source Markdown path/hash, status, reviewer/time, and `tasks`. Each task has exactly a stable `task_id`, `scene_id`, `shot_id`, `exact_text`, `placement`, and `post_stage` (`edit`, `cleanup`, or `subtitles`). The Markdown contains exactly one `TextTask <canonical JSON>` line for every machine task, and an approved mirror has exactly one normalized approval line. Every shot card's `text_task_ids` equals the task IDs bound to that shot; an approved empty task list is valid. The breakdown exit outputs both files.

## Shot cards

`prompts/shot-cards/<shot-id>-r<revision>.json` contains:

- source Markdown path/hash;
- scene, shot, and revision identifiers;
- exactly 9 identity, 6 direction, and 7 camera/edit fields;
- approval outside those 22 fields;
- duration mode, duration, one primary action, and action count;
- required four stages for `one-shot-30`;
- camera path/event/stop;
- positive living behavior for every visible figure;
- exact asset/voice tags, board IDs, and ban IDs.

## Revision governance snapshots

Before compilation, write exactly one immutable `prompts/snapshots/<shot-id>-r<revision>.json` with these exact top-level fields:

- `schema_version`, `shot_id`, `shot_revision`, and `captured_at`;
- `visual_bible` and `rights_ledger` artifact records;
- `assets`, containing exactly the shot's selected locked asset states;
- `voices`, containing exactly the shot's selected locked voice passports.

Every JSON artifact record contains exactly `source_path`, `source_sha256`, `value`, and `value_sha256`. `value` is the complete captured JSON object and `value_sha256` is SHA-256 over its canonical JSON rendering. Each asset snapshot contains exactly `tag`, `version`, `state_variant`, the complete `registry_entry` plus `registry_entry_sha256`, and passport/stress-test artifact records. Each voice snapshot contains exactly `tag`, `version`, and a passport artifact record.

The snapshot is revision-bound, create-once, and append-only. Current preflight compares the shot-relevant projection: style lock, required boards, applicable bans, rights rows reachable from those references and the selected asset/voice inputs, selected locked asset records/passports/stress tests, and selected locked voice passports. An unrelated board or rights row for another shot does not stale the current revision; a relevant change does. Historical receipt verification uses the receipt-bound embedded state instead of substituting current mutable governance files. Its capture time cannot postdate planning or submission.

## Compiled prompts

`prompts/compiled/<shot-id>-r<revision>-v<version>.json` contains:

- source shot-card path/hash;
- immutable governance-snapshot path/hash;
- locked source asset/passport/style hashes;
- exact locked voice-passport paths/hashes when the shot uses a voice;
- canonical blocks 1–15 in order;
- canonical prompt and hash;
- individual reference bindings with roles/boundaries/hashes;
- positive ban conditions;
- a complete block-to-provider map and separated additions;
- compiled prompt and hash;
- no standing negative-prompt block.

Each canonical block uses the deterministic rendering `Canonical <name>: <source values>\nCONTRACT <canonical JSON>`. Extra, reordered, or paraphrased text fails; the provider prompt equals the ordered canonical prompt while model-specific additions remain closed.

## Provider run plan

Before authorization or submission, store this non-billable packet in the prescribed attempt directory:

- `submit-plan.json` — project/scene/shot/revision/attempt identity, run count `1`, governed Atlas provider/route, exact resolver-selected model for the compiled generation mode, compiled-prompt path/hash, the identical governance-snapshot path/hash, full typed parameters and canonical digest, exact reference pack and digest, asset/voice locks, cost/currency, planned time, creative-profile status, `previous_attempt`, `submission_reason`, an exact canonical `change`, optional retry authorization or attempt-15 structural successor fields, and the generated-output rights record defined below;
- `catalog-evidence.json` — captured live read-only Atlas-hosted HTTPS catalog URL/time/method, raw model IDs, governed resolver policy/path/digest, resolver-qualified complete canonical families with the full capability-floor verdict, and selected version plus exact T2V/I2V/R2V triplet;
- `schema-evidence.json` — captured Atlas-hosted HTTPS model schema URL/time/method, exact model ID, allowed and required parameters, and exact type/enum/range constraints for every allowed parameter;
- `calculate-evidence.json` — captured pricing calculation bound to the model, parameter digest, run count, estimate, and currency.

All three evidence records must predate the plan by no more than 24 hours, and both the plan and all three records must still be no more than 24 hours old at generation preflight, billable authorization, and provider submission. Independent governed checks bind duration to the approved shot, require native `1080p`, enforce the route ratio (`adaptive` for I2V), require an integer seed, and enable native audio for dialogue or voice shots. The plan digest is the transaction identity used by authorization, submit intent, and receipt. Attempt 01 is the exact canonical initial plan. Plans 02–14 are either one verified prompt-line/provider-variable change or an authorized provider retry that preserves failed prompt and parameters. Attempt 15 binds one permitted structural action and its successor. Current preflight binds the resolver digest to the live governed file; completed receipts preserve their digest-bound historical resolver provenance across later governed resolver upgrades.

## Generation receipts

Store one immutable receipt at `generations/<shot-id>/r<revision>/attempt-<attempt>/receipt.json`. Required groups are:

- project/scene/shot/revision/attempt identity;
- compiled prompt path/hash and exact changed line;
- the exact previous-attempt, submission-reason, change, retry-authorization, structural-action, and successor fields from the plan;
- exact `submit-plan.json` path/hash, the identical governance-snapshot path/hash, provider, route, model, captured schema path/hash, parameters, references, asset locks, and voice locks;
- estimate/currency/pricing path/hash and `authorization.json`, whose digest binds the exact plan and maximum cost for one run;
- `submit-intent.json` path/hash proving the returned prediction ID was persisted for that exact plan;
- submitted/terminal times and status history;
- observed charge or truthful pending status/reason;
- output paths/hashes and generated-asset provenance for successful terminal tasks, or an empty output list plus concrete failure code/reason for failed, timed-out, or canceled tasks;
- verdict, reviewer/time, acceptance checks, and accepted select path when applicable.

Each successful output provenance object contains exactly the canonical source ID, provider, route, model ID, prediction ID, one-based output index, and the plan's exact generated-output rights object. Append sequence, prior-entry digest, timestamp, shot, revision, attempt, receipt path/hash, verdict, and canonical entry digest to `docs/generation-log.jsonl`. Every attempt packet on disk is inventoried; attempts for one revision are unique and monotonic within 01–15. Authorization/intent without a plan fails. An active intent without a receipt is an explicit resume state. A rejected receipt needs the correct next-attempt plan before that shot can return `READY`. Prediction IDs are unique across active intents and receipts throughout the project.

## Rights and voices

`docs/rights-ledger.json` records source, rightsholder, basis, permitted use, upload permission, restrictions, expiry, and evidence path/hash.

`submit-plan.json.generated_output_rights` records exactly project name, provider, model ID, rights holder, `provider-license-terms` basis, terms reference, permitted use, `allowed` external upload, restrictions, nullable expiry, evidence capture time/path/hash under `docs/rights/`, and `archive_suitable: true`. It is validated at plan, authorization, submission, and provider-completion time and copied without change into each output provenance record.

Voice passports under `assets/voices/` distinguish built-in licensed voices from performer-derived voices. Performer-derived voice fields cover consent, usage scope, territory/term, prohibitions, revocation, pronunciation, audio paths/hashes/transcripts/languages, reference influence boundaries, handoff binding, and QA.

## Stage exits and manifests

`docs/stage-exits.json` holds stage/scope records with status, exact inputs/outputs and hashes, checklist results, unresolved issues, reviewer, decision, and time. Each completed downstream record consumes at least one exact hash-bound output from each prerequisite. Delivery consumes both master and subtitle exits. Before creating the archive manifest, snapshot the exact ledger through delivery at `docs/stage-exits/finalized-through-delivery.json`; the live archive record stays outside that snapshot to avoid a self-referential hash cycle.

`master/delivery-manifest.json` dispositions every applicable deliverable and records specifications, sizes, playback/QC, and hashes. Delivered video specifications contain exactly container, video codec, resolution, aspect ratio, frame rate, positive numeric duration in seconds, color space, and audio format; delivered subtitle specifications contain exactly format, language, and encoding. `master/archive-manifest.json` covers the detached control-plane snapshot, both text-task records, shot cards, every shot-revision governance snapshot, compiled prompts, complete run-plan/receipt JSON, registry, passports, all image/voice references, source rights and consent evidence, every generated-output provider-license evidence file, storage-verification evidence, project files, selects, subtitles, masters, exact checksum manifest, and two verified owner-approved storage locations. Governance snapshots stay in the existing `final-prompts` artifact group.
