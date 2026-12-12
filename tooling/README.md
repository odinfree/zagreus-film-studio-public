# Tooling

`skills.lock.json` lists every agent skill the studio runs, with the upstream
repository, the pinned commit, a full-tree hash, and a note on any project
modification. The hash covers each file in sorted relative-path order as
`relative_path + NUL + file_bytes + NUL`.

Only the studio's own overlay skill, `skills/zagreus-production-gate/`, is
included here. The ten upstream skills are not copied into this public
repository because their upstream repositories do not publish a license that
clearly allows redistribution. Get them from the sources named in
`THIRD_PARTY_NOTICES.md` at the pinned commits. The hashes in the lock file
for the two project-modified skills (`atlas-cloud`, `seedance-2-5-skill`)
describe the private modified trees and will not match a fresh upstream
checkout.

`third-party/` holds pinned integration manifests for separately forked
tools. A manifest records provenance and the allowed integration scope. It
does not vendor the source, install dependencies, or grant production or
publication authority.
