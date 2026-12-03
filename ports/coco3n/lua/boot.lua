-- boot.lua: the start as the player sees it (scripts/n1.sh boot). Disk BASIC types LOADM"BOOT":EXEC, then a
-- snapshot every BOOT_STEP seconds (B<tenths>.png in BOOT_OUT) until the intro starts ("IN" at $FE) or BOOT_LIMIT.
-- BOOT_AFTER=s: the snapshots go on that long after the intro starts (its loads end the loading screen's bar).
local m = manager.machine
pcall(function() m.ioport.ports[":screen_config"].fields["Monitor Type"].user_value = 1 end)
local sp = m.devices[":maincpu"].spaces["program"]
if os.getenv("N1_SDC") then dofile("/work/lua/sdc.lua") end   -- (release 1.0) the CoCo SDC's model
local out = os.getenv("BOOT_OUT")
local step = tonumber(os.getenv("BOOT_STEP") or "0.5")
local limit = tonumber(os.getenv("BOOT_LIMIT") or "30")
local log = assert(io.open(out .. "/boot.txt", "w"))
emu.wait(4)
m.screens[":screen"]:snapshot(out .. "/B-basic.png")
m.natkeyboard:post(os.getenv("N1_AUTO") and 'RUN"AUTOEXEC"\r' or 'LOADM"BOOT":EXEC\r')
local t0 = m.time:as_double()
local n, ti = 0, nil
while m.time:as_double() - t0 < limit do
  emu.wait(step)
  n = n + 1
  local t = m.time:as_double() - t0
  m.screens[":screen"]:snapshot(string.format("%s/B%05d.png", out, math.floor(t * 100 + 0.5)))
  local mg = (sp:read_u8(0xFE) << 8) | sp:read_u8(0xFF)
  log:write(string.format("%.2f %04X FF90=%02X\n", t, mg, sp:read_u8(0xFF90)))
  if mg == 0x494E and not ti then
    ti = t
    log:write(string.format("intro %.2f\n", t))
  end
  if ti and t - ti >= tonumber(os.getenv("BOOT_AFTER") or "0") then break end
end
log:close()
m:exit()
