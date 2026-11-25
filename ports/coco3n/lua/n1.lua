-- n1.lua: step N1 in headless MAME (scripts/n1.sh check). Boots as a user would (Disk BASIC types
-- LOADM"BOOT":EXEC), waits for the program's "N1", then presses each key of N1_KEYS, waits for the
-- redraw it causes and saves a snapshot (NN-KEY.png in N1_OUT) with the party's cell and facing in
-- N1_OUT/shots.txt. Every redraw is timed by two write taps: the program counts a draw's start at
-- $F0 and its showing (after the flip at the vertical sync) at $F1 (src/kern/n1.asm).
local m = manager.machine
pcall(function() m.ioport.ports[":screen_config"].fields["Monitor Type"].user_value = 1 end)
local sp = m.devices[":maincpu"].spaces["program"]
local out = os.getenv("N1_OUT")
local keys = os.getenv("N1_KEYS") or
  "UP UP F2 UP UP UP F1 F1 UP UP DOWN LEFT RIGHT F2 F2 UP UP UP F1 UP UP UP UP F2 UP UP" ..
  string.rep(" N UP F2", 11) .. " N P P UP N N UP"
local fields = {UP = {3, 0x08}, DOWN = {3, 0x10}, LEFT = {3, 0x20}, RIGHT = {3, 0x40}, F1 = {6, 0x20}, F2 = {6, 0x40},
  N = {1, 0x40}, P = {2, 0x01}, SPACE = {3, 0x80}}
local function field(row, mask)
  for name, f in pairs(m.ioport.ports[":row" .. row].fields) do
    if f.mask == mask and name ~= "Keyboard" then return f end
  end
  error("no field " .. mask .. " in row " .. row)
end
local log = assert(io.open(out .. "/shots.txt", "w"))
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
        splitlog:write(string.format("%s frame %d line %s x %s\n", name, scr:frame_number(), tostring(v), tostring(h)))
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
local tap3 = sp:install_write_tap(0xFFB5, 0xFFB5, "n1top", splittap("irq top"))
local tap4 = sp:install_write_tap(0xFFBF, 0xFFBF, "n1bot", splittap("firq bottom"))
local function state()
  return (sp:read_u8(0xF2) << 8) | sp:read_u8(0xF3), sp:read_u8(0xF4), sp:read_u8(0x91)
end
emu.wait(4)
m.natkeyboard:post('LOADM"BOOT":EXEC\r')
local t0 = m.time:as_double()
while not (sp:read_u8(0xFE) == 0x4E and sp:read_u8(0xFF) == 0x31) do
  emu.wait(0.05)
  if m.time:as_double() - t0 > 90 then print("n1: the program did not start"); m.screens[":screen"]:snapshot(out .. "/fail.png"); m:exit(); return end
end
print(string.format("n1: the first view shown %.2f s after the LOADM", m.time:as_double() - t0))
times = {}                                    -- Disk BASIC writes $F0 and $F1 too: only the program's draws count
splitlog = assert(io.open(out .. "/n1-split.txt", "w"))
print(string.format("n1: the screen is %d by %d", scr.width, scr.height))
emu.wait(0.2)
local n = 0
local c, d, lv = state()
m.screens[":screen"]:snapshot(string.format("%s/%02d-start.png", out, n))
log:write(string.format("%02d-start.png %d %d %d\n", n, c, d, lv))
for k in string.gmatch(keys, "%S+") do
  n = n + 1
  local drawn = sp:read_u8(0xF1)
  local f = field(fields[k][1], fields[k][2])
  f:set_value(1)
  emu.wait(0.05)
  f:clear_value()
  local w0 = m.time:as_double()
  while sp:read_u8(0xF1) == drawn and m.time:as_double() - w0 < 5 do emu.wait(0.01) end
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
  log:write(string.format("%s %d %d %d\n", name, c, d, lv))
end
-- N1_POKES "cell:dir ...": the harness sets the party there (cell at $80, the facing at $82, one more
-- than wanted) and presses F1, which turns it left and draws: views the walk cannot reach
for c0, d0 in string.gmatch(os.getenv("N1_POKES") or "", "(%d+):(%d+)") do
  n = n + 1
  c0, d0 = tonumber(c0), tonumber(d0)
  sp:write_u8(0x80, c0 >> 8)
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
  log:write(string.format("%s %d %d %d\n", name, c, d, lv))
