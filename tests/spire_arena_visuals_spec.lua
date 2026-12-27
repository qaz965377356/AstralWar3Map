-- Verify independent lifetimes, a sloped tether and interrupted rescue.
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local function start(index)
    local w=makeWorld({0,1})
    w.load("modules.main").start()
    local mode=w.load("modes.astral_spire")
    mode.configureLobby({pid=0,heroId="H001",aiEnabled=false,difficulty=1})
    mode.configureLobby({pid=1,heroId="H004"})
    assert(mode.beginClimb())
    local E=w.load("core.entity")
    local a,b=E.getHero(0),E.getHero(1)
    a.x,a.y,b.x,b.y=-50,15,55,15
    local boss=mode.spawnScheduledBoss(index)
    boss.x,boss.y=0,359
    local ai=w.load("modules.spire_boss_ai")
    local c=ai.getActiveState()
    c.shockTimer,c.specialTimer,c.meteorTimer=-100,-100,-100
    local fx=w.B.Effect
    fx.getTerrainZ=function(x,y)return .08*x+.04*y end
    fx.move=function(v,x,y,z)assert(v.alive);v.x,v.y,v.z=x,y,z end
    fx.setTransform=function(v,yaw,pitch,sx,sy,sz)
        assert(v.alive);v.turn,v.pitch,v.width=yaw,pitch,sx
    end
    return w,ai,c,a,b,boss,fx
end
for _,action in ipairs({"break","cancel","lost","silent"}) do
    local w,ai,c,a,b,boss,fx=start(3)
    local base=fx._active
    if action=="silent" then fx.create=function()return nil end end
    assert(ai.triggerAbyssChain(a,b))
    local old=c.chain
    assert(ai.triggerAbyssChain(a,b))
    if old.link then assert(not old.link.alive and not old.fx1.alive and not old.fx2.alive) end
    local line=c.chain.link
    a.x,a.y=-211,-9
    w.step(.05)
    if line then
        local h=fx.getTerrainZ
        local dz=h(a.x,a.y)-h(b.x,b.y)
        assert(math.abs(line.z-h(a.x,a.y)-56)<1e-6 and line.x==a.x)
        assert(math.abs(500*line.width*math.sin(math.rad(line.pitch))-dz)<.01)
        assert(fx._active==base+3)
    end
    local hp=boss.hp
    if action=="cancel" then ai.clear()
    elseif action=="lost" then b.hp=0
    else a.x=-421;b.x=203 end
    w.step(.55)
    assert(not line or not line.alive)
    assert((boss.hp<hp)==(action=="break" or action=="silent"))
    assert(fx._active==base and #w.errors==0,w.errors[1])
end
do
    local w,ai,c,a,b,boss,fx=start(2)
    assert(ai.triggerIcePrison(a))
    assert(not ai.triggerIcePrison(a))
    local prison=c.prisons[1].unit
    assert(prison.id=="nFSe")
    w.step(5.2)
    assert(not a.paused and prison.removed and #c.prisons==0 and not ai.onUnitDeath(prison))
    assert(#w.errors==0,w.errors[1])
end
do
    local w,ai,c,a,b,boss,fx=start(3)
    local count,hp=fx._active,a.hp
    assert(ai.triggerDoomMeteor() and fx._active==count+2)
    ai.clear()
    w.step(3)
    assert(fx._active==count and hp==a.hp and #w.errors==0,w.errors[1])
end
print("PASS  arena: height, tether replacement, release, missing effect, ice expiry and meteor cancellation")
