-- Optional driver for survival.lua. Use the map's native-hit callbacks, skill
-- casts, shields, drafts, attack intervals, drops and death events. Movement is
-- straight-line, with no collision or evasion. All enemies get a melee attack
-- at 120 units every 1.5 s. This is a deterministic stress test, not a replay.
return function(w, pids, metrics)
    local unit, dt = w.B.Unit, 0.5
    local watchers, eventAmount = {}, nil
    w.B.onUnitDamaged = function(u, fn)
        watchers[u] = fn
        return function() watchers[u] = nil end
    end
    unit.setEventDamage = function(amount)
        if eventAmount == nil then return false end
        eventAmount = amount
        return true
    end
    unit.heal = function(u, amount) u.hp = math.min(u.maxHp, u.hp + amount) end
    unit.issueAttackTarget = function(u, target)
        u.attackTarget, u.moveTarget = target, nil
    end
    unit.issueMove = function(u, x, y)
        u.moveTarget, u.attackTarget = { x=x, y=y }, nil
    end

    local balance = w.load("config.spire_balance_cfg")
    local entity = w.load("core.entity")
    local buffs = w.load("core.buff_manager")
    local match = w.load("core.match_state")
    local skills = w.load("modules.spire_skills")
    local partner = w.load("modules.spire_ai_partner")

    local function attack(source, target, period)
        source.nextSwing = (source.nextSwing or dt) - dt
        while source.nextSwing <= 0 and unit.isAlive(target) and not match.isOver() do
            source.nextSwing = source.nextSwing + period
            eventAmount = source.dmg
            if watchers[target] then watchers[target](eventAmount, source, target) end
            if target == entity.getHero(0) then metrics.taken = metrics.taken + eventAmount end
            unit.damage(source, target, eventAmount)
            eventAmount = nil
        end
    end

    local function nearest(u, candidates)
        local selected, best
        for _, target in ipairs(candidates) do
            if unit.isAlive(target) then
                local d2 = (target.x - u.x)^2 + (target.y - u.y)^2
                if not best or d2 < best then selected, best = target, d2 end
            end
        end
        return selected
    end

    local function approach(u, target, reach)
        local dx, dy = target.x - u.x, target.y - u.y
        local d = math.sqrt(dx*dx + dy*dy)
        unit.setFacing(u, math.deg(math.atan(dy, dx)))
        if d <= reach then return true end
        local step = math.min(u.spd * dt, d - reach * 0.8)
        unit.setXYKeepOrder(u, u.x + dx * step / d, u.y + dy * step / d)
        return d - step <= reach
    end

    local function fight(pid, target, enemies, allies)
        local h = entity.getHero(pid)
        if not target or not unit.isAlive(h) or buffs.isPaused(h) or skills.isBeaming(h) then return end
        local cfg = balance.heroes[skills.getState(h).heroId]
        local reach = cfg.combatStyle == "melee" and 150 or 420
        if not approach(h, target, reach) then return end
        local denied = false
        local order = { "r", cfg.combo.opener, cfg.combo.finisher }
        for _, slot in ipairs({"q", "w", "e"}) do
            if slot ~= cfg.combo.opener and slot ~= cfg.combo.finisher then order[#order + 1] = slot end
        end
        for _, slot in ipairs(order) do
            local ok, why = skills.cast(h, slot, { tx=target.x, ty=target.y, enemies=enemies, allies=allies })
            if ok then
                denied = false
                if pid == 0 then metrics.casts = metrics.casts + 1 end
                break
            end
            denied = denied or why == "low_mana"
        end
        if denied and pid == 0 then metrics.manaDenied = metrics.manaDenied + 1 end
        if not skills.isBeaming(h) and (target.x - h.x)^2 + (target.y - h.y)^2 <= reach^2 then
            attack(h, target, skills.getCombatReadout(h).finalInterval)
        end
    end

    return function(s)
        local allies, enemies, cores = {}, {}, {}
        for _, pid in ipairs(pids) do allies[#allies + 1] = entity.getHero(pid) end
        local ai = partner.getUnit()
        if unit.isAlive(ai) then allies[#allies + 1] = ai end
        -- Keep a stable target list as death events remove entries from roomEnemies.
        for _, u in ipairs(s.roomEnemies) do enemies[#enemies + 1] = u end
        for _, core in ipairs(s.bossCores) do
            if unit.isAlive(core.unit) then
                cores[#cores + 1] = core.unit
                enemies[#enemies + 1] = core.unit
            end
        end
        for _, pid in ipairs(pids) do
            local h = entity.getHero(pid)
            if unit.isAlive(h) and not match.isOver() then
                local target = nearest(h, cores) or s.activeBoss or nearest(h, enemies)
                fight(pid, target, enemies, allies)
            end
        end
        -- AIPartner.step chooses and casts spells. This driver only executes
        -- the outstanding movement or basic-attack order at the unit's speed.
        if not match.isOver() and unit.isAlive(ai) and not buffs.isPaused(ai) and not skills.isBeaming(ai) then
            if ai.moveTarget then
                if approach(ai, ai.moveTarget, 10) then ai.moveTarget = nil end
            elseif unit.isAlive(ai.attackTarget) then
                local cfg = balance.heroes[skills.getState(ai).heroId]
                if approach(ai, ai.attackTarget, cfg.combatStyle == "melee" and 150 or 420) then
                    attack(ai, ai.attackTarget, skills.getCombatReadout(ai).finalInterval)
                end
            end
        end
        for _, u in ipairs(enemies) do
            if match.isOver() then break end
            if unit.isAlive(u) and s.enemyMeta[u] and not buffs.isPaused(u) then
                local target = unit.isAlive(u.attackTarget) and u.attackTarget or nearest(u, allies)
                if target and approach(u, target, 120) then attack(u, target, 1.5) end
            end
        end
    end
end
