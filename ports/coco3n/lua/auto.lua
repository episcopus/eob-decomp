-- auto.lua (release 1.0; scripts/n1.sh auto): the CoCo SDC's file as it is given out, on lua/sdc.lua's model. Disk BASIC
-- runs AUTOEXEC.BAS, as the SDC's does at the start (RUN"AUTOEXEC" typed: the emulator's Disk BASIC runs none by
-- itself); the intro skipped, the title, EXIT TO DOS: BASIC's OK; AUTOEXEC.BAS again, as that cold start would run it:
-- it stops at once, the game not started; a third time: the game. auto.txt: each step, then "AUTO ok" or "AUTO no"
local m = manager.machine
pcall(function() m.ioport.ports[":screen_config"].fields["Monitor Type"].user_value = 1 end)
local sp = m.devices[":maincpu"].spaces["program"]
dofile("/work/lua/sdc.lua")
local out = os.getenv("N1_OUT")
local log = assert(io.open(out .. "/auto.txt", "w"))
local function say(s) log:write(string.format("%7.2f %s\n", m.time:as_double(), s)); log:flush() end
local function magic() return (sp:read_u8(0xFE) << 8) | sp:read_u8(0xFF) end
local function shot(n) m.screens[":screen"]:snapshot(out .. "/" .. n .. ".png") end
local function wait(want, secs)
  local w0 = m.time:as_double()
  while magic() ~= want and m.time:as_double() - w0 < secs do
    if magic() == 0x494E and want ~= 0x494E then sp:write_u8(0xFE, 0x53); sp:write_u8(0xFF, 0x4B) end
    emu.wait(0.05)
  end
  return magic() == want
end
local function key(row, mask)                     -- (as lua/n1.lua's tpress: the title counts its keys at $FA)
  sp:write_u8(0xFE, 0); sp:write_u8(0xFF, 0)
  local w0 = m.time:as_double()
  while magic() ~= 0x5431 and m.time:as_double() - w0 < 10 do emu.wait(0.02) end
  local n0 = sp:read_u8(0xFA)
  for name, f in pairs(m.ioport.ports[":row" .. row].fields) do
    if f.mask == mask and name ~= "Keyboard" then
      f:set_value(1)
      w0 = m.time:as_double()
      while sp:read_u8(0xFA) == n0 and m.time:as_double() - w0 < 2 do emu.wait(0.02) end
      f:clear_value()
      emu.wait(0.3)
      return
    end
  end
end
-- BASIC's OK at the start of a row, the cursor's row after it (the 32-column screen at $0400)
local function oks()
  local n = 0
  for r = 0, 15 do
    local a = 0x0400 + 32 * r
    if (sp:read_u8(a) & 0x3F) == 0x0F and (sp:read_u8(a + 1) & 0x3F) == 0x0B then n = n + 1 end
  end
  return n
end
local stx = m.ioport.ports[":joystick_rx"].fields["AD Stick X"]
local sty = m.ioport.ports[":joystick_ry"].fields["AD Stick Y"]
local function stick(jx, jy) stx:set_value(16 * jx + 8); sty:set_value(16 * jy + 8) end
stick(63, 63)                                    -- (the pointer out of the menu's way)
local ok = true
local function step(name, good) say(name .. ": " .. (good and "yes" or "NO")); ok = ok and good end
emu.wait(4)
m.natkeyboard:post('RUN"AUTOEXEC"\r')
step("AUTOEXEC.BAS starts the game: the intro", wait(0x494E, 60))
shot("1-intro")
step("the title", wait(0x5431, 60))
shot("2-title")
key(3, 0x10); key(3, 0x10)
key(6, 0x01)                                     -- EXIT TO DOS
local w0 = m.time:as_double()
while oks() == 0 and m.time:as_double() - w0 < 20 do emu.wait(0.5) end
step("EXIT TO DOS: BASIC's OK", oks() > 0)
say(string.format("$0E10: %02X %02X", sp:read_u8(0x0E10), sp:read_u8(0x0E11)))
shot("3-basic")
emu.wait(1)
local n = oks()
m.natkeyboard:post('RUN"AUTOEXEC"\r')
emu.wait(12)
step("AUTOEXEC.BAS after it stops at OK", oks() > n and magic() ~= 0x494E and magic() ~= 0x5431
  and sp:read_u8(0x0E10) == 0)
shot("4-stopped")
m.natkeyboard:post('RUN"AUTOEXEC"\r')
step("and once more starts the game", wait(0x494E, 60))
shot("5-again")
log:write(ok and "AUTO ok\n" or "AUTO no\n")
log:close()
m:exit()
