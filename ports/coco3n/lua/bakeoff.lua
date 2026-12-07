-- bakeoff.lua: the compiler bake-off's timing run (step N5.0, docs/PLAN.md 4.5; tools/bakeoff.py run).
-- Once Disk BASIC is up, the image (BAKE_IMG: lines "ADDR HEX") is written into memory, the interrupts are
-- turned off (the PIAs' and the GIME's, and the CPU's masks), the stack set below $8000 and the CPU sent to the
-- entry (BAKE_ENTRY). bakeoff/driver.c writes the kernel's number to $0DF0 before a kernel and 80h + it after;
-- each pair's emulated time is turned into cycles by the CPU's clock. When $0DF1 reads A5h, the results (13
-- words at $0E00, then the two probes') are read. Prints "K kernel cycles" and "R kernel value" lines, then "DONE".
local m = manager.machine
local cpu = m.devices[":maincpu"]
local sp = cpu.spaces["program"]
local img = os.getenv("BAKE_IMG")
local entry = tonumber(os.getenv("BAKE_ENTRY"), 16)
local marks = {}
local tap = sp:install_write_tap(0x0DF0, 0x0DF0, "bakemark", function(o, d, mk)
  marks[#marks + 1] = {d, m.time:as_double()}
end)
emu.wait(3)
sp:write_u8(0xFF01, sp:read_u8(0xFF01) & 0xFE)
sp:write_u8(0xFF03, sp:read_u8(0xFF03) & 0xFE)
sp:write_u8(0xFF92, 0)
sp:write_u8(0xFF93, 0)
local n = 0
for line in io.lines(img) do
  local a, hx = line:match("^(%x+) (%x+)$")
  if a then
    a = tonumber(a, 16)
    for i = 0, #hx / 2 - 1 do sp:write_u8(a + i, tonumber(hx:sub(2 * i + 1, 2 * i + 2), 16)); n = n + 1 end
  end
end
-- sixteen NOPs below the entry: setting PC while the CPU is mid-instruction can start it a few bytes early
-- (seen at entry-4 under the debugger); whatever RAM held there then decoded as instructions that swallowed
-- the entry's own bytes. The NOPs slide any early start onto the entry.
for a = entry - 16, entry - 1 do sp:write_u8(a, 0x12) end
sp:write_u8(0x0DF1, 0)
marks = {}
cpu.state["CC"].value = cpu.state["CC"].value | 0x50
cpu.state["S"].value = 0x7F00
cpu.state["PC"].value = entry
local tracef = os.getenv("BAKE_TRACEFILE")  -- MAME's instruction trace of the run (needs -debug), for a crash
if tracef and tracef ~= "" then m.debugger:command("trace " .. tracef .. ",maincpu,noloop") end
local clock = cpu.clock or 894886
print(string.format("bakeoff: %d bytes loaded, entry %04X, clock %d Hz", n, entry, clock))
local t0 = m.time:as_double()
while sp:read_u8(0x0DF1) ~= 0xA5 and m.time:as_double() - t0 < 120 do emu.wait(0.05) end
if sp:read_u8(0x0DF1) ~= 0xA5 then
  print(string.format("bakeoff: no end after 120 s, PC %04X", cpu.state["PC"].value))
end
local start = {}
for _, e in ipairs(marks) do
  local k, t = e[1], e[2]
  if k < 0x80 then start[k] = t
  elseif start[k - 0x80] then print(string.format("K %d %.0f", k - 0x80, (t - start[k - 0x80]) * clock)) end
end
for k = 0, 14 do
  print(string.format("R %d %04x", k, (sp:read_u8(0x0E00 + 2 * k) << 8) | sp:read_u8(0x0E01 + 2 * k)))
end
local dump = os.getenv("BAKE_DUMP")         -- "ADDR:LEN" (hex, decimal): memory printed as "D hex", for a trace
if dump and dump ~= "" then
  local a, n = dump:match("^(%x+):(%d+)$")
  a, n = tonumber(a, 16), tonumber(n)
  local b = {}
  for i = 0, n - 1 do b[#b + 1] = string.format("%02x", sp:read_u8(a + i)) end
  print("D " .. table.concat(b))
end
if tracef and tracef ~= "" then m.debugger:command("trace off,maincpu") end
print("DONE")
m:exit()
