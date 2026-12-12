# Zagreus Film Studio (public reference copy)

Zagreus is a small AI film studio run by coding agents under written rules.
This public copy includes the production contract and the scripts that
check the agents' work. The full pipeline depends on private project files
and separately installed skills.

## Sample film · The Owl's Hour

Fly through a goldfinch's eye into Hieronymus Bosch's *The Garden of Earthly
Delights*. Watch the owl when the drums kick in at 0:48.

<a href="https://raw.githubusercontent.com/odinfree/zagreus-film-studio-public/main/samples/the-owls-hour/the-owls-hour.mp4">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="samples/the-owls-hour/garden.jpg">
    <img src="samples/the-owls-hour/flight.webp" width="704" alt="Open the film. The camera passes through the painted goldfinch's eye to a lake between a giant cherry and a strawberry.">
  </picture>
</a>

**[Full film with sound](https://raw.githubusercontent.com/odinfree/zagreus-film-studio-public/main/samples/the-owls-hour/the-owls-hour.mp4)** · 1:36 · 1080p MP4 · 48 MB

[How the owl shot works](samples/the-owls-hour/README.md) · [Film credits](samples/the-owls-hour/README.md#credits)

## The stack

The table lists the studio defaults. Individual films can use a different mix of tools.

| Role | Model or tool | Access |
|---|---|---|
| Video | Seedance, latest complete stable family (2.5 when last verified) | Atlas Cloud API |
| Stills and reference sheets | Nano Banana 2, Nano Banana Pro, GPT Image 2 | Atlas Cloud API |
| Narration and built-in voices | ElevenLabs v3 text-to-speech | Atlas Cloud API |
| Recurring character voices | Seed Audio 1.0, authorized references only | Atlas Cloud API |
| Subtitles | PyCaps (pinned fork), timings from local Whisper | local |
| Provenance inspection | remove-ai-watermarks (pinned fork), identify-only by default | local |
| Agent skills | seven Machina film-studio skills, three Atlas Cloud skills, one studio overlay | see `tooling/` |

The exact model IDs and the routing rules are in `AGENTS.md`. Pinned
upstream commits are in `tooling/skills.lock.json` and
`tooling/THIRD_PARTY_NOTICES.md`.

## How it works

The workflow starts from Machina's article on building a video production
pipeline. `docs/governance/article-baseline-v1.0.md` paraphrases that article
clause by clause, and the seven upstream skills implement it in a fixed
order:

`setup → studio-init → film-breakdown → reference-board → asset-passport → stress-test → shot-prompt`

The studio adds a layer on top without editing those skills:

1. Current policy is the baseline plus verified decision records. Anything
   that differs from both is drift, and the agent stops and reports it.
2. Every asset has one passport and must pass a stress test before any scene
   that uses it can be generated.
3. A shot is one action in 10 to 15 seconds, written as a 22-field shot card
   and compiled into a fixed fifteen-block prompt.
4. Local gates check hashes, approvals, and locks before prompt compilation
   and again before submission. A green gate is evidence, not permission to
   spend.
5. Every paid run needs a written owner authorization for that exact plan
   and cost. The request is recorded before it is sent, the prediction ID is
   saved as soon as it comes back, and an interrupted poll resumes the same
   task instead of submitting a new one.
6. Each attempt gets an immutable receipt. Attempts are numbered 01 to 15
   per shot revision, with one controlled change between attempts.
7. Only accepted takes move to `selects/`, and the edit sees nothing else.
   Edit, cleanup, color, sound, subtitles, master, and delivery each close
   with a written human exit.

## Repository map

| Path | What it is |
|---|---|
| [`samples/the-owls-hour/`](samples/the-owls-hour/) | The full Bosch film, a short preview and production notes |
| `AGENTS.md`, `CLAUDE.md` | The operating rules every agent session reads first (identical files) |
| `.storm/` | The active baseline pointer and its manifest |
| `docs/governance/` | The article baseline, the decision-record process, and ten decision records |
| `docs/production-contract.md` | The end-to-end production flow, step by step |
| `docs/production-checklists.md` | Stage-exit checklists |
| `tooling/skills/zagreus-production-gate/` | The studio's own overlay skill |
| `tooling/skills.lock.json` | Every skill in use, with source, commit, and tree hash |
| `tooling/third-party/` | Pinned manifests for PyCaps and remove-ai-watermarks |
| `scripts/` | Project initializer, gate and transaction auditors, evidence tools |
| `tests/` | The tests that run without the private tree |

## What is not here

- Working production files, including character assets, passports, reference
  images, prompts, raw clips, receipts, reviews and edit timelines.
- Product-specific context, scripts, and claims.
- Rights and consent records, and anything that identifies a person.
- The vendored upstream skills. Their repositories do not publish a license
  that clearly allows redistribution, so they are linked at their pinned
  commits instead.
- Decision records DR-0005, DR-0006, and everything after DR-0012, and the
  per-shot scripts and tests. Most of these are tied to specific productions
  or to the private repository itself.
- The private studio's Git history.

Some files differ from their private originals. `AGENTS.md` and `CLAUDE.md`
omit two production-specific sections. `docs/production-contract.md` and the
overlay `SKILL.md` have character-specific references removed, and the lock
file hash for the overlay skill was recomputed to match. This README,
`tooling/README.md`, and `tooling/THIRD_PARTY_NOTICES.md` were rewritten for
the public copy. The sample film has its own folder. The remaining studio
files are copied unchanged, so some documents and scripts still refer to
files that exist only in the private repository. Older records use the
project's former name, Storm Studio.

## Running what is here

The three test files use only the Python standard library:

```sh
python3 -m unittest discover -s tests
```

The full audits (`audit-governance.py`, `audit-production.py`, and the
others) expect the complete private tree and the installed skills, and they
report failures in this copy. Read them as source.

API credentials are never stored in the repository. The studio keeps the
Atlas Cloud key in a local file outside the checkout and exports it only for
the one command that needs it.

## License

The [MIT license](LICENSE) covers the studio software and documentation.
The sample film and its previews are separate from that license.
Third-party projects named here remain under their own terms.
