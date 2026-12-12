# DR-0001 — Establish baseline and decision governance

Status: verified  
Date: 2026-08-23  
Requested by: project owner  
Approved by: project owner, through the explicit instruction to preserve the article and prevent drift  
Baseline: BL-0001  
Classification: extends  
Affected clauses: MAC-RULE-003, MAC-RULE-004, MAC-ENG-005  
Affected stages: all  
Affected files: `.storm/`, `docs/governance/`, `scripts/audit-governance.py`, `CLAUDE.md`, `AGENTS.md`

## Evidence or problem

A live article link can change or disappear, and improvements can silently become indistinguishable from accidental drift.

## Exact decision

Preserve a versioned, hashed, clause-addressable article baseline. Require one explicit decision record for each governed improvement or deviation. Define current policy as the active baseline plus verified decisions.

## Baseline behavior retained

The seven-skill chain, gates, studio laws, passports, prompt discipline, iteration rules, and human-finishing boundary remain visible and auditable.

## Behavior changed

Storm Studio gains governance metadata, decision records, an audit log, and a read-only integrity checker. These are extensions not claimed by the article.

## Acceptance checks

- An active baseline ID and immutable manifest exist.
- The human-readable baseline has stable clause IDs and source URLs.
- Both agent instruction files carry identical governance rules.
- The integrity checker passes.

## Risks

Governance can become performative if decisions are vague or marked verified without evidence.

## Rollback

Supersede this record with an owner-approved decision. Preserve the historical files.

## Implementation evidence

See the affected files listed above.

## Verification evidence

Recorded in `docs/governance/audit-log.md` under `AUD-0001`.

## Supersedes

None.
