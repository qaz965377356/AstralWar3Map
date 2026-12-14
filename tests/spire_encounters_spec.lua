package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")

local function start(users, aiEnabled)
    local w = makeWorld(users or {0})
    w.B.Unit.setScale = function(u,x,y,z)
        assert(x == y and y == z)
        u.scale = x
    end
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    mode.configureLobby({pid=0, heroId="H001", difficulty=1, aiEnabled=aiEnabled == true})
    if users then mode.configureLobby({pid=1, heroId="H004"}) end
    assert(mode.beginClimb())
    local hero = w.load("core.entity").getHero(0)
    hero.x, hero.y = 0, 0
    return w, mode, hero, w.load("modules.spire_boss_ai")
end

do
    local w, mode = start()
    local entity, state = w.load("core.entity"), mode.getState()
    local models, count = {}, 0
    for _, sec in ipairs({10, 400, 900}) do
        state.elapsedSec = sec
        local waveSize = sec == 10 and 8 or 7
        local wave = mode.spawnHordeWave(waveSize, false)
        local roles, seen = {}, {}
        assert(#wave == waveSize)
        for _, u in ipairs(wave) do
            assert(not seen[u.id] and u.guardRemoved and u.attackMoved)
            seen[u.id] = true
            if not models[u.id] then models[u.id], count = true, count + 1 end
            for _, role in ipairs({"melee","ranged","guard","hunter"}) do
                if entity.hasTag(u,role) then roles[role] = u end
            end
        end
        assert(roles.guard.maxHp > roles.melee.maxHp and roles.ranged.maxHp < roles.melee.maxHp)
        assert(roles.hunter.spd > roles.melee.spd and roles.guard.spd < roles.melee.spd)
        assert(roles.guard.scale > roles.hunter.scale)
    end
    assert(count == 15 and models.nWeb, "first act includes the web scout")
    local bosses = {}
    for i=1,4 do
        local b = assert(mode.spawnScheduledBoss(i))
        assert(not bosses[b.id] and b.scale > 1.3)
        bosses[b.id] = true
    end
    assert(bosses.U0SW and bosses.U0FR and bosses.Nplh and bosses.Udre)
    assert(#w.errors == 0)
end

-- 直线交叠区只能吃到一次重击，横移可以躲避；预警中结束战斗不留下伤害。
for _, action in ipairs({"stand","dodge","cancel"}) do
    local w, mode, hero, ai = start()
    local boss = mode.spawnScheduledBoss(1)
    boss.x, boss.y = -500, 0
    local expected = ai.previewHeavyHit(hero)
    local hp = hero.hp
    w.step(1.6)
    assert(hero.hp == hp)
    hero.x = 115
    if action == "dodge" then hero.y = 240 end
    if action == "cancel" then ai.clear() end
    w.step(2)
    if action == "stand" then
        assert(expected > hp*0.1 and expected <= hp*0.46)
        assert(math.abs(hp-hero.hp-expected) < 1, "one hit per cast")
    else
        assert(hero.hp == hp)
    end
    assert(#w.errors == 0, w.errors[1])
end

do
    local w, mode, hero, ai = start()
    mode.spawnScheduledBoss(2)
    local hp = hero.hp
    ai.triggerFrostShare(hero)
    hero.y = 450
    w.step(2.45)
    assert(hero.hp == hp and not hero.paused, "lone player can leave the ice ring")
    assert(#w.errors == 0)
end

do
    local w, mode, hero, ai = start({0,1})
    mode.spawnScheduledBoss(2)
    ai.triggerFrostShare(hero)
    hero.x = 430
    w.step(0.5)
    assert(ai.getActiveState().share.fx.x == 430, "share visual follows the target")
    assert(ai.triggerIcePrison(hero) and hero.paused)
    local prison = ai.getActiveState().prisons[1].unit
    ai.clear()
    assert(not hero.paused and prison.removed and not w.load("core.entity").get(prison))
    assert(#w.errors == 0)
end

do
    local w, mode, hero, ai = start(nil, true)
    mode.spawnScheduledBoss(2)
    local partner = w.load("modules.spire_ai_partner")
    local targets
    partner.step = function(_, opts) targets = opts.enemies end
    ai.triggerIcePrison(hero)
    local prison = ai.getActiveState().prisons[1].unit
    mode.stepSimulation(0.5)
    assert(#targets == 1 and targets[1] == prison)
    w.killUnit(prison, partner.getUnit())
    mode.stepSimulation(0.5)
    assert(not hero.paused and targets == mode.getState().roomEnemies)
end

-- 半血后十字旋转，原来的斜向安全区转为危险区。
for _, low in ipairs({false,true}) do
    local w, mode, hero = start()
    local b = mode.spawnScheduledBoss(3)
    if low then b.hp = b.maxHp * 0.45 end
    local hp = hero.hp
    w.step(2)
    hero.x, hero.y = 205, 205
    w.step(1.9)
    assert((hero.hp < hp) == low and #w.errors == 0)
end

do
    local w, mode, hero = start()
    local syn = w.load("modules.spire_synergy")
    local bus, events = w.load("core.event_bus"), {}
    bus.on("ON_SYNERGY_PROC", function(e) events[#events+1] = e end, 0)
    assert(not syn.grantRelic(0, "missing"))
    assert(syn.grantRelic(0, "r_dual_1"))
    for _, tag in ipairs({"thunder","flame","arcane","frost","blood"}) do
        for i=1,6 do assert(syn.grantRelic(0,"r_"..tag.."_"..i)) end
        assert(syn.getActiveTiers(0)[tag] == 6 and syn.getActiveTiers(1)[tag] == 0)
    end
    local target = mode.getState().roomEnemies[1]
    target.x, target.y, target.hp, target.maxHp = 80, 30, 50000, 50000
    local function cast(slot, ai)
        bus.emit("ON_SPELL_CAST", {unit=hero, pid=0, slot=slot, isAI=ai, tx=110, ty=0})
    end
    cast("d")
    cast("q", true)
    cast("q")
    assert(#events == 0)
    cast("w")
    assert(#events == 3 and events[2].synergy == "thunder" and events[2].tx == target.x)
    assert(events[3].textOffset > events[2].textOffset and target.hp < 50000)
    cast("e")
    assert(events[4].synergy == "frost" and events[4].tx == hero.x and target.paused)
    assert(syn.tryCheatDeath(0, hero) and not syn.tryCheatDeath(0, hero))
    assert(events[5].cheatDeath)
    local labels = {}
    for _, f in ipairs(w.B.Effect._floats) do labels[f.txt] = true end
    for _, name in ipairs({"天雷","烈焰爆震","奥术齐射","寒霜新星","嗜血复生"}) do
        assert(labels[name.." · 6件"], name)
    end
    assert(#w.errors == 0, w.errors[1])
end
print("PASS  scheduled boss patterns, horde roles, synergy counters and impact feedback")
