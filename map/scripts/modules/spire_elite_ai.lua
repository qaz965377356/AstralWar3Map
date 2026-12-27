---[L3] 《碎渊高塔》特性精英怪技能驱动引擎
---  * 狂噬食尸鬼 (ugho): 高频起跳并附带扫尾刀光跃袭目标位置，落地造成伤害 + 1.2s 眩晕
---  * 冥网魔蛛   (ucry): 定期朝英雄投掷蛛网弹道，命中造成伤害 + 3.0s 硬控束缚
---  * 屠戮憎恶   (uabo): 举刀定格蓄力 1.5s（带地面红圈预警框），重斩范围高伤 + 5.0s 持续流血
---  * 死灵大法师 (unec): 蓄力后召唤骷髅仆从并在脚下布放凋零法阵，持续伤害并减速
---  * 炼狱魔卫   (nfgb): 连续 3 次追踪地狱爆裂预警砸击，高伤并附加灼烧减速（死亡取消未落地击）
---  * 末日灾厄   (nbal): 扇形齐射 3 发末日厄弹，命中伤害并附加 3.0s【+18% 易伤诅咒】
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local AttrManager = require "core.attr_manager"
local BuffManager = require "core.buff_manager"
local Damage = require "core.damage_pipeline"
local Match = require "core.match_state"
local Projectile = require "core.projectile"
local RoomsCfg = require "config.spire_rooms_cfg"
local SpireSkills = require "modules.spire_skills"
local AIPartner = require "modules.spire_ai_partner"
local BossAI = require "modules.spire_boss_ai"

local Graze = require "modules.spire_graze"
local Surface = require "modules.spire_surface"
local EliteAI = {}

local VFX = {
    telegraph  = [[starcourt\vfx\Danger.mdx]],
    edge       = [[starcourt\vfx\Edge.mdx]],
    shockRing  = [[common\models\VfxShockwaveRing.mdx]],
    slashHoriz = [[common\models\VfxSlashHorizontal.mdx]],
    slashHeavy = [[common\models\VfxSlashHeavyCleave.mdx]],
    bloodAura  = [[warlord\models\WarlordBloodAura.mdx]],
    stunTarget = [[Abilities\Spells\Human\Thunderclap\ThunderClapTarget.mdx]],
    webMissile = [[Abilities\Spells\Undead\Web\Webmissile.mdx]],
    webTarget  = [[Abilities\Spells\Undead\Web\WebTarget.mdx]],
    bloodSplatter = [[Objects\Spawnmodels\Human\HumanBlood\BloodElfSpellThiefBlood.mdx]],
    gravityRing = [[astral\models\AstralGravityRing.mdx]],
    arcaneOrb   = [[common\models\VfxSpellArcaneOrb.mdx]],
    fireBurst   = [[common\models\VfxSpellFireBurst.mdx]],
    raiseDead   = [[Abilities\Spells\Undead\RaiseSkeletonWarrior\RaiseSkeleton.mdx]],
    rainFire    = [[Abilities\Spells\Demon\RainOfFire\RainOfFireTarget.mdx]],
    doomMissile = [[Abilities\Weapons\DemonHunterMissile\DemonHunterMissile.mdx]],
    doomTarget  = [[Abilities\Spells\Other\Doom\DoomTarget.mdx]],
}

local SFX = {
    slam = [[Units\Orc\HeroTaurenChieftain\WarStompBirth1.wav]],
    web  = [[Abilities\Spells\Undead\Web\WebTarget1.wav]],
}

local _elites = {}        -- 有序数组：存活中的特性精英记录
local _timers = {}        -- 全部托管定时器句柄（after / every）
local _effects = {}       -- 全部托管持久特效句柄（create / attach）
local _debuffTargets = {} -- 曾挂载过精英 Debuff 的友方单位（有序）
local _summons = {}       -- 死灵大法师召唤的骷髅仆从（有序）
local _finishBound = false

local function dist(x1, y1, x2, y2)
    local dx, dy = (x2 or 0) - (x1 or 0), (y2 or 0) - (y1 or 0)
    return math.sqrt(dx * dx + dy * dy)
end

local function clampToRoom(x, y, room)
    if not room then
        return x, y
    end
    local minX = room.cx - room.hx + 120
    local maxX = room.cx + room.hx - 120
    local minY = room.cy - room.hy + 120
    local maxY = room.cy + room.hy - 120
    return math.max(minX, math.min(maxX, x)), math.max(minY, math.min(maxY, y))
end

local function angleBetweenDeg(x1, y1, x2, y2)
    if Bridge.Util and type(Bridge.Util.angleBetween) == "function" then
        return Bridge.Util.angleBetween(x1, y1, x2, y2)
    end
    return math.deg(math.atan((y2 or 0) - (y1 or 0), (x2 or 0) - (x1 or 0)))
end

