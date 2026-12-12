# Zagreus Film Studio governance

Current policy is:

> active baseline + verified decisions

The article baseline preserves the external reference. Decisions preserve intentional improvements. Any difference that cannot be mapped to a verified decision is drift.

## Files

- `../../.storm/active-baseline` identifies the active baseline.
- `../../.storm/baselines/<ID>.json` is the machine-readable immutable manifest.
- `article-baseline-v1.0.md` is the human-readable clause baseline.
- `decisions/DR-*.md` records one intentional change per file.
- `audit-log.md` is the append-only audit history.
- `../../scripts/audit-governance.py` verifies hashes and structural integrity without modifying files.

## Immutability

- Never edit an active baseline or a historical decision to make current behavior appear compliant.
- Active baseline files and verified historical decisions are filesystem read-only; create a new proposal instead of unlocking them casually.
- A source recapture or rebase creates a new baseline ID and requires its own approved decision.
- A changed policy supersedes an earlier decision through a new decision; it does not erase history.
- Routine scenes, passports, prompts, tests, and takes do not need a decision when they follow current policy.

## Changes that require a decision

- Skill-chain order or stage responsibilities.
- Gate, lock, passport, prompt, iteration, acceptance, or folder laws.
- Core skill instructions or required schemas.
- Model-routing defaults or execution platforms.
- Voice, likeness, reference-rights, spending, retention, or delivery policy.
- Any deliberate departure from an article clause or prior verified decision.

## Decision lifecycle

`proposed → approved → implemented → verified`

Other terminal or historical states are `rejected`, `superseded`, and `rolled-back`.

- An agent may draft a proposal but may not approve its own deviation.
- An explicit user instruction may be recorded as approval.
- Only a verified decision changes active policy.
- One decision should cover one independently reversible change.

## Audit procedure

1. Resolve `.storm/active-baseline` and verify its manifest and baseline-document hash.
2. Verify all seven local skill hashes.
3. Verify `CLAUDE.md` and `AGENTS.md` remain identical.
4. Compare current files and behavior with every relevant baseline clause.
5. Map each difference to a verified decision.
6. Report unstarted production stages separately; incompleteness is not drift.
7. Append an audit record with evidence, decisions, failures, and one verdict.

Allowed verdicts:

- `PASS — baseline exact`
- `PASS — approved extensions`
- `INCOMPLETE — no unauthorized drift`
- `FAIL — unauthorized drift`
- `FAIL — baseline integrity`

Run the mechanical integrity check with:

```sh
python3 scripts/audit-governance.py
```
