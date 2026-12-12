# BL-0001 — Machina pipeline article baseline

Status: immutable reference snapshot  
Captured: 2026-08-23  
Article date: 2026-08-16  
Purpose: stable requirements baseline for recurring Storm Studio audits

This document is a structured paraphrase of the source, not a replacement for it. Stable clause IDs make future differences traceable. Model availability, platform exclusivity, and pricing are dated claims and must be reverified live.

## Sources and provenance

- **MAC-SRC-001** — Source post: <https://x.com/EXM7777/status/2088992368695628159>
- **MAC-SRC-002** — Canonical X article: <https://x.com/i/article/2088992361707896832>
- **MAC-SRC-003** — Title: *How to build a $2M video production pipeline*, by Machina (`@EXM7777`).
- **MAC-SRC-004** — The article discloses Higgsfield sponsorship and originally distributes the skills through Machina's Telegram.
- **MAC-SRC-005** — User-supplied implementation repository: <https://github.com/machina-exm/film-studio-skills>
- **MAC-SRC-006** — Repository snapshot audited for BL-0001: commit `314517381b1be72c1404c068a9e37a064ec4215c`.
- **MAC-SRC-007** — The article does not itself authenticate the GitHub repository; Storm Studio treats it as the user-selected implementation.

## Engine contract

- **MAC-ENG-001** — The production surface should be callable by an agent from reference preparation through generation.
- **MAC-ENG-002** — Keep one primary video model per production so its prompt grammar, quirks, and continuity behavior remain learnable.
- **MAC-ENG-003** — The article's publication-time engine was Seedance 2.5 through Higgsfield.
- **MAC-ENG-004** — Image models create and test reference assets; the primary video model creates film clips.
- **MAC-ENG-005** — Model and platform choices are replaceable. The stages, gates, and memory discipline are the durable system.
- **MAC-ENG-006** — The article claims one-pass 30-second native-1080p video with synchronized dialogue/effects and multimodal reference capacity. This is a dated sponsored capability claim, not an invariant.

## Four governing rules

- **MAC-RULE-001** — Generate no final film frame or clip for a scene until every asset used by that scene is locked.
- **MAC-RULE-002** — Maintain one approved passport per asset and carry its canonical descriptor and references unchanged wherever the asset appears.
- **MAC-RULE-003** — Iterate surgically: change one controlled line or variable and preserve everything unrelated.
- **MAC-RULE-004** — Version and log every material asset, prompt, attempt, decision, and accepted output.

## Eleven stages

- **MAC-STG-001** — Breakdown: convert source material into a scene table and shot cards.
- **MAC-STG-002** — References: collect images as explicit asset and style specifications.
- **MAC-STG-003** — Visual-bible lock: record a written disposition for every board.
- **MAC-STG-004** — Asset sheets: create passports for characters, locations, props, and state variants.
- **MAC-STG-005** — Library: stress-test passports and register passing assets as locked.
- **MAC-STG-006** — Generation: produce shots only from approved cards and locked passports.
- **MAC-STG-007** — Edit: assemble accepted shots while later scenes continue generating.
- **MAC-STG-008** — Cleanup: repair artifacts shot by shot.
- **MAC-STG-009** — Color: unify neighboring shots before applying the final grade.
- **MAC-STG-010** — Sound: clean dialogue, rebuild effects, and mix to delivery loudness.
- **MAC-STG-011** — Master: create cinema, archive, platform, and subtitle deliverables.
- **MAC-STG-012** — Parallel cadence: generate scene N, edit scene N-1, and shot-list scene N+1.

## Gates and exits

- **MAC-GATE-A** — Before generation, every relevant asset and style board must carry a written decision.
- **MAC-GATE-B** — Before generation, every registry row touched by the scene must be locked.
- **MAC-GATE-EXIT** — Every stage should finish through a written exit checklist.
- **MAC-GATE-NOTE** — The article permits `approved`, `revise`, and `rejected` board decisions but does not unambiguously state whether merely recording a non-approved decision passes Gate A. Treat this as unresolved unless a verified decision clarifies it.

## Seven-skill chain