local function trackFx(path, x, y, scale, delay)
    if Bridge.Effect and type(Bridge.Effect.create) == "function" then
        local options = delay and Surface.options(x,y,scale*200,200,{speed=1/delay,core=true})
            or { scale = scale or 1.0, core = true }
        local fx = Bridge.Effect.create(path, x, y, options)
        if fx ~= nil then
            _effects[#_effects + 1] = fx
        end
        return fx
    end
    return nil
end

local function trackAttach(path, unit, point)
    if Bridge.Effect and type(Bridge.Effect.attach) == "function" and unit ~= nil then
        local fx = Bridge.Effect.attach(path, unit, point or "origin")
        if fx ~= nil then
            _effects[#_effects + 1] = fx
        end
        return fx
    end
    return nil
end

local function destroyTrackedFx(fx)
    if fx == nil then
        return
    end
    for i = #_effects, 1, -1 do
        if _effects[i] == fx then
            table.remove(_effects, i)
            break
        end
    end
    if Bridge.Effect and type(Bridge.Effect.destroy) == "function" then
        pcall(Bridge.Effect.destroy, fx)
    end
end

local function removeTimerFromList(h)
    for i = #_timers, 1, -1 do
        if _timers[i] == h then
            table.remove(_timers, i)
            return
        end
    end
end

local function cancelTrackedTimer(h)
    if h == nil then
        return
    end
    removeTimerFromList(h)
    if h.cancel then
        pcall(h.cancel)
    end
end

local function scheduleAfter(sec, fn)
    if not (Bridge.Timer and type(Bridge.Timer.after) == "function") then
        return nil
    end
    local h
    h = Bridge.Timer.after(sec, function()
        removeTimerFromList(h)
        if not Match.isOver() then
            fn()
        end
    end)
    if h ~= nil then
        _timers[#_timers + 1] = h
    end
    return h
end

local function scheduleEvery(dt, fn)
    if not (Bridge.Timer and type(Bridge.Timer.every) == "function") then
        return nil
    end
    local h
    h = Bridge.Timer.every(dt, function()
        if Match.isOver() then
            cancelTrackedTimer(h)
            return false
        end
        local keep = fn()
        if keep == false then
            cancelTrackedTimer(h)
            return false
        end
    end)
    if h ~= nil then
        _timers[#_timers + 1] = h
    end
    return h
end

local function recordDebuffTarget(u)
    if u == nil then
        return
    end
    for i = 1, #_debuffTargets do
        if _debuffTargets[i] == u then
            return
        end
    end
    _debuffTargets[#_debuffTargets + 1] = u
end

local function collectAliveAllies(humanPids, includeAI)
    local out = {}
    for i = 1, #(humanPids or {}) do
        local h = Entity.getHero(humanPids[i])
        if h and Bridge.Unit.isAlive(h) then
            out[#out + 1] = h
        end
    end
    if includeAI then
        local ai = AIPartner.getUnit()
        if ai and Bridge.Unit.isAlive(ai) then
            out[#out + 1] = ai
        end
    end
    return out
end

local function resolveLiveSource(source)
    if source ~= nil and Bridge.Unit.isAlive(source) then
        return source
    end
    local enemies = Entity.listByTag and Entity.listByTag("enemy") or {}
    for i = 1, #enemies do
        if Bridge.Unit.isAlive(enemies[i]) then
            return enemies[i]
        end
    end
    return nil
end

local function dealEliteDamage(source, target, dmg, dmgType)
    local atkSrc = resolveLiveSource(source)
    if not atkSrc or not target or not Bridge.Unit.isAlive(target) or not dmg or dmg <= 0 then
        return nil
    end
    if BossAI.isUnitInSanctuary and BossAI.isUnitInSanctuary(target) then
        return 0
    end
    local after = SpireSkills.absorbDamage(target, dmg)
    if after > 0 then
        Damage.fire({
            source = atkSrc,
            target = target,
            amount = after,
            type = dmgType or Damage.TYPE_PHYSICAL,
            isSecondary = true,
        })
    end
    return after
end

local function applyTimedSlow(target, buffKey, slowAmt, duration, fxPath)
    if not target or not Bridge.Unit.isAlive(target) then
        return false
    end
    if BossAI.isUnitInSanctuary and BossAI.isUnitInSanctuary(target) then
        return false
    end
    recordDebuffTarget(target)
    BuffManager.apply(target, {
        key = buffKey,
        duration = duration or 2.0,
        onAttach = function(h)
            local st = SpireSkills.getState and SpireSkills.getState(target)
            if st and st.attrKey ~= nil then
                h._attrKey = st.attrKey
                AttrManager.setSource(st.attrKey, buffKey, { spd = -(slowAmt or 80) })
                SpireSkills.syncHeroBaseStats(target)
            end
            if fxPath then
                h._eliteFx = trackAttach(fxPath, target, "origin")
            end
        end,
        onDetach = function(h)
            if h._attrKey ~= nil then
                AttrManager.removeSource(h._attrKey, buffKey)
                if Bridge.Unit.isAlive(target) then
                    SpireSkills.syncHeroBaseStats(target)
                end
            end
            destroyTrackedFx(h._eliteFx)
            h._eliteFx = nil
        end,
    })
    return true
end

local function trackRecTimer(rec, h)
    if rec and h ~= nil then
        rec.extraTimers = rec.extraTimers or {}
        rec.extraTimers[#rec.extraTimers + 1] = h
    end
    return h
end

local function trackRecFx(rec, fx)
    if rec and fx ~= nil then
        rec.extraFxs = rec.extraFxs or {}
        rec.extraFxs[#rec.extraFxs + 1] = fx
    end
    return fx
end

local function destroyRecFx(rec, fx)
    if rec and rec.extraFxs and fx ~= nil then
        for i = #rec.extraFxs, 1, -1 do
            if rec.extraFxs[i] == fx then
                table.remove(rec.extraFxs, i)
                break
            end
        end
    end
    destroyTrackedFx(fx)
end

local function clearRecordPending(rec)
    if not rec then
        return
    end
    if rec.windupFx ~= nil then
        destroyTrackedFx(rec.windupFx)
        rec.windupFx = nil
    end
    if rec.windupTimer ~= nil then
        cancelTrackedTimer(rec.windupTimer)
        rec.windupTimer = nil
    end
    if rec.cleaveTimer ~= nil then
        cancelTrackedTimer(rec.cleaveTimer)
        rec.cleaveTimer = nil
    end
    if rec.leapTimer ~= nil then
        cancelTrackedTimer(rec.leapTimer)
        rec.leapTimer = nil
    end
    if rec.extraTimers then
        for i = #rec.extraTimers, 1, -1 do
            cancelTrackedTimer(rec.extraTimers[i])
        end
        rec.extraTimers = {}
    end
    if rec.extraFxs then
        for i = #rec.extraFxs, 1, -1 do
            destroyTrackedFx(rec.extraFxs[i])
        end
        rec.extraFxs = {}
    end
    rec.activeAction = nil
    if rec.unit and Bridge.Unit.isAlive(rec.unit) then
        if Bridge.Unit.setFlyHeight then
            pcall(Bridge.Unit.setFlyHeight, rec.unit, 0, 0)
        end
        if Bridge.Unit.setTimeScale then
            pcall(Bridge.Unit.setTimeScale, rec.unit, 1.0)
        end
    end
end

local function playSfx(path, x, y)
    if Bridge.PlaySoundAt then
        pcall(Bridge.PlaySoundAt, path, x or 0, y or 0, 70, 0.12)
    end
end

local function showFloat(text, x, y, r, g, b, size, lifespan)
    if Bridge.Effect and type(Bridge.Effect.floatText) == "function" then
        Bridge.Effect.floatText(text, x or 0, y or 0, {
            r = r or 255, g = g or 160, b = b or 80,
            size = size or 0.025, z = 48, lifespan = lifespan or 1.8, priority = true,
        })
    end
end

-- ============================================================================
-- 1. 狂噬食尸鬼 (ghoul_leaper): 高频扫尾跃袭（空中刀光 + 落地伤害 + 1.2s 眩晕）
-- ============================================================================
function EliteAI.triggerGhoulLeap(rec, targetUnit)
    if not rec or not rec.unit or not Bridge.Unit.isAlive(rec.unit) or Match.isOver() then
        return false
    end
    if not targetUnit or not Bridge.Unit.isAlive(targetUnit) then
        return false
    end
    local u = rec.unit
    local cfg = rec.cfg
    local sx, sy = Bridge.Unit.getXY(u)
    local tx, ty = Bridge.Unit.getXY(targetUnit)
    sx, sy = sx or 0, sy or 0
    tx, ty = clampToRoom(tx or sx, ty or sy, rec.room)

    local yaw = angleBetweenDeg(sx, sy, tx, ty)
    local radius = cfg.radius or 165
    local windup = cfg.windup or 0.45
    local flightDur = cfg.flightDur or 0.40
    local stunDur = cfg.stunDur or 1.2
    local leapDmg = math.max(35, math.floor((rec.atk or 60) * (cfg.dmgMult or 1.45)))

    clearRecordPending(rec)
    rec.activeAction = "ghoul_leap"
    if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, u, yaw) end
    if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, u, "attack") end
    if Bridge.Unit.setTimeScale then pcall(Bridge.Unit.setTimeScale, u, 1.35) end

    local shot = Graze.watch(u, rec.humanPids, {{x=tx,y=ty}}, radius)
    rec.windupFx = trackFx(VFX.edge, tx, ty, radius / 200.0, windup + flightDur)
    showFloat("|cffff6644跃袭|r · |cffffd668出红圈留金边|r", sx, sy, 255, 102, 68, 0.025, 1.4)
    AIPartner.registerDangerZone(tx, ty, radius, windup + flightDur)

    rec.windupTimer = scheduleAfter(windup, function()
        rec.windupTimer = nil
        if not Bridge.Unit.isAlive(u) or BuffManager.isPaused(u) then
            clearRecordPending(rec)
            return
        end
        if Bridge.Unit.enableFly then pcall(Bridge.Unit.enableFly, u) end
        local totalSteps = math.max(2, math.floor(flightDur / 0.05 + 0.5))
        local step = 0
        rec.leapTimer = scheduleEvery(0.05, function()
            if not Bridge.Unit.isAlive(u) then
                clearRecordPending(rec)
                return false
            end
            step = step + 1
            local p = math.min(1.0, step / totalSteps)
            local nx = sx + (tx - sx) * p
            local ny = sy + (ty - sy) * p
            local nz = 4 * 160 * p * (1.0 - p)
            if Bridge.Unit.setXYKeepOrder then
                Bridge.Unit.setXYKeepOrder(u, nx, ny)
            elseif Bridge.Unit.setXY then
                Bridge.Unit.setXY(u, nx, ny)
            end
            if Bridge.Unit.setFlyHeight then
                pcall(Bridge.Unit.setFlyHeight, u, nz, 0)
            end

            if step < totalSteps and (step == 2 or step == 4 or step == 6) then
                if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, u, "attack") end
                if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                    Bridge.Effect.timed(VFX.slashHoriz, nx, ny, 0.35, { scale = 0.85, yawDeg = yaw }, { core = false })
                end
            end

            if step >= totalSteps then
                rec.leapTimer = nil
                destroyTrackedFx(rec.windupFx)
                rec.windupFx = nil
                rec.activeAction = nil
                if Bridge.Unit.setFlyHeight then pcall(Bridge.Unit.setFlyHeight, u, 0, 0) end
                if Bridge.Unit.setTimeScale then pcall(Bridge.Unit.setTimeScale, u, 1.0) end
                if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                    Bridge.Effect.timed(VFX.shockRing, tx, ty, 0.50, radius / 220.0, { core = false })
                end

                Graze.resolve(shot)
                local victims = collectAliveAllies(rec.humanPids, true)
                for i = 1, #victims do
                    local v = victims[i]
                    local vx, vy = Bridge.Unit.getXY(v)
                    if dist(vx, vy, tx, ty) <= radius then
                        dealEliteDamage(u, v, leapDmg, Damage.TYPE_PHYSICAL)
                        if Bridge.Unit.isAlive(v) and not (BossAI.isUnitInSanctuary and BossAI.isUnitInSanctuary(v)) then
                            recordDebuffTarget(v)
                            BuffManager.apply(v, {
                                key = "elite_ghoul_stun",
                                duration = stunDur,
                                pausesUnit = true,
                                onAttach = function(h)
                                    h._eliteFx = trackAttach(VFX.stunTarget, v, "overhead")
                                end,
                                onDetach = function(h)
                                    destroyTrackedFx(h._eliteFx)
                                    h._eliteFx = nil
                                end,
                            })
                            showFloat("|cffff8844眩晕!|r", vx, vy, 255, 136, 68, 0.024, 1.2)
                        end
                    end
                end
                if Bridge.Unit.isAlive(targetUnit) and type(Bridge.Unit.issueAttackMove) == "function" then
                    local hx, hy = Bridge.Unit.getXY(targetUnit)
                    Bridge.Unit.issueAttackMove(u, hx or tx, hy or ty)
                end
                return false
            end
        end)
    end)
    return true
end

-- ============================================================================
-- 2. 冥网魔蛛 (spider_webber): 定期投掷蛛网，命中控制 3.0 秒
-- ============================================================================
function EliteAI.triggerSpiderWeb(rec, targetUnit)
    if not rec or not rec.unit or not Bridge.Unit.isAlive(rec.unit) or Match.isOver() then
        return false
    end
    if not targetUnit or not Bridge.Unit.isAlive(targetUnit) then
        return false
    end
    local u = rec.unit
    local cfg = rec.cfg
    local sx, sy = Bridge.Unit.getXY(u)
    local tx, ty = Bridge.Unit.getXY(targetUnit)
    sx, sy = sx or 0, sy or 0
    tx, ty = clampToRoom(tx or sx, ty or sy, rec.room)

    local yaw = angleBetweenDeg(sx, sy, tx, ty)
    local windup = cfg.windup or 0.40
    local webDur = cfg.webDur or 3.0
    local webDmg = math.max(25, math.floor((rec.atk or 60) * (cfg.dmgMult or 0.95)))
    local hitRadius = cfg.radius or 95

    clearRecordPending(rec)
    rec.activeAction = "spider_web"
    if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, u, yaw) end
    if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, u, "spell") end
    showFloat("|cff66ff99【冥网投射！】|r", sx, sy, 102, 255, 153, 0.025, 1.4)
    AIPartner.registerDangerZone(tx, ty, hitRadius + 30, windup + 0.8)

    rec.windupTimer = scheduleAfter(windup, function()
        rec.windupTimer = nil
        rec.activeAction = nil
        if not Bridge.Unit.isAlive(u) or BuffManager.isPaused(u) then
            return
        end
        local curX, curY = Bridge.Unit.getXY(u)
        Projectile.launch({
            source = u,
            owner = Bridge.Player.owner(u),
            x = curX or sx,
            y = curY or sy,
            targetX = tx,
            targetY = ty,
            speed = cfg.speed or 760,
            maxDist = cfg.maxDist or 900,
            radius = hitRadius,
            pierce = false,
            model = VFX.webMissile,
            scale = 1.35,
            z = 60,
            arc = 65,
            scope = rec.scope,
            hitFilter = function(cand)
                return Entity.hasTag and Entity.hasTag(cand, "hero")
            end,
            onHit = function(_, hitTarget)
                if not hitTarget or not Bridge.Unit.isAlive(hitTarget) then
                    return
                end
                if BossAI.isUnitInSanctuary and BossAI.isUnitInSanctuary(hitTarget) then
                    return
                end
                dealEliteDamage(u, hitTarget, webDmg, Damage.TYPE_MAGIC)
                if Bridge.Unit.isAlive(hitTarget) then
                    recordDebuffTarget(hitTarget)
                    BuffManager.apply(hitTarget, {
                        key = "elite_spider_web",
                        duration = webDur,
                        pausesUnit = true,
                        onAttach = function(h)
                            h._eliteFx = trackAttach(VFX.webTarget, hitTarget, "origin")
                        end,
                        onDetach = function(h)
                            destroyTrackedFx(h._eliteFx)
                            h._eliteFx = nil
                        end,
                    })
                    local hx, hy = Bridge.Unit.getXY(hitTarget)
                    playSfx(SFX.web, hx, hy)
                    showFloat("|cff66ff88【蛛网束缚 3s！】|r", hx, hy, 102, 255, 136, 0.026, 2.0)
                end
            end,
        })
    end)
    return true
end

-- ============================================================================
-- 3. 屠戮憎恶 (abom_cleaver): 举刀定格蓄力 1.5s（带预警框）-> 高伤重斩 + 5.0s 流血
-- ============================================================================
function EliteAI.triggerAbomCleave(rec, targetUnit)
    if not rec or not rec.unit or not Bridge.Unit.isAlive(rec.unit) or Match.isOver() then
        return false
    end
    if not targetUnit or not Bridge.Unit.isAlive(targetUnit) then
        return false
    end
    local u = rec.unit
    local cfg = rec.cfg
    local sx, sy = Bridge.Unit.getXY(u)
    local tx, ty = Bridge.Unit.getXY(targetUnit)
    sx, sy = sx or 0, sy or 0
    tx, ty = tx or sx, ty or sy

    local yaw = angleBetweenDeg(sx, sy, tx, ty)
    local rad = math.rad(yaw)
    local fwd = cfg.forwardOffset or 110
    local cx, cy = clampToRoom(sx + math.cos(rad) * fwd, sy + math.sin(rad) * fwd, rec.room)
    local radius = cfg.radius or 255
    local windup = cfg.windup or 1.5
    local cleaveDmg = math.max(60, math.floor((rec.atk or 80) * (cfg.dmgMult or 2.15)))
    local bleedDur = cfg.bleedDur or 5.0
    local bleedInterval = cfg.bleedInterval or 1.0
    local bleedHpPct = cfg.bleedHpPct or 0.035

    clearRecordPending(rec)
    rec.activeAction = "abom_cleave"
    if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, u, yaw) end
    BuffManager.apply(u, { key = "elite_abom_windup", duration = windup, pausesUnit = true })
    if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, u, "attack") end

    local shot = Graze.watch(u, rec.humanPids, {{x=cx,y=cy}}, radius)
    rec.windupFx = trackFx(VFX.edge, cx, cy, radius / 200.0, windup)
    showFloat("|cffff6644重斩|r · |cffffd668贴边取星|r", cx, cy, 255, 60, 50, 0.027, 1.5)
    AIPartner.registerDangerZone(cx, cy, radius, windup)

    rec.windupTimer = scheduleAfter(0.25, function()
        rec.windupTimer = nil
        if Bridge.Unit.isAlive(u) and rec.activeAction == "abom_cleave" and Bridge.Unit.setTimeScale then
            pcall(Bridge.Unit.setTimeScale, u, 0.08)
        end
    end)

    rec.cleaveTimer = scheduleAfter(windup, function()
        rec.cleaveTimer = nil
        destroyTrackedFx(rec.windupFx)
        rec.windupFx = nil
        rec.activeAction = nil
        if not Bridge.Unit.isAlive(u) then
            return
        end
        if Bridge.Unit.setTimeScale then pcall(Bridge.Unit.setTimeScale, u, 1.75) end
        if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, u, "attack") end
        scheduleAfter(0.45, function()
            if Bridge.Unit.isAlive(u) and Bridge.Unit.setTimeScale then
                pcall(Bridge.Unit.setTimeScale, u, 1.0)
            end
        end)

        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
            Bridge.Effect.timed(VFX.slashHeavy, cx, cy, 0.70, { scale = radius / 210, yawDeg = yaw }, { core = true })
        end
        Graze.resolve(shot)
        playSfx(SFX.slam, cx, cy)
        if Bridge.Player and Bridge.Player.shakeAll then
            Bridge.Player.shakeAll(7, 10, 0.22)
        end

        local victims = collectAliveAllies(rec.humanPids, true)
        for i = 1, #victims do
            local v = victims[i]
            local vx, vy = Bridge.Unit.getXY(v)
            if dist(vx, vy, cx, cy) <= radius then
                dealEliteDamage(u, v, cleaveDmg, Damage.TYPE_PHYSICAL)
                if Bridge.Unit.isAlive(v) and not (BossAI.isUnitInSanctuary and BossAI.isUnitInSanctuary(v)) then
                    local tickDmg = math.max(18, math.floor((Bridge.Unit.getMaxHp(v) or 600) * bleedHpPct))
                    recordDebuffTarget(v)
                    BuffManager.apply(v, {
                        key = "elite_abom_bleed",
                        duration = bleedDur + 0.1,
                        interval = bleedInterval,
                        data = { source = u, tickDmg = tickDmg },
                        onAttach = function(h)
                            h._eliteFx = trackAttach(VFX.bloodAura, v, "origin")
                        end,
                        onTick = function(h)
                            if not Bridge.Unit.isAlive(h.target) then
                                return false
                            end
                            local atkSrc = resolveLiveSource(h.data and h.data.source)
                            if not atkSrc then
                                return false
                            end
                            local hx, hy = Bridge.Unit.getXY(h.target)
                            dealEliteDamage(atkSrc, h.target, (h.data and h.data.tickDmg) or 20, Damage.TYPE_PHYSICAL)
                            if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                                Bridge.Effect.timed(VFX.bloodSplatter, hx or 0, hy or 0, 0.55, 1.0, { core = false })
                            end
                            showFloat("|cffff3344流血|r", hx, hy, 255, 55, 68, 0.021, 0.9)
                        end,
                        onDetach = function(h)
                            destroyTrackedFx(h._eliteFx)
                            h._eliteFx = nil
                        end,
                    })
                end
            end
        end
    end)
    return true
end

-- ============================================================================
-- 4. 死灵大法师 (necro_archmage): 蓄力召唤骷髅仆从 + 凋零减速法阵
-- ============================================================================
local function pulseWitherZone(sourceUnit, humanPids, zx, zy, radius, tickDmg, slowAmt, slowDur)
    if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
        Bridge.Effect.timed(VFX.arcaneOrb, zx, zy, 0.55, radius / 210.0, { core = false })
        Bridge.Effect.timed(VFX.shockRing, zx, zy, 0.50, radius / 230.0, { core = false })
    end
    local victims = collectAliveAllies(humanPids, true)
    for i = 1, #victims do
        local v = victims[i]
        local vx, vy = Bridge.Unit.getXY(v)
        if dist(vx, vy, zx, zy) <= radius and not (BossAI.isUnitInSanctuary and BossAI.isUnitInSanctuary(v)) then
            dealEliteDamage(sourceUnit, v, tickDmg, Damage.TYPE_MAGIC)
            if Bridge.Unit.isAlive(v) then
                applyTimedSlow(v, "elite_necro_slow", slowAmt, slowDur)
                showFloat("|cffaa66ff凋零减速|r", vx, vy, 175, 110, 255, 0.021, 0.9)
            end
        end
    end
end

function EliteAI.triggerNecroRitual(rec, targetUnit)
    if not rec or not rec.unit or not Bridge.Unit.isAlive(rec.unit) or Match.isOver() then
        return false
    end
    if not targetUnit or not Bridge.Unit.isAlive(targetUnit) then
        return false
    end
    local u = rec.unit
    local cfg = rec.cfg
    local sx, sy = Bridge.Unit.getXY(u)
    local tx, ty = Bridge.Unit.getXY(targetUnit)
    sx, sy = sx or 0, sy or 0
    local zx, zy = clampToRoom(tx or sx, ty or sy, rec.room)
    local yaw = angleBetweenDeg(sx, sy, zx, zy)

    local windup = cfg.windup or 1.0
    local zoneRadius = cfg.zoneRadius or 210
    local zoneTicks = cfg.zoneTicks or 4
    local zoneInterval = cfg.zoneInterval or 0.75
    local tickDmg = math.max(22, math.floor((rec.atk or 65) * (cfg.zoneDmgMult or 0.55)))
    local slowDur = cfg.slowDur or 2.5
    local slowAmt = cfg.slowAmt or 90
    local summonCount = cfg.summonCount or 2
    local summonUnitType = cfg.summonUnitType or "uske"
    local summonHpMult = cfg.summonHpMult or 0.24
    local summonLife = cfg.summonLifetime or 12.0

    clearRecordPending(rec)
    rec.activeAction = "necro_ritual"
    if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, u, yaw) end
    if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, u, "spell") end

    rec.windupFx = trackFx(VFX.telegraph, zx, zy, zoneRadius / 200.0, windup)
    showFloat("|cffaa66ff【亡魂召阵！】|r", sx, sy, 180, 110, 255, 0.026, 1.5)
    AIPartner.registerDangerZone(zx, zy, zoneRadius, windup + zoneTicks * zoneInterval)

    rec.windupTimer = scheduleAfter(windup, function()
        rec.windupTimer = nil
        destroyTrackedFx(rec.windupFx)
        rec.windupFx = nil
        rec.activeAction = nil
        if not Bridge.Unit.isAlive(u) or BuffManager.isPaused(u) then
            return
        end

        local curX, curY = Bridge.Unit.getXY(u)
        curX, curY = curX or sx, curY or sy
        local baseHp = math.max(80, math.floor((Bridge.Unit.getMaxHp(u) or 420) * summonHpMult))
        local enemyOwner = Bridge.Player and Bridge.Player.get and Bridge.Player.get(12)
        local skType = (type(summonUnitType) == "string" and Bridge.Util and Bridge.Util.s2id)
            and Bridge.Util.s2id(summonUnitType) or summonUnitType
        if enemyOwner and Bridge.Unit.create then
            for i = 1, summonCount do
                local ang = math.rad(yaw + (i == 1 and -45 or 45))
                local px, py = clampToRoom(curX + math.cos(ang) * 90, curY + math.sin(ang) * 90, rec.room)
                local sk = Bridge.Unit.create(enemyOwner, skType, px, py, yaw)
                if sk ~= nil and sk ~= 0 then
                    if Bridge.Unit.prepareCreep then Bridge.Unit.prepareCreep(sk) end
                    if Bridge.Unit.removeGuardPosition then Bridge.Unit.removeGuardPosition(sk) end
                    if Bridge.Unit.setMaxHp then Bridge.Unit.setMaxHp(sk, baseHp) end
                    if Bridge.Unit.setHp then Bridge.Unit.setHp(sk, baseHp) end
                    if Bridge.Unit.setScale then pcall(Bridge.Unit.setScale, sk, 0.95, 0.95, 0.95) end
                    if Bridge.Unit.setBaseDamage then
                        Bridge.Unit.setBaseDamage(sk, math.max(12, math.floor((rec.atk or 60) * 0.45)))
                    end
                    Entity.register(sk, { scope = rec.scope, tags = { "enemy", "summon" } })
                    _summons[#_summons + 1] = sk
                    if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                        Bridge.Effect.timed(VFX.raiseDead, px, py, 0.7, 1.0, { core = false })
                    end
                    if Bridge.Unit.issueAttackMove then
                        Bridge.Unit.issueAttackMove(sk, zx, zy)
                    end
                    scheduleAfter(summonLife, function()
                        for k = #_summons, 1, -1 do
                            if _summons[k] == sk then
                                table.remove(_summons, k)
                                break
                            end
                        end
                        if Bridge.Unit.isAlive(sk) then
                            Entity.unregister(sk)
                            if Bridge.Unit.remove then
                                pcall(Bridge.Unit.remove, sk)
                            else
                                pcall(Bridge.Unit.kill, sk)
                            end
                        end
                    end)
                end
            end
        end

        local zoneFx = trackFx(VFX.gravityRing, zx, zy, zoneRadius / 220.0)
        pulseWitherZone(u, rec.humanPids, zx, zy, zoneRadius, tickDmg, slowAmt, slowDur)
        local remaining = math.max(0, zoneTicks - 1)
        if remaining == 0 then
            destroyTrackedFx(zoneFx)
            return
        end
        scheduleEvery(zoneInterval, function()
            if Match.isOver() or remaining <= 0 then
                destroyTrackedFx(zoneFx)
                return false
            end
            remaining = remaining - 1
            pulseWitherZone(u, rec.humanPids, zx, zy, zoneRadius, tickDmg, slowAmt, slowDur)
            if remaining <= 0 then
                destroyTrackedFx(zoneFx)
                return false
            end
        end)
    end)
    return true
end

-- ============================================================================
-- 5. 炼狱魔卫 (demon_hellguard): 三连地狱爆裂追踪预警砸击（死亡取消未落地击）
-- ============================================================================
function EliteAI.triggerDemonSlam(rec, targetUnit)
    if not rec or not rec.unit or not Bridge.Unit.isAlive(rec.unit) or Match.isOver() then
        return false
    end
    if not targetUnit or not Bridge.Unit.isAlive(targetUnit) then
        return false
    end
    local u = rec.unit
    local cfg = rec.cfg
    local sx, sy = Bridge.Unit.getXY(u)
    local itx, ity = Bridge.Unit.getXY(targetUnit)
    sx, sy = sx or 0, sy or 0
    local slamCount = cfg.slamCount or 3
    local slamInterval = cfg.slamInterval or 0.45
    local windup = cfg.windup or 0.90
    local radius = cfg.slamRadius or 175
    local slamDmg = math.max(45, math.floor((rec.atk or 70) * (cfg.dmgMult or 1.15)))
    local slowDur = cfg.burnSlowDur or 2.0
    local slowAmt = cfg.burnSlowAmt or 80

    clearRecordPending(rec)
    rec.activeAction = "demon_slam"
    if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, u, angleBetweenDeg(sx, sy, itx or sx, ity or sy)) end
    if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, u, "attack") end
    showFloat("|cffff5533【三连狱爆！】|r", sx, sy, 255, 85, 50, 0.026, 1.5)

    local function spawnSlam(idx)
        if not Bridge.Unit.isAlive(u) or Match.isOver() or rec.activeAction ~= "demon_slam" then
            return
        end
        local aimTgt = targetUnit
        if not aimTgt or not Bridge.Unit.isAlive(aimTgt) then
            local fallback = collectAliveAllies(rec.humanPids, true)
            aimTgt = fallback[1]
        end
        local gx, gy = sx, sy
        if aimTgt and Bridge.Unit.isAlive(aimTgt) then
            gx, gy = Bridge.Unit.getXY(aimTgt)
        end
        gx, gy = clampToRoom(gx or sx, gy or sy, rec.room)
        if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, u, angleBetweenDeg(sx, sy, gx, gy)) end
        if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, u, "attack") end

        local fx = trackRecFx(rec, trackFx(VFX.telegraph, gx, gy, radius / 200.0, windup))
        AIPartner.registerDangerZone(gx, gy, radius, windup)
        local t = scheduleAfter(windup, function()
            destroyRecFx(rec, fx)
            if idx >= slamCount then
                rec.activeAction = nil
            end
            if not Bridge.Unit.isAlive(u) or BuffManager.isPaused(u) then
                return
            end
            if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                Bridge.Effect.timed(VFX.fireBurst, gx, gy, 0.65, radius / 190.0, { core = true })
                Bridge.Effect.timed(VFX.rainFire, gx, gy, 0.70, radius / 180.0, { core = false })
                Bridge.Effect.timed(VFX.shockRing, gx, gy, 0.55, radius / 220.0, { core = false })
            end
            playSfx(SFX.slam, gx, gy)
            local victims = collectAliveAllies(rec.humanPids, true)
            for i = 1, #victims do
                local v = victims[i]
                local vx, vy = Bridge.Unit.getXY(v)
                if dist(vx, vy, gx, gy) <= radius and not (BossAI.isUnitInSanctuary and BossAI.isUnitInSanctuary(v)) then
                    dealEliteDamage(u, v, slamDmg, Damage.TYPE_MAGIC)
                    if Bridge.Unit.isAlive(v) then
                        applyTimedSlow(v, "elite_demon_burn_slow", slowAmt, slowDur)
                        showFloat("|cffff6633灼烧!|r", vx, vy, 255, 102, 51, 0.022, 1.0)
                    end
                end
            end
        end)
        trackRecTimer(rec, t)
    end

    spawnSlam(1)
    for k = 2, slamCount do
        local delay = (k - 1) * slamInterval
        trackRecTimer(rec, scheduleAfter(delay, function()
            spawnSlam(k)
        end))
    end
    return true
