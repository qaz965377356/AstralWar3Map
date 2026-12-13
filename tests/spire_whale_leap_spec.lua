package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
-- 同时跑真实 xg 封装，核对原生寻路布尔含义、显隐恢复和正在进行的指令。
do
    local hidden, order, reset = true, 123, 0
    local j = {
        PATHING_TYPE_WALKABILITY = 1,
        IsTerrainPathable = function(x, _, kind) assert(kind==1) return x>0 end,
        IsUnitHidden = function() return hidden end,
        ShowUnit = function(_,visible) hidden=not visible end,
        GetUnitCurrentOrder = function() return order end,
        ResetUnitAnimation = function() reset=reset+1 end,
    }
    local deps = {["jass.common"]=j,["jass.japi"]={},["xg.util"]={}}
    local env = setmetatable({require=function(name) return assert(deps[name]) end},{__index=_G})
    local unit = assert(loadfile("scripts/xg/unit.lua","t",env))()
    assert(unit.canStandAt(-1,0) and not unit.canStandAt(1,0))
    unit.finishBlink(1)
    assert(not hidden and reset==0)
    order=0
    unit.finishBlink(1)
    assert(reset==1)
end
local w = dofile("tests/spire_world_fixture.lua")({0})
local U = w.B.Unit
local native
w.B.Event.onSpellEffect = function(_,fn) native = fn end
w.load("modules.main").start()
local mode = w.load("modes.astral_spire")
mode.configureLobby({pid=0,heroId="H010",aiEnabled=false,difficulty=1})
assert(mode.beginClimb())
local skills = w.load("modules.spire_skills")
local hero = w.load("core.entity").getHero(0)
local st = skills.getState(hero)
st.skills.e = 5
local calls, restored = 0,0
U.canStandAt = function(x,y) return x < 500 end
U.isHidden = function(u) return u.hidden end
U.finishBlink = function(u) restored=restored+1; u.hidden=false end
local move = U.setXYKeepOrder
U.setXYKeepOrder = function(u,x,y)
    if u ~= hero then return move(u,x,y) end -- 白龙巡游不计入英雄瞬步
    assert(x == x and y == y and math.abs(x) <= 2450 and math.abs(y) <= 2450)
    calls = calls+1
    u.x,u.y,u.hidden = x,y,true
end
local function leap(x,y)
    st.cooldowns.e = 0
    native(hero,"A062",x,y,nil)
    assert(st.cooldowns.e>0 and st.shield>0 and U.isAlive(hero))
end
hero.x,hero.y = 0,0
leap(1000,0)
assert(hero.x > 400 and hero.x+32 < 500 and calls == 1)
native(hero,"A062",0,0,nil)
assert(calls==1)
w.step(.25)
assert(restored==1 and not hero.hidden)
leap(0,0)
assert(math.abs(hero.x)<.01 and hero.y==0)
w.step(.25)
leap(0,0)
assert(calls==2 and not hero.hidden)
U.canStandAt=function() return false end
leap(0,600)
assert(calls==2 and hero.y==0)
U.canStandAt=function() return true end
hero.y=2400
leap(0,3000)
assert(hero.y==2450)
w.step(.25)
assert(restored==3)
hero.x,hero.y=0,0
local hp=hero.hp
st.cooldowns.e=0
assert(skills.cast(hero,"e",{tx=0,ty=300,fromNative=true,enemies={hero}}))
assert(hero.hp==hp and hero.y==300)
hero.hp=0
w.step(.25)
assert(restored==3 and hero.hp==0)
assert(#w.errors==0)
print("PASS  whale leap native targeting, shield, terrain, cooldown, self exclusion and death guard")
