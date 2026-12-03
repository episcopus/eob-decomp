@echo off
rem Eye of the Beholder in XRoar for Windows: xroar.exe in this folder or on the PATH
cd /d "%~dp0"
xroar -m coco3 -ram 512 -ram-init clear -tv-input rgb -rompath roms -cart ide -load-hd0 EOB.IMG -joy-right mjoy0 -run BOOT.BIN %*
