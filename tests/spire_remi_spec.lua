-- 可选挑战不推进正篇，首通权限随存档而非房主或隐藏首领击杀。
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local world = dofile("tests/spire_world_fixture.lua")
local heroes = require("config.spire_balance_cfg").heroes
assert(heroes.H018.model == "Remilia" and heroes.H018.icon ~= heroes.H013.icon)
local function lobby(users, store)
    local w = world(users, {serverStore=store})
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    function w.chat(pid, cmd)
        for _, chat in ipairs(w.chats) do
            if chat.prefix == "-" then chat.fn(pid, cmd) end
        end
        assert(#w.errors == 0, w.errors[1])
    end
    return w, mode, mode.getState(), w.load("core.archive"), w.load("core.entity")
end

do
    local store = {}
    local w,m,s,a,entity = lobby({0},store)
    local ok,why = m.configureLobby({heroId="H018"})
    assert(not ok and why=="first_clear_required" and s.heroChoices[0]~="H018")
    assert(not m.configureLobby({aiHeroId="H018"}))
    w.chat(0,"-remi")
    assert(not s.activeBoss)
    assert(m.configureLobby({aiEnabled=false}))
    assert(m.beginClimb())
    assert(not m.evolveHero(0,"H018") and not m.fusePassive(0,"H018"))
    w.B.Random.int = function(_,hi) return hi end
    for _,card in ipairs(m.triggerEvolutionDraft(0,false)) do assert(card.heroId~="H018") end
    -- No optional encounter needed. Read back in a separate instance, with a new teammate.
    for i=1,4 do
        w.chat(0,"-boss")
        assert(s.activeBoss and s.bossesSpawned==i)
        w.killUnit(s.activeBoss,entity.getHero(0))
    end
    assert(s.victoryCleared and a.get(0,"clears")==1)
    local w2,m2,s2,a2,entity2 = lobby({0,1},store)
    assert(a2.get(0,"clears")==1 and a2.get(1,"clears")==0)
    assert(m2.configureLobby({pid=0,heroId="H018"}))
    assert(not m2.configureLobby({pid=1,heroId="H018"}))
    assert(m2.beginClimb() and entity2.getHero(0).id=="H018")
    assert(s2.heroChoices[1]~="H018" and #w2.errors==0)
end

do
    local w,m,s,a,e = lobby({0,1})
    assert(m.beginClimb())
    w.chat(1,"-remi")
    assert(not s.activeBoss)
    local scales = {}
    w.B.Unit.setScale = function(u,x,y,z)
        assert(x == y and y == z)
        scales[u] = x
    end
    w.chat(0,"-REMI")
    local boss = s.activeBoss
    assert(boss.id=="U0RM" and s.activeBossCfg.optional and s.bossesSpawned==0)
    assert(scales[boss] == 1.72 and not scales[e.getHero(0)])
    w.chat(0,"-boss")
    w.chat(1,"-remi off")
    assert(boss==s.activeBoss)
    local money = s.stardust[0]
    w.killUnit(boss,e.getHero(0))
    assert(s.remiDefeated and not s.activeBoss and not s.victoryCleared and s.bossesKilled==0)
    assert(s.stardust[0]-money==850 and s.relicQueue[1][1]=="boss" and a.get(0,"clears")==0)
    w.chat(0,"-remi")
    assert(not s.activeBoss)
    w.chat(0,"-boss")
    assert(s.activeBoss and s.bossesSpawned==1)
    w.chat(0,"-remi off")
    assert(s.activeBoss and s.activeBoss.id=="U0SW")
end

do
    local w,m,s,_,e = lobby({0})
    assert(m.beginClimb())
    local partner = w.load("modules.spire_ai_partner")
    partner.registerDangerZone(50, 75, 120, 2)
    w.chat(0,"-remi")
    local h = e.getHero(0)
    s.activeBoss.x, s.activeBoss.y = h.x+120,h.y
    w.load("modules.spire_boss_ai").tick(2,s)
    assert(#partner.get().dangerZones==2)
    w.chat(0,"-remi off")
    assert(#partner.get().dangerZones==1 and partner.get().dangerZones[1].radius==120)
end

-- Advance only the newly scheduled encounter callbacks in chronological order.
-- The model can outlive contact. The old check ran only the last timer.
local function recordCast(w,ai,s,dt)
    local first = #w.afterTimers+1
    ai.tick(dt,s)
    local tasks = {}
    for i=first,#w.afterTimers do tasks[#tasks+1] = w.afterTimers[i] end
    table.sort(tasks,function(a,b) return a.dt < b.dt end)
    return function(t)
        for _,task in ipairs(tasks) do
            if task.dt <= t+1e-8 and not task.fired and not task.cancelled then
                task.fired = true
                task.fn()
            end
        end
    end,tasks
end

local function capture(w)
    local E = w.B.Effect
    local create, fx, audio = E.create, {}, {}
    E.create = function(path,...)
        local item = create(path,...)
        assert(not path:find("CutIn",1,true))
        if path:find("H018_",1,true) or path:find("Crimson",1,true) or path:find("Remi",1,true) then
            assert(item.opts.core)
            fx[#fx+1] = item
        end
        return item
    end
    w.B.startCastSound = function(path)
        local item = {path=path}
        audio[#audio+1] = item
        return function()
            assert(not item.stopped)
            item.stopped = true
        end
    end
    return fx,audio
end

do
    local w,m,s,_,e = lobby({0})
    m.configureLobby({aiEnabled=false})
    assert(m.beginClimb())
    local ai = w.load("modules.spire_boss_ai")
    local h = e.getHero(0)
    w.chat(0,"-remi")
    local boss = s.activeBoss
    local active = w.B.Effect._active
    local fx,audio = capture(w)
    local x,y = h.x,h.y
    boss.x,boss.y = x,y-600
    local clips = {"Eclipse","Thorns","Nightfall","Crescent","Rupture","Judgment",
                   "Vortex","Crater","Nightfall","Shift","Thorns","Judgment","Comet"}
    local lead = {0,.81,0,.85,1.36,0,.08,.33,0,1.09,.81,0,0}
    for i,name in ipairs(clips) do
        local beat = (i-1)%3+1
        local delay = ({1.4,1.55,1.95})[beat]
        local n = beat == 2 and 2 or 1
        local warningCount = name=="Comet" and 6 or n
        local radius = name=="Comet" and 96 or ({220,195,335})[beat]
        if i==3 then boss.hp=boss.maxHp*.49 end
        h.x,h.y,h.hp = x,y,h.maxHp
        local before,first = h.hp,#fx+1
        local advance = recordCast(w,ai,s,i==1 and 2 or i<=3 and 5.5 or 4.5)
        assert(ai.getActiveState().beat==beat)
        for j=first,first+warningCount-1 do
            local seconds = delay+(name=="Comet" and (j-first)*.083 or 0)
            assert(math.abs(fx[j].opts.speed*seconds-1.8)<.0001)
            assert(math.abs(fx[j].opts.scale*300-radius)<.001)
            assert(fx[j].path:find("H018_Warning",1,true) and fx[j].alive)
        end
        if lead[i]>0 then
            advance(lead[i]-.001)
            assert(#audio==i-1 and #fx==first+n-1)
        end
        advance(lead[i])
        assert(#audio==i and audio[i].path==[[resource\Crimson\Audio\]]..name..".wav")
        for j=0,n-1 do
            local clip,warning = fx[#fx-j],fx[first+n-1-j]
            assert(clip.path==[[Crimson\FX\]]..name..".mdx")
            assert(clip.alive)
            if name=="Comet" then
                assert(clip.x==x and clip.y==y)
                for k=0,5 do
                    assert(math.abs(fx[first+k].y-y-(423-198*k)*clip.opts.scale)<.001)
                end
            else
                assert(clip.x==warning.x and clip.y==warning.y)
            end
            if name=="Nightfall" then
                assert(math.abs(clip.opts.yawDeg-90)<1e-5 and math.abs(clip.opts.scaleX*1135-600)<1e-5)
                assert(fx[first+1].path:find("NightfallCharge",1,true) and math.abs(fx[first+1].y-boss.y)<.01)
                assert(fx[first+2].path:find("NightfallImpact",1,true) and fx[first+2].y==y)
            end
        end
        if beat==1 then h.x=x+radius+1 end
        advance(delay-.001)
        assert(h.hp==before and fx[first].alive)
        local shakes = #w.shakes
        advance(delay)
        assert(not fx[first].alive and fx[#fx].alive and fx[#fx].path:find("Remi",1,true))
        assert(w.shakes[shakes+1] and w.shakes[shakes+1].all)
        if beat==3 then
            assert(h.hp<before and h.hp>before*.5 and ai.getBossVulnerabilityMult()==1.20)
        else
            assert(h.hp==before, "escape the locked circle or stand between the two zones")
        end
        local after = h.hp
        local finish = ({Eclipse=4.99, Nightfall=6.39, Judgment=5.522})[name]
        if finish then
            advance(finish-.01)
            assert(fx[#fx].alive and not audio[i].stopped)
        end
        advance(finish or 4.49)
        assert(h.hp==after and w.B.Effect._active==active and audio[i].stopped)
    end
    assert(#w.errors==0)
end

-- Test the smaller boundary, including the edge itself. Trial starts after the warning locks.
for _,trial in ipairs({{false,220},{true,335}}) do
    for _,step in ipairs({0,1}) do
        local w,m,s,_,e = lobby({0})
        m.configureLobby({aiEnabled=false})
        assert(m.beginClimb())
        local ai,h = w.load("modules.spire_boss_ai"),e.getHero(0)
        w.chat(0,"-remi")
        local boss = s.activeBoss
        if trial[1] then boss.hp=boss.maxHp*.49 end
        boss.x,boss.y = h.x+489,h.y
        local hp = h.hp
        local resolve = recordCast(w,ai,s,2)
        h.x=h.x+trial[2]+step
        resolve(2)
        assert((h.hp<hp)==(step==0))
        w.chat(0,"-remi off")
    end
end

-- Run along all six contacts, or cancel between #1 and #2. A single cast cannot hit twice.
for _,cancel in ipairs({false,true}) do
    local w,m,s,_,e = lobby({0})
    assert(m.beginClimb())
    local ai,h=w.load("modules.spire_boss_ai"),e.getHero(0)
    local partner=w.load("modules.spire_ai_partner")
    w.chat(0,"-remi")
    local boss=s.activeBoss
    boss.x,boss.y=h.x-490,h.y
    ai.getActiveState().remiClips={4}
    local fx,audio=capture(w)
    local advance,tasks=recordCast(w,ai,s,2)
    assert(#partner.get().dangerZones==6)
    local buddy=partner.getUnit()
    buddy.x,buddy.y=fx[3].x,fx[3].y
    local nextX,nextY
    w.B.Unit.issueMove=function(u,x,y) if u==buddy then nextX,nextY=x,y end end
    assert(partner.step(.05,{enemies={}}).action=="dodge_telegraph")
    assert(math.abs(nextX-buddy.x)<.01 and math.abs(nextY-buddy.y)>96)
    local hp=h.hp
    for i=1,6 do
        h.x,h.y=fx[i].x,fx[i].y
        local t=1.4+.083*(i-1)
        advance(t-.001)
        assert(h.hp==hp and fx[i].alive)
        advance(t)
        assert(not fx[i].alive)
        if i==1 then
            assert(h.hp<hp)
            hp=h.hp
            if cancel then
                w.chat(0,"-remi off")
                for _,task in ipairs(tasks) do if not task.fired then
                    assert(task.cancelled)
                    task.fn()
                end end
                break
            end
        else
            assert(h.hp==hp)
        end
    end
    advance(4)
    assert(h.hp==hp and #partner.get().dangerZones==0 and audio[1].stopped)
    for _,item in ipairs(fx) do assert(not item.alive,item.path) end
end

-- Long tails can overlap the next warning. Each audio handle belongs to its own cast.
for _,cancel in ipairs({false,true}) do
    local w,m,s,_,e = lobby({0})
    m.configureLobby({aiEnabled=false})
    assert(m.beginClimb())
    local ai = w.load("modules.spire_boss_ai")
    local h = e.getHero(0)
    w.chat(0,"-remi")
    local boss = s.activeBoss
    boss.x,boss.y,boss.hp = h.x+480,h.y,boss.maxHp*.49
    local fx,audio = capture(w)
    local first = recordCast(w,ai,s,2)
    first(4.5)
    local previous = fx[#fx]
    local second = recordCast(w,ai,s,4.5)
    assert(#audio==2 and not audio[1].stopped and not audio[2].stopped)
    assert(previous.alive and fx[#fx].alive)
    if not cancel then
        second(1.89)
        first(6.39)
        assert(not previous.alive and audio[1].stopped and fx[#fx].alive and not audio[2].stopped)
    end
    w.chat(0,"-remi off")
    first(7)
    second(7)
    assert(audio[1].stopped and audio[2].stopped and #w.errors==0)
    for _,item in ipairs(fx) do assert(not item.alive,item.path) end
end

for _,exit in ipairs({"timeout","off","kill","before_clip","after_hit"}) do
    local w,m,s,_,e = lobby({0})
    m.configureLobby({aiEnabled=false})
    assert(m.beginClimb())
    local arena = w.load("systems.arena_spawner")
    local ai = w.load("modules.spire_boss_ai")
    local n = arena.aliveCount("arena_main")
    local h = e.getHero(0)
    w.chat(0,"-remi")
    local fx,audio = capture(w)
    local boss = s.activeBoss
    boss.x,boss.y = h.x+120,h.y
    if exit=="before_clip" then
        local advance = recordCast(w,ai,s,2)
        advance(5.5)
    else
        boss.hp=boss.maxHp*.49
    end
    local advance,tasks = recordCast(w,ai,s,5.5)
    if exit=="after_hit" then advance(1.96) end
    if exit=="timeout" then
        s.elapsedSec=299.5
        m.stepSimulation(.5)
        assert(s.activeBoss.id=="U0SW" and s.bossesSpawned==1 and s.bossesKilled==0)
    elseif exit=="kill" then
        w.killUnit(boss,h)
    else
        w.chat(0,"-remi off")
        assert(arena.aliveCount("arena_main")==n and not s.activeBoss and not s.remiDefeated)
    end
    assert(not s.enemyMeta[boss])
    local settled,seen = h.hp,#fx
    for _,task in ipairs(tasks) do
        if not task.fired then
            assert(task.cancelled)
            task.fn()
        end
    end
    assert(#fx==seen and #audio==1 and audio[1].stopped and h.hp==settled and #w.errors==0)
    for _, item in ipairs(fx) do assert(not item.alive,item.path) end
end
print("PASS  Remi unlock, 10 Crimson clips, 3 hit patterns, skip, defeat, retreat, timeout and cleanup")

-- 蕾咪作为可选首领也必须进入 UI 快照（专属首领血条数据源）
do
    local w,m,s,_,e = lobby({0})
    assert(m.configureLobby({aiEnabled=false}))
    assert(m.beginClimb())
    w.chat(0,"-remi")
    local boss = s.activeBoss
    assert(boss ~= nil and s.activeBossCfg.optional == true)
    boss.hp = math.floor(boss.maxHp * 0.66)
    local snap = w.load("ui.spire_ui").getSnapshot(0)
    assert(snap.activeBossName == "红月之主·蕾咪", "Remilia boss name exposed to HUD")
    assert(snap.bossOptional == true and snap.bossHpPct == 66, "Remilia optional boss HP exposed to HUD")
    assert(snap.bossHpCur == boss.hp and snap.bossHpMax == boss.maxHp, "Remilia exact HP numbers exposed")
    assert(#w.errors == 0, w.errors[1])
end
