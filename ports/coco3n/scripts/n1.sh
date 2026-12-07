#!/usr/bin/env bash
# Step N1: the dungeon's view, native (docs/PLAN.md).
#   scripts/n1.sh build     bake level 1 (tools/nbake.py), assemble the program and the loader, the boot disk and the card
#   scripts/n1.sh check     build, then boot it in headless MAME as a user would (Disk BASIC, LOADM"BOOT":EXEC), walk
#                           (lua/n1.lua), time every redraw, and compare every screen with the baker's (tools/n1check.py)
#   scripts/n1.sh exit      (step N7e) N7's exit test alone, on the last build and the main session's card
#   scripts/n1.sh sound     (step N8a) the dungeon's sound alone, on the last build: every song against the model
#   scripts/n1.sh play      build, then an XRoar window (UP forward, DOWN back, LEFT and RIGHT sideways, F1 and F2 turn;
#                           the host's mouse is the right joystick port: the pointer, and a click on the arrows walks);
#                           SAVE=file starts from another PC saved game, CARRY=item with that item on the pointer,
#                           CPU=6309 on XRoar's Hitachi 6309 (boot1 puts it in its native mode, with its patches)
#   scripts/n1.sh card      (step N9a) the game for a SuperIDE's CompactFlash card beside HDB-DOS (build/card/EOBIDE.IMG,
#                           tools/ncard.py puts it on the card); TEST=1 its proof in MAME
# FM=0 for any of them: the Tandy design's music in the intro and character creation (step N8b, N8c) in place of the
# AdLib's (docs/PLAN.md 4.8, the music of record)
# KEYS="UP F2 ..." for check: the keys pressed, one redraw each (default: a walk of level 1's first corridors,
# then N through the other eleven levels and P back to level 1, a step and a turn on each);
# then POKES (default 40) places over the level where the harness sets the party and redraws.
source "$(dirname "$0")/lib.sh"
cd "$ROOT"
O=${N1_OUT:-build/n1}                   # (step N9a) build/card, build/cardtest: scripts/n1.sh card
CMOC_FLAGS="-O2 -fomit-frame-pointer${MPI_QUIT:+ -DMPI_QUIT=$MPI_QUIT}${SDC:+ -DSDC_QUIT}"   # CMOC's flags as the bake-off chose (docs/PLAN.md 4.5)
# (step N9a) a card for HDB-DOS: CARD_BASE, the card sector of the image's sector 0 (src/kern/ide.asm); MPI_RUN and MPI_QUIT,
# the Multi-Pak's selects (src/boot/boot1.asm, src/rules/save.c); CARD_PREFIX, the sectors before the image on MAME's disk
IDEDEF="${CARD_BASE:+--define=CARD_BASEH=$((${CARD_BASE:-0} >> 16)) --define=CARD_BASEL=$((${CARD_BASE:-0} & 65535))}"

# (release 1.0) SDC=1: the game for a CoCo SDC (scripts/n1.sh sdc): its driver in ide.asm's place, the loader's and the
# quit's SDC parts; in MAME, which has no SDC, lua/sdc.lua's model of it on the image (tools/sdcimg.py) in the CHD's place
DRIVER=ide; BOOTDEF=""
[ -z "${SDC:-}" ] || { DRIVER=sdc; BOOTDEF="--define=SDC"; }
hard() { [ -n "${SDC:-}" ] || printf -- '-hard3 /work/%s' "$1"; }          # MAME's disk
sdcenv() { [ -z "${SDC:-}" ] || printf 'N1_SDC=/work/%s' "$1"; }           # or the model's
# the disk DST read back after a run: the card image in OUT
rdcard() {
  if [ -n "${SDC:-}" ]; then tail -c +161281 $1 > $2
  else docker_run sh -c "chdman extracthd -f -i $1 -o $2 > /dev/null"; unprefix $2; fi
}

# MAME's disk SRC (a card image) as the CHD DST: after CARD_PREFIX sectors of zeros when set (the card's base), the
# geometry CHS (tools/card.py --chs: cylinders of 63 sectors, one head) longer by as many cylinders
mkchd() {
  local src=$1 chs; chs=$(cat $3)
  if [ -n "${SDC:-}" ]; then cat $O/BOOT.DSK $1 > $2; return; fi
  if [ -n "${CARD_PREFIX:-}" ]; then
    src=$(dirname $2)/disk-$(basename $1)
    { head -c $((CARD_PREFIX * 512)) /dev/zero; cat $1; } > $src
    chs="$((${chs%%,*} + CARD_PREFIX / 63)),${chs#*,}"
  fi
  docker_run sh -c "chdman createhd -f -c none -i $src -o $2 -chs $chs -ss 512 > /dev/null"
}
# a disk read back from MAME: the card image again, after CARD_PREFIX's sectors (which must still be zeros)
unprefix() {
  [ -n "${CARD_PREFIX:-}" ] || return 0
  "$PY" -c "import sys; b = open(sys.argv[1], 'rb').read(); n = int(sys.argv[2]) * 512; assert b[:n].count(0) == n, 'n1: the game wrote before its card base'; open(sys.argv[1], 'wb').write(b[n:])" $1 $CARD_PREFIX
}
what=${1:-build}
[ "${FM:-1}" = 1 ] && CMOC_FLAGS="$CMOC_FLAGS -DFM_SOUND"
# the intro's timeline on the CoCo (scripts/n1.sh introtime): each mixer takes its own share of the CPU, so its own
ITIMING=tools/intro_timing.txt
[ "${FM:-1}" = 1 ] && ITIMING=tools/intro_timing_fm.txt

# (the AdLib's music, docs/PLAN.md 4.8) what its build reads that this port does not make: ymfm, the DOS port's captures
# of character creation's music and click, and its unpatched rebuild of INTRO.EXE
# the root's products the bake reads
inputs() {
  local f miss=0
  for f in "$ROOT/../../build/port/dgroup.bin|make port-image" "$ROOT/../../build/re/intro-overlays/ovl00.bin|make overlays"; do
    [ -f "${f%%|*}" ] || { echo "n1: ${f%%|*} is missing: ${f##*|} (at the repository root)"; miss=1; }
  done
  [ $miss = 0 ] || exit 1
}

fminputs() {
  local f miss=0
  for f in "$ROOT/../../tools/vendor/ymfm/src/ymfm_opl.cpp|make ymfm (at the repository root)" \
           "$CLIPS/game020/adlib.txt|make -C ports/dos sound" "$CLIPS/game076/adlib.txt|make -C ports/dos sound" \
           "$ROOT/../dos/build/ref/INTRO.EXE|make -C ports/dos ref"; do
    [ -f "${f%%|*}" ] || { echo "n1: ${f%%|*} is missing: ${f##*|}"; miss=1; }
  done
  [ $miss = 0 ] || { echo "n1: (FM=0 builds the Tandy design's music without them)"; exit 1; }
}

