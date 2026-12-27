package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local function arena(n,silent)
    local pids={}
    for pid=0,n-1 do pids[pid+1]=pid end
    local w=makeWorld(pids)
    local g=w.load("modules.spire_graze")
    local s=w.load("modules.spire_skills")
    local E=w.load("core.entity")
    local B=w.load("core.buff_manager")
    local U,F=w.B.Unit,w.B.Effect
    local bus=w.load("core.event_bus")
    B.init()
    B.setVfxProvider(function()return w.load("config.spire_balance_cfg").statusEffects end)
    F.attach=function(path,u,point)
        assert(point=="overhead" or point=="origin" or point=="chest")
        return F.create(path,u.x,u.y)
    end
    if silent then
        F.create=function() return nil end
        F.timed=function() return nil end
        F.floatText=function() return nil end
        w.B.PlaySoundAt=nil
    end
    local function actor(pid,ai)
        local u=U.create(pid,"H005",0,0,0)
        E.register(u,{kind="hero",pid=pid,tags={hero=true,ally=true}})
        E.bindHero(pid,u)
        local st=s.registerUnit(u,{pid=pid,heroId="H005",isAI=ai or false})
        st.mana,st.maxMana=1000,1000
        U.setMaxHp(u,25000,true)
        return u
    end
    local function enemy(x,y)
        local u=U.create(12,"nfoo",x or 0,y or 0)
        E.register(u,{kind="enemy",tags={enemy=true}})
        U.setMaxHp(u,1e5,true)
        return u
    end
    local team={}
    for i=1,n do team[i]=actor(i-1) end
    local caster=enemy(-480,0)
    local rows={}
    bus.on("ON_DAMAGE_PRE",function(c)rows[#rows+1]=c end,30)
    local function warn(points) return g.watch(caster,pids,points or {{x=0,y=0}},200) end
    return w,g,s,E,B,team,caster,warn,rows,enemy,actor
end

-- Closed red disk, open inner / closed outer reward belt. Walking in from
-- outside the original alert or remaining in any other lobe never qualifies.
for _,silent in ipairs({false,true}) do
    local w,g,s,E,B,h,boss,warn,hits,enemy=arena(4,silent)
    local F=w.B.Effect
    h[4].x=200.01
    local shot=warn()
    h[1].x,h[2].x,h[3].x,h[4].x=200,200.01,290,245
    assert(g.resolve(shot)==2 and g.resolve(shot)==0)
    assert(g.remaining(h[1])==0 and g.remaining(h[4])==0)
    assert(g.remaining(h[2])==6 and g.remaining(h[3])==6)
    assert(F._active==(silent and 0 or 2))
    local visuals=B.listVisual(h[2])
    assert(#visuals==1 and visuals[1].name=="掠星" and visuals[1].stacks==1)
    w.step(1)
    h[2].x=0
    local second=warn()
    h[2].x=218
    assert(g.resolve(second)==0 and g.remaining(h[2])==5)
    h[1].x=0
    local overlap=warn({{x=0,y=0},{x=305,y=0}})
    h[1].x=245
    assert(g.resolve(overlap)==0)
    local expire=warn()
    h[1].x=290.01
    assert(g.resolve(expire)==0)
    for _,slot in ipairs({"d","a","q","w","e","r"})do
        assert(not g.onCast({pid=1,unit=h[2],slot=slot,tx=1400,ty=0}))
    end
    assert(g.remaining(h[2])==5)
    local a,b=enemy(300,0),enemy(400,0)
    assert(not g.onCast({pid=1,unit=h[2],slot="d",tx=300,ty=0}))
    assert(not g.onCast({pid=2,unit=h[2],slot="q",tx=300,ty=0}))
    local cast={pid=1,unit=h[2],slot="q",tx=350,ty=0}
    assert(g.onCast(cast) and not g.onCast(cast))
    assert(#hits==1 and hits[1].target==a and a.hp<b.hp)
    assert(hits[1].skipElement and hits[1].skipPipelineSpellAmp and hits[1].isSecondary)
    assert(hits[1].amount>=45 and hits[1].amount<=210)
    w.step(4.9)
    assert(g.remaining(h[3])>0)
    w.step(.1)
    assert(g.remaining(h[3])==0 and F._active==0)
end

for _,why in ipairs({"death","swap","leave","end","ai","disarm","far","reset"}) do
    local w,g,s,E,B,h,boss,warn,hits,enemy,actor=arena(1)
    local u=h[1]
    if why=="ai" then s.getState(u).isAI=true end
    local shot=warn()
    u.x=250
    if why=="death" then s.onUnitDeath(u)
    elseif why=="swap" then actor(0)
    elseif why=="leave" then s.unregisterUnit(u); E.unregister(u)
    elseif why=="end" then w.load("core.match_state").finish("defeat")
    elseif why=="disarm" then boss.hp=0
    elseif why=="far" then u.x=290.01
    elseif why=="reset" then s.clearActiveChannels() end
    assert(g.resolve(shot)==0 and w.B.Effect._active==0,why)
end

for _,name in ipairs({"ghoul_leaper","abom_cleaver"}) do
    for _,muted in ipairs({true,false}) do
        local w,g,s,E,B,h,source=arena(1,muted)
        source.x=-110
        local elite=w.load("modules.spire_elite_ai")
        local r=elite.register(source,{archetypeId=name,humanPids={0},atk=18})
        local trigger=name=="ghoul_leaper" and elite.triggerGhoulLeap or elite.triggerAbomCleave
        assert(trigger(r,h[1]))
        h[1].y=r.cfg.radius*1.17
        local hp=h[1].hp
        for _=1,32 do w.step(.05) end
        assert(h[1].hp==hp and g.remaining(h[1])>0,name)
        s.onUnitDeath(h[1])
        elite.clear()
        assert(w.B.Effect._active==0)
        h[1].y=0
        local q=elite.register(source,{archetypeId=name,humanPids={0},atk=18})
        assert(trigger(q,h[1]))
        elite.unregister(source)
        h[1].y=q.cfg.radius*1.19
        w.step(2)
        assert(g.remaining(h[1])==0 and w.B.Effect._active==0 and #w.errors==0)
    end
end

-- Wire a real party through the mode's spell hook. Four simultaneous grazes
-- route to their own owners; one cast cannot spend somebody else's token.
do
    local w=makeWorld({0,1,2,3})
    w.load("modules.main").start()
    local mode=w.load("modes.astral_spire")
    for i,id in ipairs({"H001","H004","H005","H014"}) do
        mode.configureLobby({pid=i-1, heroId=id, difficulty=1,aiEnabled=false})
    end
    assert(mode.beginClimb())
    local E=w.load("core.entity")
    local G=w.load("modules.spire_graze")
    local skills=w.load("modules.spire_skills")
    local ai=w.load("modules.spire_boss_ai")
    local b=mode.spawnScheduledBoss(1)
    b.x,b.y=-575,0
    local party={}
    for i=1,4 do
        local u=assert(E.getHero(i-1))
        party[i]=u;u.x,u.y=0,0
    end
    assert(ai.triggerCharge(0,0))
    for i,u in ipairs(party) do u.y=276 end
    for _=1,26 do w.step(.05) end
    assert(b.x>-575 and b.x<0 and G.remaining(party[1])==0)
    for _=1,4 do w.step(.05) end
    assert(math.abs(b.x)<.01)
    for _,u in ipairs(party)do assert(G.remaining(u)>0)end
    local st=skills.getState(party[1])
    assert(skills.cast(party[1],"q",{tx=0,ty=0,enemies={b},allies=party}))
    assert(st.grazeSpent==1 and not G.onCast({pid=0,unit=party[1],slot="q",tx=0,ty=0}))
    for i=2,4 do assert(G.remaining(party[i])>0)end
    mode.finishMatch("defeat")
    for i=1,4 do assert(G.remaining(party[i])==0)end
    assert(#w.errors==0,w.errors[1])
end
print("PASS  graze: four players, overlap, zero/one star, expiry, targeting, no VFX, all exits, elite and boss integration")
