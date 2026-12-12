# DR-0002 — Use Atlas Cloud instead of Higgsfield

Status: verified  
Date: 2026-08-23  
Requested by: project owner  
Approved by: project owner through the explicit Atlas Cloud selection  
Baseline: BL-0001  
Classification: deviates  
Affected clauses: MAC-ENG-001, MAC-ENG-003, MAC-ENG-005, MAC-ENG-006  
Affected stages: setup, generation  
Affected files: `CLAUDE.md`, `AGENTS.md`

## Evidence or problem

The article's Higgsfield choice is sponsored and dated. The project owner selected Atlas Cloud as the operational platform.

## Exact decision

Use Atlas Cloud for model access while retaining Seedance 2.5 as the primary video model and retaining the article's durable stages and gates.

## Baseline behavior retained

One primary video model, agent-callable generation, multimodal references, synchronized audio, asset locking, and versioned iteration remain required.

## Behavior changed

Higgsfield-specific authentication and CLI commands are not Storm Studio policy. Atlas live schemas, cost calculation, submission IDs, and safe polling govern execution.

## Acceptance checks

- Project configuration names Atlas access without storing the secret.
- The live Atlas Seedance 2.5 schema supports the required production route.
- No paid generation is used as a connectivity test.

## Risks

Atlas schemas and pricing can change. The installed Seedance runner currently needs a separate verified decision before changing its default model profile or adapter behavior.

## Rollback

Select another platform only through a new approved decision that supersedes this record.

## Implementation evidence

See the `## AI film studio` section in `CLAUDE.md` and `AGENTS.md`.

## Verification evidence

Atlas authentication was verified read-only and the live Seedance 2.5 schema was audited on 2026-08-23.

## Supersedes

The platform-specific portion of MAC-ENG-003.
