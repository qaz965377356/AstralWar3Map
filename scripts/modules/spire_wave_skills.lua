-- 鸦翎、弥萝、杀生丸、琴里、天狐、蕾咪、瑟蕾娅与听澜共用 SpireSkills 的施法校验、选敌、位移、数值与冷却。
-- 以下只负责判定与时序。ON_WAVE_STEP 只携带表现快照，不能反过来决定命中。
local Bridge = require "bridge.engine_bridge"
local EventBus = require "core.event_bus"
local Entity = require "core.entity"
local Damage = require "core.damage_pipeline"
local Attr = require "core.attr_manager"
local Buffs = require "core.buff_manager"
local Match = require "core.match_state"
local Balance = require "config.spire_balance_cfg"

local Rain = require "modules.spire_tinglan"

local Wave = { fillRainSpec = Rain.fill }
local api

function Wave.bind(helpers)
    api = helpers
end

function Wave.handles(id)
    return id == "H013" or id == "H014" or id == "H015" or id == "H016" or id == "H017" or id == "H018" or id == "H019" or id == "H020"
end

local function emit(st, slot, phase, info)
    local ev = info or {}
    if ev.points then
        local copy = {}
        for i = 1, #ev.points do
            local p = ev.points[i]
            copy[i] = { x = p.x, y = p.y }
        end
        ev.points = copy
    end
    ev.unit, ev.pid, ev.heroId, ev.isAI = st.unit, st.pid, st.heroId, st.isAI
    ev.slot, ev.phase = slot, phase
    EventBus.emit("ON_WAVE_STEP", ev)
end

local function valid(st)
    return api.skills.getState(st.unit) == st and Bridge.Unit.isAlive(st.unit) and not Match.isOver()
end

-- 击杀回调可能在 Damage.fire 返回前结束对局，或让同一单位当场复活。
local function current(c)
    return c.jobs == c.st.waveJobs and not c.cancelled and valid(c.st)
end

local function progress(st)
    st.waveProgress = st.waveProgress or {}
    return st.waveProgress
end

-- 星痕只保存在施法者自己的状态里，按目标记录层数与剩余时间，不污染他人叠加。
local STAR_AMP = .07
local STAR_MAX = 3
local STAR_DUR = 6

local function starStacks(st, u)
    local m = st.starMarks and st.starMarks[u]
    if m and m.left > 0 then return m.stacks end
    return 0
end

local function starBest(st)
    local best = 0
    if st.starMarks then
        for u, m in pairs(st.starMarks) do
            if m.left > 0 and m.stacks > best and Bridge.Unit.isAlive(u) then best = m.stacks end
        end
    end
    return best
end

local function addStar(st, hits, n)
    if not hits or #hits == 0 then return end
    st.starMarks = st.starMarks or {}
    for i = 1, #hits do
        local u = hits[i]
        local cur = starStacks(st, u)
        st.starMarks[u] = { stacks = math.min(STAR_MAX, cur + (n or 1)), left = STAR_DUR }
    end
    st.starBest = starBest(st)
    api.skills.syncHeroSpec(st.unit)
end

local function selfAmount(st, fraction)
    local scale = st.isAI and Balance.heroes[st.heroId].aiScale.healPower or 1
    return math.floor(Bridge.Unit.getMaxHp(st.unit) * fraction * scale)
end

local function heal(st, fraction)
    local hp = Bridge.Unit.getHp(st.unit)
    local amount = math.max(0, math.min(Bridge.Unit.getMaxHp(st.unit) - hp, selfAmount(st, fraction)))
    if amount > 0 then Bridge.Unit.setHp(st.unit, hp + amount) end
    return amount
end

function Wave.onBasicHit(st)
    if not st or not (st.heroId == "H013" or st.flags.evo_roost) or not valid(st) then return end
    local p = progress(st)
    p.roost = math.min(3, (p.roost or 0) + 1)
    api.skills.syncHeroSpec(st.unit)
end

-- 令牌属于一次施法而非一个目标或一个时间点。旧法术的后续波次也使用各自令牌。
function Wave.onSkillHit(st, token)
    if not token or token.counted or not valid(st) then return 0 end
    token.counted = true
    local restored = 0
    if st.heroId == "H013" or st.flags.evo_roost then
        local p = progress(st)
        if p.roost == 3 then
            p.roost = 0
            restored = heal(st, 0.03)
        end
    end
    if st.heroId == "H020" or st.flags.evo_dew then
        local p = progress(st)
        p.dew = ((p.dew or 0) + 1) % 3
        if p.dew == 0 then
            local amount = api.shield(st, selfAmount(st, .06), 3)
            if token.event then token.event.shield = amount end
            api.skills.reduceCooldowns(st.unit, 1, "e")
            local x, y = Bridge.Unit.getXY(st.unit)
            emit(st, nil, "dew", { tx=x, ty=y, shield=amount })
        end
    end
    if st.heroId == "H014" or st.flags.evo_wick then
        local p = progress(st)
        p.wick = ((p.wick or 0) + 1) % 3
        if p.wick == 0 then
            st.mana = math.min(st.maxMana, st.mana + 10)
            api.syncMana(st.unit, st)
        end
    end
    if st.heroId == "H018" or st.flags.evo_feast then
        local p = progress(st)
        p.feast = ((p.feast or 0) + 1) % 3
        if p.feast == 0 then
            restored = restored + heal(st, .06)
            local x, y = Bridge.Unit.getXY(st.unit)
            emit(st, nil, "feast", { tx = x, ty = y })
        end
    end
    if st.heroId == "H017" or st.flags.evo_chimes then
        local p = progress(st)
        p.chimes = ((p.chimes or 0) + 1) % 3
        if p.chimes == 0 then
            st.mana = math.min(st.maxMana, st.mana + 12)
            api.syncMana(st.unit, st)
            api.skills.reduceCooldowns(st.unit, 2, "w")
            local x, y = Bridge.Unit.getXY(st.unit)
            emit(st, nil, "chimes", { tx = x, ty = y })
        end
    end
    if st.heroId == "H016" or st.flags.evo_rekindle then
        local p = progress(st)
        p.embers = ((p.embers or 0) + 1) % 3
        if p.embers == 0 then
            restored = restored + heal(st, .06)
            local granted = api.shield(st, selfAmount(st, .06), 3)
            if token.event then token.event.shield = granted end
            local x, y = Bridge.Unit.getXY(st.unit)
            emit(st, nil, "rekindle", { tx = x, ty = y })
        end
    end
    api.skills.syncHeroSpec(st.unit)
    return restored
