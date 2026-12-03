# Versions and the changelog of the CoCo 3 port

The same rule as the poolrad port's (its `docs/VERSIONING.md`): [semantic versioning](https://semver.org/), a changelog for
players, and every distribution carries both. 1.0.0 is the version called the first release on 2026-12-02.

## 1. Where the version lives

- `VERSION` holds the number. `tools/changelog.py release` writes it, never a hand edit.
- The loading screen shows it (`src/boot/boot1.asm`; `scripts/n1.sh` makes `version.inc` from `VERSION`).
- `make dist` writes it into `build/dist/VERSION` and every README, copies the changelog into every folder, and writes
  `build/dist/changelog.json` for the site.

## 2. What each part means

| Part | Goes up when |
|---|---|
| MAJOR | an update makes a player start over, lose something or change hardware: an older saved game does not load (the saved game is the state as the CoCo holds it: `docs/CARD.md`), more RAM or another CPU needed, a build dropped |
| MINOR | something is added or changed that a player can see or use, and their saved game, hardware and build still work |
| PATCH | something is fixed, or a rebuild changes bytes and nothing a player sees |

A build whose bytes differ from the last release's gets a new number.

## 3. The changelog

`CHANGELOG.md`, newest first, one line an entry, what a player will see. Sections and their level: Breaking (MAJOR), Added
and Changed (MINOR), Fixed and Internal (PATCH). Entries wait under `## Unreleased`.

## 4. The rule

1. A change that a player would notice adds its line under `## Unreleased` in the same commit. Tests, the harness and reports
   add none.
2. `make dist` turns Unreleased into the next version (the level from its sections), writes `VERSION`, then builds. With
   nothing under Unreleased it builds the same version again.
3. The release is committed on its own: `coco3n: release X.Y.Z`.
4. `make changelog-check` refuses a changelog that breaks these rules; `make release-dry` prints the next version.

How a release goes out: `docs/RELEASE.md`.
