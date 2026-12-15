package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local function play(id, slot, opts, x, y)
    local w = makeWorld({0})
    local director = w.load("modules.spire_vfx_director")
    opts.caster = w.B.Unit.create(0, id, 0, 0, 0)
    director.playHeroSkill(id, slot, x or 0, y or 300, opts)
    local function find(name)
        local match
        for _, fx in ipairs(w.B.Effect._timed) do
            if fx.path:find(name .. ".mdx", 1, true) then
                assert(not match, "duplicate wave: " .. name)
                match = fx
            end
        end
        return match
    end
    return w, find, director
end

local giant = "LotusVerdict"
do
    local w, find = play("H008", "q", {giantSword=true, actualRadius=372})
    local fx = assert(find("LotusBreaker"))
    assert(fx.opts.core and fx.scale.yawDeg == 90 and math.abs(fx.scale.scale * 320 - 372) < .001)
    assert(not find("SwordImmortalRain") and not find("VfxShockwaveRing") and not find("ThunderClapCaster"))
    local ordinary, normal = play("H008", "q", {actualRadius=341})
    assert(math.abs(normal("QingLotusSeal").scale.scale*320-341)<.001)
    ordinary.step(1)
    assert(not normal(giant) and not normal("SwordImmortalQiBolt"))
end

do
    local opts = {actualRadius=430}
    local w, find, director = play("H008", "r", opts)
    opts.caster.x = 400
    assert(find("LotusCourt").scale.scale == 1)
    w.step(2)
    assert(not find(giant), "no independent presentation timer can create the final hit")
    director.playLotusStrike({kind="field",phase=3,x=0,y=300,radius=430})
    local fx = assert(find(giant))
    assert(fx.scale.yawDeg == 0 and fx.scale.scale == 1 and fx.x==0 and fx.y==300)
    assert(not find("VfxSlashCross") and not find("LotusCoda") and not find("LotusSeal"))
end

do
    local w, find = play("H001", "q", {castYaw=-125, actualRadius=340})
    local fx = assert(find("SunRend"), "the cleave must land on the damage frame")
    assert(fx.x == 0 and fx.y == 300 and fx.opts.core)
    assert(fx.scale.yawDeg == -125 and fx.scale.scale == 1)
    w.step(.9)
    assert(not find("WarlordCleaveArc") and not find("Fault") and #w.B.Effect._timed == 1)
end
do
    local w, find = play("H001", "r", {castYaw=45, actualRadius=456}, 223, -91)
    local fx = assert(find("SkyRuin"))
    assert(fx.x == 223 and fx.y == -91 and fx.opts.core and fx.scale.scale == 1.2)
    w.step(1.5)
    assert(#w.B.Effect._timed == 1 and not find("WarlordQuakeRing") and not find("VfxSlashHeavyCleave"))
end
do
    local _, find = play("H001", "w", {fromX=10, fromY=20, actualRadius=360}, 310, 420)
    local arc = assert(find("LeapTrace")).scale
    assert(math.abs(arc.pathEnd[1]-310)<.01 and math.abs(arc.pathEnd[2]-420)<.01)
    assert(find("Earthfall").scale.scale == 1.2 and find("Rupture").scale == 1.2)
    assert(not find("Grasp"))
    local _, short = play("H001", "w", {fromX=0,fromY=0,pulled=true}, 0, 0)
    assert(not short("LeapTrace") and short("Grasp") and not short("Rupture"))
end
print("PASS  centred impact, directional cut, crossed slashes and combo isolation")