end

local function refreshSpeed(st)
    local haste, guard = st.wingHaste and 60 or 0, st.guardRemain and 60 or 0
    if haste + guard > 0 then
        Attr.setSource(st.attrKey, "spire_wave", { spd = haste + guard, dmgReduce = guard > 0 and 20 or 0 })
    else
        Attr.removeSource(st.attrKey, "spire_wave")
    end
    if Bridge.Unit.isAlive(st.unit) then api.skills.syncHeroBaseStats(st.unit) end
end

-- 不把临时效果留在 pid 属性槽上，否则转职会把旧角色的护身一并带走。
function Wave.clear(st)
    if not st or not st.waveJobs then return end
    local jobs = st.waveJobs
    st.waveJobs, st.eroding, st.lampUlt = nil, nil, nil
    st.familiar = nil
    if st.heroId == "H020" then
        Rain.clear(st)
        -- A player can die or change rooms midway through the gold cue.
        -- Clear this owner's HUD immediately, even with no future skill ticks.
        if api.skills.getState(st.unit)==st then api.skills.syncHeroSpec(st.unit) end
    end
    st.wing, st.lamp, st.lampYaw, st.combo = nil, nil, nil, nil
    st.starMarks, st.starBest = nil, 0
    for i = 1, #jobs do
        local timer = jobs[i].timer
        if timer and timer.cancel then timer.cancel() end
    end
    if st.wingHaste or st.guardRemain then
        st.wingHaste, st.guardRemain = nil, nil
        refreshSpeed(st)
    end
    if Wave.handles(st.heroId) then
        if not Bridge.Unit.isAlive(st.unit) then st.shield, st.shieldRemain = 0, 0 end
        emit(st, nil, "clear")
    end
end

function Wave.tick(st, dt)
    local guard = st.heroId == "H015" or st.flags.evo_frostguard
    if not st.waveJobs and not guard and not st.starMarks then return end
    if not valid(st) then
        Wave.clear(st)
        return
    end
    if st.starMarks then
        local expired = false
        for u, m in pairs(st.starMarks) do
            m.left = m.left - dt
            if m.left <= 1e-6 or not Bridge.Unit.isAlive(u) then
                st.starMarks[u] = nil
                expired = true
            end
        end
        if expired then
            local best = starBest(st)
            if best ~= (st.starBest or 0) then
                st.starBest = best
                api.skills.syncHeroSpec(st.unit)
            end
            if not next(st.starMarks) then st.starMarks = nil end
        end
    end
    if st.wing then
        st.wing.left = (st.wing.left or 4) - dt
        if st.wing.left <= 1e-6 then
            st.wing = nil
            emit(st, "w", "wing_clear")
        end
    end
    if st.familiar then
        st.familiar.left = st.familiar.left - dt
        if st.familiar.left <= 1e-6 then
            st.familiar, st.combo = nil, nil
            emit(st, "q", "fox_clear")
        end
    end
    if st.lamp then
        st.lamp.left = (st.lamp.left or 8) - dt
        if st.lamp.left <= 1e-6 and not st.lampUlt then
            st.lamp = nil
            emit(st, "q", "lamp_clear")
        end
    end
    local changed = false
    if st.wingHaste then
        st.wingHaste = st.wingHaste - dt
        if st.wingHaste <= 0 then st.wingHaste, changed = nil, true end
    end
    if guard then
        local p = progress(st)
        p.guardCd = math.max(0, (p.guardCd or 0) - dt)
        if st.guardRemain then
            st.guardRemain = st.guardRemain - dt
            if st.guardRemain <= 0 then st.guardRemain, changed = nil, true end
        end
        local low = Bridge.Unit.getHp(st.unit) <= Bridge.Unit.getMaxHp(st.unit) * 0.40
        if low and not p.low and p.guardCd <= 0 then
            st.guardRemain, p.guardCd, changed = 2, 25, true
            st.waveJobs = st.waveJobs or {}
        end
        p.low = low
    end
    if changed then refreshSpeed(st) end
end

-- 同槽重放只替换该槽尚未结算的动作。毒痕按目标另行换代，不抹去其他目标的旧痕。
local function cancelPrevious(jobs, slot)
    if slot == "q" then return end
    for i = #jobs, 1, -1 do
        if jobs[i].slot == slot then
            local old = table.remove(jobs, i)
            old.cancelled = true
            if old.timer then old.timer.cancel() end
        end
    end
end

