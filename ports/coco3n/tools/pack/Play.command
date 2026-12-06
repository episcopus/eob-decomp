#!/bin/sh
# Eye of the Beholder in XRoar (macOS: double-click; Linux: sh Play.command). Options after it go to XRoar:
#   ./Play.command -machine-cpu 6309
cd "$(dirname "$0")" || exit 1
ROMS="$PWD/roms:$HOME/.xroar/roms:/opt/homebrew/share/xroar/roms:/usr/local/share/xroar/roms:/usr/share/xroar/roms"
# Without the CoCo 3 ROM XRoar starts anyway, on a black screen: say so instead.
found=
IFS=:; for d in $ROMS; do
  for f in "$d"/coco3*.rom "$d"/COCO3*.ROM; do [ -f "$f" ] && found=1; done
done; unset IFS
if [ -z "$found" ]; then
  echo "The CoCo 3 ROM is missing. Put coco3.rom in the roms folder beside Play.command"
  echo "($PWD/roms) or in ~/.xroar/roms, then start Play.command again."
  exit 1
fi
exec xroar -m coco3 -ram 512 -ram-init clear -tv-input rgb -rompath "$ROMS" -cart ide -load-hd0 EOB.IMG -joy-right mjoy0 -run BOOT.BIN "$@"
