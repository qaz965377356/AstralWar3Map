package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local function start(players, difficulty)
    local w = makeWorld(players or {0})
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    mode.configureLobby({pid = 0, aiEnabled = false, difficulty = difficulty or 1, heroId = "H001"})
    assert(mode.beginClimb())
    return w, mode, mode.getState(), w.load("core.entity").getHero(0)
end

local tested = 0
for _, def in ipairs(require("config.spire_content_cfg").blessings) do
    if def.pool == "tactical" then
        local w, mode, state, hero = start()
        local content = w.load("config.spire_content_cfg")
        local skills, draft = w.load("modules.spire_skills"), w.load("systems.draft_system")
        local tactics = w.load("modules.spire_tactics")
        content.blessings = {def}
        state.elapsedSec = 59.5
        mode.stepSimulation(0.5)
        assert(draft.getPending(0)[1].id == def.id and draft.pick(0, 1))
        assert(skills.hasFlag(hero, def.flag))
        assert(not tactics.offer(0, function() return true end), "no duplicates")
        local st = skills.getState(hero)
        local a, b = state.roomEnemies[1], state.roomEnemies[2]
        a.x, a.y, b.x, b.y = hero.x+120, hero.y, hero.x+30, hero.y
        a.hp, a.maxHp, b.hp, b.maxHp = 5000, 5000, 5000, 5000
        local ctx = {source=hero, target=a, isSkill=true, finalAmount=100, spellCritMult=2}
        local stats = w.load("core.attr_manager").getTotal(0)
        if def.flag == "mech_chain_bolt" then
            tactics.afterHit(ctx, 1)
            assert(b.hp < 5000)
            local hp = b.hp
            tactics.afterHit(ctx, 1)
            ctx.isSecondary = true
            tactics.afterHit(ctx, 2)
            assert(b.hp == hp)
        elseif def.flag == "mech_execute" then
            assert(tactics.mult(hero, a) == 1)
            a.hp = 1000
            assert(tactics.mult(hero, a) == 1.42)
            w.load("core.entity").addTag(a, "boss")
            assert(tactics.mult(hero, a) == 1.2)
        elseif def.flag == "mech_cast_nova" then
            local speed = a.spd
            for i = 1, 3 do
                tactics.cast({unit=hero, slot="q"})
                assert((a.hp < 5000) == (i == 3))
            end
            assert(a.spd < speed)
            w.load("core.buff_manager").remove(a, "tactic_frost")
            assert(a.spd == speed)
        elseif def.flag == "mech_crit_cdr" then
            st.cooldowns.q = 5
            tactics.afterHit(ctx, 1)
            tactics.afterHit(ctx, 1)
            assert(st.cooldowns.q == 4.55)
        elseif def.flag == "mech_glass_cannon" then
            assert(stats.spellAmp >= 34 and stats.dmgPct >= 34)
            for _, card in ipairs(require("config.spire_content_cfg").blessings) do
                if card.flag == "mech_thorns_burst" then content.blessings = {card} end
            end
            assert(not tactics.offer(0, function() return true end))
        elseif def.flag == "mech_thorns_burst" then
            tactics.hurt(hero)
            assert(a.hp == 5000)
            tactics.tick(hero, 0.5)
            assert(a.hp < 5000 and stats.dmgReduce >= 6)
        elseif def.flag == "mech_auto_orb" then
            tactics.tick(hero, 2.5)
            assert(b.hp == 5000)
            tactics.tick(hero, 0.5)
            assert(a.hp == 5000 and b.hp < 5000)
        elseif def.flag == "mech_kill_siphon" then
            local speed = hero.spd
            hero.hp, st.mana = 100, 0
            w.killUnit(a, hero)
            assert(hero.hp > 100 and st.mana > 0 and hero.spd > speed)
        elseif def.flag == "mech_boss_slayer" then
            assert(tactics.mult(hero, a) == 1)
            w.load("core.entity").addTag(a, "boss_core")
            assert(tactics.mult(hero, a) == 1.26)
        elseif def.flag == "mech_mana_surge" then
            local mana = st.mana
            assert(skills.cast(hero, "q", {tx=a.x, ty=a.y}))
            assert(st.mana == mana - math.floor(w.load("config.spire_balance_cfg").heroes.H001.skills.q.mp * 0.75))
        else error(def.flag) end
        assert(mode.evolveHero(0, "H008"))
        assert(skills.hasFlag(w.load("core.entity").getHero(0), def.flag))
        assert(#w.errors == 0, w.errors[1])
        tested = tested + 1
    end
end
assert(tested == 10)

for index, def in ipairs(require("config.spire_balance_cfg").survival.events) do
    local w, mode, state, hero = start()
    state.elapsedSec, state.bossesSpawned = def.time-0.5, 4
    hero.x, hero.y = 660, 660
    mode.stepSimulation(0.5)
    local ev = assert(state.fieldEvent)
    assert(ev.def.name == def.name and state.eventIndex == index+1)
    if def.kind == "twins" then
        assert(ev.spawned == 2)
        local targets = {}
        for _, unit in ipairs(state.roomEnemies) do
            if ev.targets[unit] then targets[#targets+1] = unit end
        end
        for _, unit in ipairs(targets) do w.killUnit(unit, hero) end
    elseif def.kind == "rift" then
        local wave = mode.spawnHordeWave(9, false)
        wave[1].x = 2000
        w.killUnit(wave[1], hero)
        assert(ev.count == 0)
        for i=2,9 do
            wave[i].x, wave[i].y = 0, 0
            w.killUnit(wave[i], hero)
        end
    elseif def.kind == "altar" then
        hero.x, hero.y, hero.hp = ev.x, ev.y, 1
        mode.stepSimulation(0.5)
        assert(not ev.claimed[0])
        hero.hp = hero.maxHp
        mode.stepSimulation(0.5)
        assert(ev.offers[0] and ev.count == 0)
        mode.stepSimulation(0.5)
        hero.x = ev.x + 261
        mode.stepSimulation(0.5)
        assert(not ev.offers[0] and hero.hp == hero.maxHp)
        hero.x = ev.x + 260
        for j=1,3 do
            mode.stepSimulation(0.5)
            assert(ev.count == 0 and hero.hp == hero.maxHp)
        end
        mode.stepSimulation(0.5)
        local hp = hero.hp
        mode.stepSimulation(0.5)
        assert(hp == hero.maxHp-math.floor(hero.maxHp*.25))
        assert(ev.count == 1 and hp == hero.hp and ev.claimed[0])
        state.elapsedSec = ev.ends
        mode.stepSimulation(0.5)
    elseif def.kind == "echo" then
        for i=1,def.goal do
            hero.x = -hero.x
            w.step(2)
            if i < def.goal then w.step(2) end
        end
    else
        for i=1,50 do
            hero.x, hero.y = ev.x, ev.y
            mode.stepSimulation(0.5)
            if not state.fieldEvent then break end
        end
    end
    assert(not state.fieldEvent and state.eventsWon == 1, def.kind)
    local gold = state.stardust[0]
    w.load("modules.spire_events").tick(state, 0.5, mode.spawnHordeWave)
    assert(state.stardust[0] == gold and state.eventsWon == 1)
    mode.finishMatch("defeat")
    assert(#w.errors == 0, w.errors[1])
end

do
    local w, mode, state = start({0}, 3)
    assert(state.eliteTimer == w.load("config.spire_balance_cfg").survival.horde.eliteInterval / 2)
    state.elapsedSec = 120
    mode.stepSimulation(0.5)
    assert(state.fieldEvent)
    state.elapsedSec = 160
    mode.stepSimulation(0.5)
    assert(not state.fieldEvent and state.eventsWon == 0)
    state.elapsedSec = 240
    mode.stepSimulation(0.5)
    mode.finishMatch("defeat")
    assert(not state.fieldEvent and w.B.Effect._created == w.B.Effect._destroyed)
end

do
    local w, mode, state, hero = start()
    local bossAI, damage = w.load("modules.spire_boss_ai"), w.load("core.damage_pipeline")
    local boss = assert(mode.spawnScheduledBoss(4))
    local north = w.load("config.spire_rooms_cfg").byId.arena_main.fountains[1]
    hero.x, hero.y, hero.hp = north.x, north.y, 100
    -- 网关桩不模拟原生追击，保持封泉与回响测试处于交战距离内。
    boss.x, boss.y = hero.x + 500, hero.y
    mode.stepSimulation(0.5)
    assert(state.finalPhase == 1 and bossAI.isFountainSealed(1) and hero.hp == 100)
    local hit = {source=hero, target=boss, type="true", amount=boss.maxHp*0.45, spellCritMult=3, isSkill=true}
    damage.fire(hit)
    assert(boss.hp == math.floor(boss.maxHp*0.5))
    assert(damage.fire(hit) == 0, "same-frame follow-up must not skip cores")
    mode.stepSimulation(0.5)
    assert(state.finalPhase == 2 and not bossAI.isFountainSealed(1) and #state.bossCores == 2)
    local shield = state.bossShieldRemain
    mode.applyBossDamageGuard(boss, 100)
    assert(math.abs(shield-state.bossShieldRemain-55) < 0.01)
    for _, core in ipairs(state.bossCores) do w.killUnit(core.unit, hero) end
    w.load("core.buff_manager").remove(boss, "boss_core_stagger")
    boss.hp = boss.maxHp*0.39
    mode.stepSimulation(0.5)
    assert(state.finalPhase == 3)
    local n = #w.afterTimers
    local cast = {slot="r", unit=hero, pid=0, fromX=hero.x, fromY=hero.y}
    bossAI.onHeroCast(cast)
    bossAI.onHeroCast(cast)
    assert(#w.afterTimers == n+1, "echo has shared cooldown")
    hero.x, hero.y = 1100, 600
    boss.x, boss.y = hero.x - 500, hero.y
    local hp = hero.hp
    w.step(2)
    assert(hero.hp == hp, "dodge at old position")
    boss.hp = boss.maxHp*0.14
    w.step(0.5)
    assert(state.finalPhase == 4)
    w.step(2)
    assert(hero.hp < hp, "standing still takes a hit")
    mode.finishMatch("defeat")
    assert(not bossAI.getActiveState() and #w.errors == 0, w.errors[1])
end

-- 同一份旧档跨局读回。结算幂等，失败分片不能破坏上次成功提交。
do
    local w, mode, st, hero = start()
    local archive, journal = w.load("core.archive"), w.load("modules.spire_journal")
    local old = archive.encode({clears=7}, {clears={type="int",default=0}}, 1)
    w.serverStore["0:astral_spire"] = old
    archive.loadAll()
    assert(archive.get(0,"clears") == 7 and archive.get(0,"book") == "")
    st.eventsWon, st.resonance[0].best = 5, 167
    assert(w.load("modules.spire_synergy").grantRelic(0,"r_dual_5"))
    mode.finishMatch("victory")
    mode.finishMatch("victory")
    archive.loadAll()
    local rec = archive.getAll(0)
    assert(rec.clears == 8 and rec.streak == 167 and rec.wins:sub(1,2) == "01")
    assert(rec.badges == 15 and rec.book:sub(35,35) == "1")
    assert(#journal.pages(rec) == 10)
    local save = w.B.Archive.saveServer
    archive.set(0,"streak",555)
    w.B.Archive.saveServer = function(p,key,value)
        if key:match("_2$") then return false end
        return save(p,key,value)
    end
    assert(not archive.save(0))
    archive.loadAll()
    assert(archive.get(0,"streak")==167)
    w.B.Archive.saveServer = save
    archive.set(0,"streak",555)
    assert(archive.save(0))
    archive.loadAll()
    assert(archive.get(0,"streak")==555)
end

do
    local w, mode, state, hero = start({0,1})
    local archive = w.load("core.archive")
    w.killUnit(hero, state.roomEnemies[1])
    assert(mode.evolveHero(0,"H007"))
    w.leaves[1](1)
    mode.finishMatch("victory")
    assert(archive.get(0,"badges")==0, "leaving cannot grant solo title")
    assert(archive.get(0,"wins"):sub(7,8)=="01")
end

do
    local w, mode, state = start()
    local archive = w.load("core.archive")
    for _, relic in ipairs(w.load("config.spire_content_cfg").relics) do
        assert(w.load("modules.spire_synergy").grantRelic(0, relic.id))
    end
    mode.finishMatch("defeat")
    assert(archive.get(0,"badges")==16 and archive.get(0,"clears")==0)
    assert(archive.get(0,"book")==string.rep("1",35))
end
print("PASS  survival tactics, events, final boss, journal and failed shard recovery")
