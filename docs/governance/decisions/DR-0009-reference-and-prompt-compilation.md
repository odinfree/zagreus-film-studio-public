# DR-0009 — Bind reference influence and preserve the canonical prompt through compilation

Status: verified  
Date: 2026-08-24  
Requested by: project owner  
Approved by: project owner through the explicit instruction to fix the audited gaps before starting a real project  
Baseline: BL-0001  
Classification: extends  
Affected clauses: MAC-REF-001, MAC-REF-004, MAC-PASS-004, MAC-PRM-001, MAC-PRM-003, MAC-PRM-004, MAC-PRM-014, MAC-PRM-016  
Affected stages: references, visual-bible lock, asset sheets, shot prompt  
Affected files: `docs/production-contract.md`, `scripts/audit-production.py`, `tooling/skills/zagreus-production-gate/`, project visual bible, passports, and compiled prompts

## Evidence or problem

The core prompt skill omits each reference's forbidden-influence boundary. The passport skill requests a useful human-review turnaround composite, while current Seedance guidance warns that a composite can be interpreted as multiple people. The canonical fifteen blocks, the universal three-bucket spec, and Seedance provider fields have no governed lossless mapping.

## Exact decision

Every supplied reference records both `controls` and `must_not_influence`. Every active model input is bound individually to one subject, object, motion, sound, or style role. Prop ownership and the exact intended output count are explicit where ambiguity is possible.

Keep neutral-grey contact sheets as human approval evidence. For model input, use separately versioned face, full-body, profile/detail, or other needed view files; never use a character turnaround collage as an identity input. Every input path and digest remains attached to its one locked passport version.

The fifteen baseline blocks remain the canonical, authoritative prompt contract in their fixed order. A provider compiler may translate addressing syntax and transport fields into the universal three buckets or Seedance request shape only when it writes a versioned mapping that:

- identifies the source shot card and locked artifact hashes;
- maps every canonical block to its compiled destination;
- records any model-specific addition separately;
- never silently drops, reorders, paraphrases, or merges canonical content;
- stores the exact compiled prompt and its SHA-256 digest.

As an optional reference-board aid, a vision model may analyze only user-supplied, provenance-recorded cinema stills to propose lens, light, palette, texture, and grain observations. No still is uploaded without recorded permission. Only a user-approved, versioned style paragraph becomes locked and reusable.

## Baseline behavior retained

References remain specifications, canonical descriptors remain verbatim, the fifteen-block order remains fixed, and provider execution stays separate from creative specification.

## Behavior changed

Reference leakage boundaries and compilation provenance become explicit and auditable. Human contact sheets and model inputs receive separate roles.

## Acceptance checks

- Every active reference has non-empty `controls` and `must_not_influence` fields.
- Character identity inputs are separate files rather than one turnaround collage.
- Every compiled prompt contains all fifteen block identifiers in canonical order.
- The compile map accounts for every block and records model-specific additions without changing canonical text.
- Shot-card, passport, reference, compiled-prompt, and style-lock digests verify.
- Optional vision analysis cannot pass without provenance, upload permission, and written style approval.

## Risks

Some provider transports have stricter limits than the creative contract. Compilation must fail closed or ask for an approved simplification; it may not silently omit references or prompt blocks.

## Rollback

Supersede this record and keep using the canonical fifteen-block artifact directly. Preserve all compiled mappings and hashes as attempt evidence.

## Implementation evidence

The visual-bible, rights, registry, passport, shot-card, text-task, and compiled-prompt schemas now bind every active reference to a permitted control and a forbidden-influence boundary. Compilation preserves the fifteen canonical blocks in order, records every mapping and model-specific addition, captures a create-once revision snapshot, and carries exact artifact and resolver digests into the run plan and receipt.

## Verification evidence

On 2026-08-24, compilation, reference-boundary, text-task mirror, snapshot chronology, snapshot immutability, and historical-tamper tests passed inside the 88-test suite. The staging audit verified the locked overlay hash and all seven unchanged baseline skills.

## Supersedes

None.
