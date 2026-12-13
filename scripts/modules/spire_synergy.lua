---[L3] 《碎渊高塔》五大流派遗物羁绊引擎（AS5）
---管理 35 件遗物向 L2 systems.relic_system 注册、实时统计 5 大标签（flame/thunder/frost/blood/arcane）、
---激活 2/4/6 件共鸣属性源 "spire_synergy"，并在战斗中派发羁绊质变效果。
local Bridge = require "bridge.engine_bridge"
local EventBus = require "core.event_bus"
local Entity = require "core.entity"
local AttrManager = require "core.attr_manager"
local BuffManager = require "core.buff_manager"
local Damage = require "core.damage_pipeline"
local Relics = require "systems.relic_system"
local Content = require "config.spire_content_cfg"
local SpireSkills = require "modules.spire_skills"

local SpireSynergy = {}

local _inited = false
local _relicById = {}
local _countsByPid = {}    -- pid -> { flame=n, ... }
local _activeTiers = {}    -- pid -> { flame=0|2|4|6, ... }
local _countersByPid = {}  -- pid -> { flameHits=0, thunderHits=0, frostCasts=0, arcaneCasts=0, cheatDeathUsed=false }

local function ensureCounters(pid)
    if not _countersByPid[pid] then
        _countersByPid[pid] = {
            flameHits = 0,
            thunderHits = 0,
            frostCasts = 0,
            arcaneCasts = 0,
            cheatDeathUsed = false,
        }
    end
    return _countersByPid[pid]
end

function SpireSynergy.init()
    if _inited then
        return
    end
    _inited = true
    Relics.init()
    for i = 1, #Content.relics do
        local r = Content.relics[i]
        _relicById[r.id] = r
        Relics.define({
            id = r.id,
            name = r.name,
            attrs = r.attrs,
        })
    end