end
-- N1_DOORS "level:cell:dir:door cell:door side:k1,k2,...": N to the level, then for each wall type k the
-- harness writes k into the level's maze in memory (N1_MAZE, the level's L_MAZE: 4 bytes a cell), sets the
-- party at the cell and facing and redraws: a door's leaf in each state of its family (NN-DOOR.png, the
-- edit logged as door cell:side:k)
local maze = tonumber(os.getenv("N1_MAZE") or "0x2000")
local texts = {}
local function press(row, mask)
  local drawn = sp:read_u8(0xF1)
  local f = field(row, mask)
  f:set_value(1)
  emu.wait(0.05)
  f:clear_value()
  local w0 = m.time:as_double()
  while sp:read_u8(0xF1) == drawn and m.time:as_double() - w0 < 5 do emu.wait(0.01) end
  repeat                                -- a door's steps draw several times: until the draws stop
    drawn = sp:read_u8(0xF1)
    emu.wait(0.3)
  until sp:read_u8(0xF1) == drawn
end
for lvl, c0, d0, dc, ds, ks in string.gmatch(os.getenv("N1_DOORS") or "", "(%d+):(%d+):(%d+):(%d+):(%d+):([%d,]+)") do
  lvl, c0, d0, dc, ds = tonumber(lvl), tonumber(c0), tonumber(d0), tonumber(dc), tonumber(ds)
  local tries = 0
  while sp:read_u8(0x91) ~= lvl and tries < 12 do
    press(1, 0x40)
    tries = tries + 1
  end
  for k in string.gmatch(ks, "%d+") do
    n = n + 1
    sp:write_u8(maze + dc * 4 + ds, tonumber(k))
    sp:write_u8(0x80, c0 >> 8)
    sp:write_u8(0x81, c0 & 255)
    sp:write_u8(0x82, (d0 + 1) & 3)
    press(6, 0x20)
    c, d, lv = state()
    local name = string.format("%02d-DOOR.png", n)
    m.screens[":screen"]:snapshot(out .. "/" .. name)
    log:write(string.format("%s %d %d %d %d:%d:%s\n", name, c, d, lv, dc, ds, k))
  end
  for _ = 1, 2 do                       -- SPACE: the door opens, then closes, a view at each step
    n = n + 1
    press(3, 0x80)
    c, d, lv = state()
    local name = string.format("%02d-SPACE.png", n)
    m.screens[":screen"]:snapshot(out .. "/" .. name)
    log:write(string.format("%s %d %d %d\n", name, c, d, lv))
  end
end
-- N1_MONS "cell:dir:hex ...": on level 1 the harness writes the level's 30 monsters (N1_MONSAT, L_MONS: 300
-- bytes) and sets the party there (tools/hostshots.py's scenes): NN-MONS.png, the monsters logged as M=hex
local monsat = tonumber(os.getenv("N1_MONSAT") or "0")
for c0, d0, hx in string.gmatch(os.getenv("N1_MONS") or "", "(%d+):(%d+):(%x+)") do
  local tries = 0
  while sp:read_u8(0x91) ~= 1 and tries < 12 do
    press(1, 0x40)
    tries = tries + 1
  end
  c0, d0 = tonumber(c0), tonumber(d0)
  for i = 0, #hx / 2 - 1 do sp:write_u8(monsat + i, tonumber(hx:sub(2 * i + 1, 2 * i + 2), 16)) end
  sp:write_u8(0x80, c0 >> 8)
  sp:write_u8(0x81, c0 & 255)
  sp:write_u8(0x82, (d0 + 1) & 3)
  n = n + 1
  press(6, 0x20)
  c, d, lv = state()
  local name = string.format("%02d-MONS.png", n)
  m.screens[":screen"]:snapshot(out .. "/" .. name)
  log:write(string.format("%s %d %d %d M=%s\n", name, c, d, lv, hx))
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
  log:write(string.format("%s %d %d %d T=%s\n", name, c, d, lv, hx))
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
  log:write(string.format("%s %d %d %d P=%s\n", name, c, d, lv, hx))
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
tap1, tap2, tap5, tap6 = nil, nil, nil, nil
m:exit()
