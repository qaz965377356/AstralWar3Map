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
local Wave = require "modules.spire_wave_skills"
local CourtSound = require "modules.spire_sound"
local Lotus = require "modules.spire_lotus"
local Inferno = require "modules.spire_inferno"
local Lumina = require "modules.spire_lumina"
local Surface = require "modules.spire_surface"

local SpireSkills = {}

local _states = {} -- unit -> state
local _roomBounds = nil
local _astralBeams = {} -- unit -> active aerial sweeping beam channel
local _whaleUlts = {}   -- unit -> active H010 giant whale multi-wave channel
local _beamSeq = 0

local ASTRAL_BEAM_RAY_MDX = [[astral\models\AstralBeamRay.mdx]]
local ASTRAL_BEAM_IMP_MDX = [[astral\models\AstralBeamImpact.mdx]]
local ASTRAL_BEAM_WAKE_MDX = [[astral\models\AstralBeamWake.mdx]]
local ASTRAL_HALO_MDX = [[astral\models\AstralCrownHalo.mdx]]
local ASTRAL_FRONT_MDX = [[astral\models\AstralFront.mdx]]
local ASTRAL_EVE_MDX = [[astral\models\AstralEve.mdx]]
local ASTRAL_WINGS_MDX = [[astral\models\AstralSeraph.mdx]]
local ASTRAL_NOVA_MDX = [[astral\models\AstralSupernova.mdx]]
local DAFEIU_VORTEX_MDX = [[dafeiyu\models\WhaleVortexRing.mdx]]
local DAFEIU_GEYSER_MDX = [[dafeiyu\models\WhaleGeyserPlume.mdx]]
local DAFEIU_SPLASH_MDX = [[dafeiyu\models\WhaleTideSplash.mdx]]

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

-- 变身后技能 ID 会变化。延迟刷新须按回调执行时的形态找到当前命令卡。
local function activeSkillId(st, slot, baseId)
    if st.heroId == "H005" and st.dragonForm then return Balance.heroes.H005.skills[slot].dragonId or baseId end
    return baseId
end

-- 只改技能实例标题。冷却缩减若重挂了原生命令卡，需要重新写入当前形态标题。
local function syncRealmTitle(unit, st, force)
    if st.heroId ~= "H012" or st.isAI or st.skills.r == 0 or type(Bridge.setAbilityTip) ~= "function" then return end
    if not force and st.titleRealm == st.mindRealm then return end
    local r = Balance.heroes.H012.skills.r
    local title = st.mindRealm and r.realmName or r.name
    Bridge.setAbilityTip(unit, Bridge.Util.s2id(r.id), title .. " [|cffffd880R|r]")
    st.titleRealm = st.mindRealm
end

