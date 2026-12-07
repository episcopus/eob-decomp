# port.mk: the portable build (playbook 80). Run through `make port` from the repository root.
#
# tools/port/tc2c.py translates the units of port/units.txt from src/ (which it never writes) into
# build/port/gen/. Platform separation (playbook 80): the game (the generated C), the runtime and
# main.c are compiled once, with no platform headers on the include path, and linked twice:
#
#   build/port/eob-port-headless   with port/platform/null.c; needs no SDL; the self-test runs on it
#   build/port/eob-port            with port/platform/sdl_host.c and SDL3 (built when SDL3 is found), and ymfm for sound
#
# make port-hybrid builds the same translation, the runtime and port/runtime/hybrid.c, with TC_HYBRID,
# as the shared library build/port/hybrid/libeobhybrid.so for the per-function test (M2,
# tools/port/hybrid.py): the oracle runs it on its own memory.
#
# port-boundary fails if any file outside port/platform/ includes SDL or calls it, so the boundary stays
# platform.h. The self-test runs on the pinned eob/EOB.EXE (read only); tc2c reads it too, to place
# the string literals where its DGROUP holds them, and reads build/re/eob.json (make overlays) for the
# overlay stub entries and the segment table.

PY ?= python3
CC ?= cc
OUT := build/port
GEN := $(OUT)/gen
OBJ := $(OUT)/obj
UNITS := $(shell sed -e 's/\#.*//' port/units.txt)
HAVE_SDL3 := $(shell pkg-config --exists sdl3 2>/dev/null && echo yes)
SDL_CFLAGS := $(shell pkg-config --cflags sdl3 2>/dev/null)
SDL_LIBS := $(shell pkg-config --libs sdl3 2>/dev/null)
# the OPL2 emulator (`make ymfm`, decision 7): compiled into the window's program, which is silent without it
YMFM := tools/vendor/ymfm/src
HAVE_YMFM := $(if $(wildcard $(YMFM)/ymfm_opl.h),yes)
CXX ?= c++
# gnu99: the generated code uses statement expressions for compound assignments (decision 2)
CFLAGS := -std=gnu99 -O2 -Wall -Wextra -Werror -Wno-unused-value -Wno-parentheses-equality -Iport/include -I$(GEN)
# the generated C keeps every parameter of src/, read or not
GEN_CFLAGS := -Wno-unused-parameter
HEADERS := $(wildcard port/include/*.h port/include/tc/*.h port/asm/*.h port/drivers/*.h)
# the assembly units written in C (M3); tc2c reads their `/*@ */` addresses. OUT and ASM_C can be
# given on the command line, to build a unit being written apart from the others
ASM_C := $(wildcard port/asm/*.c)
# the graphics driver in C (M4): registered at the segment the game loads it at, so tc2c does not read it
DRV_C := $(wildcard port/drivers/*.c)
# the library functions on the machine (M3); tc2c reads their `/*@ 0000:XXXX library */` addresses
LIB_C := $(wildcard port/runtime/tcdos.c port/runtime/tcheap.c)
TC2C_IN := port/units.txt tools/port/tc2c.py port/include/tc/prelude.h $(wildcard port/include/tc/sys/*.h) \
	port/include/tclib.h port/literals.json port/asmdata.json build/re/eob.json eob/EOB.EXE $(wildcard src/*.H src/*.ASM src/far/*.ASM) \
	$(ASM_C) $(LIB_C)

# what the port changes on purpose (port/patches/README.md): tc2c reads a patched copy of these units.
# PORT_PATCHES= on the command line builds the game as the original has it
PORT_PATCHES ?= port/patches/no-manual-check.patch
PATCHED := $(if $(strip $(PORT_PATCHES)),$(shell sed -n 's,^+++ b/,,p' $(PORT_PATCHES)))
UNIT_C := $(foreach u,$(UNITS),$(if $(filter $(u),$(PATCHED)),$(GEN)/patched/$(u),src/$(u)))

# INTRO.EXE's own C units, on the game's copies of the units the two programs share (tools/port/introsrc.py)
INTRO_UNITS := I0892.C IOV0.C
GEN_C := $(addprefix $(GEN)/,$(UNITS:.C=.c) $(INTRO_UNITS:.C=.c)) $(GEN)/units.c $(GEN)/unported.c
# the machine (M3): the vector table, DOS and the BIOS
MACHINE_C := port/runtime/machine.c port/runtime/dos.c port/runtime/bios.c port/runtime/video.c port/runtime/ports.c port/runtime/mouse.c \
	port/runtime/irq.c
HYB := $(OUT)/hybrid
HYB_C := $(GEN_C) $(GEN)/hybrid.c port/runtime/arena.c port/runtime/tclib.c $(LIB_C) port/runtime/hybrid.c $(MACHINE_C) $(ASM_C) \
	$(DRV_C)
HYB_O := $(patsubst %.c,$(HYB)/obj/%.o,$(HYB_C))
CORE_C := port/runtime/arena.c port/runtime/tclib.c $(LIB_C) port/main.c port/start.c port/replay.c port/live.c port/intro.c $(MACHINE_C) $(ASM_C) $(DRV_C)
CORE_O := $(patsubst $(GEN)/%.c,$(OBJ)/gen/%.o,$(GEN_C)) $(patsubst %.c,$(OBJ)/%.o,$(CORE_C))

.PHONY: port port-check port-boundary port-sdl port-hybrid

port: port-boundary $(OUT)/eob-port-headless port-check port-sdl

port-boundary:
	@files=$$(grep -rlE '#include *<SDL|SDL_[A-Za-z]' port --include='*.c' --include='*.h' | grep -v '^port/platform/' || true); \
	if [ -n "$$files" ]; then echo "port: only port/platform/ may use SDL; found in: $$files"; exit 1; fi

# the list of port/asm files this build registers, rewritten (when make reads this file) only when it
# changes, so a build with another list translates again and an unchanged one does not
$(shell mkdir -p $(GEN); echo "$(ASM_C)" | cmp -s - $(GEN)/asm.list || echo "$(ASM_C)" > $(GEN)/asm.list)

# and the patches, the same way: a build with others translates again
$(shell echo "$(PORT_PATCHES)" | cmp -s - $(GEN)/patches.list || echo "$(PORT_PATCHES)" > $(GEN)/patches.list)

# one translation writes every generated file (a stamp: make 3.81 has no grouped targets)
$(GEN)/.stamp: $(TC2C_IN) $(addprefix src/,$(UNITS) $(INTRO_UNITS)) $(GEN)/asm.list $(GEN)/patches.list $(PORT_PATCHES) \
		tools/port/introsrc.py tools/port/patchsrc.py eob/INTRO.EXE
	$(PY) tools/port/introsrc.py $(GEN)/intro
	$(PY) tools/port/patchsrc.py $(GEN)/patched $(PORT_PATCHES)
	$(PY) tools/port/tc2c.py $(TC2C_FLAGS) --out $(GEN) --image eob/EOB.EXE --layout build/re/eob.json --asm $(ASM_C) --lib $(LIB_C) -- \
		$(UNIT_C) $(addprefix $(GEN)/intro/,$(INTRO_UNITS))
	@touch $@

$(GEN_C) $(GEN)/hybrid.c $(GEN)/ported.h: $(GEN)/.stamp

$(OBJ)/gen/%.o: $(GEN)/%.c $(GEN)/ported.h $(HEADERS)
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) $(GEN_CFLAGS) -c -o $@ $<

$(OBJ)/port/platform/sdl_host.o: CFLAGS += $(SDL_CFLAGS) $(if $(HAVE_YMFM),-DTC_SOUND -Iport/platform)
$(OBJ)/port/%.o: port/%.c $(GEN)/ported.h $(HEADERS)
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c -o $@ $<

$(OUT)/eob-port-headless: $(CORE_O) $(OBJ)/port/platform/null.o $(OBJ)/port/platform/files.o
	$(CC) -o $@ $^

SOUND_O := $(if $(HAVE_YMFM),$(OBJ)/port/platform/opl.o $(OBJ)/ymfm/ymfm_opl.o $(OBJ)/ymfm/ymfm_adpcm.o $(OBJ)/ymfm/ymfm_pcm.o)
CXXFLAGS := -std=c++14 -O2 -I$(YMFM) -Iport/platform

$(OBJ)/port/platform/opl.o: port/platform/opl.cpp port/platform/opl.h
	@mkdir -p $(dir $@)
	$(CXX) $(CXXFLAGS) -c -o $@ $<

$(OBJ)/ymfm/%.o: $(YMFM)/%.cpp
	@mkdir -p $(dir $@)
	$(CXX) $(CXXFLAGS) -w -c -o $@ $<

$(OUT)/eob-port: $(CORE_O) $(OBJ)/port/platform/sdl_host.o $(OBJ)/port/platform/files.o $(SOUND_O)
	$(CXX) -o $@ $^ $(SDL_LIBS)

port-check: $(OUT)/eob-port-headless
	$(OUT)/eob-port-headless --self-test eob/EOB.EXE

ifeq ($(HAVE_SDL3),yes)
port-sdl: $(OUT)/eob-port
	@$(if $(HAVE_YMFM),,echo "port: ymfm not found: the game will be silent (make ymfm)")
	@$(PY) tools/port/app.py
else
port-sdl:
	@echo "port: SDL3 not found (pkg-config sdl3): built the headless program only. Ask the human to install SDL3 (macOS: brew install sdl3); do not download it from a tool."
endif

# the hybrid build: position independent, TC_HYBRID (unported.c runs the original's routines)
port-hybrid: $(HYB)/libeobhybrid.so

$(HYB)/obj/%.o: %.c $(GEN)/ported.h $(HEADERS)
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) $(GEN_CFLAGS) -DTC_HYBRID -fPIC -c -o $@ $<

$(HYB)/libeobhybrid.so: $(HYB_O)
	$(CC) -shared -o $@ $^
