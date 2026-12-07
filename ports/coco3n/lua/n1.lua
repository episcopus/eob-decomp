-- n1.lua: step N1 in headless MAME (scripts/n1.sh check). Boots as a user would (Disk BASIC types
-- LOADM"BOOT":EXEC), waits for the program's "N1", then presses each key of N1_KEYS, waits for the
-- redraw it causes and saves a snapshot (NN-KEY.png in N1_OUT) with the party's cell and facing in
-- N1_OUT/shots.txt. Every redraw is timed by two write taps: the program counts a draw's start at
-- $F0 and its showing (after the flip at the vertical sync) at $F1 (src/kern/n1.asm).
local m = manager.machine
pcall(function() m.ioport.ports[":screen_config"].fields["Monitor Type"].user_value = 1 end)
local sp = m.devices[":maincpu"].spaces["program"]
if os.getenv("N1_SDC") then dofile("/work/lua/sdc.lua") end   -- (release 1.0) the CoCo SDC's model
local out = os.getenv("N1_OUT")
local keys = os.getenv("N1_KEYS") or
  "UP UP F2 UP UP UP F1 F1 UP UP DOWN LEFT RIGHT F2 F2 UP UP UP F1 UP UP UP UP F2 UP UP" ..
  string.rep(" N UP F2", 11) .. " N P P UP N N UP"
local fields = {UP = {3, 0x08}, DOWN = {3, 0x10}, LEFT = {3, 0x20}, RIGHT = {3, 0x40}, F1 = {6, 0x20}, F2 = {6, 0x40},
  N = {1, 0x40}, P = {2, 0x01}, SPACE = {3, 0x80}, ENTER = {6, 0x01}, BREAK = {6, 0x04}, R = {2, 0x04},
  M = {1, 0x20}, F = {0, 0x40}, K = {1, 0x08}, A = {0, 0x02}, B = {0, 0x04}, C = {0, 0x08}, D = {0, 0x10},
  E = {0, 0x20}, G = {0, 0x80}, H = {1, 0x01}, I = {1, 0x02}, O = {1, 0x80}, F1 = {6, 0x20}, F2 = {6, 0x40},
  S = {2, 0x08}, T = {2, 0x10}, U = {2, 0x20}, W = {2, 0x80}, Z = {3, 0x04}}
local function field(row, mask)
  for name, f in pairs(m.ioport.ports[":row" .. row].fields) do
    if f.mask == mask and name ~= "Keyboard" then return f end
  end
  error("no field " .. mask .. " in row " .. row)
