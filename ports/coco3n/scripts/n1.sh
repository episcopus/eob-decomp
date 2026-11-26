#!/usr/bin/env bash
# Step N1: the dungeon's view, native (docs/PLAN.md).
#   scripts/n1.sh build     bake level 1 (tools/nbake.py), assemble the program and the loader, the boot disk and the card
#   scripts/n1.sh check     build, then boot it in headless MAME as a user would (Disk BASIC, LOADM"BOOT":EXEC), walk
#                           (lua/n1.lua), time every redraw, and compare every screen with the baker's (tools/n1check.py)
#   scripts/n1.sh play      build, then an XRoar window (UP forward, DOWN back, LEFT and RIGHT sideways, F1 and F2 turn;
#                           the host's mouse is the right joystick port: the pointer, and a click on the arrows walks)
# KEYS="UP F2 ..." for check: the keys pressed, one redraw each (default: a walk of level 1's first corridors,
# then N through the other eleven levels and P back to level 1, a step and a turn on each);
# then POKES (default 40) places over the level where the harness sets the party and redraws.
source "$(dirname "$0")/lib.sh"
cd "$ROOT"
O=build/n1
RULES_C="dice"                          # the rules' C (src/rules/), CMOC's flags as the bake-off chose (docs/PLAN.md 4.5)
CMOC_FLAGS="-O2 -fomit-frame-pointer"
what=${1:-build}

build() {
  mkdir -p $O
  "$PY" tools/nbake.py level 1 $O --png > $O/bake.log
  if [ ! -f $O/LEVELS.PAK ] || [ tools/nbake.py -nt $O/LEVELS.PAK ] || [ tools/npal.py -nt $O/LEVELS.PAK ] || [ tools/nslots.py -nt $O/LEVELS.PAK ] || [ tools/nui.py -nt $O/LEVELS.PAK ]; then
    "$PY" tools/nbake.py levels $O/LEVELS.PAK
  fi
  docker_run sh -c "set -e
    lwasm --6809 -fobj -Isrc/kern -o $O/ide.o src/kern/ide.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -Isrc/rules -o $O/n1.o --list=$O/n1.lst --symbols src/kern/n1.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -o $O/ui.o --list=$O/ui.lst --symbols src/kern/ui.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -o $O/text.o --list=$O/text.lst --symbols src/kern/text.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -o $O/ptr.o --list=$O/ptr.lst --symbols src/kern/ptr.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -o $O/inv.o --list=$O/inv.lst --symbols src/kern/inv.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -o $O/menu.o --list=$O/menu.lst --symbols src/kern/menu.asm
    lwlink --format=decb --script=src/kern/n1.link --map=$O/n1.map -o $O/GAME.BIN $O/n1.o $O/ui.o $O/text.o $O/ptr.o $O/inv.o $O/menu.o $O/ide.o
    for c in $RULES_C; do cmoc --void-target $CMOC_FLAGS -c -o $O/\$c.o src/rules/\$c.c; done
    lwasm --6809 -fobj -o $O/rhead.o src/rules/rhead.asm
    lwlink --format=decb --script=src/rules/rules.link --map=$O/rules.map -o $O/RULES.BIN -L/usr/local/share/cmoc/lib \
      $O/rhead.o $(for c in $RULES_C; do printf '%s ' $O/$c.o; done)-lcmoc-crt-void
    lwasm --6809 -fobj -Isrc/kern -o $O/boot1.o src/boot/boot1.asm
    lwlink --format=decb --script=src/boot/boot1.link --map=$O/boot1.map -o $O/BOOT1.BIN $O/boot1.o $O/ide.o
    rm -f $O/BOOT.DSK
    decb dskini $O/BOOT.DSK
    decb copy -2 -b $O/BOOT1.BIN $O/BOOT.DSK,BOOT.BIN"
  "$PY" tools/nrules.py map $O/rules.map
  "$PY" tools/bank.py $O/GAME.BIN $O/START.IMG $O/RULES.BIN
  "$PY" tools/card.py image $O/CARD.IMG --file GAME.BIN=$O/GAME.BIN --file START.IMG=$O/START.IMG --file LEVELS.PAK=$O/LEVELS.PAK --chs $O/chs.txt
  echo "n1: $(cat $O/bake.log)"
  echo "n1: GAME.BIN $(wc -c < $O/GAME.BIN) bytes, START.IMG $(wc -c < $O/START.IMG) bytes"
}

case $what in
  build) build ;;
  check)
    build
    docker_run sh -c "chdman createhd -f -c none -i $O/CARD.IMG -o $O/CARD.chd -chs \$(cat $O/chs.txt) -ss 512 > /dev/null"
    rm -rf $O/shots && mkdir -p $O/shots
    pokes=$("$PY" tools/n1check.py pokes ${POKES:-40})
    doors=$("$PY" tools/n1check.py doors ${DOORS:-1 4 8 10})
    maze=$(awk '/^L_MAZE/ {sub(/\$/, "0x", $3); print $3}' $O/level.inc)
    monsat=$(awk '/^L_MONS/ {sub(/\$/, "0x", $3); print $3}' $O/level.inc)
    mons=$("$PY" tools/n1check.py mons)
    party=$("$PY" tools/n1check.py party)
    text=$("$PY" tools/n1check.py text)
    clicks=$("$PY" tools/n1check.py clicks)
    inv=$("$PY" tools/n1check.py inv)
    rules=$("$PY" tools/nrules.py specs)
    docker_run env N1_OUT=/work/$O/shots ${N1_DEBUG:+N1_DEBUG=1} ${KEYS:+N1_KEYS="$KEYS"} N1_POKES="$pokes" N1_DOORS="$doors" N1_MAZE="$maze" N1_MONS="$mons" N1_MONSAT="$monsat" N1_PARTY="$party" N1_TEXT="$text" N1_CLICKS="$clicks" N1_INV="$inv" N1_RULES="$rules" \
      mame coco3 -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
        -flop1 /work/$O/BOOT.DSK -hard3 /work/$O/CARD.chd -video none -sound none -nothrottle -skip_gameinfo -window \
        -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
        -seconds_to_run 480 -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" | tee $O/mame.log
    "$PY" tools/n1check.py $O/shots
    "$PY" tools/nrules.py check $O/shots/rules.txt
    ;;
  play)
    build
    exec xroar -m coco3 -rompath "$(rom_dir):$(rom_dir)/coco_fdc" -ram 512 -ram-init clear -tv-input rgb -joy-right mjoy0 \
      -cart mpi -mpi-load-cart 0=ide -mpi-load-cart 3=rsdos -mpi-slot 3 \
      -load-fd0 $O/BOOT.DSK -no-disk-write-back -load-hd0 $O/CARD.IMG -type 'LOADM"BOOT":EXEC\r'
    ;;
  *) echo "n1.sh: build, check or play" >&2; exit 2 ;;
esac
