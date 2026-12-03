#!/bin/sh
# Eye of the Beholder in XRoar (macOS: double-click; Linux: sh Play.command). Options after it go to XRoar:
#   ./Play.command -machine-cpu 6309
cd "$(dirname "$0")" || exit 1
exec xroar -m coco3 -ram 512 -ram-init clear -tv-input rgb -rompath "$PWD/roms:$HOME/.xroar/roms:/opt/homebrew/share/xroar/roms:/usr/local/share/xroar/roms:/usr/share/xroar/roms" -cart ide -load-hd0 EOB.IMG -joy-right mjoy0 -run BOOT.BIN "$@"