- **MAC-SKL-ORDER** — `setup → studio-init → film-breakdown → reference-board → asset-passport → stress-test → shot-prompt`.
- **MAC-SKL-SETUP** — Record image models, one primary video model, and access methods in shared project configuration without assuming the stack.
- **MAC-SKL-INIT** — Ask for the project name, create the studio tree, seed four documents, and install the folder laws.
- **MAC-SKL-BRK** — Convert a script, treatment, or idea into scenes and complete shot cards, asking one question at a time.
- **MAC-SKL-REF** — Build, caption, ban, decide, and lock asset/style reference boards one at a time.
- **MAC-SKL-PASS** — Build one exhaustive passport and neutral-background reference-sheet prompt per asset or state variant.
- **MAC-SKL-TEST** — Combat-test draft passports with cheap static images and lock only repeatable assets.
- **MAC-SKL-SHOT** — Combine one shot card with all locked passports into the fixed generation prompt and iteration log.

## Breakdown contract

- **MAC-BRK-001** — Each clip contains one action, not a sequence.
- **MAC-BRK-002** — Dialogue remains verbatim.
- **MAC-BRK-003** — Signs, screens, titles, and other required in-frame text become separate post-production tasks.
- **MAC-BRK-004** — Each shot card contains exactly 22 fields in three lanes.
- **MAC-BRK-ID** — Identity fields: scene/shot ID, location, time of day, characters and variants, props, description, verbatim dialogue, running time, complexity.
- **MAC-BRK-DIR** — Direction fields: goal, verb-led task, dramaturgy, blocking, acting, style device.
- **MAC-BRK-CAM** — Camera/edit fields: size, movement, lens, angle, cut type, pace, transition.

## Reference-board contract

- **MAC-REF-001** — Begin from existing visual evidence, then describe what it specifies.
- **MAC-REF-002** — Target 10–20 images per lead character, 8–15 per key location, and 3–5 per prop.
- **MAC-REF-003** — Maintain separate style boards for light, color, optics, camera movement, texture, cutting tempo, and sound.
- **MAC-REF-004** — Every reference receives a caption naming the exact attribute it controls.
- **MAC-REF-005** — Anti-references remain attached to explicit ban-list rules.
- **MAC-REF-006** — Every board closes in writing as `approved`, `revise`, or `rejected`.

## Asset-passport contract

- **MAC-PASS-001** — Create one exhaustive passport for every character, location, prop, and persistent state variant.
- **MAC-PASS-002** — Never shorten a canonical descriptor inside later prompts.
- **MAC-PASS-003** — Separate variants such as dry, wet, or bloodied states into different tags and registry rows.
- **MAC-PASS-004** — Reference sheets show front, three-quarter, profile, back, and close views against neutral gray.
- **MAC-PASS-005** — Location passports carry the scene palette, lighting character, and built-in grade.
- **MAC-PASS-006** — Registry fields include tag, type, version, seed/reference file, scenes, and status; new passports begin as draft.
- **MAC-PASS-007** — Do not regenerate a locked reference merely to repair motion; change the motion prompt instead.

## Stress-test contract

- **MAC-TEST-001** — Test with inexpensive static images, never expensive film video.
- **MAC-TEST-002** — Cover angles, shot sizes, actual scene light, and a two-shot with every co-star or co-present asset.
- **MAC-TEST-003** — Characters require ten successful trials out of ten.
- **MAC-TEST-004** — Any miss leaves the asset draft and its dependent scenes closed.
- **MAC-TEST-005** — Only a passing test can change the registry row to locked.

## Fifteen-block prompt contract

- **MAC-PRM-001** — Fixed order: scene context; active references; location map; first-frame blocking; format mode; optics; camera body; action timing; physics; lighting; audio; character acting; style prefix; quality bar; positive constraints.
- **MAC-PRM-002** — State the exact character count and protect against duplicates.
- **MAC-PRM-003** — Paste locked descriptors without abbreviation or paraphrase.
- **MAC-PRM-004** — Give each reference both a permitted control role and an explicit boundary against influence leakage.
- **MAC-PRM-005** — Define spatial distances and the camera line that cannot be crossed.
- **MAC-PRM-006** — Place all subjects in the first frame.
- **MAC-PRM-007** — Use one lens per shot; change field of view only on a hard cut.
- **MAC-PRM-008** — Specify camera position, height, angle, support, movement, path, and stop.
- **MAC-PRM-009** — Divide the one action into 0.3–0.8-second micro-beats.
- **MAC-PRM-010** — Preserve physical state, including damage and debris.
- **MAC-PRM-011** — Motivate shaped light from location sources rather than flat frontal light.
- **MAC-PRM-012** — Specify ambience, in-frame sound, and exact dialogue.
- **MAC-PRM-013** — Direct posture, gesture, breath, gaze, reaction, and living eyes.
- **MAC-PRM-014** — Apply locked style and a 60:30:10 dominant/secondary/accent color allocation.
- **MAC-PRM-015** — Check reference match, anatomy, materials, motion, continuity, lip-sync, and artifacts.
- **MAC-PRM-016** — Express constraints as positive visible conditions rather than a separate negative-prompt block.
- **MAC-PRM-017** — A 30-second one-shot uses four beats: 0–6 establish, 6–14 build, 14–24 turn, 24–30 resolve.
- **MAC-PRM-NOTE** — The article also uses a literal prohibition against frozen figures, conflicting with its positive-only rule. Preserve the conflict until a verified decision resolves it.

