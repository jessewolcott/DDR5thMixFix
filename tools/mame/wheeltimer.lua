-- DDR 5thMIX Select Music timer test (MAME autoboot script).
-- Boot and menu handling adapted from DDRShine's tools/mame/lua/play.lua and navigate.lua
-- (H:\Github\DDRShine). Boots the installed game from flash (DIP 4 ON, TEST held for the
-- first DDRS_TEST_HOLD s), coins up, presses Start through the menus until Select Music opens,
-- then lets go of every input and watches the timer run out.
--
-- Env:
--   DDRS_TEST_HOLD   seconds to hold TEST at power on (8 for the first boot after install)
--   DDRS_COIN_AT     coin time (s, default 110); DDRS_START_EVERY (3)
--   DDRS_STOP        hard stop (s, default 300)
--   DDRS_AFTER       seconds to keep running after Select Music closes (default 6)
--   DDRS_SHOT_EVERY  seconds between snapshots while Select Music is open (default 5)
--   DDRS_PATCH       "ADDR=STOCK>NEW,..." (hex): RAM patch of program words. Each word is written
--                    as soon as ADDR holds STOCK, i.e. once the game program is in RAM (and again
--                    if it is reloaded). `python tools/wheeltimer.py lua --seconds 60` prints this
--                    string.
--   DDRS_MOVES       "SECONDS:KEY,..." presses after Select Music opens (see below)
-- Output lines start with "wt:"; snapshots go to -snapshot_directory. Run it through
-- tools/mametest.py (`run`), which sets these variables and makes the contact sheet.
-- The test ends at DDRS_STOP, or DDRS_AFTER seconds after Select Music closes.
local P = manager.machine.ioport.ports
P[":IN1"].fields["Start Up Device"].user_value = 0           -- Flash ROM
local test = P[":IN3"].fields["Service Mode"]
local coin = P[":IN1"].fields["Coin 1"]
local start = P[":IN2"].fields["1 Player Start"]
local mem = manager.machine.devices[":maincpu"].spaces["program"]

local hold_until = tonumber(os.getenv("DDRS_TEST_HOLD") or "0")
local coin_at = tonumber(os.getenv("DDRS_COIN_AT") or "110")
local start_every = tonumber(os.getenv("DDRS_START_EVERY") or "3")
local stopat = tonumber(os.getenv("DDRS_STOP") or "300")
local after = tonumber(os.getenv("DDRS_AFTER") or "6")
local shot_every = tonumber(os.getenv("DDRS_SHOT_EVERY") or "5")

local SELECTED = 0x800d8ca0       -- u16 highlighted song id, 0xffff outside Select Music
local COUNTER = 0x800d8c7c        -- u32 frames since the screen opened (the timer counts this)
local SESSION = 0x800ebb60        -- u32 game-session state (logged only)

local patches = {}
for a, s, n in (os.getenv("DDRS_PATCH") or ""):gmatch("(%x+)=(%x+)>(%x+)") do
  table.insert(patches, {tonumber(a, 16), tonumber(s, 16), tonumber(n, 16)})
end
local patched = 0

local held, coins, next_coin, coined, next_start = false, 2, coin_at, false, 0
local pulses = {}
local function press(f, t, d) f:set_value(1); table.insert(pulses, {f, t + d}) end
local opened, closed, nextshot, last_sec, last_c = nil, nil, 0, nil, 0
-- DDRS_MOVES: "SECONDS:KEY,..." presses after Select Music opens (R = P1 Button 2,
--   L = P1 Button 1, S = Start), each followed by a snapshot 0.5 s later. The letters are only
--   names: in the freeze run (Source/mame/freeze/log.txt) each R press moved the wheel (song
--   97 -> 93 -> 92) and the L press did not move it. The dance-pad arrows don't scroll 5thMIX's
--   wheel; lib/k573tools/mame/lua/boot.lua uses P1 Button 3 (forward) and Button 2 (back).
local keys = {R = P[":IN2"].fields["P1 Button 2"], L = P[":IN2"].fields["P1 Button 1"], S = start}
local moves = {}
for s, k in (os.getenv("DDRS_MOVES") or ""):gmatch("([%d%.]+):(%a)") do table.insert(moves, {tonumber(s), k}) end

emu.register_frame_done(function()
  local t = manager.machine.time:as_double()
  if hold_until > 0 and t < hold_until and not held then test:set_value(1); held = true end
  if held and t >= hold_until then test:set_value(0); held = false end
  for i = #pulses, 1, -1 do if t >= pulses[i][2] then pulses[i][1]:set_value(0); table.remove(pulses, i) end end

  -- program patch: apply whenever a site still holds its stock word (the program is (re)loaded at boot)
  for _, p in ipairs(patches) do
    if mem:read_u32(p[1]) == p[2] then
      mem:write_u32(p[1], p[3]); patched = patched + 1
      print(string.format("wt: patched %08x %08x -> %08x at %.1f s", p[1], p[2], p[3], t))
    end
  end

  if coins > 0 and t >= next_coin then press(coin, t, 0.4); coins = coins - 1; next_coin = t + 1
    if coins == 0 then coined = true; next_start = t + 2 end end
  local sel = mem:read_u16(SELECTED)
  if coined and not opened and t >= next_start then press(start, t, 0.3); next_start = t + start_every end
  if not opened and coined and sel ~= 0xffff and sel ~= 0 then
    opened = t; nextshot = t + 1.0
    print(string.format("wt: select music open at %.2f s (song %d)", t, sel))
  end
  if opened and not closed then
    local c = mem:read_u32(COUNTER)
    if c >= 0x80000000 then c = c - 0x100000000 end
    local sec = math.floor((t - opened))
    if sec ~= last_sec then
      last_sec = sec
      print(string.format("wt: t=%.1f open=%ds counter=%d session=%d song=%d", t, sec, c,
                          mem:read_u32(SESSION), sel))
    end
    if t >= nextshot then manager.machine.video:snapshot(); nextshot = t + shot_every end
    while #moves > 0 and t >= opened + moves[1][1] do
      press(keys[moves[1][2]], t, 0.15)
      print(string.format("wt: press %s at %.2f s (open %.1f s, counter %d)", moves[1][2], t, t - opened, c))
      nextshot = math.min(nextshot, t + 0.5); table.remove(moves, 1)
    end
    -- Select Music has closed when the highlighted-song word goes back to 0xffff, or when the
    -- frame counter drops by more than 30 (the next screen restarts it from 0)
    local reset = t > opened + 3 and last_c - c > 30
    last_c = c
    if reset or sel == 0xffff then
      closed = t
      print(string.format("wt: select music closed at %.2f s, open %.2f s (session %d)", t, t - opened,
                          mem:read_u32(SESSION)))
      manager.machine.video:snapshot()
    end
  end
  if closed and t >= closed + after then manager.machine.video:snapshot(); manager.machine:exit() end
  if t >= stopat then
    print(string.format("wt: stop at %.1f s; open=%s closed=%s patched=%d", t, tostring(opened), tostring(closed), patched))
    manager.machine.video:snapshot(); manager.machine:exit()
  end
end, "ddr5th_wheeltimer")