# the OPL2 tool on ymfm, the chargen music's reduction, the mixer, FMM.BIN
CLIPS=$ROOT/../dos/build/sound/clips
fmbuild() {
  inputs
  local Y=$ROOT/../../tools/vendor/ymfm/src
  mkdir -p build/fm $O/fm
  if [ ! -x build/fm/fmscan ] || [ tools/fm/fmscan.cpp -nt build/fm/fmscan ]; then
    c++ -O2 -std=c++17 -I$Y -o build/fm/fmscan tools/fm/fmscan.cpp $Y/ymfm_opl.cpp $Y/ymfm_adpcm.cpp $Y/ymfm_pcm.cpp
  fi
  "$PY" tools/nfm.py chargen $CLIPS/game020/adlib.txt $CLIPS/game076/adlib.txt $O/fm/chargen.wav --dir $O/fm
  docker_run lwasm --6809 -fdecb -I$O/fm -Isrc/kern -o $O/fm/sndf.decb --list=$O/fm/sndf.lst --symbols src/kern/sndf.asm
  "$PY" tools/nfm.py pack $O/fm/sndf.decb $O/fm $O/FMM.BIN
}

build() {
  [ "${FM:-1}" = 1 ] && fminputs
  mkdir -p $O/rules
  RULES_C=$("$PY" tools/nrules.py files)  # the rules' C (src/rules/), in their banks (tools/nrules.py BANKS)
  # the saved game, native (step N5b): the fixture, or for play SAVE= (a PC EOBDATA.SAV) and CARRY= (an item on the
  # pointer at the start); the check always takes the fixture, which its model draws
  # (release 1.0) with no saved game at hand (N1_SAVE=none, or a clone with none in eob/), CARD.IMG is the release
  # card, CARD0.IMG: a new game, and no harness
  local save=${N1_SAVE:-$ROOT/../../eob/EOBDATA.SAV}
  [ -f "$save" ] || save=
  if [ -n "$save" ]; then
    "$PY" tools/nsave.py import "$save" $O/SAVE.DAT ${N1_CARRY:+--carry $N1_CARRY}
    "$PY" tools/nsave.py levels "$save" $O/LEVELS.TMP   # (step N6c) the levels' state, the card's ninth file
  fi
  "$PY" tools/nsave.py new $O/NEW.DAT    # (step N7d3) a new game's state, the card's twentieth file
  "$PY" tools/nbake.py level 1 $O --png > $O/bake.log
  "$PY" tools/nrules.py levmon $O        # the levels' monster records, the card's eighth file (step N5g)
  "$PY" tools/nrules.py gdata $O         # the game's data the rules read, from the pinned files ($O/rules/gdata.c
                                         # and the others), and the level's addresses from level.inc (glevel.h)
  # (step N8a) the dungeon's sound player first: a level's pack that fills its page carries its first bytes
  "$PY" tools/nsound.py asm $O/sndd.asm
  docker_run lwasm --6809 -fdecb -I$O -Isrc/kern -o $O/SOUND.BIN --list=$O/sndp.lst --symbols src/kern/sndp.asm
  # (step N8b) character creation's sound: the Tandy design's streams (from ports/dos's SN.DAT) and the mixer, SNDM.BIN
  "$PY" tools/nsound.py start $O/sndmd.asm
  docker_run lwasm --6809 -fdecb -I$O -Isrc/kern -o $O/sndm.decb --list=$O/sndm.lst --symbols src/kern/sndm.asm
  "$PY" tools/nsound.py pack $O/sndm.decb $O/SNDM.BIN
  if [ "${FM:-1}" = 1 ]; then
    # the AdLib's own music for character creation (tools/nfm.py, src/kern/sndf.asm): FMM.BIN in
    # SNDM.BIN's place on the card, the start built with FM_SOUND
    fmbuild
    cp $O/FMM.BIN $O/SNDM.BIN
  fi
  if [ ! -f $O/LEVELS.PAK ] || [ ! -f $O/NPCS.BIN ] || [ $O/SOUND.BIN -nt $O/LEVELS.PAK ] || [ tools/nbake.py -nt $O/LEVELS.PAK ] || [ tools/npal.py -nt $O/LEVELS.PAK ] || [ tools/nslots.py -nt $O/LEVELS.PAK ] || [ tools/nui.py -nt $O/LEVELS.PAK ]; then
    "$PY" tools/nbake.py levels $O/LEVELS.PAK         # (and, step N7c2, NPCS.BIN: the panels' NPC pictures)
  fi
  if [ ! -f $O/TITLE.DAT ] || [ tools/nstart.py -nt $O/TITLE.DAT ] || [ tools/nui.py -nt $O/TITLE.DAT ]; then
    "$PY" tools/nstart.py dat $O/TITLE.DAT          # (step N7d1) the title's screen and colours, the card's eighteenth file
  fi
  if [ ! -f $O/CHARGEN.DAT ] || [ tools/nchargen.py -nt $O/CHARGEN.DAT ] || [ tools/nui.py -nt $O/CHARGEN.DAT ]; then
    "$PY" tools/nchargen.py dat $O/CHARGEN.DAT      # (step N7d2) character creation's pages and shapes, the nineteenth
  fi
  docker_run sh -c "set -e
    lwasm --6809 -fobj -Isrc/kern $IDEDEF -o $O/ide.o src/kern/$DRIVER.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -Isrc/rules -o $O/n1.o --list=$O/n1.lst --symbols src/kern/n1.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -o $O/ui.o --list=$O/ui.lst --symbols src/kern/ui.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -o $O/text.o --list=$O/text.lst --symbols src/kern/text.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -o $O/ptr.o --list=$O/ptr.lst --symbols src/kern/ptr.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -o $O/pcut.o --list=$O/pcut.lst --symbols src/kern/pcut.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -o $O/inv.o --list=$O/inv.lst --symbols src/kern/inv.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -Isrc/rules -o $O/menu.o --list=$O/menu.lst --symbols src/kern/menu.asm
    lwasm --6809 -fobj -I$O -Isrc/kern -Isrc/rules -o $O/fx.o --list=$O/fx.lst --symbols src/kern/fx.asm
    lwasm --6809 -fobj -Isrc/kern -o $O/snd.o --list=$O/snd.lst --symbols src/kern/snd.asm
    lwlink --format=decb --script=src/kern/n1.link --map=$O/n1.map -o $O/GAME.BIN $O/n1.o $O/ui.o $O/text.o $O/ptr.o $O/inv.o $O/menu.o $O/fx.o $O/ide.o $O/pcut.o $O/snd.o
    (cd $O/rules && for c in $RULES_C; do s=/work/src/rules/\$c.c; [ -f \$s ] || s=\$c.c; cmoc --void-target $CMOC_FLAGS -I/work/src/rules -I. -S \$s; done)
"
  "$PY" tools/nrules.py split $O         # the banks: far calls, the heads, the link script, the kernel's addresses
  "$PY" tools/nrules.py plant $O         # and split's planted faults caught
  docker_run sh -c "set -e
    for f in $RULES_C rtab; do lwasm --6809 -fobj -Isrc/rules -o $O/rules/\$f.o $O/rules/\$f.asm; done
    lwasm --6809 -fobj -Isrc/rules -Isrc/kern -I$O/rules -I$O -o $O/rules/rcom.o src/rules/rcom.asm
    lwasm --6809 -fobj -Isrc/rules -I$O/rules -I$O -o $O/rules/pblit.o src/rules/pblit.asm
    lwasm --6809 -fobj -Isrc/rules -I$O/rules -I$O -o $O/rules/ttext.o src/rules/ttext.asm
    lwlink --format=decb --script=$O/rules/rules.link --map=$O/rules.map -o $O/RULES.BIN -L/usr/local/share/cmoc/lib \
      $O/rules/rtab.o $O/rules/rcom.o $O/rules/pblit.o $O/rules/ttext.o $(for c in $RULES_C; do printf '%s ' $O/rules/$c.o; done)-lcmoc-crt-void"
  "$PY" tools/nrules.py map $O
  # the loader (src/boot/boot1.asm), with the 6309's patches (src/boot/p6309.asm at the kernel's and the common bank's
  # addresses, from their maps: tools/n6309.py), and the title LOADM shows (tools/nboot.py)
  printf 'VERTXT  MACRO\n        fcc     "Version %s"\n        ENDM\n' "$(cat VERSION)" > $O/version.inc
  "$PY" tools/n6309.py inc $O/n1.map $O/rules.map $O/k6309.inc
  docker_run sh -c "set -e
    lwasm --6309 -fdecb -I$O -o $O/p6309.bin --list=$O/p6309.lst --symbols src/boot/p6309.asm
    lwasm --6309 -fobj -Isrc/kern --define=IDE_6309 $IDEDEF -o $O/ideb.o src/kern/$DRIVER.asm
    lwasm --6309 -fobj -Isrc/kern -I$O $BOOTDEF ${MPI_RUN:+--define=MPI_RUN=$MPI_RUN} -o $O/boot1.o --list=$O/boot1.lst --symbols src/boot/boot1.asm
    lwlink --format=decb --script=src/boot/boot1.link --map=$O/boot1.map -o $O/BOOT1.BIN $O/boot1.o $O/ideb.o"
  "$PY" tools/n6309.py list $O/p6309.bin
  "$PY" tools/nboot.py splash $O/BOOT1.BIN $O/BOOT.BIN
  docker_run sh -c "set -e
    rm -f $O/BOOT.DSK
    decb dskini $O/BOOT.DSK
    decb copy -2 -b $O/BOOT.BIN $O/BOOT.DSK,BOOT.BIN"
  if [ -n "${SDC:-}" ]; then    # (release 1.0) the autostart: an ASCII BASIC program (tools/sdcimg.py)
    "$PY" tools/sdcimg.py autoexec $O/AUTOEXEC.BAS
    docker_run decb copy -0 -a $O/AUTOEXEC.BAS $O/BOOT.DSK,AUTOEXEC.BAS
  fi
  # (step N8c) the intro: INTRO.EXE recorded in the oracle (once: tools/nintro.py record), packed (the op stream, the
  # pictures in the CoCo's colours, the sound), its player assembled with the kernel's ide_read, INTRO.DAT
  mkdir -p $O/intro
  [ -f $O/intro/rec.pkl ] || "$PY" tools/nintro.py record $O/intro/rec.pkl
  "$PY" tools/nintro.py pack $O/intro/rec.pkl $O/intro/x $ITIMING
  local idef=""
  if [ "${FM:-1}" = 1 ]; then
    # (the AdLib's music) the AdLib driver given the intro's calls on the CoCo's timeline (tools/nfmcap.py), reduced
    # (tools/nfm.py intro), the mixer assembled for the intro (src/kern/sndf.asm INTRO): snd.bin in the Tandy's place
    mkdir -p $O/intro/fm
    "$PY" tools/nfmcap.py intro $O/intro/rec.pkl $ITIMING $O/intro/fm/intro.txt
    "$PY" tools/nfm.py intro $O/intro/fm/intro.txt $O/intro/fm/intro.wav $O/intro/fm
    docker_run lwasm --6809 -fdecb -I$O/intro/fm -Isrc/kern --define=INTRO -o $O/intro/fm/sndf.decb \
      --list=$O/intro/fm/sndf.lst --symbols src/kern/sndf.asm
    "$PY" tools/nfm.py pack $O/intro/fm/sndf.decb $O/intro/fm $O/intro/snd.bin
    idef=--define=FM_SOUND
  fi
  "$PY" tools/nintro.py ops $O/intro
  "$PY" tools/nintro.py inc $O/intro/intro.inc
  docker_run lwasm --6309 -fdecb -I$O/intro -Isrc/kern $idef --define=IDE_READ=$((16#$(awk '/Symbol: ide_read /{print $NF}' $O/n1.map))) \
    -o $O/intro/intro.decb --list=$O/intro/intro.lst --symbols src/kern/intro.asm
  "$PY" tools/nintro.py dat $O/intro/intro.decb $O/intro $O/INTRO.DAT
  "$PY" tools/bank.py $O/GAME.BIN $O/START.IMG $("$PY" tools/nrules.py banks $O) 19:6000=$O/SOUND.BIN
  cat $O/PANELS.IMG $O/ENDING.IMG > $O/PANELS.BIN   # (step N7c4b) bank 12, then bank 13 (menu.asm movl 26)
  cat $O/TITLE.IMG $O/CHARGEN.IMG $O/CHARGEN2.IMG > $O/TITLE.BIN    # (step N7d2) banks 14, 15, 16 (startc.c r_title)
  [ -z "$save" ] || "$PY" tools/card.py image $O/CARD.IMG --file GAME.BIN=$O/GAME.BIN --file START.IMG=$O/START.IMG --file LEVELS.PAK=$O/LEVELS.PAK --file SAVE.DAT=$O/SAVE.DAT --file RULES3B.BIN=$O/RULES3B.IMG --file RULES3C.BIN=$O/RULES3C.IMG --file RULES3D.BIN=$O/RULES3D.IMG --file LEVMON.BIN=$O/LEVMON.BIN --file LEVELS.TMP=$O/LEVELS.TMP --file RULES3E.BIN=$O/RULES3E.IMG --file SAVELV.DAT=$O/LEVELS.TMP --file TESTS.BIN=$O/TESTS.IMG --file PANELS.BIN=$O/PANELS.BIN --file PANELS.DAT=$O/PANELS.DAT --file NPCS.BIN=$O/NPCS.BIN --file PARTY.BIN=$O/PARTY.BIN --file TITLE.BIN=$O/TITLE.BIN --file TITLE.DAT=$O/TITLE.DAT --file CHARGEN.DAT=$O/CHARGEN.DAT --file NEW.DAT=$O/NEW.DAT --file SNDM.BIN=$O/SNDM.BIN --file INTRO.DAT=$O/INTRO.DAT --chs $O/chs.txt
  # (step N7d1) the same card with no saved game: SAVE.DAT's room, not there (the title's message, lua/n1.lua N1_TITLE0).
  # (release 1.0) It is the card that is given out (scripts/n1.sh release): nothing of any saved game (the levels' state
  # blank, which a new game writes as it goes) and no harness (TESTS.BIN's room, not there)
  head -c 61440 /dev/zero > $O/BLANK.TMP
  "$PY" tools/card.py image $O/CARD0.IMG --file GAME.BIN=$O/GAME.BIN --file START.IMG=$O/START.IMG --file LEVELS.PAK=$O/LEVELS.PAK --file SAVE.DAT=:10 --file RULES3B.BIN=$O/RULES3B.IMG --file RULES3C.BIN=$O/RULES3C.IMG --file RULES3D.BIN=$O/RULES3D.IMG --file LEVMON.BIN=$O/LEVMON.BIN --file LEVELS.TMP=$O/BLANK.TMP --file RULES3E.BIN=$O/RULES3E.IMG --file SAVELV.DAT=$O/BLANK.TMP --file TESTS.BIN=:8 --file PANELS.BIN=$O/PANELS.BIN --file PANELS.DAT=$O/PANELS.DAT --file NPCS.BIN=$O/NPCS.BIN --file PARTY.BIN=$O/PARTY.BIN --file TITLE.BIN=$O/TITLE.BIN --file TITLE.DAT=$O/TITLE.DAT --file CHARGEN.DAT=$O/CHARGEN.DAT --file NEW.DAT=$O/NEW.DAT --file SNDM.BIN=$O/SNDM.BIN --file INTRO.DAT=$O/INTRO.DAT --chs $O/chs0.txt > /dev/null
  [ -n "$save" ] || { cp $O/CARD0.IMG $O/CARD.IMG; cp $O/chs0.txt $O/chs.txt; echo "n1: no saved game: CARD.IMG is CARD0.IMG"; }
  echo "n1: $(cat $O/bake.log)"
  echo "n1: GAME.BIN $(wc -c < $O/GAME.BIN) bytes, START.IMG $(wc -c < $O/START.IMG) bytes"
}

# (step N7e) N7's exit test (tools/nexit.py), in legs: for each, the original EOB.EXE (the oracle) loads the leg's
# input, walks Wa and saves (P); loads P, walks Wb and saves (b); the CoCo, on a card with P, loads it from its title,
# walks Wb and saves (lua/n1.lua N1_EXIT); its save exported (C2); the original loads C2 and saves (c). Leg "one": the
# fixture on level 1; leg "four": the fixture's party at level 4's start (another wall set, the boot on a level other
# than 1). Then the main session's save, exported (M), loaded and saved by the original (m)
exitleg() {   # name input Wa Wb
  local L=$O/exit/$1
  mkdir -p $L/shots
  "$PY" tools/nexit.py pc "$2" $L/a --keys "$3" || return 1
  "$PY" tools/nexit.py pc $L/a/EOBDATA.SAV $L/b --keys "$4" || return 1
  "$PY" tools/nsave.py lcw $L/a/EOBDATA.SAV $L/b/EOBDATA.SAV || return 1   # (the original's own packing)
  "$PY" tools/nsave.py import $L/a/EOBDATA.SAV $L/SAVE.DAT
  "$PY" tools/nsave.py levels $L/a/EOBDATA.SAV $L/LEVELS.TMP
  "$PY" tools/card.py image $L/CARD.IMG --file GAME.BIN=$O/GAME.BIN --file START.IMG=$O/START.IMG --file LEVELS.PAK=$O/LEVELS.PAK --file SAVE.DAT=$L/SAVE.DAT --file RULES3B.BIN=$O/RULES3B.IMG --file RULES3C.BIN=$O/RULES3C.IMG --file RULES3D.BIN=$O/RULES3D.IMG --file LEVMON.BIN=$O/LEVMON.BIN --file LEVELS.TMP=$L/LEVELS.TMP --file RULES3E.BIN=$O/RULES3E.IMG --file SAVELV.DAT=$L/LEVELS.TMP --file TESTS.BIN=$O/TESTS.IMG --file PANELS.BIN=$O/PANELS.BIN --file PANELS.DAT=$O/PANELS.DAT --file NPCS.BIN=$O/NPCS.BIN --file PARTY.BIN=$O/PARTY.BIN --file TITLE.BIN=$O/TITLE.BIN --file TITLE.DAT=$O/TITLE.DAT --file CHARGEN.DAT=$O/CHARGEN.DAT --file NEW.DAT=$O/NEW.DAT --file SNDM.BIN=$O/SNDM.BIN --file INTRO.DAT=$O/INTRO.DAT --chs $L/chs.txt > /dev/null
  mkchd $L/CARD.IMG $L/CARD.chd $L/chs.txt
  docker_run env $(sdcenv $L/CARD.chd) N1_OUT=/work/$L/shots N1_KEYS="$4" N1_EXIT="$("$PY" tools/n1check.py saves)" \
    mame ${MACHINE:-coco3} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
      -flop1 /work/$O/BOOT.DSK $(hard $L/CARD.chd) -video none -sound none -nothrottle -skip_gameinfo -window \
      -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
      -seconds_to_run 300 -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" > $L/mame.log
  rdcard $L/CARD.chd $L/card-after.img
  "$PY" tools/card.py extract $L/card-after.img $L/card-after > /dev/null
  "$PY" tools/nsave.py export $L/card-after/SAVE.DAT $L/card-after/SAVELV.DAT $L/C2.SAV || return 1
  "$PY" tools/nexit.py pc $L/C2.SAV $L/c || return 1
}
exitcheck() {
  local E=$O/exit rc=0
  rm -rf $E && mkdir -p $E
  "$PY" tools/nsave.py lcw $(find build/levd -name LEVELS.TMP 2>/dev/null | head -200) "$ROOT/../../tests/sessions/fixtures/EOBDATA.SAV" || rc=1
  "$PY" tools/nsave.py check "$ROOT/../../tests/sessions/fixtures/EOBDATA.SAV" || rc=1
  exitleg one "$ROOT/../../tests/sessions/fixtures/EOBDATA.SAV" "RIGHT F2 UP UP UP F1 UP" "F2 F2 UP UP F1 DOWN LEFT" || rc=1
  "$PY" tools/nexit.py start "$ROOT/../../tests/sessions/fixtures/EOBDATA.SAV" 4 $E/start4.SAV
  exitleg four $E/start4.SAV "LEFT UP UP RIGHT F2" "F1 UP UP UP UP UP UP" || rc=1
  if [ -f $O/card-after/SAVE.DAT ]; then                   # (the main session's card, read back after it)
    "$PY" tools/nsave.py export $O/card-after/SAVE.DAT $O/card-after/SAVELV.DAT $E/M.SAV || rc=1
    "$PY" tools/nexit.py pc $E/M.SAV $E/m || rc=1
  fi
  "$PY" tools/n1check.py $E/one/shots --save $E/one/a/EOBDATA.SAV || rc=1   # (the CoCo's screens, the model's, of P's party)
  "$PY" tools/n1check.py $E/four/shots --save $E/four/a/EOBDATA.SAV || rc=1
  "$PY" tools/nexit.py check $E || rc=1
  return $rc
}

# (step N8a) the dungeon's sound: the model's songs (tools/nsound.py check), then a session of its own from the boot
# (lua/n1.lua N1_SND): every reachable song asked for as the rules ask, the FIRQ's tone changes and the DAC's samples
# against the model's (tools/nsound.py dac), a WAV of each for listening ($O/snd/song-ADDR.wav)
soundcheck() {
  "$PY" tools/nsound.py check || return 1
  mkchd $O/CARD.IMG $O/CARD.chd $O/chs.txt
  rm -rf $O/snd && mkdir -p $O/snd
  docker_run env $(sdcenv $O/CARD.chd) N1_OUT=/work/$O/snd N1_TITLE="ENTER" N1_PTR="$("$PY" tools/nchargen.py ptr)" N1_KEYS=" " \
    N1_SND="$("$PY" tools/nsound.py specs)" N1_SNDT="$("$PY" tools/nsound.py taps $O/n1.map)" N1_SNDONLY=1 \
    mame ${MACHINE:-coco3} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
      -flop1 /work/$O/BOOT.DSK $(hard $O/CARD.chd) -video none -sound none -nothrottle -skip_gameinfo -window \
      -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
      -seconds_to_run 400 -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" > $O/snd.log
  grep "^K " $O/snd/snd.txt
  grep -q "^END SYNCS 1 " $O/snd/snd.txt || { echo "n1: the sound's timeline started again (snd.txt END)"; return 1; }
  "$PY" tools/nsound.py dac $O/snd
}

# (step N8c) the intro played whole from the boot (lua/n1.lua N1_INTRO), each mark's screen against the op stream
introcheck() {
  mkchd $O/CARD.IMG $O/CARD.chd $O/chs.txt
  rm -rf $O/intro/s && mkdir -p $O/intro/s
  local sndenv
  if [ "${FM:-1}" = 1 ]; then sndenv="N1_FM=$("$PY" tools/nfm.py taps $O/intro/fm/sndf.lst)"
  else sndenv="N1_INTROSND=$("$PY" tools/nintro.py taps $O/intro/intro.lst)"; fi
  docker_run env $(sdcenv $O/CARD.chd) N1_CLK=$([ "${FM:-1}" = 1 ] && echo 26 || echo 10) N1_OUT=/work/$O/intro/s N1_INTRO=1 ${N1_INTRODBG:+N1_INTRODBG=1} ${N1_INTROPROF:+N1_INTROPROF=1} ${N1_INTROTIME:+N1_INTROTIME=1} "$sndenv" \
    mame ${MACHINE:-coco3} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
      -flop1 /work/$O/BOOT.DSK $(hard $O/CARD.chd) -video none -sound none -nothrottle -skip_gameinfo -window \
      -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
      ${WAV:+-wavwrite /work/$O/intro/s/intro.wav} -seconds_to_run ${INTRO_SECS:-700} -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" > $O/intro.log
  grep "^n1:" $O/intro.log
  local rc=0
  if [ -n "${N1_INTROTIME:-}" ]; then return 0; fi
  "$PY" tools/nintro.py check $O/intro $O/intro/s || rc=1
  if [ "${FM:-1}" = 1 ]; then
    "$PY" tools/nfm.py check --intro $O/intro/fm/intro.txt - $O/intro/s || rc=1
  else
    "$PY" tools/nintro.py sndcheck $O/intro/rec.pkl $O/intro/s $ITIMING || rc=1
  fi
  return $rc
}

case $what in
  build) build ;;
  exit) exitcheck ;;
  fm)     # (the AdLib's music) character creation's session (title0's, from the boot) with the FM mixer's ticks logged
          # (lua/n1.lua N1_FM) and MAME's sound written (fm.wav); its ticks against the model (tools/nfm.py check)
    L=build/fm/session
    rm -rf $L && mkdir -p $L
    mkchd $O/CARD0.IMG $L/CARD0.chd $O/chs0.txt
    docker_run env $(sdcenv $L/CARD0.chd) N1_OUT=/work/$L N1_TITLE0=1 N1_PTR="$("$PY" tools/nchargen.py ptr)" N1_SEEDAT=0x$(awk '/Symbol: _r_seed / {print $NF}' $O/rules.map) \
      N1_FM="$("$PY" tools/nfm.py taps $O/fm/sndf.lst)" \
      mame ${MACHINE:-coco3} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
        -flop1 /work/$O/BOOT.DSK $(hard $L/CARD0.chd) -video none -sound none -nothrottle -skip_gameinfo -window \
        -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
        -wavwrite /work/$L/fm.wav -seconds_to_run ${SECS:-1200} -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" > $L/mame.log || true
    "$PY" tools/nchargen.py check $L || true
    "$PY" tools/nfm.py check $CLIPS/game020/adlib.txt $CLIPS/game076/adlib.txt $L ;;
  cgkeys) # (step N9c, by hand) character creation from the keyboard alone (lua/n1.lua N1_CGKEYS): from the title on a
          # card with no saved game, the keys of KEYS in turn, the screen after each in build/cgkeys
    L=build/cgkeys
    rm -rf $L && mkdir -p $L
    mkchd $O/CARD0.IMG $L/CARD0.chd $O/chs0.txt
    docker_run env $(sdcenv $L/CARD0.chd) N1_OUT=/work/$L N1_TITLE0=1 N1_PTR="$("$PY" tools/nchargen.py ptr)" N1_CGKEYS="$KEYS" \
      mame ${MACHINE:-coco3} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
        -flop1 /work/$O/BOOT.DSK $(hard $L/CARD0.chd) -video none -sound none -nothrottle -skip_gameinfo -window \
        -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
        -seconds_to_run ${SECS:-900} -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" > $L/mame.log || true
    ls $L/*.png | wc -l ;;
  boot)   # the start as the player sees it: snapshots every BOOT_STEP s from the LOADM to the intro (lua/boot.lua),
          # in build/boot/<LABEL>; MACHINE=coco3h runs it on MAME's 6309, RAM=128K on a machine too small
    L=build/boot/${LABEL:-now}
    rm -rf $L && mkdir -p $L
    mkchd $O/CARD.IMG $O/CARD.chd $O/chs.txt
    docker_run env $(sdcenv $O/CARD.chd) BOOT_OUT=/work/$L BOOT_STEP=${BOOT_STEP:-0.5} BOOT_LIMIT=${BOOT_LIMIT:-20} BOOT_AFTER=${BOOT_AFTER:-0} \
      mame ${MACHINE:-coco3} -rompath /work/roms -ramsize ${RAM:-512K} -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
        -flop1 /work/$O/BOOT.DSK $(hard $O/CARD.chd) -video none -sound none -nothrottle -skip_gameinfo -window \
        -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
        -seconds_to_run 90 -autoboot_script /work/lua/boot.lua 2>&1 | grep -v -E "^Average|^ALSA" || true
    tail -3 $L/boot.txt ;;
  prof)   # where the time goes: the saved game loaded from the title, a walk of KEYS (level 1's corridors), a sample of
          # the CPU's place each frame (lua/n1.lua N1_PROF), named by tools/nprof.py; the redraws' times from the log.
          # MACHINE=coco3h on MAME's 6309. On its own card (build/prof/LABEL), the last build's
    L=build/prof/${LABEL:-${MACHINE:-coco3}}
    rm -rf $L && mkdir -p $L
    mkchd $O/CARD.IMG $L/CARD.chd $O/chs.txt
    docker_run env $(sdcenv $L/CARD.chd) N1_OUT=/work/$L N1_PROF=1 N1_PTR="$("$PY" tools/nchargen.py ptr)" ${TRACE:+N1_TRACE=1} \
      N1_KEYS="${KEYS:-UP UP F2 UP UP UP F1 F1 UP UP DOWN LEFT RIGHT F2 F2 UP UP UP F1 UP UP UP UP F2 UP UP}" \
      mame ${MACHINE:-coco3} ${TRACE:+-debug -debugger none} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
        -flop1 /work/$O/BOOT.DSK $(hard $L/CARD.chd) -video none -sound none -nothrottle -skip_gameinfo -window \
        -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
        -seconds_to_run 300 -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" > $L/mame.log || true
    grep -E "redraws|first view|title's menu" $L/mame.log || true
    "$PY" tools/nprof.py $L/prof.txt --magic 4E31 --top ${TOP:-25} ;;
  repro)  # a play note reproduced (lua/n1.lua N1_PLAY: PLAY="m:cell:dir:hex c:jx,jy,b k:KEY o:addr:hex w:s ..."), the
          # saved game loaded from the title, the clock running; snapshots in build/repro/LABEL, the last build's card
    L=build/repro/${LABEL:-now}
    rm -rf $L && mkdir -p $L
    mkchd $O/CARD.IMG $L/CARD.chd $O/chs.txt
    monsat=$(awk '/^L_MONS/ {sub(/\$/, "0x", $3); print $3}' $O/level.inc)
    docker_run env $(sdcenv $L/CARD.chd) N1_OUT=/work/$L N1_PTR="$("$PY" tools/nchargen.py ptr)" ${TITLE:+N1_TITLE="$TITLE"} N1_KEYS=" " N1_MONSAT="$monsat" N1_PLAY="$PLAY" ${WATCH:+N1_WATCH=$WATCH} ${MEM:+N1_PLAYMEM="$MEM"} \
      N1_PLAYSTEP=${STEP:-0.1} mame ${MACHINE:-coco3} ${TRACE:+-debug -debugger none} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide \
        -ext:multi:slot4 fdc -flop1 /work/$O/BOOT.DSK $(hard $L/CARD.chd) -video none -sound none -nothrottle \
        -skip_gameinfo -window -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame \
        -diff_directory /tmp/mamediff -seconds_to_run 600 -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" > $L/mame.log || true
    tail -2 $L/play.txt ;;
  sound) soundcheck ;;
  intro) introcheck ;;
  introtime)   # (step N8c) the intro's timing measured on the CoCo ($ITIMING), then the build again
    N1_INTROTIME=1 introcheck
    "$PY" tools/nintro.py timing $O/intro $O/intro/s $ITIMING
    build ;;
  check)  # NOBUILD=1: the last build; MAIN_ONLY=1: the main session alone; PROF=1: with lua/n1.lua's N1_PROF
    [ -n "${NOBUILD:-}" ] || build
    mkchd $O/CARD.IMG $O/CARD.chd $O/chs.txt
    rm -rf $O/shots && mkdir -p $O/shots
    pokes=$("$PY" tools/n1check.py pokes ${POKES:-40})
    doors=$("$PY" tools/n1check.py doors ${DOORS:-1 4 8 10})
    maze=$(awk '/^L_MAZE/ {sub(/\$/, "0x", $3); print $3}' $O/level.inc)
    monsat=$(awk '/^L_MONS/ {sub(/\$/, "0x", $3); print $3}' $O/level.inc)
    flagsat=$(awk '/^L_FLAGS/ {sub(/\$/, "0x", $3); print $3}' $O/level.inc)
    mons=$("$PY" tools/n1check.py mons)
    party=$("$PY" tools/n1check.py party)
    text=$("$PY" tools/n1check.py text)
    clicks=$("$PY" tools/n1check.py clicks)
    spells=$("$PY" tools/n1check.py spells)   # (lists 2a, 3a) clicks with the spell panel up
    keypress=$("$PY" tools/n1check.py keys)   # (step N5b7) keys through the nodes
    inv=$("$PY" tools/n1check.py inv)
    rules=$("$PY" tools/nrules.py specs)
    carry=$("$PY" tools/n1check.py carry)
    drops=$("$PY" tools/n1check.py drops)
    flights=$("$PY" tools/nfx.py spec)   # (step N5h) the things in flight the check draws
    bursts=$("$PY" tools/nfx.py bspec)   # and the bursts
    flashes=$("$PY" tools/nfx.py xspec)  # and the flashes and the flames
    timed=$("$PY" tools/nrules.py timed)
    saves=$("$PY" tools/n1check.py saves)    # (step N7a) the camp's Game Options' buttons
    ptr=$("$PY" tools/nchargen.py ptr)       # (step N7d4) the pointer's places on the start's screens
    docker_run env $(sdcenv $O/CARD.chd) N1_OUT=/work/$O/shots ${PROF:+N1_PROF=1} N1_TITLE="DOWN DOWN DOWN UP DOWN J:trow1 J:trow0 M M J:park" N1_PTR="$ptr" N1_TIMED="$timed" ${N1_DEBUG:+N1_DEBUG=1} ${KEYS:+N1_KEYS="$KEYS"} N1_POKES="$pokes" N1_DOORS="$doors" N1_MAZE="$maze" N1_MONS="$mons" N1_MONSAT="$monsat" N1_MAZEAT="$maze" N1_FLAGSAT="$flagsat" N1_PARTY="$party" N1_TEXT="$text" N1_CLICKS="$clicks" N1_SPELLS="$spells" N1_KEYPRESS="$keypress" N1_INV="$inv" N1_RULES="$rules" N1_CARRY="$carry" N1_DROPS="$drops" N1_FLIGHTS="$flights" N1_BURSTS="$bursts" N1_FLASHES="$flashes" N1_STAIRS="$("$PY" tools/n1check.py stairs)" N1_WALLS="$("$PY" tools/n1check.py walls)" N1_SAVES="$saves" N1_SCRIBE="$("$PY" tools/n1check.py scribe)" N1_PANELS="$("$PY" tools/n1check.py panels)" N1_PORTAL="$("$PY" tools/n1check.py portal)" N1_ENDING="$("$PY" tools/n1check.py ending)" \
      mame ${MACHINE:-coco3} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
        -flop1 /work/$O/BOOT.DSK $(hard $O/CARD.chd) -video none -sound none -nothrottle -skip_gameinfo -window \
        -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
        -seconds_to_run 1500 -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" | tee $O/mame.log
    [ -z "${MAIN_ONLY:-}" ] || exit 0
    rc=0                                   # (every part run, the first failure not stopping the rest)
    "$PY" tools/n1check.py $O/shots || rc=1
    "$PY" tools/nrules.py check $O/shots/rules.txt $O/shots/timed.txt $O/shots/mtest.txt || rc=1
    # (step N7a) the card as the session left it: the save it wrote, the levels the load copied back
    rdcard $O/CARD.chd $O/card-after.img
    rm -rf $O/card-after && "$PY" tools/card.py extract $O/card-after.img $O/card-after > /dev/null
    "$PY" tools/nrules.py saves $O/shots/saves.txt $O/card-after || rc=1
    "$PY" tools/nrules.py scribe $O/shots/scribe.txt "$("$PY" tools/n1check.py scribe)" || rc=1
    "$PY" tools/nrules.py panels $O/shots/panels.txt || rc=1
    grep -q "^ENDING ok" $O/shots/ending.txt 2>/dev/null || { echo "n1: the ending did not start Disk BASIC again"; rc=1; }
    # (step N6) the scripts' check, a session of its own from the boot (lua/n1.lua N1_STEST), on a fresh card: the main
    # session wrote LEVELS.TMP (step N6c), and MAME writes the card's image itself
    mkchd $O/CARD.IMG $O/CARD.chd $O/chs.txt
    rm -rf $O/stest && mkdir -p $O/stest
    docker_run env $(sdcenv $O/CARD.chd) N1_OUT=/work/$O/stest N1_KEYS=" " N1_STEST="$("$PY" tools/nrules.py stest)" N1_MAZEAT="$maze" N1_FLAGSAT="$flagsat" N1_QUIT="$saves" \
      mame ${MACHINE:-coco3} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
        -flop1 /work/$O/BOOT.DSK $(hard $O/CARD.chd) -video none -sound none -nothrottle -skip_gameinfo -window \
        -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
        -seconds_to_run 900 -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" | tee $O/stest.log
    "$PY" tools/nrules.py stest $O/stest/stest.txt || rc=1
    grep -q "^QUIT ok" $O/stest/quit.txt 2>/dev/null || { echo "n1: Quit Game did not start Disk BASIC again"; rc=1; }
    # (step N7d1) the title on a card with no saved game (lua/n1.lua N1_TITLE0): the message, then EXIT TO DOS
    mkchd $O/CARD0.IMG $O/CARD0.chd $O/chs0.txt
    rm -rf $O/title0 && mkdir -p $O/title0
    if [ "${FM:-1}" = 1 ]; then sndenv="N1_FM=$("$PY" tools/nfm.py taps $O/fm/sndf.lst)"
    else sndenv="N1_SNDM=$("$PY" tools/nsound.py mixtaps $O/sndm.lst)"; fi
    docker_run env $(sdcenv $O/CARD0.chd) N1_OUT=/work/$O/title0 N1_TITLE0=1 N1_PTR="$ptr" N1_SEEDAT=0x$(awk '/Symbol: _r_seed / {print $NF}' $O/rules.map) \
      "$sndenv" \
      mame ${MACHINE:-coco3} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot1 ide -ext:multi:slot4 fdc \
        -flop1 /work/$O/BOOT.DSK $(hard $O/CARD0.chd) -video none -sound none -nothrottle -skip_gameinfo -window \
        -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
        -seconds_to_run 1200 -autoboot_script /work/lua/n1.lua 2>&1 | grep -v -E "^Average|^ALSA" | tee $O/title0.log
    "$PY" tools/n1check.py $O/title0 || rc=1
    grep -q "^TITLE0 ok" $O/title0/title0.txt 2>/dev/null || { echo "n1: EXIT TO DOS did not start Disk BASIC"; rc=1; }
    "$PY" tools/nchargen.py check $O/title0 || rc=1    # (step N7d2) then character creation, from the boot again
    "$PY" tools/nchargen.py golden || rc=1             # and its model against the PC's golden screens
    if [ "${FM:-1}" = 1 ]; then                         # (the AdLib's music) its sound against the mixer's model
      "$PY" tools/nfm.py check $CLIPS/game020/adlib.txt $CLIPS/game076/adlib.txt $O/title0 || rc=1
    else
      "$PY" tools/nsound.py mixcheck $O/title0 || rc=1  # (step N8b) its sound against the DOS port's player
    fi
    exitcheck || rc=1                                  # (step N7e) N7's exit test
    soundcheck || rc=1                                 # (step N8a) the dungeon's sound
    introcheck || rc=1                                 # (step N8c) the intro, its marks and its sound
    exit $rc
    ;;
  play)
    N1_SAVE=${SAVE:+$(realpath "$SAVE")} N1_CARRY=${CARRY:-}       # SAVE: absolute, or from ports/coco3n
    build
    exec xroar -m coco3 ${CPU:+-machine-cpu $CPU} -rompath "$(rom_dir):$(rom_dir)/coco_fdc" -ram 512 -ram-init clear -tv-input rgb -joy-right mjoy0 \
      -cart mpi -mpi-load-cart 0=ide -mpi-load-cart 3=rsdos -mpi-slot 3 \
      -load-fd0 $O/BOOT.DSK -no-disk-write-back -load-hd0 $O/CARD.IMG -type 'LOADM"BOOT":EXEC\r'
    ;;
  card)   # (step N9a) the game for a CompactFlash card that HDB-DOS also uses (tools/ncard.py, docs/PLAN.md 4.10): built
          # again in build/card with the card's place in it (CARD_BASE: the first sector of the drive after the boot
          # drive), then EOBIDE.IMG (the boot drive with BOOT.BIN, then the card image in whole drives) and ide.env.
          # IDE_HDB_OFFSET (339420 = $052DDC, the SuperIDE sheet's 256 MB card), IDE_DRIVE (the boot drive, default 210),
          # IDE_SLOT (the SuperIDE's Multi-Pak slot, default 1: both selects there, so Quit Game ends at HDB-DOS); SAVE=
          # a PC EOBDATA.SAV as for play (default the fixture's). TEST=1: build/cardtest, a place past 65,536 sectors
          # (the base's high byte and its carry), the emulators' Multi-Pak, then the whole check on a MAME disk that
          # holds the card image there (zeros before it, still zeros after)
    if [ -n "${TEST:-}" ]; then
      out=build/cardtest; off=128961; drv=2; slot=1; run=48; quit=51
    else
      out=build/card; off=${IDE_HDB_OFFSET:-339420}; drv=${IDE_DRIVE:-210}; slot=${IDE_SLOT:-1}
      run=$(( (slot - 1) * 17 )); quit=$run
    fi
    base=$((off + drv * 630 + 630))
    if [ ! -d $out ] && [ -d build/n1 ]; then      # the slow parts' caches from the last build (the intro's recording)
      mkdir -p $out
      rsync -a --exclude shots --exclude exit --exclude wav --exclude 'card-after*' --exclude stest --exclude title0 \
        --exclude snd --exclude '*.chd' build/n1/ $out/
    fi
    N1_OUT=$out CARD_BASE=$base MPI_RUN=$run MPI_QUIT=$quit N1_SAVE=${SAVE:+$(realpath "$SAVE")} "$ROOT/scripts/n1.sh" build
    "$PY" tools/ncard.py pack $out/BOOT.DSK $out/CARD.IMG $out/EOBIDE.IMG --hdb-offset $off --drive $drv --slot $slot
    if [ -n "${TEST:-}" ]; then
      NOBUILD=1 N1_OUT=$out CARD_BASE=$base CARD_PREFIX=$base MPI_RUN=$run MPI_QUIT=$quit "$ROOT/scripts/n1.sh" check
    fi ;;
  sdc)    # (release 1.0) the game for a CoCo SDC (docs/PLAN.md 4.11): built in build/sdc with its driver, then EOB.DSK, the
          # one file (tools/sdcimg.py): from CARD0.IMG, so no saved game. TEST=1: the whole check on it in MAME with
          # lua/sdc.lua's model, then the autostart and the quit (N1_AUTO: RUN"AUTOEXEC" from Disk BASIC)
    if [ ! -d build/sdc ] && [ -d build/n1 ]; then      # the slow parts' caches from the last build (as card)
      mkdir -p build/sdc
      rsync -a --exclude shots --exclude exit --exclude wav --exclude 'card-after*' --exclude stest --exclude title0 \
        --exclude snd --exclude '*.chd' build/n1/ build/sdc/
    fi
    export SDC=1 N1_OUT=build/sdc
    "$ROOT/scripts/n1.sh" build
    "$PY" tools/sdcimg.py pack build/sdc/BOOT.DSK build/sdc/CARD0.IMG build/sdc/EOB.DSK
    if [ -n "${TEST:-}" ]; then
      rc=0
      NOBUILD=1 "$ROOT/scripts/n1.sh" check || rc=1
      "$ROOT/scripts/n1.sh" auto || rc=1
      exit $rc
    fi ;;
  auto)   # (release 1.0, SDC=1 N1_OUT=build/sdc) EOB.DSK as it is given out: RUN"AUTOEXEC" as the SDC's Disk BASIC does, the title's
          # EXIT TO DOS, whose cold start ends at BASIC's OK; RUN"AUTOEXEC" again as that cold start would: it stops at once
          # (the flag), and a second time: the game (lua/auto.lua)
    L=$O/auto
    rm -rf $L && mkdir -p $L
    cp $O/EOB.DSK $L/EOB.DSK
    head -c 161280 $O/EOB.DSK > $L/DISK.DSK
    docker_run env N1_SDC=/work/$L/EOB.DSK N1_OUT=/work/$L N1_PTR="$("$PY" tools/nchargen.py ptr)" \
      mame ${MACHINE:-coco3} -rompath /work/roms -ramsize 512K -ext multi -ext:multi:slot4 fdc \
        -flop1 /work/$L/DISK.DSK -video none -sound none -nothrottle -skip_gameinfo -window \
        -nvram_directory /tmp/mame -cfg_directory /tmp/mame -homepath /tmp/mame -diff_directory /tmp/mamediff \
        -seconds_to_run 400 -autoboot_script /work/lua/auto.lua 2>&1 | grep -v -E "^Average|^ALSA" | tee $L/mame.log
    cat $L/auto.txt
    grep -q "^AUTO ok" $L/auto.txt ;;
  *) echo "n1.sh: build, check, exit, sound, intro, boot, play, card or sdc" >&2; exit 2 ;;
esac
