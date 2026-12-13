---[L3] 《碎渊高塔》英雄成长、渐进技能解锁/等级突破与 9 英雄爬塔施法引擎（AS4）
---特性：
---  * 严禁开局学会全技能：Lv.1 仅 Q(1)+被动，Lv.2 解锁 W(1)，Lv.4 解锁 E(1)[+龙骑 D(1)]，Lv.6 解锁 R(1)
---  * Q/W/E 上限 Lv.5（Lv.3 / Lv.5 触发机制质变），R 上限 Lv.3（Lv.2 / Lv.3 触发机制质变）
---  * 支持主角与 AI 伙伴共用同一套施法、伤害乘区、护盾与群疗/嘲讽/破甲机制
local Bridge = require "bridge.engine_bridge"
local EventBus = require "core.event_bus"
local Entity = require "core.entity"
local Damage = require "core.damage_pipeline"
local AttrManager = require "core.attr_manager"
local BuffManager = require "core.buff_manager"
local ElementSystem = require "core.element_system"
local Match = require "core.match_state"
local Balance = require "config.spire_balance_cfg"

local SpireSkills = {}

local _states = {} -- unit -> state
local _roomBounds = nil
local _astralBeams = {} -- unit -> active aerial sweeping beam channel
local _whaleUlts = {}   -- unit -> active H010 giant whale multi-wave channel
local _jinhsiUlts = {}  -- unit -> active H011 Sentinel Jue ult channel
local _jinhsiIncarnations = {} -- unit -> active H011 Incarnation floating aura/timer
local _beamSeq = 0

local ASTRAL_BEAM_RAY_MDX = [[astral\models\AstralBeamRay.mdx]]
local ASTRAL_BEAM_IMP_MDX = [[astral\models\AstralBeamImpact.mdx]]
local ASTRAL_BEAM_WAKE_MDX = [[astral\models\AstralBeamWake.mdx]]
local ASTRAL_RING_MDX = [[astral\models\AstralGravityRing.mdx]]
local SHOCK_RING_MDX = [[common\models\VfxShockwaveRing.mdx]]
local DAFEIU_VORTEX_MDX = [[dafeiyu\models\WhaleVortexRing.mdx]]
local DAFEIU_GEYSER_MDX = [[dafeiyu\models\WhaleGeyserPlume.mdx]]
local DAFEIU_SPLASH_MDX = [[dafeiyu\models\WhaleTideSplash.mdx]]
local JINHSI_RING_MDX = [[jinhsi\models\JinhsiTemporalRing.mdx]]
local JINHSI_IMPACT_MDX = [[jinhsi\models\JinhsiDragonImpact.mdx]]
local JINHSI_BOLT_MDX = [[jinhsi\models\JinhsiSwordBolt.mdx]]

---护盾统一按「取大值刷新 + 刷新持续时间」结算，严禁无限累加叠加成永动机
local function applyShield(st, amount, durSec)
    if not st or not amount or amount <= 0 then
        return 0
    end
    local val = math.floor(amount)
    st.shield = math.max(st.shield or 0, val)
    st.shieldRemain = math.max(st.shieldRemain or 0, durSec or 5.0)
    return val
end

local CDR_SLOTS = { "q", "w", "e", "r", "d" }

local function cancelCdrTimer(st, slot)
    if not st or not st.cdrTimers then return end
    if slot ~= nil then
        local h = st.cdrTimers[slot]
        st.cdrTimers[slot] = nil
        if h and h.cancel then pcall(h.cancel) end
        return
    end
    for i = 1, #CDR_SLOTS do
        local k = CDR_SLOTS[i]
        local h = st.cdrTimers[k]
        if h ~= nil then
            st.cdrTimers[k] = nil
            if h.cancel then pcall(h.cancel) end
        end
    end
end

local dragonSlots = { q = "A035", w = "A036", e = "A037", r = "A038" }

-- 变身后技能 ID 会变化。延迟刷新须按回调执行时的形态找到当前命令卡。
local function activeSkillId(st, slot, baseId)
    if st.heroId == "H005" and st.dragonForm then return dragonSlots[slot] or baseId end
    return baseId
end

local function scheduleCdrRefresh(unit, st, slot, abilStr, effCd, baseCd)
    cancelCdrTimer(st, slot)
    if not st or st.isAI or not abilStr or not effCd or not baseCd then return end
    if effCd >= baseCd - 0.15 then return end
    if not (Bridge.Timer and type(Bridge.Timer.after) == "function") then return end
    if not (Bridge.Unit and type(Bridge.Unit.resetAbilityCooldown) == "function") then return end
    local h
    h = Bridge.Timer.after(math.max(0.25, effCd), function()
        if st.cdrTimers and st.cdrTimers[slot] == h then
            st.cdrTimers[slot] = nil
        end
        if _states[unit] ~= st or not Bridge.Unit.isAlive(unit) then return end
        if (st.skills[slot] or 0) >= 1 then
            st.cooldowns[slot] = 0
            pcall(Bridge.Unit.resetAbilityCooldown, unit, Bridge.Util.s2id(activeSkillId(st, slot, abilStr)))
        end
    end)
    st.cdrTimers = st.cdrTimers or {}
    st.cdrTimers[slot] = h
end

function SpireSkills.setRoomBounds(bounds)
    _roomBounds = bounds
end

local function clampToRoom(x, y)
    if type(_roomBounds) ~= "table" then
        return x, y
    end
    local pad = 110
    local minX = (_roomBounds.minX or -4000) + pad
    local maxX = (_roomBounds.maxX or 4000) - pad
    local minY = (_roomBounds.minY or -4000) + pad
    local maxY = (_roomBounds.maxY or 4000) - pad
    if maxX < minX then minX, maxX = _roomBounds.minX or x, _roomBounds.maxX or x end
    if maxY < minY then minY, maxY = _roomBounds.minY or y, _roomBounds.maxY or y end
    return math.max(minX, math.min(maxX, x)), math.max(minY, math.min(maxY, y))
end

-- 跳跃只向合法落点移动。脚下、不可达或异常坐标在原地结算。
local function safeLeap(unit, st, x, y, tx, ty)
    local U = Bridge.Unit
    if not U.setXYKeepOrder or not tx or not ty or not (math.abs(tx) < math.huge and math.abs(ty) < math.huge)
        or (U.isHidden and U.isHidden(unit)) then return x, y end
    local dx, dy = tx - x, ty - y
    local distance = math.sqrt(dx*dx + dy*dy)
    if distance < 1 or distance == math.huge then return x, y end
    local function clear(px, py)
        if not U.canStandAt then return true end
        return U.canStandAt(px, py) and U.canStandAt(px-32, py) and U.canStandAt(px+32, py)
            and U.canStandAt(px, py-32) and U.canStandAt(px, py+32)
    end
    local reach = math.min(distance, 620)
    local ex, ey = clampToRoom(x + dx / distance * reach, y + dy / distance * reach)
    dx, dy = ex - x, ey - y
    local n = math.ceil(math.sqrt(dx*dx + dy*dy) / 32)
    for i = n, 1, -1 do
        local px, py = x + dx * i / n, y + dy * i / n
        if clear(px, py) then
            U.setXYKeepOrder(unit, px, py)
            local ax, ay = U.getXY(unit)
            if not ax or not ay or not ((ax-px)^2 + (ay-py)^2 <= 32^2) then
                U.setXYKeepOrder(unit, x, y)
                ax, ay = x, y
            end
            if U.setFacing then U.setFacing(unit, math.deg(math.atan(dy, dx)) % 360) end
            -- ANcl 的施法后摇为 0.20s。只恢复本次原本可见的存活施法者，不覆盖新指令。
            if U.finishBlink and Bridge.Timer and Bridge.Timer.after then
                local seq = st.castSequence
                Bridge.Timer.after(0.24, function()
                    if _states[unit] == st and not Match.isOver() and U.isAlive(unit)
                        and st.castSequence == seq and not SpireSkills.isBeaming(unit) then
                        U.finishBlink(unit)
                    end
                end)
            end
            return ax, ay
        end
    end
    return x, y
end

local function angleDiffDeg(fromDeg, toDeg)
    local d = ((toDeg - fromDeg + 180) % 360) - 180
    return d
end

local function distPointToSegmentSq(px, py, ax, ay, bx, by)
    local abx, aby = bx - ax, by - ay
    local lenSq = abx * abx + aby * aby
    if lenSq <= 1e-4 then
        local dx, dy = px - ax, py - ay
        return dx * dx + dy * dy
    end
    local t = ((px - ax) * abx + (py - ay) * aby) / lenSq
    if t < 0 then t = 0 elseif t > 1 then t = 1 end
    local cx, cy = ax + abx * t, ay + aby * t
    local dx, dy = px - cx, py - cy
    return dx * dx + dy * dy
end

---统一解析指向性技能施法角（弧度/度）与施法距：
---1) 贴身极近距（dist < 24）稳定取英雄面向角，消除极小位移导致的角度剧烈跳变；
---2) 原生施法（fromNative=true）在极近距（dist < 64）若因碰撞滑过目标点导致矢量反偏 > 90°，同样回退面向角；
---3) 经 ON_SPELL_CAST 透传 castYaw 给特效导演，保证判定方向与 3D 特效朝向完全一致。
local function inCorridor(x, y, ox, oy, ang, reach, width)
    local dx, dy = x-ox, y-oy
    local c, s = math.cos(ang), math.sin(ang)
    local projection = dx*c + dy*s
    return projection >= 0 and projection <= reach and math.abs(dx*s - dy*c) <= width
end

local function resolveCastAngle(unit, ux, uy, tx, ty, fromNative)
    local dx, dy = (tx or ux) - ux, (ty or uy) - uy
    local dist = math.sqrt(dx * dx + dy * dy)
    local facingDeg = (unit ~= nil and Bridge.Unit and type(Bridge.Unit.getFacing) == "function")
        and Bridge.Unit.getFacing(unit) or nil
    if dist < 24 then
        if facingDeg ~= nil then
            return math.rad(facingDeg), facingDeg, dist
        end
        return 0, 0, dist
    end
    local ang = math.atan(dy, dx)
    local deg = math.deg(ang)
    if fromNative and dist < 64 and facingDeg ~= nil and math.abs(angleDiffDeg(facingDeg, deg)) > 90 then
        return math.rad(facingDeg), facingDeg, dist
    end
    return ang, deg, dist
end

local function safeDestroyFx(fx)
    if fx ~= nil and Bridge.Effect and type(Bridge.Effect.destroy) == "function" then
        pcall(Bridge.Effect.destroy, fx)
    end
end

local function stopAstralBeam(unit, instantLand)
    local ch = _astralBeams[unit]
    if not ch then
        return
    end
    _astralBeams[unit] = nil
    if ch.timer and ch.timer.cancel then
        pcall(ch.timer.cancel)
    end
    safeDestroyFx(ch.beamFx)
    safeDestroyFx(ch.impactFx)
    safeDestroyFx(ch.auraFx)
    local st = _states[unit]
    if st then
        st.beaming = false
        st.beamRemain = 0
        AttrManager.removeSource(st.attrKey, "spire_astral_ult")
        if Bridge.Unit.isAlive(unit) then
            SpireSkills.syncHeroBaseStats(unit)
        end
        SpireSkills.syncHeroSpec(unit)
    end
    if unit ~= nil and unit ~= 0 then
        if Bridge.Unit.setFlyHeight then
            pcall(Bridge.Unit.setFlyHeight, unit, 0, instantLand and 999 or 620)
        end
        if Bridge.Unit.isAlive(unit) and Bridge.Unit.setAnimation then
            pcall(Bridge.Unit.setAnimation, unit, "stand")
        end
    end
end

local function stopWhaleUlt(unit, instantLand)
    local ch = _whaleUlts[unit]
    if not ch then
        return
    end
    _whaleUlts[unit] = nil
    if ch.timer and ch.timer.cancel then
        pcall(ch.timer.cancel)
    end
    safeDestroyFx(ch.auraFx)
    local st = _states[unit]
    if st then
        st.whaleChanneling = false
        st.whaleRemain = 0
        AttrManager.removeSource(st.attrKey, "spire_dafeiyu_ult")
        if Bridge.Unit.isAlive(unit) then
            SpireSkills.syncHeroBaseStats(unit)
        end
        SpireSkills.syncHeroSpec(unit)
    end
    if unit ~= nil and unit ~= 0 then
        if Bridge.Unit.setFlyHeight then
            pcall(Bridge.Unit.setFlyHeight, unit, 0, instantLand and 999 or 560)
        end
        if Bridge.Unit.isAlive(unit) and Bridge.Unit.setAnimation then
            pcall(Bridge.Unit.setAnimation, unit, "stand")
        end
    end
end

local function endJinhsiIncarnation(unit, instantLand)
    local ch = _jinhsiIncarnations[unit]
    if ch then
        _jinhsiIncarnations[unit] = nil
        if ch.timer and ch.timer.cancel then
            pcall(ch.timer.cancel)
        end
        safeDestroyFx(ch.auraFx)
    end
    local st = _states[unit]
    if st then
        st.incarnationRemain = 0
        st.incarnationSwordAccum = 0
        st.incandescenceFrac = 0
        AttrManager.removeSource(st.attrKey, "spire_jinhsi_w")
        if Bridge.Unit.isAlive(unit) then
            SpireSkills.syncHeroBaseStats(unit)
        end
        SpireSkills.syncHeroSpec(unit)
    end
    if unit ~= nil and unit ~= 0 and _jinhsiUlts[unit] == nil then
        if Bridge.Unit.setFlyHeight then
            pcall(Bridge.Unit.setFlyHeight, unit, 0, instantLand and 999 or 540)
        end
        if Bridge.Unit.isAlive(unit) and Bridge.Unit.setAnimation then
            pcall(Bridge.Unit.setAnimation, unit, "stand")
        end
    end
end

local function stopJinhsiUlt(unit, instantLand)
    local ch = _jinhsiUlts[unit]
    if not ch then
        return
    end
    _jinhsiUlts[unit] = nil
    if ch.timer and ch.timer.cancel then
        pcall(ch.timer.cancel)
    end
    safeDestroyFx(ch.auraFx)
    local st = _states[unit]
    if st then
        st.jinhsiUltChanneling = false
        st.jinhsiUltRemain = 0
        AttrManager.removeSource(st.attrKey, "spire_jinhsi_ult")
        if Bridge.Unit.isAlive(unit) then
            SpireSkills.syncHeroBaseStats(unit)
        end
        SpireSkills.syncHeroSpec(unit)
    end
    local keepHover = (st ~= nil and (st.incarnationRemain or 0) > 0 and not instantLand)
    if unit ~= nil and unit ~= 0 then
        if Bridge.Unit.setFlyHeight then
            pcall(Bridge.Unit.setFlyHeight, unit, keepHover and 88.0 or 0, instantLand and 999 or 560)
        end
        if Bridge.Unit.isAlive(unit) and Bridge.Unit.setAnimation then
            pcall(Bridge.Unit.setAnimation, unit, keepHover and "spell channel" or "stand")
        end
    end
end

local function jinhsiMaxIncandescence(st)
    return (st and st.flags and st.flags.jinhsi_co_incandescence) and 60 or 40
end

local function addJinhsiIncandescence(unit, st, amount)
    if not st or st.heroId ~= "H011" or not amount or amount <= 0 then
        return 0
    end
    local cap = jinhsiMaxIncandescence(st)
    local prev = st.incandescence or 0
    local nxt = math.min(cap, prev + math.floor(amount))
    st.incandescence = nxt
    if nxt > 0 then
        AttrManager.setSource(st.attrKey, "spire_jinhsi_passive", { spellAmp = math.floor(nxt * 0.45) })
    else
        AttrManager.removeSource(st.attrKey, "spire_jinhsi_passive")
    end
    if Bridge.Unit.isAlive(unit) then
        SpireSkills.syncHeroBaseStats(unit)
    end
    SpireSkills.syncHeroSpec(unit)
    return nxt - prev
end

local function setSwordForce(unit, st, n)
    local nextValue = math.min(6, math.max(0, n))
    if (st.swordForce == 6) ~= (nextValue == 6) and Bridge.Unit.setAlternate then
        Bridge.Unit.setAlternate(unit, nextValue == 6)
    end
    st.swordForce = nextValue
end

local function stopSwordField(unit, st, slot, finished)
    local ch = st.swordFields and st.swordFields[slot]
    if not ch then return end
    st.swordFields[slot] = nil
    if ch.timer and ch.timer.cancel then ch.timer.cancel() end
    if slot == "r" then
        if Bridge.Unit.setFlyHeight then Bridge.Unit.setFlyHeight(unit, 0, 0) end
        if not finished and Bridge.Unit.isAlive(unit) and st.castSequence == ch.seq and Bridge.Unit.setAnimation then
            Bridge.Unit.setAnimation(unit, "stand")
        end
    end
end

local function clearSwordFields(unit, st)
    if not st or st.heroId ~= "H012" then return end
    stopSwordField(unit, st, "e")
    stopSwordField(unit, st, "r")
    setSwordForce(unit, st, 0)
end

