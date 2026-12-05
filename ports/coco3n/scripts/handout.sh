#!/bin/sh
# handout.sh: the keyboard controls on one printed page (make handout): tools/pack/controls.html with VERSION filled
# in, rendered by the whitepaper's Chromium (../../tools/handbook/shot.mjs, node Playwright: HANDBOOK_NODE_MODULES).
# Writes build/handout/EOB-CoCo3-Controls.pdf and a PNG of it to look at. The PDF's two dates are the release's (its
# heading in CHANGELOG.md; today while it is unreleased), at midnight, so the same source makes the same file (scripts/dist.sh
# puts it in each folder as Controls.pdf).
set -e
cd "$(dirname "$0")/.."
NM=${HANDBOOK_NODE_MODULES:-$HOME/.npm/_npx/e41f203b7505f1fb/node_modules}
[ -d "$NM/playwright" ] || { echo "handout: no playwright in $NM (set HANDBOOK_NODE_MODULES)"; exit 2; }
O=build/handout
mkdir -p $O
sed "s/{{VERSION}}/$(cat VERSION)/g" tools/pack/controls.html > $O/controls.html
HANDBOOK_NODE_MODULES=$NM node ../../tools/handbook/shot.mjs pdf $O/controls.html $O/EOB-CoCo3-Controls.pdf
v=$(cat VERSION)
d=$(sed -n "s/^## $v - \([0-9-]*\)$/\1/p" CHANGELOG.md | tr -d -)
[ -n "$d" ] || d=$(date +%Y%m%d)
LC_ALL=C perl -pi -e "s/\((D:)\d{14}(\+00'00')\)/(\${1}${d}000000\$2)/g" $O/EOB-CoCo3-Controls.pdf
[ "$(LC_ALL=C grep -a -c "D:${d}000000" $O/EOB-CoCo3-Controls.pdf)" -ge 1 ] || { echo "handout: the PDF's dates were not set"; exit 1; }
HANDBOOK_NODE_MODULES=$NM node ../../tools/handbook/shot.mjs png $O/controls.html $O/controls.png 736
echo "handout: $O/EOB-CoCo3-Controls.pdf"
