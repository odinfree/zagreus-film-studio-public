# DR-0011 — Add rights provenance and voice passports

Status: verified  
Date: 2026-08-24  
Requested by: project owner  
Approved by: project owner through the explicit instruction to fix the audited gaps before starting a real project  
Baseline: BL-0001  
Classification: extends  
Affected clauses: MAC-REF-001, MAC-ENG-004, MAC-HUM-003, MAC-DEL-003  
Affected stages: references, asset sheets, generation, sound, delivery  
Affected files: `AGENTS.md`, `CLAUDE.md`, `docs/production-contract.md`, `scripts/audit-production.py`, `tooling/skills/zagreus-production-gate/`, project rights ledger and voice passports

## Evidence or problem

The baseline does not define rights, provenance, upload permission, performer consent, pronunciation, voice-reference evidence, or permitted usage. Existing shared policy requires explicit authorization for reference or cloned voices but has nowhere to record it.

## Exact decision

Every reference and generated asset records a stable source identifier, rights holder, license or consent basis, permitted production use, external-upload permission, restrictions, expiry when applicable, evidence path, and file digest. Unknown rights or upload permission fail before external upload or generation.

Add versioned voice passports under `assets/voices/`. A recurring or cloned voice passport records the speaker tag, performer identity or authorized pseudonym, consent evidence and date, permitted purpose, models/providers, territory, term, prohibited uses, revocation contact/process, pronunciation guide, approved reference-audio paths and digests, and QA status. A built-in synthetic voice records its provider license and intended role instead of performer consent.

Reference-audio upload and voice generation require both a locked passing voice passport and explicit owner authorization for that run. Dialogue remains verbatim; pronunciation or performance changes may not silently rewrite it.

## Baseline behavior retained

Images remain reference assets, generated sound remains finishing scaffolding unless approved, and exact dialogue remains unchanged.

## Behavior changed

Rights, upload authority, and voice continuity become persisted gates rather than informal assumptions.

## Acceptance checks

- Initial project templates contain a rights ledger and a voice-passport location.
- Every active external reference has complete provenance and explicit upload permission.
- A reference or cloned voice cannot lock without complete consent, usage, pronunciation, reference-audio, and QA fields.
- Reference-audio hashes verify before compilation or upload.
- Expired, revoked, unknown, or out-of-scope permission blocks the affected action.
- Built-in voices are distinguished from performer-derived voices.

## Risks

The workflow records evidence but does not replace legal review. Jurisdiction-specific clearance remains a human responsibility.

## Rollback

Disable voice-reference generation through a superseding decision. Preserve rights and consent evidence for every historical attempt and delivery.

## Implementation evidence

The initializer and audit now require a rights ledger, versioned voice passports, upload scope, consent/license evidence, reference-audio digests, pronunciation and QA records, and revocation/expiry handling. Each billable run plan also snapshots provider terms for generated outputs; successful receipts bind every output to its provider, route, model, prediction, index, permitted use, restrictions, and archived evidence digest.

## Verification evidence

On 2026-08-24, the 88-test suite passed complete voice/reference cases and rejected unknown, expired, revoked, out-of-scope, forged, mismatched, and missing provider-output rights. No reference, audio, prompt, or generated output was uploaded externally.

## Supersedes

None.
