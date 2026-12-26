-- Watches a test cartridge in MAME for check.py: takes pictures, counts the sprites on each line, and prints what the
-- program leaves in RAM (TestOut in neogeo/src/main.c) when it says it has finished. check.py puts these four in front:
--   NAME (what to call the pictures), LIMIT (blanks to wait at most), STACK0 and STACK1 (where the stack is)
local ram = manager.machine.devices[":maincpu"].spaces["program"]
local gen = manager.machine.devices[":spritegen"]
local screen
for _, s in pairs(manager.machine.screens) do screen = s end
local vram = emu.item(gen.items["0/m_videoram"])
local n, most = 0, 0
local function who(l)                        -- which sprites those are (WHO=1)
    local y, h, r, g = 0, 0, {}, -1
    for s = 1, 380 do
        local b = vram:read(0x8200 + s)
        if b & 0x40 == 0 then y = (496 - (b >> 7)) & 511; h = (b & 63) * 16; g = s end
        if h > 0 and (l - y) & 511 < h then r[g] = (r[g] or 0) + 1 end
    end
    local t, name = {}, { "back 0", "back 1", "back 2", "level", "objects" }
    for s = 1, 380 do if r[s] then local k = s < 89 and (s - 1) // 22 + 1 or 5; t[k] = (t[k] or 0) + r[s] end end
    local o = {}
    for k = 1, 5 do o[k] = name[k] .. " " .. (t[k] or 0) end
    print("WHO", n, l, table.concat(o, ", "))
end
sub = emu.add_machine_frame_notifier(function()
    n = n + 1
    if ram:read_u32(0x10E400) ~= 0xF1BE7E57 then return end
    if n % (tonumber(os.getenv("EVERY")) or 300) == 0 then screen:snapshot(NAME .. "/" .. string.format("%05d.png", n)) end
    if n % 5 == 0 then                      -- sprites on each line, as the machine counts them
        local d, y, h = {}, 0, 0            -- d: how many more a line has than the one above it
        for s = 1, 380 do
            local b = vram:read(0x8200 + s)
            if b & 0x40 == 0 then y = (496 - (b >> 7)) & 511; h = (b & 63) * 16 end
            if h > 0 then
                local e = y + h
                d[y] = (d[y] or 0) + 1
                if e > 512 then d[0] = (d[0] or 0) + 1; e = e - 512 end
                d[e] = (d[e] or 0) - 1
            end
        end
        local c = 0
        for l = 0, 239 do
            c = c + (d[l] or 0)
            if l >= 16 then
                if c > most then most = c end
                if c > 96 and os.getenv("WHO") and n % 40 == 0 then who(l) end
            end
        end
    end
    if ram:read_u32(0x10E404) == 0 and n < LIMIT then return end
    local r = {}
    for i = 1, 19 do r[i] = ram:read_u32(0x10E404 + i * 4 - 4) end
    local low = STACK0
    while low < STACK1 and ram:read_u16(low) == 0 do low = low + 2 end
    screen:snapshot(NAME .. ".png")
    print("RESULT " .. table.concat(r, " ") .. " " .. most .. " " .. (STACK1 - low))
    manager.machine:exit()
    sub:unsubscribe()
end)
