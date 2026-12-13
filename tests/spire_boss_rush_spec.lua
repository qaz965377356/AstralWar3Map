package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local function lobby(players)
    local w = makeWorld(players)
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    mode.configureLobby({pid=0, aiEnabled=false, difficulty=1, heroId="H001"})
    local function chat(pid, text)
        for _,c in ipairs(w.chats) do if c.prefix == "-" then c.fn(pid,text) end end
    end
    return w, mode, mode.getState(), w.sync.spire_boss_now, chat
end

-- 不经过任何五分钟节点，四次挑战沿用正常的首领生命、击杀奖励、终焉护盾和结算流程。
do
    local w,mode,s,call,chat = lobby({0})
    call(0,"1")
    chat(0,"-boss")
    assert(s.bossesSpawned == 0 and not s.activeBoss)
    assert(mode.beginClimb())
    local hero = w.load("core.entity").getHero(0)
    local cfg = w.load("config.spire_balance_cfg")
    local balance = cfg.survival
    local ui = w.load("ui.spire_ui")
    for _,bad in ipairs({"","0","-1","2","1.0","4","99","1a"}) do call(0,bad) end
    chat(0,"-boss 4")
    assert(s.bossesSpawned == 0)
    for index,def in ipairs(balance.bossSchedule) do
        mode.stepSimulation(1.5)
        local time, event = s.elapsedSec, s.eventIndex
        if index % 2 == 1 then call(0,tostring(index)) else chat(0,"-boss") end
        local boss = assert(s.activeBoss)
        assert(s.bossesSpawned == index and s.bossesKilled == index-1)
        assert(s.activeBossCfg.name == def.name and boss.maxHp == math.floor(def.hp*cfg.getPartyScale(1,false).hp))
        assert(s.elapsedSec == time and s.eventIndex == event and s.maxReachedFloor == 1)
        call(0,tostring(index+1))
        chat(0,"-boss")
        assert(s.activeBoss == boss and s.bossesSpawned == index)
        if def.isFinal then
            assert(mode.applyBossDamageGuard(boss,boss.maxHp*2) < boss.maxHp and s.bossShieldRemain > 0)
        end
        w.killUnit(boss,hero)
        call(0,tostring(index))
        assert(not s.activeBoss and s.bossesKilled == index)
        if not def.isFinal then
            assert(not s.victoryCleared)
            assert(ui.getSnapshot(0).nextBossSec == math.ceil(balance.bossSchedule[index+1].time-time))
        end
    end
    assert(s.victoryCleared and s.matchOutcome == "victory" and s.elapsedSec == 6)
    local shards = s.matchShards
    call(0,"5")
    chat(0,"-boss")
    assert(s.matchShards == shards and not s.activeBoss and #w.errors == 0)
end

-- 队长移交、失败重试、定时和主动同帧、过期消息。
do
    local w,mode,s,call,chat = lobby({0,1})
    assert(mode.beginClimb())
    call(1,"1")
    chat(1,"-boss")
    assert(not s.activeBoss)
    for _,fn in ipairs(w.leaves) do fn(0) end
    assert(s.leaderPid == 1)
    call(0,"1")
    assert(not s.activeBoss)
    local spawn = mode.spawnScheduledBoss
    mode.spawnScheduledBoss = function() return nil end
    call(1,"1")
    assert(s.bossesSpawned == 0)
    mode.spawnScheduledBoss = spawn
    s.elapsedSec = 299.5
    call(1,"1")
    local first = assert(s.activeBoss)
    mode.stepSimulation(0.5)
    assert(s.activeBoss == first and s.bossesSpawned == 1)
    w.killUnit(first,w.load("core.entity").getHero(1))
    call(1,"1")
    assert(not s.activeBoss)
    s.elapsedSec = 599.5
    mode.stepSimulation(0.5)
    local second = assert(s.activeBoss)
    call(1,"2")
    assert(s.bossesSpawned == 2 and s.activeBoss == second and #w.errors == 0)
    mode.finishMatch("defeat")
end
-- 边角挑战、阻挡重试、原生追击与异地控制。测试桩只记录指令，不模拟寻路。
do
    local w, mode, s, call = lobby({0,1})
    local orders = {}
    w.B.Unit.issueAttackTarget = function(u, target)
        orders[#orders+1] = {unit=u, target=target}
    end
    assert(mode.beginClimb())
    local entity, team = w.load("core.entity"), w.load("core.team")
    local h0, h1 = entity.getHero(0), entity.getHero(1)
    local ai = w.load("modules.spire_boss_ai")
    h0.x, h0.y, h1.x, h1.y = 2480, 2480, -1900, -1900
    w.B.Unit.canStandAt = function() return false end
    call(0,"1")
    assert(not s.activeBoss and s.bossesSpawned == 0)
    w.B.Unit.canStandAt = function(x,y) return x < 2200 and y < 2200 end
    call(0,"1")
    local first = assert(s.activeBoss)
    local d2 = (first.x-h0.x)^2 + (first.y-h0.y)^2
    assert(d2 >= 480^2 and d2 <= 850^2 and first.x < 2200 and first.y < 2200)
    assert(first.owner == 11 and team.areAllies(11,12) and team.areEnemies(11,0))
    assert(first.guardRemoved and not first.attackMoved and orders[1].target == h0)
    assert(not ai.triggerCharge(h1.x,h1.y))
    w.killUnit(first,h0)
    call(0,"2")
    local boss, c = assert(s.activeBoss), ai.getActiveState()
    assert(orders[#orders].unit == boss and orders[#orders].target == h0)
    local buffs = w.load("core.buff_manager")
    buffs.apply(boss, {key="hawke_vuln", duration=5, data={tauntBy=h1}})
    ai.tick(.5,s)
    assert(orders[#orders].target == h1, "honor taunt while pursuing")
    buffs.remove(boss,"hawke_vuln")
    ai.tick(.5,s)
    assert(orders[#orders].target == h0)
    local n = #orders
    ai.tick(.5,s)
    assert(#orders == n, "do not interrupt attack windup")
    h0.x, h0.y = -1800, -1700
    local shock, special = c.shockTimer, c.specialTimer
    ai.tick(16,s)
    assert(c.shockTimer == shock and c.specialTimer == special and not c.share and #c.prisons == 0)
    assert(not ai.triggerFrostShare(h0) and not ai.triggerIcePrison(h1))
    assert(#orders > n and not h0.paused and not h1.paused)
    h1.x, h1.y = boss.x - 150, boss.y
    c.specialTimer = 15
    ai.tick(.5,s)
    assert(orders[#orders].target == h1 and #c.prisons == 0, "no remote rescuer for ice prison")
    h0.x, h0.y = boss.x - 200, boss.y
    c.specialTimer = 15
    ai.tick(.5,s)
    assert(#c.prisons == 1, "nearby party can rescue")
    h1.hp = 0
    ai.tick(.5,s)
    assert(orders[#orders].target == h0, "retarget a surviving human")
    local count = #orders
    boss.paused = true
    ai.tick(3,s)
    assert(#orders == count)
    boss.paused = false
    ai.tick(.5,s)
    assert(#orders == count+1 and #w.errors == 0)
    mode.finishMatch("defeat")
end
print("PASS  boss rush, victory, leader transfer, schedule, stale clicks, pursuit and cast range")
