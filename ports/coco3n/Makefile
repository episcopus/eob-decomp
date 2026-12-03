# ports/coco3n: the native CoCo 3 port (README.md, docs/PLAN.md). Every path is relative to this directory.
PY := ../../.venv/bin/python -W ignore

.PHONY: help n1 n1-check n1-play n1-card n1-card-check bake-check viewref palette

help:
	@echo "make n1          bake level 1, assemble, the boot disk and the card (build/n1)"
	@echo "make n1-check    boot it in headless MAME, walk, time the redraws, every screen against the baker's"
	@echo "make n1-play     the same in an XRoar window (UP, DOWN, LEFT, RIGHT, F1, F2; the mouse is the pointer)"
	@echo "                 [SAVE=a PC EOBDATA.SAV] [CARRY=an item index: on the pointer at the start, e.g. 356]"
	@echo "                 [CPU=6309: XRoar's Hitachi 6309]"
	@echo "                 FM=0 before any of these: the Tandy design's music in place of the AdLib's (docs/PLAN.md 4.8)"
	@echo "make n1-card     the game for a SuperIDE's CompactFlash card beside HDB-DOS: build/card/EOBIDE.IMG (tools/ncard.py)"
	@echo "                 [IDE_DRIVE=210] [IDE_HDB_OFFSET=339420] [IDE_SLOT=1] [SAVE=a PC EOBDATA.SAV]"
	@echo "make n1-card-check  the same at a test place (past 65,536 sectors) and the whole check on it in MAME"
	@echo "make bake-check [N=1]  the baked tables against the decomp's view model, walls and decorations, every cell and facing"
	@echo "make viewref     the view model against the host port's walk playtest screenshots"
	@echo "make palette [N=1]  level N's two palettes (docs/PLAN.md 4.1): the play screen beside the VGA's, and the errors"

n1:
	scripts/n1.sh build

n1-check:
	scripts/n1.sh check

n1-play:
	scripts/n1.sh play

n1-card:
	scripts/n1.sh card

n1-card-check:
	TEST=1 scripts/n1.sh card

bake-check:
	$(PY) tools/nbake.py check $(or $(N),1)

viewref:
	$(PY) tools/viewref.py 1 ../../build/port/playtest/walk/*.png ../../build/port/playtest/door-lever/0[1-9]*.png --all --slots --out build/n1/viewref

N ?= 1
palette:
	mkdir -p build
	$(PY) tools/npal.py show $(N) build/palette-$(N).png
	$(PY) tools/npal.py study $(N)