end

-- ============================================================================
-- 6. 末日灾厄 (demon_doomcaller): 扇形三发末日厄弹 + 3.0s 易伤诅咒
-- ============================================================================
function EliteAI.triggerDemonVolley(rec, targetUnit)
    if not rec or not rec.unit or not Bridge.Unit.isAlive(rec.unit) or Match.isOver() then
        return false
    end
    if not targetUnit or not Bridge.Unit.isAlive(targetUnit) then
        return false
    end
    local u = rec.unit
    local cfg = rec.cfg
    local sx, sy = Bridge.Unit.getXY(u)
    local tx, ty = Bridge.Unit.getXY(targetUnit)
    sx, sy = sx or 0, sy or 0
    tx, ty = clampToRoom(tx or sx, ty or sy, rec.room)

    local yaw = angleBetweenDeg(sx, sy, tx, ty)
    local windup = cfg.windup or 0.85
    local volleyCount = cfg.volleyCount or 3
    local spreadRad = cfg.spreadRad or 0.30
    local maxDist = cfg.maxDist or 900
    local hitRadius = cfg.radius or 75
    local volleyDmg = math.max(40, math.floor((rec.atk or 70) * (cfg.dmgMult or 1.10)))
    local curseDur = cfg.curseDur or 3.0
    local curseVulnPct = cfg.curseVulnPct or 0.18

    clearRecordPending(rec)
    rec.activeAction = "demon_volley"
    if Bridge.Unit.setFacing then pcall(Bridge.Unit.setFacing, u, yaw) end
    if Bridge.Unit.setAnimation then pcall(Bridge.Unit.setAnimation, u, "spell") end
    showFloat("|cffff2266【末日厄弹！】|r", sx, sy, 255, 34, 102, 0.026, 1.4)
    AIPartner.registerDangerZone(tx, ty, hitRadius + 60, windup + 0.6)

    rec.windupTimer = scheduleAfter(windup, function()
        rec.windupTimer = nil
        rec.activeAction = nil
        if not Bridge.Unit.isAlive(u) or BuffManager.isPaused(u) then
            return
        end
        local curX, curY = Bridge.Unit.getXY(u)
        curX, curY = curX or sx, curY or sy
        local baseRad = math.atan((ty - curY), (tx - curX))
        local mid = (volleyCount + 1) * 0.5
        for k = 1, volleyCount do
            local ang = baseRad + (k - mid) * spreadRad
            local ptx = curX + math.cos(ang) * maxDist
            local pty = curY + math.sin(ang) * maxDist
            Projectile.launch({
                source = u,
                owner = Bridge.Player.owner(u),
                x = curX,
                y = curY,
                targetX = ptx,
                targetY = pty,
                speed = cfg.speed or 760,
                maxDist = maxDist,
                radius = hitRadius,
                pierce = false,
                model = VFX.doomMissile,
                scale = 1.35,
                z = 60,
                scope = rec.scope,
                hitFilter = function(cand)
                    return Entity.hasTag and Entity.hasTag(cand, "hero")
                end,
                onHit = function(_, hitTarget)
                    if not hitTarget or not Bridge.Unit.isAlive(hitTarget) then
                        return
                    end
                    if BossAI.isUnitInSanctuary and BossAI.isUnitInSanctuary(hitTarget) then
                        return
                    end
                    dealEliteDamage(u, hitTarget, volleyDmg, Damage.TYPE_MAGIC)
                    if Bridge.Unit.isAlive(hitTarget) then
                        recordDebuffTarget(hitTarget)
                        BuffManager.apply(hitTarget, {
                            key = "elite_demon_curse",
                            duration = curseDur,
                            data = { vulnPct = curseVulnPct },
                            onAttach = function(h)
                                h._eliteFx = trackAttach(VFX.doomTarget, hitTarget, "overhead")
                            end,
                            onDetach = function(h)
                                destroyTrackedFx(h._eliteFx)
                                h._eliteFx = nil
                            end,
                        })
                        local hx, hy = Bridge.Unit.getXY(hitTarget)
                        showFloat("|cffff3388【末日易伤 +18%!】|r", hx, hy, 255, 51, 136, 0.025, 1.5)
                    end
                end,
            })
        end
    end)
    return true