local function dealSynergyDamage(hero, cx, cy, radius, amount, element, maxTargets, freezeSec)
    if not hero or not Bridge.Unit.isAlive(hero) or amount <= 0 then
        return 0
    end
    local hits = {}
    local seen = {}
    local r2 = radius * radius
    local function tryAdd(e)
        if e == nil or seen[e] or not Bridge.Unit.isAlive(e) then return end
        local ex, ey = Bridge.Unit.getXY(e)
        local dx, dy = (ex or 0) - cx, (ey or 0) - cy
        if dx * dx + dy * dy <= r2 then
            seen[e] = true
            hits[#hits + 1] = e
        end
    end
    local enemies = Entity.listByTag and Entity.listByTag("enemy") or {}
    for i = 1, #enemies do tryAdd(enemies[i]) end
    if Bridge.Unit and type(Bridge.Unit.enumInRange) == "function" then
        local owner = Bridge.Player and Bridge.Player.owner and Bridge.Player.owner(hero) or nil
        local okE, nearE = pcall(Bridge.Unit.enumInRange, cx, cy, radius, function(u)
            if u == nil or not Bridge.Unit.isAlive(u) then return false end
            if Bridge.Unit.isStructure and Bridge.Unit.isStructure(u) then return false end
            return owner == nil or (Bridge.Unit.isEnemy and Bridge.Unit.isEnemy(u, owner))
        end)
        if okE and type(nearE) == "table" then
            for i = 1, #nearE do tryAdd(nearE[i]) end
        end
    end
    table.sort(hits, function(a, b)
        return (Bridge.Unit.handleId(a) or 0) < (Bridge.Unit.handleId(b) or 0)
    end)
    local limit = maxTargets and math.min(maxTargets, #hits) or #hits
    local firstX, firstY
    if limit > 0 then firstX, firstY = Bridge.Unit.getXY(hits[1]) end
    local dealt = 0
    for i = 1, limit do
        local tgt = hits[i]
        local res = Damage.fire({
            source = hero,
            target = tgt,
            amount = math.max(1, math.floor(amount + 0.5)),
            type = "magic",
            element = element,
            isSecondary = true,
        })
        dealt = dealt + (type(res) == "number" and res or 0)
        if freezeSec and freezeSec > 0 and Bridge.Unit.isAlive(tgt) then
            BuffManager.apply(tgt, {
                key = "synergy_frost_freeze",
                duration = freezeSec,
                pausesUnit = true,
            })
        end
    end
    return dealt, firstX, firstY
end

local function computeSynergyBase(pid, hero)
    local totals = AttrManager.getTotal(pid) or {}
    local dmg = tonumber(totals.dmg) or 40
    local primary = math.max(tonumber(totals.str) or 0, tonumber(totals.agi) or 0, tonumber(totals.int) or 0)
    local amp = 1.0 + ((totals.spellAmp or 0) + (totals.dmgPct or 0)) / 100.0
    return (dmg + primary * 1.8 + 45) * amp
end

    -- 战斗羁绊联动：施法计数 -> 疾雷减CD与落雷 / 极寒新星 / 秘法奥术齐射 / 炽焰爆震（实际结算二次伤害）
    EventBus.on("ON_SPELL_CAST", function(evt)
        if not evt or evt.pid == nil or not evt.unit or evt.isAI or not evt.slot or evt.slot == "d" then
            return
        end
        local tiers = _activeTiers[evt.pid]
        if not tiers then
            return
        end
        local c = ensureCounters(evt.pid)
        local hero = evt.unit
        local hx, hy = Bridge.Unit.getXY(hero)
        local tx, ty = evt.tx or hx or 0, evt.ty or hy or 0
        local synBase = computeSynergyBase(evt.pid, hero)
        local offset = 0
        local function proc(tag, tier, mult, dealt, x, y)
            EventBus.emit("ON_SYNERGY_PROC", {
                pid=evt.pid, synergy=tag, tier=tier, mult=mult, dealt=dealt,
                tx=x or tx, ty=y or ty, textOffset=offset,
            })
            offset = offset + 74
        end

        -- 炽焰 4/6 件爆震
        local ft = tiers.flame or 0
        if ft >= 4 then
            local tcfg = Content.synergies.flame.tiers[ft]
            c.flameHits = c.flameHits + 1
            if tcfg.burstEvery and c.flameHits >= tcfg.burstEvery then
                c.flameHits = 0
                local dealt = dealSynergyDamage(hero, tx, ty, 340, synBase * (tcfg.burstMult or 1.4), "fire", nil, 0)
                proc("flame", ft, tcfg.burstMult, dealt, tx, ty)
            end
        end

        -- 疾雷 2/4/6 件落雷与减 CD
        local tt = tiers.thunder or 0
        if tt >= 2 then
            local tcfg = Content.synergies.thunder.tiers[tt]
            c.thunderHits = c.thunderHits + 1
            if tcfg.boltEvery and c.thunderHits >= tcfg.boltEvery then
                c.thunderHits = 0
                if tcfg.cdrRefund and tcfg.cdrRefund > 0 then
                    SpireSkills.reduceCooldowns(hero, tcfg.cdrRefund)
                end
                local dealt, x, y = dealSynergyDamage(hero, tx, ty, 420, synBase * (tcfg.boltMult or 0.9), "thunder", tt >= 6 and 3 or 1, 0)
                proc("thunder", tt, tcfg.boltMult, dealt, x, y)
            end
        end

        -- 极寒 4/6 件寒霜新星（6件附带冻结）
        local frt = tiers.frost or 0
        if frt >= 4 then
            local tcfg = Content.synergies.frost.tiers[frt]
            c.frostCasts = c.frostCasts + 1
            if tcfg.novaEvery and c.frostCasts >= tcfg.novaEvery then
                c.frostCasts = 0
                local dealt = dealSynergyDamage(hero, hx or tx, hy or ty, 360, synBase * (tcfg.novaMult or 1.2), "frost", nil, frt >= 6 and 1.2 or 0)
                proc("frost", frt, tcfg.novaMult, dealt, hx, hy)
            end
        end

        -- 秘法 4/6 件奥术齐射回响
        local at = tiers.arcane or 0
        if at >= 4 then
            local tcfg = Content.synergies.arcane.tiers[at]
            c.arcaneCasts = c.arcaneCasts + 1
            if tcfg.echoEvery and c.arcaneCasts >= tcfg.echoEvery then
                c.arcaneCasts = 0
                local dealt, x, y = dealSynergyDamage(hero, tx, ty, 460, synBase * (tcfg.echoMult or 0.55), "light", at >= 6 and 5 or 3, 0)
                proc("arcane", at, tcfg.echoMult, dealt, x, y)
            end
        end
    end, 10)

    -- 嗜血羁绊：击杀回血
    EventBus.on("ON_UNIT_KILL", function(evt)
        if not evt or not evt.killer then
            return
        end
        local pid = Entity.getHeroPid(evt.killer)
        if pid == nil then
            return
        end
        local tiers = _activeTiers[pid]
        local bt = tiers and tiers.blood or 0
        if bt >= 2 and Bridge.Unit.isAlive(evt.killer) then
            local tcfg = Content.synergies.blood.tiers[bt]
            local maxHp = Bridge.Unit.getMaxHp(evt.killer) or 600
            local curHp = Bridge.Unit.getHp(evt.killer) or maxHp
            local heal = math.floor(maxHp * (tcfg.killHealPct or 0.04))
            Bridge.Unit.setHp(evt.killer, math.min(maxHp, curHp + heal))
        end
    end, 10)
end

local function tierForCount(n)
    if n >= 6 then
        return 6
    elseif n >= 4 then
        return 4
    elseif n >= 2 then
        return 2
    end
    return 0
end

---重算某玩家的羁绊件数与激活属性源
function SpireSynergy.recalc(pid)
    local owned = Relics.list(pid) or {}
    local counts = { flame = 0, thunder = 0, frost = 0, blood = 0, arcane = 0 }
    for i = 1, #owned do
        local entry = owned[i]
        local def = _relicById[entry.id]
        if def and def.tags then
            for t = 1, #def.tags do
                local tag = def.tags[t]
                counts[tag] = (counts[tag] or 0) + 1
            end
        end
    end

    local active = {}
    local totalAttrs = {}
    for i = 1, #Content.synergyOrder do
        local sid = Content.synergyOrder[i]
        local tier = tierForCount(counts[sid] or 0)
        active[sid] = tier
        if tier > 0 then
            local tcfg = Content.synergies[sid].tiers[tier]
            if tcfg and tcfg.attrs then
                for k, v in pairs(tcfg.attrs) do
                    totalAttrs[k] = (totalAttrs[k] or 0) + v
                end
            end
        end
    end

    _countsByPid[pid] = counts
    _activeTiers[pid] = active
    AttrManager.setSource(pid, "spire_synergy", totalAttrs)
    EventBus.emit("ON_SPIRE_SYNERGY_CHANGED", { pid = pid, counts = counts, tiers = active, attrs = totalAttrs })
    return counts, active
end

---授予遗物并重算羁绊
function SpireSynergy.grantRelic(pid, relicId)
    SpireSynergy.init()
    local def = _relicById[relicId]
    if not def then
        return false, "unknown_relic"
    end
    Relics.grant(pid, relicId, 1)
    SpireSynergy.recalc(pid)
    return true, def
end

---计算嗜血羁绊当前低血增伤倍率（1.0 = 无增伤）
function SpireSynergy.getBloodLowHpMult(pid, hero)
    local tiers = _activeTiers[pid]
    local bt = tiers and tiers.blood or 0
    if bt < 2 or not hero or not Bridge.Unit.isAlive(hero) then
        return 1.0
    end
    local tcfg = Content.synergies.blood.tiers[bt]
    local maxAmp = tcfg and tcfg.lowHpAmp or 0
    if maxAmp <= 0 then
        return 1.0
    end
    local maxHp = math.max(1, Bridge.Unit.getMaxHp(hero) or 600)
    local curHp = math.max(0, Bridge.Unit.getHp(hero) or maxHp)
    local missingPct = math.max(0, math.min(1.0, 1.0 - curHp / maxHp))
    return 1.0 + maxAmp * missingPct
end

---检查是否触发嗜血 6 件锁血免死（每房限 1 次；兼容死亡后回调复活与伤前拦截）
function SpireSynergy.tryCheatDeath(pid, hero)
    local tiers = _activeTiers[pid]
    if not tiers or (tiers.blood or 0) < 6 then
        return false
    end
    local c = ensureCounters(pid)
    if c.cheatDeathUsed then
        return false
    end
    c.cheatDeathUsed = true
    if not Bridge.Unit.isAlive(hero) and Bridge.Unit.reviveHero then
        local hx, hy = Bridge.Unit.getXY(hero)
        Bridge.Unit.reviveHero(hero, hx or 0, hy or 0, true)
    end
    local maxHp = Bridge.Unit.getMaxHp(hero) or 600
    Bridge.Unit.setHp(hero, math.max(1, math.floor(maxHp * 0.25)))
    EventBus.emit("ON_SYNERGY_PROC", { pid = pid, synergy = "blood", tier = 6, cheatDeath = true })
    return true
end

function SpireSynergy.resetRoomState(pid)
    local c = ensureCounters(pid)
    c.cheatDeathUsed = false
end

function SpireSynergy.clearPlayer(pid)
    Relics.clearAll(pid)
    _countsByPid[pid] = nil
    _activeTiers[pid] = nil
    _countersByPid[pid] = nil
    AttrManager.removeSource(pid, "spire_synergy")
end

function SpireSynergy.getCounts(pid)
    return _countsByPid[pid] or { flame = 0, thunder = 0, frost = 0, blood = 0, arcane = 0 }
end

function SpireSynergy.getActiveTiers(pid)
    return _activeTiers[pid] or { flame = 0, thunder = 0, frost = 0, blood = 0, arcane = 0 }
end

function SpireSynergy.formatSummary(pid)
    local counts = SpireSynergy.getCounts(pid)
    local tiers = SpireSynergy.getActiveTiers(pid)
    local parts = {}
    for i = 1, #Content.synergyOrder do
        local sid = Content.synergyOrder[i]
        local n = counts[sid] or 0
        if n > 0 then
            local name = Content.synergies[sid].name
            parts[#parts + 1] = string.format("%s %d件%s", name, n, tiers[sid] > 0 and ("·" .. tiers[sid] .. "阶") or "")
        end
    end
    return #parts > 0 and table.concat(parts, " · ") or "暂未激活流派羁绊"
end

return SpireSynergy
