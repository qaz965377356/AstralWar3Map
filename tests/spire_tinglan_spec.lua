-- H020 听澜。使用游戏技能、伤害管线、同步时钟与真实战绩接口。
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local Cfg = require "config.spire_balance_cfg"
local hero = assert(Cfg.heroes.H020)
local kit = hero.skills
local function near(a,b)
    assert(math.abs(a-b)<1e-5, string.format("got %.7f, want %.7f",a,b))
end
assert(Cfg.heroOrder[17]=="H020" and Cfg.isSelectableHero("H020"))
assert(hero.evoPassive.procKey=="evo_dew" and hero.specWidget=="wave")
assert(Cfg.getPartnerHeroId("H020","H001")=="H020")
assert(Cfg.survival.awakenings.H020.flag=="rain_golden")

local function resource(path, magic)
    local f=assert(io.open("map/resource/"..path,"rb"),path)
    assert(f:read(4)==magic,path)
    f:close()
end
for i,slot in ipairs({"q","w","e","r"}) do
    assert(kit[slot].id=="A"..(109+i) and kit[slot].element=="water")
end
for _,s in ipairs({"BTNH020Hero","BTNH020Q","BTNH020W","BTNH020E","BTNH020R","PASBTNH020"}) do
    resource("common/icons/"..s..".blp","BLP1")
    resource("ReplaceableTextures/CommandButtonsDisabled/DIS"..s..".blp","BLP1")
end
for _,s in ipairs({"Tinglan","Tinglan_Portrait"}) do resource("rain/models/"..s..".mdx","MDLX") end
for _,s in ipairs({"Mirror","Slip","Shear","Refraction","Shatter","Nick","Brocade","RainCourt","MoonGate",
    "Pilgrims","Aureate","Rainfall","Cloudbreak","Cascade","Pearl","Ripple","Dew","Mantle","OpenFan","Reversal"}) do
    resource("rain/vfx/"..s..".mdx","MDLX")
end
for _,s in ipairs({"Q","Cross","Contact","Twin","E","W","Turn","Parry","R","Spring","Signal","Pearl","Breach","Fall","Gold"}) do
    resource("SkillAudio/H020_"..s..".wav","RIFF")
end

