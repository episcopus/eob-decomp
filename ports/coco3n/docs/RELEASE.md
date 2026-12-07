# How a release of the CoCo 3 port goes out

Nothing here happens by itself. The host decides each gate, and the release day is the port video's. Until then the port
stays on its branch, `port/coco3-native`, because the publisher (`../../publish/README.md`) replays `main`: anything merged
into `main` goes out with the next `make publish-push`, whatever that push was for.

## 1. Make the build (any day)

```sh
make changelog-check release-dry   # what the next version would be
make dist                          # Unreleased becomes the version, then both builds and build/dist
make sdc-check                     # the CoCo SDC build: the whole check on MAME's 6809, then the autostart and the quit
make n1-check                      # the XRoar build (the IDE driver): the whole check
```

Run both checks again with `MACHINE=coco3h` (MAME's 6309). `make dist` ends with `tools/distcheck.py`: the saved game of
this repository, the party's names and ROMs must be in no file. Commit `VERSION` and `CHANGELOG.md` on their own:
`coco3n: release X.Y.Z`.

`build/dist` holds `01-coco-sdc` and `02-xroar`, each with its README, changelog, licences, the GPL's text and
`Controls.pdf` (`make handout`: node Playwright's Chromium, as the whitepaper's PDF); `SHA256SUMS` covers them all. The SuperIDE card has the owner's offsets built in, so it is made from the source (`docs/CARD.md`).

## 2. Before the day

- The branch up to date with `main` (`git merge main` on it), then `make check` and `make port` at the
  root: the branch changes `port/`, `tools/port/tc2c.py` and playbook 80 beside `ports/`.
- A rehearsal into a scratch public clone, with the sync reading the branch instead of `main`:

```sh
# at the root; nothing of this is pushed
cp publish/config.toml /tmp/config.toml.keep
sed -i '' '1,/^\[public\]/s|^branch = "main"|branch = "port/coco3-native"|' publish/config.toml
make publish-init publish-sync publish-verify PUBLIC=/tmp/eob-public-rehearsal
cp /tmp/config.toml.keep publish/config.toml
```

  Verify must say clean. `ports/coco3/**` (the earlier, translated port) and the ROMs must not be in the clone.
  Done on 2026-12-02: clean, and `make dist-build` in the clone, with no saved game in `eob/`, made the same files.

## 3. The day (each line waits for the host's word)

1. Merge `port/coco3-native` into `main`. The main checkout has untracked ROMs in `ports/coco3/roms/`; the branch ignores
   them there, so the merge does not touch them.
2. `make check` on `main`.
3. `make publish-sync`, `make publish-verify`, then `make publish-push`.
4. Tag the public commit `coco3n-vX.Y.Z` (the tag `LICENSES.txt` in the builds names as the source) and push the tag. A
   GitHub release on it carries the changelog's section: source and documentation only, never a build
   (`../../publish/README.md`).
5. The site (anonymousformula.com/eob): the port's page, and the two folders of `build/dist` as downloads if the host has
   decided so for this game (section 4).
6. The video goes public.

After it: the public URL opened once from a browser with no login, the tag there, the download's sums against `SHA256SUMS`.

## 4. The decisions that are the host's

| Decision | State |
|---|---|
| The port is 1.0.0 | decided, 2026-12-02 |
| The program's licence: the port's own code MIT, linked with CMOC's GPLv3 runtime, so a build given out goes with its source under the GPLv3's terms | decided for CMOC, 2026-11-26 (`docs/PLAN.md` 4.5) |
| Builds on the site: both hold the game's data in the CoCo's form | open. poolrad's port has them on its page; the public repository never has one |
| The day: the port video's | open |
| `main`'s other publishing before the day (the quirks piece) | nothing to do: the port is not on `main` |
