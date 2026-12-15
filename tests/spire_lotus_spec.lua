package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")

local function arena(noModels)
    local w = makeWorld({0,1})
    local U = w.B.Unit
    if noModels then w.B.Effect.create = function() return nil end end
    local hero = U.create(0,"H008",0,0,0)
    local api = w.load("modules.spire_skills")
    local entity = w.load("core.entity")
    entity.bindHero(0,hero)
    local st = api.registerUnit(hero,{heroId="H008",pid=0})
    st.skills.w, st.skills.e, st.skills.r = 1,1,1
    local hits, casts = {},{}
    w.load("core.event_bus").on("ON_DAMAGE_PRE",function(evt)
        if evt.source == hero then
            hits[#hits+1]={target=evt.target,amount=evt.amount,extra=evt.isSecondary}
        end
    end,999)
    w.load("core.event_bus").on("ON_SPELL_CAST",function(e) casts[#casts+1]=e end)
    local function enemy(x,y)
        local u = U.create(12,"nfoo",x,y or 0)
        U.setMaxHp(u,100000,true)
        return u
    end
    local function cast(key,foes,x,y)
        local ok,result = api.cast(hero,key,{tx=x or 300,ty=y or 0,enemies=foes,allies={hero}})
        assert(ok,tostring(result))
        return result
    end
    return w,api,hero,st,enemy,cast,hits,casts
end

for _,noModels in ipairs({false,true}) do
    local w,api,h,st,enemy,cast,hits,casts = arena(noModels)
    local a,b = enemy(280),enemy(320)
    local pair = st.lotus
    local function spec() return w.load("core.entity").getHeroSpec(0,"swordimmortal") end
    assert(spec().ready==2 and not pair[1].away and not pair[2].away)
    assert(w.B.Effect._active==(noModels and 0 or 2))
    st.skills.r=0
    assert(not api.cast(h,"r",{}))
    st.mana=0
    assert(not api.cast(h,"w",{}))
    assert(not pair[1].away and not pair[2].away)
    st.skills.r,st.mana=1,st.maxMana
    cast("q",{b,b,a})
    assert(not api.cast(h,"q",{}) and #casts==1)
    assert(casts[1].swordIndex==1 and spec().ready==1 and #hits==2)
    w.step(.239)
    assert(#hits==2 and pair[1].target==a,"nearest tie resolved by handleId")
    a.x = 337
    w.step(.001)
    assert(#hits==3 and hits[3].extra and hits[3].target==a and hits[3].amount==api.computeSkillDamage(h,"q",46))
    assert(pair[1].tx==337 and pair[1].landed)
    w.step(.36)
    cast("w",{a,b})
    assert(math.abs(b.x-307)<.001)
    assert(casts[2].swordIndex==2 and spec().ready==0)
    local mana=st.mana
    cast("e",{b,a})
    assert(not casts[3].swordIndex and st.mana==mana-24 and st.shield>0,"third spell still works")
    w.step(2.399)
    assert(spec().ready==0 and pair[1].away and pair[2].away and #hits==6)
    h.x,h.y,h.facing=430,85,90
    w.step(.001)
    assert(spec().ready==1 and not pair[1].away and pair[2].away and st.mana==mana-12)
    if not noModels then
        assert(math.abs(pair[1].fx.x-381)<3 and math.abs(pair[1].fx.y-37)<.01)
        assert(w.B.Effect._created==2,"no transient duplication in flight")
    end
    w.step(.599)
    assert(pair[2].away)
    w.step(.001)
    assert(spec().ready==2 and st.mana==mana and #hits==6,"no damage on the way back")
    api.unregisterUnit(h)
    assert(w.B.Effect._active==0 and pair.timer.cancelled)
end

do
    local w,api,h,st,enemy,cast,hits = arena()
    local far,near=enemy(851),enemy(140)
    cast("e",{far,near})
    assert(st.lotus[1].target==near)
    near.hp=0
    w.step(3)
    assert(#hits==0 and not st.lotus[1].away)
    local boss=enemy(489)
    w.load("core.entity").register(boss,{tags={boss=true}})
    cast("w",{boss})
    assert(boss.x==489,"boss immune to pull")
    api.onRoomCleared(h)
    w.step(3)
    assert(#hits==1 and w.B.Effect._active==2 and not st.lotus[1].away)
end

do
    local w,api,h,st,enemy,cast,hits = arena()
    local a,b=enemy(300),enemy(731)
    cast("r",{b,a})
    assert(#hits==1)
    w.step(.24)
    assert(#hits==2 and hits[2].extra)
    h.x,a.x,b.x=900,731,730
    w.step(.21)
    assert(#hits==3 and hits[3].target==b and not hits[3].extra,"fixed center at inclusive radius")
    w.step(.599)
    assert(#hits==3)
    w.step(.001)
    local raw=api.computeSkillDamage(h,"r",310)
    assert(#hits==4 and hits[4].target==b and hits[4].amount==math.floor(raw*.52))
    assert(hits[1].amount==math.floor(raw*.22) and hits[3].amount==math.floor(raw*.26))
end

do
    local w,api,h,st,enemy,cast,hits=arena()
    local frail,survivor=enemy(300),enemy(380)
    frail.hp=1
    cast("q",{frail,survivor})
    assert(frail.hp<=0 and st.lotus[1].target==survivor,"avoid wasting the shot on a lethal primary hit")
    w.step(.24)
    assert(#hits==3 and hits[3].target==survivor and hits[3].extra)
end

for _,event in ipairs({"clear","dead","unregister","finish"}) do
    local w,api,h,st,enemy,cast,hits=arena()
    cast("r",{enemy(300)})
    if event=="clear" then api.clearActiveChannels()
    elseif event=="dead" then h.hp=0; api.onUnitDeath(h)
    elseif event=="finish" then w.load("core.match_state").finish("victory")
    else api.unregisterUnit(h) end
    w.step(4)
    assert(#hits==1 and w.B.Effect._active==0 and not st.lotus,event)
    if event=="dead" then
        w.B.Unit.reviveHero(h,50,-50)
        api.tick(.5)
        assert(st.lotus and w.B.Effect._active==2)
        api.registerUnit(h,{heroId="H008",pid=0})
        assert(w.B.Effect._active==2)
    end
end
print("PASS  H008 real casts, two independent 3s returns, target ties, guard, three impacts, cleanup and missing effects")