local function timeline(cast, fn)
    if not current(cast) then return end
    local st, jobs = cast.st, cast.jobs
    jobs[#jobs + 1] = cast
    local frame = 0
    cast.timer = Bridge.Timer.every(0.05, function()
        if st.waveJobs ~= jobs or cast.cancelled then return false end
        if not valid(st) then
            Wave.clear(st)
            return false
        end
        frame = frame + 1
        if frame == 4 and cast.slot == "r" and st.castSequence == cast.sequence
            and st.heroId ~= "H015" and st.heroId ~= "H017" and st.heroId ~= "H018" and st.heroId ~= "H019" and st.heroId ~= "H020" and Bridge.Unit.setAnimation then
            Bridge.Unit.setAnimation(st.unit, cast.cfg.animation)
        end
        if fn(frame) == false then
            cast.cancelled = true
            for i = 1, #jobs do if jobs[i] == cast then table.remove(jobs, i); break end end
            return false
        end
    end)
end

local function nearby(c, x, y, radius, inside)
    local units = api.sortedEnemies(c.owner, x, y, radius, c.pool)
    if not inside then return units end
    local hits = {}
    for i = 1, #units do
        local u = units[i]
        if inside(Bridge.Unit.getXY(u)) then hits[#hits + 1] = u end
    end
    return hits
end

local function segment(c, ax, ay, bx, by, width)
    local length = math.sqrt((bx - ax)^2 + (by - ay)^2)
    return nearby(c, (ax + bx)/2, (ay + by)/2, length/2 + width, function(x, y)
        return api.segmentSq(x, y, ax, ay, bx, by) <= width^2
    end)
end

local function sector(c, halfAngle, outer, inner)
    local ux, uy, reach = c.ux, c.uy, c.cfg.castRange
    local threshold = math.cos(math.rad(halfAngle))
    local fx, fy = math.cos(c.angle), math.sin(c.angle)
    if not outer then c.event.actualReach, c.event.halfAngle = reach, halfAngle end
    return nearby(c, ux, uy, (outer or reach) + 1e-6, function(x, y)
        local dx, dy = x - ux, y - uy
        local distance = math.sqrt(dx * dx + dy * dy)
        return distance >= (inner or 0) and dx * fx + dy * fy + 1e-6 >= distance * threshold
    end)
end

local function slow(unit, duration)
    if Entity.hasTag(unit, "boss") or Entity.hasTag(unit, "elite") or not Bridge.Unit.isAlive(unit) then return end
    local speed = Bridge.Unit.getMoveSpeed and Bridge.Unit.getMoveSpeed(unit)
    Buffs.apply(unit, {
        key = "wave_slow", duration = duration, dispelType = "debuff", data = { slowPct = 30 },
        onAttach = function()
            if speed and Bridge.Unit.setMoveSpeed then Bridge.Unit.setMoveSpeed(unit, speed * 0.7) end
        end,
        onDetach = function()
            if speed and Bridge.Unit.setMoveSpeed and Bridge.Unit.isAlive(unit) then Bridge.Unit.setMoveSpeed(unit, speed) end
        end,
    })
end

-- 仅把伤害管线实际接受的命中记入连招、灯芯、侵蚀和崩坏，空挥或无敌都不会给收益。
local function hit(c, targets, weight)
    local st, ev = c.st, c.event
    local hits = {}
    for i = 1, #targets do
        if not current(c) then break end
        local u = targets[i]
        if Bridge.Unit.isAlive(u) then
            local factor = type(weight) == "function" and weight(u) or weight or 1
            local stacks = c.stackSnapshot and (c.stackSnapshot[u] or 0) or starStacks(st, u)
            if stacks > 0 then factor = factor * (1 + STAR_AMP * stacks) end
            local amount = math.max(1, math.floor(c.raw * factor))
            local vuln = Buffs.get(u, "hawke_vuln") or Buffs.get(u, "dafeiyu_vuln")
                or Buffs.get(u, "astral_vuln")
            local sunder = Buffs.get(u, "warlord_sunder")
            if vuln and vuln.data then amount = math.floor(amount * (1 + (vuln.data.vulnPct or 0))) end
            if sunder and sunder.data then amount = math.floor(amount * (1 + (sunder.data.vulnPct or 0))) end
            local dealt = Damage.fire({source = st.unit, target = u, amount = amount, type = "magic",
                element = c.cfg.element, isSkill = true, skipPipelineSpellAmp = true})
            if dealt > 0 and current(c) then
                hits[#hits + 1] = u
                if not c.seen[u] then
                    ev.targetsHit = ev.targetsHit + 1
                    c.seen[u] = true
                end
                ev.dealt = ev.dealt + dealt
                ev.healed = ev.healed + Wave.onSkillHit(st, c)
            end
        end
    end
    return hits
end

local function combo(c, hits)
    if not current(c) then return end
    local rule = Balance.heroes[c.st.heroId].combo
    local linked, marks = api.matchCombo(c.st, c.slot, hits, rule)
    if linked then
        local x, y = Bridge.Unit.getXY(linked[1])
        c.event.combo = { name = rule.name, x = x, y = y, count = #linked }
    elseif c.slot == rule.opener and c.st.combo and c.st.skills[rule.finisher] > 0 then
        local highlights = {}
        for i = 1, #hits do
            if Bridge.Unit.isAlive(hits[i]) then highlights[#highlights + 1] = hits[i] end
            if #highlights == 3 then break end
        end
        c.event.highlights = highlights
    end
    return marks
end

local function wingUlt(c)
    local st, cfg = c.st, c.cfg
    local points = {}
    for i = 0, 2 do
        local a = i * math.pi * 2 / 3
        points[i + 1] = { x = c.ux + cfg.radius * math.cos(a), y = c.uy + cfg.radius * math.sin(a) }
    end
    local tx, ty = c.ux, c.uy
    local function stage(phase, hits)
        emit(st, "r", phase, { tx = tx, ty = ty, points = points, hits = hits,
            radius = cfg.center, halfWidth = cfg.halfWidth })
    end
    stage("gather")
    timeline(c, function(frame)
        if frame == 16 then
            tx, ty = Bridge.Unit.getXY(st.unit)
            stage("lock")
        elseif frame == 20 then
            local limit = cfg.radius + cfg.halfWidth + math.sqrt((tx - c.ux)^2 + (ty - c.uy)^2)
            local function center(x, y) return (x - tx)^2 + (y - ty)^2 <= cfg.center^2 end
            local targets = nearby(c, tx, ty, limit, function(x, y)
                if center(x, y) then return true end
                for i = 1, #points do
                    if api.segmentSq(x, y, points[i].x, points[i].y, tx, ty) <= cfg.halfWidth^2 then return true end
                end
                return false
            end)
            local hits = hit(c, targets, function(u) return center(Bridge.Unit.getXY(u)) and 1.25 or 1 end)
            if current(c) then stage("impact", #hits) end
            return false
        end
    end)
end

local function wings(c)
    local st, ev, cfg = c.st, c.event, c.cfg
    local unit, ux, uy = st.unit, c.ux, c.uy
    if c.slot == "w" then
        ev.tx, ev.ty = api.leap(unit, st, ux, uy, ev.tx, ev.ty)
        st.wing = { x = ux, y = uy, left = 4 }
        ev.actualReach, ev.actualHalfW = math.sqrt((ev.tx-ux)^2 + (ev.ty-uy)^2), cfg.halfWidth
        emit(st, "w", "wing", { tx = ux, ty = uy, yaw = math.atan(ev.ty-uy, ev.tx-ux) })
        local hits = hit(c, segment(c, ux, uy, ev.tx, ev.ty, cfg.halfWidth))
        combo(c, hits)
    elseif c.slot == "q" then
        local wing = st.wing
        hit(c, sector(c, cfg.halfAngle))
        if not wing or not current(c) then return end
        st.wing = nil
        local hits = hit(c, segment(c, wing.x, wing.y, ux, uy, cfg.halfWidth))
        if not current(c) then return end
        if combo(c, hits) then ev.healed = ev.healed + heal(st, 0.05) end
        st.combo = nil
        local refunded = false
        for i = 1, #hits do
            local u = hits[i]
            if st.flags.wing_trail then slow(u, 1) end
            if st.flags.wing_hunt and not refunded and (Entity.hasTag(u, "elite") or Entity.hasTag(u, "boss")) then
                refunded = true
                api.skills.reduceCooldowns(unit, 2, "w")
            end
        end
        emit(st, "q", "recall", { fromX = wing.x, fromY = wing.y, tx = ux, ty = uy,
            halfWidth = cfg.halfWidth, hits = #hits })
        emit(st, "w", "wing_clear")
    elseif c.slot == "e" then
        ev.shield = api.shield(st, selfAmount(st, cfg.shieldPct), cfg.dur)
        st.wingHaste = cfg.dur
        refreshSpeed(st)
    else
        wingUlt(c)
    end
end

local function placeLamp(c, x, y)
    local last = c.st.lamp
    c.st.lamp = { x = x, y = y, left = 8 }
    emit(c.st, c.slot, "lamp", { tx = x, ty = y, previousX = last and last.x, previousY = last and last.y })
end

local function lampAxis(st)
    local x, y = Bridge.Unit.getXY(st.unit)
    local dx, dy = st.lamp.x - x, st.lamp.y - y
    if dx * dx + dy * dy > 1e-6 then
        return math.atan(dy, dx)
    end
    return st.lampYaw or math.rad(Bridge.Unit.getFacing and Bridge.Unit.getFacing(st.unit) or 0)
end

local function insideCross(cfg, dx, dy, x, y)
    local along = math.abs(x*dx + y*dy)
    local across = math.abs(x*dy - y*dx)
    return math.max(along, across) <= cfg.radius and math.min(along, across) <= cfg.halfWidth
end

-- AI 预判不锁定灯位，命中帧与预判复用十字判定。
function Wave.lampCovers(st, cfg, x, y)
    local angle = lampAxis(st)
    return insideCross(cfg, math.cos(angle), math.sin(angle), x-st.lamp.x, y-st.lamp.y)
end

local function illuminate(c)
    local st, ev, cfg = c.st, c.event, c.cfg
    if not st.lamp then placeLamp(c, c.ux, c.uy) end
    local ult, diagonal = c.slot == "r", st.flags.lamp_diagonal
    local opener = st.combo
    local x, y, angle
    local function stage(phase, step, hits)
        emit(st, c.slot, phase, { tx = x, ty = y, yaw = angle, step = step, hits = hits,
            radius = cfg.radius, halfWidth = cfg.halfWidth, combo = step == 1 and ev.combo or nil })
    end
    local function lock(step)
        x, y, angle = st.lamp.x, st.lamp.y, lampAxis(st)
        st.lampYaw = angle
        stage("lock", step)
    end
    local function impact(step)
        local dx, dy = math.cos(angle), math.sin(angle)
        local targets = nearby(c, x, y, math.sqrt(cfg.radius^2 + cfg.halfWidth^2), function(px, py)
            return insideCross(cfg, dx, dy, px-x, py-y)
        end)
        local marks = not ult and step == 1 and opener and st.combo == opener and opener.marks
        local hits = hit(c, targets, function(u)
            if ult then return 1/3 end
            if step == 2 then return 0.45 end
            return marks and marks[u] and 1.2 or 1
        end)
        if not current(c) then return end
        if marks and st.combo == opener then combo(c, hits) end
        if st.flags.lamp_focus and not c.focusUsed then
            for i = 1, #hits do
                local px, py = Bridge.Unit.getXY(hits[i])
                if Entity.hasTag(hits[i], "boss") and (px-x)^2 + (py-y)^2 <= cfg.halfWidth^2 then
                    c.focusUsed = true
                    api.skills.reduceCooldowns(st.unit, 2, "e")
                    break
                end
            end
        end
        stage("impact", step, #hits)
    end
    ev.tx, ev.ty = st.lamp.x, st.lamp.y
    if ult then st.lampUlt = true else lock(1) end
    timeline(c, function(frame)
        if ult then
            -- 每一轮都重新读取灯位。锁定后 E 只影响下一轮。
            if frame == 4 or frame == 22 or frame == 40 then lock(1 + (frame-4)/18) end
            if frame == 8 or frame == 26 or frame == 44 then impact(1 + (frame-8)/18) end
            if frame == 44 and current(c) then
                st.lampUlt = nil
                if (st.lamp.left or 8) <= 1e-6 then
                    st.lamp = nil
                    emit(st, "q", "lamp_clear")
                end
                return false
            end
        elseif frame == 4 then
            impact(1)
            if not diagonal then return false end
        elseif frame == 8 then
            angle = angle + math.pi/4
            stage("lock", 2)
        elseif frame == 12 then
            impact(2)
            return false
        end
    end)
end

local function lamps(c)
    local ev = c.event
    if c.slot == "q" or c.slot == "e" then
        placeLamp(c, ev.tx, ev.ty)
        local targets = nearby(c, ev.tx, ev.ty, c.cfg.radius)
        if c.slot == "q" then
            combo(c, hit(c, targets))
        else
            for i = 1, #targets do slow(targets[i], 2) end
        end
    else
        illuminate(c)
    end
end

local function erosion(c, hits, marks)
    local st = c.st
    if #hits == 0 or not current(c) then return end
    st.eroding = st.eroding or {}
    local active = st.eroding
    for i = 1, #hits do active[hits[i]] = c.sequence end
    local function pulse(step, early)
        local targets = {}
        for i = 1, #hits do
            local u = hits[i]
            if active[u] == c.sequence then
                local accelerated = marks and marks[u] or false
                if step == 2 or accelerated == early then
                    if Bridge.Unit.isAlive(u) then targets[#targets + 1] = u end
                end
                if step == 2 or not Bridge.Unit.isAlive(u) then active[u] = nil end
            end
        end
        if #targets == 0 then return end
        local dealt = hit(c, targets, 0.5)
        if #dealt == 0 or not current(c) then return end
        local points = {}
        for i = 1, #dealt do
            local x, y = Bridge.Unit.getXY(dealt[i])
            points[i] = { x = x, y = y }
        end
        emit(st, "q", "erosion", { step = step, hits = #dealt, points = points,
            tx = points[1].x, ty = points[1].y })
    end
    -- 连招提前一跳，其余目标仍在 1.0 秒结算第一跳。每个目标总计两跳。
    if marks then pulse(1, true) end
    timeline(c, function(frame)
        if frame == 20 then pulse(1, false) end
        if frame == 40 then pulse(2, false); return false end
    end)
end

local function rupture(c, seeds)
    if #seeds == 0 or not current(c) then return end
    local points, radius = {}, c.cfg.spreadRadius
    for i = 1, #seeds do
        local x, y = Bridge.Unit.getXY(seeds[i])
        points[i] = { x = x, y = y }
    end
    timeline(c, function(frame)
        if frame % 8 ~= 0 then return end
        local reach = 0
        -- 只追踪首刀的命中者。目标死亡后保留最后的裂纹坐标，波及者不能接力传递。
        for i = 1, #seeds do
            local p = points[i]
            if Bridge.Unit.isAlive(seeds[i]) then p.x, p.y = Bridge.Unit.getXY(seeds[i]) end
            reach = math.max(reach, (p.x - c.ux)^2 + (p.y - c.uy)^2)
        end
        local targets = nearby(c, c.ux, c.uy, math.sqrt(reach) + radius, function(x, y)
            for i = 1, #points do
                local p = points[i]
                if (x - p.x)^2 + (y - p.y)^2 <= radius^2 then return true end
            end
            return false
        end)
        local isolated = frame == 24 and #targets == 1 and c.st.flags.frost_isolate
        local hits = hit(c, targets, isolated and 0.75 or 0.5)
        if current(c) then
            emit(c.st, "r", "rupture", { step = frame/8, hits = #hits, points = points,
                radius = radius, tx = points[1].x, ty = points[1].y })
        end
        return frame < 24
    end)
end

-- 五条风脊共用一个扇形波前。锁定起手坐标和朝向，每 50ms 按当前敌人位置扫过一段。
-- 留少量后缘接住迎面移动的目标。即使无敌、跨风脊或折返，同一单位也只尝试一次。
local function windScar(c)
    local cfg, ev = c.cfg, c.event
    local frames, passed = cfg.travelFrames, {}
    local accents, nextAccent = 0, 1
    ev.actualReach, ev.halfAngle = cfg.castRange, cfg.halfAngle
    timeline(c, function(frame)
        local front = cfg.castRange * frame / frames
        local back = math.max(0, cfg.castRange * (frame - 1) / frames - 24)
        local targets = sector(c, cfg.halfAngle, front, back)
        local fresh, points = {}, {}
        local accent = frame >= nextAccent and accents < 2
        for i = 1, #targets do
            local u = targets[i]
            if not passed[u] then
                passed[u] = true
                fresh[#fresh + 1] = u
                -- 致死一击可在伤害回调中移除单位，提前记录碰撞位置。
                if accent then
                    local x, y = Bridge.Unit.getXY(u)
                    points[u] = {tx=x, ty=y}
                end
            end
        end
        if #fresh > 0 then
            local hits = hit(c, fresh)
            -- 只在真实命中时溅起碎金，同一波最多两次，密集敌群仍完整结算。
            if accent and #hits > 0 and current(c) then
                local p = points[hits[1]]
                accents, nextAccent = accents + 1, frame + 3
                emit(c.st, "e", "wind_hit", {tx=p.tx, ty=p.ty, step=accents, yaw=c.angle})
            end
        end
        return frame < frames
    end)
end

local function warden(c)
    local st, cfg, ev = c.st, c.cfg, c.event
    if c.slot == "e" then
        windScar(c)
    elseif c.slot == "q" or c.slot == "w" then
        local _, _, half = Balance.fangAim(c.slot, st.flags.frost_claw)
        local targets = sector(c, half)
        if c.slot == "w" then
            -- 扫过顺序先按夹角，同射线按稳定的单位 ID。
            local angles = {}
            for i = 1, #targets do
                local x, y = Bridge.Unit.getXY(targets[i])
                angles[targets[i]] = (math.atan(y - c.uy, x - c.ux) - c.angle + math.pi) % (2*math.pi)
            end
            table.sort(targets, function(a, b)
                if angles[a] ~= angles[b] then return angles[a] < angles[b] end
                return Bridge.Unit.handleId(a) < Bridge.Unit.handleId(b)
            end)
        end
        local hits = hit(c, targets)
        local marks = combo(c, hits)
        if c.slot == "q" then erosion(c, hits, marks) end
    else
        ev.actualReach, ev.actualHalfW = cfg.castRange, cfg.halfWidth
        -- 向外取整初筛半径，避免 sqrt(650²+110²) 再平方时误剔除矩形远角。
        local broad = math.ceil(math.sqrt(cfg.castRange^2 + cfg.halfWidth^2))
        local targets = nearby(c, c.ux, c.uy, broad, function(x, y)
            return api.corridor(x, y, c.ux, c.uy, c.angle, cfg.castRange, cfg.halfWidth, 1e-6)
        end)
        rupture(c, hit(c, targets))
    end
end

-- 炮阵锁定开火原点和方向，每一发重新筛选敌人。走出弹道可以躲掉后续伤害。
local function kotori(c)
    local st, cfg, ev, slot = c.st, c.cfg, c.event, c.slot
    local x, y = c.ux, c.uy
    local function cue(phase, step)
        if current(c) then
            emit(st, slot, phase, { fromX = x, fromY = y, tx = ev.tx, ty = ev.ty, yaw = c.angle,
                reach = ev.actualReach, halfWidth = cfg.halfWidth, radius = cfg.radius,
                halfAngle = cfg.halfAngle, combo = ev.combo, step = step })
        end
    end
    if slot == "w" then
        ev.tx, ev.ty = api.leap(st.unit, st, x, y, ev.tx, ev.ty)
        cue("lock")
        timeline(c, function(frame)
            if frame < cfg.step then return end
            local hits = hit(c, nearby(c, ev.tx, ev.ty, cfg.radius))
            if not current(c) then return false end
            for _, target in ipairs(hits) do slow(target, 1) end
            combo(c, hits)
            cue("impact")
            return false
        end)
        return
    end
    ev.actualReach = cfg.castRange
    ev.tx, ev.ty = x + cfg.castRange * math.cos(c.angle), y + cfg.castRange * math.sin(c.angle)
    if slot == "q" then
        ev.halfAngle = cfg.halfAngle
        timeline(c, function(frame)
            if frame < cfg.step then return end
            local hits = hit(c, sector(c, cfg.halfAngle))
            local marks = combo(c, hits)
            if marks then
                local marked = {}
                for _, u in ipairs(hits) do
                    if marks[u] then marked[#marked + 1] = u end
                end
                hit(c, marked, st.flags.axe_melt and 1 or cfg.comboBonus)
            end
            cue("impact")
            return false
        end)
        return
    end
    ev.actualHalfW = cfg.halfWidth
    local broad = math.ceil(math.sqrt(cfg.castRange^2 + cfg.halfWidth^2))
    local function fire(step, weight)
        local targets = nearby(c, x, y, broad, function(px, py)
            return api.corridor(px, py, x, y, c.angle, cfg.castRange, cfg.halfWidth, 1e-6)
        end)
        hit(c, targets, weight)
        cue("impact", step)
    end
    if slot == "e" then
        fire(1, .25)
        timeline(c, function(frame)
            if frame == cfg.interval then fire(2, .25) end
            if frame == 2 * cfg.interval then fire(3, .50); return false end
        end)
    else
        cue("lock")
        timeline(c, function(frame)
            if frame == cfg.step then fire(1, .75) end
            if frame == cfg.step + cfg.echo then
                fire(2, st.flags.crown_afterburn and .50 or .25)
                return false
            end
        end)
    end
end

-- 式神只存施法者自己的落点。回契按施法瞬间的两端取并集，同一敌人至多结算一次。
function Wave.foxCovers(st, cfg, x, y, ux, uy)
    if not ux then ux, uy = Bridge.Unit.getXY(st.unit) end
    local p = st.familiar
    return (x-ux)^2 + (y-uy)^2 <= cfg.radius^2
        or (p and api.segmentSq(x, y, p.x, p.y, ux, uy) <= cfg.halfWidth^2)
end

local function tenko(c)
    local st, cfg, ev, x, y = c.st, c.cfg, c.event, c.ux, c.uy
    if c.slot == "q" then
        st.familiar = { x = ev.tx, y = ev.ty, left = Balance.comboWindow }
        emit(st, "q", "place", { tx = ev.tx, ty = ev.ty, radius = cfg.radius })
        combo(c, hit(c, nearby(c, ev.tx, ev.ty, cfg.radius)))
    elseif c.slot == "w" then
        ev.tx, ev.ty = api.leap(st.unit, st, x, y, ev.tx, ev.ty)
        ev.actualReach, ev.actualHalfW = math.sqrt((ev.tx-x)^2 + (ev.ty-y)^2), cfg.halfWidth
        emit(st, "w", "stride", { fromX = x, fromY = y, tx = ev.tx, ty = ev.ty, halfWidth = cfg.halfWidth })
        hit(c, segment(c, x, y, ev.tx, ev.ty, cfg.halfWidth))
    elseif c.slot == "e" then
        local p = st.familiar
        local r, width = cfg.radius, cfg.halfWidth
        local range = p and math.sqrt((x-p.x)^2 + (y-p.y)^2) + width or 0
        local targets = nearby(c, x, y, math.max(r, range), function(px, py)
            return Wave.foxCovers(st, cfg, px, py, x, y)
        end)
        local marks = p and st.combo and st.combo.marks
        local bonus = st.flags.fox_knot and .90 or cfg.comboBonus
        st.familiar = nil
        emit(st, "e", "gather", { tx = x, ty = y, fromX = p and p.x, fromY = p and p.y,
            halfWidth = width, radius = r })
        local hits = hit(c, targets, function(u) return marks and marks[u] and 1 + bonus or 1 end)
        if current(c) then
            combo(c, hits)
            st.combo = nil
        end
    else
        -- 三次独立取敌。锁定地面位置，走出或中途进入都按该次落火重新判定。
        local function burst(i)
            local weight = i == 3 and (st.flags.fox_finale and .80 or .50) or .25
            emit(st, "r", "festival", { tx = ev.tx, ty = ev.ty, radius = cfg.radius, step = i })
            hit(c, nearby(c, ev.tx, ev.ty, cfg.radius), weight)
        end
        burst(1)
        timeline(c, function(frame)
            if frame == cfg.interval then burst(2)
            elseif frame == 2 * cfg.interval then burst(3); return false end
        end)
    end
end

local function remi(c)
    local st, cfg, ev = c.st, c.cfg, c.event
    local function area(phase, weight)
        emit(st, c.slot, phase, { tx = ev.tx, ty = ev.ty, radius = cfg.radius })
        return hit(c, nearby(c, ev.tx, ev.ty, cfg.radius), weight)
    end
    if c.slot == "q" then
        combo(c, area("vesper"))
    elseif c.slot == "w" then
        ev.tx, ev.ty = api.leap(st.unit, st, c.ux, c.uy, ev.tx, ev.ty)
        ev.actualReach = math.sqrt((ev.tx-c.ux)^2 + (ev.ty-c.uy)^2)
        ev.actualHalfW = cfg.halfWidth
        emit(st, "w", "flight", { fromX = c.ux, fromY = c.uy, tx = ev.tx, ty = ev.ty, halfWidth = cfg.halfWidth })
        hit(c, segment(c, c.ux, c.uy, ev.tx, ev.ty, cfg.halfWidth))
    else
        -- E、R 可同时存在。锁地，不锁单位，落下时重新取敌。
        emit(st, c.slot, "omen", { tx = ev.tx, ty = ev.ty, radius = cfg.radius })
        if c.slot == "r" then area("vesper", .25) end
        timeline(c, function(frame)
            if frame < cfg.step then return end
            if c.slot == "e" then
                local marks = st.combo and st.combo.marks
                local bonus = st.flags.red_briar and .90 or cfg.comboBonus
                local hits = area("briar", function(u) return marks and marks[u] and 1 + bonus or 1 end)
                combo(c, hits)
                if current(c) then
                    emit(st, "e", "impact", { tx = ev.tx, ty = ev.ty, combo = ev.combo, hits = #hits })
                end
            else
                area("coronation", st.flags.red_eclipse and 1.05 or .75)
            end
            return false
        end)
    end
end

-- 瑟蕾娅：去程星枪立即结算，0.4 秒后沿远端到当前位置的连线折返。
-- 星痕按层增伤由 E 引爆消耗，R 按层增伤但保留星痕。
local function serea(c)
    local st, cfg, ev, slot = c.st, c.cfg, c.event, c.slot
    if slot == "q" then
        local reach, fx, fy = cfg.castRange, math.cos(c.angle), math.sin(c.angle)
        local farX, farY = c.ux + fx * reach, c.uy + fy * reach
        ev.actualReach, ev.actualHalfW = reach, cfg.halfWidth
        emit(st, "q", "lance", { fromX = c.ux, fromY = c.uy, tx = farX, ty = farY,
            reach = reach, halfWidth = cfg.halfWidth, yaw = c.angle })
        local targets = nearby(c, c.ux, c.uy, reach, function(x, y)
            return api.corridor(x, y, c.ux, c.uy, c.angle, reach, cfg.halfWidth, 1e-6)
        end)
        local hits = hit(c, targets)
        addStar(st, hits, 1)
        combo(c, hits)
        timeline(c, function(frame)
            if frame < cfg.step then return end
            local bx, by = Bridge.Unit.getXY(st.unit)
            local dx, dy = bx - farX, by - farY
            local length = math.sqrt(dx * dx + dy * dy)
            local targetsBack
            if length > 1e-6 then
                targetsBack = nearby(c, (farX + bx) / 2, (farY + by) / 2, length / 2 + cfg.halfWidth, function(x, y)
                    return api.segmentSq(x, y, farX, farY, bx, by) <= cfg.halfWidth^2
                end)
            else
                targetsBack = nearby(c, bx, by, cfg.halfWidth)
            end
            local back = hit(c, targetsBack)
            addStar(st, back, 1)
            if current(c) then
                emit(st, "q", "return", { fromX = farX, fromY = farY, tx = bx, ty = by,
                    halfWidth = cfg.halfWidth, hits = #back })
            end
            return false
        end)
    elseif slot == "w" then
        ev.tx, ev.ty = api.leap(st.unit, st, c.ux, c.uy, ev.tx, ev.ty)
        ev.actualReach = math.sqrt((ev.tx - c.ux)^2 + (ev.ty - c.uy)^2)
        ev.actualHalfW = cfg.halfWidth
        emit(st, "w", "flight", { fromX = c.ux, fromY = c.uy, tx = ev.tx, ty = ev.ty, halfWidth = cfg.halfWidth })
        local hits = hit(c, segment(c, c.ux, c.uy, ev.tx, ev.ty, cfg.halfWidth))
        addStar(st, hits, 1)
    elseif slot == "e" then
        emit(st, "e", "omen", { tx = ev.tx, ty = ev.ty, radius = cfg.radius })
        timeline(c, function(frame)
            if frame < cfg.step then return end
            local targets = nearby(c, ev.tx, ev.ty, cfg.radius)
            local stacks = {}
            for i = 1, #targets do stacks[targets[i]] = starStacks(st, targets[i]) end
            c.stackSnapshot = stacks
            local bonus = st.flags.sky_singularity and .40 or cfg.markBonus
            local hits = hit(c, targets, function(u) return 1 + bonus * (stacks[u] or 0) end)
            c.stackSnapshot = nil
            local changed = false
            for i = 1, #hits do
                if st.starMarks and st.starMarks[hits[i]] then
                    st.starMarks[hits[i]] = nil
                    changed = true
                end
            end
            if changed then
                st.starBest = starBest(st)
                api.skills.syncHeroSpec(st.unit)
            end
            combo(c, hits)
            if current(c) then
                emit(st, "e", "impact", { tx = ev.tx, ty = ev.ty, radius = cfg.radius,
                    combo = ev.combo, hits = #hits })
            end
            return false
        end)
    else
        emit(st, "r", "omen", { tx = ev.tx, ty = ev.ty, radius = cfg.radius })
        timeline(c, function(frame)
            if frame < cfg.step then return end
            local targets = nearby(c, ev.tx, ev.ty, cfg.radius)
            local bonus = st.flags.sky_verdict and .20 or cfg.markBonus
            local hits = hit(c, targets, function(u) return 1 + bonus * starStacks(st, u) end)
            if current(c) then
                emit(st, "r", "judgement", { tx = ev.tx, ty = ev.ty, radius = cfg.radius, hits = #hits })
            end
            return false
        end)
    end
end

local rainOps = { emit=emit, current=current, hit=hit, nearby=nearby, timeline=timeline, segment=segment, combo=combo }

function Wave.intercept(st, amount)
    return Rain.intercept(st, amount, current)
end

function Wave.cast(st, slot, opts, ux, uy, tx, ty)
    local cfg = Balance.heroes[st.heroId].skills[slot]
    local angle, yaw = api.angle(st.unit, ux, uy, tx, ty, opts.fromNative)
    local ev = {
        unit = st.unit, caster = st.unit, pid = st.pid, heroId = st.heroId, isAI = st.isAI,
        slot = slot, skillName = cfg.name, level = st.skills[slot], element = cfg.element,
        fromX = ux, fromY = uy, tx = tx, ty = ty, castYaw = yaw, actualRadius = cfg.radius,
        dealt = 0, healed = 0, shield = 0, targetsHit = 0,
    }
    local c = {
        st = st, slot = slot, cfg = cfg, sequence = st.castSequence, owner = Bridge.Player.owner(st.unit),
        ux = ux, uy = uy, angle = angle, pool = opts.enemies, seen = {}, event = ev,
        raw = api.skills.computeSkillDamage(st.unit, slot, cfg.baseDmg),
    }
    st.waveJobs = st.waveJobs or {}
    c.jobs = st.waveJobs
    cancelPrevious(c.jobs, slot)
    if st.heroId == "H013" then wings(c)
    elseif st.heroId == "H014" then lamps(c)
    elseif st.heroId == "H016" then kotori(c)
    elseif st.heroId == "H017" then tenko(c)
    elseif st.heroId == "H018" then remi(c)
    elseif st.heroId == "H019" then serea(c)
    elseif st.heroId == "H020" then Rain.cast(c, api, rainOps)
    else warden(c) end
    if current(c) then
        api.skills.syncHeroSpec(st.unit)
        -- 后续命中不修改已经广播的施法快照。
        local snapshot = {}
        for k, v in pairs(ev) do snapshot[k] = v end
        EventBus.emit("ON_SPELL_CAST", snapshot)
    end
    return true, { slot = slot, level = ev.level, dealt = ev.dealt, healed = ev.healed, shield = ev.shield,
        combo = ev.combo, targetsHit = ev.targetsHit }
end

return Wave
