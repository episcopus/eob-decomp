# Changelog: Eye of the Beholder for the Tandy Color Computer 3

What changed in each version of the CoCo 3 port, newest first. The version is on the loading screen. The numbers follow
semantic versioning: the first goes up when an update makes you start over or change hardware, the second when something
is added or changed, the third for fixes (`docs/VERSIONING.md`).

## Unreleased

## 1.0.0 - 2026-12-02

The first release.

### Added
- The whole game, from the intro to the ending, on a CoCo 3 with 512 KB: all twelve levels, character creation, combat,
  magic, camp, one saved game, sound effects, and the AdLib's music in the intro and character creation.
- A 6809 or a Hitachi 6309: the game finds out which and uses the 6309's native mode.
- Play with a mouse or a joystick in the right port, or with the keyboard.
- CoCo SDC: one file, `EOB.DSK`, that starts by itself when it is mounted as drive 0.
- XRoar: one data file and launchers for macOS, Linux and Windows.
- SuperIDE or Glenside IDE: a card image that lives beside HDB-DOS on a CompactFlash card, built from the source
  (`docs/CARD.md`).
