package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local function start(pids, partner)
    local w = makeWorld(pids)
    local astras, flights, fx = {}, {}, {}
    local B = w.B
    local create, every, effect = B.Unit.create, B.Timer.every, B.Effect.create
    B.Unit.create = function(p,id,...)
        local u = create(p,id,...)
        if id == "nAst" then
            assert(p == 15)
            astras[#astras+1] = u
        end
        return u
    end
    B.Timer.every = function(dt,fn)
        local h = every(dt,fn)
        if #astras == 1 and dt == .05 and #flights == 0 then flights[1] = h end
        return h
    end
    B.Effect.create = function(path,...)
        local f = effect(path,...)
        if path:match("^astra") then fx[#fx+1] = f end
        return f
    end
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    assert(#astras == 0)
    for _,pid in ipairs(pids) do
        mode.configureLobby({pid=pid,aiEnabled=partner,heroId="H001",difficulty=1})
    end
    assert(mode.beginClimb() and #astras == 1)
    local dragon = astras[1]
    local ai = w.load("modules.spire_ai_partner").getUnit()
    local entities = w.load("core.entity")
    assert(not entities.hasTag(dragon,"hero") and dragon ~= ai)
    local function advance(n)
        for _ = 1,n do
            assert(not flights[1].cancelled)
            flights[1].fn()
            assert(math.abs(dragon.x) <= 2400 and math.abs(dragon.y) <= 2400)
        end
    end
    return w,mode,dragon,ai,entities.getHero(0),advance,fx,flights[1]
end

do
    local w,mode,d,ai,h,step,fx,t = start({0},true)
    local x = d.x
    ai.hp,ai.maxHp,h.hp,h.maxHp = 100,1000,400,1000
    step(40)
    assert(d.x~=x and d.anim=="walk")
    step(119)
    assert(ai.hp==100 and d.anim=="spell" and #fx==2)
    step(1)
    assert(ai.hp==240 and h.hp==400 and fx[3].path:find("StarDew",1,true))
    step(40)
    for _,e in ipairs(fx) do assert(not e.alive) end
    ai.hp,h.hp = 1000,1000
    step(320)
    local skills = w.load("modules.spire_skills")
    assert(skills.getState(h).shield==120 and skills.getState(h).shieldRemain==6)
    assert(fx[#fx].path:find("ScaleWard",1,true))
    skills.tick(6.1)
    assert(skills.getState(h).shield==0)
    ai.hp,h.hp = 200,990
    step(420)
    assert(d.anim=="spell channel")
    step(20)
    assert(h.hp==1000 and ai.hp==280 and skills.getState(ai).shield==80)
    assert(fx[#fx].path:find("Starfall",1,true))
    mode.finishMatch("defeat")
    assert(d.removed and t.cancelled)
    for _,e in ipairs(fx) do assert(not e.alive) end
end

do
    local w,mode,d,ai,h,step,fx,t = start({0,2},false)
    assert(ai==nil)
    local other = w.load("core.entity").getHero(2)
    h.hp,h.maxHp,other.hp,other.maxHp = 250,1000,300,1000
    step(155)
    h.hp=0
    step(5)
    assert(h.hp==0 and other.hp==440,"retarget away from dead party member")
    step(355)
    mode.finishMatch("defeat")
    assert(d.removed and t.cancelled)
    for _,e in ipairs(fx) do assert(not e.alive) end
    t.fn()
    assert(other.hp==440,"cancelled cast cannot land")
end

do
    local w,mode,d,ai,h,step = start({0},false)
    assert(ai==nil)
    w.B.Effect.create = function() return nil end
    local skills = w.load("modules.spire_skills")
    h.maxHp,h.hp=1000,500
    step(160)
    assert(h.hp==640,"effect throttling must not suppress gameplay")
    h.hp=1000
    skills.addShield(h,300,2)
    step(360)
    assert(skills.getState(h).shield==300 and skills.getState(h).shieldRemain==2)
    h.hp=0
    step(500)
    assert(h.hp==0,"no resurrection or defeat prevention")
    assert(mode.checkPartyDefeat())
    assert(d.removed)
end
print("PASS  Astra roaming, timed miracles, party priority, interrupted casts and cleanup")
