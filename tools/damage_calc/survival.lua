-- lua tools/damage_calc/survival.lua H013 1 1 0 90
-- Replace team kills/min with "combat" to simulate both sides without scripted kills.
-- Neither profile simulates Warcraft pathing, collisions, animations or input latency.
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local Balance = require "config.spire_balance_cfg"

local function simulate(id, difficulty, humans, ai, kpm)
    local combat = kpm == "combat"
    local pids = {}
    for pid=0,humans-1 do pids[#pids+1] = pid end
    local w = makeWorld(pids)
    -- The shared fixture ignores a false callback return. Match XG.Timer.every
    -- here so finished skill timelines stop running during long simulations.
    local every = w.B.Timer.every
    w.B.Timer.every = function(interval, fn)
        local timer
        timer = every(interval, function()
            if fn() == false then timer.cancel() end
        end)
        return timer
    end
    local metrics = { taken = 0, minMana = math.huge, manaDenied = 0, emptyTicks = 0, peakFx = 0, casts = 0 }
    local drive = combat and dofile("tools/damage_calc/survival_combat.lua")(w, pids, metrics)
    w.load("modules.main").start()
    local mode, entity = w.load("modes.astral_spire"), w.load("core.entity")
    local match, damage = w.load("core.match_state"), w.load("core.damage_pipeline")
    local skills, equip = w.load("modules.spire_skills"), w.load("modules.spire_equip")
    local draft = w.load("systems.draft_system")
    local attack, gear = {}, {}
    for _, pid in ipairs(pids) do
        local clears = Balance.heroes[id].requiresClears
        if clears then w.load("core.archive").set(pid, "clears", clears) end
        assert(mode.configureLobby({pid=pid, heroId=id, difficulty=difficulty, aiEnabled=ai}))
        attack[pid], gear[pid] = 0, 0
    end
    assert(mode.beginClimb())
    local s = mode.getState()
    assert(skills.getState(entity.getHero(0)).heroId == id, "requested hero not in play")
    local events = w.load("core.event_bus")
    events.on("ON_UNIT_KILL", function()
        if not metrics.threshold and s.evoKills[0] >= Balance.getNextEvolutionKills(0) then
            metrics.threshold = s.elapsedSec
        end
    end, 0)
    events.on("ON_DAMAGE_POST", function(ctx)
        if ctx.target == entity.getHero(0) then
            metrics.taken = metrics.taken + (ctx.finalAmount or 0)
        end
    end, 0)
    -- Half-second snapshots of live handles plus timed effects in the fixture.
    local nextFx, expires = 1, {}
    local function sample(tick)
        local state = skills.getState(entity.getHero(0))
        if state then
            metrics.minMana = math.min(metrics.minMana, state.mana)
            if state.mana <= 0 then metrics.emptyTicks = metrics.emptyTicks + 1 end
        end
        local now, fx = tick * 0.5, w.B.Effect
        for i = #expires, 1, -1 do
            if expires[i] <= now then table.remove(expires, i) end
        end
        for i = nextFx, #fx._timed do
            expires[#expires + 1] = now + (fx._timed[i].dur or 0)
        end
        nextFx = #fx._timed + 1
        metrics.peakFx = math.max(metrics.peakFx, fx._active + #expires)
    end
    local function grow(pid)
        local hero = entity.getHero(pid)
        if not w.B.Unit.isAlive(hero) then return end
        local pending = draft.getPending(pid)
        if pending then
            if pid == 0 and not metrics.firstChoice and pending[1] and pending[1].heroId then
                metrics.firstChoice, metrics.firstKills = s.elapsedSec, s.evoKills[pid]
                metrics.choices = {}
                for i, card in ipairs(pending) do metrics.choices[i] = card.heroId end
            end
            if not draft.skip(pid) then assert(draft.pick(pid, 1)) end
        end
        for _, slot in ipairs({"r","q","w","e"}) do
            while skills.upgradeSkill(hero, slot) do end
        end
        while gear[pid] < #equip.SLOTS * equip.MAX_LEVEL do
            local slot = equip.SLOTS[gear[pid] % #equip.SLOTS + 1]
            if not mode.buyOrUpgradeEquip(pid, slot) then break end
            gear[pid] = gear[pid]+1
        end
    end
    local function fight(pid, target)
        local h = entity.getHero(pid)
        if not w.B.Unit.isAlive(h) or not w.B.Unit.isAlive(target) then return end
        h.x, h.y = target.x-140, target.y
        if skills.isBeaming(h) then return end
        local denied = false
        for _, slot in ipairs({"r","q","w","e"}) do
            local ok, why = skills.cast(h, slot, {tx=target.x, ty=target.y, enemies={target}})
            if ok then
                denied = false
                if pid == 0 then metrics.casts = metrics.casts + 1 end
                break
            end
            denied = denied or why == "low_mana"
        end
        if pid == 0 and denied then metrics.manaDenied = metrics.manaDenied + 1 end
        attack[pid] = attack[pid]+0.5
        local interval = skills.getCombatReadout(h).finalInterval
        while attack[pid] >= interval and w.B.Unit.isAlive(target) and not match.isOver() do
            attack[pid] = attack[pid]-interval
            damage.fire({source=h, target=target, amount=h.dmg, type="physical", skipPipelineSpellAmp=true})
        end
    end

    local credit, rows, previous = 0, {}, nil
    for tick=1,3000 do
        w.step(0.5)
        local prior = rows[#rows]
        if prior and s.bossesKilled >= #rows and not prior.seconds then
            prior.seconds = math.max(0.5, s.elapsedSec-prior.start)
        end
        assert(#w.errors == 0, w.errors[1])
        if match.isOver() then break end
        if not combat then credit = credit + kpm end
        while credit >= 120 do
            credit = credit - 120
            local target
            for _, u in ipairs(s.roomEnemies) do
                if u ~= s.activeBoss and w.B.Unit.isAlive(u) then target = u break end
            end
            if target then w.killUnit(target, entity.getHero(pids[(tick % humans)+1])) end
        end
        for _, pid in ipairs(pids) do grow(pid) end
        local boss = s.activeBoss
        if boss and boss ~= previous then
            previous = boss
            local h = entity.getHero(0)
            local cfg = s.activeBossCfg
            -- 各战未规避的重击（冰环未分摊、终焉狂暴），不计临时护盾。
            local heavy = w.load("modules.spire_boss_ai").previewHeavyHit(h)
            local row = {minute=math.floor(s.elapsedSec/60), start=s.elapsedSec, hp=cfg.hp,
                level=skills.getState(h).level, kills=s.evoKills[0], gear=gear[0],
                evolutions=s.evoStage[0], heavy=heavy/h.maxHp*100, tactics=s.tacticsPicked[0]}
            rows[#rows+1] = row
        end
        if combat then
            drive(s)
        elseif boss then
            for _,pid in ipairs(pids) do
                local target = boss
                for _, core in ipairs(s.bossCores) do
                    if w.B.Unit.isAlive(core.unit) then target = core.unit break end
                end
                fight(pid, target)
            end
        end
        sample(tick)
        if rows[#rows] and s.bossesKilled >= #rows and not rows[#rows].seconds then
            rows[#rows].seconds = s.elapsedSec-rows[#rows].start+0.5
        end
        if match.isOver() then break end
    end
    assert(#w.errors == 0, w.errors[1])
    metrics.elapsed, metrics.kills = s.elapsedSec, s.evoKills[0]
    return rows, match.getResult() or "timeout", metrics
end

if ... == "module" then return simulate end
local hero, diff, count, ai, rate = ...
local heroes = hero == "all" and Balance.heroOrder or {hero}
print(rate == "combat" and "Simulated movement and attacks, no forced kills or pathing."
    or "Scripted KPM (team), stationary bosses. No mob attacks or pathing.")
print("Auto-spend, keep hero, first card. P0 metrics, arena effects sampled every 0.5 s.")
print("Hero N Players AI KPM Minute Kills Level Gear/60 Evo Tactics BossHP Shock% TTK(s)")
for _, id in ipairs(heroes) do
    assert(Balance.heroes[id], "unknown hero")
    local rows, result, metrics = simulate(id, tonumber(diff), tonumber(count), ai == "1", tonumber(rate) or rate)
    for _, row in ipairs(rows) do
        print(string.format("%s %s %s %s %s %d %d %d %d %d %d %d %.1f %s", id, diff, count,
            count == "1" and ai or "0", rate, row.minute, row.kills, row.level, row.gear, row.evolutions,
            row.tactics, row.hp, row.heavy, row.seconds or "unfinished"))
    end
    print(string.format("%s %s elapsed=%s kills=%s threshold=%s firstOffer=%ss@%s choices=%s incoming=%.1f minMP=%.1f zeroMPTicks=%d lowMPTicks=%d casts=%d peakFx=%d",
        id, result, metrics.elapsed, metrics.kills, metrics.threshold or "-", metrics.firstChoice or "-", metrics.firstKills or "-",
        table.concat(metrics.choices or {}, ","), metrics.taken, metrics.minMana, metrics.emptyTicks,
        metrics.manaDenied, metrics.casts, metrics.peakFx))
end
