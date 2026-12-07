#!/usr/bin/env bash
# The distribution folder (build/dist; make dist): a folder a build, each with its README, the licences and the changelog,
# after scripts/n1.sh build and scripts/n1.sh sdc. It holds the game's data: never in the repository, nor in a GitHub
# release (docs/RELEASE.md).
source "$(dirname "$0")/lib.sh"
cd "$ROOT"
d=${DIST:-build/dist}                  # (DIST=: another folder, to try the assembly without touching the release's)
for f in build/n1/CARD0.IMG build/n1/BOOT.BIN build/sdc/EOB.DSK; do [ -f $f ] || { echo "dist: $f is missing: make dist-build"; exit 1; }; done
"$PY" tools/changelog.py check > /dev/null
v=$("$PY" tools/changelog.py version)
vdate=$(sed -n "s/^## $v - \(.*\)$/\1/p" CHANGELOG.md)
for f in build/n1/BOOT.BIN build/sdc/BOOT.BIN; do
  grep -a -q "Version $v" $f || { echo "dist: $f is not version $v"; exit 1; }
done
scripts/handout.sh > /dev/null           # the keys on one page (needs node Playwright, as the whitepaper's PDF)
grep -q "Version $v<" build/handout/controls.html || { echo "dist: the handout is not version $v"; exit 1; }
rm -rf $d
mkdir -p $d/01-coco-sdc $d/02-xroar/roms
cp build/sdc/EOB.DSK tools/pack/STARTUP.CFG $d/01-coco-sdc/   # STARTUP.CFG ready: the card boots the game with no edit
cp build/n1/CARD0.IMG $d/02-xroar/EOB.IMG
cp build/n1/BOOT.BIN tools/pack/Play.command tools/pack/Play.bat $d/02-xroar/
: > $d/02-xroar/roms/PUT-coco3.rom-HERE
for k in 01-coco-sdc:sdc 02-xroar:xroar; do
  f=$d/${k%%:*}
  awk -v line="Version $v ($vdate). What changed in each version: CHANGELOG.txt." 'NR==3{print; print line; print ""; next} {print}' \
    tools/pack/README-${k##*:}.txt > $f/README.txt
  { echo; cat tools/pack/CONTROLS.txt; } >> $f/README.txt
  cp CHANGELOG.md $f/CHANGELOG.txt
  cp build/handout/EOB-CoCo3-Controls.pdf $f/Controls.pdf
  sed "s/SOURCE_TAG/coco3n-v$v/" tools/pack/LICENSES.txt > $f/LICENSES.txt
  docker_run sed -n '/GNU GENERAL PUBLIC LICENSE/,$p' /usr/local/share/doc/cmoc/COPYING > $f/GPL-3.0.txt
  grep -q "Version 3, 29 June 2007" $f/GPL-3.0.txt
done
{ head -1 tools/pack/README-top.md; echo; echo "Version $v ($vdate). What changed in each version: \`CHANGELOG.md\`."; tail -n +2 tools/pack/README-top.md; } > $d/README.md
cp CHANGELOG.md $d/CHANGELOG.md
cp $d/01-coco-sdc/LICENSES.txt $d/LICENSES.txt
echo "$v" > $d/VERSION
"$PY" tools/changelog.py json $d/changelog.json > /dev/null
"$PY" tools/distcheck.py $d
( cd $d && find . -type f ! -name SHA256SUMS | sort | xargs shasum -a 256 > SHA256SUMS )
du -sh $d/*/ | sed 's/^/  /'
echo "dist: $d ready, version $v ($(cd $d && find . -type f | wc -l | tr -d ' ') files)"