local function arena()
    local w=makeWorld({0,1})
    local U=w.B.Unit
    w.refresh={}
    U.resetAbilityCooldown=function(u,id) w.refresh[#w.refresh+1]={u,id} end
    w.load("modules.spire_world").init()
    local S=w.load("modules.spire_skills")
    local D=w.load("core.damage_pipeline")
    local E=w.load("core.entity")
    local function spawn(pid,id,x,y)
        local u=U.create(pid,id,x,y)
        E.bindHero(pid,u)
        local st=S.registerUnit(u,{heroId=id,pid=pid})
        S.syncLevelTo(u,10)
        st.mana=st.maxMana
        return u,st
    end
    local u,st=spawn(0,"H020",0,0)
    w.hero,w.st,w.skills,w.spawn=u,st,S,spawn
    w.log,w.dmg,w.targets={},{},{}
    w.load("core.event_bus").on("ON_WAVE_STEP",function(e) w.log[#w.log+1]=e end,11)
    local real=D.fire
    D.fire=function(e)
        if e.target==w.immune then return 0 end
        if e.isSkill and e.source==u then w.dmg[#w.dmg+1]={raw=e.amount,t=e.target} end
        return real(e)
    end
    function w.spec() return E.getHeroSpec(0,"wave") end
    function w.find(phase)
        local found,n=nil,0
        for _,e in ipairs(w.log) do
            if e.phase==phase and e.unit==u then found,n=e,n+1 end
        end
        return found,n
    end
    function w.cast(slot,x,y,who)
        local ok,ev=S.cast(who or u,slot,{tx=x or 0,ty=y or 0,enemies=w.targets})
        assert(ok,slot.." failed "..tostring(ev))
        assert(not w.errors[1],w.errors[1])
        return ev
    end
    function w.enemy(x,y)
        local e=U.create(12,"ugho",x,y or 0)
        e.hp,e.maxHp=999999,999999
        w.targets[#w.targets+1]=e
        return e
    end
    function w.take(v,cause)
        return S.absorbDamage(u,v,cause)
    end
    function w.after(seconds)
        for _=1,math.floor(seconds*100+.5) do w.step(.01) end
        assert(not w.errors[1],w.errors[1])
    end
    return w
end

-- Five sweeps, a shared edge, a late sidestep and a moving target. One cut per enemy.
do
    local w=arena()
    local first=w.enemy(128,134)
    local nextOne=w.enemy(256,0)
    local tail=w.enemy(640,-134)
    local out=w.enemy(640.02,0)
    local side=w.enemy(300,134.05)
    local immune=w.enemy(134)
    w.immune=immune
    w.cast("q",1000,0)
    w.after(.14)
    assert(#w.dmg==0)
    w.after(.01)
    assert(#w.dmg==1 and w.dmg[1].t==first)
    first.x=510; nextOne.y=162
    w.after(.19)
    assert(#w.dmg==1)
    w.after(.01)
    assert(#w.dmg==2 and w.dmg[2].t==tail)
    assert(w.spec().rainDew==1)
    for _,u in ipairs({nextOne,out,side,immune}) do assert(u.hp==u.maxHp) end
end

-- Crossing is geometric. The E point need not hit anything. Normal and awakened mirror.
for _,awake in ipairs({false,true}) do
    local w=arena()
    local t=w.enemy(360,0)
    if awake then w.skills.setFlag(w.hero,"rain_twin") end
    w.cast("e",0,320)
    assert(w.st.rainMirror and #w.dmg==0 and not w.st.combo)
    w.cast("q",360,0)
    assert(not w.st.rainMirror and w.spec().rainMirror==0)
    w.after(.45)
    assert(#w.dmg==2 and w.dmg[1].t==t and w.dmg[2].t==t)
    local raw=w.skills.computeSkillDamage(w.hero,"q",kit.q.baseDmg)
    assert(w.dmg[1].raw==math.floor(raw*(awake and 1 or .65)) and w.dmg[2].raw==raw)
    assert(w.find("contact").twin and not w.find("join"))
    assert(w.spec().rainTwin==(awake and 100 or 65) and w.spec().rainDew==1)
end

-- A stack of enemies still takes two hits each, but the same floor
-- patch and the same instant receive a single double-hit highlight.
do
    local w=arena()
    for i=1,48 do w.enemy(347+i%8,i%6) end
    w.cast("e",0,286)
    w.cast("q",350,0)
    w.after(.40)
    assert(#w.dmg==96 and w.spec().rainDew==1)
    local last,n=w.find("contact")
    assert(n==2 and last.twin and last.accent)
end

-- The tail of a long-lived mirror does not depend on the 500 ms room tick.
do
    local w=arena()
    w.cast("e",300,0)
    w.skills.tick(.5)
    near(w.st.rainMirror.left,4)
    w.after(3.99)
    near(w.st.rainMirror.left,.05)
    w.after(.01)
    assert(not w.st.rainMirror and w.find("vanish") and w.spec().rainMirror==0)
    w.enemy(510)
    w.cast("q",510)
    w.after(.4)
    assert(#w.dmg==1)
end

-- E hit and Q hit on the same unit give one confirmed link. Third skill, not third
-- impact, earns the shield and reduces only E cooldown.
do
    local w=arena()
    w.enemy(245); w.enemy(210)
    w.cast("e",190)
    near(w.st.cooldowns.e,7.8)
    w.cast("q",340)
    w.after(.35)
    assert(w.find("join").combo.count==2 and #w.dmg==6)
    assert(w.spec().rainDew==2 and not w.find("dew"))
    w.cast("w")
    w.after(.54)
    assert(w.st.rainGuard and not w.find("parry"))
    w.after(.01)
    assert(not w.find("parry").perfect and (w.st.shield or 0)>0 and w.st.cooldowns.q>0)
    assert(w.spec().rainDew==0 and select(2,w.find("dew"))==1)
    near(w.st.cooldowns.e,6.8)
    w.skills.tick(3.01)
    assert((w.st.shield or 0)==0)
end

-- No nested counterattack inside damage callbacks. A cost and a zero
-- do not consume W. Guard is consumed before a pre-existing shield.
do
    local w=arena()
    w.enemy(294); local outside=w.enemy(294.01)
    w.cast("q",0,580)
    w.cast("w")
    local normal=w.take(120,"cost")
    assert(w.take(0)==0 and w.st.rainGuard)
    w.st.shield=normal*.10
    near(w.take(120),normal*.05)
    near(w.take(120),normal)
    assert(not w.st.rainGuard and not w.find("parry"))
    w.after(.05)
    local ev,n=w.find("parry")
    assert(n==1 and ev.perfect and ev.blocked and not ev.caught)
    assert(w.st.cooldowns.q==0 and #w.refresh==1 and outside.hp==outside.maxHp)
    near(w.dmg[1].raw,math.floor(w.skills.computeSkillDamage(w.hero,"w",kit.w.baseDmg)*1.65))
    w.cast("q",420)
    w.after(.75)
    assert(select(2,w.find("parry"))==1 and w.st.cooldowns.q>0)
end

-- The guard is bounded on both ends. W without damage gives the base wave.
for _,at in ipairs({.54,.55}) do
    local w=arena()
    w.cast("w")
    w.after(at)
    local base=w.take(100,"cost")
    near(w.take(100),base*(at<.55 and .15 or 1))
    w.after(.15)
    assert(w.find("parry").perfect==(at<.55))
end

-- R before the cue, the exact leading edge, the last instant, and the
-- exclusive end; an uncaught R always deals all three of its own ticks.
for _,at in ipairs({.10,1.04,1.05,1.32,1.59,1.60,1.85}) do
    for _,awake in ipairs({false,true}) do
        local w=arena()
        local t=w.enemy(660)
        if awake then w.skills.setFlag(w.hero,"rain_golden") end
        local raw=w.skills.computeSkillDamage(w.hero,"r",kit.r.baseDmg)
        w.cast("r",660)
        w.after(at)
        local expect=at>=1.05 and at<1.6
        assert(w.spec().rainWindow==expect)
        w.cast("w")
        w.after(3.50-at)
        assert(w.find("crest").gold==expect and w.find("deluge").gold==expect)
        assert(w.find("parry").perfect==expect)
        local coeff=expect and (awake and .60 or .35) or 0
        assert(#w.dmg==3 and w.dmg[1].raw==math.floor(raw*.18) and w.dmg[2].raw==math.floor(raw*.22))
        assert(w.dmg[3].t==t and w.dmg[3].raw==math.floor(raw*(.60+coeff)))
        assert(not w.st.rainGate and not w.st.rainGuard and #w.st.waveJobs==0)
        assert(w.st.cooldowns.w>0 and not w.spec().rainGold and not w.spec().rainWindow)
    end
end

-- Refresh only the W that was already on cooldown at cast time. Re-evaluate the
-- targets on each pulse. Neither standing outside nor missing the cue suppresses R.
do
    local w=arena()
    local leaving=w.enemy(670,400)
    local entering=w.enemy(670,-401)
    w.cast("w"); w.after(.65)
    w.cast("r",670)
    w.after(.24); assert(#w.dmg==0 and w.st.cooldowns.w>0)
    w.after(.01); assert(#w.dmg==1 and w.st.cooldowns.w==0 and w.dmg[1].t==leaving)
    leaving.y,entering.y=401,-400
    w.after(.64); assert(#w.dmg==1)
    w.after(.01); assert(#w.dmg==2 and w.dmg[2].t==entering)
    w.after(1.34); assert(#w.dmg==2)
    w.after(.01); assert(#w.dmg==3 and w.dmg[3].t==entering and not w.find("deluge").gold)
end
do
    local w=arena()
    w.cast("w"); w.after(.65); w.cast("r",300)
    w.skills.reduceCooldowns(w.hero,99,"w")
    w.cast("w"); w.after(.26)
    assert(w.st.cooldowns.w>0,"a new W must not be refreshed")
end

-- Two rain weavers can guard at the same time without sharing progress.
do
    local w=arena()
    local u2,st2=w.spawn(1,"H020",10,0)
    w.cast("r",260); w.cast("r",260,0,u2); w.after(1.10)
    w.cast("w")
    assert(w.st.rainGate.gold and not st2.rainGate.gold)
    w.after(.56)
    w.cast("w",0,0,u2)
    near(w.take(100),100)
    near(w.skills.absorbDamage(u2,100),15)
    w.after(.10)
    assert(not st2.rainGuard and not w.st.rainGuard)
    local count=0
    for _,e in ipairs(w.log) do
        if e.unit==u2 and e.phase=="parry" then assert(e.blocked and not e.caught); count=count+1 end
    end
    assert(count==1)
end

-- Interruption during the cue must remove geometry, hit jobs and the HUD prompt.
for _,reason in ipairs({"death","room","unregister"}) do
    local w=arena()
    w.cast("r",270); w.after(1.12)
    w.cast("e",100); w.cast("w"); w.cast("q",510)
    w.enemy(240)
    if reason=="death" then
        w.killUnit(w.hero)
    elseif reason=="room" then
        w.skills.clearActiveChannels()
    else
        w.skills.unregisterUnit(w.hero)
    end
    w.after(4.6)
    assert(not w.find("parry") and not w.find("crest") and not w.find("deluge"))
    assert(not w.st.rainGuard and not w.st.rainGate and not w.st.rainMirror and not w.st.waveJobs)
    if reason~="unregister" then
        assert(not w.spec().rainGuard and not w.spec().rainGold and not w.spec().rainWindow,reason)
    end
    assert(#w.dmg==0)
end

-- Full controller cadence. E and Q leave the primary target where both blades can hit.
-- W is held through the early R pulses even if the target moves outside W's range.
for _,warning in ipairs({false,true}) do
    local w=arena()
    local ai=w.load("modules.spire_ai_partner")
    local u=ai.spawn(0,"H020",0,0).unit
    w.skills.syncLevelTo(u,10)
    local state=w.skills.getState(u)
    state.mana=state.maxMana
    local t=w.enemy(300)
    local function act()
        local a=ai.step(.5,{leader=w.hero,enemies={t}})
        w.after(.5)
        w.skills.tick(.5)
        return a.action
    end
    if warning then
        ai.registerDangerZone(242,42,75,1.2)
        assert(act()=="cast_q" and u.x==0,"keep away from the telegraph")
    else
        assert(act()=="cast_e" and state.rainMirror)
        near(u.x,242); near(u.y,42)
        assert(act()=="cast_q" and not state.rainMirror)
        assert(act()=="cast_r")
        t.x=670
        for i=1,2 do assert(act()~="cast_w" and state.cooldowns.w==0) end
        assert(act()=="cast_w" and state.rainGate.gold and state.cooldowns.q==0)
        assert(act()=="cast_q")
        assert(not w.spec().rainGold,"the companion cannot change the player's meter")
    end
end

-- The hero may start a fresh run. Retain all 16 previous archive slots verbatim.
do
    local w=makeWorld({0})
    w.load("modules.main").start()
    local M=w.load("modes.astral_spire")
    local A=w.load("core.archive")
    local J=w.load("modules.spire_journal")
    local S=w.load("modules.spire_skills")
    local E=w.load("core.entity")
    local legacy="01020304050607080910111213141516"
    A.set(0,"wins",legacy)
    assert(M.configureLobby({pid=0,heroId="H020",aiEnabled=false}))
    assert(M.beginClimb())
    local u=E.getHero(0)
    assert(u.id=="H020" and S.hasFlag(u,"evo_dew"))
    S.syncLevelTo(u,10)
    for _,k in ipairs({"q","w","e","r"}) do assert(S.isUnlocked(u,k)) end
    assert(M.skipEvolution(0) and S.hasFlag(u,"rain_golden"))
    J.settle(M.getState(),0,true)
    assert(A.save(0)); A.loadAll()
    assert(A.get(0,"wins")==legacy.."01")
    assert(table.concat(J.pages(A.getAll(0))," "):find("听澜 1",1,true))
    assert(not w.errors[1],w.errors[1])
end

-- Evolution into and away from H020. The inherited third-hit passive is
-- retained, the old body's gate cannot finish after the swap.
do
    local w=makeWorld({0})
    w.load("modules.main").start()
    local M=w.load("modes.astral_spire")
    local S=w.load("modules.spire_skills")
    local E=w.load("core.entity")
    local draft=w.load("systems.draft_system")
    assert(M.configureLobby({pid=0,heroId="H001",aiEnabled=false}) and M.beginClimb())
    S.syncLevelTo(E.getHero(0),10)
    w.B.Random.int=w.evolutionRoll(0,"H020",false)
    local idx
    for i,c in ipairs(M.triggerEvolutionDraft(0,false)) do
        if c.name:find("听澜",1,true) and not c.fusion then idx=i end
    end
    assert(idx and draft.pick(0,idx))
    local unit=E.getHero(0)
    local st=S.getState(unit)
    assert(st.heroId=="H020" and S.hasFlag(unit,"evo_dew"))
    assert(S.cast(unit,"r",{tx=unit.x+190,ty=unit.y,enemies={}}))
    assert(st.rainGate)
    local ok,new=M.evolveHero(0,"H012")
    assert(ok and new==E.getHero(0) and S.hasFlag(new,"evo_dew"))
    assert(not st.waveJobs and not st.rainGate and not S.getState(unit))
    assert(not w.errors[1],w.errors[1])
end

print("PASS  Tinglan H020 • water blades, guard timing, 14 R/W windows, cleanup, two players, AI, draft and 32→34 archive")