## Iteration and acceptance

- **MAC-ITER-001** — Change one line per attempt and retain all unrelated prompt text verbatim.
- **MAC-ITER-002** — Log the attempt, exact change, output, and verdict.
- **MAC-ITER-003** — At attempt 15, simplify structurally by splitting the shot, removing an action, or changing the angle.
- **MAC-ACC-001** — Accept only when the take matches references, has no material artifacts, follows camera direction, maintains lip-sync, and cuts with neighboring shots.
- **MAC-ACC-002** — Only accepted takes receive final select names.
- **MAC-ACC-003** — The editor never works from raw generations.

## Studio tree and laws

- **MAC-TREE-001** — Required top-level folders: `assets/`, `prompts/`, `generations/`, `selects/`, `edit/`, `color/`, `sound/`, `master/`, and `docs/`.
- **MAC-TREE-002** — Seed `breakdown`, `visual bible`, `registry`, and `generation log` documents.
- **MAC-TREE-LAW-001** — Only the prompt engineer accesses raw generations.
- **MAC-TREE-LAW-002** — Edit accesses accepted selects, never raw attempts.
- **MAC-TREE-LAW-003** — Never rename a referenced file; create a new version as a new file.

## Human finishing and deliverables

- **MAC-HUM-001** — No article skill runs edit, cleanup, color, sound, or master; these remain human-controlled stages.
- **MAC-HUM-002** — Trim unstable clip edges and cut generated pacing aggressively.
- **MAC-HUM-003** — Treat generated sound as timing scaffolding, clean the synchronized voice, rebuild effects, and mix to target loudness.
- **MAC-HUM-004** — Unify neighboring shots before creative grading.
- **MAC-DEL-001** — Deliver DCP, ProRes archive master, platform encodes, and subtitles as applicable.
- **MAC-DEL-002** — Archive final prompts, complete generation logs, registry, locked passports, references, and finished masters.
- **MAC-DEL-003** — The article does not define rights/provenance records, voice consent, spending controls, backup policy, checksums, or a complete naming convention. These require explicit extensions rather than being silently attributed to the article.

## Primary diagrams

- Seven-skill system: <https://pbs.twimg.com/media/HP2XZr9bcAAQ9nT.jpg>
- Eleven stages and gates: <https://pbs.twimg.com/media/HP2XchlbQAAqHY9.jpg>
- Shot-card schema: <https://pbs.twimg.com/media/HP2Xcx8bcAArsjC.png>
- Film-breakdown flow: <https://pbs.twimg.com/media/HP2XdCAbwAAsPr7.png>
- Reference-board flow: <https://pbs.twimg.com/media/HP2XdR3aQAAP0rr.png>
- Asset-passport flow: <https://pbs.twimg.com/media/HP2XdhnakAAmTBS.png>
- Stress-test matrix: <https://pbs.twimg.com/media/HP2XdzubkAATeR0.png>
- Fifteen-block prompt anatomy: <https://pbs.twimg.com/media/HP2XeESaIAALiZz.jpg>
- Shot-prompt gate and log: <https://pbs.twimg.com/media/HP2XeUYbIAAmQ_t.png>
- Studio tree and folder laws: <https://pbs.twimg.com/media/HP2XekMa8AAHkqN.png>
- Setup and shared configuration: <https://pbs.twimg.com/media/HP2Xe1MbsAA4T37.jpg>