end

-- ============================================================================
-- 注册 / 生命周期 / 0.5s 主循环
-- ============================================================================
function EliteAI.register(unit, opts)
    if not unit or unit == 0 or not opts or not opts.archetypeId then
        return nil
    end
    local cfg = RoomsCfg.eliteArchetypes and RoomsCfg.eliteArchetypes[opts.archetypeId]
    if not cfg then
        return nil
    end
    if not _finishBound then
        _finishBound = true
        Match.onFinish(function()
            EliteAI.clear()
        end)
    end
    EliteAI.unregister(unit)

    if cfg.scale and Bridge.Unit.setScale then
        pcall(Bridge.Unit.setScale, unit, cfg.scale, cfg.scale, cfg.scale)
    end
    if type(cfg.tint) == "table" and Bridge.Unit.setVertexColor then
        pcall(Bridge.Unit.setVertexColor, unit, cfg.tint[1] or 255, cfg.tint[2] or 255, cfg.tint[3] or 255, cfg.tint[4] or 255)
    end
    if type(cfg.stripAbilities) == "table" and Bridge.Unit.removeAbility and Bridge.Util and Bridge.Util.s2id then
        for i = 1, #cfg.stripAbilities do
            pcall(Bridge.Unit.removeAbility, unit, Bridge.Util.s2id(cfg.stripAbilities[i]))
        end
    end

    local cd = cfg.cooldown or 6.0
    local initCd = cfg.initialCd or (cd * 0.5)
    local rec = {
        unit = unit,
        archetypeId = cfg.id,
        cfg = cfg,
        room = opts.room,
        scope = opts.scope,
        humanPids = opts.humanPids or { 0 },
        atk = opts.atk or (Bridge.Unit.getBaseDamage and Bridge.Unit.getBaseDamage(unit)) or 60,
        timer = math.max(0, cd - initCd),
        targetCursor = 0,
        activeAction = nil,
        windupFx = nil,
        windupTimer = nil,
        cleaveTimer = nil,
        leapTimer = nil,
        extraTimers = {},
        extraFxs = {},
    }
    _elites[#_elites + 1] = rec
    return rec
end

function EliteAI.unregister(unit)
    if not unit then
        return
    end
    for i = #_elites, 1, -1 do
        if _elites[i].unit == unit then
            clearRecordPending(_elites[i])
            table.remove(_elites, i)
            return
        end
    end
end

function EliteAI.getActive()
    return _elites
end

function EliteAI.clear()
    for i = #_elites, 1, -1 do
        clearRecordPending(_elites[i])
    end
    _elites = {}
    for i = #_timers, 1, -1 do
        local h = _timers[i]
        if h and h.cancel then
            pcall(h.cancel)
        end
    end
    _timers = {}
    for i = 1, #_debuffTargets do
        local t = _debuffTargets[i]
        if t ~= nil then
            BuffManager.remove(t, "elite_ghoul_stun")
            BuffManager.remove(t, "elite_spider_web")
            BuffManager.remove(t, "elite_abom_bleed")
            BuffManager.remove(t, "elite_necro_slow")
            BuffManager.remove(t, "elite_demon_burn_slow")
            BuffManager.remove(t, "elite_demon_curse")
        end
    end
    _debuffTargets = {}
    for i = #_summons, 1, -1 do
        local sk = _summons[i]
        if sk ~= nil then
            Entity.unregister(sk)
            if Bridge.Unit.isAlive(sk) then
                if Bridge.Unit.remove then
                    pcall(Bridge.Unit.remove, sk)
                else
                    pcall(Bridge.Unit.kill, sk)
                end
            end
        end
    end
    _summons = {}
    for i = #_effects, 1, -1 do
        local fx = _effects[i]
        if fx ~= nil and Bridge.Effect and type(Bridge.Effect.destroy) == "function" then
            pcall(Bridge.Effect.destroy, fx)
        end
    end
    _effects = {}
end

local function pickTargetInRange(rec, range)
    local allies = collectAliveAllies(rec.humanPids, true)
    if #allies == 0 then
        return nil
    end
    local ux, uy = Bridge.Unit.getXY(rec.unit)
    local inRange = {}
    local nearest = allies[1]
    local nearestDist = 1e12
    for i = 1, #allies do
        local a = allies[i]
        local ax, ay = Bridge.Unit.getXY(a)
        local d = dist(ux, uy, ax, ay)
        if d < nearestDist then
            nearestDist = d
            nearest = a
        end
        if d <= range then
            inRange[#inRange + 1] = a
        end
    end
    if #inRange > 0 then
        rec.targetCursor = (rec.targetCursor % #inRange) + 1
        return inRange[rec.targetCursor]
    end
    if nearestDist <= range * 1.45 then
        return nearest
    end
    return nil
end

function EliteAI.tick(dt)
    if Match.isOver() or #_elites == 0 then
        return
    end
    for i = #_elites, 1, -1 do
        local rec = _elites[i]
        if not rec.unit or not Bridge.Unit.isAlive(rec.unit) then
            clearRecordPending(rec)
            table.remove(_elites, i)
        end
    end
    for i = 1, #_elites do
        local rec = _elites[i]
        local u = rec.unit
        if u and Bridge.Unit.isAlive(u) and not rec.activeAction and not BuffManager.isPaused(u) then
            rec.timer = (rec.timer or 0) + dt
            local cd = rec.cfg.cooldown or 6.0
            if rec.timer >= cd then
                local tgt = pickTargetInRange(rec, rec.cfg.range or 700)
                if tgt then
                    rec.timer = 0
                    if rec.archetypeId == "ghoul_leaper" then
                        EliteAI.triggerGhoulLeap(rec, tgt)
                    elseif rec.archetypeId == "spider_webber" then
                        EliteAI.triggerSpiderWeb(rec, tgt)
                    elseif rec.archetypeId == "abom_cleaver" then
                        EliteAI.triggerAbomCleave(rec, tgt)
                    elseif rec.archetypeId == "necro_archmage" then
                        EliteAI.triggerNecroRitual(rec, tgt)
                    elseif rec.archetypeId == "demon_hellguard" then
                        EliteAI.triggerDemonSlam(rec, tgt)
                    elseif rec.archetypeId == "demon_doomcaller" then
                        EliteAI.triggerDemonVolley(rec, tgt)
                    end
                end
            end
        end
    end
end

return EliteAI
