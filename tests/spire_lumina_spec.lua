package.path="scripts/?.lua;scripts/?/init.lua;"..package.path
local makeWorld=dofile("tests/spire_world_fixture.lua")
local charge=require "modules.spire_lumina"
for _,dur in ipairs({4,4.5,5,5.5}) do
    for _,flat in ipairs({8,9,26,54,120,198,1291}) do
        local steps=charge.schedule(dur,flat)
        local sum=0
        for i,x in ipairs(steps) do
            assert(x>=1 and x>=(steps[i-1] or 0))
            sum=sum+x
        end
        assert(sum==flat*#steps and #steps==math.floor(5*dur)+1)
        assert(steps[#steps]>=3.8*steps[1])
    end
end
local function sweep(rank,eternal,reason)
    local w=makeWorld({0})
    local S=w.load("modules.spire_skills")
    local B=w.B
    local U=B.Unit
    local E=w.load("core.entity")
    local h=U.create(0,"H009",0,0,0)
    E.register(h,{kind="hero",pid=0,tags={ally=true,hero=true}})
    E.bindHero(0,h)
    local state=S.registerUnit(h,{heroId="H009",pid=0})
    state.skills.r,state.mana,state.maxMana=rank,500,500
    state.flags.astral_r_eternal=eternal
    local enemy=U.create(12,"nfoo",603,0,0)
    U.setMaxHp(enemy,1e6,true)
    local hits,sounds,stops={},{},{}
    w.load("core.event_bus").on("ON_DAMAGE_PRE",function(e)
        if e.source==h and e.target==enemy then hits[#hits+1]=e.amount end
    end,10)
    local duration=(rank==1 and 4 or 4.5)+(eternal and 1 or 0)
    B.startCastSound=function(path,x,y,vol,pitch)
        local k=path:match("([^\\]+)%.wav$")
        assert(not sounds[k])
        sounds[k]=true
        if k=="Firmament" then assert(math.abs(pitch-4.5/duration)<1e-6)end
        return function()assert(not stops[k]);stops[k]=true end
    end
    if reason=="silent" then
        B.Effect.create=function()return nil end
        B.Effect.timed=function()return nil end
    end
    assert(S.cast(h,"r",{tx=600,ty=0,enemies={enemy},allies={h}}))
    local prev=0
    for i=1,math.floor((duration-.25)*20+.5)do
        w.step(.05)
        assert(state.beamPower>=prev and state.beamPower<=1)
        prev=state.beamPower
    end
    local spec=E.getHeroSpec(0,"astral")
    assert(spec.beaming and spec.beamPercent>155 and spec.beamPower>.75)
    if reason=="cancel"then S.clearActiveChannels() end
    if reason=="death"then h.hp=0 end
    w.step(.8)
    assert(not S.isBeaming(h) and state.beamPower==0)
    assert(not E.getHeroSpec(0,"astral").beaming and B.Effect._active==0)
    assert(stops.Firmament and (not not stops.Eclipse)==(rank>=3))
    assert(#w.errors==0,w.errors[1])
    local cancelled=reason=="death" or reason=="cancel"
    local count=math.floor(duration*5)+1
    if cancelled then assert(#hits<count) else assert(#hits==count,#hits) end
    for i=2,#hits do assert(hits[i]>=hits[i-1])end
    local novas=0
    for _,e in ipairs(B.Effect._timed)do
        if e.path:find("Supernova")then novas=novas+1 end
    end
    assert(novas==((rank>=3 and reason=="complete")and 1 or 0))
    return table.concat(hits,",")
end
for _,rank in ipairs({1,2,3})do
    for _,eternal in ipairs({false,true})do
        assert(sweep(rank,eternal,"complete")==sweep(rank,eternal,"silent"))
        sweep(rank,eternal,"cancel")
        sweep(rank,eternal,"death")
    end
end
print("PASS  Lumina: full ramp, total, rank, relic, silent FX, HUD, two sounds and death/interrupt cleanup")