end
local log = assert(io.open(out .. "/shots.txt", "w"))
-- every shot is logged with the pointer's place as the program has it (src/kern/ptr.asm p_x, p_y): A=x,y
-- (step N5d) and the level's monsters (L_MONS, N1_MONSAT: 300 bytes, the rules' view of them) as L=hex when they
-- changed
local monsat = tonumber(os.getenv("N1_MONSAT") or "0")
local lastmons = ""
local function logw(line)
  local px, py = (sp:read_u8(0x1B00) << 8) | sp:read_u8(0x1B01), sp:read_u8(0x1B02)
  local mons = ""
  if monsat ~= 0 then
    -- (read once the level's tables are mapped again: the interface maps its own page at $2000 for a moment, settle)
    local w0 = m.time:as_double()
    while (sp:read_u8(0xFFA1) & 0x3F) ~= 0x20 and m.time:as_double() - w0 < 2 do emu.wait(0.001) end
    local t = {}
    for i = 0, 299 do t[#t + 1] = string.format("%02x", sp:read_u8(monsat + i)) end
    local hx = table.concat(t)
    if hx ~= lastmons then
      lastmons = hx
      mons = " L=" .. hx
    end
  end
  log:write(line:gsub("\n$", "") .. string.format(" A=%d,%d", px, py) .. mons .. "\n")
end
-- the mouse: the right joystick port (step N4c). A reading j (0 to 63) is the stick at 16 * j + 8 of
-- MAME's 0 to 1023; the stick parked at (63, 63) until the clicks, the pointer at (315, 196)
-- (step N8b) N1_SNDM "AMP2 INC0 INC1 INC2 AMP0 AMP1": character creation's mixer (src/kern/sndm.asm), while the start runs
-- (until the dungeon's "N1"): each tick's tones ("M step0 step1 step2 amp0 amp1 amp2", logged as amp2, the tick's last
-- operand, is written) and each request of the start's C ("R kind", S_RQ $30), to sndm.txt
do
  local a2, i0, i1, i2, a0, a1 = string.match(os.getenv("N1_SNDM") or "", "(%x+) (%x+) (%x+) (%x+) (%x+) (%x+)")
  if a2 then
    a2, i0, i1, i2, a0, a1 = tonumber(a2, 16), tonumber(i0, 16), tonumber(i1, 16), tonumber(i2, 16), tonumber(a0, 16),
      tonumber(a1, 16)
    local ml = assert(io.open(out .. "/sndm.txt", "w"))
    local function started() return sp:read_u8(0xFE) == 0x4E and sp:read_u8(0xFF) == 0x31 end
    local function w16(a) return (sp:read_u8(a) << 8) | sp:read_u8(a + 1) end
    sndm_taps = {
      sp:install_write_tap(a2, a2, "sndmtick", function(o, d, mk)
        if not started() then
          ml:write(string.format("M %d %d %d %d %d %d\n", w16(i0), w16(i1), w16(i2), sp:read_u8(a0), sp:read_u8(a1), d))
          ml:flush()
        end
      end),
      sp:install_write_tap(0x30, 0x3F, "sndmreq", function(o, d, mk)
        if os.getenv("N1_SNDMDBG") and o ~= 0x30 and not started() then
          ml:write(string.format("W %04X %02X pc %04X\n", o, d, m.devices[":maincpu"].state["PC"].value)); ml:flush()
        end
        if o == 0x30 and (d == 0xA1 or d == 0xA2) and not started() then
          ml:write(string.format("R %d\n", d - 0xA0)); ml:flush()
        end
      end)}
  end
end
-- (the AdLib's music) N1_FM "TICKN VREC NV": character creation's FM mixer (src/kern/sndf.asm), while the
-- start runs: at each tick's last write (tickn) the live voices ("F" then "voice:table:level:step"
-- each, from the tick's block in slot 3) and each request of the start's C ("R kind", S_RQ $30), to fm.txt
do
  local c2, vrec, nv = string.match(os.getenv("N1_FM") or "", "(%x+) (%x+) (%x+)")
  if c2 then
    c2, vrec, nv = tonumber(c2, 16), tonumber(vrec, 16), tonumber(nv, 16)
    local fl = assert(io.open(out .. "/fm.txt", "w"))
    fm_acks = 0
    local function started() return sp:read_u8(0xFE) == 0x4E and sp:read_u8(0xFF) == 0x31 end
    local function w16(a) return (sp:read_u8(a) << 8) | sp:read_u8(a + 1) end
    fm_taps = {
      sp:install_write_tap(c2, c2, "fmtick", function(o, d, mk)
        if started() or sp:read_u8(0x33) ~= 1 or (sp:read_u8(0xFFA3) & 0x3F) ~= 0x14 then return end
        local t = {"F", string.format("%.5f %d", m.time:as_double(), fm_acks)}
        fm_acks = 0
        for v = 0, nv - 1 do
          local r = vrec + 22 * v
          if sp:read_u8(r) ~= 0 then
            t[#t + 1] = string.format("%d:%d:%d:%d", v, w16(r + 8) & 0x3FF, sp:read_u8(r + 10), w16(r + 14))
          end
        end
        fl:write(table.concat(t, " ") .. "\n")
        fl:flush()
      end),
      sp:install_read_tap(0xFF93, 0xFF93, "fmack", function(o, d, mk) fm_acks = fm_acks + 1; return d end),
      sp:install_write_tap(0x30, 0x30, "fmreq", function(o, d, mk)
        if (d == 0xA1 or d == 0xA2 or d == 0xA3) and not started() then
          fl:write(string.format("R %d\n", d - 0xA0)); fl:flush()
        end
      end)}
  end
end
if os.getenv("N1_PROF") then                 -- (a profile) the CPU's place and slots 1 to 4 each frame: prof.txt
  local pf = assert(io.open(out .. "/prof.txt", "w"))  -- (tools/nprof.py names them)
  emu.register_periodic(function()
    pf:write(string.format("%04X %02X %02X %02X %02X %02X%02X\n", m.devices[":maincpu"].state["PC"].value,
      sp:read_u8(0xFFA1) & 0x3F, sp:read_u8(0xFFA2) & 0x3F, sp:read_u8(0xFFA3) & 0x3F, sp:read_u8(0xFFA4) & 0x3F,
      sp:read_u8(0xFE), sp:read_u8(0xFF)))
  end)
end
if os.getenv("N1_SNDMDBG") then              -- (debug) the mixer's code watched, the CPU's place logged
  local img = io.open("/work/build/n1/SNDM.BIN", "rb"):read("*a")
  local dl = assert(io.open(out .. "/sndmdbg.txt", "w"))
  local live, bad = false, false
  emu.register_periodic(function()
    if bad then return end
    local pc = m.devices[":maincpu"].state["PC"].value
    if sp:read_u8(0x33) == 1 then live = true end
    if live then
      for a = 0x0200, 0x03FF do
        if sp:read_u8(a) ~= img:byte(0x3E00 + a - 0x0200 + 1) then
          dl:write(string.format("t %.3f: $%04X is %02X, not %02X; pc %04X s %04X mmu %02X %02X %02X %02X ff91 %02X\n",
            m.time:as_double(), a, sp:read_u8(a), img:byte(0x3E00 + a - 0x0200 + 1), pc,
            m.devices[":maincpu"].state["S"].value, sp:read_u8(0xFFA3), sp:read_u8(0xFFA4), sp:read_u8(0xFFA5),
            sp:read_u8(0xFFA6), sp:read_u8(0xFF91)))
          dl:flush()
          bad = true
          return
        end
      end
    end
  end)
end
local stx = m.ioport.ports[":joystick_rx"].fields["AD Stick X"]
local sty = m.ioport.ports[":joystick_ry"].fields["AD Stick Y"]
local function stick(jx, jy) stx:set_value(16 * jx + 8); sty:set_value(16 * jy + 8) end
stick(63, 63)
local lchange = {}
local tstart, times = nil, {}
local tap1 = sp:install_write_tap(0xF0, 0xF0, "n1start", function(o, d, mk) tstart = m.time:as_double()
  if os.getenv("N1_DEBUG") then print(string.format("draw %d: uidirty %d", d, sp:read_u8(0x10F0))) end end)
local tap2 = sp:install_write_tap(0xF1, 0xF1, "n1drawn", function(o, d, mk)
  if tstart then times[#times + 1] = m.time:as_double() - tstart end
end)
-- the palette split (src/kern/n1.asm irq and firq): the raster line and position of irq's first write
-- ($FFB5) and firq's last ($FFBF), the first frames after the program starts, to n1-split.txt
local scr = m.screens[":screen"]
local splits, splitlog = 0, nil
local function splittap(name)
  return function(o, d, mk)
    if splitlog and splits < 400 then
      splits = splits + 1
      local ok, err = pcall(function()
        local v = scr.vpos; local h = scr.hpos
        if type(v) == "function" then v = v(scr); h = h(scr) end
        if v == nil then
          local tu = scr:time_until_pos(0, 0)
          if type(tu) ~= "number" then tu = tu:as_double() end
          v = string.format("t%.3f", 1000 * tu); h = -1
        end
        local pc = ""
        if os.getenv("N1_SPLITPC") then pc = string.format(" pc %04X", m.devices[":maincpu"].state["PC"].value) end
        splitlog:write(string.format("%s frame %d line %s x %s%s\n", name, scr:frame_number(), tostring(v), tostring(h), pc))
      end)
      if not ok then splitlog:write("tap error: " .. tostring(err) .. "\n") end
    end
  end
end
local uit, uilast, uisum = {}, nil, {}
local tap5 = sp:install_write_tap(0x10F2, 0x10F2, "n1ui", function(o, d, mk)
  local t = m.time:as_double()
  if uilast then uisum[uilast[1]] = (uisum[uilast[1]] or 0) + t - uilast[2]; uit[uilast[1]] = (uit[uilast[1]] or 0) + 1 end
  uilast = (d ~= 0xFF) and {d, t} or nil
end)
local msgt, msgs = nil, {}
local tap6 = sp:install_write_tap(0x10F6, 0x10F6, "n1msg", function(o, d, mk)
  if d ~= 0 then msgt = m.time:as_double() elseif msgt then msgs[#msgs + 1] = m.time:as_double() - msgt; msgt = nil end
end)
local ptt, pts = nil, {}
-- the screen's right part drawn again (src/kern/n1.asm panel, step N4d): $10F9 is 1 while it is drawn
local pnl, pnlt = {}, nil
-- N1_CAMPT: the camp's drawing timed ($10FA from 1 to 0, src/kern/menu.asm; step N4f), only when asked
local cmp, cmpt, tap10 = {}, nil, nil
if os.getenv("N1_CAMPT") then
  tap10 = sp:install_write_tap(0x10FA, 0x10FA, "n1cmp", function(o, d, mk)
    if d ~= 0 then cmpt = cmpt or m.time:as_double() elseif cmpt then cmp[#cmp + 1] = m.time:as_double() - cmpt; cmpt = nil end
  end)
end
local tap9 = sp:install_write_tap(0x10F9, 0x10F9, "n1pnl", function(o, d, mk)
  -- (the rules run once a pass since step N5c: a pass with nothing to draw, under 30 ms, is not counted)
  if d ~= 0 then pnlt = m.time:as_double() elseif pnlt then
    if m.time:as_double() - pnlt >= 0.03 then pnl[#pnl + 1] = m.time:as_double() - pnlt end; pnlt = nil end
end)
local function panelwait()
  local w0 = m.time:as_double()
  -- (and a hand pressed, step N5b3: $1EE6 until the rules take it, then $10F9 while they run and the blocks are drawn)
  while (sp:read_u8(0x19D1) ~= 0 or sp:read_u8(0x10F9) ~= 0 or sp:read_u8(0x1EE6) ~= 0) and m.time:as_double() - w0 < 5 do
    emu.wait(0.01)
  end
end
-- the camp menu (src/kern/menu.asm, step N4f): asked for ($1FA0) or up ($1FA1), until it is neither asked for nor
-- drawing ($10FA) for a tenth of a second. (A wait made every click, camp or not, crashed this MAME in the inventory's
-- clicks: it waits only while the camp is concerned.) At most 120 s (step N5g: a rest is busy all along); the waits
-- longer than 2 s are logged
local camplong = {}
local function campwait()
  if sp:read_u8(0x1FA0) == 0 and sp:read_u8(0x1FA1) == 0 then return end
  local w0 = m.time:as_double()
  -- (idle: no camp asked for, nothing drawing, and with the camp up a menu built (c_cur $1FA3 not $FF) and none
  -- waiting to be (c_next $1FA4 $FF): the camp sets c_on, saves the area under it and only then asks for its first
  -- menu, with H_CMP already 0; the 6309's timing shot it before the menu)
  local function busy()
    return sp:read_u8(0x1FA0) ~= 0 or sp:read_u8(0x10FA) ~= 0
      or (sp:read_u8(0x1FA1) ~= 0 and (sp:read_u8(0x1FA4) ~= 0xFF or sp:read_u8(0x1FA3) == 0xFF))
  end
  repeat
    while busy() and m.time:as_double() - w0 < 120 do emu.wait(0.01) end
    emu.wait(0.1)
  until not busy() or m.time:as_double() - w0 >= 120
  if m.time:as_double() - w0 > 2 then camplong[#camplong + 1] = string.format("%.1f", m.time:as_double() - w0) end
end
local tap7 = sp:install_write_tap(0x10F7, 0x10F7, "n1ptr", function(o, d, mk)
  if d ~= 0 then ptt = m.time:as_double() elseif ptt then pts[#pts + 1] = m.time:as_double() - ptt; ptt = nil end
end)
local pft, pfs = nil, {}
local tap8 = sp:install_write_tap(0x10F8, 0x10F8, "n1pf", function(o, d, mk)
  if d ~= 0 then pft = m.time:as_double() elseif pft then
    pfs[#pfs + 1] = {m.time:as_double() - pft, (sp:read_u8(0x1B00) << 8) | sp:read_u8(0x1B01), sp:read_u8(0x1B02)}; pft = nil end
end)
local tap3 = sp:install_write_tap(0xFFB5, 0xFFB5, "n1top", splittap("irq top"))
local tap4 = sp:install_write_tap(0xFFBF, 0xFFBF, "n1bot", splittap("firq bottom"))
local function state()
  return (sp:read_u8(0xF2) << 8) | sp:read_u8(0xF3), sp:read_u8(0xF4), sp:read_u8(0x91)
end
emu.wait(4)
m.natkeyboard:post(os.getenv("N1_AUTO") and 'RUN"AUTOEXEC"\r' or 'LOADM"BOOT":EXEC\r')
local t0 = m.time:as_double()
-- (step N7d1) the title (src/rules/title.c, before the first level): "T1" at $FE while its menu waits for a key, "T2"
-- while its message does; $FA counts the keys it took. N1_TITLE "KEY ...": the keys pressed there, a shot of the screen
-- before the first and after each (TNN-KEY.png, logged with TS= the menu's selected row as the keys leave it, or U for
-- the message); then ENTER, LOAD GAME IN PROGRESS (every session's). N1_TITLE0 (a card with no saved game): ENTER, the
-- message (a shot), SPACE, the menu again (a shot), DOWN DOWN ENTER, EXIT TO DOS: Disk BASIC's OK (title0.txt)
local function tmagic() return (sp:read_u8(0xFE) << 8) | sp:read_u8(0xFF) end
local function twait(want)
  local w0 = m.time:as_double()
  while tmagic() ~= want and m.time:as_double() - w0 < 30 do
    if tmagic() == 0x494E and want ~= 0x494E and not os.getenv("N1_INTRO") then
      sp:write_u8(0xFE, 0x53)                 -- (step N8c) "IN": the intro plays (src/kern/intro.asm); "SK" skips it
      sp:write_u8(0xFF, 0x4B)
    end
    emu.wait(0.02)
  end
  return tmagic() == want
end
local function tpress(k)
  local w1 = m.time:as_double()                -- (step N8, the start made faster: a key pressed while it still draws
  if tmagic() == 0x5431 or tmagic() == 0x5432 then   -- is FlushKeyBuffer's, as on the PC; the model gives a key at a
    sp:write_u8(0xFE, 0)                       -- wait for one: so here, a look begun after this one, the magic it
    sp:write_u8(0xFF, 0)                       -- sets new, not the last wait's left)
  end
  while tmagic() ~= 0x5431 and tmagic() ~= 0x5432 and m.time:as_double() - w1 < 10 do
    emu.wait(0.02)
  end
  local n0 = sp:read_u8(0xFA)
  local f = field(fields[k][1], fields[k][2])
  f:set_value(1)
  local w0 = m.time:as_double()
  while sp:read_u8(0xFA) == n0 and m.time:as_double() - w0 < 2 do emu.wait(0.02) end
  -- held until the title scans again (it scans between its redraws, and takes a key as it goes down), then released
  w0 = m.time:as_double()
  while tmagic() == 0 and m.time:as_double() - w0 < 5 do emu.wait(0.02) end
  f:clear_value()
  emu.wait(0.1)
end
-- (step N7d4) the pointer on the start's screens (src/rules/cptr.c): its place at $2006 (x, a word) and $2008 (y), as
-- the start's variables have it (start.h struct tvars); logged with each title shot as PT=x,y. N1_PTR "name=jx,jy": the
-- stick's readings for the places pressed (tools/nchargen.py ptr). jmove: the stick there, until the pointer is, then a
-- look that finds nothing ("T1" or "T2" again); tclick: button 1 pressed, held until the press is taken and the start
-- waits again
local ptr = {}
for k, jx, jy in string.gmatch(os.getenv("N1_PTR") or "", "(%w+)=(%d+),(%d+)") do ptr[k] = {tonumber(jx), tonumber(jy)} end
ptr.park = {63, 63}
local function ppos() return (sp:read_u8(0x2006) << 8) | sp:read_u8(0x2007), sp:read_u8(0x2008) end
local function jmove(name)
  local p = ptr[name]
  if not p then error("n1: no stick reading for " .. name) end
  local want = tmagic()
  stick(p[1], p[2])
  local w0 = m.time:as_double()
  while true do
    local x, y = ppos()
    if (x == 5 * p[1] and y == (25 * p[2]) >> 3) or m.time:as_double() - w0 > 5 then break end
    emu.wait(0.02)
  end
  sp:write_u8(0xFE, 0)
  sp:write_u8(0xFF, 0)
  local w1 = m.time:as_double()
  while tmagic() == 0 and m.time:as_double() - w1 < 10 do emu.wait(0.02) end
  emu.wait(0.05)
  return p
end
local function tclick()
  local n0 = sp:read_u8(0xFA)
  local f = m.ioport.ports[":joystick_buttons"].fields["Right Button 1"]
  f:set_value(1)
  local w0 = m.time:as_double()
  while sp:read_u8(0xFA) == n0 and m.time:as_double() - w0 < 2 do emu.wait(0.02) end
  w0 = m.time:as_double()
  while tmagic() == 0 and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
  f:clear_value()
  emu.wait(0.1)
end
local function tshot(tn, k, sel)
  local name = string.format("T%02d-%s.png", tn, k)
  emu.wait(0.04)                              -- (step N8a) two frames: what the last look drew is on the screen
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  local x, y = ppos()
  log:write(string.format("%s 0 0 0 TS=%s PT=%d,%d\n", name, sel, x, y))
  log:flush()
end
-- (step N8c) N1_INTRO: the intro played whole (src/kern/intro.asm, "IN" at $FE while it runs): at each of its marks
-- (the mark's number at $2008, the marks passed at $2009) it waits for the shot (hhold $200A, hack $200B), IMM.png;
-- intro.txt: "M n clock seconds" (the mixer's clock at $000A, the machine's seconds from the intro's start), "END s"
if os.getenv("N1_INTRO") then
  if not twait(0x494E) then
    print("n1: the intro did not start"); m.screens[":screen"]:snapshot(out .. "/fail.png"); m:exit(); return
  end
  local il = assert(io.open(out .. "/intro.txt", "w"))
  local t1 = m.time:as_double()
  if os.getenv("N1_INTROTIME") then            -- (the timing run: no holds; "R n clock" as each WAIT is reached)
    intro_wt = sp:install_write_tap(0x2015, 0x2015, "introwait", function(o, d, mk)
      il:write(string.format("R %d %d\n", (sp:read_u8(0x2014) << 8) | d, (sp:read_u8(0x2012) << 8) | sp:read_u8(0x2013)))
    end)
  else
    sp:write_u8(0x200A, 1)
  end
  -- N1_INTROSND "INC0 INC1 INC2 NINC TAPM": the mixer's operands (src/kern/intro.asm's sample code at $0200), logged
  -- at each tick as the clock ($000B) is written: "S clock step0 step1 step2 nstep taps amp0 amp1 amp2 ampn" (the
  -- amplitudes in the direct page, $15 to $18), to intsnd.txt
  local i0, i1, i2, ni, tm = string.match(os.getenv("N1_INTROSND") or "", "(%x+) (%x+) (%x+) (%x+) (%x+)")
  if i0 then
    i0, i1, i2, ni, tm = tonumber(i0, 16), tonumber(i1, 16), tonumber(i2, 16), tonumber(ni, 16), tonumber(tm, 16)
    local sl = assert(io.open(out .. "/intsnd.txt", "w"))
    local function w16(a) return (sp:read_u8(a) << 8) | sp:read_u8(a + 1) end
    intro_tap = sp:install_write_tap(0x0B, 0x0B, "introclk", function(o, d, mk)
      if tmagic() == 0x494E then
        sl:write(string.format("S %d %d %d %d %d %d %d %d %d %d\n", (sp:read_u8(0x0A) << 8) | d, w16(i0), w16(i1), w16(i2),
          w16(ni), sp:read_u8(tm), sp:read_u8(0x15), sp:read_u8(0x16), sp:read_u8(0x17), sp:read_u8(0x18)))
      end
    end)
  end
  local n0 = sp:read_u8(0x2009)
  intro_clk = tonumber(os.getenv("N1_CLK") or "10")   -- the intro's clock: $0A, or (the AdLib's music) $1A
  while tmagic() == 0x494E and m.time:as_double() - t1 < 600 do
    local n = sp:read_u8(0x2009)
    if n ~= n0 then
      n0 = n
      emu.wait(0.04)
      local k = sp:read_u8(0x2008)
      m.screens[":screen"]:snapshot(out .. "/" .. string.format("I%02d.png", k))
      il:write(string.format("M %d %d %.3f\n", k, (sp:read_u8(intro_clk) << 8) | sp:read_u8(intro_clk + 1), m.time:as_double() - t1))
      il:flush()
      sp:write_u8(0x200B, n)
    end
    if os.getenv("N1_INTROPROF") then
      il:write(string.format("P %04X %d\n", m.devices[":maincpu"].state["PC"].value, (sp:read_u8(intro_clk) << 8) | sp:read_u8(intro_clk + 1)))
    end
    if os.getenv("N1_INTRODBG") and math.floor((m.time:as_double() - t1) * 2) ~= math.floor((m.time:as_double() - t1 - 0.01) * 2) then
      il:write(string.format("D pc %04X clk %d mmu %02X %02X %02X %02X %02X %02X\n", m.devices[":maincpu"].state["PC"].value,
        (sp:read_u8(intro_clk) << 8) | sp:read_u8(intro_clk + 1), sp:read_u8(0xFFA1), sp:read_u8(0xFFA2), sp:read_u8(0xFFA3),
        sp:read_u8(0xFFA4), sp:read_u8(0xFFA5), sp:read_u8(0xFFA6)))
      il:flush()
    end
    emu.wait(0.01)
  end
  il:write(string.format("END %.3f why %d\n", m.time:as_double() - t1, sp:read_u8(0x200C)))
  il:close()
  print(string.format("n1: the intro played in %.1f s", m.time:as_double() - t1))
  m:exit()
  return
end
if not twait(0x5431) then
  print("n1: the title did not come"); m.screens[":screen"]:snapshot(out .. "/fail.png"); m:exit(); return
end
print(string.format("n1: the title's menu %.2f s after the LOADM", m.time:as_double() - t0))
if os.getenv("N1_TITLE0") then
  local function basic_ok()
    for a = 0x0401, 0x05FF do
      if (sp:read_u8(a - 1) & 0x3F) == 0x0F and (sp:read_u8(a) & 0x3F) == 0x0B then return true end
    end
    return false
  end
  local ok = false
  tpress("ENTER")
  if twait(0x5432) then
    tshot(1, "UNABLE", "U")
    tpress("SPACE")
    if twait(0x5431) then
      tshot(2, "TITLE", "0")
      tpress("DOWN"); twait(0x5431)
      tpress("DOWN"); twait(0x5431)
      tshot(3, "DOWN", "2")
      tpress("ENTER")
      local w0 = m.time:as_double()
      while not basic_ok() and m.time:as_double() - w0 < 20 do emu.wait(0.5) end
      ok = basic_ok()
      m.screens[":screen"]:snapshot(out .. "/T04-BASIC.png")
    end
  end
  local f = assert(io.open(out .. "/title0.txt", "w"))
  f:write(ok and "TITLE0 ok\n" or "TITLE0 no\n")
  f:close()
  log:close()
  -- (step N7d2) then the program again, START A NEW PARTY: character creation with the start's clock stopped (title.c
  -- t_frame), each key, budget and
  -- shot in actions.txt for tools/nchargen.py check (start.h struct tvars: the clock at $2000, freeze $2004, budget
  -- $2005)
  if ok then
    emu.wait(1)
    m.natkeyboard:post(os.getenv("N1_AUTO") and 'RUN"AUTOEXEC"\r' or 'LOADM"BOOT":EXEC\r')
    if twait(0x5431) then
      sp:write_u8(0x2004, 1)
      local acts = assert(io.open(out .. "/actions.txt", "w"))
      local function act(line) acts:write(line .. "\n"); acts:flush() end
      local function budget(n)
        act("B " .. n)
        sp:write_u8(0xFE, 0)                  -- (step N8b) given at the program's next look, as the model gives it
        sp:write_u8(0xFF, 0)                  -- (tools/nchargen.py run: at a key wait), not while it still draws
        local w0 = m.time:as_double()
        while tmagic() == 0 and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
        sp:write_u8(0x2005, n)
        w0 = m.time:as_double()
        while sp:read_u8(0x2005) ~= 0 and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
        emu.wait(0.4)                         -- (the pass the last tick began finished: step N8b, the mixer's share
      end                                     -- of the CPU makes it slower; the clock stopped meanwhile)
      local nks = 0
      local function key(k)
        act("K " .. k); tpress(k)
        if os.getenv("N1_KEYSHOT") then           -- (debug) the screen after each key
          nks = nks + 1
          emu.wait(tonumber(os.getenv("N1_KEYSHOT")) or 0.5)
          m.screens[":screen"]:snapshot(out .. "/" .. string.format("K%03d-%s.png", nks, k))
        end
      end
      local function shot(name)
        local mg = tmagic()                   -- (step N7d4) a whole look after the last tick: nothing drawing
        if mg == 0x5431 or mg == 0x5432 then
          sp:write_u8(0xFE, 0)
          sp:write_u8(0xFF, 0)
          local w0 = m.time:as_double()
          while tmagic() == 0 and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
          sp:write_u8(0xFE, 0)                -- (and one more: a look that began after the harness looked)
          sp:write_u8(0xFF, 0)
          w0 = m.time:as_double()
          while tmagic() == 0 and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
        end
        if os.getenv("N1_DEBUG") then
          local x, y = ppos()
          act(string.format("D %d %d %d mmu %02x %02x", x, y, sp:read_u8(0x2009), sp:read_u8(0xFFA5), sp:read_u8(0xFFA6)))
        end
        if os.getenv("N1_ANIMDBG") then
          act(string.format("D T %d F %d N %d", (sp:read_u8(0x2000) << 8) | sp:read_u8(0x2001), sp:read_u8(0x24F7),
            (sp:read_u8(0x24F9) << 8) | sp:read_u8(0x24FA)))
        end
        act("S " .. name)
        m.screens[":screen"]:snapshot(out .. "/" .. name)
      end
      local cgk = os.getenv("N1_CGKEYS")      -- (step N9c, by hand: scripts/n1.sh cgkeys) the keys of N1_CGKEYS in turn
      if cgk then                             -- from the title, character creation from the keyboard alone: the screen
        local nk = 0                          -- after each (Knnn-KEY.png), then the end
        for k in cgk:gmatch("%S+") do
          tpress(k); twait(0x5431); emu.wait(0.4)
          nk = nk + 1
          m.screens[":screen"]:snapshot(out .. "/" .. string.format("K%03d-%s.png", nk, k))
        end
        emu.wait(3)
        m.screens[":screen"]:snapshot(out .. "/END.png")
        acts:close()
        m:exit()
        return
      end
      jmove("trow1")                          -- (step N7d4) START A NEW PARTY pressed with the pointer
      tclick(); twait(0x5431)
      act(string.format("T %d", (sp:read_u8(0x2000) << 8) | sp:read_u8(0x2001)))
      local function pj(name)                 -- (step N7d4) the stick moved, for the model as "J jx jy"
        local q = ptr[name]
        act(string.format("J %d %d", q[1], q[2]))
        jmove(name)
      end
      local function pc() act("C 1"); tclick() end
      pj("park")
      local seedat = tonumber(os.getenv("N1_SEEDAT") or "0xC600")
      act(string.format("R %02x%02x%02x%02x", sp:read_u8(seedat), sp:read_u8(seedat + 1), sp:read_u8(seedat + 2),
        sp:read_u8(seedat + 3)))
      budget(5); shot("C01-NEW.png")
      key("ENTER"); twait(0x5431); budget(7); shot("C02-RACE.png")
      key("DOWN"); twait(0x5431); budget(4); shot("C03-DOWN.png")
      key("ENTER"); twait(0x5431); budget(3); shot("C04-CLASS.png")
      key("DOWN"); twait(0x5431)
      key("ENTER"); twait(0x5431); budget(2); shot("C05-ALIGN.png")
      key("BREAK"); twait(0x5431); budget(6); shot("C06-BACK.png")
      key("ENTER"); twait(0x5431)
      key("DOWN"); twait(0x5431)
      key("ENTER"); twait(0x5431); budget(3); shot("C07-FACES.png")      -- (step N7d2b) PickPortrait
      key("RIGHT"); twait(0x5431); budget(4); shot("C08-RIGHT.png")
      key("RIGHT"); twait(0x5431); key("RIGHT"); twait(0x5431); budget(2); shot("C09-SLIDE.png")
      key("ENTER"); twait(0x5431); budget(3); shot("C10-REVIEW.png")    -- ReviewRolledStats
      key("R"); twait(0x5431); budget(2); shot("C11-REROLL.png")
      key("M"); twait(0x5431); budget(2); shot("C12-MODIFY.png")        -- EditStatField
      key("LEFT"); twait(0x5431); key("RIGHT"); twait(0x5431); key("RIGHT"); twait(0x5431); shot("C13-STR.png")
      key("DOWN"); twait(0x5431); key("DOWN"); twait(0x5431); key("DOWN"); twait(0x5431)
      key("DOWN"); twait(0x5431); key("LEFT"); twait(0x5431); shot("C14-CON.png")
      key("BREAK"); twait(0x5431); budget(2); shot("C15-KEPT.png")
      key("F"); twait(0x5431); key("LEFT"); twait(0x5431); key("ENTER"); twait(0x5431); shot("C16-FACE.png")
      key("K"); twait(0x5431); budget(3); shot("C17-NAME.png")          -- the name
      key("A"); twait(0x5431); key("B"); twait(0x5431); key("C"); twait(0x5431); key("LEFT"); twait(0x5431)
      key("D"); twait(0x5431); shot("C18-TYPED.png")
      key("ENTER"); twait(0x5431); budget(3); shot("C19-MADE.png")
      key("RIGHT"); twait(0x5431); key("ENTER"); twait(0x5431); key("DOWN"); twait(0x5431); key("ENTER"); twait(0x5431)
      key("ENTER"); twait(0x5431); key("ENTER"); twait(0x5431); key("ENTER"); twait(0x5431); key("K"); twait(0x5431)
      key("E"); twait(0x5431); key("ENTER"); twait(0x5431); budget(4); shot("C20-SECOND.png")
      -- (step N7d3) the third and fourth members, ViewCharacter, DELETE and the second again, PLAY
      local function member(letter)
        for _, k in ipairs({"ENTER", "ENTER", "ENTER", "ENTER", "ENTER", "K", letter, "ENTER"}) do
          key(k); twait(0x5431)
        end
      end
      key("DOWN"); twait(0x5431); member("F")
      key("LEFT"); twait(0x5431); member("G")
      budget(2); shot("C21-FOUR.png")
      key("F1"); twait(0x5431); budget(2); shot("C22-VIEW.png")
      key("RIGHT"); twait(0x5431); budget(2); shot("C23-VIEW1.png")
      key("D"); twait(0x5431); budget(2); shot("C24-DELETED.png")
      member("H")
      budget(2); shot("C25-AGAIN.png")
      -- (step N7d4) the pointer through it all: a box, ViewCharacter, DELETE; the box again: the race hovered and
      -- pressed, the class, BACK, the race, the class, the alignment pressed; the faces turned and one pressed; REROLL,
      -- MODIFY (+, another field, OK), KEEP; the name typed; PLAY pressed
      pj("row1"); budget(2); shot("P01-OVER.png")
      pc(); budget(2); shot("P02-VIEW.png")
      pj("row6"); pc(); budget(2); shot("P03-DELETED.png")
      pj("row1"); pc(); budget(3); shot("P04-RACE.png")
      pj("race3"); budget(2); shot("P05-HOVER.png")
      pc(); budget(2); shot("P06-CLASS.png")
      pj("back"); budget(2); shot("P07-BACK.png")
      pc(); budget(2); shot("P08-RACE.png")
      pj("race0"); pc()
      pj("cls1"); budget(2); shot("P09-HOVER.png")
      pc(); budget(2); shot("P10-ALIGN.png")
      pj("aln0"); pc(); budget(3); shot("P11-FACES.png")
      pj("row22"); pc(); budget(2); shot("P12-TURN.png")
      pj("row25"); pc(); budget(3); shot("P13-REVIEW.png")
      pj("row27"); pc(); budget(2); shot("P14-REROLL.png")
      pj("row28"); pc(); budget(2); shot("P15-MODIFY.png")
      pj("row38"); pc(); budget(2); shot("P16-PLUS.png")
      pj("row32"); pc(); budget(2); shot("P17-FIELD.png")
      pj("row40"); pc(); budget(2); shot("P18-OK.png")
      pj("row30"); pc(); budget(3); shot("P19-NAME.png")
      key("G"); twait(0x5431); key("ENTER"); twait(0x5431); budget(2); shot("P20-MADE.png")
      pj("row4")
      act("C 1")
      do                                      -- (PLAY pressed: the program then waits on "T3")
        local n0 = sp:read_u8(0xFA)
        local f = m.ioport.ports[":joystick_buttons"].fields["Right Button 1"]
        f:set_value(1)
        local w0 = m.time:as_double()
        while sp:read_u8(0xFA) == n0 and m.time:as_double() - w0 < 2 do emu.wait(0.02) end
        twait(0x5433)
        f:clear_value()
      end
      shot("C26-PLAY.png")
      local st = {}
      for a = 0xA000, 0xA000 + 0x21AC do st[#st + 1] = string.format("%02x", sp:read_u8(a)) end
      local sf = assert(io.open(out .. "/state.hex", "w"))
      sf:write(table.concat(st) .. "\n")
      sf:close()
      sp:write_u8(0x2004, 0)
      local w0 = m.time:as_double()
      while not (sp:read_u8(0xFE) == 0x4E and sp:read_u8(0xFF) == 0x31) and m.time:as_double() - w0 < 60 do emu.wait(0.05) end
      sp:write_u8(0x1EFA, sp:read_u8(0x1EFA) | 1)       -- the game's clock stopped, as the main session's
      do
        local q0, last, quiet = m.time:as_double(), -1, 0
        while quiet < 0.33 and m.time:as_double() - q0 < 5 do
          local v = (sp:read_u8(0xF0) << 8) | sp:read_u8(0xF1)
          if v ~= last then last, quiet = v, 0 else quiet = quiet + 0.03 end
          emu.wait(0.03)
        end
      end
      m.screens[":screen"]:snapshot(out .. "/N01-GAME.png")
      act(string.format("G N01-GAME.png %d %d %d A=%d,%d", (sp:read_u8(0xF2) << 8) | sp:read_u8(0xF3), sp:read_u8(0xF4),
        sp:read_u8(0x91), (sp:read_u8(0x1B00) << 8) | sp:read_u8(0x1B01), sp:read_u8(0x1B02)))
      acts:close()
    else
      print("n1: the title did not come again")
      m.screens[":screen"]:snapshot(out .. "/fail2.png")
    end
  end
  m:exit()
  return
end
do
  local sel, tn = 0, 0
  local tkeys = os.getenv("N1_TITLE") or ""
  if tkeys ~= "" then tshot(0, "TITLE", "0") end
  for k in string.gmatch(tkeys, "%S+") do
    tn = tn + 1
    if k:sub(1, 2) == "J:" then               -- (step N7d4) the pointer moved there: over a row, the row selected
      jmove(k:sub(3))
      sel = sp:read_u8(0x2150)                -- (TV->pnl[6].sel: gPanels[6]'s selected row)
      k = "J" .. k:sub(3)
    else
      tpress(k)
      twait(0x5431)
      if k == "DOWN" then sel = (sel + 1) % 3 elseif k == "UP" then sel = (sel + 2) % 3 end
    end
    tshot(tn, k, tostring(sel))
  end
  if sel ~= 0 then print("n1: N1_TITLE leaves the menu off LOAD GAME IN PROGRESS") end
  tpress("ENTER")
end
while not (sp:read_u8(0xFE) == 0x4E and sp:read_u8(0xFF) == 0x31) do
  emu.wait(0.05)
  if m.time:as_double() - t0 > 90 then print("n1: the program did not start"); m.screens[":screen"]:snapshot(out .. "/fail.png"); m:exit(); return end
end
print(string.format("n1: the first view shown %.2f s after the LOADM", m.time:as_double() - t0))
-- the game clock stopped (step N5c: K_CLK bit 0, src/rules/kern.c r_clock), so the shots do not depend on when they
-- are taken; the first pass's effects (the food's first point) have run by now (the clock starts at 1)
sp:write_u8(0x1EFA, sp:read_u8(0x1EFA) | 1)
-- (step N5d) and the first pass's draw, if its effects asked for one (the monsters' offsets, effect 15), let finish:
-- until no draw has started or ended for a third of a second
do
  local w0, last, quiet = m.time:as_double(), -1, 0
  while quiet < 0.33 and m.time:as_double() - w0 < 5 do
    local v = (sp:read_u8(0xF0) << 8) | sp:read_u8(0xF1)
    if v ~= last then last, quiet = v, 0 else quiet = quiet + 0.03 end
    emu.wait(0.03)
  end
end
times = {}                                    -- Disk BASIC writes $F0 and $F1 too: only the program's draws count
splitlog = assert(io.open(out .. "/n1-split.txt", "w"))
print(string.format("n1: the screen is %d by %d", scr.width, scr.height))
-- (step N8a) N1_SND "LEVEL:ADDR ...": the dungeon's sound (src/kern/snd.asm, sndp.asm). The timer's measure (s_k, F)
-- and the timeline's starts to snd.txt; each song asked for as the rules' k_snd asks (S_LEV $6E its level, S_REQ $69
-- its address in the player's page), every write of the DAC ($FF20) from then logged with its time ("W t value") for
-- N1_SNDWAIT seconds, "R addr level t" the request, "S n t" when the player took it up (s_nst, $6F)
if os.getenv("N1_SND") then
  local sl = assert(io.open(out .. "/snd.txt", "w"))
  local function w16(a) return (sp:read_u8(a) << 8) | sp:read_u8(a + 1) end
  sl:write(string.format("K %d F %d SYNCS %d FRAMES %d\n", sp:read_u8(0x67), w16(0x72) // 16, sp:read_u8(0x68), sp:read_u8(0x6D)))
  local on = false
  local dtap = sp:install_write_tap(0xFF20, 0xFF20, "snddac", function(o, d, mk)
    if on then sl:write(string.format("W %.7f %d\n", m.time:as_double(), d)) end
  end)
  local stap = sp:install_write_tap(0x6F, 0x6F, "sndnst", function(o, d, mk)
    sl:write(string.format("S %d %.7f\n", d, m.time:as_double()))
  end)
  -- N1_SNDT "LO INC HI": the FIRQ's patched operands (src/kern/snd.asm T: dlo, dinc, dhi), each T record logged
  -- when it writes the high half's, the last (step N8: the low half a constant since the host's listening) ("T t step
  -- high")
  local ttap
  local lo, inc, hi = string.match(os.getenv("N1_SNDT") or "", "(%x+) (%x+) (%x+)")
  if lo then
    lo, inc, hi = tonumber(lo, 16), tonumber(inc, 16), tonumber(hi, 16)
    ttap = sp:install_write_tap(hi, hi, "sndt", function(o, d, mk)
      if on then sl:write(string.format("T %.7f %d %d\n", m.time:as_double(), w16(inc), d)) end
    end)
  end
  local wait = tonumber(os.getenv("N1_SNDWAIT") or "2")
  for lev, addr, ms in string.gmatch(os.getenv("N1_SND"), "(%d+):(%x+):?(%d*)") do
    on = true
    local a = tonumber(addr, 16)
    sl:write(string.format("R %04X %d %.7f\n", a, tonumber(lev), m.time:as_double()))
    sp:write_u8(0x6E, tonumber(lev)); sp:write_u8(0x6A, a & 0xFF); sp:write_u8(0x69, a >> 8)
    emu.wait(ms ~= "" and tonumber(ms) / 1000 or wait)
    on = false
  end
  sl:write(string.format("END SYNCS %d FRAMES %d\n", sp:read_u8(0x68), sp:read_u8(0x6D)))
  sl:close()
  dtap:remove(); stap:remove()
  if ttap then ttap:remove() end
  if os.getenv("N1_SNDONLY") then splitlog:close(); m:exit(); return end
end
emu.wait(0.2)
local n = 0
local c, d, lv = state()
m.screens[":screen"]:snapshot(string.format("%s/%02d-start.png", out, n))
logw(string.format("%02d-start.png %d %d %d\n", n, c, d, lv))
-- N1_TRACE (MAME run with -debug -debugger none: scripts/n1.sh prof TRACE=1): each key's redraw traced, instruction
-- by instruction, from the press to its showing (trace-NN.tr, tools/nprof.py --trace)
local trace = os.getenv("N1_TRACE") and m.debugger
if trace then m.debugger.execution_state = "run" end
for k in string.gmatch(keys, "%S+") do
  n = n + 1
  local drawn = sp:read_u8(0xF1)
  local f = field(fields[k][1], fields[k][2])
  if trace then m.debugger:command(string.format("trace %s/trace-%02d.tr,maincpu,noloop", out, n)) end
  f:set_value(1)
  emu.wait(0.05)
  f:clear_value()
  local w0 = m.time:as_double()
  while sp:read_u8(0xF1) == drawn and m.time:as_double() - w0 < 5 do emu.wait(0.01) end
  if trace then m.debugger:command("trace off,maincpu") end
  if k == "N" or k == "P" then lchange[#lchange + 1] = m.time:as_double() - w0 + 0.05 end
  emu.wait(0.1)
  c, d, lv = state()
  if os.getenv("N1_DEBUG") then
    local b = {}
    for a = 0x1800, 0x180F do b[#b + 1] = string.format("%02x", sp:read_u8(a)) end
    print(string.format("key %s: text state %s", k, table.concat(b, " ")))
  end
  local name = string.format("%02d-%s.png", n, k)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d\n", name, c, d, lv))
end
-- N1_POKES "cell:dir ...": the harness sets the party there (cell at $80, the facing at $82, one more
-- than wanted) and presses F1, which turns it left and draws: views the walk cannot reach
for c0, d0 in string.gmatch(os.getenv("N1_POKES") or "", "(%d+):(%d+)") do
  n = n + 1
  c0, d0 = tonumber(c0), tonumber(d0)
  sp:write_u8(0x80, c0 >> 8)
  sp:write_u8(0x10FC, 1)                -- (step N6) a place the harness set: not a step (H_PLACE)
  sp:write_u8(0x81, c0 & 255)
  sp:write_u8(0x82, (d0 + 1) & 3)
  local drawn = sp:read_u8(0xF1)
  local f = field(6, 0x20)
  f:set_value(1)
  emu.wait(0.05)
  f:clear_value()
  local w0 = m.time:as_double()
  while sp:read_u8(0xF1) == drawn and m.time:as_double() - w0 < 5 do emu.wait(0.01) end
  emu.wait(0.1)
  c, d, lv = state()
  local name = string.format("%02d-POKE.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d\n", name, c, d, lv))
end
-- N1_DOORS "level:cell:dir:door cell:door side:k1,k2,...": N to the level, then for each wall type k the
-- harness writes k into the level's maze in memory (N1_MAZE, the level's L_MAZE: 4 bytes a cell), sets the
-- party at the cell and facing and redraws: a door's leaf in each state of its family (NN-DOOR.png, the
-- edit logged as door cell:side:k)
local maze = tonumber(os.getenv("N1_MAZE") or "0x2000")
-- the level's tables are at $2000 to $5FFF only while the interface is not drawing: the program maps its own
-- page there for a moment every frame (src/kern/ptr.asm's stick, step N4c). The CPU waits while this runs,
-- so a write is made once the GIME's MMU register reads the level's block ($20, PHYS_LEVEL) again
local function settle()
  local w0 = m.time:as_double()
  while (sp:read_u8(0xFFA1) & 0x3F) ~= 0x20 and m.time:as_double() - w0 < 2 do emu.wait(0.001) end
  if (sp:read_u8(0xFFA1) & 0x3F) ~= 0x20 then print("n1: the level's tables are not mapped") end
end
local texts = {}
local function press(row, mask)
  local drawn = sp:read_u8(0xF1)
  local started = sp:read_u8(0xF0)
  local f = field(row, mask)
  f:set_value(1)
  emu.wait(0.05)
  local h0 = m.time:as_double()               -- (step N8a) held until a draw starts, 8 frames at most (the program
  while sp:read_u8(0xF0) == started and m.time:as_double() - h0 < 0.085 do emu.wait(0.005) end   -- may be busy)
  f:clear_value()
  local w0 = m.time:as_double()
  while sp:read_u8(0xF1) == drawn and m.time:as_double() - w0 < 5 do emu.wait(0.01) end
  repeat                                -- a door's steps draw several times: until the draws stop
    drawn = sp:read_u8(0xF1)
    emu.wait(0.3)
  until sp:read_u8(0xF1) == drawn
end
-- N, the next level (the harness's, its clock stopped): pressed, then until the level is another (a level's load outlasts
-- press's look; since the keyboard's queue a press made meanwhile is not lost, and would step a level more)
local function nextlvl()
  local l0 = sp:read_u8(0x91)
  press(1, 0x40)
  local w0 = m.time:as_double()
  while sp:read_u8(0x91) == l0 and m.time:as_double() - w0 < 10 do emu.wait(0.05) end
  local drawn
  repeat
    drawn = sp:read_u8(0xF1)
    emu.wait(0.3)
  until sp:read_u8(0xF1) == drawn
end
for lvl, c0, d0, dc, ds, ks in string.gmatch(os.getenv("N1_DOORS") or "", "(%d+):(%d+):(%d+):(%d+):(%d+):([%d,]+)") do
  lvl, c0, d0, dc, ds = tonumber(lvl), tonumber(c0), tonumber(d0), tonumber(dc), tonumber(ds)
  local tries = 0
  while sp:read_u8(0x91) ~= lvl and tries < 12 do
    nextlvl()
    tries = tries + 1
  end
  for k in string.gmatch(ks, "%d+") do
    n = n + 1
    settle()
    sp:write_u8(maze + dc * 4 + ds, tonumber(k))
    sp:write_u8(0x80, c0 >> 8)
    sp:write_u8(0x10FC, 1)                -- (step N6) a place the harness set: not a step (H_PLACE)
    sp:write_u8(0x81, c0 & 255)
    sp:write_u8(0x82, (d0 + 1) & 3)
    press(6, 0x20)
    c, d, lv = state()
    local name = string.format("%02d-DOOR.png", n)
    m.screens[":screen"]:snapshot(out .. "/" .. name)
    logw(string.format("%s %d %d %d %d:%d:%s\n", name, c, d, lv, dc, ds, k))
  end
end                                     -- (SPACE is the rules' since step N6d: N1_WALLS)
-- N1_MONS "cell:dir:hex ...": on level 1 the harness writes the level's 30 monsters (N1_MONSAT, L_MONS: 300
-- bytes) and sets the party there (tools/hostshots.py's scenes): NN-MONS.png, the monsters logged as M=hex
for c0, d0, hx in string.gmatch(os.getenv("N1_MONS") or "", "(%d+):(%d+):(%x+)") do
  local tries = 0
  while sp:read_u8(0x91) ~= 1 and tries < 12 do
    nextlvl()
    tries = tries + 1
  end
  c0, d0 = tonumber(c0), tonumber(d0)
  settle()
  for i = 0, #hx / 2 - 1 do sp:write_u8(monsat + i, tonumber(hx:sub(2 * i + 1, 2 * i + 2), 16)) end
  sp:write_u8(0x80, c0 >> 8)
  sp:write_u8(0x10FC, 1)                -- (step N6) a place the harness set: not a step (H_PLACE)
  sp:write_u8(0x81, c0 & 255)
  sp:write_u8(0x82, (d0 + 1) & 3)
  n = n + 1
  press(6, 0x20)
  c, d, lv = state()
  local name = string.format("%02d-MONS.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d M=%s\n", name, c, d, lv, hx))
end
-- N1_TEXT "hex ...": the harness writes a string (0-ended) at $1A00, asks for it to be printed ($10F4 = 1:
-- src/kern/n1.asm act prints it before the key) and turns left: NN-TEXT.png, the string logged as T=hex
for hx in string.gmatch(os.getenv("N1_TEXT") or "", "(%x+)") do
  for i = 0, #hx / 2 - 1 do sp:write_u8(0x1A00 + i, tonumber(hx:sub(2 * i + 1, 2 * i + 2), 16)) end
  sp:write_u8(0x1A00 + #hx / 2, 0)
  sp:write_u8(0x10F4, 1)
  n = n + 1
  local t0 = m.time:as_double()
  press(6, 0x20)
  texts[#texts + 1] = m.time:as_double() - t0
  c, d, lv = state()
  local name = string.format("%02d-TEXT.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d T=%s\n", name, c, d, lv, hx))
end
-- N1_CLICKS "jx,jy,b ...": the stick to (jx, jy), then button b (1 the left, 2 the right) pressed: the program
-- offers it to the screen's nodes (src/kern/ptr.asm pdisp); b 0 only moves the pointer. NN-CLICK.png, logged with
-- J=jx,jy, C=b:member:nodes:mode (gInventoryMember after it, the nodes it called, gPanelMode after it) and
-- K=on:menu:lit (the camp menu's loop up, its menu and its button lit, src/kern/menu.inc; step N4f)
local function mem(a, len)
  local b = {}
  for i = 0, len - 1 do b[#b + 1] = string.format("%02x", sp:read_u8(a + i)) end
  return table.concat(b)
end
-- N1_PLAY (investigations of the host's play notes): after the first view, with the game clock running, actions in turn:
-- "m:cell:dir:hex" level 1's 30 monsters (hex, N1_MONSAT) and the party put on cell facing dir (as N1_MONS);
-- "c:jx,jy,b" the stick there, then button b (1 the left, 2 the right) pressed for 0.05 s, b 0 only moved;
-- "q:b" button b pressed for 0.05 s at once (the stick left as it is; "q:Lb" the left port's, "q:b:s" held s seconds); "p:cell:dir" the party put there; "k:NAME" a key (fields) pressed for 0.05 s ("k:NAME:s" for s); "f:i" the rules' monster i on the cell in front; "o:addr:hex" bytes poked; "w:s" s seconds, a snapshot every
-- N1_PLAYSTEP (0.1) s: PNNNN.png in N1_OUT, each logged in play.txt with the time, K_SMODE and the members' hit points
-- ($C600 on: no; the kernel's party table at $1700, 33 bytes a member, the HP word at +4: logged raw). Then MAME exits
if os.getenv("N1_PLAY") then
  local pl = assert(io.open(out .. "/play.txt", "w"))
  if os.getenv("N1_WATCH") then                -- (debug) the writes to an address: PC, value, logged to play.txt
    local wa = tonumber(os.getenv("N1_WATCH"), 16)
    watch_tap = sp:install_write_tap(wa, wa, "n1watch", function(o, d, mk)
      if true then
        pl:write(string.format("W %04X=%02X pc %04X s1 %02X s2 %02X\n", o, d, m.devices[":maincpu"].state["PC"].value,
          sp:read_u8(0xFFA1) & 0x3F, sp:read_u8(0xFFA2) & 0x3F))
      end
    end)
  end
  local np, t0p = 0, m.time:as_double()
  sp:write_u8(0x1EFA, sp:read_u8(0x1EFA) & 0xFE)
  local step = tonumber(os.getenv("N1_PLAYSTEP") or "0.1")
  for a in string.gmatch(os.getenv("N1_PLAY"), "%S+") do
    local kind, rest = a:match("^(%a):(.*)$")
    if kind == "m" then
      local c0, d0, hx = rest:match("(%d+):(%d+):(%x+)")
      for i = 0, #hx / 2 - 1 do sp:write_u8(monsat + i, tonumber(hx:sub(2 * i + 1, 2 * i + 2), 16)) end
      c0, d0 = tonumber(c0), tonumber(d0)
      sp:write_u8(0x80, c0 >> 8)
      sp:write_u8(0x10FC, 1)
      sp:write_u8(0x81, c0 & 255)
      sp:write_u8(0x82, (d0 + 1) & 3)
      press(6, 0x20)
    elseif kind == "p" then                   -- "p:cell:dir": the party put there (H_PLACE, as N1_POKES), drawn
      local c0, d0 = rest:match("(%d+):(%d+)")
      c0, d0 = tonumber(c0), tonumber(d0)
      sp:write_u8(0x80, c0 >> 8)
      sp:write_u8(0x10FC, 1)
      sp:write_u8(0x81, c0 & 255)
      sp:write_u8(0x82, (d0 + 1) & 3)
      press(6, 0x20)
    elseif kind == "c" then
      local jx, jy, b = rest:match("(%d+),(%d+),(%d+)")
      stick(tonumber(jx), tonumber(jy))
      emu.wait(0.15)
      if tonumber(b) > 0 then
        local f = m.ioport.ports[":joystick_buttons"].fields["Right Button " .. b]
        f:set_value(1); emu.wait(0.05); f:clear_value()
      end
    elseif kind == "q" then                   -- "q:b": button b pressed for 0.05 s where the pointer is, at once
      local side, nb, hs = rest:match("^(L?)(%d):?([%d.]*)$")   -- ("q:Lb" the left port's button b; ":s" held s seconds)
      local f = m.ioport.ports[":joystick_buttons"].fields[(side == "L" and "Left" or "Right") .. " Button " .. nb]
      f:set_value(1); emu.wait(tonumber(hs) or 0.05); f:clear_value()
    elseif kind == "k" then                   -- "k:NAME" or "k:NAME:s": held s seconds (0.05)
      local nm, hs = rest:match("^(%w+):?([%d.]*)$")
      local f = field(fields[nm][1], fields[nm][2])
      f:set_value(1); emu.wait(tonumber(hs) or 0.05); f:clear_value()
    elseif kind == "f" then                   -- "f:i": the rules' monster i on the cell in front of the party (H_RUL 142)
      local cl, dr = (sp:read_u8(0x80) << 8) | sp:read_u8(0x81), sp:read_u8(0x82)
      local fc = cl + ({-32, 1, 32, -1})[dr + 1]
      local ws = {tonumber(rest), fc, 0, 0}
      for i, v in ipairs(ws) do sp:write_u8(0x1A00 + 2 * (i - 1), v >> 8); sp:write_u8(0x1A01 + 2 * (i - 1), v & 0xFF) end
      sp:write_u8(0x10FB, 142)
      local w0 = m.time:as_double()
      while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 20 do emu.wait(0.05) end
      pl:write(string.format("monster %s to %d (party %d facing %d)\n", rest, fc, cl, dr))
    elseif kind == "s" then                   -- "s:name": each screen shown a moment ($FF9D: blocks $30 and $34), shot
      for i, v in ipairs({0x30, 0x34}) do       -- as name-A.png, name-B.png; then the one the program shows again
        local was = (sp:read_u8(0x8D) == 0) and 0x30 or 0x34
        sp:write_u8(0xFF9D, v * 4); sp:write_u8(0xFF9E, 0)
        emu.wait(0.04)
        m.screens[":screen"]:snapshot(string.format("%s/%s-%s.png", out, rest, i == 1 and "A" or "B"))
        sp:write_u8(0xFF9D, was * 4); sp:write_u8(0xFF9E, 0)
      end
    elseif kind == "t" then                   -- "t:name" MAME's trace on to name.tr, "t:off" off (TRACE=1: -debug)
      if m.debugger then
        if rest == "off" then m.debugger:command("trace off,maincpu")
        else m.debugger.execution_state = "run"; m.debugger:command(string.format("trace %s/%s.tr,maincpu,noloop", out, rest)) end
      end
    elseif kind == "r" then                   -- "r:addr:n": n bytes at addr (hex) logged, read with the level's
      local ad, nn = rest:match("(%x+):(%d+)")  -- tables mapped ($FFA1 = $20: the kernel between its draws)
      ad = tonumber(ad, 16)
      local w0 = m.time:as_double()
      while (sp:read_u8(0xFFA1) & 0x3F) ~= 0x20 and m.time:as_double() - w0 < 2 do emu.wait(0.001) end
      local b = {}
      for i = 0, tonumber(nn) - 1 do b[#b + 1] = string.format("%02x", sp:read_u8(ad + i)) end
      pl:write(string.format("R %04X %s\n", ad, table.concat(b)))
    elseif kind == "h" then                   -- "h:code:w,w,...": the rules' test code (H_RUL) on those words
      local code, ws = rest:match("(%d+):?(.*)")
      local i = 0
      for v in string.gmatch(ws, "(%d+)") do
        sp:write_u8(0x1A00 + 2 * i, tonumber(v) >> 8); sp:write_u8(0x1A01 + 2 * i, tonumber(v) & 0xFF); i = i + 1
      end
      sp:write_u8(0x10FB, tonumber(code))
      local w0 = m.time:as_double()
      while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 20 do emu.wait(0.05) end
      local b = {}
      for k = 0, 15 do b[#b + 1] = string.format("%02x", sp:read_u8(0x1A00 + k)) end
      pl:write(string.format("H %s %s\n", code, table.concat(b)))
    elseif kind == "o" then
      local ad, hx = rest:match("(%x+):(%x+)")
      ad = tonumber(ad, 16)
      for i = 0, #hx / 2 - 1 do sp:write_u8(ad + i, tonumber(hx:sub(2 * i + 1, 2 * i + 2), 16)) end
    elseif kind == "w" then
      local w0 = m.time:as_double()
      while m.time:as_double() - w0 < tonumber(rest) do
        emu.wait(step)
        np = np + 1
        m.screens[":screen"]:snapshot(string.format("%s/P%04d.png", out, np))
        local mem = ""
        for ad in string.gmatch(os.getenv("N1_PLAYMEM") or "", "(%x+)") do
          mem = mem .. string.format(" %s=%02x", ad, sp:read_u8(tonumber(ad, 16)))
        end
        pl:write(string.format("P%04d %.2f smode %d %s%s\n", np, m.time:as_double() - t0p, sp:read_u8(0x1EFD), a, mem))
      end
    end
  end
  pl:close()
  m:exit()
  return
end
local click_state = false
local function click(jx, jy, b, smode)
  jx, jy, b = tonumber(jx), tonumber(jy), tonumber(b)
  if smode then sp:write_u8(0x1EFD, smode) end   -- (N1_SPELLS: the spell panel's mode the rules would have set)
  stick(jx, jy)
  local w0 = m.time:as_double()
  while not (sp:read_u8(0x1B06) == jx and sp:read_u8(0x1B07) == jy) and m.time:as_double() - w0 < 2 do emu.wait(0.02) end
  emu.wait(0.1)
  local clk, drawn = sp:read_u8(0x1B09), sp:read_u8(0xF1)
  if b > 0 then
    local f = m.ioport.ports[":joystick_buttons"].fields["Right Button " .. b]
    f:set_value(1)
    emu.wait(0.05)
    f:clear_value()
    w0 = m.time:as_double()
    while sp:read_u8(0x1B09) == clk and m.time:as_double() - w0 < 2 do emu.wait(0.01) end
  end
  panelwait()                           -- the inventory opened, stepped or closed (step N4d)
  campwait()                            -- the camp menu opened, drawn, done (step N4f)
  repeat
    drawn = sp:read_u8(0xF1)
    emu.wait(0.2)
  until sp:read_u8(0xF1) == drawn
  n = n + 1
  c, d, lv = state()
  local calls = {}
  if os.getenv("N1_DEBUG") then
    local cpu = m.devices[":maincpu"]
    local pcs = {}
    for i = 1, 8 do pcs[#pcs + 1] = string.format("%04X", cpu.state["PC"].value); emu.wait(0.013) end
    print(string.format("click %d,%d,%d: pc %s, $FFA1 %02X $FFA2 %02X", jx, jy, b, table.concat(pcs, " "),
      sp:read_u8(0xFFA1), sp:read_u8(0xFFA2)))
  end
  if b > 0 then
    for i = 0, math.min(sp:read_u8(0x1B0A), 8) - 1 do calls[#calls + 1] = tostring(sp:read_u8(0x1B0B + i)) end
  end
  local name = string.format("%02d-CLICK.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  local extra = ""
  if smode then
    extra = string.format(" SM=%d", smode)
    sp:write_u8(0x1EFD, 0)
  end
  if click_state then                   -- (N1_DROPS: the party's table and the member selected, which the checks
    extra = string.format(" P=%s S=%d", mem(0x1700, 196), sp:read_u8(0x1B08))   -- before them changed)
  end
  logw(string.format("%s %d %d %d J=%d,%d C=%d:%d:%s:%d K=%d:%d:%d%s\n", name, c, d, lv, jx, jy, b, sp:read_u8(0x1B08),
    table.concat(calls, "."), sp:read_u8(0x19D0), sp:read_u8(0x1FA1), sp:read_u8(0x1FA3), sp:read_u8(0x1FA5), extra))
end
for jx, jy, b in string.gmatch(os.getenv("N1_CLICKS") or "", "(%d+),(%d+),(%d)") do
  click(tonumber(jx), tonumber(jy), tonumber(b))
end
-- N1_KEYPRESS "k:row,col,mods c:jx,jy,b ...": (step N5b7) CoCo keys, each its matrix field (row, column) pressed
-- with SHIFT (mods bit 0) and ALT (bit 1) held: the program reads it as the PC's key (src/kern/inv.asm pkey) and the
-- rules offer it to the nodes (src/rules/keys.c); NN-KEY.png, logged as a click is (C=K:member:nodes:mode) with
-- KP=row,col,mods; c: a click as N1_CLICKS' (the camp's Exit)
local function keypress(r, c, mods)
  local fs = {field(r, 1 << c)}
  if mods & 1 ~= 0 then fs[#fs + 1] = field(6, 0x80) end
  if mods & 2 ~= 0 then fs[#fs + 1] = field(6, 0x08) end
  local clk = sp:read_u8(0x1B09)
  for i = #fs, 1, -1 do fs[i]:set_value(1); emu.wait(0.02) end
  emu.wait(0.1)
  if os.getenv("N1_DEBUG") then
    print(string.format("key %d,%d,%d: K_KEY %02x%02x kd %02x code %02x%02x c_on %d", r, c, mods, sp:read_u8(0x1FA9),
      sp:read_u8(0x1FAA), sp:read_u8(0x0FE3), sp:read_u8(0x0FE4), sp:read_u8(0x0FE5), sp:read_u8(0x1FA1)))
  end
  for _, f in ipairs(fs) do f:clear_value() end
  emu.wait(0.2)
  panelwait()
  campwait()
  local drawn
  repeat
    drawn = sp:read_u8(0xF1)
    emu.wait(0.2)
  until sp:read_u8(0xF1) == drawn
  n = n + 1
  local cc, dd, lv = state()
  if os.getenv("N1_DEBUG") then
    print(string.format("  after: camp on %d cur %d next %d lit %d hot %d K_KEY %02x%02x", sp:read_u8(0x1FA1),
      sp:read_u8(0x1FA3), sp:read_u8(0x1FA4), sp:read_u8(0x1FA5), sp:read_u8(0x1FA6), sp:read_u8(0x1FA9), sp:read_u8(0x1FAA)))
  end
  local calls = {}
  for i = 0, math.min(sp:read_u8(0x1B0A), 8) - 1 do calls[#calls + 1] = tostring(sp:read_u8(0x1B0B + i)) end
  local name = string.format("%02d-KEY.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d KP=%d,%d,%d C=K:%d:%s:%d K=%d:%d:%d\n", name, cc, dd, lv, r, c, mods,
    sp:read_u8(0x1B08), table.concat(calls, "."), sp:read_u8(0x19D0), sp:read_u8(0x1FA1), sp:read_u8(0x1FA3),
    sp:read_u8(0x1FA5)))
end
for kind, a, b, c in string.gmatch(os.getenv("N1_KEYPRESS") or "", "(%a):(%d+),(%d+),(%d+)") do
  if kind == "k" then
    sp:write_u8(0x1B0A, 0)
    keypress(tonumber(a), tonumber(b), tonumber(c))
  else
    click(tonumber(a), tonumber(b), tonumber(c))
  end
end
-- N1_SPELLS "jx,jy,b,s ...": (lists 2a and 3a) clicks as N1_CLICKS', each with the spell panel's mode K_SMODE ($1EFD)
-- set to s for it (1 the panel up: src/kern/ptr.asm walks list 1a's, 2a's or 3a's nodes), logged with SM=s
for jx, jy, b, sm in string.gmatch(os.getenv("N1_SPELLS") or "", "(%d+),(%d+),(%d),(%d)") do
  click(tonumber(jx), tonumber(jy), tonumber(b), tonumber(sm))
end
-- N1_PARTY "hex ...": on the level the party is on, the harness writes the program's party table (196
-- bytes at $1700, src/kern/ui.asm), asks for the blocks to be drawn again ($10F0 = 2, as a level change does)
-- and turns right: NN-PARTY.png, the table logged as P=hex
for hx in string.gmatch(os.getenv("N1_PARTY") or "", "(%x+)") do
  for i = 0, #hx / 2 - 1 do sp:write_u8(0x1700 + i, tonumber(hx:sub(2 * i + 1, 2 * i + 2), 16)) end
  sp:write_u8(0x10F0, 2)
  n = n + 1
  press(6, 0x20)
  c, d, lv = state()
  local name = string.format("%02d-PARTY.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d P=%s\n", name, c, d, lv, hx))
end
-- N1_INV "sel:mode:party:inv:info ...": the harness writes the program's party table (196 bytes at $1700),
-- its inventories (192 at $1910) and character information (156 at $1F00, src/kern/inv.inc), and has member
-- sel's inventory (mode 1, as a face's click does) or character information (mode 2) drawn: NN-INV.png,
-- logged with P=, I=, F=, S=sel and Q=mode; after the last, closed (gPanelMode 0, as the portrait's click
-- does): NN-INVX.png
local invs, last = 0, nil
for sel, md, ph, ih, fh in string.gmatch(os.getenv("N1_INV") or "", "(%d+):(%d+):(%x+):(%x+):(%x+)") do
  for i = 0, #ph / 2 - 1 do sp:write_u8(0x1700 + i, tonumber(ph:sub(2 * i + 1, 2 * i + 2), 16)) end
  for i = 0, #ih / 2 - 1 do sp:write_u8(0x1910 + i, tonumber(ih:sub(2 * i + 1, 2 * i + 2), 16)) end
  for i = 0, #fh / 2 - 1 do sp:write_u8(0x1F00 + i, tonumber(fh:sub(2 * i + 1, 2 * i + 2), 16)) end
  sp:write_u8(0x1B08, tonumber(sel))
  sp:write_u8(0x19D0, tonumber(md))
  sp:write_u8(0x19D1, 1)
  emu.wait(0.05)
  panelwait()
  emu.wait(0.1)
  n = n + 1
  invs = invs + 1
  c, d, lv = state()
  local name = string.format("%02d-INV.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d P=%s I=%s F=%s S=%s Q=%s\n", name, c, d, lv, ph, ih, fh, sel, md))
  last = ph
end
if invs > 0 then
  sp:write_u8(0x19D0, 0)
  sp:write_u8(0x19D3, 0)
  sp:write_u8(0x19D1, 1)
  emu.wait(0.05)
  panelwait()
  emu.wait(0.1)
  n = n + 1
  c, d, lv = state()
  local name = string.format("%02d-INVX.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d P=%s X\n", name, c, d, lv, last))
end
-- N1_RULES "STATE,N ...": the rules' checks (step N5a, src/rules/, called through the kernel's rcall): the harness
-- writes the random state (big-endian) at $1A00 and N at $10FB; the loop runs the check and clears $10FB. For N 1 to
-- 127, r_selftest's dice rolled N times into $1A00 as words; logged to rules.txt as "STATE N word ... high". For N
-- 128, r_ptest's party (src/rules/party.c): the six members' hit points as words, a message printed through the
-- kernel (k_msg, at $1FC0) and the party blocks drawn again from the table it changed; logged as "STATE 128 before
-- word ... high message after" (the kernel's party table, 196 bytes at $1700, before and after), then a turn and
-- NN-PARTY.png with the table and the message (P=, T=: tools/n1check.py). The state's high word is at $1AFE
-- (tools/nrules.py check)
local rulesf
for st, rn in string.gmatch(os.getenv("N1_RULES") or "", "(%x+),(%d+)") do
  rulesf = rulesf or assert(io.open(out .. "/rules.txt", "w"))
  local v, k = tonumber(st, 16), tonumber(rn)
  local before = mem(0x1700, 196)
  for i = 0, 3 do sp:write_u8(0x1A00 + i, (v >> (24 - 8 * i)) & 0xFF) end
  sp:write_u8(0x10FB, k)
  local w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 5 do emu.wait(0.02) end
  local dt = m.time:as_double() - w0
  local w = {}
  for i = 0, (k == 128 and 6 or k) - 1 do
    w[#w + 1] = string.format("%04x", (sp:read_u8(0x1A00 + 2 * i) << 8) | sp:read_u8(0x1A01 + 2 * i))
  end
  w[#w + 1] = string.format("%04x", (sp:read_u8(0x1AFE) << 8) | sp:read_u8(0x1AFF))
  if k == 128 then
    local mlen = 0
    while mlen < 64 and sp:read_u8(0x1FC0 + mlen) ~= 0 do mlen = mlen + 1 end
    local msg, after = mem(0x1FC0, mlen), mem(0x1700, 196)
    rulesf:write(string.format("%s %d %s %s %s %s\n", st, k, before, table.concat(w, " "), msg, after))
    print(string.format("n1: the rules' party check from %s: %.1f ms to the answer", st, 1000 * dt))
    n = n + 1
    press(6, 0x20)
    c, d, lv = state()
    local name = string.format("%02d-PARTY.png", n)
    m.screens[":screen"]:snapshot(out .. "/" .. name)
    logw(string.format("%s %d %d %d P=%s T=%s\n", name, c, d, lv, after, msg))
  else
    rulesf:write(string.format("%s %d %s\n", st, k, table.concat(w, " ")))
    print(string.format("n1: the rules' dice from %s, %d rolls: %.1f ms to the answer", st, k, 1000 * dt))
  end
end
if rulesf then rulesf:close() end
-- N1_CARRY "item,jx,jy ...": the carried item (step N5b2): the harness writes the item at $1A00 and 129 at $10FB, so
-- the loop has the rules run SetMouseItem (src/rules/party.c r_set_mouse_item: its name and " taken." in the message
-- window, the pointer its icon), then moves the stick to (jx, jy): NN-CARRY.png, logged with G=item and the party's
-- table (P=, which the party check before changed; tools/n1check.py)
for it, jx, jy in string.gmatch(os.getenv("N1_CARRY") or "", "(%d+),(%d+),(%d+)") do
  it, jx, jy = tonumber(it), tonumber(jx), tonumber(jy)
  sp:write_u8(0x1A00, it >> 8)
  sp:write_u8(0x1A01, it & 0xFF)
  sp:write_u8(0x10FB, 129)
  local w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 5 do emu.wait(0.02) end
  print(string.format("n1: SetMouseItem(%d): %.1f ms", it, 1000 * (m.time:as_double() - w0)))
  stick(jx, jy)
  w0 = m.time:as_double()
  while not (sp:read_u8(0x1B06) == jx and sp:read_u8(0x1B07) == jy) and m.time:as_double() - w0 < 2 do emu.wait(0.02) end
  emu.wait(0.2)
  n = n + 1
  c, d, lv = state()
  local name = string.format("%02d-CARRY.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d G=%d P=%s\n", name, c, d, lv, it, mem(0x1700, 196)))
end
-- N1_DROPS "jx,jy,b ...": more clicks, after the carried items (step N5b6): the last one dropped on the floor, taken
-- and dropped again, its picture one the level's pack does not hold (the program reads it into its cache, $3E)
click_state = true
for jx, jy, b in string.gmatch(os.getenv("N1_DROPS") or "", "(%d+),(%d+),(%d)") do
  click(tonumber(jx), tonumber(jy), tonumber(b))
end
-- N1_FLIGHTS "hex;hex;...": (step N5h) after the clicks, before the clock's and the monsters' checks
-- (which change what the model knows: the clock, a dagger landed), on level 1: for each, ten things in flight set by the
-- rules' check (src/rules/fly.c r_ftest, H_RUL 132: 81 bytes at $1A00, each one's view slot, quarter, heading and
-- picture, then the party's facing meanwhile; tools/nfx.py spec) and the view drawn with them: NN-FLY.png, the rules' records (180 bytes) logged as Y=hex
for spec in string.gmatch(os.getenv("N1_FLIGHTS") or "", "(%x+)") do
  for i = 0, 80 do sp:write_u8(0x1A00 + i, tonumber(spec:sub(2 * i + 1, 2 * i + 2), 16)) end
  local drawn = sp:read_u8(0xF1)
  sp:write_u8(0x10FB, 132)
  local w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
  local y = {}
  for i = 0, 179 do y[#y + 1] = string.format("%02x", sp:read_u8(0x1A00 + i)) end
  emu.wait(0.3)
  w0 = m.time:as_double()
  while sp:read_u8(sp:read_u8(0x8D) == 0 and 0x1B20 or 0x1BB4) == 0 and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
  emu.wait(0.1)
  n = n + 1
  local c, d, lv = state()
  local name = string.format("%02d-FLY.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d Y=%s Z=%s\n", name, c, d, lv, table.concat(y), mem(0x0100, 0x55)))
end
-- N1_BURSTS "hex;...": (step N5h) then bursts (src/rules/fly.c r_btest, H_RUL 133: 9 bytes at $1A00, the random
-- state, the view slot, the missile's mode, the pass to stop after, its THROWN row, the party's facing meanwhile;
-- tools/nfx.py bspec), each stopped
-- twice (F_PAUSE, $0159): before its first pass, its particles' rows (the draw list's low RAM, $0200 to $07DB and
-- $0C00 to $0F83) logged as R=hex; after the pass, NN-BURST.png, logged with B=slot,mode,pass
for spec in string.gmatch(os.getenv("N1_BURSTS") or "", "(%x+)") do
  for i = 0, 8 do sp:write_u8(0x1A00 + i, tonumber(spec:sub(2 * i + 1, 2 * i + 2), 16)) end
  sp:write_u8(0x10FB, 133)
  local w0 = m.time:as_double()
  while sp:read_u8(0x0159) ~= 1 and m.time:as_double() - w0 < 10 do emu.wait(0.005) end
  local r = {}
  for a = 0x0200, 0x07DB do r[#r + 1] = string.format("%02x", sp:read_u8(a)) end
  for a = 0x0C00, 0x0F83 do r[#r + 1] = string.format("%02x", sp:read_u8(a)) end
  sp:write_u8(0x0159, 0)
  w0 = m.time:as_double()
  while sp:read_u8(0x0159) ~= 2 and m.time:as_double() - w0 < 20 do emu.wait(0.005) end
  emu.wait(0.06)                        -- (the screen shown since: a few frames)
  n = n + 1
  local c, d, lv = state()
  local name = string.format("%02d-BURST.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d B=%d,%d,%d,%d R=%s\n", name, c, d, lv, tonumber(spec:sub(9, 10), 16),
    tonumber(spec:sub(11, 12), 16), tonumber(spec:sub(13, 14), 16), tonumber(spec:sub(15, 16), 16), table.concat(r)))
  sp:write_u8(0x0159, 0)
  w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 60 do emu.wait(0.02) end   -- (a Cone of Cold
  emu.wait(0.3)                         -- stopped at pass 3 ends some 30 s after: N9e's keyboard queue took it past 30)
end
-- N1_FLASHES "hex;...": (step N5h) then the flashes and the flames (src/rules/flash.c r_xtest, H_RUL 134: 3 bytes at
-- $1A00: what, the member, the pass to stop after; tools/nfx.py xspec), stopped after that pass (F_PAUSE 2):
-- NN-FLASH.png, logged with X=what,member,pass,the members flashed,the panel's mode
for spec in string.gmatch(os.getenv("N1_FLASHES") or "", "(%x+)") do
  for i = 0, 2 do sp:write_u8(0x1A00 + i, tonumber(spec:sub(2 * i + 1, 2 * i + 2), 16)) end
  sp:write_u8(0x10FB, 134)
  local w0 = m.time:as_double()
  while sp:read_u8(0x0159) ~= 2 and m.time:as_double() - w0 < 20 do emu.wait(0.005) end
  emu.wait(0.06)
  n = n + 1
  local c, d, lv = state()
  local name = string.format("%02d-FLASH.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  sp:write_u8(0x0159, 0)
  w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 30 do emu.wait(0.02) end
  logw(string.format("%s %d %d %d P=%s X=%d,%d,%d,%d,%d\n", name, c, d, lv, mem(0x1700, 196),
    tonumber(spec:sub(1, 2), 16), tonumber(spec:sub(3, 4), 16), tonumber(spec:sub(5, 6), 16), sp:read_u8(0x1A00),
    sp:read_u8(0x1A01)))
  emu.wait(0.5)
end
-- N1_TIMED "STATE": the clock (step N5c), last, as it changes the party: (1) its rate, the clock running for 10 s
-- of the machine's time; (2) the rules' check of the timed effects (src/rules/clock.c r_ttest, H_RUL 130) from the
-- random state STATE: its words at $1A00 and the random state's high word at $1AFE, logged to timed.txt as
-- "STATE word ... high", the clock's as "clock TICKS SECONDS" (tools/nrules.py check)
for st in string.gmatch(os.getenv("N1_TIMED") or "", "(%x+)") do
  local tf = assert(io.open(out .. "/timed.txt", "w"))
  local function ticks() return (sp:read_u8(0x1EF6) << 24) | (sp:read_u8(0x1EF7) << 16) | (sp:read_u8(0x1EF8) << 8) | sp:read_u8(0x1EF9) end
  local k0, w0 = ticks(), m.time:as_double()
  sp:write_u8(0x1EFA, sp:read_u8(0x1EFA) & 0xFE)
  emu.wait(10)
  sp:write_u8(0x1EFA, sp:read_u8(0x1EFA) | 1)
  local k1, w1 = ticks(), m.time:as_double()
  tf:write(string.format("clock %d %.4f\n", k1 - k0, w1 - w0))
  print(string.format("n1: the game clock: %d ticks in %.2f s (%.3f a second; the PC's 18.207)", k1 - k0, w1 - w0, (k1 - k0) / (w1 - w0)))
  local v = tonumber(st, 16)
  for i = 0, 3 do sp:write_u8(0x1A00 + i, (v >> (24 - 8 * i)) & 0xFF) end
  sp:write_u8(0x10FB, 130)
  w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
  local w = {}
  for i = 0, 81 do w[#w + 1] = string.format("%04x", (sp:read_u8(0x1A00 + 2 * i) << 8) | sp:read_u8(0x1A01 + 2 * i)) end
  w[#w + 1] = string.format("%04x", (sp:read_u8(0x1AFE) << 8) | sp:read_u8(0x1AFF))
  tf:write(string.format("%s %s\n", st, table.concat(w, " ")))
  tf:close()
  print(string.format("n1: the rules' clock check from %s: %.1f ms", st, 1000 * (m.time:as_double() - w0)))
  emu.wait(0.5)
  n = n + 1
  m.screens[":screen"]:snapshot(string.format("%s/%02d-TIMED.png", out, n))
  -- (step N5d) then the monsters' check (src/rules/monst.c r_mtest, H_RUL 131) on level 1 from the same random state:
  -- mtest.txt "STATE dircell maze flags word ... high" (the level's maze, 4096 bytes, and wall flags, 256, in hex as the
  -- CoCo has them: tools/nrules.py mtest), and an MTEST shot with the monsters as the rules left them
  local tries = 0
  while sp:read_u8(0x91) ~= 1 and tries < 12 do
    nextlvl()
    tries = tries + 1
  end
  settle()
  local mf = assert(io.open(out .. "/mtest.txt", "w"))
  local dc = ((sp:read_u8(0x82) & 3) << 12) | (sp:read_u8(0x80) << 8) | sp:read_u8(0x81)
  for i = 0, 3 do sp:write_u8(0x1A00 + i, (v >> (24 - 8 * i)) & 0xFF) end
  sp:write_u8(0x10FB, 131)
  w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 60 do emu.wait(0.02) end
  local mz, fl = {}, {}
  settle()                              -- (the level's tables mapped while it reads them, as for a write)
  local maze = tonumber(os.getenv("N1_MAZEAT") or "0")
  local flags = tonumber(os.getenv("N1_FLAGSAT") or "0")
  for i = 0, 4095 do mz[#mz + 1] = string.format("%02x", sp:read_u8(maze + i)) end
  for i = 0, 255 do fl[#fl + 1] = string.format("%02x", sp:read_u8(flags + i)) end
  w = {}
  for i = 0, 114 do w[#w + 1] = string.format("%04x", (sp:read_u8(0x1A00 + 2 * i) << 8) | sp:read_u8(0x1A01 + 2 * i)) end
  w[#w + 1] = string.format("%04x", (sp:read_u8(0x1AFE) << 8) | sp:read_u8(0x1AFF))
  mf:write(string.format("%s %d %s %s %s\n", st, dc, table.concat(mz), table.concat(fl), table.concat(w, " ")))
  mf:close()
  print(string.format("n1: the rules' monster check from %s: %.1f s", st, m.time:as_double() - w0))
  -- (the effects due after it, the blocks it changed drawn: the pointer is off the screen on view meanwhile, until it
  -- is on it again: p_ra or p_rb by the screen on view)
  emu.wait(0.5)
  w0 = m.time:as_double()
  while sp:read_u8(sp:read_u8(0x8D) == 0 and 0x1B20 or 0x1BB4) == 0 and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
  emu.wait(0.1)
  n = n + 1
  local c, d, lv = state()
  local name = string.format("%02d-MTEST.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d\n", name, c, d, lv))
end
-- (step N6c) N1_STAIRS "level:cell:dir:KEY,...": last, the clock stopped by the checks before: the party set on the level
-- at the cell and facing (as a POKE: H_PLACE), then each key pressed and its STAIRS shot logged: level 1's stairs down
-- and level 2's back up (tools/n1check.py STAIRS), the level changes their scripts' LOAD LEVEL
for lvl, c0, d0, ks in string.gmatch(os.getenv("N1_STAIRS") or "", "(%d+):(%d+):(%d+):([%u%d,]+)") do
  lvl, c0, d0 = tonumber(lvl), tonumber(c0), tonumber(d0)
  local tries = 0
  while sp:read_u8(0x91) ~= lvl and tries < 12 do
    nextlvl()
    tries = tries + 1
  end
  sp:write_u8(0x80, c0 >> 8)
  sp:write_u8(0x10FC, 1)
  sp:write_u8(0x81, c0 & 255)
  sp:write_u8(0x82, (d0 + 1) & 3)
  press(6, 0x20)
  for k in string.gmatch(ks, "%u[%u%d]*") do
    press(fields[k][1], fields[k][2])
    n = n + 1
    local c, d, lv = state()
    local name = string.format("%02d-STAIRS.png", n)
    m.screens[":screen"]:snapshot(out .. "/" .. name)
    logw(string.format("%s %d %d %d\n", name, c, d, lv))
  end
end
-- (step N6d) N1_WALLS "level:cell:dir:jx,jy": last, the party set (as a POKE) facing a closed door with a button, then
-- SPACE (ActivateWallAhead) and a press on the button at the stick's (jx, jy) (ClickWallAhead): the rules' through the
-- kernel's kinds 19 and 18 (src/rules/wall.c); after each the clock run 3 s, the door's effect stepping it all the way,
-- then stopped again: a WALL shot (tools/n1check.py)
for lvl, c0, d0, jx, jy in string.gmatch(os.getenv("N1_WALLS") or "", "(%d+):(%d+):(%d+):(%d+),(%d+)") do
  lvl, c0, d0, jx, jy = tonumber(lvl), tonumber(c0), tonumber(d0), tonumber(jx), tonumber(jy)
  local tries = 0
  while sp:read_u8(0x91) ~= lvl and tries < 12 do
    nextlvl()
    tries = tries + 1
  end
  sp:write_u8(0x80, c0 >> 8)
  sp:write_u8(0x10FC, 1)
  sp:write_u8(0x81, c0 & 255)
  sp:write_u8(0x82, (d0 + 1) & 3)
  press(6, 0x20)
  n = n + 1
  local c, d, lv = state()
  local name = string.format("%02d-WALLAT.png", n)   -- (the place, its view: tools/n1check.py)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d\n", name, c, d, lv))
  for k = 1, 2 do
    if k == 1 then
      press(3, 0x80)
    else
      stick(jx, jy)
      local w0 = m.time:as_double()
      while not (sp:read_u8(0x1B06) == jx and sp:read_u8(0x1B07) == jy) and m.time:as_double() - w0 < 2 do emu.wait(0.02) end
      emu.wait(0.1)
      local f = m.ioport.ports[":joystick_buttons"].fields["Right Button 1"]
      f:set_value(1)
      emu.wait(0.05)
      f:clear_value()
    end
    sp:write_u8(0x1EFA, sp:read_u8(0x1EFA) & 0xFE)
    emu.wait(3)
    sp:write_u8(0x1EFA, sp:read_u8(0x1EFA) | 1)
    local w0, last, quiet = m.time:as_double(), -1, 0
    while quiet < 0.33 and m.time:as_double() - w0 < 5 do
      local v = (sp:read_u8(0xF0) << 8) | sp:read_u8(0xF1)
      if v ~= last then last, quiet = v, 0 else quiet = quiet + 0.03 end
      emu.wait(0.03)
    end
    n = n + 1
    local c, d, lv = state()
    local name = string.format("%02d-WALL.png", n)
    m.screens[":screen"]:snapshot(out .. "/" .. name)
    logw(string.format("%s %d %d %d\n", name, c, d, lv))
  end
end
-- (step N7a) N1_SAVES "name=jx,jy ...": last in the main session, the camp's Game Options (src/rules/camp.c, save.c),
-- the clock stopped: Save Game, Yes ("Game saved.", which waits 120 frames), out of the camp: a SAVED shot and the
-- state's digest (save.c r_gtest, H_RUL 136); a turn and a step, then level 2 (N): MOVED; Load Game, Yes, the camp left by the load:
-- LOADED and the digest again; Quit Game, No, out: QUITNO. The boxes are shot as BOX (not modelled: tools/n1check.py).
-- The digests to saves.txt as "NAME word ..." (tools/nrules.py saves, with the card read back after the session)
local at = {}
for k, jx, jy in string.gmatch(os.getenv("N1_SAVES") or os.getenv("N1_QUIT") or os.getenv("N1_EXIT") or "",
                               "(%a+)=(%d+),(%d+)") do
  at[k] = {tonumber(jx), tonumber(jy)}
end
local function spress(k)
  local p = at[k]
  stick(p[1], p[2])
  local w0 = m.time:as_double()
  while not (sp:read_u8(0x1B06) == p[1] and sp:read_u8(0x1B07) == p[2]) and m.time:as_double() - w0 < 2 do emu.wait(0.02) end
  emu.wait(0.1)
  local f = m.ioport.ports[":joystick_buttons"].fields["Right Button 1"]
  local clk = sp:read_u8(0x1B09)
  f:set_value(1)
  emu.wait(0.05)
  -- held until the program takes it (p_clk: ptick's look saw it), as tpress holds a key: a press of 0.05 s made while
  -- the camp worked without looking (a scroll scribed: seconds) was lost, and the camp's Exit with it
  w0 = m.time:as_double()
  while sp:read_u8(0x1B09) == clk and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
  f:clear_value()
end
local function sclick(k, s)
  spress(k)
  emu.wait(s or 0.5)
  campwait()
  local drawn
  repeat
    drawn = sp:read_u8(0xF1)
    emu.wait(0.2)
  until sp:read_u8(0xF1) == drawn
end
local function sshot(tag)
  n = n + 1
  local c, d, lv = state()
  local name = string.format("%02d-%s.png", n, tag)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  logw(string.format("%s %d %d %d\n", name, c, d, lv))
end
local function digest(sf, tag)
  sp:write_u8(0x10FB, 136)
  local w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 20 do emu.wait(0.05) end
  local w = {}
  for i = 0, 7 do w[#w + 1] = string.format("%04x", (sp:read_u8(0x1A00 + 2 * i) << 8) | sp:read_u8(0x1A01 + 2 * i)) end
  sf:write(tag .. " " .. table.concat(w, " ") .. "\n")
end
if os.getenv("N1_SAVES") then
  local sf = assert(io.open(out .. "/saves.txt", "w"))
  sclick("camp")
  sclick("go")
  sclick("save")
  sshot("BOX")
  local t0 = m.time:as_double()
  spress("yes")
  for i = 1, 3 do                       -- ("Game saved.", up for 120 frames after the card's writes: one of these)
    emu.wait(i == 1 and 1.5 or 1)
    sshot("BOX")
  end
  emu.wait(3)                           -- (the box gone by itself: Game Options again)
  campwait()
  print(string.format("n1: Save Game, from Yes to Game Options again: %.1f s", m.time:as_double() - t0))
  sclick("oexit")
  sclick("exit")
  sshot("SAVED")
  digest(sf, "SAVED")
  press(fields.F1[1], fields.F1[2])
  press(fields.UP[1], fields.UP[2])
  sshot("MOVED")
  press(fields.N[1], fields.N[2])       -- (the harness's next level: the load brings the saved one back)
  sshot("MOVED")
  sclick("camp")
  sclick("go")
  sclick("load")
  sshot("BOX")
  t0 = m.time:as_double()
  local drawn = sp:read_u8(0xF1)
  spress("yes")
  while sp:read_u8(0xF1) == drawn and m.time:as_double() - t0 < 20 do emu.wait(0.01) end
  if sp:read_u8(0xF1) == drawn then print("n1: Load Game: no view drawn after it") end
  print(string.format("n1: Load Game, from Yes to the view: %.1f s", m.time:as_double() - t0))
  repeat                                -- (the draws settled)
    drawn = sp:read_u8(0xF1)
    emu.wait(0.3)
  until sp:read_u8(0xF1) == drawn
  sshot("LOADED")
  digest(sf, "LOADED")
  sclick("camp")
  sclick("go")
  sclick("quit")
  sshot("BOX")
  sclick("no")
  sclick("oexit")
  sclick("exit")
  sshot("QUITNO")
  sf:close()
end
-- (step N7b) N1_SCRIBE "member:place:spell ...": after the saves block, each of those places' items made a scroll of
-- the spell (H_RUL 137, src/rules/kern.c r_test), then Scribe Scrolls, member 3 (its portrait), the list's first row
-- pressed as many times, out of the camp: SCRIBED (the place's view). The list after each press is shot as BOX (not
-- modelled). The six spell books and member 0's two hands before and after (H_RUL 138) to scribe.txt as "BEFORE
-- word ..." and "AFTER word ..." (tools/nrules.py scribe)
local function rtest(code, words, nw)
  for i, v in ipairs(words or {}) do
    sp:write_u8(0x1A00 + 2 * (i - 1), v >> 8)
    sp:write_u8(0x1A01 + 2 * (i - 1), v & 0xFF)
  end
  sp:write_u8(0x10FB, code)
  local w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 20 do emu.wait(0.05) end
  local w = {}
  for i = 0, (nw or 14) - 1 do w[#w + 1] = string.format("%04x", (sp:read_u8(0x1A00 + 2 * i) << 8) | sp:read_u8(0x1A01 + 2 * i)) end
  return table.concat(w, " ")
end
if os.getenv("N1_SCRIBE") and at.camp then
  local sf = assert(io.open(out .. "/scribe.txt", "w"))
  local k = 0
  for mm, pl, sv in string.gmatch(os.getenv("N1_SCRIBE"), "(%d+):(%d+):(%d+)") do
    rtest(137, {tonumber(mm), tonumber(pl), tonumber(sv)})
    k = k + 1
  end
  sf:write("BEFORE " .. rtest(138) .. "\n")
  sclick("camp")
  sclick("scribe")
  sclick("mage")
  sshot("BOX")
  for i = 1, k do
    sclick("row")
    sshot("BOX")
  end
  sclick("exit")
  sshot("SCRIBED")
  sf:write("AFTER " .. rtest(138) .. "\n")
  -- (after the host's second play) the spell panel's rows, each member's book (mage, then cleric) at levels 1 and 2
  -- (H_RUL 143: the book's six values, the rows) as "SPROWS member cleric level word ..." (tools/nrules.py sprows)
  for who = 0, 3 do
    for cl = 0, 1 do
      for lv = 0, 1 do
        sf:write(string.format("SPROWS %d %d %d %s\n", who, cl, lv, rtest(143, {who, cl, lv, 0}, 80)))
      end
    end
  end
  for cl = 0, 1 do                              -- (and a book of spells 1 to 6, so that names are read)
    sf:write(string.format("SPROWS 3 %d 0 %s\n", cl, rtest(143, {3, cl, 0, 1}, 80)))
  end
  sf:close()
end
-- (step N7c1) N1_PANELS "level:cell:dir:k1,k2,...;...": the event panels as the scripts open them: N to the level,
-- the party put on the panel's cell facing dir as a step would (no H_PLACE: the rules run the cell's scripts, mode 1),
-- the panel shot as BOX; the keys written into the kernel's key word (K_KEY, $1FA9: the PC's codes), each followed by
-- a BOX shot; then confirm keys (2Bh) until the panel is over (c_on clear), and the view drawn again: PANELED; the game flags and the
-- members' status and names (H_RUL 139) to panels.txt as "LEVEL word ..." (tools/nrules.py panels)
local function pkey(code)
  sp:write_u8(0x1FA9, code >> 8)
  sp:write_u8(0x1FAA, code & 0xFF)
  local w0 = m.time:as_double()
  while (sp:read_u8(0x1FA9) | sp:read_u8(0x1FAA)) ~= 0 and m.time:as_double() - w0 < 3 do emu.wait(0.02) end
  emu.wait(0.4)
end
if os.getenv("N1_PANELS") then
  local pf = assert(io.open(out .. "/panels.txt", "w"))
  for lvl, c0, d0, ks in string.gmatch(os.getenv("N1_PANELS"), "(%d+):(%d+):(%d+):([%x,]*)") do
    lvl, c0, d0 = tonumber(lvl), tonumber(c0), tonumber(d0)
    local tries = 0
    while sp:read_u8(0x91) ~= lvl and tries < 12 do
      nextlvl()
      tries = tries + 1
    end
    settle()
    sp:write_u8(0x82, d0)
    sp:write_u8(0x80, c0 >> 8)
    sp:write_u8(0x81, c0 & 255)
    local w0 = m.time:as_double()        -- the panel up: the camp's loop flag (c_on, $1FA1) set while it runs
    while sp:read_u8(0x1FA1) == 0 and m.time:as_double() - w0 < 10 do emu.wait(0.05) end
    emu.wait(2)
    sshot("BOX")
    for k in string.gmatch(ks, "%x+") do
      pkey(tonumber(k, 16))
      sshot("BOX")
    end
    local more = 0
    while sp:read_u8(0x1FA1) ~= 0 and more < 40 do
      pkey(0x2B)
      more = more + 1
      if sp:read_u8(0x1FA1) ~= 0 then sshot("BOX") end
    end
    local drawn
    emu.wait(0.5)
    repeat
      drawn = sp:read_u8(0xF1)
      emu.wait(0.3)
    until sp:read_u8(0xF1) == drawn
    sshot("PANELED")
    sp:write_u8(0x10FB, 139)
    w0 = m.time:as_double()
    while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 20 do emu.wait(0.05) end
    local w = {}
    for i = 0, 19 do w[#w + 1] = string.format("%04x", (sp:read_u8(0x1A00 + 2 * i) << 8) | sp:read_u8(0x1A01 + 2 * i)) end
    pf:write(lvl .. " " .. table.concat(w, " ") .. "\n")
    print(string.format("n1: the panel on level %d over after %d confirm keys", lvl, more))
  end
  pf:close()
end
-- (step N7c3) after the panels (six members): Drop Character of member 5 (Dohrum), the camp left: its block emptied
-- (the play screen under it, from the card), the others' faces read from the card; shot as BOX (looked at), and the
-- members (H_RUL 139) to panels.txt as "DROP word ..."
if os.getenv("N1_PANELS") and at.drop then
  stick(at.camp[1], at.camp[2])          -- (the pointer there first, while the panel's redraws end)
  emu.wait(3)
  for _, k in ipairs({"camp", "go", "drop", "fifth", "oexit", "exit"}) do
    sclick(k)
  end
  emu.wait(3)
  sshot("BOX")
  sp:write_u8(0x10FB, 139)
  local w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 20 do emu.wait(0.05) end
  local w = {}
  for i = 0, 19 do w[#w + 1] = string.format("%04x", (sp:read_u8(0x1A00 + 2 * i) << 8) | sp:read_u8(0x1A01 + 2 * i)) end
  local pf = assert(io.open(out .. "/panels.txt", "a"))
  pf:write("DROP " .. table.concat(w, " ") .. "\n")
  pf:close()
end
-- (step N7c4) N1_PORTAL "level:cell:dir:type:value:jx,jy": a portal (tools/n1check.py PORTAL): N to the level, the party set on
-- the cell before it (H_PLACE: no step), facing it (F1 from one more), a free item record made the stone (H_RUL 141)
-- and put on the pointer (129), the wall ahead pressed (the stick at jx, jy: its rectangle's middle): the animation shot as BOX every half second, then, the level
-- loaded by the script, PORTALED (its view the model's)
for lvl, c0, d0, ty, va, jx, jy in string.gmatch(os.getenv("N1_PORTAL") or "", "(%d+):(%d+):(%d+):(%d+):(%d+):(%d+),(%d+)") do
  lvl, c0, d0 = tonumber(lvl), tonumber(c0), tonumber(d0)
  local tries = 0
  while sp:read_u8(0x91) ~= lvl and tries < 12 do
    nextlvl()
    tries = tries + 1
  end
  settle()
  sp:write_u8(0x80, c0 >> 8)
  sp:write_u8(0x10FC, 1)
  sp:write_u8(0x81, c0 & 255)
  sp:write_u8(0x82, (d0 + 1) & 3)
  press(6, 0x20)
  local function ptest(code, words)
    for i, v in ipairs(words) do
      sp:write_u8(0x1A00 + 2 * (i - 1), v >> 8)
      sp:write_u8(0x1A01 + 2 * (i - 1), v & 0xFF)
    end
    sp:write_u8(0x10FB, code)
    local w0 = m.time:as_double()
    while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 20 do emu.wait(0.05) end
    return (sp:read_u8(0x1A00) << 8) | sp:read_u8(0x1A01)
  end
  local item = ptest(141, {tonumber(ty), tonumber(va)})
  ptest(129, {item})
  emu.wait(1)
  at.portal = {tonumber(jx), tonumber(jy)}
  spress("portal")
  local t0 = m.time:as_double()
  for t = 1, 60 do
    emu.wait(0.5)
    if t % 2 == 0 then sshot("BOX") end
    if sp:read_u8(0x91) ~= lvl then break end
  end
  print(string.format("n1: the portal's animation on level %d: %.1f s from the press to the level change", lvl,
    m.time:as_double() - t0))
  local w0 = m.time:as_double()            -- (the level's pack read, the party put on its cell, then the view drawn
  local function cell() return (sp:read_u8(0x80) << 8) | sp:read_u8(0x81) end      -- there: $F2, $F3 its cell)
  while (cell() == c0 or ((sp:read_u8(0xF2) << 8) | sp:read_u8(0xF3)) ~= cell()) and m.time:as_double() - w0 < 30 do
    emu.wait(0.25)
  end
  emu.wait(1)
  local drawn
  repeat
    drawn = sp:read_u8(0xF1)
    emu.wait(0.5)
  until sp:read_u8(0xF1) == drawn
  sshot("PORTALED")
  print(string.format("n1: the portal on level %d: the party on level %d", lvl, sp:read_u8(0x91)))
end
-- (step N7c4b) N1_ENDING "level:cell:dir:monster:mcell:flags": the ending, last in the session (tools/n1check.py
-- ENDING): N to the level, the clock stopped (the monster stays), monster `monster` put on mcell and the game flags
-- ORed with `flags` (H_RUL 142), the party put on the cell (its script: CallOverlayOp 9); the screen kept every half
-- second until WinnerPanel's (c_on): the last before it ENDED (the view after the slide, tools/n1check.py ending_model),
-- one in two seconds BOX; then the panel's pages (BOX), a confirm key each; then Disk BASIC's OK on the screen
-- (ending.txt "ENDING ok", as N1_QUIT's quit.txt)
for lvl, c0, d0, mk, mc, fl in string.gmatch(os.getenv("N1_ENDING") or "", "(%d+):(%d+):(%d+):(%d+):(%d+):(%x+)") do
  lvl, c0, d0, fl = tonumber(lvl), tonumber(c0), tonumber(d0), tonumber(fl, 16)
  local tries = 0
  while sp:read_u8(0x91) ~= lvl and tries < 12 do
    nextlvl()
    tries = tries + 1
  end
  settle()
  sp:write_u8(0x1EFA, sp:read_u8(0x1EFA) | 1)
  local words = {tonumber(mk), tonumber(mc), fl >> 16, fl & 0xFFFF}
  for i, v in ipairs(words) do
    sp:write_u8(0x1A00 + 2 * (i - 1), v >> 8)
    sp:write_u8(0x1A01 + 2 * (i - 1), v & 0xFF)
  end
  sp:write_u8(0x10FB, 142)
  local w0 = m.time:as_double()
  while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 20 do emu.wait(0.05) end
  sp:write_u8(0x82, d0)
  sp:write_u8(0x80, c0 >> 8)
  sp:write_u8(0x81, c0 & 255)
  local t0 = m.time:as_double()
  local k, c, d, lv = 0, 0, 0, 0
  while sp:read_u8(0x1FA1) == 0 and m.time:as_double() - t0 < 120 do
    emu.wait(0.5)
    if sp:read_u8(0x1FA1) == 0 then
      k = k + 1
      c, d, lv = state()
      m.screens[":screen"]:snapshot(string.format("%s/ending-%d.png", out, k % 2))
      if k % 4 == 0 then sshot("BOX") end
    end
  end
  local t1 = m.time:as_double()
  if k > 0 then                          -- (the last kept: the slide's end, the panel not yet drawn)
    local fi = assert(io.open(string.format("%s/ending-%d.png", out, k % 2), "rb"))
    local png = fi:read("a")
    fi:close()
    n = n + 1
    local name = string.format("%02d-ENDED.png", n)
    local fo = assert(io.open(out .. "/" .. name, "wb"))
    fo:write(png)
    fo:close()
    logw(string.format("%s %d %d %d\n", name, c, d, lv))
  end
  local function basic_ok()              -- (Disk BASIC's OK on its text screen)
    for a = 0x0401, 0x05FF do
      if (sp:read_u8(a - 1) & 0x3F) == 0x0F and (sp:read_u8(a) & 0x3F) == 0x0B then return true end
    end
    return false
  end
  local ok, pages = false, 0
  while not ok and pages < 8 do          -- (each page a key: string 33h's two, the password's; the program gone after
    emu.wait(2)                          -- the last, so no wait on the key's being taken)
    ok = basic_ok()
    if not ok then
      sshot("BOX")
      sp:write_u8(0x1FA9, 0)
      sp:write_u8(0x1FAA, 0x2B)
      emu.wait(2)
      pages = pages + 1
      ok = basic_ok()
    end
  end
  local ef = assert(io.open(out .. "/ending.txt", "w"))
  ef:write(string.format("ENDING %s\n", ok and "ok" or "no"))
  ef:close()
  n = n + 1
  m.screens[":screen"]:snapshot(string.format("%s/%02d-QUIT.png", out, n))
  print(string.format("n1: the ending on level %d: %.1f s from the step to WinnerPanel; %d pages; then %s", lvl, t1 - t0,
    pages, ok and "Disk BASIC's OK on the screen" or "no OK on the screen"))
end
-- (step N6) N1_STEST "STATE": the scripts' check (src/rules/script.c r_stest, H_RUL 135), a session of its own
-- (scripts/n1.sh check runs it after the main one, from the boot): the clock stopped, then on each level (N to it) the
-- level's maze and wall flags as its pack has them and the party's place, the random state STATE, the check; logged to
-- stest.txt as "LEVEL DIRCELL MAZE FLAGS word ... high" (tools/nrules.py stest)
for st in string.gmatch(os.getenv("N1_STEST") or "", "(%x+)") do
  local sf = assert(io.open(out .. "/stest.txt", "w"))
  local v = tonumber(st, 16)
  local maze = tonumber(os.getenv("N1_MAZEAT") or "0")
  local flags = tonumber(os.getenv("N1_FLAGSAT") or "0")
  sp:write_u8(0x1EFA, sp:read_u8(0x1EFA) | 1)
  for lvl = 1, 12 do
    local tries = 0
    while sp:read_u8(0x91) ~= lvl and tries < 12 do
      nextlvl()
      tries = tries + 1
    end
    settle()
    local mz, fl = {}, {}
    for i = 0, 4095 do mz[#mz + 1] = string.format("%02x", sp:read_u8(maze + i)) end
    for i = 0, 255 do fl[#fl + 1] = string.format("%02x", sp:read_u8(flags + i)) end
    local dc = ((sp:read_u8(0x82) & 3) << 12) | (sp:read_u8(0x80) << 8) | sp:read_u8(0x81)
    for i = 0, 3 do sp:write_u8(0x1A00 + i, (v >> (24 - 8 * i)) & 0xFF) end
    sp:write_u8(0x10FB, 135)
    local w0 = m.time:as_double()
    while sp:read_u8(0x10FB) ~= 0 and m.time:as_double() - w0 < 120 do emu.wait(0.05) end
    local w = {}
    for i = 0, 12 do w[#w + 1] = string.format("%04x", (sp:read_u8(0x1A00 + 2 * i) << 8) | sp:read_u8(0x1A01 + 2 * i)) end
    w[#w + 1] = string.format("%04x", (sp:read_u8(0x1AFE) << 8) | sp:read_u8(0x1AFF))
    sf:write(string.format("%d %d %s %s %s\n", lvl, dc, table.concat(mz), table.concat(fl), table.concat(w, " ")))
    print(string.format("n1: the scripts' check on level %d: %.1f s", lvl, m.time:as_double() - w0))
    emu.wait(0.5)
    n = n + 1
    m.screens[":screen"]:snapshot(string.format("%s/%02d-STEST.png", out, n))
  end
  sf:close()
end
-- (step N7e) N1_EXIT "name=jx,jy ...": the exit test's session (tools/nexit.py), on a card with a save the PC made (P):
-- loaded from the title, N1_KEYS walked (the PC's W2), then the camp's Save Game, Yes, out: SAVED. The card is read back
-- and its save exported to the PC's format (tools/nsave.py export)
if os.getenv("N1_EXIT") then
  sclick("camp")
  sclick("go")
  sclick("save")
  sshot("BOX")
  spress("yes")
  emu.wait(6.5)                         -- (the card's writes, then "Game saved." for 120 frames)
  campwait()
  sclick("oexit")
  sclick("exit")
  sshot("SAVED")
end
-- (step N7a) N1_QUIT "name=jx,jy ...": last of the scripts' session, Quit Game, Yes: the machine started again (save.c
-- r_quit), Disk BASIC's OK on its 32-column screen ($0400); quit.txt "QUIT ok" or "QUIT no", the screen's first rows
if os.getenv("N1_QUIT") then
  local qf = assert(io.open(out .. "/quit.txt", "w"))
  sclick("camp")
  sclick("go")
  sclick("quit")
  spress("yes")                         -- (no waits on the program's flags: it is gone)
  emu.wait(6)
  local txt, ok = {}, false
  for a = 0x0400, 0x05FF do
    local b = sp:read_u8(a)
    txt[#txt + 1] = string.format("%02x", b)
    if a > 0x0400 and (sp:read_u8(a - 1) & 0x3F) == 0x0F and (b & 0x3F) == 0x0B then ok = true end
  end
  qf:write(string.format("QUIT %s %s\n", ok and "ok" or "no", table.concat(txt, "", 1, 96)))
  qf:close()
  n = n + 1
  m.screens[":screen"]:snapshot(string.format("%s/%02d-QUIT.png", out, n))
  print("n1: Quit Game, Yes: " .. (ok and "Disk BASIC's OK on the screen" or "no OK on the screen"))
end
log:close()
if splitlog then splitlog:close() end
local sum, lo, hi = 0, 1e9, 0
for _, t in ipairs(times) do sum = sum + t; lo = math.min(lo, t); hi = math.max(hi, t) end
print(string.format("n1: %d redraws, from the key's draw start to the flip: mean %.1f ms, min %.1f, max %.1f",
  #times, 1000 * sum / #times, 1000 * lo, 1000 * hi))
if #lchange > 0 then
  local sl, ll, hl = 0, 1e9, 0
  for _, t in ipairs(lchange) do sl = sl + t; ll = math.min(ll, t); hl = math.max(hl, t) end
  print(string.format("n1: %d level changes, from the key to the new level's view (to 10 ms): mean %.2f s, min %.2f, max %.2f",
    #lchange, sl / #lchange, ll, hl))
end
for k = 0, 5 do
  if uit[k] then print(string.format("n1: party block %d: %d draws, mean %.1f ms", k, uit[k], 1000 * uisum[k] / uit[k])) end
end
if #msgs > 0 then
  local sm, hm = 0, 0
  for _, t in ipairs(msgs) do sm = sm + t; hm = math.max(hm, t) end
  print(string.format("n1: %d messages printed (both screens): mean %.1f ms, max %.1f", #msgs, 1000 * sm / #msgs, 1000 * hm))
  if os.getenv("N1_DEBUG") then
    local l = {}
    for _, t in ipairs(msgs) do l[#l + 1] = string.format("%.0f", 1000 * t) end
    print("n1: each message (ms): " .. table.concat(l, " "))
  end
end
if #cmp > 0 then
  local l = {}
  for _, t in ipairs(cmp) do l[#l + 1] = string.format("%.0f", 1000 * t) end
  print("n1: the camp's drawing, ms: " .. table.concat(l, " "))
end
if #camplong > 0 then
  print("n1: the camp's long waits (a rest, a message box), s: " .. table.concat(camplong, " "))
end
if #pnl > 0 then
  local l = {}
  for _, t in ipairs(pnl) do l[#l + 1] = string.format("%.0f", 1000 * t) end
  print("n1: the screen's right part drawn again (the inventory opened, stepped, closed), ms: " .. table.concat(l, " "))
end
if #pts > 0 then
  table.sort(pts)
  local big = {}
  for _, t in ipairs(pts) do if t > 0.002 then big[#big + 1] = t end end
  local sb = 0
  for _, t in ipairs(big) do sb = sb + t end
  print(string.format("n1: the pointer's frame work: %d frames, median %.2f ms; %d over 2 ms (a move or a press), mean %.1f ms, max %.1f",
    #pts, 1000 * pts[(#pts + 1) // 2], #big, #big > 0 and 1000 * sb / #big or 0, 1000 * pts[#pts]))
end
if #pfs > 0 then
  local sw, nw, sp2, np = 0, 0, 0, 0
  for _, e in ipairs(pfs) do
    if e[2] <= 304 and e[3] <= 184 then sw = sw + e[1]; nw = nw + 1 else sp2 = sp2 + e[1]; np = np + 1 end
  end
  print(string.format("n1: the pointer onto the screen drawn (draw): %d times whole, mean %.1f ms; %d at the edge, mean %.1f ms",
    nw, nw > 0 and 1000 * sw / nw or 0, np, np > 0 and 1000 * sp2 / np or 0))
end
tap1, tap2, tap5, tap6, tap7, tap8, tap9 = nil, nil, nil, nil, nil, nil, nil
m:exit()
