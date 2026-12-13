-- Independent Lua 5.3 readback of the live court, including an out-of-map guard.
local function readMap(name)
    local file = assert(io.open("map/map/war3map." .. name, "rb"))
    local data = file:read("*a")
    file:close()
    return data
end

local wpm = readMap("wpm")
local magic, version, width, height, offset = string.unpack("<c4I4I4I4", wpm)
assert(magic == "MP3W" and version == 0 and width == 384 and height == 384)
assert(#wpm == offset - 1 + width * height)
local function walkable(x, y)
    local col = math.floor(x / 32 + width / 2)
    local row = math.floor(y / 32 + height / 2)
    if col < 0 or row < 0 or col >= width or row >= height then return false end
    return wpm:byte(offset + col + row * width) == 0x08
end

assert(walkable(0, 0) and walkable(0, -220))
for _, sign in ipairs({-1, 1}) do
    assert(walkable(sign * 2048, 0) and walkable(0, sign * 2048))
    assert(walkable(sign * 2300, 0) and walkable(0, sign * 2300))
    assert(not walkable(0, sign * 2700) and not walkable(sign * 2700, 0))
    assert(not walkable(sign * 960, 960), "statue must block movement")
    assert(not walkable(sign * width * 32, -sign * 32), "row wrap at map edge")
end
assert(#readMap("shd") == width * height)
print("[OK] Native court WPM bounds, spawns, fountains, blockers and SHD")
