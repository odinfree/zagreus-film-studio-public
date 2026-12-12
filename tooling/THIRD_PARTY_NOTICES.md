# Third-party notices

This repository links to third-party material instead of redistributing it.
Naming a project here does not claim authorship or change its ownership or
licensing. Check each upstream repository for its current terms.

## Machina film-studio skills

- Source: <https://github.com/machina-exm/film-studio-skills>
- Pinned commit: `314517381b1be72c1404c068a9e37a064ec4215c`
- Skills used, unmodified: `setup`, `studio-init`, `film-breakdown`,
  `reference-board`, `asset-passport`, `stress-test`, `shot-prompt`
- The workflow these skills implement comes from Machina's article, which
  `docs/governance/article-baseline-v1.0.md` paraphrases clause by clause
  with links to the original.

## Atlas Cloud skills

- Source: <https://github.com/AtlasCloudAI/atlas-cloud-skills>
- Pinned commit: `87c3d2f128c3e9b96d7ed6e2ae01ab87e8432c3b`
- Skills used: `atlas-cloud` (hardened privately for operational safety and
  preflight checks) and `universal-video-prompt-skill` (unmodified)

## Seedance 2.5 skill

- Source: <https://github.com/AtlasCloudAI/awesome-seedance-2.5-prompts-skills>
- Pinned commit: `1afe46b5a261586b737d435f3b1868a89960f003`
- Skill used: `seedance-2-5-skill`, modified privately under `DR-0004` to
  resolve and validate the latest complete stable-compatible Seedance family
  on Atlas Cloud before every run

## PyCaps

- Author: Franco Zanardi
- Source: <https://github.com/francozanardi/pycaps>
- Fork used: <https://github.com/odinfree/pycaps>
- Pinned revision: `68a6843bbd3f7d0ea33047ffb1045d978a7671c4`
- License: MIT; Copyright (c) 2025 Franco Zanardi
- Use: CSS subtitle rendering from reviewed, audio-timed subtitle files

## Remove AI Watermarks

- Author and licensor: `wiltodelta`
- Source: <https://github.com/wiltodelta/remove-ai-watermarks>
- Fork used: <https://github.com/odinfree/remove-ai-watermarks>
- Pinned revision: `0d11e4099c685736b3e698545316d37afaa8a202`
- License: Apache-2.0; Copyright 2025-2026 wiltodelta
- Use: read-only provenance inspection by default. Any cleanup needs a
  separate written authorization and is limited to owner-controlled media;
  see `tooling/third-party/remove-ai-watermarks.json` for the prohibited uses.