local function scheduleCdrRefresh(unit, st, slot, abilStr, effCd, baseCd)
    cancelCdrTimer(st, slot)
    if not st or st.isAI or not abilStr or not effCd or not baseCd then return end
    if effCd >= baseCd - 0.15 then return end
    if not (Bridge.Timer and type(Bridge.Timer.after) == "function") then return end
    if not (Bridge.Unit and type(Bridge.Unit.resetAbilityCooldown) == "function") then return end
    local h
    h = Bridge.Timer.after(math.max(0.25, effCd), function()
        if not st.cdrTimers or st.cdrTimers[slot] ~= h then return end
        st.cdrTimers[slot] = nil
        if _states[unit] ~= st or not Bridge.Unit.isAlive(unit) then return end
        if (st.skills[slot] or 0) >= 1 then
            st.cooldowns[slot] = 0
            pcall(Bridge.Unit.resetAbilityCooldown, unit, Bridge.Util.s2id(activeSkillId(st, slot, abilStr)))
            if slot == "r" then syncRealmTitle(unit, st, true) end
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
local function leapTarget(unit, x, y, tx, ty)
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
        if clear(px, py) then return px, py, math.deg(math.atan(dy, dx)) % 360 end
    end
    return x, y
end

local function safeLeap(unit, st, x, y, tx, ty)
    local U = Bridge.Unit
    local px, py, yaw = leapTarget(unit, x, y, tx, ty)
    if not yaw then return x, y end
    U.setXYKeepOrder(unit, px, py)
    local ax, ay = U.getXY(unit)
    if not ax or not ay or not ((ax-px)^2 + (ay-py)^2 <= 32^2) then
        U.setXYKeepOrder(unit, x, y)
        ax, ay = x, y
    end
    if U.setFacing then U.setFacing(unit, yaw) end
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
local function inCorridor(x, y, ox, oy, ang, reach, width, tolerance)
    local dx, dy = x-ox, y-oy
    local c, s = math.cos(ang), math.sin(ang)
    local projection = dx*c + dy*s
    local eps = tolerance or 0
    return projection >= -eps and projection <= reach + eps and math.abs(dx*s - dy*c) <= width + eps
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
    if ch.visualTimer and ch.visualTimer.cancel then
        pcall(ch.visualTimer.cancel)
    end
    safeDestroyFx(ch.beamFx)
    safeDestroyFx(ch.impactFx)
    safeDestroyFx(ch.auraFx)
    safeDestroyFx(ch.wingsFx)
    safeDestroyFx(ch.eveFx)
    if ch.stopLight then pcall(ch.stopLight) end
    if ch.stopEve then pcall(ch.stopEve) end
    local st = _states[unit]
    if st then
        st.beaming = false
        st.beamRemain, st.beamPower, st.beamPercent = 0,0,0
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

local function setSwordForce(unit, st, n, realm)
    local nextValue = math.min(6, math.max(0, n))
    -- 六格先亮出预备形态，只有下一次 Q 或逐云惊霆才真正入境。
    local alternate = st.swordForce == 6 or st.mindRealm
    if realm ~= nil then st.mindRealm = realm end
    local showAlternate = nextValue == 6 or st.mindRealm
    if alternate ~= showAlternate and Bridge.Unit.setAlternate then
        Bridge.Unit.setAlternate(unit, showAlternate)
    end
    st.swordForce = nextValue
    syncRealmTitle(unit, st)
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
    if not st then return end
    if st.heroId == "H011" then
        stopSwordField(unit, st, "r")
        st.lightSeal, st.dragonSeal = false, false
        return
    end
    if st.heroId ~= "H012" then return end
    stopSwordField(unit, st, "e")
    stopSwordField(unit, st, "r")
    setSwordForce(unit, st, 0, false)
end

local wind = Balance.heroes.H007.skills.e

local function clearWind(unit, st)
    if not st or st.heroId ~= "H007" then return end
    st.windArrows, st.windCapacity = 0, nil
    BuffManager.remove(unit, "ranger_windstep")
    SpireSkills.syncHeroSpec(unit)
end

---切房、重置或局终时安全回收全部升空扫射光波与巨鲸引导句柄并强制落地（按创建序号确定性回收）
local function clearGraze(st)
    if not st then return end
    st.lifeEpoch = (st.lifeEpoch or 0)+1
    BuffManager.remove(st.unit, Balance.graze.key)
end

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
    local remUnits = {}
    for u, st in pairs(_states) do
        st.combo = nil
        st.castSequence = (st.castSequence or 0) + 1
        if not st.isAI or st.lotus or st.inferno or st.waveJobs or st.starMarks or st.heroId == "H011" or st.heroId == "H012" or st.heroId == "H007" then
            remUnits[#remUnits + 1] = { u = u, id = Bridge.Unit.handleId(u) or 0 }
        end
    end
    table.sort(remUnits, function(a, b) return a.id < b.id end)
    for i = 1, #remUnits do
        local u = remUnits[i].u
        clearGraze(_states[u])
        Inferno.clear(_states[u])
        Lotus.clear(_states[u])
        Wave.clear(_states[u])
        clearWind(u, _states[u])
        clearSwordFields(u, _states[u])
    end
end

function SpireSkills.isBeaming(unit)
    local fields = _states[unit] and _states[unit].swordFields
    return _astralBeams[unit] ~= nil or _whaleUlts[unit] ~= nil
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
    end
    return radius
end

local function syncTargeting(unit, st)
    if st.isAI or not Bridge.setAbilityTargeting then return end
    local kit = Balance.heroes[st.heroId].skills
    local function refresh(slot)
        if (st.skills[slot] or 0) == 0 then return end
        local size = areaFor(st, slot)
        st.reticles = st.reticles or {}
        if st.reticles[slot] == size then return end
        st.reticles[slot] = size
        Bridge.setAbilityTargeting(unit, Bridge.Util.s2id(kit[slot].id), nil, size)
    end
    if st.heroId == "H010" then
        refresh("w")
        refresh("r")
    elseif st.heroId == "H009" then
        refresh("w")
    end
end

---将英雄的专属机制状态同步写入 Entity.ensureHeroSpec，驱动底部原版 PanelHeroStatus 专属 UI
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

    if Wave.handles(st.heroId) then
        local spec = Entity.ensureHeroSpec(pid, "wave", {})
        local p = st.waveProgress or {}
        spec.heroId = st.heroId
        spec.embers = p.embers or 0
        spec.chimes = p.chimes or 0
        spec.feast = p.feast or 0
        spec.starMarks = st.starBest or 0
        if st.heroId == "H020" then Wave.fillRainSpec(st, spec) end
        spec.starE = st.flags.sky_singularity and 40 or 25
        spec.starR = st.flags.sky_verdict and 20 or 10
        spec.foxRemain = st.familiar and st.familiar.left or 0
        spec.ignition = st.heroId == "H016" and st.combo and st.combo.left or 0
        spec.roost, spec.wick = p.roost or 0, p.wick or 0
        spec.guardCd, spec.guardRemain = p.guardCd or 0, st.guardRemain or 0
        spec.wingRemain = st.wing and math.max(0, st.wing.left or 0) or 0
        spec.lampRemain = st.lamp and math.max(0, st.lamp.left or 0) or 0
        spec.shieldRemain = math.floor(st.shield or 0)
    elseif st.heroId == "H011" then
        local spec = Entity.ensureHeroSpec(pid, "jinhsi", {})
        spec.light, spec.dragon = st.lightSeal, st.dragonSeal
        spec.bonus = st.flags.jinhsi_sun and 40 or 25
    elseif st.heroId == "H012" then
        local spec = Entity.ensureHeroSpec(pid, "shunguang", {})
        spec.stacks = st.swordForce
        spec.mindRealm = st.mindRealm
        spec.bonus = st.swordForce * (st.flags.sg_return and 16 or 12)
    elseif st.heroId == "H008" then
        Lotus.read(st, Entity.ensureHeroSpec(pid, "swordimmortal", {}))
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
        spec.stacks = st.windArrows or 0
        spec.maxStacks = st.windCapacity or wind.charges[math.max(1, st.skills.e or 0)]
        local haste = BuffManager.get(unit, "ranger_windstep")
        spec.hasteRemain = haste and haste.expireTick * 0.1 or 0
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
        spec.beamPower, spec.beamPercent = st.beamPower or 0,st.beamPercent or 0
        spec.shieldRemain = math.floor(st.shield or 0)
    elseif st.heroId == "H010" then
        local spec = Entity.ensureHeroSpec(pid, "dafeiyu", {})
        spec.tokens = st.dafeiyuTokens or 0
        spec.maxTokens = 4
        spec.channeling = st.whaleChanneling == true
        spec.remain = math.max(0, st.whaleRemain or 0)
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
        skills = { q = hcfg.skills.q and 1 or 0, w = 0, e = 0, r = 0, d = 0 },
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
        mindRealm = false,
        qiStacks = 0,
        swordElementIdx = 1,
        astralStacks = 0,
        dafeiyuTokens = 0,
        beaming = false,
        beamRemain = 0,
        whaleChanneling = false,
        whaleRemain = 0,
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
    clearGraze(_states[unit])
    if _states[unit] then Wave.clear(_states[unit]) end
    Inferno.clear(_states[unit])
    Lotus.clear(_states[unit])
    _states[unit] = st
    -- 兼容仍带旧物编的地图，预留技能连旧被动一起移除。
    if hcfg.reservedSkills and Bridge.Unit.removeAbility then
        for _, slot in ipairs({"q","w","e","r","passive"}) do
            Bridge.Unit.removeAbility(unit, Bridge.Util.s2id(hcfg.reservedSkills[slot]))
        end
    end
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
    Lotus.start(st)
    SpireSkills.syncHeroSpec(unit)
    return st
end

function SpireSkills.unregisterUnit(unit, opts)
    clearGraze(_states[unit])
    Inferno.clear(_states[unit])
    Lotus.clear(_states[unit])
    Wave.clear(_states[unit])
    clearWind(unit, _states[unit])
    clearSwordFields(unit, _states[unit])
    stopAstralBeam(unit, true)
    stopWhaleUlt(unit, true)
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
    if oldStateSnap.waveProgress then
        local p = oldStateSnap.waveProgress
        newSt.waveProgress = { dew = p.dew, feast = p.feast, chimes = p.chimes, embers = p.embers, roost = p.roost, wick = p.wick, guardCd = p.guardCd, low = p.low }
    end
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

local function castPoint(st, cfg, x, y, tx, ty)
    local reach = st.dragonForm and cfg.dragonRange or cfg.castRange
    local dx, dy = tx - x, ty - y
    local dist = math.sqrt(dx*dx + dy*dy)
    if reach == 0 or not (dist < math.huge) then return x, y, reach end
    if dist > reach then return x + dx*reach/dist, y + dy*reach/dist, reach end
    return tx, ty, reach
end

-- 本地仅读。实际施法重新从原生事件取坐标，绝不回读预瞄状态。
function SpireSkills.previewTarget(st, slot, shape, x, y, mx, my)
    local cfg = Balance.heroes[st.heroId].skills[slot]
    local tx, ty, reach = castPoint(st, cfg, x, y, mx, my)
    local radius = areaFor(st, slot)
    if shape == "leap" or shape == "dash" then
        tx, ty = leapTarget(st.unit, x, y, tx, ty)
        if cfg.impactRadius then radius = st.skills[slot] >= 3 and cfg.impactRadius or 0 end
    elseif shape == "pierce" then
        local angle, _, distance = resolveCastAngle(st.unit, x, y, tx, ty, true)
        tx, ty = x + math.cos(angle)*distance, y + math.sin(angle)*distance
    end
    return tx, ty, reach, radius
end

---预瞄与原生施法共用贴身死区及面向回退。不保存本地鼠标数据。
function SpireSkills.previewCastYaw(unit, x, y, tx, ty)
    local _, yaw = resolveCastAngle(unit, x, y, tx, ty, true)
    return yaw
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
                if s == "r" then syncRealmTitle(unit, st, true) end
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

-- 原生主箭只增幅一次。贯穿沿用这次暴击，逐个结算副目标抗性，不复制主目标的易伤或护盾。
function SpireSkills.basicHitMultiplier(unit)
    local st = _states[unit]
    if st and (st.windArrows or 0) > 0 and Bridge.Unit.isAlive(unit) then
        return 1 + wind.primaryBonus
    end
    return 1
end

function SpireSkills.onBasicHit(unit, target, raw)
    local st = _states[unit]
    Wave.onBasicHit(st)
    if not st or (st.windArrows or 0) <= 0 or not target or (raw or 0) <= 0
        or not Bridge.Unit.isAlive(unit) or Match.isOver() then return end
    local owner = Bridge.Player.owner(unit)
    if not Bridge.Unit.isEnemy(target, owner) then return end
    local x, y = Bridge.Unit.getXY(unit)
    local tx, ty = Bridge.Unit.getXY(target)
    local dx, dy = tx-x, ty-y
    local angle = (dx == 0 and dy == 0) and math.rad(Bridge.Unit.getFacing(unit)) or math.atan(dy, dx)
    local c, s = math.cos(angle), math.sin(angle)
    st.windArrows = st.windArrows - 1
    if st.windArrows == 0 then st.windCapacity = nil end
    SpireSkills.syncHeroSpec(unit)
    local hits = {}
    local reach, width = wind.reach, wind.pierceWidth
    for _, enemy in ipairs(sortedEnemies(owner, x, y, math.sqrt(reach^2 + width^2))) do
        if enemy ~= target and Bridge.Unit.isEnemy(enemy, owner) then
            local ex, ey = Bridge.Unit.getXY(enemy)
            local along = (ex-x)*c + (ey-y)*s
            if along > 0 and along <= reach and math.abs((ey-y)*c - (ex-x)*s) <= width + 1e-6 then
                hits[#hits+1] = {unit=enemy, x=ex, y=ey, distance=along}
            end
        end
    end
    table.sort(hits, function(a,b)
        if a.distance == b.distance then return Bridge.Unit.handleId(a.unit) < Bridge.Unit.handleId(b.unit) end
        return a.distance < b.distance
    end)
    EventBus.emit("ON_RANGER_PIERCE", {unit=unit, x=x, y=y, tx=tx, ty=ty, yaw=math.deg(angle),
        reach=reach, halfWidth=width, hits=hits, remaining=st.windArrows})
    for _, hit in ipairs(hits) do
        local mult = st.isAI and 1 or (Entity.hasTag(hit.unit, "elite") and Balance.combat.autoEliteMult or Balance.combat.autoMult)
        Damage.fire({source=unit, target=hit.unit, amount=raw * wind.pierceRatio * mult,
            type=Damage.TYPE_PHYSICAL, isSecondary=true})
    end
end

function SpireSkills.onUnitDeath(unit)
    local st = _states[unit]
    if not st then return end
    st.combo = nil
    clearGraze(st)
    Inferno.clear(st)
    Lotus.clear(st)
    if st.heroId == "H008" then SpireSkills.syncHeroSpec(unit) end
    clearWind(unit, st)
    Wave.clear(st)
    clearSwordFields(unit, st)
end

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
        if st then Wave.tick(st, dt) end
        if st and st.heroId == "H008" then
            if Bridge.Unit.isAlive(u) then Lotus.start(st) else Lotus.clear(st) end
        end
        if st and not Bridge.Unit.isAlive(u) then
            if (st.windArrows or 0) > 0 then clearWind(u, st) end
            clearSwordFields(u, st)
        end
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
    clearWind(unit, st)
    Wave.clear(st)
    clearGraze(st)
    Inferno.clear(st)
    Lotus.clear(st)
    Lotus.start(st)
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
function SpireSkills.reduceCooldowns(unit, sec, onlySlot)
    local st = _states[unit]
    if not st or not sec or sec <= 0 then
        return
    end
    local hcfg = Balance.heroes[st.heroId]
    for _, s in ipairs({ "q", "w", "e", "r" }) do
        local before = st.cooldowns[s] or 0
        if before > 0 and (not onlySlot or s == onlySlot) then
            local after = math.max(0, before - sec)
            st.cooldowns[s] = after
            local sc = hcfg and hcfg.skills and hcfg.skills[s]
            if not st.isAI and sc and sc.id and (st.skills[s] or 0) >= 1 then
                if after <= 0.1 then
                    cancelCdrTimer(st, s)
                    if Bridge.Unit and type(Bridge.Unit.resetAbilityCooldown) == "function" then
                        pcall(Bridge.Unit.resetAbilityCooldown, unit, Bridge.Util.s2id(activeSkillId(st, s, sc.id)))
                        if s == "r" then syncRealmTitle(unit, st, true) end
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

Wave.bind({
    skills = SpireSkills, sortedEnemies = sortedEnemies, matchCombo = matchCombo,
    angle = resolveCastAngle, segmentSq = distPointToSegmentSq, corridor = inCorridor,
    leap = safeLeap, syncMana = syncUnitMana, shield = applyShield,
})

-- 明心境内的飞光同时贯穿施法点到剑阵的路径。首段和落剑各自去重。
local function swordTargets(owner, tx, ty, radius, pool, flight)
    if not flight then return sortedEnemies(owner, tx, ty, radius, pool) end
    local all = sortedEnemies(owner, tx, ty, radius + flight.reach, pool)
    local hits = {}
    for i = 1, #all do
        local x, y = Bridge.Unit.getXY(all[i])
        if (x-tx)^2 + (y-ty)^2 <= radius^2
            or distPointToSegmentSq(x, y, flight.x, flight.y, tx, ty) <= flight.width^2 then
            hits[#hits + 1] = all[i]
        end
    end
    return hits
end

local function swordField(unit, st, slot, tx, ty, radius, pool, raw, lv, passiveToken, flight, finish)
    -- 每个剑阵独立推进。新施法只打断升空动作，不取消已放出的剑雨。
    stopSwordField(unit, st, slot)
    local ult = slot == "r"
    local dive = st.heroId == "H011"
    local lastStep = dive and Balance.heroes.H011.skills.r.impactStep or (ult and 23 or 9)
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
            if dive then
                if step == 4 and Bridge.Unit.setAnimation then
                    Bridge.Unit.setAnimation(unit, "spell channel")
                elseif step == 7 and Bridge.Unit.setFlyHeight then
                    Bridge.Unit.setFlyHeight(unit, 0, 145 / .30)
                end
            elseif step == 4 and Bridge.Unit.setAnimation then
                Bridge.Unit.setAnimation(unit, "spell slam")
            elseif step == 16 and Bridge.Unit.setFlyHeight then
                -- 0.80 秒开始下降，在 1.15 秒终击处落地。
                Bridge.Unit.setFlyHeight(unit, 0, 145 / 0.35)
            end
        end
        local weight
        if dive then
            if step == lastStep then weight = 1 end
        elseif not ult and step == 9 then weight = 0.75
        elseif ult and step == 11 then weight = 0.35
        elseif ult and step == 23 then weight = 0.45 + 0.15 * (lv - 1) end
        if weight then
            local hits = swordTargets(owner, tx, ty, radius, pool, flight)
            local settled = 0
            for i = 1, #hits do
                if st.swordFields[slot] ~= ch then return false end
                local tgt = hits[i]
                local amount = math.max(1, math.floor(raw * weight))
                local vuln = BuffManager.get(tgt, "hawke_vuln") or BuffManager.get(tgt, "dafeiyu_vuln")
                    or BuffManager.get(tgt, "astral_vuln")
                local sunder = BuffManager.get(tgt, "warlord_sunder")
                if vuln and vuln.data then amount = math.floor(amount * (1 + (vuln.data.vulnPct or 0))) end
                if sunder and sunder.data then amount = math.floor(amount * (1 + (sunder.data.vulnPct or 0))) end
                local dealt = Damage.fire({source = unit, target = tgt, amount = amount, type = "magic",
                    element = "light", isSkill = true, skipPipelineSpellAmp = true})
                if dealt > 0 then settled = settled + 1 end
            end
            -- 同段群命中只通知一次。伤害回调也可能结束对局或替换当前剑阵。
            if st.swordFields[slot] ~= ch then return false end
            if settled > 0 then Wave.onSkillHit(st, passiveToken) end
            if not Match.isOver() and Bridge.Unit.isAlive(unit) then
                if dive and settled > 0 then
                    st.lightSeal, st.dragonSeal = true, true
                    SpireSkills.syncHeroSpec(unit)
                end
                EventBus.emit("ON_SWORD_FIELD_STEP", {
                    heroId = st.heroId,
                    unit = unit, pid = st.pid, slot = slot, tx = tx, ty = ty,
                    final = step == lastStep, hits = settled,
                    flyingLight = flight ~= nil, realmFinish = finish,
                })
            end
        end
        if step >= lastStep then
            stopSwordField(unit, st, slot, true)
            return false
        end
    end)
end

local function amplifyTarget(tgt, amount, sunderBonus)
    local vuln = BuffManager.get(tgt, "hawke_vuln") or BuffManager.get(tgt, "dafeiyu_vuln") or BuffManager.get(tgt, "astral_vuln")
    local sunder = BuffManager.get(tgt, "warlord_sunder")
    if vuln and vuln.data and vuln.data.vulnPct then
        amount = math.floor(amount * (1 + vuln.data.vulnPct))
    end
    if sunder and sunder.data and sunder.data.vulnPct then
        amount = math.floor(amount * (1 + sunder.data.vulnPct + (sunderBonus or 0)))
    end
    return amount
end

---校验解锁、冷却和法力，然后分发英雄技能。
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
    if st.swordFields and st.swordFields.r and Bridge.Unit.setFlyHeight then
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
    local sustained = slot == "r" and (st.heroId == "H009" or st.heroId == "H010")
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
    local tx, ty = opts.tx or ux or 0, opts.ty or uy or 0
    local slv = st.skills[slot]
    -- 原生指示圈、伙伴选点和伤害判定共用同一份射程。零射程始终以自身为圆心。
    local reachLimit
    tx, ty, reachLimit = castPoint(st, scfg, ux, uy, tx, ty)
    local radius = areaFor(st, slot)
    local links
    actualRadius = radius
    if Wave.handles(st.heroId) then
        return Wave.cast(st, slot, opts, ux, uy, tx, ty)
    end
    local passiveToken = (st.flags.evo_roost or st.flags.evo_wick or st.flags.evo_rekindle or st.flags.evo_chimes or st.flags.evo_feast or st.flags.evo_dew) and {} or nil
    if (st.heroId == "H001" or st.heroId == "H012") and slot == "w" and not st.isAI then
        tx, ty = safeLeap(unit, st, ux, uy, tx, ty)
    end
    local targets
    if st.heroId == "H011" and (slot == "q" or slot == "e") then
        -- 伙伴只发出斩波，不强制位移。玩家以可站立的实际终点结算。
        if slot == "q" and not st.isAI then tx, ty = safeLeap(unit, st, ux, uy, tx, ty) end
        actualReach = math.sqrt((tx-ux)^2 + (ty-uy)^2)
        actualHalfW = scfg.halfWidth or scfg.flightWidth
        castYaw = math.deg(math.atan(ty-uy, tx-ux))
        actualRadius = math.max(radius, actualHalfW)
        targets = swordTargets(Bridge.Player.owner(unit), tx, ty, actualRadius, opts.enemies,
            { x = ux, y = uy, reach = actualReach, width = actualHalfW })
    elseif st.heroId == "H011" and slot == "r" then
        targets = {} -- 俯冲锁地，落地时重新枚举。
    elseif slot == "q" and (st.heroId == "H007" or (st.heroId == "H005" and st.dragonForm)) then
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
            local width = fan and (scfg.dragonStartWidth + (actualHalfW-scfg.dragonStartWidth)*math.max(0, along)/actualReach) or actualHalfW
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
    -- 只透传表现所需的本次结算快照，导演不重选目标或复算伤害。
    local pulled, healedAllies, stunned
    local swordIndex, swordShot
    local giantSword = false
    local forceCrit = false
    local dmgType = "magic"

    local fieldDamage, fullSwordForce, mindRealm, realmEntry, realmFinish, flight
    local skillName = scfg.name
    local sealCount
    if st.heroId == "H011" then
        if slot == "q" then
            if #targets > 0 then st.lightSeal = true end
        elseif slot == "w" then
            if #targets > 0 then st.dragonSeal = true end
            local pct = st.flags.jinhsi_scale and .22 or scfg.shieldPct
            shieldGranted = applyShield(st, Bridge.Unit.getMaxHp(unit) * pct, 4)
        elseif slot == "e" then
            sealCount = (st.lightSeal and 1 or 0) + (st.dragonSeal and 1 or 0)
            extraMult = 1 + sealCount * (st.flags.jinhsi_sun and .40 or .25)
            st.lightSeal, st.dragonSeal = false, false
        elseif slot == "r" then
            local raw = SpireSkills.computeSkillDamage(unit, slot, scfg.baseDmg, 1)
            swordField(unit, st, slot, tx, ty, radius, opts.enemies, raw, slv, passiveToken)
        end
    elseif st.heroId == "H012" then
        local force = st.swordForce
        mindRealm = st.mindRealm
        if slot == "q" or slot == "w" then
            if slot == "q" and (force == 6 or mindRealm) then
                extraMult = st.flags.sg_glint and 1.60 or 1.30
                if not mindRealm then
                    realmEntry = true
                    setSwordForce(unit, st, force, true)
                end
            end
            local awakened = (slot == "q" and st.flags.sg_glint) or (slot == "w" and st.flags.sg_mirror)
            if #targets > 0 then setSwordForce(unit, st, force + (awakened and 3 or 2)) end
        else
            if slot == "e" then
                if mindRealm then
                    skillName = scfg.realmName
                    castYaw = math.deg(math.atan(ty - uy, tx - ux))
                    actualReach, actualHalfW = math.sqrt((tx-ux)^2 + (ty-uy)^2), scfg.flightWidth
                    flight = { x = ux, y = uy, reach = actualReach, width = actualHalfW }
                    targets = swordTargets(Bridge.Player.owner(unit), tx, ty, radius, opts.enemies, flight)
                end
                fullSwordForce = force == 6
                extraMult = 1 + force * (st.flags.sg_return and 0.16 or 0.12)
                setSwordForce(unit, st, force == 6 and st.flags.sg_return and 2 or 0)
                if force == 6 then
                    st.mana = math.min(st.maxMana, st.mana + 25)
                    syncUnitMana(unit, st)
                end
            else
                -- 两种终结技共用 A073 与同一冷却。境内先用 E 不会吞掉收招，也不能刷新 R。
                realmEntry, realmFinish = not mindRealm, mindRealm
                if realmFinish then skillName = scfg.realmName end
                setSwordForce(unit, st, realmFinish and 0 or 6, realmEntry)
            end
            local raw = SpireSkills.computeSkillDamage(unit, slot, scfg.baseDmg, extraMult)
            fieldDamage = math.max(1, math.floor(raw * (slot == "r" and 0.20 or 0.25)))
            swordField(unit, st, slot, tx, ty, radius, opts.enemies, raw, slv, passiveToken, flight, realmFinish)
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
                    pulled = true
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
                    if slot == "w" and a ~= unit and acur < amax and hAmt > 0 then
                        healedAllies = healedAllies or {}
                        if #healedAllies < 3 then healedAllies[#healedAllies+1] = a end
                    end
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
            -- 余箭按普攻次数保留，独立于短时加速。再次开启只补满。
            st.windArrows = scfg.charges[slv]
            st.windCapacity = st.windArrows
            local dur = scfg.dur or 4.5
            local spdB = (scfg.spdBonus or 60) + (slv >= 3 and 25 or 0)
            local aspdB = (scfg.aspdPct or 35) + (slv >= 5 and 20 or 0)
            local critB = st.flags.ranger_e_reset and 20 or 0
            st.teamDmgAmpRemain = math.max(st.teamDmgAmpRemain or 0, dur)
            local function applyWind()
                AttrManager.setSource(st.attrKey, "spire_skill_buff", { spd = spdB, aspd = aspdB, crit = critB, spellCrit = critB })
                SpireSkills.syncHeroBaseStats(unit)
            end
            BuffManager.apply(unit, {
                key = "ranger_windstep", duration = dur,
                onAttach = applyWind, onRefresh = applyWind,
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
            local maxHp = math.max(1, Bridge.Unit.getMaxHp(unit) or 600)
            shieldGranted = applyShield(st, maxHp * scfg.shieldPct, scfg.dur)
            BuffManager.apply(unit, {
                key = "si_lotus_heart", duration = scfg.dur,
                onAttach = function()
                    AttrManager.setSource(st.attrKey, "spire_skill_buff", { aspd = scfg.aspdPct, spd = scfg.speed })
                    SpireSkills.syncHeroBaseStats(unit)
                end,
                onDetach = function()
                    if _states[unit] ~= st then return end
                    AttrManager.removeSource(st.attrKey, "spire_skill_buff")
                    if Bridge.Unit.isAlive(unit) then SpireSkills.syncHeroBaseStats(unit) end
                end,
            })
        end
        local candidates, aimX, aimY = targets, tx, ty
        if slot == "e" then
            candidates = sortedEnemies(Bridge.Player.owner(unit), ux, uy, hcfg.flyingSwords.seekRadius, opts.enemies)
            if #candidates == 0 then
                local a = math.rad(Bridge.Unit.getFacing and Bridge.Unit.getFacing(unit) or 0)
                aimX, aimY = ux + 360*math.cos(a), uy + 360*math.sin(a)
            end
        end
        Lotus.start(st)
        swordShot = { set=st.lotus, x=aimX, y=aimY, candidates=candidates,
            raw=SpireSkills.computeSkillDamage(unit, slot, hcfg.flyingSwords.baseDmg) }
        if slot == "w" then
            for i=1,#targets do
                local tgt = targets[i]
                if not Entity.hasTag(tgt,"boss") and Bridge.Unit.setXYKeepOrder then
                    local x,y = Bridge.Unit.getXY(tgt)
                    local px,py = clampToRoom(x + (tx-x)*scfg.pullRatio, y + (ty-y)*scfg.pullRatio)
                    if not Bridge.Unit.canStandAt or Bridge.Unit.canStandAt(px,py) then
                        Bridge.Unit.setXYKeepOrder(tgt,px,py)
                        pulled = true
                    end
                end
            end
        elseif slot == "r" then
            local raw = SpireSkills.computeSkillDamage(unit, slot, scfg.baseDmg)
            fieldDamage = math.max(1, math.floor(raw * scfg.phases[1].ratio))
            Lotus.field(st, tx,ty,radius, opts.enemies, raw, sortedEnemies, amplifyTarget,
                function() Wave.onSkillHit(st, passiveToken) end)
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
            actualRadius = slv >= 3 and scfg.impactRadius or nil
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
                local landTargets = sortedEnemies(Bridge.Player.owner(unit), dstX, dstY, scfg.impactRadius, opts.enemies)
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
            -- R《天穹极光·星冠扫射》：升空至高度 220，从额心星冠单句柄 3D 光波持续扫射周边敌人 4.0~5.5 秒！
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
            local beamThick = Lumina.width(0,sweepDur,slv)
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

            -- 仅表现读取地形。上坡目标可高于起点，保留有符号俯仰和实际长度。
            local function beamPose(cx, cy, flyZ)
                local rad = math.rad(curYaw)
                local dx, dy = math.cos(rad), math.sin(rad)
                local sx, sy = cx + dx * HEAD_FWD_OFFSET, cy + dy * HEAD_FWD_OFFSET
                local ex, ey = cx + dx * curHitDist, cy + dy * curHitDist
                local sz = getTerZ(sx, sy) + flyZ + HEAD_Z_OFFSET
                local ez = getTerZ(ex, ey) + IMPACT_Z_OFFSET
                local distance, drop = curHitDist - HEAD_FWD_OFFSET, sz - ez
                return sx, sy, sz, ex, ey, ez, math.deg(math.atan(drop, distance)),
                    math.sqrt(distance * distance + drop * drop) / BEAM_BASE_LEN
            end
            local srcX0, srcY0, srcZ0, hitX0, hitY0, hitZ0, initPitch, initScaleX = beamPose(hx0, hy0, 0)

            local beamFx = Bridge.Effect and type(Bridge.Effect.create) == "function"
                and Bridge.Effect.create(ASTRAL_BEAM_RAY_MDX, srcX0, srcY0, {
                    z = srcZ0, yawDeg = curYaw, pitchDeg = initPitch,
                    scaleX = initScaleX, scaleY = beamThick, scaleZ = beamThick, speed=4.5/sweepDur,
                    core = true,
                }) or nil
            local impactFx = Bridge.Effect and type(Bridge.Effect.create) == "function"
                and Bridge.Effect.create(ASTRAL_BEAM_IMP_MDX, hitX0, hitY0, {
                    z = hitZ0, scale = 1, yawDeg=curYaw, core = true,
                }) or nil
            local auraFx = Bridge.Effect and type(Bridge.Effect.create) == "function"
                and Bridge.Effect.create(ASTRAL_HALO_MDX, hx0, hy0, Surface.options(hx0,hy0,180,180,{core=true})) or nil

            -- The lift, breathing and closing beats share a single clip, even with the +1s relic.
            local function bank(angle)
                local a = math.rad(angle)
                local x = math.cos(a)
                return (42+19*math.max(0,math.sin(a)))*x/math.sqrt(.19+x*x)
            end
            local wingsFx = Bridge.Effect and type(Bridge.Effect.create) == "function"
                and Bridge.Effect.create(ASTRAL_WINGS_MDX,hx0,hy0,{
                    z=getTerZ(hx0,hy0), speed=4.5/sweepDur, scale=.94, yawDeg=bank(curYaw), core=true
                }) or nil
            local totalTicks = math.max(1, math.floor(sweepDur / 0.20 + 0.5))
            local tickRawDmg = math.max(8, math.floor(SpireSkills.computeSkillDamage(unit, "r", scfg.baseDmg or 285, extraMult * 1.18) / (totalTicks * 0.55)))

            local schedule = Lumina.schedule(sweepDur,tickRawDmg)
            local tick = 0
            local function doBeamDamageTick(cx, cy, hitX, hitY)
                tick = tick+1
                local pulse = schedule[math.min(tick,#schedule)]
                st.beamPower = pulse / schedule[#schedule]
                st.beamPercent = math.floor(100*pulse/tickRawDmg+.5)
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
                        local amt = pulse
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
                if tickSum > 0 then Wave.onSkillHit(st, passiveToken) end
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
                wingsFx = wingsFx,
                timer = nil,
            }
            _astralBeams[unit] = ch
            if Bridge.startCastSound then
                ch.stopLight = Bridge.startCastSound([[resource\CourtAudio\Firmament.wav]],hx0,hy0,81,4.5/sweepDur,1000*sweepDur+90)
            end

            if Bridge.Timer and type(Bridge.Timer.every) == "function" then
                -- 表现只读取当前朝向和射程。独立刷新，避免改变原 30ms 索敌步长和命中顺序。
                local frame = 0
                ch.visualTimer = Bridge.Timer.every(0.05, function()
                    if _astralBeams[unit] ~= ch or not Bridge.Unit.isAlive(unit) then
                        return false
                    end
                    frame = frame + 1
                    -- A058 的 0.15s 原生后摇结束后，0.20s 恢复展翼，此后每 1.90s 保活。
                    if frame >= 4 and (frame - 4) % 38 == 0 and Bridge.Unit.setAnimation then
                        pcall(Bridge.Unit.setAnimation, unit, "spell channel")
                    end

                    local cx, cy = Bridge.Unit.getXY(unit)
                    cx, cy = cx or hx0, cy or hy0
                    local flyZ = math.min(LIFT_HEIGHT, frame * 0.05 * LIFT_RATE)

                    local srcX, srcY, srcWorldZ, hitX, hitY, hitWorldZ, pitchDeg, scaleX = beamPose(cx, cy, flyZ)
                    if beamFx and Bridge.Effect then
                        if type(Bridge.Effect.move) == "function" then
                            Bridge.Effect.move(beamFx, srcX, srcY, srcWorldZ)
                        end
                        if type(Bridge.Effect.setTransform) == "function" then
                            local width = Lumina.width(frame*.05,sweepDur,slv)
                            Bridge.Effect.setTransform(beamFx, curYaw, pitchDeg, scaleX, width, width)
                        end
                    end
                    if impactFx and Bridge.Effect and type(Bridge.Effect.move) == "function" then
                        Bridge.Effect.move(impactFx, hitX, hitY, hitWorldZ)
                        if Bridge.Effect.setYaw then
                            Bridge.Effect.setYaw(impactFx,curYaw,1+.76*Lumina.power(frame*.05,sweepDur))
                        end
                    end
                    if auraFx and (cx~=hx0 or cy~=hy0) then
                        Surface.fit(auraFx,cx,cy,180,180)
                        hx0,hy0=cx,cy
                    end
                    if wingsFx and Bridge.Effect and Bridge.Effect.move then
                        Bridge.Effect.move(wingsFx,cx,cy,getTerZ(cx,cy) + flyZ)
                        if Bridge.Effect.setYaw then Bridge.Effect.setYaw(wingsFx, bank(curYaw)) end
                    end
                    if slv >= 3 and frame*.05 >= sweepDur-.76 then
                        if not ch.closing then
                            ch.closing = true
                            if Bridge.Effect and Bridge.Effect.create then
                                ch.eveFx = Bridge.Effect.create(ASTRAL_EVE_MDX,cx,cy,
                                    {z=getTerZ(cx,cy)+5,core=true})
                            end
                            if Bridge.startCastSound then
                                ch.stopEve = Bridge.startCastSound([[resource\CourtAudio\Eclipse.wav]],cx,cy,75)
                            end
                        elseif ch.eveFx and Bridge.Effect.move then
                            Bridge.Effect.move(ch.eveFx,cx,cy,getTerZ(cx,cy)+5)
                        end
                    end
                    -- 每 0.15s 留下一枚短扫痕，0.42s 内最多三枚共存。
                    if frame % 3 == 0 then
                        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                            Bridge.Effect.timed(ASTRAL_BEAM_WAKE_MDX, hitX, hitY, 0.42, {
                                scale = .61+.74*Lumina.power(frame*.05,sweepDur),
                                yawDeg = curYaw,
                                z = hitWorldZ,
                            }, { core = true })
                        end
                    end
                end)

                local dt = 0.03
                local elapsed = 0
                local lockIdx = 1
                local lockElapsed = 0
                local dmgAccum = 0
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
                    dmgAccum = dmgAccum + dt
                    st.beamRemain = math.max(0, sweepDur - elapsed)

                    local cx, cy = Bridge.Unit.getXY(unit)
                    cx, cy = cx or hx0, cy or hy0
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
                    local hitX = cx + math.cos(rad) * curHitDist
                    local hitY = cy + math.sin(rad) * curHitDist
                    if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, unit, curYaw) end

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
                                Bridge.Effect.timed(ASTRAL_FRONT_MDX,cx,cy,1.45,
                                    Surface.options(cx,cy,460,460),{core=true})
                                Bridge.Effect.timed(ASTRAL_NOVA_MDX, cx, cy, 1.45, {
                                    z = getTerZ(cx, cy) + 14, scale = 1.0,
                                }, { core = true })
                            end
                            if Bridge.PlaySoundAt then
                                pcall(Bridge.PlaySoundAt, [[resource\SkillAudio\H009_Nova.wav]], cx, cy, 70, .08, {volume=66})
                                pcall(Bridge.PlaySoundAt, [[resource\CourtAudio\Daybreak.wav]], cx, cy, 125, .08, {volume=103})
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
            local rayAngles = st.flags.dafeiyu_q_parallel and { ang, ang + math.rad(scfg.parallelAngle), ang - math.rad(scfg.parallelAngle) } or { ang }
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
            actualRadius = slv >= 3 and scfg.impactRadius or 180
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
                local landTargets = sortedEnemies(owner, dstX, dstY, scfg.impactRadius, opts.enemies)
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
                -- 破浪与伤害共用实际命中回调，中断后不会出现迟到的末轮音。
                if isFinal then CourtSound.cue("Breach", tx, ty, 96, .94)
                elseif waveIdx > 1 then CourtSound.cue("Undertow", tx, ty, 69, .86 + waveIdx*.067) end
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
                if wDealt > 0 then Wave.onSkillHit(st, passiveToken) end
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
                    if st.heroId == "H004" then
                        stunned = stunned or {}
                        if #stunned < 3 then stunned[#stunned+1] = linked[i] end
                    end
                end
            end
        elseif st.heroId == "H010" or (st.heroId == "H005" and not st.dragonForm) then
            local refund = st.heroId == "H010" and math.min(32, #linked * 8) or 24
            st.mana = math.min(st.maxMana, st.mana + refund)
            syncUnitMana(unit, st)
        elseif st.heroId == "H008" and not giantSword then
            giantSword, st.qiStacks = true, 0
            extraMult = extraMult * (1 + scfg.giantSwordBonus)
        elseif st.heroId == "H011" then
            st.mana = math.min(st.maxMana, st.mana + 25)
            syncUnitMana(unit, st)
        elseif st.heroId == "H012" then
            setSwordForce(unit, st, st.swordForce + 2)
            shieldGranted = applyShield(st, Bridge.Unit.getMaxHp(unit) * (st.flags.sg_mirror and 0.22 or 0.12), 4)
        end
    end

    if st.heroId == "H005" and slot == "r" then
        local raw = SpireSkills.computeSkillDamage(unit, slot, scfg.baseDmg, extraMult)
        totalDealt = Inferno.cast(st, tx, ty, actualRadius, raw, opts.enemies, targets, sortedEnemies, amplifyTarget,
            function() Wave.onSkillHit(st, passiveToken) end, syncUnitMana)
    elseif (scfg.baseDmg or 0) > 0 and #targets > 0 and not (st.heroId == "H009" and slot == "r") and not (st.heroId == "H010" and slot == "r") then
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
            finalAmt = amplifyTarget(tgt, finalAmt, (st.heroId == "H001" and slot == "r" and slv >= 2) and .25 or 0)
            local wasAlive = Bridge.Unit.isAlive(tgt)
            local crit = forcedCritMult
            local res = Damage.fire({
                source = unit,
                target = tgt,
                amount = finalAmt,
                type = dmgType,
                element = elem,
                spellCritMult = crit,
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

    -- 同一施法帧内，主招先结算，飞剑只锁定本次范围里仍存活的敌人。
    -- 首击若已经触发清场、转职或终局，旧剑位不能跨场次重建。
    if swordShot and swordShot.set and swordShot.set == st.lotus then
        swordIndex = Lotus.launch(st, swordShot.x, swordShot.y, swordShot.candidates, swordShot.raw,
            syncUnitMana, SpireSkills.syncHeroSpec)
    end
    if totalDealt > 0 and not (st.heroId == "H005" and slot == "r") then Wave.onSkillHit(st, passiveToken) end
    local highlights
    if (slot == hcfg.combo.opener and st.combo and (st.skills[hcfg.combo.finisher] or 0) > 0)
        or (st.heroId == "H004" and slot == "e") then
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
        pulled = pulled,
        healedAllies = healedAllies,
        stunned = stunned,
        swordIndex = swordIndex,
        twin = st.heroId == "H008" and slot == "w" and st.flags.si_w_twin_blades or nil,
        unit = unit,
        caster = unit,
        heroId = st.heroId,
        isAI = st.isAI,
        pid = st.pid,
        slot = slot,
        skillName = skillName,
        level = slv,
        tx = tx,
        ty = ty,
        fromX = castFromX,
        fromY = castFromY,
        element = elem,
        giantSword = giantSword,
        sealCount = sealCount,
        fullSwordForce = fullSwordForce,
        mindRealm = mindRealm,
        realmEntry = realmEntry,
        realmFinish = realmFinish,
        flyingLight = flight ~= nil,
        dragonForm = st.dragonForm,
        parallelQ = (st.heroId == "H010" and slot == "q" and st.flags.dafeiyu_q_parallel == true) or nil,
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
function SpireSkills.absorbDamage(unit, incoming, cause)
    local st = _states[unit]
    if not st or not incoming or incoming <= 0 then
        return incoming or 0
    end
    local totals = AttrManager.getTotal(st.attrKey) or {}
    local dr = math.min(Balance.attrCaps.dmgReduce or 65, math.max(0, totals.dmgReduce or 0))
    local afterDr = incoming * (1.0 - dr / 100.0)
    if st.heroId == "H020" and st.rainGuard and cause ~= "cost" then
        afterDr = Wave.intercept(st, afterDr)
    end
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

return SpireSkills
