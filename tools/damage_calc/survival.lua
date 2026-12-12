-- Deterministic progression and stationary boss benchmark. No engine pathing, mob attacks or input latency.
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local makeWorld = dofile("tests/spire_world_fixture.lua")
local Balance = require "config.spire_balance_cfg"

local function simulate(id, difficulty, humans, ai, kpm)
    local pids = {}
    for pid=0,humans-1 do pids[#pids+1] = pid end
    local w = makeWorld(pids)
    w.load("modules.main").start()
    local mode, entity = w.load("modes.astral_spire"), w.load("core.entity")
    local match, damage = w.load("core.match_state"), w.load("core.damage_pipeline")
    local skills, equip = w.load("modules.spire_skills"), w.load("modules.spire_equip")
    local draft, attr = w.load("systems.draft_system"), w.load("core.attr_manager")
    local attack, gear = {}, {}
    for _, pid in ipairs(pids) do
        mode.configureLobby({pid=pid, heroId=id, difficulty=difficulty, aiEnabled=ai})
        attack[pid], gear[pid] = 0, 0
    end
    assert(mode.beginClimb())
    local s = mode.getState()
    local function grow(pid)
        local hero = entity.getHero(pid)
        if not w.B.Unit.isAlive(hero) then return end
        if draft.getPending(pid) then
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
        for _, slot in ipairs({"r","q","w","e"}) do
            if skills.cast(h, slot, {tx=target.x, ty=target.y, enemies={target}}) then break end
        end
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
        credit = credit + kpm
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
            local stats = attr.getTotal(0)
            local cfg = s.activeBossCfg
            local heavy = damage.applyMagicResist(math.floor(cfg.atk*cfg.shockMult)
                * (1-(stats.dmgReduce or 0)/100), stats.magRes)
            local row = {minute=math.floor(s.elapsedSec/60), start=s.elapsedSec, hp=cfg.hp,
                level=skills.getState(h).level, kills=s.evoKills[0], gear=gear[0],
                evolutions=s.evoStage[0], heavy=heavy/h.maxHp*100, tactics=s.tacticsPicked[0]}
            rows[#rows+1] = row
        end
        if boss then
            for _,pid in ipairs(pids) do
                local target = boss
                for _, core in ipairs(s.bossCores) do
                    if w.B.Unit.isAlive(core.unit) then target = core.unit break end
                end
                fight(pid, target)
            end
        end
        if rows[#rows] and s.bossesKilled >= #rows and not rows[#rows].seconds then
            rows[#rows].seconds = s.elapsedSec-rows[#rows].start+0.5
        end
        if match.isOver() then break end
    end
    assert(#w.errors == 0, w.errors[1])
    return rows, match.getResult() or "timeout"
end

if ... == "module" then return simulate end
local hero, diff, count, ai, rate = ...
local heroes = hero == "all" and Balance.heroOrder or {hero}
print("Scripted KPM (team), auto-spend, keep hero, first card, stationary bosses. No mob attacks or pathing.")
print("Hero N Players AI KPM Minute Kills Level Gear/60 Evo Tactics BossHP Shock% TTK(s)")
for _, id in ipairs(heroes) do
    assert(Balance.heroes[id], "unknown hero")
    local rows, result = simulate(id, tonumber(diff), tonumber(count), ai == "1", tonumber(rate))
    for _, row in ipairs(rows) do
        print(string.format("%s %s %s %s %s %d %d %d %d %d %d %d %.1f %s", id, diff, count,
            count == "1" and ai or "0", rate, row.minute, row.kills, row.level, row.gear, row.evolutions,
            row.tactics, row.hp, row.heavy, row.seconds or "unfinished"))
    end
    print(id, result)
end
