# DR-0004 — Keep Seedance on the latest stable compatible family

Status: verified  
Date: 2026-08-23  
Requested by: project owner  
Approved by: project owner's instruction to keep Seedance on the latest model, currently 2.5  
Baseline: BL-0001  
Classification: extends  
Affected clauses: MAC-ENG-002, MAC-ENG-003, MAC-ENG-005, MAC-ENG-006, MAC-RULE-004  
Affected stages: setup, generation  
Affected files: `CLAUDE.md`, `AGENTS.md`, `~/.codex/skills/seedance-2-5-skill/SKILL.md`, `~/.codex/skills/seedance-2-5-skill/references/execution-adapters.md`, `~/.codex/skills/seedance-2-5-skill/references/execution-adapters.zh-CN.md`, `~/.codex/skills/seedance-2-5-skill/references/workflow.zh-CN.md`, `~/.codex/skills/seedance-2-5-skill/scripts/`

## Evidence or problem

Storm Studio names Seedance 2.5, while the installed Seedance runner still defaults to Seedance 2.0. Atlas has no literal `latest` model alias and no explicit stable lifecycle field. On 2026-08-23 its public catalog exposes Seedance 2.5 as the highest unsuffixed version with a complete text-to-video, image-to-video, and reference-to-video family.

## Exact decision

Use Atlas Cloud's newest complete stable-compatible public canonical Seedance family for every Seedance generation. Resolve the family from the live Atlas catalog immediately before execution; never submit an invented `latest` alias.

A family qualifies only when all of the following are true:

- Its IDs exactly match `bytedance/seedance-<numeric-version>/{text-to-video,image-to-video,reference-to-video}`. Suffixed tiers and lifecycle labels such as `fast`, `mini`, `preview`, `beta`, `alpha`, `test`, `dev`, `experimental`, `canary`, `rc`, `deprecated`, and `legacy` do not qualify as the primary default.
- All three routes are simultaneously public, and each live Atlas schema declares the same exact versioned model ID.
- Every route supports at least 30-second output, synchronized audio, native 1080p, MP4 and MOV, and last-frame return.
- Image-to-video supports both first and last images. Reference-to-video supports image, video, and audio references plus reference, edit, and extend task types.

Select the highest semantic version that passes the complete-family and capability checks. A future qualifying family is pre-authorized by this decision and becomes the runtime default automatically; this is controlled policy execution, not drift. Log the exact resolved versioned IDs. If discovery, schema validation, or compatibility validation fails, stop before submission rather than silently using an older version.

The verified current resolution is Seedance 2.5:

- `bytedance/seedance-2.5/text-to-video`
- `bytedance/seedance-2.5/image-to-video`
- `bytedance/seedance-2.5/reference-to-video`

## Baseline behavior retained

Seedance remains the one primary video-model family for the production. Image models remain reference-asset tools, and exact model IDs and parameters remain generation-log requirements.

## Behavior changed

The primary Seedance version is no longer a manually drifting fixed string. It is a governed live selection with an explicit compatibility floor. Stale explicit Seedance overrides and guessed aliases are rejected.

## Acceptance checks

- Live Atlas discovery resolves the complete Seedance 2.5 triplet on 2026-08-23.
- The resolver compares numeric versions semantically and excludes suffixed or unstable candidates.
- The resolver validates all required live schema capabilities before selecting a family.
- The runner rejects a Seedance 2.0 override when 2.5 is resolved.
- Route-specific schema constraints are respected, including `ratio: "adaptive"` for Seedance 2.5 image-to-video.
- All executable examples inherit the live profile rather than pinning Seedance 2.0.
- No paid generation is needed for verification.
- Storm Studio governance integrity passes.

## Risks

Atlas does not publish a dedicated stable flag, so stability is operationally inferred from an unsuffixed public, schema-valid, complete family. A future release can change creative behavior even when it passes the technical capability floor. The automatic policy therefore prevents technical regression but cannot guarantee identical aesthetics; exact version logging preserves reproducibility.

## Rollback

Create a new approved decision that supersedes this record and pins an exact Seedance family. Never implement rollback as an undocumented stale override.

## Implementation evidence

- `CLAUDE.md` and `AGENTS.md` now state the live latest-stable-compatible policy, its qualification floor, the exact current 2.5 triplet, stale-route rejection, and fail-closed behavior.
- `~/.codex/skills/seedance-2-5-skill/scripts/providers/seedance-latest.mjs` resolves numeric versions from the public Atlas catalog, requires a canonical complete triplet, validates every live schema and `llms.txt`, and exposes route constraints.
- The bundled runner resolves that profile at startup, rejects stale explicit Seedance IDs, adapts Seedance 2.5 I2V to its required `adaptive` ratio, and uses a non-distorting final crop.
- All 12 bundled example configs inherit `seedance-latest-stable` and contain no pinned Seedance route.
- The English and Chinese skill guidance documents the same policy while preserving the measured Seedance 2.0 profile as historical evidence.

## Verification evidence

- On 2026-08-23 live discovery resolved `bytedance/seedance-2.5/text-to-video`, `bytedance/seedance-2.5/image-to-video`, and `bytedance/seedance-2.5/reference-to-video` as the highest complete compatible public canonical family.
- All three exact IDs passed `atlas models get`.
- Node syntax checks passed for the resolver, provider index, and runner; all 12 JSON examples parsed successfully.
- A synthetic catalog test proved semantic ordering (`2.10` over `2.9`) and exclusion of beta, partial, and suffixed-tier candidates. A simulated discovery outage failed closed.
- Runtime-unit checks proved T2V 9:16, I2V `adaptive`, R2V 9:16, and rejection of a Seedance 2.0 I2V override.
- The non-distorting ffmpeg scale/crop filter executed successfully.
- No image or video generation was submitted and no billable task was created.

## Supersedes

DR-0003 only where it fixes the primary video version to Seedance 2.5. DR-0003's quality routing, specialist roles, logging, and voice rules remain in force.
