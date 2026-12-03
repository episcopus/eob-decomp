-- sdc.lua: a model of the CoCo SDC's command mode for headless MAME, which has no SDC (release 1.0; lua/n1.lua and
-- lua/boot.lua load it when N1_SDC is set). It stands for what the poolrad port's model does (its lua/watch.lua MB_SDC,
-- written from the SDC User Guide's registers): the game's driver (src/kern/sdc.asm) against a model, not against a card.
-- N1_SDC=file: the image mounted as drive 0 (tools/sdcimg.py), read and written; a write is in the file at once, so
-- the run's saved games are there after it. $FF40 = $43 turns command mode on, 0 off; $FF49 the sector's bits 23..16,
-- $FF4A:$FF4B bits 15..0; a command at $FF48 ($80 reads, $A0 writes, drive 0) makes the status's bit 0 (busy) rise,
-- then bit 1 (ready) with it after N1_SDCLAT polls (2); 256 bytes at $FF4A/$FF4B, then not busy. Drive 1 fails (bit 7).
-- The floppy controller under these addresses is told "force interrupt" ($D0) so that it ignores the commands.
local sp = manager.machine.devices[":maincpu"].spaces["program"]
local f = assert(io.open(os.getenv("N1_SDC"), "r+b"))
local lat = tonumber(os.getenv("N1_SDCLAT") or "2")
local on, p1, p2, p3, wait, status = false, 0, 0, 0, 0, 0
local rbuf, wbuf, pos, lsn = nil, nil, 0, 0
local reads, writes, bad = 0, 0, 0
local function done() rbuf, wbuf, pos, status, wait = nil, nil, 0, 0, 0 end
sdc_taps = {
  sp:install_write_tap(0xFF40, 0xFF40, "sdc40", function(o, d, mk)
    if d == 0x43 then on = true
    elseif on then
      on = false
      if rbuf or wbuf then bad = bad + 1; done() end     -- command mode left in the middle of a transfer
      return 0
    end
    if on then return 0 end                              -- (the floppy controller's latch under it: nothing selected)
    return d
  end),
  sp:install_write_tap(0xFF48, 0xFF4B, "sdc48", function(o, d, mk)
    if not on then return d end
    if o == 0xFF48 then
      if status & 1 ~= 0 then bad = bad + 1 end          -- a command while busy
      lsn = (p1 << 16) | (p2 << 8) | p3
      if d == 0x80 then
        f:seek("set", lsn * 256)
        local s = f:read(256)
        if not s or #s < 256 then status = 0x80
        else rbuf, pos, status, wait = s, 0, 0x01, lat; reads = reads + 1 end
      elseif d == 0xA0 then
        wbuf, status, wait = {}, 0x01, lat
      else status = 0x80 end
      return 0xD0
    elseif wbuf and status & 2 ~= 0 then
      wbuf[#wbuf + 1] = string.char(d)
      if #wbuf == 256 then
        f:seek("set", lsn * 256)
        f:write(table.concat(wbuf)); f:flush()
        writes = writes + 1
        done()
        status, wait = 0x01, lat                         -- busy a little after the last byte
      end
    elseif rbuf then bad = bad + 1                       -- a parameter written in the middle of a read
    elseif o == 0xFF49 then p1 = d
    elseif o == 0xFF4A then p2 = d
    else p3 = d end
    return 0
  end),
  sp:install_read_tap(0xFF48, 0xFF4B, "sdcrd", function(o, d, mk)
    if not on then return d end
    if o == 0xFF48 then
      local s = status
      if wait > 0 then
        wait = wait - 1
        if wait == 0 and status & 1 ~= 0 then
          if rbuf or wbuf then status = 0x03 else status = 0 end
        end
      end
      return s
    elseif o == 0xFF49 then return p1 end
    if rbuf and status & 2 ~= 0 then
      local b = rbuf:byte(pos + 1)
      pos = pos + 1
      if pos == 256 then done(); status, wait = 0x01, lat end
      return b
    end
    bad = bad + 1                                        -- a data register read with no data there
    return 0
  end)}
sdc_stop = emu.add_machine_stop_notifier(function()
  print(string.format("sdc: %d sectors read, %d written, %d faults of protocol", reads, writes, bad))
  f:close()
end)
