package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local w = makeWorld({0})
local watched = {}
w.B.onUnitDamaged = function(u, fn)
    watched[u] = fn
    return function() watched[u] = nil end
end
w.load("modules.main").start()
local mode = w.load("modes.astral_spire")
local skills = w.load("modules.spire_skills")
local entity = w.load("core.entity")
local bus = w.load("core.event_bus")
local U = w.B.Unit
mode.configureLobby({heroId="H007", aiEnabled=false})
assert(mode.beginClimb())
local state, hero = mode.getState(), entity.getHero(0)
local st = skills.getState(hero)
local x,y = U.getXY(hero)
local function place(u, forward, side)
    U.setXY(u, x-side, y+forward)
    U.setMaxHp(u, 100000, true)
    return u
end
local function enemy(forward, side)
    local u = place(U.create(12,"nfoo",x,y,0),forward,side)
    entity.register(u,{tags={enemy=true}})
    return u
end
for _,u in ipairs(state.roomEnemies) do place(u,-500,200) end
local target = place(state.roomEnemies[1],400,0)
local far, near = enemy(1000,68), enemy(160,-68)
local missed = {enemy(-1,0), enemy(500,69), enemy(1001,0)}
local function loadArrows(level,n)
    st.skills.e, st.cooldowns.e, st.mana = level,0,200
    assert(skills.cast(hero,"e",{tx=x,ty=y+400,enemies={target,near}}))
    assert(st.windArrows==n and entity.getHeroSpec(0,"ranger").stacks==n)
end
loadArrows(1,4)
local hits = {}
bus.on("ON_DAMAGE_PRE",function(e)
    if e.isSecondary and e.damageType=="physical" then hits[#hits+1]=e.target end
end,999)
local hit = assert(watched[target])
hit(0,hero,target)
skills.onBasicHit(hero)
assert(st.windArrows==4)
w.B.Random = {int=function(_,hi) return hi end}
for i=1,4 do
    hit(100,hero,target)
    assert(st.windArrows==4-i and #hits==2*i)
    assert(hits[2*i-1]==near and hits[2*i]==far)
end
for _,u in ipairs(missed) do assert(u.hp==u.maxHp) end
hit(100,hero,target)
assert(#hits==8 and state.resonance[0].attacks==2)
loadArrows(3,5)
hit(100,hero,target)
loadArrows(5,6)
skills.tick(5)
assert(st.windArrows==6)
skills.clearActiveChannels()
assert(st.windArrows==0)
loadArrows(3,5)
skills.onRoomCleared(hero)
assert(st.windArrows==0)
loadArrows(1,4)
skills.onUnitDeath(hero)
assert(st.windArrows==0 and entity.getHeroSpec(0,"ranger").stacks==0)
assert(#w.errors==0,w.errors[1])
print("spire_ranger_spec OK")
