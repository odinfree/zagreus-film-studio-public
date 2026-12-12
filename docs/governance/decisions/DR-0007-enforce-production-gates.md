# DR-0007 — Enforce production gates without forking the seven-skill baseline

Status: verified  
Date: 2026-08-24  
Requested by: project owner  
Approved by: project owner through the explicit instruction to fix the audited gaps before starting a real project  
Baseline: BL-0001  
Classification: extends  
Affected clauses: MAC-RULE-001, MAC-RULE-002, MAC-RULE-004, MAC-GATE-A, MAC-GATE-B, MAC-GATE-NOTE, MAC-SKL-ORDER, MAC-PASS-006, MAC-PASS-007, MAC-TEST-003, MAC-TEST-004, MAC-TEST-005, MAC-TREE-LAW-001, MAC-TREE-LAW-002, MAC-TREE-LAW-003  
Affected stages: setup, studio initialization, visual-bible lock, asset sheets, library, generation  
Affected files: `AGENTS.md`, `CLAUDE.md`, `scripts/init-project.py`, `scripts/audit-production.py`, `tooling/skills/zagreus-production-gate/`, project production artifacts

## Evidence or problem

The upstream skills preserve the article's core workflow but do not mechanically connect the approved visual bible and ban list to prompt generation, require written shot-card approval, prevent two locked passport versions for one tag, or verify locked reference bytes. They also leave the article's Gate A ambiguity unresolved. Editing the seven immutable baseline skills would destroy byte-for-byte provenance.

## Exact decision

Keep the seven skills and their order unchanged. Add a mandatory Zagreus production overlay and read-only audit command around their outputs.

For a shot to reach prompt compilation or generation:

- its shot card must carry written `approved` status;
- every asset board and every style board relevant to the shot must be written as `approved`; `revise` and `rejected` are recorded decisions but do not pass Gate A;
- every referenced asset tag must resolve to exactly one active `locked` registry version;
- the locked passport and every model-input reference must have a matching SHA-256 digest;
- the relevant ban-list rules must be identified and carried into the compiled contract as positive observable conditions;
- locked reference files are immutable inputs; a motion failure changes the motion prompt, never the locked reference bytes;
- characters pass 10/10 stress trials; locations and props pass every required row in their approved matrix and receive an explicit approval before locking.

The three folder laws apply to every agent and finishing stage, not only to the seeded `docs/README` file. Governed setup or model-policy changes still require an approved decision before shared configuration is rewritten.

Human-readable Markdown remains the review surface. The overlay stores approved gate facts in machine-readable companion files and never claims an automatic Markdown-to-JSON import.

## Baseline behavior retained

The seven-skill chain, exact upstream skill snapshots, one-asset/one-passport rule, asset locking, separate state variants, verbatim descriptors, and the three folder laws remain intact.

## Behavior changed

Previously advisory gates become fail-closed checks. The local overlay adds machine-readable approval, hash, uniqueness, and stage evidence without rewriting the baseline skills.

## Acceptance checks

- All seven baseline `SKILL.md` hashes still match BL-0001.
- A deterministic project initializer creates the baseline tree plus documented companion artifacts without overwriting populated files.
- The audit returns incomplete before initialization, passes a valid scaffold, and fails invalid or unsafe state distinctly.
- Prompt/generation gates reject an unapproved card, a non-approved relevant board, a missing ban mapping, an unlocked asset, duplicate locked versions, or a digest mismatch.
- The audit enforces the stated character and non-character stress-test rules.
- Shared agent instructions remain identical and carry the overlay and all three folder laws.

## Risks

Human and machine-readable records can diverge if only one is edited. The audit must treat divergence as incomplete or invalid rather than guessing which side is current.

## Rollback

Supersede this record and remove the overlay while preserving all production evidence it created. Do not rewrite the seven baseline skills or historical records.

## Implementation evidence

`scripts/init-project.py` now creates the deterministic production control plane, `scripts/audit-production.py` enforces its stage and generation gates, and `tooling/skills/zagreus-production-gate/` documents the mandatory overlay. `docs/production-contract.md`, the shared agent instructions, CI, and contract/adversarial tests bind the human review surface to the machine-readable records while preserving every BL-0001 skill snapshot byte for byte.

## Verification evidence

On 2026-08-24, Python compilation and all 88 unit, contract, security, governance, and adversarial tests passed. The overlay passed the skill validator, the staging governance audit passed, `AGENTS.md` and `CLAUDE.md` matched exactly, and the audit reconfirmed all seven BL-0001 skill hashes.

## Supersedes

None.
