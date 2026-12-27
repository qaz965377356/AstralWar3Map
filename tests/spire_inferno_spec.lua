package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")

local function arena(dragon)
    local w = makeWorld({0})
    local U = w.B.Unit
    local s = w.load("modules.spire_skills")
    local actor = U.create(0, "H005", 0, 0, 0)
    local st = s.registerUnit(actor, {heroId="H005", pid=0})
    st.mana, st.maxMana, st.skills.r, st.dragonForm = 900,1000,2,dragon
    local bus = w.load("core.event_bus")
    local hits, phases, rolls, clears = {}, {}, 0, 0
    w.load("core.damage_pipeline").setSpellCritRoller(function()
        rolls = rolls + 1
        return 1.62
    end)
    bus.on("ON_WAVE_STEP", function(e)
        if e.phase == "impact" then phases[#phases+1] = e end
        if e.phase == "inferno_clear" then clears = clears + 1 end
    end, 10)
    bus.on("ON_DAMAGE_PRE", function(c) hits[#hits+1] = c end, 99)
    local function enemy(x)
        local u = U.create(12, "nfoo", x, 0, 0)
        U.setMaxHp(u, 100000, true)
        return u
    end
    local function cast(pool)
        local ok, r = s.cast(actor, "r", {tx=260,ty=0,enemies=pool,allies={actor}})
        assert(ok, tostring(r))
        return r
    end
    return w, s, actor, st, enemy, cast, hits, phases, function() return rolls, clears end
end

for _,dragon in ipairs({true,false}) do
    local w,s,h,st,unit,cast,hits,phases,counts = arena(dragon)
    local raw = s.computeSkillDamage(h,"r",275,dragon and 1.25 or 1)
    local a,b,c=unit(260),unit(700),unit(700.01)
    local r = cast({c,b,b,a})
    assert(#hits==2 and hits[1].target==a and hits[2].target==b and r.dealt>0)
    local function advance(n)
        w.step(.249)
        assert(#phases==n-1)
        w.step(.001)
        local p=phases[n]
        assert(#phases==n and p.step==n and p.dragonForm==dragon and p.radius==440 and p.tx==260)
        assert(p.nextDelay==(n<6 and .25 or nil))
    end
    st.dragonForm = not dragon
    b.x, c.x = 701, 400
    for i=2,6 do advance(i) end
    local total=0
    for i=1,6 do
        local v=hits[i*2-1]
        assert(v.target==a and v.isSkill and not v.isSecondary and v.spellCritMult==1.62)
        assert((v.element=="fire")== (i==1) and v.isContinuation==(i>1) and v.skipElement==(i>1))
        assert(hits[i*2].target==(i==1 and b or c))
        total=total+v.amount
    end
    assert(hits[4].element=="fire" and not hits[6].element)
    local rolls,clears=counts()
    assert(total==raw and rolls==3 and clears==1 and #hits==12 and st.inferno==nil)
    local inferno = w.load("modules.spire_inferno")
    for dmg=1,2001 do
        local sum=0
        for _,part in ipairs(inferno.split(dmg)) do sum=sum+part end
        assert(sum==dmg)
    end
end

for _,reason in ipairs({"death","unregister","room","reset","replace","silent"}) do
    local w,s,h,st,unit,cast,hits,phases,counts = arena(false)
    local a=unit(900)
    assert(cast({a}).dealt==0 and #phases==1)
    a.x=200
    w.step(.25)
    assert(#hits==1 and #phases==2)
    if reason=="death" then s.onUnitDeath(h)
    elseif reason=="unregister" then s.unregisterUnit(h)
    elseif reason=="room" then s.onRoomCleared(h)
    elseif reason=="reset" then s.clearActiveChannels()
    elseif reason=="replace" then s.registerUnit(h,{heroId="H001",pid=0})
    else h.hp=0 end
    w.step(2)
    local _,clears=counts()
    assert(#hits==1 and #phases==2 and not st.inferno and clears==1,reason)
end

do
    local w,s,h,st,unit,cast,hits,phases,counts = arena(true)
    local a,b=unit(120),unit(200)
    st.flags.dk_endless_flame=true
    st.flags.evo_wick=true
    cast({a,b})
    local before=st.mana
    a.hp=1
    w.step(.25)
    assert(a.hp<=0 and st.mana==before+15)
    a.hp,b.hp=1,1
    w.step(2)
    assert(st.mana==before+30 and #phases==6 and counts()==2)
end
do
    local w,s,h,st,unit,cast,hits,phases,counts=arena(true)
    local a=unit(150)
    cast({a})
    w.step(.25)
    st.cooldowns.r=0
    cast({a})
    w.step(2)
    local _,clears=counts()
    assert(#phases==8 and #hits==8 and clears==2)
end

print("PASS  inferno: six contacts, exact split, movement, snapshot, crit, fire, kill refund, exit, death, replacement, recast")
