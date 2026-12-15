package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local hero = require("config.spire_balance_cfg").heroes.H010

local function resource(path)
    local file = assert(io.open("map/resource/" .. path:gsub("\\", "/"), "rb"))
    local data = file:read("a")
    file:close()
    return data
end

local function model(name)
    local data = resource("dafeiyu/models/" .. name .. ".mdx")
    assert(data:sub(1, 8) == "MDLXVERS" and string.unpack("<I4", data, 13) == 800, name)
    return data
end

for _, suffix in ipairs({"", "_Portrait"}) do
    local unit = model("DeepSeekWhale" .. suffix)
    for _, key in ipairs({"Face", "Hair", "Outfit"}) do
        assert(unit:find("Dafeiyu" .. key .. ".blp", 1, true))
    end
    assert(not unit:find("CourtEnamel.blp", 1, true), "roster pass restored generic head spikes")
    if suffix == "" then
        assert(unit:find("TailTip", 1, true) and unit:find("Spell Channel", 1, true))
    else
        assert(unit:find("CAMS", 1, true))
    end
end

local function checkIcon(path)
    for _, rel in ipairs({path, [[ReplaceableTextures\CommandButtonsDisabled\DIS]] .. path:match("[^\\]+$")}) do
        local data = resource(rel)
        local width, height = string.unpack("<I4I4", data, 13)
        assert(data:sub(1, 4) == "BLP1" and width == 64 and height == 64, rel)
    end
end
checkIcon(hero.icon)
for _, key in ipairs({"q","w","e","r"}) do checkIcon(hero.skills[key].icon) end
model("WhaleBubbleBolt")

-- Exercise the actual director. Each slot must emit only its own water effects.
local function cast(key, opts)
    local w = makeWorld({0})
    local director = w.load("modules.spire_vfx_director")
    opts.caster = {x = 0, y = 0}
    director.playHeroSkill("H010", key, 480, 0, opts)
    return w, function(name)
        local found = {}
        for _, fx in ipairs(w.B.Effect._timed) do
            if fx.path == [[dafeiyu\models\Whale]] .. name .. ".mdx" then
                model("Whale" .. name)
                found[#found+1] = fx
            end
        end
        return found
    end
end

local _, q = cast("q", {actualReach=720})
assert(#q("HydroJet") == 1 and #q("TideSplash") == 1 and #q("SpiritUlt") == 0)
assert(math.abs(q("HydroJet")[1].scale.scaleX * 620 - 720) < .001)
for _, radius in ipairs({330, 528}) do
    local w, count = cast("w", radius == 330 and {} or {actualRadius = radius})
    local fx = assert(count("Maelstrom")[1], "W must start at the pull")
    assert(fx.x == 480 and fx.y == 0 and fx.opts.core)
    assert(math.abs(fx.scale * 190 - radius) < .001 and fx.dur >= 1.32)
    w.step(.43)
    assert(#count("Maelstrom") == 1 and #count("SpiritUlt") == 0)
    assert(#count("VortexRing") == 0 and #count("GeyserPlume") == 0)
    for _, other in ipairs(w.B.Effect._timed) do
        assert(other.path ~= [[common\models\TideSeal.mdx]], "old seal obscures the breaking wave")
    end
end
local _, e = cast("e", {fromX=480, fromY=0})
assert(#e("TideSplash") == 1 and #e("HydroJet") == 0)
local _, jump = cast("e", {fromX=0, fromY=0})
assert(#jump("TideSplash") == 2 and #jump("HydroJet") == 1)
local _, r = cast("r", {})
assert(#r("SpiritUlt") == 1 and #r("VortexRing") == 1 and #r("HydroJet") == 0)
assert(#r("Maelstrom") == 0 and #q("Maelstrom") == 0 and #e("Maelstrom") == 0)
print("PASS  dafeiyu_assets_spec: portrait, icons, water effects and timing")