---切房、重置或局终时安全回收全部升空扫射光波与巨鲸/岁主引导句柄并强制落地（按创建序号确定性回收）
function SpireSkills.clearActiveChannels()
    local list = {}
    for u, ch in pairs(_astralBeams) do
        list[#list + 1] = { u = u, ord = ch.ord or 0 }
    end
    table.sort(list, function(a, b) return a.ord < b.ord end)
    for i = 1, #list do
        stopAstralBeam(list[i].u, true)
    end
    local wlist = {}
    for u, ch in pairs(_whaleUlts) do
        wlist[#wlist + 1] = { u = u, ord = ch.ord or 0 }
    end
    table.sort(wlist, function(a, b) return a.ord < b.ord end)
    for i = 1, #wlist do
        stopWhaleUlt(wlist[i].u, true)
    end
    local jlist = {}
    for u, ch in pairs(_jinhsiUlts) do
        jlist[#jlist + 1] = { u = u, ord = ch.ord or 0 }
    end
    table.sort(jlist, function(a, b) return a.ord < b.ord end)
    for i = 1, #jlist do
        stopJinhsiUlt(jlist[i].u, true)
    end
    local ilist = {}
    for u, ch in pairs(_jinhsiIncarnations) do
        ilist[#ilist + 1] = { u = u, ord = ch.ord or 0 }
    end
    table.sort(ilist, function(a, b) return a.ord < b.ord end)
    for i = 1, #ilist do
        endJinhsiIncarnation(ilist[i].u, true)
    end
    -- 兜底：若纯静态单测环境中无定时器表条目但存在 incarnationRemain，同样清零
    local remUnits = {}
    for u, st in pairs(_states) do
        st.combo = nil
        st.castSequence = (st.castSequence or 0) + 1
        if st.heroId == "H012" or (st.heroId == "H011" and (st.incarnationRemain or 0) > 0) then
            remUnits[#remUnits + 1] = { u = u, id = Bridge.Unit.handleId(u) or 0 }
        end
    end
    table.sort(remUnits, function(a, b) return a.id < b.id end)
    for i = 1, #remUnits do
        local u = remUnits[i].u
        if _states[u].heroId == "H012" then clearSwordFields(u, _states[u])
        else endJinhsiIncarnation(u, true) end
    end
end

function SpireSkills.isBeaming(unit)
    local fields = _states[unit] and _states[unit].swordFields
    return _astralBeams[unit] ~= nil or _whaleUlts[unit] ~= nil or _jinhsiUlts[unit] ~= nil
        or (fields ~= nil and fields.r ~= nil)
end

local function unitKey(u)
    return Bridge.Unit.handleId(u) or tostring(u)
end

local function sortedEnemies(owner, x, y, radius, pool)
    local out = {}
    local seen = {}
    local r2 = radius * radius
    local function tryAdd(e)
        if e == nil or seen[e] or not Bridge.Unit.isAlive(e) then
            return
        end
        local ex, ey = Bridge.Unit.getXY(e)
        local dx, dy = (ex or 0) - x, (ey or 0) - y
        if dx * dx + dy * dy <= r2 then
            seen[e] = true
            out[#out + 1] = e
        end
    end

    if pool ~= nil then
        for i = 1, #pool do
            tryAdd(pool[i])
        end
    else
        -- 1) 已登记的房间常规/精英/Boss 单位
        local registered = Entity.listByTag and Entity.listByTag("enemy") or {}
        for i = 1, #registered do
            tryAdd(registered[i])
        end
        -- 2) 并集真实引擎敌对单位（完整覆盖亡灵巫师骷髅、甲虫、地狱火等原生召唤物！）
        if Bridge.Unit and type(Bridge.Unit.enumInRange) == "function" then
            local ownerPlayer = owner
            if type(ownerPlayer) == "table" and Bridge.Player and type(Bridge.Player.owner) == "function" then
                ownerPlayer = Bridge.Player.owner(ownerPlayer)
            end
            local ok, nearby = pcall(Bridge.Unit.enumInRange, x, y, radius, function(u)
                if u == nil or not Bridge.Unit.isAlive(u) then return false end
                if Bridge.Unit.isStructure and Bridge.Unit.isStructure(u) then return false end
                if ownerPlayer ~= nil and Bridge.Unit.isEnemy then
                    return Bridge.Unit.isEnemy(u, ownerPlayer)
                end
                return true
            end)
            if ok and type(nearby) == "table" then
                for i = 1, #nearby do
                    tryAdd(nearby[i])
                end
            end
        end
    end

    table.sort(out, function(a, b)
        return (Bridge.Unit.handleId(a) or 0) < (Bridge.Unit.handleId(b) or 0)
    end)
    return out
end

---公开的确定性敌方检索接口（并集已登记怪 + 原生引擎敌对召唤物，按 handleId 排序）
function SpireSkills.sortedEnemiesInRange(owner, x, y, radius, pool)
    return sortedEnemies(owner, x, y, radius, pool)
end

local function areaFor(st, slot)
    local radius = Balance.heroes[st.heroId].skills[slot].radius or 0
    local lv = st.skills[slot] or 0
    if st.heroId == "H009" and slot == "w" then
        return radius * (lv >= 3 and 1.25 or 1) * (st.flags.astral_w_burn and 1.30 or 1)
    elseif st.heroId == "H010" then
        if slot == "w" then return radius * (lv >= 3 and 1.25 or 1) * (st.flags.dafeiyu_w_context and 1.28 or 1) end
        if slot == "r" then return radius * (lv >= 2 and 1.22 or 1) end
    elseif st.heroId == "H011" and slot == "e" then
        return radius + (st.incandescence or 0) * 2
    end
    return radius
end

local function syncTargeting(unit, st)
    if st.isAI or not Bridge.setAbilityTargeting then return end
    local kit = Balance.heroes[st.heroId].skills
    local function refresh(slot, reach)
        if (st.skills[slot] or 0) == 0 then return end
        local size = reach or areaFor(st, slot)
        st.reticles = st.reticles or {}
        if st.reticles[slot] == size then return end
        st.reticles[slot] = size
        Bridge.setAbilityTargeting(unit, Bridge.Util.s2id(kit[slot].id), reach, not reach and size or nil)
    end
    if st.heroId == "H011" then
        refresh("q", st.incarnationRemain > 0 and kit.q.castRange or kit.q.groundReach)
        refresh("e")
    elseif st.heroId == "H010" then
        refresh("w")
        refresh("r")
    elseif st.heroId == "H009" then
        refresh("w")
    end
end

---将 8 位英雄的专属机制状态同步写入 Entity.ensureHeroSpec，驱动底部原版 PanelHeroStatus 专属 UI
function SpireSkills.syncHeroSpec(unit)
    local st = _states[unit]
    if st then syncTargeting(unit, st) end
    if not st or st.isAI or st.pid == nil or type(Entity.ensureHeroSpec) ~= "function" then
        return
    end
    local pid = st.pid
    local maxHp = math.max(1, Bridge.Unit.getMaxHp(unit) or st.maxHpCache or 500)
    local curHp = math.max(0, Bridge.Unit.getHp(unit) or maxHp)
    local hpPct = curHp / maxHp
    local mpPct = st.maxMana > 0 and math.floor((st.mana / st.maxMana) * 100 + 0.5) or 0

    if st.heroId == "H012" then
        local spec = Entity.ensureHeroSpec(pid, "shunguang", {})
        spec.stacks = st.swordForce
        spec.bonus = st.swordForce * (st.flags.sg_return and 16 or 12)
    elseif st.heroId == "H008" then
        local threshold = st.flags.si_q_instant_giant and 1 or 2
        local spec = Entity.ensureHeroSpec(pid, "swordimmortal", {})
        spec.rainStacks = st.qiStacks or 0
        spec.rainThreshold = threshold
        spec.giantReady = (st.qiStacks or 0) >= (threshold - 1)
        spec.nextElement = (st.swordElementIdx == 2) and "fire" or "thunder"
        spec.qiStacks = math.min(5, (st.qiStacks or 0) + math.floor(st.level / 3))
        spec.maxQi = 5
        spec.aspdPct = math.floor(hpPct * 35)
        spec.spdBonus = math.floor(hpPct * 45)
        spec.skillAtkBonusPct = math.floor((1.0 - hpPct) * 45 + 15)
        spec.shieldRemain = math.floor(st.shield or 0)
    elseif st.heroId == "H001" then
        local lostTiers = math.min(8, math.floor((1.0 - hpPct) * 10))
        local spec = Entity.ensureHeroSpec(pid, "warlord", {})
        spec.charging = false
        spec.tiers = lostTiers
        spec.stanceActive = (st.shield or 0) > 0
        spec.shieldRemain = math.floor(st.shield or 0)
        spec.drPct = lostTiers * 4
        spec.ampPct = lostTiers * 6
    elseif st.heroId == "H005" then
        local spec = Entity.ensureHeroSpec(pid, "dragonknight", {})
        spec.manaPct = mpPct
        spec.isDragon = st.dragonForm == true
        spec.canTransform = (not st.dragonForm) and (mpPct >= 50) and ((st.skills.d or 0) >= 1)
        spec.drainPerSec = 18
        spec.remainSec = st.dragonForm and (st.mana / 18.0) or 0
        spec.furnaceStacks = math.min(5, st.level)
        spec.shieldRemain = math.floor(st.shield or 0)
    elseif st.heroId == "H007" then
        local spec = Entity.ensureHeroSpec(pid, "ranger", {})
        spec.stacks = math.min(6, (st.qiStacks or 0) + 1)
        spec.maxStacks = 6
        spec.hits = (st.qiStacks or 0) % 3
        spec.hasteRemain = st.teamDmgAmpRemain or 0
        spec.bonusSplit = (st.skills.e or 0) >= 3 and 2 or 0
    elseif st.heroId == "H004" then
        local spec = Entity.ensureHeroSpec(pid, "hawke", {})
        spec.shieldRemain = math.floor(st.shield or 0)
        spec.shieldMax = math.max(math.floor(st.shield or 0), math.floor(maxHp * 0.25))
        spec.rallyRemain = math.floor(st.teamDmgAmpRemain or 0)
        spec.allyCount = 2
        spec.armorBonus = math.floor(st.level * 1.2)
        spec.dmgBonus = math.floor(st.level * 4)
    elseif st.heroId == "H009" then
        local spec = Entity.ensureHeroSpec(pid, "astral", {})
        spec.stacks = st.astralStacks or 0
        spec.maxStacks = 4
        spec.beaming = st.beaming == true
        spec.beamRemain = math.max(0, st.beamRemain or 0)
        spec.shieldRemain = math.floor(st.shield or 0)
    elseif st.heroId == "H010" then
        local spec = Entity.ensureHeroSpec(pid, "dafeiyu", {})
        spec.tokens = st.dafeiyuTokens or 0
        spec.maxTokens = 4
        spec.channeling = st.whaleChanneling == true
        spec.remain = math.max(0, st.whaleRemain or 0)
        spec.shieldRemain = math.floor(st.shield or 0)
    elseif st.heroId == "H011" then
        local spec = Entity.ensureHeroSpec(pid, "jinhsi", {})
        spec.stacks = st.incandescence or 0
        spec.maxStacks = jinhsiMaxIncandescence(st)
        spec.incarnation = (st.incarnationRemain or 0) > 0
        spec.incRemain = math.max(0, st.incarnationRemain or 0)
        spec.ultChanneling = st.jinhsiUltChanneling == true
        spec.ultRemain = math.max(0, st.jinhsiUltRemain or 0)
        spec.shieldRemain = math.floor(st.shield or 0)
    end
end

local function syncUnitMana(unit, st)
    if not unit or not st then
        return
    end
    if Bridge.Unit.setMaxMana then
        Bridge.Unit.setMaxMana(unit, st.maxMana, false)
    end
    if Bridge.Unit.setMana then
        Bridge.Unit.setMana(unit, st.mana)
    end
end

local function collectAllies(caster)
    local out = {}
    for u, st in pairs(_states) do
        if u ~= nil and Bridge.Unit.isAlive(u) then
            out[#out + 1] = u
        end
    end
    if #out == 0 and caster ~= nil then
        out[1] = caster
    end
    table.sort(out, function(a, b)
        return (Bridge.Unit.handleId(a) or 0) < (Bridge.Unit.handleId(b) or 0)
    end)
    return out
end

local function applyDragonMorph(unit, st, toDragon)
    if st.heroId ~= "H005" then
        return
    end
    if st.dragonForm == toDragon then
        return
    end
    st.dragonForm = toDragon
    if Bridge.Unit.morphViaReverseBearForm then
        Bridge.Unit.morphViaReverseBearForm(unit, toDragon and "A039" or "A040")
    end
    local hcfg = Balance.heroes.H005
    if Bridge.Unit.addAbility and Bridge.Unit.removeAbility then
        for _, slot in ipairs({ "q", "w", "e", "r", "d" }) do
            local abilId = activeSkillId(st, slot, hcfg.skills[slot].id)
            if abilId then
                if (st.skills[slot] or 0) >= 1 then
                    Bridge.Unit.addAbility(unit, Bridge.Util.s2id(abilId))
                else
                    Bridge.Unit.removeAbility(unit, Bridge.Util.s2id(abilId))
                end
            end
        end
    end
    SpireSkills.syncHeroBaseStats(unit)
end

---计算并写入英雄等级成长基础属性（按主角 / AI 伙伴分别应用精确缩放）
function SpireSkills.syncHeroBaseStats(unit)
    local st = _states[unit]
    if not st then
        return nil
    end
    local hcfg = Balance.heroes[st.heroId]
    if not hcfg then
        return nil
    end
    local lv = math.max(1, st.level)
    local lvGain = lv - 1
    local b = hcfg.base
    local p = hcfg.perLevel
    local hpScale = st.isAI and (hcfg.aiScale.hp or 0.95) or 1.0
    local dmgScale = st.isAI and (hcfg.aiScale.dmg or 0.65) or 1.0
    local armorScale = st.isAI and (hcfg.aiScale.armor or 1.05) or 1.0
    -- AI 伙伴随等级获得战备同步成长（模拟同步装备/遗物底盘，防中后期扛不住）
    local aiGearMult = st.isAI and (1.0 + lvGain * (hcfg.aiScale.floorGrowth or 0.10)) or 1.0

    local totalHp = math.floor((b.hp + p.hp * lvGain) * hpScale * aiGearMult)
    local totalDmg = math.floor((b.dmg + p.dmg * lvGain) * dmgScale * (1.0 + (st.isAI and lvGain * 0.08 or 0)))
    local totalArmor = math.floor((b.armor + p.armor * lvGain) * armorScale + (st.isAI and lvGain * 0.45 or 0) + 0.5)
    local totalPhysRes = math.floor(((b.physRes or 8) + (p.physRes or 3.5) * lvGain) * armorScale + (st.isAI and lvGain * 2.0 or 0) + 0.5)
    local totalMagRes = math.floor((b.magRes or 10) + (p.magRes or 1.0) * lvGain + 0.5)
    local totalStr = math.floor((b.str + p.str * lvGain) * (st.isAI and 0.80 or 1.0))
    local totalAgi = math.floor((b.agi + p.agi * lvGain) * (st.isAI and 0.80 or 1.0))
    local totalInt = math.floor((b.int + p.int * lvGain) * (st.isAI and 0.80 or 1.0))

    local targetKey = st.attrKey
    AttrManager.setSource(targetKey, "hero_level", {
        hp = totalHp,
        dmg = totalDmg,
        armor = totalArmor,
        physRes = totalPhysRes,
        magRes = totalMagRes,
        str = totalStr,
        agi = totalAgi,
        int = totalInt,
        spd = b.spd,
    })

    local totals = AttrManager.getTotal(targetKey) or {}
    local maxHp = math.max(100, math.floor(totals.hp or totalHp))
    st.maxMana = math.max(1, math.floor(b.mp + p.mp * lvGain + (totals.mp or 0)))
    st.mana = math.min(st.mana, st.maxMana)
    local prevMax = Bridge.Unit.getMaxHp(unit) or maxHp
    local curHp = Bridge.Unit.getHp(unit) or maxHp
    local hpRatio = prevMax > 0 and math.max(0.05, math.min(1.0, curHp / prevMax)) or 1.0
    if maxHp ~= prevMax then
        Bridge.Unit.setMaxHp(unit, maxHp, false)
        if Bridge.Unit.isAlive(unit) then
            Bridge.Unit.setHp(unit, math.max(1, math.floor(maxHp * hpRatio)))
        end
    elseif Bridge.Unit.isAlive(unit) and curHp > maxHp then
        Bridge.Unit.setHp(unit, maxHp)
    end
    Bridge.Unit.setBaseDamage(unit, math.max(1, math.floor(totals.dmg or totalDmg)))
    if Bridge.Unit.setArmor then
        if Balance.combat.useCustomResist then
            -- 启用自定义物抗直减后将引擎原生护甲归零，杜绝双套物理减免叠加
            Bridge.Unit.setArmor(unit, 0)
        else
            Bridge.Unit.setArmor(unit, math.floor((totals.armor or totalArmor) + 0.5))
        end
    end
    if Bridge.Unit.setMoveSpeed then
        Bridge.Unit.setMoveSpeed(unit, math.min(522, math.floor(totals.spd or b.spd)))
    end
    local minIv = Balance.combat.minAtkInterval or 0.25
    local maxIv = Balance.combat.maxAtkInterval or 3.00
    local ivReduce = math.min(Balance.attrCaps.atkIntervalReduce or 1.00, totals.atkIntervalReduce or 0)
    local baseIv = st.engineAtkInterval or st.baseAtkInterval or b.atkInterval or 1.50
    local effBaseIv = math.max(minIv, math.min(maxIv, baseIv - ivReduce))
    if type(Bridge.Unit.setAttackInterval) == "function" and (ivReduce ~= 0 or st.engineAtkInterval ~= nil) then
        Bridge.Unit.setAttackInterval(unit, effBaseIv)
    end
    local aspdPct = math.min(Balance.attrCaps.aspd or 400, math.max(-60, totals.aspd or 0))
    if type(Bridge.Unit.setAttackSpeed) == "function" and st.baseAtkSpeed ~= nil and (aspdPct ~= 0 or st._aspdTouched) then
        local targetAs = st.baseAtkSpeed + aspdPct / 100.0
        if st.baseAtkSpeed >= 0.5 then
            targetAs = math.max(0.25, targetAs)
        else
            targetAs = math.max(-0.60, targetAs)
        end
        Bridge.Unit.setAttackSpeed(unit, targetAs)
        st._aspdTouched = true
    end
    st.baseIntervalAfterReduce = effBaseIv
    st.aspdCache = aspdPct
    st.effectiveAtkInterval = effBaseIv / math.max(0.20, 1.0 + aspdPct / 100.0)
    if Bridge.Hero and type(Bridge.Hero.setStr) == "function" then
        Bridge.Hero.setStr(unit, math.max(1, math.floor(totals.str or totalStr)), true)
        Bridge.Hero.setAgi(unit, math.max(1, math.floor(totals.agi or totalAgi)), true)
        Bridge.Hero.setInt(unit, math.max(1, math.floor(totals.int or totalInt)), true)
    end
    if Bridge.Hero and type(Bridge.Hero.setLevel) == "function" and type(Bridge.Hero.getLevel) == "function" then
        local curHeroLv = Bridge.Hero.getLevel(unit) or 1
        if lv > curHeroLv then
            Bridge.Hero.setLevel(unit, lv, false)
        end
    end
    syncUnitMana(unit, st)
    st.maxHpCache = maxHp
    st.primaryValCache = totals[hcfg.primary] or totalStr
    return totals
end

---读取单位实时战斗面板属性（攻间/攻速/双抗/护盾，供底部状态栏与头顶血条显示）
function SpireSkills.getCombatReadout(unit)
    local st = _states[unit]
    if not st then
        return nil
    end
    local totals = AttrManager.getTotal(st.attrKey) or {}
    local maxHp = st.maxHpCache or (Bridge.Unit.getMaxHp and Bridge.Unit.getMaxHp(unit)) or 600
    return {
        physRes = math.floor((totals.physRes or 0) + 0.5),
        magRes = math.floor((totals.magRes or 0) + 0.5),
        atkInterval = st.baseIntervalAfterReduce or st.baseAtkInterval or 1.50,
        finalInterval = st.effectiveAtkInterval or st.baseIntervalAfterReduce or 1.50,
        aspd = math.floor((st.aspdCache or totals.aspd or 0) + 0.5),
        shield = math.max(0, st.shield or 0),
        maxShield = math.max(maxHp * 0.5, st.shield or 1),
    }
end

---注册单位进入渐进技能系统（Lv.1 仅开放 Q=1）
---@param unit any
---@param opts table { heroId: string, pid: integer, isAI?: boolean, attrKey?: any }
function SpireSkills.registerUnit(unit, opts)
    local heroId = opts.heroId or Balance.defaultHeroId
    local hcfg = assert(Balance.heroes[heroId], "unknown spire heroId: " .. tostring(heroId))
    local engIv = type(Bridge.Unit.getAttackInterval) == "function" and Bridge.Unit.getAttackInterval(unit) or nil
    local engAs = type(Bridge.Unit.getAttackSpeed) == "function" and Bridge.Unit.getAttackSpeed(unit) or nil
    local st = {
        unit = unit,
        heroId = heroId,
        pid = opts.pid,
        isAI = opts.isAI == true,
        attrKey = opts.attrKey ~= nil and opts.attrKey or (opts.isAI and unit or opts.pid),
        level = 1,
        exp = 0,
        skillPoints = 0,
        skills = { q = 1, w = 0, e = 0, r = 0, d = 0 },
        cooldowns = { q = 0, w = 0, e = 0, r = 0, d = 0 },
        dashCd = 0,
        cdrTimers = {},
        flags = {}, -- 专属肉鸽祝福与继承进化被动标记
        inheritedPassives = {}, -- 已继承的进化被动 ID 列表（有序）
        evoAutoShieldTimer = 0,
        mana = hcfg.base.mp,
        maxMana = hcfg.base.mp,
        dragonForm = false,
        swordForce = 0,
        qiStacks = 0,
        swordElementIdx = 1,
        astralStacks = 0,
        dafeiyuTokens = 0,
        incandescence = 0,
        incandescenceFrac = 0,
        incarnationRemain = 0,
        incarnationSwordAccum = 0,
        beaming = false,
        beamRemain = 0,
        whaleChanneling = false,
        whaleRemain = 0,
        jinhsiUltChanneling = false,
        jinhsiUltRemain = 0,
        shield = 0,
        shieldRemain = 0,
        teamDmgAmpRemain = 0,
        castCounter = 0,
        engineAtkInterval = engIv,
        baseAtkInterval = engIv or hcfg.base.atkInterval or 1.50,
        baseAtkSpeed = engAs,
        baseIntervalAfterReduce = engIv or hcfg.base.atkInterval or 1.50,
        effectiveAtkInterval = engIv or hcfg.base.atkInterval or 1.50,
        aspdCache = 0,
        _aspdTouched = false,
    }
    _states[unit] = st
    -- 原生技能槽仅保留 Q；卸载物编里预设的未解锁 W/E/R/D，随等级逐步解锁装回命令卡
    if Bridge.Unit.addAbility and hcfg.skills.q and hcfg.skills.q.id then
        Bridge.Unit.addAbility(unit, Bridge.Util.s2id(hcfg.skills.q.id))
    end
    if Bridge.Unit.removeAbility then
        for _, lockedSlot in ipairs({ "w", "e", "r", "d" }) do
            local sc = hcfg.skills[lockedSlot]
            if sc and sc.id then
                Bridge.Unit.removeAbility(unit, Bridge.Util.s2id(sc.id))
            end
        end
    end
    SpireSkills.syncHeroBaseStats(unit)
    Bridge.Unit.setHp(unit, st.maxHpCache or hcfg.base.hp)
    SpireSkills.syncHeroSpec(unit)
    return st
end

function SpireSkills.unregisterUnit(unit, opts)
    clearSwordFields(unit, _states[unit])
    stopAstralBeam(unit, true)
    stopWhaleUlt(unit, true)
    stopJinhsiUlt(unit, true)
    endJinhsiIncarnation(unit, true)
    local st = _states[unit]
    if st then
        cancelCdrTimer(st, nil)
        if opts and opts.keepAttrs then
            AttrManager.removeSource(st.attrKey, "hero_level")
            AttrManager.removeSource(st.attrKey, "spire_skill_buff")
        else
            AttrManager.clearTarget(st.attrKey)
        end
        _states[unit] = nil
    end
end

---无损迁移旧英雄等级、技能点、血蓝比例与已继承进化被动到新进化英雄
function SpireSkills.transferState(oldStateSnap, newUnit, newHeroId, opts)
    local newSt = _states[newUnit]
    if not oldStateSnap or not newSt then
        return false
    end
    opts = opts or {}
    -- 1. 恢复已继承被动与祝福标记
    if type(oldStateSnap.flags) == "table" then
        for k, v in pairs(oldStateSnap.flags) do
            if v == true then
                newSt.flags[k] = true
            end
        end
    end
    if type(oldStateSnap.inheritedPassives) == "table" then
        newSt.inheritedPassives = {}
        for i = 1, #oldStateSnap.inheritedPassives do
            newSt.inheritedPassives[i] = oldStateSnap.inheritedPassives[i]
        end
    end

    -- 2. 同步等级并自动重分配对应技能点（保持与当前等级一致的总技能成长）
    local targetLv = math.max(1, math.floor(oldStateSnap.level or 1))
    if targetLv > newSt.level then
        SpireSkills.syncLevelTo(newUnit, targetLv)
    end
    newSt.exp = oldStateSnap.exp or 0

    -- 先保留与旧英雄大致一致的 Q/W/E/R 投入等级（其余保留在 skillPoints 供玩家微调）
    local oldSkills = oldStateSnap.skills or {}
    local targetSkills = {
        q = math.max(1, oldSkills.q or 1),
        w = oldSkills.w or 0,
        e = oldSkills.e or 0,
        r = oldSkills.r or 0,
    }
    for _, slot in ipairs({ "q", "w", "e", "r" }) do
        local wantLv = targetSkills[slot] or 0
        while (newSt.skills[slot] or 0) > 0 and (newSt.skills[slot] or 0) < wantLv and newSt.skillPoints > 0 do
            local ok = SpireSkills.upgradeSkill(newUnit, slot)
            if not ok then
                break
            end
        end
    end

    -- 3. 恢复血量与法力比例（进化转职保底至少 65% HP / 75% MP）
    SpireSkills.syncHeroBaseStats(newUnit)
    local maxHp = Bridge.Unit.getMaxHp(newUnit) or newSt.maxHpCache or 600
    local hpRatio = math.max(opts.minHpRatio or 0.65, math.min(1.0, oldStateSnap.hpRatio or 1.0))
    if Bridge.Unit.isAlive(newUnit) then
        Bridge.Unit.setHp(newUnit, math.max(1, math.floor(maxHp * hpRatio)))
    end
    local mpRatio = math.max(opts.minMpRatio or 0.75, math.min(1.0, oldStateSnap.mpRatio or 1.0))
    newSt.mana = math.min(newSt.maxMana, math.floor(newSt.maxMana * mpRatio))
    syncUnitMana(newUnit, newSt)
    SpireSkills.syncHeroSpec(newUnit)
    return true
end

function SpireSkills.getState(unit)
    return _states[unit]
end

function SpireSkills.setFlag(unit, flagName)
    local st = _states[unit]
    if st and flagName then
        st.flags[flagName] = true
        syncTargeting(unit, st)
    end
end

function SpireSkills.hasFlag(unit, flagName)
    local st = _states[unit]
    return st ~= nil and st.flags[flagName] == true
end

---检查某技能槽是否已解锁
function SpireSkills.isUnlocked(unit, slot)
    local st = _states[unit]
    if not st then
        return false
    end
    return (st.skills[slot] or 0) >= 1
end

---获取技能当前倍率（按 Q/W/E Lv.1..5 或 R Lv.1..3）
function SpireSkills.getSkillMultiplier(unit, slot)
    local st = _states[unit]
    if not st then
        return 0
    end
    local slv = st.skills[slot] or 0
    if slv <= 0 then
        return 0
    end
    local prog = Balance.skillProgression
    if slot == "r" then
        return prog.ultMultipliers[math.min(#prog.ultMultipliers, slv)] or 1.0
    end
    return prog.basicMultipliers[math.min(#prog.basicMultipliers, slv)] or 1.0
end

---手动升级技能（校验解锁状态、技能点、等级上限与英雄前置等级）
function SpireSkills.upgradeSkill(unit, slot)
    local st = _states[unit]
    if not st then
        return false, "no_state"
    end
    local prog = Balance.skillProgression
    local maxLv = prog.maxSkillLevels[slot]
    if not maxLv or slot == "d" then
        return false, "invalid_slot"
    end
    if st.skillPoints <= 0 then
        return false, "no_points"
    end
    local cur = st.skills[slot] or 0
    if cur <= 0 then
        return false, "locked"
    end
    if cur >= maxLv then
        return false, "max_level"
    end
    -- R 技能需 6 / 10 / 13 级分段升级；基础技能要求 heroLevel >= cur * 2 - 1
    if slot == "r" then
        local req = cur == 1 and 10 or 13
        if st.level < req then
            return false, "hero_level_low"
        end
    else
        local req = cur * 2 - 1
        if st.level < req then
            return false, "hero_level_low"
        end
    end

    st.skills[slot] = cur + 1
    syncTargeting(unit, st)
    st.skillPoints = st.skillPoints - 1
    EventBus.emit("ON_SPIRE_SKILL_UPGRADED", {
        unit = unit,
        pid = st.pid,
        slot = slot,
        level = st.skills[slot],
        tierBreak = (slot == "r" and st.skills[slot] >= 2) or (slot ~= "r" and (st.skills[slot] == 3 or st.skills[slot] == 5)),
    })
    return true, st.skills[slot]
end

---内部：自动按等级解锁技能，并为 AI 自动分配技能点
local function onHeroLevelChanged(unit, st)
    local prog = Balance.skillProgression
    local hcfg = Balance.heroes[st.heroId]
    local slots = { "q", "w", "e", "d", "r" }
    for i = 1, #slots do
        local s = slots[i]
        local req = prog.unlockLevels[s]
        if req and st.level >= req and (st.skills[s] or 0) == 0 and hcfg.skills[s] ~= nil then
            st.skills[s] = 1
            if Bridge.Unit.addAbility and hcfg.skills[s].id then
                Bridge.Unit.addAbility(unit, Bridge.Util.s2id(activeSkillId(st, s, hcfg.skills[s].id)))
            end
            EventBus.emit("ON_SPIRE_SKILL_UNLOCKED", {
                unit = unit, pid = st.pid, slot = s, heroLevel = st.level,
            })
        end
    end

    -- 刷新法力上限
    st.mana = st.mana + 45
    SpireSkills.syncHeroBaseStats(unit)

    -- AI 伙伴自动加点（霍克优先 W 护盾群疗 -> E 嘲讽破甲 -> R -> Q；输出优先 Q -> R -> W -> E）
    if st.isAI and st.skillPoints > 0 then
        local order = st.heroId == "H004" and { "r", "w", "e", "q" } or { "r", "q", "w", "e" }
        while st.skillPoints > 0 do
            local upgraded = false
            for i = 1, #order do
                if SpireSkills.upgradeSkill(unit, order[i]) then
                    upgraded = true
                    break
                end
            end
            if not upgraded then
                break
            end
        end
    end
end

---增加经验（支持一次跨多级）
function SpireSkills.grantExp(unit, amount)
    local st = _states[unit]
    if not st or not amount or amount <= 0 then
        return 0
    end
    local prog = Balance.skillProgression
    st.exp = st.exp + math.floor(amount)
    local gainedLevels = 0
    while st.level < prog.maxHeroLevel do
        local need = prog.expToNext[st.level] or 999999
        if need <= 0 or st.exp < need then
            break
        end
        st.exp = st.exp - need
        st.level = st.level + 1
        st.skillPoints = st.skillPoints + 1
        gainedLevels = gainedLevels + 1
        onHeroLevelChanged(unit, st)
    end
    return gainedLevels
end

---同步设置等级（供 AI 跟随或测试使用）
function SpireSkills.syncLevelTo(unit, targetLevel)
    local st = _states[unit]
    if not st then
        return
    end
    local cap = math.min(Balance.skillProgression.maxHeroLevel, math.max(1, math.floor(targetLevel)))
    while st.level < cap do
        st.level = st.level + 1
        st.skillPoints = st.skillPoints + 1
        onHeroLevelChanged(unit, st)
    end
end

function SpireSkills.grantSkillPoints(unit, count)
    local st = _states[unit]
    if not st then
        return
    end
    st.skillPoints = st.skillPoints + math.max(0, math.floor(count or 1))
end

---推进冷却与赤龙形态耗蓝（每 0.5s 确定性节拍调用）
function SpireSkills.tick(dt)
    local units = {}
    for u in pairs(_states) do
        units[#units + 1] = u
    end
    table.sort(units, function(a, b)
        return (Bridge.Unit.handleId(a) or 0) < (Bridge.Unit.handleId(b) or 0)
    end)

    for i = 1, #units do
        local u = units[i]
        local st = _states[u]
        if st and st.heroId == "H012" and not Bridge.Unit.isAlive(u) then clearSwordFields(u, st) end
        if st and st.combo then
            st.combo.left = st.combo.left - dt
            if st.combo.left <= 0 or not Bridge.Unit.isAlive(u) then st.combo = nil end
        end
        if st and Bridge.Unit.isAlive(u) then
            for _, s in ipairs({ "q", "w", "e", "r", "d" }) do
                if st.cooldowns[s] > 0 then
                    st.cooldowns[s] = math.max(0, st.cooldowns[s] - dt)
                end
            end
            if (st.dashCd or 0) > 0 then
                st.dashCd = math.max(0, st.dashCd - dt)
            end
            if st.shieldRemain and st.shieldRemain > 0 then
                st.shieldRemain = math.max(0, st.shieldRemain - dt)
                if st.shieldRemain <= 0 then
                    st.shield = 0
                end
            elseif (st.shield or 0) > 0 then
                st.shield = 0
            end
            if st.teamDmgAmpRemain > 0 then
                st.teamDmgAmpRemain = math.max(0, st.teamDmgAmpRemain - dt)
            end
            if st.flags.evo_hawke_auto_shield then
                st.evoAutoShieldTimer = (st.evoAutoShieldTimer or 0) + dt
                if st.evoAutoShieldTimer >= 8.0 then
                    st.evoAutoShieldTimer = 0
                    local mh = Bridge.Unit.getMaxHp(u) or st.maxHpCache or 600
                    applyShield(st, math.floor(mh * 0.12), 4.5)
                end
            end
            -- H011 岁华凌空：由 tick(dt) 统一确定性推进持续时间、每秒 3 层韶光与时序星剑
            if st.heroId == "H011" and (st.incarnationRemain or 0) > 0 then
                st.incarnationRemain = math.max(0, st.incarnationRemain - dt)
                st.incandescenceFrac = (st.incandescenceFrac or 0) + 3.0 * dt
                local whole = math.floor(st.incandescenceFrac)
                if whole >= 1 then
                    st.incandescenceFrac = st.incandescenceFrac - whole
                    addJinhsiIncandescence(u, st, whole)
                end
                if st.flags.jinhsi_w_stasis then
                    st.incarnationSwordAccum = (st.incarnationSwordAccum or 0) + dt
                    if st.incarnationSwordAccum >= 1.0 then
                        st.incarnationSwordAccum = st.incarnationSwordAccum - 1.0
                        local hx, hy = Bridge.Unit.getXY(u)
                        local near = sortedEnemies(Bridge.Player.owner(u), hx or 0, hy or 0, 640, nil)
                        if #near > 0 then
                            local sx, sy = Bridge.Unit.getXY(near[1])
                            if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                                pcall(Bridge.Effect.timed, JINHSI_BOLT_MDX, sx or hx or 0, sy or hy or 0, 0.45, { scale = 1.0, core = true })
                            end
                            local starDmg = SpireSkills.computeSkillDamage(u, "w", 52, 1.0)
                            Damage.fire({ source = u, target = near[1], amount = starDmg, type = "magic", element = "light", isSecondary = true })
                        end
                    end
                end
                if st.incarnationRemain <= 0 then
                    endJinhsiIncarnation(u, false)
                end
            end
            if st.dragonForm then
                local hcfg = Balance.heroes[st.heroId]
                local drain = (hcfg.skills.d and hcfg.skills.d.drainPerSec or 18) * dt
                if (st.skills.e or 0) >= 5 then
                    drain = drain * 0.75
                end
                st.mana = math.max(0, st.mana - drain)
                if st.mana <= 0 then
                    applyDragonMorph(u, st, false)
                end
            else
                st.mana = math.min(st.maxMana, st.mana + 10 * dt)
            end
            syncUnitMana(u, st)
            SpireSkills.syncHeroSpec(u)
        end
    end
end

---清房冷却刷新与状态恢复（AS4）
function SpireSkills.onRoomCleared(unit)
    local st = _states[unit]
    if not st then
        return
    end
    clearSwordFields(unit, st)
    st.combo = nil
    local prevCd = { q = st.cooldowns.q, w = st.cooldowns.w, e = st.cooldowns.e, d = st.cooldowns.d }
    cancelCdrTimer(st, nil)
    st.cooldowns.q = 0
    st.cooldowns.w = 0
    st.cooldowns.e = 0
    st.cooldowns.d = 0
    st.cooldowns.r = st.cooldowns.r * (1.0 - Balance.combat.clearRoomRCdrPct)
    st.dashCd = 0
    st.shield = 0
    st.shieldRemain = 0
    if Bridge.Unit.isAlive(unit) then
        local maxHp = Bridge.Unit.getMaxHp(unit) or st.maxHpCache or 500
        local curHp = Bridge.Unit.getHp(unit) or maxHp
        Bridge.Unit.setHp(unit, math.min(maxHp, math.floor(curHp + maxHp * Balance.combat.clearRoomHealPct)))
        st.mana = math.min(st.maxMana, st.mana + st.maxMana * Balance.combat.clearRoomManaPct)
        syncUnitMana(unit, st)
    end
    -- 清房后仅对确实处于冷却中的已解锁 Q/W/E/D 用「卸载+重挂」可靠刷新原生命令卡灰圈，严禁调坏 DzSetUnitAbilityCool
    local hcfg = Balance.heroes[st.heroId]
    if hcfg and hcfg.skills and not st.isAI and Bridge.Unit and type(Bridge.Unit.resetAbilityCooldown) == "function" then
        for _, slot in ipairs({ "q", "w", "e", "d" }) do
            local sc = hcfg.skills[slot]
            if sc and sc.id and (st.skills[slot] or 0) >= 1 and (prevCd[slot] or 0) > 0.1 then
                pcall(Bridge.Unit.resetAbilityCooldown, unit, Bridge.Util.s2id(activeSkillId(st, slot, sc.id)))
            end
        end
    end
end

---缩短全部冷却（供疾雷羁绊/超频祝福/星能泉涌阵等调用）
function SpireSkills.reduceCooldowns(unit, sec)
    local st = _states[unit]
    if not st or not sec or sec <= 0 then
        return
    end
    local hcfg = Balance.heroes[st.heroId]
    for _, s in ipairs({ "q", "w", "e", "r" }) do
        local before = st.cooldowns[s] or 0
        if before > 0 then
            local after = math.max(0, before - sec)
            st.cooldowns[s] = after
            local sc = hcfg and hcfg.skills and hcfg.skills[s]
            if not st.isAI and sc and sc.id and (st.skills[s] or 0) >= 1 then
                if after <= 0.1 then
                    cancelCdrTimer(st, s)
                    if Bridge.Unit and type(Bridge.Unit.resetAbilityCooldown) == "function" then
                        pcall(Bridge.Unit.resetAbilityCooldown, unit, Bridge.Util.s2id(activeSkillId(st, s, sc.id)))
                    end
                else
                    scheduleCdrRefresh(unit, st, s, sc.id, after, sc.cd or 6.0)
                end
            end
        end
    end
end

---计算有效冷却（吃 CDR 上限 50%）
local function effectiveCooldown(st, baseCd)
    local totals = AttrManager.getTotal(st.attrKey) or {}
    local cdr = math.min(Balance.attrCaps.cdr, math.max(0, totals.cdr or 0))
    return math.max(0.8, baseCd * (1.0 - cdr / 100.0))
end

---计算统一技能伤害（严格走 AS8 五大乘区公式）
function SpireSkills.computeSkillDamage(unit, slot, baseDmg, extraMult)
    local st = _states[unit]
    if not st then
        return 0
    end
    local hcfg = Balance.heroes[st.heroId]
    if not hcfg then
        return 0
    end
    local totals = AttrManager.getTotal(st.attrKey) or {}
    local primary = totals[hcfg.primary] or 20
    local skillLvMult = SpireSkills.getSkillMultiplier(unit, slot)
    local aiMult = st.isAI and (hcfg.aiScale.dmg or 0.60) or 1.0
    local primaryMult = 1.0 + primary / Balance.combat.primaryDivisor
    local ampMult = 1.0 + ((totals.spellAmp or 0) + (totals.dmgPct or 0)) / 100.0
    if st.teamDmgAmpRemain > 0 then
        ampMult = ampMult * 1.22
    end
    local dmg = baseDmg * skillLvMult * aiMult * primaryMult * ampMult * (extraMult or 1.0)
    return math.max(1, math.floor(dmg + 0.5))
end

-- 只保存施法者自己的命中集合。结算按本次目标数组遍历，绝不按散列表顺序选取落点。
local function matchCombo(st, slot, targets, rule)
    if slot == rule.opener then
        local marks = {}
        for i = 1, #targets do marks[targets[i]] = true end
        st.combo = #targets > 0 and { left = Balance.comboWindow, marks = marks } or nil
    elseif slot == rule.finisher and st.combo then
        local hits = {}
        for i = 1, #targets do
            if st.combo.marks[targets[i]] then hits[#hits+1] = targets[i] end
        end
        if #hits > 0 then
            local marks = st.combo.marks
            st.combo = nil
            return hits, marks
        end
    end
end

local function swordField(unit, st, slot, tx, ty, radius, pool, raw, lv)
    -- 每个剑阵独立推进。新施法只打断升空动作，不取消已放出的剑雨。
    stopSwordField(unit, st, slot)
    local ult = slot == "r"
    local owner = Bridge.Player.owner(unit)
    local ch = { seq = st.castSequence }
    st.swordFields = st.swordFields or {}
    st.swordFields[slot] = ch
    if ult then
        if Bridge.Unit.enableFly then Bridge.Unit.enableFly(unit) end
        if Bridge.Unit.setFlyHeight then Bridge.Unit.setFlyHeight(unit, 145, 490) end
    end
    local step = 0
    ch.timer = Bridge.Timer.every(0.05, function()
        if st.swordFields[slot] ~= ch then return false end
        if _states[unit] ~= st or Match.isOver() or not Bridge.Unit.isAlive(unit) then
            clearSwordFields(unit, st)
            return false
        end
        step = step + 1
        if ult and st.castSequence == ch.seq then
            -- 0.20 秒接过 ANcl，后续雨落、悬停和收势在同一段非循环动作中。
            if step == 4 and Bridge.Unit.setAnimation then
                Bridge.Unit.setAnimation(unit, "spell slam")
            elseif step == 16 and Bridge.Unit.setFlyHeight then
                -- 0.80 秒开始下降，在 1.15 秒终击处落地。
                Bridge.Unit.setFlyHeight(unit, 0, 145 / 0.35)
            end
        end
        local weight
        if not ult and step == 9 then weight = 0.75
        elseif ult and step == 11 then weight = 0.35
        elseif ult and step == 23 then weight = 0.45 + 0.15 * (lv - 1) end
        if weight then
            local hits = sortedEnemies(owner, tx, ty, radius, pool)
            local settled = 0
            for i = 1, #hits do
                if st.swordFields[slot] ~= ch then return false end
                local tgt = hits[i]
                local amount = math.max(1, math.floor(raw * weight))
                local vuln = BuffManager.get(tgt, "hawke_vuln") or BuffManager.get(tgt, "dafeiyu_vuln")
                    or BuffManager.get(tgt, "jinhsi_vuln") or BuffManager.get(tgt, "astral_vuln")
                local sunder = BuffManager.get(tgt, "warlord_sunder")
                if vuln and vuln.data then amount = math.floor(amount * (1 + (vuln.data.vulnPct or 0))) end
                if sunder and sunder.data then amount = math.floor(amount * (1 + (sunder.data.vulnPct or 0))) end
                local dealt = Damage.fire({source = unit, target = tgt, amount = amount, type = "magic",
                    element = "light", isSkill = true, skipPipelineSpellAmp = true})
                if dealt > 0 then settled = settled + 1 end
            end
            -- 同段群命中只通知一次。伤害回调也可能结束对局或替换当前剑阵。
            if st.swordFields[slot] ~= ch then return false end
            if not Match.isOver() and Bridge.Unit.isAlive(unit) then
                EventBus.emit("ON_SWORD_FIELD_STEP", {
                    unit = unit, pid = st.pid, slot = slot, tx = tx, ty = ty,
                    final = not ult or step == 23, hits = settled,
                })
            end
        end
        if step >= (ult and 23 or 9) then
            stopSwordField(unit, st, slot, true)
            return false
        end
    end)
end

---施放技能（核心入口：校验解锁、冷却、法力，并分发 9 英雄差异化效果）
---@param unit any
---@param slot string "q"|"w"|"e"|"r"|"d"
---@param opts table|nil { tx?, ty?, enemies?, allies? }
function SpireSkills.cast(unit, slot, opts)
    local st = _states[unit]
    if not st then
        return false, "no_state"
    end
    if not Bridge.Unit.isAlive(unit) then
        return false, "dead"
    end
    local hcfg = Balance.heroes[st.heroId]
    local scfg = hcfg and hcfg.skills[slot]
    if not scfg then
        return false, "no_skill"
    end
    -- 反例强拦截：未解锁技能严禁施放
    if (st.skills[slot] or 0) <= 0 then
        return false, "locked"
    end
    opts = opts or {}
    -- 原生施法允许 0.25s 帧对齐容差，其余情况一律严格拦截未转好的技能（杜绝 0 CD 连发！）
    local cdTol = opts.fromNative and 0.25 or 0.01
    if (st.cooldowns[slot] or 0) > cdTol then
        return false, "cooldown"
    end

    -- 赤龙骑士 D 变身专属校验（调用真实 Reverse Bear Form 变身 H006）
    if slot == "d" and st.heroId == "H005" then
        if not st.dragonForm then
            if st.mana < st.maxMana * (scfg.minManaPct or 0.50) then
                return false, "low_mana_for_dragon"
            end
            applyDragonMorph(unit, st, true)
        else
            applyDragonMorph(unit, st, false)
        end
        st.castSequence = (st.castSequence or 0) + 1
        st.cooldowns.d = scfg.cd or 4.0
        local dx, dy = Bridge.Unit.getXY(unit)
        SpireSkills.syncHeroSpec(unit)
        EventBus.emit("ON_SPELL_CAST", {
            unit = unit, caster = unit, heroId = st.heroId, isAI = st.isAI,
            pid = st.pid, slot = "d", tx = dx, ty = dy, dragonForm = st.dragonForm,
        })
        return true, { dragonForm = st.dragonForm }
    end

    local mpCost = scfg.mp or 0
    if st.flags.mech_mana_surge then
        mpCost = math.floor(mpCost * 0.75)
    end
    if not opts.fromNative then
        if st.mana < mpCost then
            return false, "low_mana"
        end
        st.mana = st.mana - mpCost
    else
        st.mana = math.max(0, st.mana - mpCost)
    end
    local baseCd = scfg.cd or 6.0
    st.castSequence = (st.castSequence or 0) + 1
    if st.heroId == "H012" and st.swordFields and st.swordFields.r and Bridge.Unit.setFlyHeight then
        -- 新动作接管角色，已生成的剑阵保留自己的伤害时钟。
        Bridge.Unit.setFlyHeight(unit, 0, 0)
    end
    local effCd = effectiveCooldown(st, baseCd)
    st.cooldowns[slot] = effCd
    -- 绝不在 SPELL_EFFECT 期间调用 DzSetUnitAbilityCool（KKWE 传 nil maxCool 会把原生 CD 清零！）
    -- 放任 War3 原生 acdn 走完整灰圈；仅在拥有 CDR 缩减时由确定性定时器提前刷新原生技能！
    if scfg.id and not st.isAI then
        scheduleCdrRefresh(unit, st, slot, scfg.id, effCd, baseCd)
    end
    syncUnitMana(unit, st)

    -- 原生施法在施法点之前已按 aani 起手，不能在 SPELL_EFFECT 再从第 0 帧重播。
    -- Lua 直接施法（伙伴）没有原生前摇。持续引导走各自的保活逻辑。
    local sustained = (slot == "r" and (st.heroId == "H009" or st.heroId == "H010" or st.heroId == "H011")) or (slot == "w" and st.heroId == "H011")
    if not opts.fromNative and Bridge.Unit.setAnimation and not sustained then
        if st.isAI and Bridge.Unit.setFacing and opts.tx and opts.ty then
            local ox, oy = Bridge.Unit.getXY(unit)
            Bridge.Unit.setFacing(unit, math.deg(math.atan(opts.ty-oy, opts.tx-ox)) % 360)
        end
        Bridge.Unit.setAnimation(unit, scfg.animation)
    end
    local ux, uy = Bridge.Unit.getXY(unit)
    local castFromX, castFromY = ux or 0, uy or 0
    local actualRadius, actualReach, actualHalfW, castYaw = nil, nil, nil, nil
    local jinhsiBeam, jinhsiIncarnation = nil, nil
    local tx, ty = opts.tx or ux or 0, opts.ty or uy or 0
    local slv = st.skills[slot]
    -- 原生指示圈、伙伴选点和伤害判定共用同一份射程。零射程始终以自身为圆心。
    local reachLimit = st.dragonForm and scfg.dragonRange or scfg.castRange
    local radius = areaFor(st, slot)
    local links
    local dx, dy = tx - ux, ty - uy
    local dist = math.sqrt(dx*dx + dy*dy)
    if reachLimit == 0 or not (dist < math.huge) then
        tx, ty = ux, uy
    elseif dist > reachLimit then
        tx, ty = ux + dx * reachLimit / dist, uy + dy * reachLimit / dist
    end
    actualRadius = radius
    if (st.heroId == "H001" or st.heroId == "H012") and slot == "w" and not st.isAI then
        tx, ty = safeLeap(unit, st, ux, uy, tx, ty)
    end
    local targets
    if slot == "q" and (st.heroId == "H007" or (st.heroId == "H005" and st.dragonForm)) then
        local ang, yaw = resolveCastAngle(unit, ux, uy, tx, ty, opts.fromNative)
        local fan = st.heroId == "H005"
        castYaw, actualReach, actualHalfW = yaw, reachLimit, fan and scfg.dragonWidth or scfg.halfWidth
        local dx, dy = math.cos(ang), math.sin(ang)
        -- 裂箭沿途贯穿，在选点开花。圆心钳在射程内，重叠处只命中一次。
        if fan then
            actualRadius = nil
        else
            local burstDist = math.min(actualReach, math.sqrt((tx-ux)^2 + (ty-uy)^2))
            tx, ty = ux + dx*burstDist, uy + dy*burstDist
            actualRadius = radius
        end
        local nearby = sortedEnemies(Bridge.Player.owner(unit), ux, uy, actualReach + math.max(radius, actualHalfW), opts.enemies)
        targets = {}
        for i = 1, #nearby do
            local x, y = Bridge.Unit.getXY(nearby[i])
            local along = (x-ux)*dx + (y-uy)*dy
            local across = math.abs((x-ux)*dy - (y-uy)*dx)
            local width = fan and (55 + (actualHalfW-55)*math.max(0, along)/actualReach) or actualHalfW
            local burst = not fan and (x-tx)^2 + (y-ty)^2 <= radius^2
            if burst or (along >= 0 and along <= actualReach and across <= width) then
                targets[#targets+1] = nearby[i]
            end
        end
    elseif radius == 0 or (slot == "q" and scfg.halfWidth) or (st.heroId == "H001" and slot == "e" and slv < 3) then
        actualRadius, targets = nil, {}
    else
        targets = sortedEnemies(Bridge.Player.owner(unit), tx, ty, radius, opts.enemies)
    end
    local allies = opts.allies or collectAllies(unit)
    local totalDealt = 0
    local totalHealed = 0
    local shieldGranted = 0

    -- 英雄特化机制与 Lv.3 / Lv.5 质变突破
    local extraMult = 1.0
    local elem = scfg.element
    local giantSword = false
    local forceCrit = false
    local dmgType = "magic"

    local fieldDamage, fullSwordForce
    if st.heroId == "H012" then
        local force = st.swordForce
        if slot == "q" or slot == "w" then
            if slot == "q" and force == 6 then extraMult = st.flags.sg_glint and 1.60 or 1.30 end
            local awakened = (slot == "q" and st.flags.sg_glint) or (slot == "w" and st.flags.sg_mirror)
            if #targets > 0 then setSwordForce(unit, st, force + (awakened and 3 or 2)) end
        else
            if slot == "e" then
                fullSwordForce = force == 6
                extraMult = 1 + force * (st.flags.sg_return and 0.16 or 0.12)
                setSwordForce(unit, st, force == 6 and st.flags.sg_return and 2 or 0)
                if force == 6 then
                    st.mana = math.min(st.maxMana, st.mana + 25)
                    syncUnitMana(unit, st)
                end
            else
                setSwordForce(unit, st, 6)
            end
            local raw = SpireSkills.computeSkillDamage(unit, slot, scfg.baseDmg, extraMult)
            fieldDamage = math.max(1, math.floor(raw * (slot == "r" and 0.20 or 0.25)))
            swordField(unit, st, slot, tx, ty, radius, opts.enemies, raw, slv)
        end
    elseif st.heroId == "H001" then
        if slot == "q" then
            if slv >= 3 then extraMult = extraMult * 1.18 end
            if slv >= 5 then extraMult = extraMult * 1.15; dmgType = "true" end -- Lv.5 破甲直伤
            if st.flags.warlord_q_wave then extraMult = extraMult * 1.30 end
        elseif slot == "w" then
            if st.flags.warlord_w_aftershock then extraMult = extraMult * 1.35 end
            local sunderVuln = (scfg.sunderPct or 0.18) + (slv >= 5 and 0.20 or 0)
            for i = 1, #targets do
                local tgt = targets[i]
                BuffManager.apply(tgt, {
                    key = "warlord_sunder",
                    duration = 5.0,
                    data = { vulnPct = sunderVuln },
                })
                -- Lv.3 砸地聚怪：将命中的非 Boss 怪物拉近落点
                if slv >= 3 and not (Entity.hasTag and Entity.hasTag(tgt, "boss")) and Bridge.Unit.setXY then
                    local ex, ey = Bridge.Unit.getXY(tgt)
                    Bridge.Unit.setXY(tgt, tx + ((ex or tx) - tx) * 0.35, ty + ((ey or ty) - ty) * 0.35)
                end
            end
        elseif slot == "e" then
            local maxHp = Bridge.Unit.getMaxHp(unit) or 600
            local curHp = Bridge.Unit.getHp(unit) or maxHp
            local cost = math.floor(curHp * (scfg.hpCostPct or 0.12))
            Bridge.Unit.setHp(unit, math.max(1, curHp - cost))
            shieldGranted = applyShield(st, math.floor(maxHp * (scfg.shieldPct or 0.24) * SpireSkills.getSkillMultiplier(unit, "e")), scfg.dur or 6.0)
            -- Lv.3 破盾反震：立即震伤周身敌军；Lv.5 赋予移速/攻速霸体增益
            if slv >= 3 and #targets > 0 then
                local shockDmg = math.max(30, math.floor(shieldGranted * 0.65))
                for i = 1, #targets do
                    Damage.fire({ source = unit, target = targets[i], amount = shockDmg, type = "magic", element = "fire", isSecondary = true })
                end
            end
            if slv >= 5 then
                BuffManager.apply(unit, {
                    key = "warlord_unstoppable",
                    duration = scfg.dur or 6.0,
                    onAttach = function()
                        AttrManager.setSource(st.attrKey, "spire_skill_buff", { spd = 45, dmgReduce = 10 })
                        SpireSkills.syncHeroBaseStats(unit)
                    end,
                    onDetach = function()
                        AttrManager.removeSource(st.attrKey, "spire_skill_buff")
                        if Bridge.Unit.isAlive(unit) then SpireSkills.syncHeroBaseStats(unit) end
                    end,
                })
            end
        elseif slot == "r" then
            if slv >= 2 then extraMult = extraMult * 1.15 end
        end
    elseif st.heroId == "H004" then
        -- 铁幕统帅·霍克（专职抗伤/群疗/护盾/嘲讽破甲；Q/R 附带光元素支持元素试炼）
        if slot == "q" or slot == "r" then
            elem = elem or "light"
        end
        local healScale = (st.isAI and hcfg.aiScale.healPower or 1.0) * SpireSkills.getSkillMultiplier(unit, slot)
        if slot == "w" and st.flags.hawke_w_fortress then
            healScale = healScale * 1.40
        end
        if slot == "q" or slot == "w" or slot == "r" then
            local healPct = scfg.allyHealPct or scfg.healPct or 0.10
            local shPct = scfg.teamShieldPct or scfg.allyShieldPct or scfg.shieldPct or 0.14
            for i = 1, #allies do
                local a = allies[i]
                if a ~= nil and Bridge.Unit.isAlive(a) then
                    local amax = Bridge.Unit.getMaxHp(a) or 600
                    local acur = Bridge.Unit.getHp(a) or amax
                    local selfMod = (a == unit and st.isAI) and 0.55 or 1.0
                    local hAmt = math.floor(amax * healPct * math.min(1.6, healScale) * selfMod)
                    Bridge.Unit.setHp(a, math.min(amax, acur + hAmt))
                    totalHealed = totalHealed + hAmt
                    local ast = _states[a]
                    if ast then
                        local shAmt = math.floor(amax * shPct * math.min(1.4, healScale) * selfMod)
                        applyShield(ast, shAmt, scfg.dur or 5.5)
                        shieldGranted = shieldGranted + shAmt
                        if slot == "r" then
                            ast.teamDmgAmpRemain = math.max(ast.teamDmgAmpRemain or 0, scfg.dur or 7.0)
                        end
                    end
                end
            end
        elseif slot == "e" then
            -- 威慑破甲：强嘲（下发攻击霍克指令）+ 易伤 Buff
            local vuln = (scfg.vulnPct or 0.22) + (st.flags.hawke_e_shatter and 0.18 or 0)
            for i = 1, #targets do
                local tgt = targets[i]
                BuffManager.apply(tgt, {
                    key = "hawke_vuln",
                    duration = 5.0,
                    data = { vulnPct = vuln, tauntBy = unit },
                })
                if Bridge.Unit.issueAttackTarget then
                    Bridge.Unit.issueAttackTarget(tgt, unit)
                end
            end
        end
    elseif st.heroId == "H005" then
        if st.dragonForm then
            extraMult = extraMult * (scfg.dragonMult or 1.30)
            if st.flags.dk_endless_flame then extraMult = extraMult * 1.28 end
        elseif slot == "q" or slot == "w" then
            -- 人形态回蓝蓄龙能
            local gain = (slv >= 3) and 38 or 28
            st.mana = math.min(st.maxMana, st.mana + gain)
            syncUnitMana(unit, st)
        end
        if slot == "q" and st.flags.dk_breath_nova then
            extraMult = extraMult * 1.25
            elem = "fire"
        elseif slot == "e" then
            -- 龙焰领域：施加龙鳞护盾
            local maxHp = Bridge.Unit.getMaxHp(unit) or 600
            shieldGranted = applyShield(st, math.floor(maxHp * (scfg.shieldPct or 0.18) * math.min(1.6, SpireSkills.getSkillMultiplier(unit, "e"))), scfg.dur or 6.0)
        end
    elseif st.heroId == "H007" then
        if slot == "q" then
            if slv >= 3 then extraMult = extraMult * 1.20 end
            if slv >= 5 then forceCrit = true end
            if st.flags.ranger_q_return then extraMult = extraMult * 1.55 end
        elseif slot == "w" then
            if st.flags.ranger_e_reset then extraMult = extraMult * 1.25 end
        elseif slot == "e" then
            -- 逐风步：施加移速/攻速/暴击增益 Buff + 触发分裂风箭伤害
            local dur = scfg.dur or 4.5
            local spdB = (scfg.spdBonus or 60) + (slv >= 3 and 25 or 0)
            local aspdB = (scfg.aspdPct or 35) + (slv >= 5 and 20 or 0)
            local critB = st.flags.ranger_e_reset and 20 or 0
            st.teamDmgAmpRemain = math.max(st.teamDmgAmpRemain or 0, dur)
            BuffManager.apply(unit, {
                key = "ranger_windstep",
                duration = dur,
                onAttach = function()
                    AttrManager.setSource(st.attrKey, "spire_skill_buff", { spd = spdB, aspd = aspdB, crit = critB, spellCrit = critB })
                    SpireSkills.syncHeroBaseStats(unit)
                end,
                onDetach = function()
                    AttrManager.removeSource(st.attrKey, "spire_skill_buff")
                    if Bridge.Unit.isAlive(unit) then SpireSkills.syncHeroBaseStats(unit) end
                end,
            })
            links = {}
            for i = #targets, 4, -1 do targets[i] = nil end
            for i, enemy in ipairs(targets) do
                local x, y = Bridge.Unit.getXY(enemy)
                links[i] = {ux, uy, x, y}
            end
            if #targets > 0 then
                local trapDmg = SpireSkills.computeSkillDamage(unit, "e", 52, 1.0)
                for i = 1, math.min(3, #targets) do
                    local res = Damage.fire({ source = unit, target = targets[i], amount = trapDmg, type = "magic", element = "frost", isSecondary = true })
                    totalDealt = totalDealt + (type(res) == "number" and res or 0)
                end
            end
        end
    elseif st.heroId == "H008" then
        if slot == "q" then
            st.qiStacks = st.qiStacks + 1
            local threshold = st.flags.si_q_instant_giant and 1 or 2
            if st.qiStacks >= threshold then
                st.qiStacks = 0
                giantSword = true
                extraMult = extraMult * (1.0 + (scfg.giantSwordBonus or 0.55))
                if st.flags.si_q_instant_giant then
                    extraMult = extraMult * 1.15
                end
            end
        elseif slot == "w" then
            if st.flags.si_w_twin_blades then
                elem = "thunder"
                extraMult = extraMult * 1.45
            else
                elem = scfg.elements[st.swordElementIdx] or "thunder"
                st.swordElementIdx = (st.swordElementIdx % #scfg.elements) + 1
            end
        elseif slot == "e" then
            -- 青莲剑心：根据当前血量赋予高血极速 / 低血技攻强化 + 护体剑盾
            local dur = scfg.dur or 5.0
            local maxHp = math.max(1, Bridge.Unit.getMaxHp(unit) or 600)
            local hpPct = math.max(0, math.min(1, (Bridge.Unit.getHp(unit) or maxHp) / maxHp))
            local aspdB = math.floor((scfg.aspdPct or 30) * (0.6 + hpPct * 0.8))
            local ampB = math.floor((scfg.skillAmpPct or 24) * (1.4 - hpPct * 0.6) * SpireSkills.getSkillMultiplier(unit, "e"))
            shieldGranted = applyShield(st, math.floor(maxHp * 0.14), dur)
            BuffManager.apply(unit, {
                key = "si_lotus_heart",
                duration = dur,
                onAttach = function()
                    AttrManager.setSource(st.attrKey, "spire_skill_buff", { aspd = aspdB, spellAmp = ampB, spd = 35 })
                    SpireSkills.syncHeroBaseStats(unit)
                end,
                onDetach = function()
                    AttrManager.removeSource(st.attrKey, "spire_skill_buff")
                    if Bridge.Unit.isAlive(unit) then SpireSkills.syncHeroBaseStats(unit) end
                end,
            })
        end
    elseif st.heroId == "H009" then
        -- 被动《星辉过载》：每次施法叠 1 层（上限 4 层，法强+6%/移速+4%）；满 4 层下次 Q/W 触发星爆并回 15% 蓝
        local overcharged = false
        if (slot == "q" or slot == "w") and (st.astralStacks or 0) >= 4 then
            overcharged = true
            st.astralStacks = 0
            extraMult = extraMult * 1.35
            st.mana = math.min(st.maxMana, st.mana + math.floor(st.maxMana * 0.15))
            syncUnitMana(unit, st)
            AttrManager.removeSource(st.attrKey, "spire_astral_passive")
            SpireSkills.syncHeroBaseStats(unit)
        else
            st.astralStacks = math.min(4, (st.astralStacks or 0) + 1)
            local bspd = math.floor((Balance.heroes.H009.base.spd or 315) * 0.04 * st.astralStacks)
            AttrManager.setSource(st.attrKey, "spire_astral_passive", {
                spellAmp = st.astralStacks * 6,
                spd = bspd,
            })
            SpireSkills.syncHeroBaseStats(unit)
        end

        if slot == "q" then
            -- Q《星芒折射》：沿施法直线穿透 + 折射弹射 + Lv.5 挂星印（大招增伤 +28%）
            local ux, uy = Bridge.Unit.getXY(unit)
            ux, uy = ux or 0, uy or 0
            local ang, yaw = resolveCastAngle(unit, ux, uy, tx, ty, opts.fromNative)
            local fx, fy = math.cos(ang), math.sin(ang)
            castYaw, actualReach, actualHalfW, actualRadius = yaw, reachLimit, scfg.halfWidth, nil
            local cap = (slv >= 3 and 4 or 2) * (st.flags.astral_q_prism and 2 or 1)
            local pool = sortedEnemies(Bridge.Player.owner(unit), ux, uy, reachLimit + scfg.bounceRange, opts.enemies)
            local hit, ax, ay, tip = {}, nil, nil, -1
            for _, e in ipairs(pool) do
                local x, y = Bridge.Unit.getXY(e)
                local d = (x-ux)*fx + (y-uy)*fy
                if d >= 0 and d <= reachLimit and math.abs((x-ux)*fy - (y-uy)*fx) <= actualHalfW then
                    targets[#targets+1], hit[e] = e, true
                    if d > tip then tip, ax, ay = d, x, y end
                end
            end
            -- 从最远命中点逐跳寻找最近的未命中单位。同距离按已排序的 handleId 决胜。
            links = {}
            while ax and #links < cap do
                local best, bx, by, bestSq
                for _, e in ipairs(pool) do
                    if not hit[e] then
                        local x, y = Bridge.Unit.getXY(e)
                        local d2 = (x-ax)^2 + (y-ay)^2
                        if d2 <= scfg.bounceRange^2 and (not bestSq or d2 < bestSq) then
                            best, bx, by, bestSq = e, x, y, d2
                        end
                    end
                end
                if not best then break end
                targets[#targets+1], hit[best] = best, true
                links[#links+1] = {ax, ay, bx, by}
                ax, ay = bx, by
            end
            if st.flags.astral_q_prism then
                extraMult = extraMult * 1.30
            end
            if slv >= 5 then
                for i = 1, #targets do
                    BuffManager.apply(targets[i], {
                        key = "astral_star_mark",
                        duration = 5.0,
                        data = { beamBonus = 0.28 },
                    })
                end
            end
        elseif slot == "w" then
            -- W《星穹引力环》：八芒星环牵引聚怪 + 范围扩大（Lv.3）+ 易伤（Lv.5）+ 专属觉醒灼烧星阵
            local pullRad = radius
            for i = 1, #targets do
                local tgt = targets[i]
                if not (Entity.hasTag and Entity.hasTag(tgt, "boss")) and Bridge.Unit.setXY then
                    local ex, ey = Bridge.Unit.getXY(tgt)
                    local nx, ny = clampToRoom(tx + ((ex or tx) - tx) * 0.28, ty + ((ey or ty) - ty) * 0.28)
                    Bridge.Unit.setXY(tgt, nx, ny)
                end
                if slv >= 5 then
                    BuffManager.apply(tgt, {
                        key = "astral_vuln",
                        duration = 2.5,
                        data = { vulnPct = 0.20 },
                    })
                end
            end
            if st.flags.astral_w_burn and Bridge.Timer and type(Bridge.Timer.after) == "function" then
                local burnDmg = SpireSkills.computeSkillDamage(unit, "w", 38, 1.0)
                local wOwner = Bridge.Player.owner(unit)
                for bTick = 1, 3 do
                    Bridge.Timer.after(bTick * 0.75, function()
                        if not Bridge.Unit.isAlive(unit) then return end
                        local btgts = sortedEnemies(wOwner, tx, ty, pullRad, opts.enemies)
                        for bi = 1, #btgts do
                            Damage.fire({ source = unit, target = btgts[bi], amount = burnDmg, type = "magic", element = "light", isSecondary = true })
                        end
                    end)
                end
            end
        elseif slot == "e" then
            -- E《光翼瞬步》：安全钳制瞬步位移 + 星盾 + 移速/法暴强化 + Lv.3 落地光爆 + Lv.5 返还 Q 50% CD
            local ux, uy = Bridge.Unit.getXY(unit)
            ux, uy = ux or 0, uy or 0
            castFromX, castFromY = ux, uy
            local dstX, dstY = safeLeap(unit, st, ux, uy, tx, ty)
            actualRadius = slv >= 3 and 260 or nil
            tx, ty = dstX, dstY
            local maxHp = math.max(1, Bridge.Unit.getMaxHp(unit) or 520)
            -- E 护盾为「刷新护盾」且随 4.5s Buff 到期消失，严禁无限累加！
            shieldGranted = applyShield(st, math.floor(maxHp * (scfg.shieldPct or 0.22) * SpireSkills.getSkillMultiplier(unit, "e")), scfg.dur or 4.5)
            BuffManager.apply(unit, {
                key = "astral_wings",
                duration = scfg.dur or 4.5,
                onAttach = function()
                    AttrManager.setSource(st.attrKey, "spire_skill_buff", {
                        spd = scfg.spdBonus or 55,
                        spellCrit = scfg.spellCritPct or 18,
                    })
                    SpireSkills.syncHeroBaseStats(unit)
                end,
                onDetach = function()
                    AttrManager.removeSource(st.attrKey, "spire_skill_buff")
                    if Bridge.Unit.isAlive(unit) then SpireSkills.syncHeroBaseStats(unit) end
                end,
            })
            if slv >= 3 then
                local landTargets = sortedEnemies(Bridge.Player.owner(unit), dstX, dstY, 260, opts.enemies)
                local popDmg = SpireSkills.computeSkillDamage(unit, "e", 64, 1.0)
                targets = landTargets
                for i = 1, #landTargets do
                    local lt = landTargets[i]
                    local res = Damage.fire({
                        source = unit, target = lt, amount = popDmg,
                        type = "magic", element = "light", isSecondary = true,
                    })
                    totalDealt = totalDealt + (type(res) == "number" and res or popDmg)
                    if not (Entity.hasTag and Entity.hasTag(lt, "boss")) and Bridge.Unit.setXY then
                        local lx, ly = Bridge.Unit.getXY(lt)
                        local kx, ky = (lx or dstX) - dstX, (ly or dstY) - dstY
                        local kd = math.sqrt(kx * kx + ky * ky)
                        if kd < 1 then kx, ky, kd = 1, 0, 1 end
                        local px, py = clampToRoom((lx or dstX) + (kx / kd) * 120, (ly or dstY) + (ky / kd) * 120)
                        Bridge.Unit.setXY(lt, px, py)
                    end
                end
            end
            if slv >= 5 and (st.cooldowns.q or 0) > 0 then
                st.cooldowns.q = st.cooldowns.q * 0.50
                if not st.isAI and hcfg.skills.q and hcfg.skills.q.id then
                    scheduleCdrRefresh(unit, st, "q", hcfg.skills.q.id, st.cooldowns.q, hcfg.skills.q.cd or 4.8)
                end
            end
        elseif slot == "r" then
            -- R《天穹极光·星冠扫射》：升空至高度 220，从额心星冠单句柄 3D 光波持续扫射周边敌人 4.0~5.0 秒！
            stopAstralBeam(unit, true)
            local BEAM_BASE_LEN = 760.0   -- 与 AstralBeamRay.mdx 沿 +X 轴实际几何长度 0..760 严格一致
            local LIFT_HEIGHT = 220.0
            local LIFT_RATE = 550.0       -- 220 / 550 = 0.40s，与 SetUnitFlyHeight 同步
            local HEAD_Z_OFFSET = 126.0   -- 匹配 V2 AstralMaiden.mdx (usca=1.15) 额心星冠高度
            local HEAD_FWD_OFFSET = 14.0  -- 额心向前微偏，确保炮口法阵清晰立于星冠前方不穿脸
            local IMPACT_Z_OFFSET = 10.0

            local sweepDur = (slv >= 2 and 4.5 or (scfg.sweepDur or 4.0)) + (st.flags.astral_r_eternal and 1.0 or 0.0)
            local beamRange = scfg.radius or 680
            local beamHalfW = slv >= 2 and 125 or 100
            local beamThick = slv >= 2 and 1.18 or 1.0
            local maxHp = math.max(1, Bridge.Unit.getMaxHp(unit) or 520)
            shieldGranted = applyShield(st, math.floor(maxHp * 0.22), sweepDur + 0.5)
            st.beaming = true
            st.beamRemain = sweepDur
            AttrManager.setSource(st.attrKey, "spire_astral_ult", { dmgReduce = 40 })
            SpireSkills.syncHeroBaseStats(unit)

            if Bridge.Unit.enableFly then pcall(Bridge.Unit.enableFly, unit) end
            if Bridge.Unit.setFlyHeight then pcall(Bridge.Unit.setFlyHeight, unit, LIFT_HEIGHT, LIFT_RATE) end
            if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, unit, "spell channel") end

            local function getTerZ(x, y)
                if Bridge.Effect and type(Bridge.Effect.getTerrainZ) == "function" then
                    return Bridge.Effect.getTerrainZ(x, y) or 0
                end
                return 0
            end

            local hx0, hy0 = Bridge.Unit.getXY(unit)
            hx0, hy0 = hx0 or tx or 0, hy0 or ty or 0
            local enemyPool = opts.enemies
            local casterOwner = Bridge.Player.owner(unit)

            -- 创建光束句柄前先锁定首个目标方向，彻底消除首帧误朝正东闪现 1 帧的问题！
            local firstNear = sortedEnemies(casterOwner, hx0, hy0, beamRange, enemyPool)
            local curYaw = Bridge.Unit.getFacing and Bridge.Unit.getFacing(unit) or 0
            local curHitDist = 380
            if #firstNear > 0 then
                local fx1, fy1 = Bridge.Unit.getXY(firstNear[1])
                local adx, ady = (fx1 or hx0) - hx0, (fy1 or hy0) - hy0
                curHitDist = math.max(140, math.min(beamRange, math.sqrt(adx * adx + ady * ady)))
                if math.abs(adx) > 1 or math.abs(ady) > 1 then
                    curYaw = math.deg(math.atan(ady, adx))
                end
            elseif (math.abs((tx or hx0) - hx0) > 1 or math.abs((ty or hy0) - hy0) > 1) then
                curYaw = math.deg(math.atan(ty - hy0, tx - hx0))
            end
            if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, unit, curYaw) end

            local rad0 = math.rad(curYaw)
            local srcX0 = hx0 + math.cos(rad0) * HEAD_FWD_OFFSET
            local srcY0 = hy0 + math.sin(rad0) * HEAD_FWD_OFFSET
            local hitX0 = hx0 + math.cos(rad0) * curHitDist
            local hitY0 = hy0 + math.sin(rad0) * curHitDist
            local terSrc0 = getTerZ(srcX0, srcY0)
            local terHit0 = getTerZ(hitX0, hitY0)
            local srcZ0 = terSrc0 + HEAD_Z_OFFSET
            local hitZ0 = terHit0 + IMPACT_Z_OFFSET
            local hDist0 = math.max(80, math.sqrt((hitX0 - srcX0) * (hitX0 - srcX0) + (hitY0 - srcY0) * (hitY0 - srcY0)))
            local dropZ0 = math.max(10, srcZ0 - hitZ0)
            local dist3D0 = math.sqrt(hDist0 * hDist0 + dropZ0 * dropZ0)
            local initPitch = math.deg(math.atan(dropZ0, hDist0))
            local initScaleX = math.max(0.22, math.min(1.25, dist3D0 / BEAM_BASE_LEN))

            local beamFx = Bridge.Effect and type(Bridge.Effect.create) == "function"
                and Bridge.Effect.create(ASTRAL_BEAM_RAY_MDX, srcX0, srcY0, {
                    z = srcZ0, yawDeg = curYaw, pitchDeg = initPitch,
                    scaleX = initScaleX, scaleY = beamThick, scaleZ = beamThick,
                    core = true,
                }) or nil
            local impactFx = Bridge.Effect and type(Bridge.Effect.create) == "function"
                and Bridge.Effect.create(ASTRAL_BEAM_IMP_MDX, hitX0, hitY0, {
                    z = hitZ0, scale = slv >= 2 and 1.45 or 1.30, core = true,
                }) or nil
            local auraFx = Bridge.Effect and type(Bridge.Effect.create) == "function"
                and Bridge.Effect.create(ASTRAL_RING_MDX, hx0, hy0, { z = terSrc0 + 14, scale = 1.28, core = true }) or nil

            -- 总伤害按 0.20s 节拍平分并随持续时间放大（4.0s = 20 段，每段高频清爽）
            local totalTicks = math.max(1, math.floor(sweepDur / 0.20 + 0.5))
            local tickRawDmg = math.max(8, math.floor(SpireSkills.computeSkillDamage(unit, "r", scfg.baseDmg or 285, extraMult * 1.18) / (totalTicks * 0.55)))

            local function doBeamDamageTick(cx, cy, hitX, hitY)
                local near = sortedEnemies(casterOwner, cx, cy, beamRange + math.max(165, beamHalfW), enemyPool)
                local tickSum = 0
                local hwSq = beamHalfW * beamHalfW
                local impSq = 165 * 165
                for i = 1, #near do
                    local e = near[i]
                    local ex, ey = Bridge.Unit.getXY(e)
                    ex, ey = ex or 0, ey or 0
                    local dSeg = distPointToSegmentSq(ex, ey, cx, cy, hitX, hitY)
                    local dImp = (ex - hitX) * (ex - hitX) + (ey - hitY) * (ey - hitY)
                    if dSeg <= hwSq or dImp <= impSq then
                        local amt = tickRawDmg
                        local markB = BuffManager.get(e, "astral_star_mark")
                        if markB and markB.data and markB.data.beamBonus then
                            amt = math.floor(amt * (1.0 + markB.data.beamBonus))
                        end
                        local vulnB = BuffManager.get(e, "astral_vuln") or BuffManager.get(e, "hawke_vuln")
                        if vulnB and vulnB.data and vulnB.data.vulnPct then
                            amt = math.floor(amt * (1.0 + vulnB.data.vulnPct))
                        end
                        local shredB = BuffManager.get(e, "astral_beam_shred")
                        local shredStacks = shredB and ((shredB.data and shredB.data.stacks) or shredB.stacks) or 0
                        if shredStacks > 0 then
                            amt = math.floor(amt * (1.0 + math.min(0.30, shredStacks * 0.06)))
                        end
                        if st.flags.astral_r_eternal then
                            BuffManager.apply(e, {
                                key = "astral_beam_shred",
                                duration = 3.0,
                                maxStacks = 5,
                                stackDelta = 1,
                                data = { stacks = 1 },
                                onRefresh = function(handle)
                                    handle.data = handle.data or {}
                                    handle.data.stacks = handle.stacks
                                end,
                            })
                        end
                        local res = Damage.fire({
                            source = unit,
                            target = e,
                            amount = amt,
                            type = "magic",
                            element = "light",
                            isSkill = true,
                            skipPipelineSpellAmp = true,
                        })
                        tickSum = tickSum + (type(res) == "number" and res or amt)
                    end
                end
                return tickSum
            end

            -- 首帧立刻结算第一段照射（兼顾瞬时打击感与无定时器单测）
            totalDealt = totalDealt + doBeamDamageTick(hx0, hy0, hitX0, hitY0)

            _beamSeq = _beamSeq + 1
            local ch = {
                ord = _beamSeq,
                beamFx = beamFx,
                impactFx = impactFx,
                auraFx = auraFx,
                timer = nil,
            }
            _astralBeams[unit] = ch

            if Bridge.Timer and type(Bridge.Timer.every) == "function" then
                local dt = 0.03
                local elapsed = 0
                local lockIdx = 1
                local lockElapsed = 0
                local wakeAccum = 0
                local dmgAccum = 0
                local animAccum = 0
                local animFirstDone = false
                local distLerp = 1.0 - (0.70 ^ (dt / 0.05))

                ch.timer = Bridge.Timer.every(dt, function()
                    if _astralBeams[unit] ~= ch then
                        return false
                    end
                    if not Bridge.Unit.isAlive(unit) then
                        stopAstralBeam(unit, true)
                        return false
                    end
                    elapsed = elapsed + dt
                    lockElapsed = lockElapsed + dt
                    wakeAccum = wakeAccum + dt
                    dmgAccum = dmgAccum + dt
                    st.beamRemain = math.max(0, sweepDur - elapsed)

                    -- A058 原生 ANcl 跟随时间 0.15s 结束后引擎会切回 Stand，于 0.21s 及每 1.90s 保活展翼吟唱动画！
                    if not animFirstDone and elapsed >= 0.19 then
                        animFirstDone = true
                        animAccum = 0
                        if Bridge.Unit.setAnimation then
                            pcall(Bridge.Unit.setAnimation, unit, "spell channel")
                        end
                    elseif animFirstDone then
                        animAccum = animAccum + dt
                        if animAccum >= 1.90 then
                            animAccum = animAccum - 1.90
                            if Bridge.Unit.setAnimation then
                                pcall(Bridge.Unit.setAnimation, unit, "spell channel")
                            end
                        end
                    end

                    local cx, cy = Bridge.Unit.getXY(unit)
                    cx, cy = cx or hx0, cy or hy0
                    local flyZ = math.min(LIFT_HEIGHT, elapsed * LIFT_RATE)

                    -- 确定性选择周边活敌并在敌群间连续顺滑横扫（无敌时 360° 巡航扫射）
                    local near = sortedEnemies(casterOwner, cx, cy, beamRange, enemyPool)
                    local desiredYaw = (curYaw + 110 * dt) % 360
                    local targetDist = 420
                    if #near > 0 then
                        if lockElapsed >= 0.55 then
                            lockElapsed = 0
                            lockIdx = (lockIdx % #near) + 1
                        elseif lockIdx > #near then
                            lockIdx = 1
                        end
                        local aimU = near[lockIdx]
                        local ax, ay = Bridge.Unit.getXY(aimU)
                        local adx, ady = (ax or cx) - cx, (ay or cy) - cy
                        targetDist = math.max(140, math.min(beamRange, math.sqrt(adx * adx + ady * ady)))
                        if math.abs(adx) > 1 or math.abs(ady) > 1 then
                            desiredYaw = math.deg(math.atan(ady, adx))
                        end
                        local diff = angleDiffDeg(curYaw, desiredYaw)
                        local maxTurn = 165 * dt
                        if math.abs(diff) <= maxTurn then
                            curYaw = desiredYaw
                        else
                            curYaw = curYaw + (diff > 0 and maxTurn or -maxTurn)
                        end
                    else
                        curYaw = desiredYaw
                    end
                    -- 平滑插值地面落点距离，切目标时激光像液态星光顺滑滑行而非瞬间跳距
                    curHitDist = curHitDist + (targetDist - curHitDist) * distLerp

                    local rad = math.rad(curYaw)
                    local srcX = cx + math.cos(rad) * HEAD_FWD_OFFSET
                    local srcY = cy + math.sin(rad) * HEAD_FWD_OFFSET
                    local hitX = cx + math.cos(rad) * curHitDist
                    local hitY = cy + math.sin(rad) * curHitDist
                    local terSrcZ = getTerZ(srcX, srcY)
                    local terHitZ = getTerZ(hitX, hitY)
                    local srcWorldZ = terSrcZ + flyZ + HEAD_Z_OFFSET
                    local hitWorldZ = terHitZ + IMPACT_Z_OFFSET
                    local horizDist = math.max(80, math.sqrt((hitX - srcX) * (hitX - srcX) + (hitY - srcY) * (hitY - srcY)))
                    local dropZ = math.max(10, srcWorldZ - hitWorldZ)
                    local dist3D = math.sqrt(horizDist * horizDist + dropZ * dropZ)
                    local pitchDeg = math.deg(math.atan(dropZ, horizDist))
                    local scaleX = math.max(0.22, math.min(1.25, dist3D / BEAM_BASE_LEN))

                    if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, unit, curYaw) end
                    if beamFx and Bridge.Effect then
                        if type(Bridge.Effect.move) == "function" then
                            Bridge.Effect.move(beamFx, srcX, srcY, srcWorldZ)
                        end
                        if type(Bridge.Effect.setTransform) == "function" then
                            Bridge.Effect.setTransform(beamFx, curYaw, pitchDeg, scaleX, beamThick, beamThick)
                        end
                    end
                    if impactFx and Bridge.Effect and type(Bridge.Effect.move) == "function" then
                        Bridge.Effect.move(impactFx, hitX, hitY, hitWorldZ)
                    end
                    if auraFx and Bridge.Effect and type(Bridge.Effect.move) == "function" then
                        Bridge.Effect.move(auraFx, cx, cy, terSrcZ + 14)
                    end
                    -- 每 0.15s 在地面扫射轨迹留下一道高能等离子波动与扩张冲击波（同时最多 4~5 个句柄，参考图级地面波动！）
                    if wakeAccum >= 0.15 - 1e-4 then
                        wakeAccum = wakeAccum - 0.15
                        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                            Bridge.Effect.timed(ASTRAL_BEAM_WAKE_MDX, hitX, hitY, 0.42, {
                                scale = slv >= 2 and 0.88 or 0.76,
                                yawDeg = curYaw,
                                z = hitWorldZ,
                            }, { core = true })
                        end
                    end

                    -- 每 0.20s 确定性伤害与星辉刷新
                    if dmgAccum >= 0.20 - 1e-4 then
                        dmgAccum = dmgAccum - 0.20
                        doBeamDamageTick(cx, cy, hitX, hitY)
                        SpireSkills.syncHeroSpec(unit)
                    end

                    -- 扫射结束：Lv.3 引爆终段星穹超新星 + 平滑落地清理
                    if elapsed >= sweepDur then
                        if slv >= 3 then
                            local novaTargets = sortedEnemies(casterOwner, cx, cy, 460, enemyPool)
                            local novaDmg = SpireSkills.computeSkillDamage(unit, "r", 145, 1.0)
                            for i = 1, #novaTargets do
                                Damage.fire({
                                    source = unit, target = novaTargets[i], amount = novaDmg,
                                    type = "magic", element = "light", isSecondary = true,
                                })
                            end
                            if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                                Bridge.Effect.timed(SHOCK_RING_MDX, cx, cy, 0.85, 1.85, { core = true })
                                Bridge.Effect.timed(ASTRAL_RING_MDX, cx, cy, 0.95, 1.75, { core = true })
                            end
                        end
                        stopAstralBeam(unit, false)
                        return false
                    end
                end)
            else
                -- 无周期定时器环境（纯静态单测）：不遗留悬空状态
                stopAstralBeam(unit, true)
            end
        end
    elseif st.heroId == "H010" then
        -- 被动《深度思考·思维链》：每次施法叠 1 层「灵感 Token」（上限 4 层，技伤+5%/CDR+3%）；
        -- 满 4 层时下次 Q/W 消耗全部层数触发「R1 思维链回响」（+42% 水系共鸣爆震 + 回 16% 蓝）
        local cotTriggered = false
        if (slot == "q" or slot == "w") and (st.dafeiyuTokens or 0) >= 4 then
            cotTriggered = true
            st.dafeiyuTokens = 0
            extraMult = extraMult * 1.42
            st.mana = math.min(st.maxMana, st.mana + math.floor(st.maxMana * 0.16))
            syncUnitMana(unit, st)
            AttrManager.removeSource(st.attrKey, "spire_dafeiyu_passive")
            SpireSkills.syncHeroBaseStats(unit)
        else
            st.dafeiyuTokens = math.min(4, (st.dafeiyuTokens or 0) + 1)
            AttrManager.setSource(st.attrKey, "spire_dafeiyu_passive", {
                spellAmp = st.dafeiyuTokens * 5,
                cdr = st.dafeiyuTokens * 3,
            })
            SpireSkills.syncHeroBaseStats(unit)
        end

        if slot == "q" then
            -- Q《涌泉激流》：沿施法直线穿透 720 码（半宽 145），与 WhaleHydroJet 视觉 1:1 对齐并共享 castYaw
            local ux, uy = Bridge.Unit.getXY(unit)
            ux, uy = ux or 0, uy or 0
            local ang, deg = resolveCastAngle(unit, ux, uy, tx, ty, opts.fromNative)
            castYaw = deg
            local reach, halfW = reachLimit, scfg.halfWidth
            actualReach, actualHalfW, actualRadius = reach, halfW, nil
            local rayAngles = st.flags.dafeiyu_q_parallel and { ang, ang + math.rad(22), ang - math.rad(22) } or { ang }
            local allNear = sortedEnemies(Bridge.Player.owner(unit), ux, uy, reach + halfW + 60, opts.enemies)
            local lineHits, hitSet = {}, {}
            for i = 1, #allNear do
                local e = allNear[i]
                local ex, ey = Bridge.Unit.getXY(e)
                local hit = false
                for ri = 1, #rayAngles do
                    if inCorridor(ex, ey, ux, uy, rayAngles[ri], reach, halfW) then
                        hit = true
                        break
                    end
                end
                if hit then
                    lineHits[#lineHits + 1] = e
                    hitSet[e] = true
                end
            end
            -- Lv.3 溅射 2 枚追踪水泡（仅溅射至光束主路径周边 260 码内敌人，视觉落点清晰可辨）
            if slv >= 3 and #lineHits > 0 then
                local splashed = 0
                links = {}
                for i = 1, #allNear do
                    if splashed >= 2 then break end
                    local e = allNear[i]
                    if not hitSet[e] then
                        local ex, ey = Bridge.Unit.getXY(e)
                        if inCorridor(ex, ey, ux, uy, ang, reach, 260) then
                            lineHits[#lineHits + 1] = e
                            hitSet[e] = true
                            splashed = splashed + 1
                            links[splashed] = {ux, uy, ex, ey}
                        end
                    end
                end
            end
            targets = lineHits
            if st.flags.dafeiyu_q_parallel then
                extraMult = extraMult * 1.28
            end
            for i = 1, #targets do
                if slv >= 3 then
                    BuffManager.apply(targets[i], { key = "dafeiyu_wet_slow", duration = 2.5, data = { slowPct = 30 } })
                end
                if slv >= 5 then
                    BuffManager.apply(targets[i], { key = "dafeiyu_mark", duration = 5.0, data = { ampBonus = 0.28 } })
                end
            end
        elseif slot == "w" then
            -- W《思维漩涡》：深海漩涡牵引聚怪 + Lv.3 范围+25%与泡泡定身 + Lv.5 3秒22%易伤 + 长上下文觉醒3段余波
            local pullRad = radius
            for i = 1, #targets do
                local tgt = targets[i]
                local isBoss = Entity.hasTag and Entity.hasTag(tgt, "boss")
                if not isBoss and Bridge.Unit.setXY then
                    local ex, ey = Bridge.Unit.getXY(tgt)
                    local nx, ny = clampToRoom(tx + ((ex or tx) - tx) * 0.32, ty + ((ey or ty) - ty) * 0.32)
                    Bridge.Unit.setXY(tgt, nx, ny)
                end
                if slv >= 3 and not isBoss then
                    BuffManager.apply(tgt, { key = "dafeiyu_bubble_bind", duration = 0.80, pausesUnit = true })
                end
                if slv >= 5 then
                    BuffManager.apply(tgt, { key = "dafeiyu_vuln", duration = 3.0, data = { vulnPct = 0.22 } })
                end
            end
            if st.flags.dafeiyu_w_context and Bridge.Timer and type(Bridge.Timer.after) == "function" then
                local echoDmg = SpireSkills.computeSkillDamage(unit, "w", 40, 1.0)
                local wOwner = Bridge.Player.owner(unit)
                local echoScale = math.max(1.25, pullRad / 175.0)
                for wTick = 1, 3 do
                    Bridge.Timer.after(wTick * 0.72, function()
                        if _states[unit] ~= st or Match.isOver() or not Bridge.Unit.isAlive(unit) then return end
                        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                            pcall(Bridge.Effect.timed, DAFEIU_SPLASH_MDX, tx, ty, 0.55, { scale = echoScale, core = true })
                        end
                        local btgts = sortedEnemies(wOwner, tx, ty, pullRad, opts.enemies)
                        for bi = 1, #btgts do
                            Damage.fire({ source = unit, target = btgts[bi], amount = echoDmg, type = "magic", element = "water", isSecondary = true })
                        end
                    end)
                end
            end
        elseif slot == "e" then
            -- E《鲸尾潜跃》：安全瞬步（SetUnitX/Y 不吞原生冷却）+ 刷新深海泡盾 + Lv.3 落地水爆击退 + Lv.5 立刻+2Token并返Q 45% CD
            local ux, uy = Bridge.Unit.getXY(unit)
            ux, uy = ux or 0, uy or 0
            castFromX, castFromY = ux, uy
            local dstX, dstY = safeLeap(unit, st, ux, uy, tx, ty)
            tx, ty = dstX, dstY
            actualRadius = slv >= 3 and 280 or 180
            local maxHp = math.max(1, Bridge.Unit.getMaxHp(unit) or 540)
            shieldGranted = applyShield(st, math.floor(maxHp * (scfg.shieldPct or 0.24) * SpireSkills.getSkillMultiplier(unit, "e")), scfg.dur or 4.5)
            BuffManager.apply(unit, {
                key = "dafeiyu_tide_cloak",
                duration = scfg.dur or 4.5,
                onAttach = function()
                    AttrManager.setSource(st.attrKey, "spire_skill_buff", {
                        spd = scfg.spdBonus or 55,
                        spellCrit = scfg.spellCritPct or 16,
                    })
                    SpireSkills.syncHeroBaseStats(unit)
                end,
                onDetach = function()
                    AttrManager.removeSource(st.attrKey, "spire_skill_buff")
                    if Bridge.Unit.isAlive(unit) then SpireSkills.syncHeroBaseStats(unit) end
                end,
            })
            if slv >= 3 then
                local owner = Bridge.Player.owner(unit)
                local landTargets = sortedEnemies(owner, dstX, dstY, 280, opts.enemies)
                local popDmg = SpireSkills.computeSkillDamage(unit, "e", 66, 1.0)
                targets = landTargets
                for i = 1, #landTargets do
                    local lt = landTargets[i]
                    if lt ~= unit and (not Bridge.Unit.isEnemy or Bridge.Unit.isEnemy(lt, owner)) then
                        local res = Damage.fire({
                            source = unit, target = lt, amount = popDmg,
                            type = "magic", element = "water", isSecondary = true,
                        })
                        totalDealt = totalDealt + (type(res) == "number" and res or popDmg)
                        if not (Entity.hasTag and Entity.hasTag(lt, "boss")) and Bridge.Unit.setXY then
                            local lx, ly = Bridge.Unit.getXY(lt)
                            local kx, ky = (lx or dstX) - dstX, (ly or dstY) - dstY
                            local kd = math.sqrt(kx * kx + ky * ky)
                            if kd < 1 then kx, ky, kd = 1, 0, 1 end
                            local px, py = clampToRoom((lx or dstX) + (kx / kd) * 125, (ly or dstY) + (ky / kd) * 125)
                            Bridge.Unit.setXY(lt, px, py)
                        end
                    end
                end
            end
            if slv >= 5 then
                st.dafeiyuTokens = math.min(4, (st.dafeiyuTokens or 0) + 2)
                AttrManager.setSource(st.attrKey, "spire_dafeiyu_passive", {
                    spellAmp = st.dafeiyuTokens * 5,
                    cdr = st.dafeiyuTokens * 3,
                })
                SpireSkills.syncHeroBaseStats(unit)
                if (st.cooldowns.q or 0) > 0 then
                    st.cooldowns.q = st.cooldowns.q * 0.55
                    if not st.isAI and hcfg.skills.q and hcfg.skills.q.id then
                        scheduleCdrRefresh(unit, st, "q", hcfg.skills.q.id, st.cooldowns.q, hcfg.skills.q.cd or 4.6)
                    end
                end
            end
        elseif slot == "r" then
            -- R《巨鲸吞海·深度共振》：大肥鱼轻盈浮空咏唱，召唤巨型发光蓝鲸破浪三~四段连环潮汐喷泉砸地！
            stopWhaleUlt(unit, true)
            local ultRad = radius
            actualRadius = ultRad
            local waveCount = slv >= 2 and 4 or 3
            local totalDur = slv >= 2 and 2.35 or 1.80
            local maxHp = math.max(1, Bridge.Unit.getMaxHp(unit) or 540)
            shieldGranted = applyShield(st, math.floor(maxHp * 0.18), totalDur + 1.0)
            st.whaleChanneling = true
            st.whaleRemain = totalDur
            AttrManager.setSource(st.attrKey, "spire_dafeiyu_ult", { dmgReduce = 35 })
            SpireSkills.syncHeroBaseStats(unit)

            if Bridge.Unit.enableFly then pcall(Bridge.Unit.enableFly, unit) end
            if Bridge.Unit.setFlyHeight then pcall(Bridge.Unit.setFlyHeight, unit, 135.0, 480.0) end
            if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, unit, "spell channel") end

            local hx0, hy0 = Bridge.Unit.getXY(unit)
            hx0, hy0 = hx0 or tx or 0, hy0 or ty or 0
            local casterOwner = Bridge.Player.owner(unit)
            local enemyPool = opts.enemies
            local waveRaw = math.max(1, math.floor(SpireSkills.computeSkillDamage(unit, "r", scfg.baseDmg or 290, extraMult) / waveCount))

            local auraFx = nil
            if Bridge.Effect and type(Bridge.Effect.create) == "function" then
                auraFx = Bridge.Effect.create(DAFEIU_VORTEX_MDX, hx0, hy0, { scale = 0.72 })
            end

            local function doWhaleWave(waveIdx, isFinal)
                if not Bridge.Unit.isAlive(unit) then return 0 end
                if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                    local fxScale = isFinal and (ultRad / 195.0) or (ultRad / 185.0)
                    pcall(Bridge.Effect.timed, isFinal and DAFEIU_GEYSER_MDX or DAFEIU_SPLASH_MDX, tx, ty, 0.90, { scale = fxScale, core = true })
                end
                local wTargets = sortedEnemies(casterOwner, tx, ty, ultRad, enemyPool)
                local wDealt = 0
                for wi = 1, #wTargets do
                    local wt = wTargets[wi]
                    local amt = isFinal and math.floor(waveRaw * 1.30) or waveRaw
                    local markB = BuffManager.get(wt, "dafeiyu_mark")
                    if markB and markB.data and markB.data.ampBonus then
                        amt = math.floor(amt * (1.0 + markB.data.ampBonus))
                    end
                    local vulnB = BuffManager.get(wt, "dafeiyu_vuln") or BuffManager.get(wt, "hawke_vuln") or BuffManager.get(wt, "astral_vuln")
                    if vulnB and vulnB.data and vulnB.data.vulnPct then
                        amt = math.floor(amt * (1.0 + vulnB.data.vulnPct))
                    end
                    local res = Damage.fire({
                        source = unit, target = wt, amount = amt,
                        type = "magic", element = "water",
                        isSkill = true, skipPipelineSpellAmp = true,
                    })
                    wDealt = wDealt + (type(res) == "number" and res or amt)
                    local isBoss = Entity.hasTag and Entity.hasTag(wt, "boss")
                    if waveIdx == 1 and not isBoss and Bridge.Unit.setXY then
                        local wx, wy = Bridge.Unit.getXY(wt)
                        local nx, ny = clampToRoom(tx + ((wx or tx) - tx) * 0.45, ty + ((wy or ty) - ty) * 0.45)
                        Bridge.Unit.setXY(wt, nx, ny)
                    end
                    if isFinal then
                        if slv >= 3 and not isBoss then
                            BuffManager.apply(wt, { key = "dafeiyu_ult_freeze", duration = 1.0, pausesUnit = true })
                        end
                        if st.flags.dafeiyu_r_r1 then
                            BuffManager.apply(wt, { key = "dafeiyu_vuln", duration = 4.0, data = { vulnPct = 0.35 } })
                        end
                    end
                end
                if isFinal then
                    if slv >= 3 then
                        st.mana = math.min(st.maxMana, st.mana + math.floor(st.maxMana * 0.20))
                        syncUnitMana(unit, st)
                        st.dafeiyuTokens = math.min(4, (st.dafeiyuTokens or 0) + 2)
                        AttrManager.setSource(st.attrKey, "spire_dafeiyu_passive", {
                            spellAmp = st.dafeiyuTokens * 5,
                            cdr = st.dafeiyuTokens * 3,
                        })
                        SpireSkills.syncHeroBaseStats(unit)
                    end
                    if st.flags.dafeiyu_r_r1 and (st.cooldowns.r or 0) > 0 then
                        st.cooldowns.r = st.cooldowns.r * 0.75
                        if not st.isAI and hcfg.skills.r and hcfg.skills.r.id then
                            scheduleCdrRefresh(unit, st, "r", hcfg.skills.r.id, st.cooldowns.r, hcfg.skills.r.cd or 25.0)
                        end
                    end
                end
                return wDealt
            end

            -- 第 1 波立即引爆
            totalDealt = totalDealt + doWhaleWave(1, waveCount == 1)

            _beamSeq = _beamSeq + 1
            local ch = { ord = _beamSeq, auraFx = auraFx, timer = nil }
            _whaleUlts[unit] = ch

            if Bridge.Timer and type(Bridge.Timer.every) == "function" then
                local dt = 0.05
                local elapsed = 0.0
                local stepIdx = 0
                local nextWaveIdx = 2
                local waveInterval = totalDur / math.max(1, waveCount - 1)
                ch.timer = Bridge.Timer.every(dt, function()
                    if _whaleUlts[unit] ~= ch then return false end
                    if not Bridge.Unit.isAlive(unit) then
                        stopWhaleUlt(unit, true)
                        return false
                    end
                    stepIdx = stepIdx + 1
                    elapsed = elapsed + dt
                    st.whaleRemain = math.max(0, totalDur - elapsed)

                    -- ANcl 后摇结束于 ~0.16s，第 4 帧（0.20s）保活 spell channel 浮空咏唱动画！
                    if (stepIdx == 4 or stepIdx == 24) and Bridge.Unit.setAnimation then
                        pcall(Bridge.Unit.setAnimation, unit, "spell channel")
                    end
                    if ch.auraFx and Bridge.Effect and type(Bridge.Effect.move) == "function" then
                        local ux, uy = Bridge.Unit.getXY(unit)
                        pcall(Bridge.Effect.move, ch.auraFx, ux or hx0, uy or hy0)
                    end
                    if nextWaveIdx <= waveCount and elapsed + 1e-4 >= (nextWaveIdx - 1) * waveInterval then
                        doWhaleWave(nextWaveIdx, nextWaveIdx == waveCount)
                        nextWaveIdx = nextWaveIdx + 1
                        SpireSkills.syncHeroSpec(unit)
                    end
                    if elapsed >= totalDur - 1e-4 then
                        while nextWaveIdx <= waveCount do
                            doWhaleWave(nextWaveIdx, nextWaveIdx == waveCount)
                            nextWaveIdx = nextWaveIdx + 1
                        end
                        stopWhaleUlt(unit, false)
                        return false
                    end
                end)
            else
                stopWhaleUlt(unit, true)
            end
        end

        -- 被动满 4 层触发「R1 思维链回响」：0.32s 后于目标处追加深海涟漪共鸣！
        if cotTriggered and Bridge.Timer and type(Bridge.Timer.after) == "function" then
            local echoDmg = SpireSkills.computeSkillDamage(unit, slot, 48, 1.0)
            local cotOwner = Bridge.Player.owner(unit)
            Bridge.Timer.after(0.32, function()
                if _states[unit] ~= st or Match.isOver() or not Bridge.Unit.isAlive(unit) then return end
                if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                    pcall(Bridge.Effect.timed, DAFEIU_SPLASH_MDX, tx, ty, 0.65, { scale = 320.0 / 175.0, core = true })
                end
                local ctgts = sortedEnemies(cotOwner, tx, ty, 320, opts.enemies)
                for ci = 1, #ctgts do
                    Damage.fire({ source = unit, target = ctgts[ci], amount = echoDmg, type = "magic", element = "water", isSecondary = true })
                end
            end)
        end
    elseif st.heroId == "H011" then
        -- H011《岁华令尹·今汐》：韶光积蕴 × 岁华浮空 × 一次性惊龙破空 3D 核爆 × 岁主白龙降临
        local hx, hy = ux or 0, uy or 0
        local inIncarnation = (st.incarnationRemain or 0) > 0
        jinhsiIncarnation = inIncarnation

        if slot == "q" then
            -- Q《流光剑舞》：宽刃横扫叠韶光；岁华浮空态进化为 660 码穿透龙辉剑气(+28%伤害)
            local ang, deg = resolveCastAngle(unit, hx, hy, tx, ty, opts.fromNative)
            castYaw = deg
            local reach = inIncarnation and reachLimit or scfg.groundReach
            local halfW = scfg.halfWidth
            actualReach, actualHalfW, actualRadius = reach, halfW, nil
            local near = sortedEnemies(Bridge.Player.owner(unit), hx, hy, reach + halfW + 40, opts.enemies)
            local lineHits = {}
            for i = 1, #near do
                local e = near[i]
                local ex, ey = Bridge.Unit.getXY(e)
                if inCorridor(ex, ey, hx, hy, ang, reach, halfW) then
                    lineHits[#lineHits + 1] = e
                end
            end
            targets = lineHits
            if inIncarnation then
                extraMult = extraMult * 1.28
            end
            local gain = 8 + math.min(6, #targets * 2)
            if slv >= 5 then
                gain = gain * 2
                for _, cslot in ipairs({ "w", "e" }) do
                    if (st.cooldowns[cslot] or 0) > 0 then
                        st.cooldowns[cslot] = math.max(0, st.cooldowns[cslot] - 1.0)
                        if not st.isAI and hcfg.skills[cslot] and hcfg.skills[cslot].id then
                            scheduleCdrRefresh(unit, st, cslot, hcfg.skills[cslot].id, st.cooldowns[cslot], hcfg.skills[cslot].cd or 9.0)
                        end
                    end
                end
            end
            addJinhsiIncandescence(unit, st, gain)
            if slv >= 3 then
                local pullCx = hx + math.cos(ang) * math.min(reach * 0.55, 240)
                local pullCy = hy + math.sin(ang) * math.min(reach * 0.55, 240)
                for i = 1, #targets do
                    local tgt = targets[i]
                    BuffManager.apply(tgt, { key = "jinhsi_slow", duration = 2.5, data = { slowPct = 28 } })
                    if not (Entity.hasTag and Entity.hasTag(tgt, "boss")) and Bridge.Unit.setXY then
                        local ex, ey = Bridge.Unit.getXY(tgt)
                        local nx, ny = clampToRoom(pullCx + ((ex or pullCx) - pullCx) * 0.65, pullCy + ((ey or pullCy) - pullCy) * 0.65)
                        Bridge.Unit.setXY(tgt, nx, ny)
                    end
                end
            end
        elseif slot == "w" then
            -- W《岁华凌空》：踏虹悬空进入 5.5s（觉醒 7.5s）浮空态，脚下展开旋转月华时序法阵
            endJinhsiIncarnation(unit, true)
            local dur = (scfg.dur or 5.5) + (st.flags.jinhsi_w_stasis and 2.0 or 0.0)
            local maxHp = math.max(1, Bridge.Unit.getMaxHp(unit) or 530)
            shieldGranted = applyShield(st, math.floor(maxHp * (scfg.shieldPct or 0.20) * SpireSkills.getSkillMultiplier(unit, "w")), dur)
            st.incarnationRemain = dur
            st.incarnationSwordAccum = 0
            st.incandescenceFrac = 0
            AttrManager.setSource(st.attrKey, "spire_jinhsi_w", {
                spd = 45,
                spellAmp = 14,
                spellCrit = slv >= 5 and 20 or 0,
            })
            addJinhsiIncandescence(unit, st, 6)
            if Bridge.Unit.enableFly then pcall(Bridge.Unit.enableFly, unit) end
            if Bridge.Unit.setFlyHeight then pcall(Bridge.Unit.setFlyHeight, unit, 88.0, 420.0) end
            if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, unit, "spell channel") end

            local rad = scfg.radius or 280
            actualRadius = rad
            targets = sortedEnemies(Bridge.Player.owner(unit), hx, hy, rad, opts.enemies)
            if slv >= 3 then
                for i = 1, #targets do
                    local tgt = targets[i]
                    if not (Entity.hasTag and Entity.hasTag(tgt, "boss")) and Bridge.Unit.setXY then
                        local ex, ey = Bridge.Unit.getXY(tgt)
                        local dx, dy = (ex or hx) - hx, (ey or hy) - hy
                        local d = math.sqrt(dx * dx + dy * dy)
                        if d < 1 then dx, dy, d = 1, 0, 1 end
                        local nx, ny = clampToRoom(hx + (dx / d) * math.max(rad, d + 115), hy + (dy / d) * math.max(rad, d + 115))
                        Bridge.Unit.setXY(tgt, nx, ny)
                    end
                end
            end

            local auraFx = nil
            if Bridge.Effect and type(Bridge.Effect.create) == "function" then
                auraFx = Bridge.Effect.create(JINHSI_RING_MDX, hx, hy, { scale = 0.85 })
            end
            _beamSeq = _beamSeq + 1
            local ch = { ord = _beamSeq, auraFx = auraFx, timer = nil }
            _jinhsiIncarnations[unit] = ch

            if Bridge.Timer and type(Bridge.Timer.every) == "function" then
                local dtStep = 0.05
                local stepIdx = 0
                ch.timer = Bridge.Timer.every(dtStep, function()
                    if _jinhsiIncarnations[unit] ~= ch then return false end
                    if not Bridge.Unit.isAlive(unit) or (st.incarnationRemain or 0) <= 0 then
                        endJinhsiIncarnation(unit, not Bridge.Unit.isAlive(unit))
                        return false
                    end
                    stepIdx = stepIdx + 1
                    if (stepIdx == 4 or stepIdx == 36) and _jinhsiUlts[unit] == nil and Bridge.Unit.setAnimation then
                        pcall(Bridge.Unit.setAnimation, unit, "spell channel")
                    end
                    local cx0, cy0 = Bridge.Unit.getXY(unit)
                    if ch.auraFx and Bridge.Effect and type(Bridge.Effect.move) == "function" then
                        pcall(Bridge.Effect.move, ch.auraFx, cx0 or hx, cy0 or hy)
                    end
                end)
            end
        elseif slot == "e" then
            -- E《惊龙破空》：白龙「角」俯冲，一次性消耗全部韶光轰出 3D 贯穿龙息核爆！
            local consumed = st.incandescence or 0
            st.incandescence = 0
            st.incandescenceFrac = 0
            AttrManager.removeSource(st.attrKey, "spire_jinhsi_passive")
            SpireSkills.syncHeroBaseStats(unit)

            extraMult = extraMult * (1.0 + consumed * 0.045)
            local ang, deg, rawDist = resolveCastAngle(unit, hx, hy, tx, ty, opts.fromNative)
            castYaw = deg
            local horizDist = math.min(rawDist >= 24 and rawDist or 520, reachLimit)
            local endX, endY = clampToRoom(hx + math.cos(ang) * horizDist, hy + math.sin(ang) * horizDist)
            local hdx, hdy = endX - hx, endY - hy
            local clampedHoriz = math.sqrt(hdx * hdx + hdy * hdy)
            if clampedHoriz > 0 then ang, deg = math.atan(hdy, hdx), math.deg(math.atan(hdy, hdx)) end
            castYaw = deg
            if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, unit, deg) end

            local terZ = function(x, y)
                if Bridge.Effect and type(Bridge.Effect.getTerrainZ) == "function" then
                    return Bridge.Effect.getTerrainZ(x, y) or 0
                end
                return 0
            end
            local ratio = math.max(0.0, math.min(1.0, consumed / 40.0))
            local dragonScale = 0.78 + ratio * 0.22
            local dragonBaseZ = terZ(hx, hy) + (inIncarnation and 38 or 12)
            local mouthFwd = math.min(125.0 * dragonScale, clampedHoriz * 0.45)
            local mouthX = hx + math.cos(ang) * mouthFwd
            local mouthY = hy + math.sin(ang) * mouthFwd
            local mouthZ = dragonBaseZ + 165.0 * dragonScale
            local dstZ = terZ(endX, endY) + 18
            local bDx, bDy = endX - mouthX, endY - mouthY
            local beamHoriz = math.sqrt(bDx * bDx + bDy * bDy)
            local beamYaw = math.deg(math.atan(bDy, bDx))
            local dz = mouthZ - dstZ
            local dist3D = math.sqrt(beamHoriz * beamHoriz + dz * dz)
            local pitchDeg = math.deg(math.atan(dz, beamHoriz))
            local scaleX = dist3D / 760.0

            local halfW = 145 + consumed * 1.2
            local endRad = radius
            actualReach, actualHalfW, actualRadius = clampedHoriz, halfW, endRad

            -- 合并射线走廊命中 + 终点爆炸区命中（按 handleId 确定性排序去重）
            local cOwner = Bridge.Player.owner(unit)
            local poolAll = sortedEnemies(cOwner, hx, hy, clampedHoriz + endRad + 60, opts.enemies)
            local eHits, hitSet = {}, {}
            for i = 1, #poolAll do
                local e = poolAll[i]
                local ex, ey = Bridge.Unit.getXY(e)
                ex, ey = ex or 0, ey or 0
                local inBeam = inCorridor(ex, ey, hx, hy, ang, clampedHoriz, halfW)
                local ddx, ddy = ex - endX, ey - endY
                local inEnd = (ddx * ddx + ddy * ddy) <= endRad * endRad
                if inBeam or inEnd then
                    eHits[#eHits + 1] = e
                    hitSet[e] = true
                end
            end
            targets = eHits

            if slv >= 5 and consumed >= 30 then
                forceCrit = true
                st.cooldowns.e = st.cooldowns.e * 0.70
                if not st.isAI and hcfg.skills.e and hcfg.skills.e.id then
                    scheduleCdrRefresh(unit, st, "e", hcfg.skills.e.id, st.cooldowns.e, hcfg.skills.e.cd or 11.0)
                end
            end
            if slv >= 3 and Bridge.Timer and type(Bridge.Timer.after) == "function" then
                local fissDmg = SpireSkills.computeSkillDamage(unit, "e", 46 + math.floor(consumed * 0.8), 1.0)
                for _, delaySec in ipairs({ 0.80, 1.60 }) do
                    Bridge.Timer.after(delaySec, function()
                        if _states[unit] ~= st or Match.isOver() or not Bridge.Unit.isAlive(unit) then return end
                        local ftgts = sortedEnemies(cOwner, endX, endY, endRad, opts.enemies)
                        for fi = 1, #ftgts do
                            BuffManager.apply(ftgts[fi], { key = "jinhsi_slow", duration = 1.8, data = { slowPct = 30 } })
                            Damage.fire({ source = unit, target = ftgts[fi], amount = fissDmg, type = "magic", element = "light", isSecondary = true })
                        end
                    end)
                end
            end
            if st.flags.jinhsi_e_twin_dragon and consumed >= 30 then
                for i = 1, #targets do
                    BuffManager.apply(targets[i], { key = "jinhsi_vuln", duration = 4.0, data = { vulnPct = 0.28 } })
                end
                if Bridge.Timer and type(Bridge.Timer.after) == "function" then
                    local twinDmg = SpireSkills.computeSkillDamage(unit, "e", scfg.baseDmg or 118, extraMult * 0.45)
                    Bridge.Timer.after(0.28, function()
                        if _states[unit] ~= st or Match.isOver() or not Bridge.Unit.isAlive(unit) then return end
                        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                            pcall(Bridge.Effect.timed, JINHSI_IMPACT_MDX, endX, endY, 0.32, { scale = endRad / 460.0, z = dstZ, core = true })
                        end
                        local ttgts = sortedEnemies(cOwner, endX, endY, endRad, opts.enemies)
                        for ti = 1, #ttgts do
                            Damage.fire({ source = unit, target = ttgts[ti], amount = twinDmg, type = "magic", element = "light", isSecondary = true })
                        end
                    end)
                end
            end

            tx, ty = endX, endY
            jinhsiBeam = {
                dragonX = hx,
                dragonY = hy,
                dragonZ = dragonBaseZ,
                dragonScale = dragonScale,
                dragonYaw = deg,
                srcX = mouthX,
                srcY = mouthY,
                srcZ = mouthZ,
                endX = endX,
                endY = endY,
                dstZ = dstZ,
                yawDeg = beamYaw,
                pitchDeg = pitchDeg,
                scaleX = scaleX,
                consumed = consumed,
                maxStacks = jinhsiMaxIncandescence(st),
                hasFissure = (slv >= 3),
            }

            -- 非 Lv.5 W 在轰出惊龙破空后优雅降落结束岁华浮空态
            if inIncarnation and (st.skills.w or 0) < 5 then
                endJinhsiIncarnation(unit, false)
            end
            if Bridge.Timer.after and Bridge.Unit.setAnimation then
                local sequence = st.castSequence
                Bridge.Timer.after(0.20, function()
                    if Match.isOver() or _states[unit] ~= st or not Bridge.Unit.isAlive(unit)
                        or sequence ~= st.castSequence or _jinhsiUlts[unit] then return end
                    local currentX, currentY = Bridge.Unit.getXY(unit)
                    if (currentX - hx)^2 + (currentY - hy)^2 < 24^2 then
                        Bridge.Unit.setAnimation(unit, _jinhsiIncarnations[unit] and "spell channel" or "spell")
                    end
                end)
            end
        elseif slot == "r" then
            -- R《移岁诛邪·岁主降临》：升空凝结月华日蚀纹章 + 白龙「角」俯冲三段爆发 + 1.2s 时停凝滞 + 恢复 50% 韶光
            stopJinhsiUlt(unit, true)
            local ultRad = scfg.radius or 460
            actualRadius = ultRad
            local totalDur = 0.95
            local waveCount = slv >= 2 and 3 or 2
            local maxHp = math.max(1, Bridge.Unit.getMaxHp(unit) or 530)
            shieldGranted = applyShield(st, math.floor(maxHp * 0.20), totalDur + 1.5)
            st.jinhsiUltChanneling = true
            st.jinhsiUltRemain = totalDur
            AttrManager.setSource(st.attrKey, "spire_jinhsi_ult", { dmgReduce = 35 })
            SpireSkills.syncHeroBaseStats(unit)

            -- 立即回复 50% 上限韶光
            addJinhsiIncandescence(unit, st, math.floor(jinhsiMaxIncandescence(st) * 0.50))

            if Bridge.Unit.enableFly then pcall(Bridge.Unit.enableFly, unit) end
            if Bridge.Unit.setFlyHeight then pcall(Bridge.Unit.setFlyHeight, unit, 145.0, 520.0) end
            if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, unit, "spell channel") end

            local cOwner = Bridge.Player.owner(unit)
            local enemyPool = opts.enemies
            local baseUltDmg = SpireSkills.computeSkillDamage(unit, "r", scfg.baseDmg or 285, extraMult)
            local waveWeights = slv >= 2 and { 0.40, 0.60, 0.35 } or { 0.40, 0.60 }

            local auraFx = nil
            if Bridge.Effect and type(Bridge.Effect.create) == "function" then
                auraFx = Bridge.Effect.create(JINHSI_RING_MDX, hx, hy, { scale = 0.78 })
            end

            local function doJinhsiWave(wIdx, isFinal)
                if not Bridge.Unit.isAlive(unit) then return 0 end
                local wTargets = sortedEnemies(cOwner, tx, ty, ultRad, enemyPool)
                local wAmt = math.max(1, math.floor(baseUltDmg * (waveWeights[wIdx] or 0.40)))
                local wDealt, wKilled = 0, 0
                for wi = 1, #wTargets do
                    local wt = wTargets[wi]
                    local isBoss = Entity.hasTag and Entity.hasTag(wt, "boss")
                    if wIdx == 1 and not isBoss then
                        BuffManager.apply(wt, { key = "jinhsi_time_stasis", duration = 1.20, pausesUnit = true })
                    end
                    if slv >= 3 then
                        BuffManager.apply(wt, { key = "jinhsi_vuln", duration = 4.0, data = { vulnPct = 0.25 } })
                    end
                    local amt = wAmt
                    local vulnB = BuffManager.get(wt, "jinhsi_vuln") or BuffManager.get(wt, "hawke_vuln") or BuffManager.get(wt, "dafeiyu_vuln") or BuffManager.get(wt, "astral_vuln")
                    if vulnB and vulnB.data and vulnB.data.vulnPct then
                        amt = math.floor(amt * (1.0 + vulnB.data.vulnPct))
                    end
                    local wasAlive = Bridge.Unit.isAlive(wt)
                    local res = Damage.fire({
                        source = unit, target = wt, amount = amt,
                        type = "magic", element = "light",
                        isSkill = true, skipPipelineSpellAmp = true,
                    })
                    wDealt = wDealt + (type(res) == "number" and res or amt)
                    if wasAlive and not Bridge.Unit.isAlive(wt) then
                        wKilled = wKilled + 1
                    end
                end
                if slv >= 3 and wKilled > 0 and (st.cooldowns.r or 0) > 0 then
                    st.cooldowns.r = st.cooldowns.r * 0.75
                    if not st.isAI and hcfg.skills.r and hcfg.skills.r.id then
                        scheduleCdrRefresh(unit, st, "r", hcfg.skills.r.id, st.cooldowns.r, hcfg.skills.r.cd or 26.0)
                    end
                end
                return wDealt
            end

            totalDealt = totalDealt + doJinhsiWave(1, waveCount == 1)

            _beamSeq = _beamSeq + 1
            local ch = { ord = _beamSeq, auraFx = auraFx, timer = nil }
            _jinhsiUlts[unit] = ch

            if Bridge.Timer and type(Bridge.Timer.every) == "function" then
                local dtStep = 0.05
                local elapsed = 0.0
                local stepIdx = 0
                local nextWaveIdx = 2
                local waveTimes = slv >= 2 and { 0.0, 0.45, 0.85 } or { 0.0, 0.45 }
                ch.timer = Bridge.Timer.every(dtStep, function()
                    if _jinhsiUlts[unit] ~= ch then return false end
                    if not Bridge.Unit.isAlive(unit) then
                        stopJinhsiUlt(unit, true)
                        return false
                    end
                    stepIdx = stepIdx + 1
                    elapsed = elapsed + dtStep
                    st.jinhsiUltRemain = math.max(0, totalDur - elapsed)
                    if (stepIdx == 4 or stepIdx == 14) and Bridge.Unit.setAnimation then
                        pcall(Bridge.Unit.setAnimation, unit, "spell channel")
                    end
                    if ch.auraFx and Bridge.Effect and type(Bridge.Effect.move) == "function" then
                        local ux0, uy0 = Bridge.Unit.getXY(unit)
                        pcall(Bridge.Effect.move, ch.auraFx, ux0 or hx, uy0 or hy)
                    end
                    while nextWaveIdx <= waveCount and elapsed + 1e-4 >= (waveTimes[nextWaveIdx] or 0.45) do
                        doJinhsiWave(nextWaveIdx, nextWaveIdx == waveCount)
                        nextWaveIdx = nextWaveIdx + 1
                        SpireSkills.syncHeroSpec(unit)
                    end
                    if elapsed >= totalDur - 1e-4 then
                        while nextWaveIdx <= waveCount do
                            doJinhsiWave(nextWaveIdx, nextWaveIdx == waveCount)
                            nextWaveIdx = nextWaveIdx + 1
                        end
                        stopJinhsiUlt(unit, false)
                        return false
                    end
                end)
            else
                stopJinhsiUlt(unit, true)
            end
        end
    end

    local linked, marks = matchCombo(st, slot, targets, hcfg.combo)
    local combo
    if linked then
        local x, y = Bridge.Unit.getXY(linked[1])
        combo = { name = hcfg.combo.name, x = x, y = y, count = #linked }
        if st.heroId == "H001" then
            local hp, cap = Bridge.Unit.getHp(unit), Bridge.Unit.getMaxHp(unit)
            totalHealed = math.min(cap - hp, math.floor(cap * 0.06))
            Bridge.Unit.setHp(unit, hp + totalHealed)
        elseif st.heroId == "H004" or st.heroId == "H009" then
            for i = 1, #linked do
                if not Entity.hasTag(linked[i], "boss") then
                    BuffManager.apply(linked[i], { key = "combo_" .. st.heroId,
                        duration = st.heroId == "H004" and 0.8 or 1.0, pausesUnit = true })
                end
            end
        elseif st.heroId == "H010" or (st.heroId == "H005" and not st.dragonForm) then
            local refund = st.heroId == "H010" and math.min(32, #linked * 8) or 24
            st.mana = math.min(st.maxMana, st.mana + refund)
            syncUnitMana(unit, st)
        elseif st.heroId == "H008" and not giantSword then
            giantSword, st.qiStacks = true, 0
            extraMult = extraMult * (1 + scfg.giantSwordBonus)
        elseif st.heroId == "H012" then
            setSwordForce(unit, st, st.swordForce + 2)
            shieldGranted = applyShield(st, Bridge.Unit.getMaxHp(unit) * (st.flags.sg_mirror and 0.22 or 0.12), 4)
        elseif st.heroId == "H011" then
            shieldGranted = applyShield(st, Bridge.Unit.getMaxHp(unit) * 0.16, 4)
        end
    end

    if (scfg.baseDmg or 0) > 0 and #targets > 0 and not (st.heroId == "H009" and slot == "r") and not (st.heroId == "H010" and slot == "r") and not (st.heroId == "H011" and slot == "r") then
        local rawDmg = fieldDamage or SpireSkills.computeSkillDamage(unit, slot, scfg.baseDmg, extraMult)
        local forcedCritMult = nil
        if forceCrit then
            local totals = AttrManager.getTotal(st.attrKey) or {}
            local critBonus = math.max(totals.spellCritDmg or 0, totals.critDmg or 0)
            forcedCritMult = (Balance.combat.baseCritMult * 100 + critBonus) / 100
        end
        local killedInCast = 0
        for i = 1, #targets do
            local tgt = targets[i]
            local vulnBuff = BuffManager.get(tgt, "hawke_vuln") or BuffManager.get(tgt, "dafeiyu_vuln") or BuffManager.get(tgt, "jinhsi_vuln") or BuffManager.get(tgt, "astral_vuln")
            local sunderBuff = BuffManager.get(tgt, "warlord_sunder")
            local finalAmt = rawDmg
            if marks and marks[tgt] then
                if st.heroId == "H007" then
                    finalAmt = math.floor(finalAmt * (1 + scfg.markBonus))
                elseif st.heroId == "H005" and st.dragonForm then
                    finalAmt = math.floor(finalAmt * 1.20)
                end
            end
            if st.heroId == "H010" and slot == "w" then
                local markB = BuffManager.get(tgt, "dafeiyu_mark")
                if markB and markB.data and markB.data.ampBonus then
                    finalAmt = math.floor(finalAmt * (1.0 + markB.data.ampBonus))
                end
            end
            if vulnBuff and vulnBuff.data and vulnBuff.data.vulnPct then
                finalAmt = math.floor(finalAmt * (1.0 + vulnBuff.data.vulnPct))
            end
            if sunderBuff and sunderBuff.data and sunderBuff.data.vulnPct then
                local sBonus = sunderBuff.data.vulnPct + ((st.heroId == "H001" and slot == "r" and slv >= 2) and 0.25 or 0)
                finalAmt = math.floor(finalAmt * (1.0 + sBonus))
            end
            local wasAlive = Bridge.Unit.isAlive(tgt)
            local res = Damage.fire({
                source = unit,
                target = tgt,
                amount = finalAmt,
                type = dmgType,
                element = elem,
                spellCritMult = forcedCritMult,
                isSkill = true,
                skipPipelineSpellAmp = true,
            })
            totalDealt = totalDealt + (type(res) == "number" and res or finalAmt)
            -- 青莲剑仙 W 双刃觉醒：补一发离火派生触发超载
            if st.heroId == "H008" and slot == "w" and st.flags.si_w_twin_blades and Bridge.Unit.isAlive(tgt) then
                local r2 = Damage.fire({
                    source = unit, target = tgt,
                    amount = math.max(1, math.floor(finalAmt * 0.45)),
                    type = "magic", element = "fire", isSecondary = true,
                })
                totalDealt = totalDealt + (type(r2) == "number" and r2 or 0)
            end
            if wasAlive and not Bridge.Unit.isAlive(tgt) then
                killedInCast = killedInCast + 1
            end
        end
        -- 破军 R Lv.3：击杀返还 30% R 冷却
        if st.heroId == "H001" and slot == "r" and slv >= 3 and killedInCast > 0 then
            st.cooldowns.r = st.cooldowns.r * 0.70
        end
        -- 赤龙骑士 dk_endless_flame：击杀回蓝 15 点
        if st.heroId == "H005" and st.flags.dk_endless_flame and killedInCast > 0 then
            st.mana = math.min(st.maxMana, st.mana + killedInCast * 15)
            syncUnitMana(unit, st)
        end
    end

    local highlights
    if slot == hcfg.combo.opener and st.combo and (st.skills[hcfg.combo.finisher] or 0) > 0 then
        highlights = {}
        for i = 1, #targets do
            if Bridge.Unit.isAlive(targets[i]) then
                highlights[#highlights+1] = targets[i]
                if #highlights == 3 then break end
            end
        end
    end
    SpireSkills.syncHeroSpec(unit)
    EventBus.emit("ON_SPELL_CAST", {
        highlights = highlights,
        unit = unit,
        caster = unit,
        heroId = st.heroId,
        isAI = st.isAI,
        pid = st.pid,
        slot = slot,
        skillName = scfg.name,
        level = slv,
        tx = tx,
        ty = ty,
        fromX = castFromX,
        fromY = castFromY,
        element = elem,
        giantSword = giantSword,
        fullSwordForce = fullSwordForce,
        dragonForm = st.dragonForm,
        parallelQ = (st.heroId == "H010" and slot == "q" and st.flags.dafeiyu_q_parallel == true) or nil,
        jinhsiBeam = jinhsiBeam,
        jinhsiIncarnation = jinhsiIncarnation,
        actualRadius = actualRadius,
        links = links,
        actualReach = actualReach,
        actualHalfW = actualHalfW,
        castYaw = castYaw,
        dealt = totalDealt,
        healed = totalHealed,
        shield = shieldGranted,
        combo = combo,
        targetsHit = #targets,
    })

    return true, {
        slot = slot,
        level = slv,
        dealt = totalDealt,
        healed = totalHealed,
        shield = shieldGranted,
        combo = combo,
        targetsHit = #targets,
    }
end

---护盾与减伤吸收辅助（受击时先吃 dmgReduce 减伤，再扣护盾，最后扣血）
function SpireSkills.absorbDamage(unit, incoming)
    local st = _states[unit]
    if not st or not incoming or incoming <= 0 then
        return incoming or 0
    end
    local totals = AttrManager.getTotal(st.attrKey) or {}
    local dr = math.min(Balance.attrCaps.dmgReduce or 65, math.max(0, totals.dmgReduce or 0))
    local afterDr = incoming * (1.0 - dr / 100.0)
    if (st.shield or 0) <= 0 then
        return afterDr
    end
    local absorbed = math.min(st.shield, afterDr)
    st.shield = st.shield - absorbed
    return math.max(0, afterDr - absorbed)
end

---为英雄施加持续性吸收护盾（供复活重燃、队友救援与机制奖励共用）
---@param unit any
---@param amount number
---@param durSec number|nil
---@return number
function SpireSkills.addShield(unit, amount, durSec)
    local st = _states[unit]
    if not st or not Bridge.Unit.isAlive(unit) then
        return 0
    end
    local granted = applyShield(st, amount, durSec)
    SpireSkills.syncHeroSpec(unit)
    return granted
end

---通用星穹闪步（F 快捷键或按钮触发：位移不打断技能 CD + 短护盾，受最低 2.5s CD 保护）
---@param unit any
---@param tx number|nil
---@param ty number|nil
---@return boolean, table|string
function SpireSkills.castDash(unit, tx, ty)
    local st = _states[unit]
    if not st or not Bridge.Unit.isAlive(unit) then
        return false, "invalid_unit"
    end
    if (st.dashCd or 0) > 0.05 then
        return false, "cooldown"
    end
    if Bridge.Unit.isPaused and Bridge.Unit.isPaused(unit) then
        return false, "paused"
    end
    local dcfg = Balance.dash or { cd = 5.0, minCd = 2.5, distance = 340, shieldPct = 0.12, shieldDur = 0.75 }
    local ux, uy = Bridge.Unit.getXY(unit)
    ux, uy = ux or 0, uy or 0
    local dx, dy = (tx or ux) - ux, (ty or uy) - uy
    local d = math.sqrt(dx * dx + dy * dy)
    local dirX, dirY
    if d >= 10 then
        dirX, dirY = dx / d, dy / d
    else
        local facing = (Bridge.Unit.getFacing and Bridge.Unit.getFacing(unit)) or 90
        local rad = math.rad(facing)
        dirX, dirY = math.cos(rad), math.sin(rad)
    end
    local dist = dcfg.distance or 340
    local nx, ny = clampToRoom(ux + dirX * dist, uy + dirY * dist)
    if Bridge.Unit.setXYKeepOrder then
        Bridge.Unit.setXYKeepOrder(unit, nx, ny)
    elseif Bridge.Unit.setXY then
        Bridge.Unit.setXY(unit, nx, ny)
    end
    if Bridge.Unit.setFacing then
        pcall(Bridge.Unit.setFacing, unit, math.deg(math.atan(dirY, dirX)))
    end
    local maxHp = Bridge.Unit.getMaxHp(unit) or 600
    local shieldAmt = applyShield(st, maxHp * (dcfg.shieldPct or 0.12), dcfg.shieldDur or 0.75)

    local totals = AttrManager.getTotal(st.attrKey) or {}
    local cdr = math.min(Balance.attrCaps.cdr or 50, math.max(0, totals.cdr or 0))
    st.dashCd = math.max(dcfg.minCd or 2.5, (dcfg.cd or 5.0) * (1.0 - cdr / 100.0))
    SpireSkills.syncHeroSpec(unit)

    EventBus.emit("ON_HERO_DASH", {
        unit = unit,
        pid = st.pid,
        fromX = ux,
        fromY = uy,
        tx = nx,
        ty = ny,
        shield = shieldAmt,
    })
    return true, { x = nx, y = ny, shield = shieldAmt, cd = st.dashCd }
end

---H011 今汐「韶光积蕴」队友/AI 协同充能监听：队友或 AI 伙伴施放任意技能时，同步为今汐积攒韶光
local _jinhsiCoBound = false
if not _jinhsiCoBound and EventBus and type(EventBus.on) == "function" then
    _jinhsiCoBound = true
    EventBus.on("ON_SPELL_CAST", function(ev)
        if type(ev) ~= "table" or ev.unit == nil then return end
        local jUnits = {}
        for u, st in pairs(_states) do
            if st and st.heroId == "H011" and u ~= ev.unit and Bridge.Unit.isAlive(u) then
                jUnits[#jUnits + 1] = { u = u, st = st, id = Bridge.Unit.handleId(u) or 0 }
            end
        end
        if #jUnits == 0 then return end
        table.sort(jUnits, function(a, b) return a.id < b.id end)
        for i = 1, #jUnits do
            local ju = jUnits[i]
            local gain = (ju.st.flags and ju.st.flags.jinhsi_co_incandescence) and 6 or 4
            addJinhsiIncandescence(ju.u, ju.st, gain)
        end
    end, 40)
end

return SpireSkills
