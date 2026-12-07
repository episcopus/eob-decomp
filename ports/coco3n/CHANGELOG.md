# Changelog: Eye of the Beholder for the Tandy Color Computer 3

What changed in each version of the CoCo 3 port, newest first. The version is on the loading screen. The numbers follow
semantic versioning: the first goes up when an update makes you start over or change hardware, the second when something
is added or changed, the third for fixes (`docs/VERSIONING.md`).

## Unreleased

## 1.3.1 - 2026-12-06

### Fixed
- CoCo SDC: the folder holds STARTUP.CFG, ready to copy to the top of the card beside EOB.DSK, so the game mounts and starts by itself with no file to
  rename or edit (it was STARTUP.CFG.example).
- XRoar: Play.command and Play.bat say the CoCo 3 ROM is missing, and where to put it, instead of starting XRoar on a black screen.

## 1.3.0 - 2026-12-05

### Added
- The title screen shows the version and the port's author, above the picture in the menu's letters.

## 1.2.0 - 2026-12-05

### Added
- Controls.pdf in each folder: every key on one page to print, with the camp menus' letters and the spell list's keys.
- Character creation without a mouse: a white frame on REROLL, MODIFY, FACES and KEEP, on PLAY, and on DELETE and OK on a member's page. The arrows
  move it and ENTER presses it. The buttons' letters work too (R, M, F, K, P, D, O).
- Reading the Commission and Letter of Marque and the scrolls of text: button 2 on the hand that holds one, or U without a mouse (on a hand, or on any
  place of the inventory). The text shows over the view, with MORE between pages.

### Fixed
- The right button with one-button joysticks: the button of a joystick in the left port now works as the right button (use an item in a hand, pick up
  a member to move), with the joystick in the right port moving the pointer. It did nothing before, as only the right port's two buttons were read.
- A character who joins on the way (Taghor, Dohrum and the others) now brings their own items, experience and status. These were read in the PC's byte
  order, so the new member held whatever those numbers pointed at, and a wrong item could smear its picture across the screen below the view.
- Keys pressed while the game is busy (a step being drawn, a door opening, a spell's flight, a monster's turn) are no longer lost: the game notes
  every key as it goes down and takes them in order, as the PC's keyboard buffer does. Three quick taps of an arrow take three steps.

## 1.1.0 - 2026-12-03

### Added
- Play without a mouse or joystick, as on the PC: "Mouse is OFF" in the camp's Preferences, or M on the title screen. A white frame marks one hand of
  one member: W, S, Z and A move it, U uses the item there, D drops it, T throws it, G picks one up, M works the wall ahead.
- The party's members change places: the right button on a name, then on another; or SHIFT and ALT with 1 to 6. BREAK puts the member back.

### Fixed
- A level's messages ("Fallen rocks block the way.") no longer start with leftover characters of an earlier message.

## 1.0.0 - 2026-12-02

The first release.

### Added
- The whole game, from the intro to the ending, on a CoCo 3 with 512 KB: all twelve levels, character creation, combat,
  magic, camp, one saved game, sound effects, and the AdLib's music in the intro and character creation.
- A 6809 or a Hitachi 6309: the game finds out which and uses the 6309's native mode.
- Play with a mouse or a joystick in the right port; the keyboard moves the party and works the menus.
- CoCo SDC: one file, `EOB.DSK`, that starts by itself when it is mounted as drive 0.
- XRoar: one data file and launchers for macOS, Linux and Windows.
- SuperIDE or Glenside IDE: a card image that lives beside HDB-DOS on a CompactFlash card, built from the source
  (`docs/CARD.md`).
