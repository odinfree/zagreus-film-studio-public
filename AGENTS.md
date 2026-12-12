# Zagreus Film Studio

## AI film studio

### Image models

- `google/nano-banana-2/edit` — access: API via `ATLASCLOUD_API_KEY`
- `google/nano-banana-2/text-to-image` — access: API via `ATLASCLOUD_API_KEY`
- `google/nano-banana-pro/edit-ultra` — access: API via `ATLASCLOUD_API_KEY`
- `openai/gpt-image-2/edit` — access: API via `ATLASCLOUD_API_KEY`

### Video model

- Primary family policy: latest complete stable-compatible public canonical Seedance family on Atlas Cloud; access: API via `ATLASCLOUD_API_KEY`
- Current verified family (2026-08-23): Seedance 2.5 — `bytedance/seedance-2.5/text-to-video`, `bytedance/seedance-2.5/image-to-video`, and `bytedance/seedance-2.5/reference-to-video`
- Before every Seedance execution, resolve the live Atlas catalog and all three schemas. Select the highest semantic version that passes DR-0004's complete-family and capability checks.
- `latest` is policy, not an Atlas model ID. Never invent a `latest` alias, silently retain an older Seedance version, or accept a stale explicit Seedance override.
- Fail closed before submission if discovery or validation fails. Log the exact resolved model ID and generation parameters for reproducibility.

### Working defaults

- Clip length habit: 10 seconds
- Output folder: the current Zagreus Film Studio repository root, resolved from the checkout; never hardcode a personal home-directory path

## Audio and voice

- `elevenlabs/v3/text-to-speech` — final narration and expressive built-in voices; access: API via `ATLASCLOUD_API_KEY`
- `bytedance/seed-audio-1.0` — recurring character continuity from authorized reference voices; access: API via `ATLASCLOUD_API_KEY`
- Use reference or cloned voices only with explicit performer authorization, and record the permitted usage in the asset passport.

## Zagreus Film Studio governance

- Before film-studio work, read `.storm/active-baseline`, its manifest, `docs/governance/article-baseline-v1.0.md`, and every verified decision affecting the current stage.
- Current policy equals the active baseline plus verified decisions. A later decision overrides earlier policy only when its `Supersedes` field says so.
- Treat baseline manifests and historical decisions as immutable. Never silently update a workflow stage, gate, schema, directory law, core skill, model-routing default, or voice-governance rule.
- Before changing governed behavior, create a decision record with status `approved`. Implement only its scope and mark it `verified` only after its acceptance checks pass.
- If behavior differs from the baseline and no verified decision explains it, stop before modifying governed files, uploading media, or starting paid generation. Report the drift and propose a decision.
- Never weaken the asset lock, one-asset/one-passport rule, verbatim descriptors, separate state variants, one action per clip, one-line prompt iteration, complete attempt logging, or selects-only edit law without an explicitly approved deviation.
- Do not classify an unstarted production stage as drift; report it separately as incomplete.
- Routine production artifacts need no governance decision when they conform to current policy.
- Changing model-routing policy requires a decision. An allowed individual run still requires live schema verification and exact model/parameter logging.
- Never place API keys or other secret values in governance files.

## Production gate overlay

- Keep the seven baseline skills and their order unchanged. For any real production work, also use the `zagreus-production-gate` overlay and read `docs/production-contract.md`.
- If `docs/project.json` is absent, the production is uninitialized. After the owner supplies the project name, run `python3 scripts/init-project.py --name "<name>" .`, then `python3 scripts/audit-production.py . --gate scaffold`.
- Markdown is the human review surface. JSON and JSONL are explicit machine-readable mirrors. Never infer approval, consent, clearance, or a stage exit; a mismatch blocks the gate. In-frame text uses the approved hash-bound `docs/text-tasks.md` / `docs/text-tasks.json` pair and exact shot-card task IDs.
- Before prompt compilation, run `python3 scripts/audit-production.py . --gate prompt --shot <shot-id>`. Before any provider submission, run the `generation` gate for the same shot.
- `READY` is local evidence, not billable authority. Resolve the live Atlas family/schema, show exact run count and estimated cost, and obtain explicit owner authorization before every upload or paid task. Resume an existing prediction ID after interruption; never convert polling into a retry.
- Never use `tooling/skills/seedance-2-5-skill/scripts/generate.mjs` or either direct Atlas provider adapter for a governed production submission. Those immutable upstream executors do not atomically persist prediction IDs or overlay receipts and can auto-resubmit missing-audio outputs. Governed execution stays closed until a receipt-integrated submit/resume command is verified; setting retry counts to zero does not repair the crash window.
- Default shots use `atomic`: one action, 10–15 seconds. `one-shot-30` is explicit, exactly 30 seconds, one continuous primary action, and the exact 0–6 / 6–14 / 14–24 / 24–30 stages with visible end states.
- Every relevant board and shot card must be `approved`; every asset tag must resolve to exactly one locked version with matching passport, stress-test, and reference hashes. Never regenerate or overwrite a locked reference to repair motion.
- The canonical fifteen blocks remain authoritative. Every reference states what it controls and what it must not influence. A provider compiler records a complete lossless mapping and may not silently drop, reorder, merge, or paraphrase canonical content.
- Attempts are 01–15 per shot revision. Every next-attempt plan binds the predecessor, reason, exact change, and any retry decision before submission. Active intents are resume states, not new-run authority; prediction IDs are project-global. Attempt 15 requires a recorded structural simplification and successor revision or new shot IDs; attempt 16 is forbidden. Every attempted provider transaction has an immutable complete receipt.
- Before submission, bind generated-output provider-license evidence under `docs/rights/` to the plan. Every successful output records exact transaction provenance and repeats that rights record; archive the evidence with the asset.
- Reference and cloned voices require a complete authorized locked voice passport. Unknown, expired, revoked, or out-of-scope rights or upload permission block the action.
- Human edit, cleanup, color, sound, subtitles, master, delivery, and archive require written evidenced exits. Delivered video specifications include explicit aspect ratio and duration. The audit checks records; it never substitutes for the responsible human approval.

## Folder laws

Apply the three folder laws everywhere:

1. Only `/selects/` is visible to the edit.
2. Nobody but the prompt engineer enters `/generations/`.
3. Reference files are never renamed; a new version is a new file.
