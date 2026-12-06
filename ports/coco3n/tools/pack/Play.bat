@echo off
rem Eye of the Beholder in XRoar for Windows: xroar.exe in this folder or on the PATH
cd /d "%~dp0"
rem Without the CoCo 3 ROM XRoar starts anyway, on a black screen: say so instead.
if not exist roms\coco3*.rom (
  echo The CoCo 3 ROM is missing. Put coco3.rom in the roms folder beside Play.bat, then start Play.bat again.
  pause
  exit /b 1
)
xroar -m coco3 -ram 512 -ram-init clear -tv-input rgb -rompath roms -cart ide -load-hd0 EOB.IMG -joy-right mjoy0 -run BOOT.BIN %*
