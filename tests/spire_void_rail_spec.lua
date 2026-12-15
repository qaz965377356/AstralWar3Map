-- 穿云裂箭保留即时走廊，选点爆发不跟随射程末端，也不叠加长蓄力样片。
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")

local function shoot(reach, combo)
    local w = makeWorld({0})
    local director = w.load("modules.spire_vfx_director")
    local caster = w.B.Unit.create(0, "H007", 10, 20, 0)
    director.playHeroSkill("H007", "q", 10, 320, {
        caster = caster, castYaw = 90, actualReach = reach, actualHalfW = 88,
        actualRadius = 260, combo = combo,
    })
    local function find(name)
        local found
        for _, fx in ipairs(w.B.Effect._timed) do
            assert(not fx.path:find("VoidRailPierce", 1, true))
            if fx.path:find(name .. ".mdx", 1, true) then
                assert(not found, "duplicate effect " .. name)
                found = fx
            end
        end
        return found
    end
    return w, find
end

local w, find = shoot(920)
local fx = assert(find("RangerWindLance"))
assert(fx.x == 10 and fx.y == 20 and fx.dur == .82 and fx.scale.yawDeg == 90)
assert(math.abs(fx.scale.scaleX*273 - 920) < .001 and math.abs(fx.scale.scaleY*127 - 88) < .001)
assert(not find("GaleSeal"))
w.step(.13)
local seal = assert(find("GaleSeal"))
assert(seal.x == 10 and seal.y == 320)
local combo, inCombo = shoot(750, {x=10, y=320, count=2, name="连携"})
combo.step(.2)
assert(inCombo("RangerWindLance") and not inCombo("GaleSeal"))
local _, empty = shoot(0)
assert(not empty("RangerWindLance"))
print("spire_void_rail_spec OK")
