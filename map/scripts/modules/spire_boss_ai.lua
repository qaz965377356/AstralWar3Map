---[L3] 《碎渊高塔》三幕首领与终焉决战
---  * Act 1 (5F 骸骨领主): 8.5s 多点名地刺红圈 + 13.5s 狂袭冲锋与 2.2s 失衡易伤 (+20%)
---  * Act 2 (10F 霜骸大巫妖): 9.5s 极寒分摊圈(2人减伤+激励) + 15s 寒冰囚笼(击碎解冻返全队20%CD)
---  * Act 3 (15F+ 深渊魔王): 9s 双火环 + 14s 深渊炽链(拉断反噬3.5%HP) + 19s 末日陨石与星穹庇护圈
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local AttrManager = require "core.attr_manager"
local BuffManager = require "core.buff_manager"
local Damage = require "core.damage_pipeline"
local Match = require "core.match_state"
local SpireSkills = require "modules.spire_skills"
local AIPartner = require "modules.spire_ai_partner"
local SpireWorld = require "modules.spire_world"

local BossAI = {}

local VFX = {
    telegraph  = [[common\models\VfxTelegraphCircle.mdx]],
    shockRing  = [[common\models\VfxShockwaveRing.mdx]],
    frostRing  = [[astral\models\AstralGravityRing.mdx]],
    frostNova  = [[common\models\VfxSpellFrostNova.mdx]],
    fireBurst  = [[common\models\VfxSpellFireBurst.mdx]],
    holyAura   = [[common\models\VfxSpellHolyAura.mdx]],
    beam       = [[common\models\CommonLootBeam.mdx]],
}

local SFX = {
    slam      = [[Units\Orc\HeroTaurenChieftain\WarStompBirth1.wav]],
    quake     = [[Abilities\Spells\Orc\EarthQuake\EarthquakeRock.wav]],
    cataclysm = [[Abilities\Spells\Human\FlameStrike\FlameStrikeTargetWaveNonLoop1.wav]],
    holy      = [[Abilities\Spells\Human\HolyBolt\HolyBolt.wav]],
}

local _ctx = nil
local _timers = {}
local _effects = {}

local function dist(x1, y1, x2, y2)
    local dx, dy = (x2 or 0) - (x1 or 0), (y2 or 0) - (y1 or 0)
    return math.sqrt(dx * dx + dy * dy)
end

local function clampToRoom(x, y, room)
    if not room then return x, y end
    local minX = room.cx - room.hx + 120
    local maxX = room.cx + room.hx - 120
    local minY = room.cy - room.hy + 120
    local maxY = room.cy + room.hy - 120
    return math.max(minX, math.min(maxX, x)), math.max(minY, math.min(maxY, y))
end

local function trackFx(path, x, y, scale)
    if Bridge.Effect and type(Bridge.Effect.create) == "function" then
        local fx = Bridge.Effect.create(path, x, y, { scale = scale or 1.0, core = true })
        if fx ~= nil then
            _effects[#_effects + 1] = fx
        end
        return fx
    end
    return nil
end

local function destroyTrackedFx(fx)
    if fx == nil then return end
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

local function scheduleAfter(sec, fn)
    if not (Bridge.Timer and type(Bridge.Timer.after) == "function") then
        return nil
    end
    local h
    h = Bridge.Timer.after(sec, function()
        for i = #_timers, 1, -1 do
            if _timers[i] == h then
                table.remove(_timers, i)
                break
            end
        end
        if not Match.isOver() and _ctx ~= nil then
            fn()
        end
    end)
    if h ~= nil then
        _timers[#_timers + 1] = h
    end
    return h
end

local function playSfx(path, x, y)
    if Bridge.PlaySoundAt then
        pcall(Bridge.PlaySoundAt, path, x or 0, y or 0, 70, 0.12)
    end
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

local function dealBossSkillDamage(boss, target, dmg)
    if not boss or not target or not Bridge.Unit.isAlive(target) or dmg <= 0 then
        return 0
    end
    local after = SpireSkills.absorbDamage(target, dmg)
    if after > 0 then
        Damage.fire({
            source = boss,
            target = target,
            amount = after,
            type = "magic",
            isSecondary = true,
        })
    end
    return after
end

---清理全部 Boss 机制定时器、临时特效与残余冰牢
function BossAI.clear()
    for i = #_timers, 1, -1 do
        local h = _timers[i]
        if h and h.cancel then
            pcall(h.cancel)
        end
    end
    _timers = {}
    for i = #_effects, 1, -1 do
        local fx = _effects[i]
        if fx ~= nil and Bridge.Effect and type(Bridge.Effect.destroy) == "function" then
            pcall(Bridge.Effect.destroy, fx)
        end
    end
    _effects = {}
    if _ctx and _ctx.prisons then
        for i = 1, #_ctx.prisons do
            local pr = _ctx.prisons[i]
            if pr.fx then destroyTrackedFx(pr.fx) end
            if pr.unit and Bridge.Unit.isAlive(pr.unit) and Bridge.Unit.remove then
                pcall(Bridge.Unit.remove, pr.unit)
            end
        end
    end
    _ctx = nil
end

---初始化本场 Boss 战（按 floor / act 启用专属机制）
function BossAI.start(bossUnit, floor, room, humanPids, fstats)
    BossAI.clear()
    if not bossUnit or not fstats or not fstats.boss then
        return nil
    end
    local act = fstats.act or (floor <= 5 and 1 or (floor <= 10 and 2 or 3))
    _ctx = {
        boss = bossUnit,
        floor = floor,
        act = act,
        room = room,
        humanPids = humanPids or { 0 },
        fstats = fstats,
        shockTimer = act == 2 and 5 or 0,
        specialTimer = act == 1 and 8.5 or 0,
        meteorTimer = 0,
        targetCursor = 0,
        staggerVulnRemain = 0,
        prisons = {},   -- { unit, targetHero, targetPid, fx }
        chain = nil,    -- { u1, u2, anchorX, anchorY, fx1, fx2, remain }
        sanctuary = nil, -- { x, y, rad }
    }
    return _ctx
end

function BossAI.getActiveState()
    return _ctx
end

function BossAI.getBossVulnerabilityMult()
    if _ctx and (_ctx.staggerVulnRemain or 0) > 0 then
        return 1.20
    end
    return 1.0
end

--- 判断目标单位是否处于 15F 末日陨星庇护结界内
function BossAI.isUnitInSanctuary(unit)
    if not _ctx or not _ctx.sanctuary or not unit or not Bridge.Unit.isAlive(unit) then
        return false
    end
    local ux, uy = Bridge.Unit.getXY(unit)
    local sc = _ctx.sanctuary
    return dist(ux, uy, sc.x, sc.y) <= (sc.radius or 230)
end

-- ============================================================================
-- Act 1 (5F 骸骨领主): 多点名地刺 + 狂袭冲锋(2.2s 失衡易伤)
-- ============================================================================
function BossAI.triggerCharge(targetX, targetY)
    if not _ctx or not Bridge.Unit.isAlive(_ctx.boss) then
        return false
    end
    local c = _ctx
    local boss = c.boss
    local cx, cy = clampToRoom(targetX, targetY, c.room)
    local bcfg = c.fstats.boss
    local chargeDmg = math.floor((bcfg.atk or 215) * 1.35)

    local warnFx = trackFx(VFX.telegraph, cx, cy, 230 / 200.0)
    AIPartner.registerDangerZone(cx, cy, 230, 1.5)
    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        Bridge.Player.broadcast("|cffff6644【首领技能 · 骸骨狂袭！】|r领主即将冲锋撞击红圈，闪避后可趁失衡集火！", 3.5)
    end

    scheduleAfter(1.5, function()
        destroyTrackedFx(warnFx)
        if not Bridge.Unit.isAlive(boss) then return end
        if Bridge.Unit.setXYKeepOrder then
            Bridge.Unit.setXYKeepOrder(boss, cx, cy)
        elseif Bridge.Unit.setXY then
            Bridge.Unit.setXY(boss, cx, cy)
        end
        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
            Bridge.Effect.timed(VFX.shockRing, cx, cy, 0.85, 1.45, { core = true })
        end
        playSfx(SFX.quake, cx, cy)
        if Bridge.Player and type(Bridge.Player.shakeAll) == "function" then
            Bridge.Player.shakeAll(12, 16, 0.35)
        end
        local victims = collectAliveAllies(c.humanPids, true)
        for i = 1, #victims do
            local vx, vy = Bridge.Unit.getXY(victims[i])
            if dist(vx, vy, cx, cy) <= 230 then
                dealBossSkillDamage(boss, victims[i], chargeDmg)
            end
        end
        -- 冲锋撞地后进入 2.2s 失衡破防期（承受伤害 +20%）
        c.staggerVulnRemain = 2.2
        if Bridge.Effect and type(Bridge.Effect.floatText) == "function" then
            Bridge.Effect.floatText("|cffffd24a【冲锋失衡：易伤+20%！】|r", cx, cy, { r = 255, g = 210, b = 74, size = 0.025, lifespan = 2.0 })
        end
    end)
    return true
end

-- ============================================================================
-- Act 2 (10F 霜骸大巫妖): 极寒分摊圈 + 寒冰囚笼(队友击碎解冻返CD)
-- ============================================================================
function BossAI.triggerFrostShare(targetUnit)
    if not _ctx or not Bridge.Unit.isAlive(_ctx.boss) or not targetUnit or not Bridge.Unit.isAlive(targetUnit) then
        return false
    end
    local c = _ctx
    local boss = c.boss
    local bcfg = c.fstats.boss
    local tx, ty = Bridge.Unit.getXY(targetUnit)
    tx, ty = clampToRoom(tx or c.room.cx, ty or c.room.cy, c.room)
    local totalDmg = math.floor((bcfg.atk or 470) * 2.15)
    local isSoloNoAI = (#c.humanPids <= 1 and AIPartner.getUnit() == nil)
    if isSoloNoAI then
        totalDmg = math.floor(totalDmg * 0.65)
    end

    local ringFx = trackFx(VFX.frostRing, tx, ty, 260 / 200.0)
    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        Bridge.Player.broadcast("|cff5ce1e6【首领技能 · 极寒分摊！】|r2.4 秒后引爆冰环，队友快靠拢圈内分摊伤害并获增伤激励！", 4.0)
    end

    scheduleAfter(2.4, function()
        destroyTrackedFx(ringFx)
        if not Bridge.Unit.isAlive(boss) then return end
        local rx, ry = tx, ty
        if Bridge.Unit.isAlive(targetUnit) then
            rx, ry = Bridge.Unit.getXY(targetUnit)
            rx, ry = clampToRoom(rx or tx, ry or ty, c.room)
        end
        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
            Bridge.Effect.timed(VFX.frostNova, rx, ry, 0.9, 1.5, { core = true })
        end
        playSfx(SFX.slam, rx, ry)
        local allies = collectAliveAllies(c.humanPids, true)
        local inside = {}
        for i = 1, #allies do
            local ax, ay = Bridge.Unit.getXY(allies[i])
            if dist(ax, ay, rx, ry) <= 260 then
                inside[#inside + 1] = allies[i]
            end
        end
        if #inside == 0 and Bridge.Unit.isAlive(targetUnit) then
            inside[1] = targetUnit
        end
        local shared = (#inside >= 2)
        local finalPool = shared and math.floor(totalDmg * 0.60) or totalDmg
        local perHeroDmg = math.max(1, math.floor(finalPool / math.max(1, #inside)))
        for i = 1, #inside do
            local u = inside[i]
            dealBossSkillDamage(boss, u, perHeroDmg)
            if shared and Bridge.Unit.isAlive(u) then
                local pid = Entity.getHeroPid(u)
                if pid ~= nil then
                    BuffManager.apply(u, {
                        key = "boss_frost_share_boon",
                        duration = 4.0,
                        onAttach = function()
                            AttrManager.setSource(pid, "boss_frost_share", { spellAmp = 18, spd = 35 })
                            SpireSkills.syncHeroBaseStats(u)
                        end,
                        onDetach = function()
                            AttrManager.removeSource(pid, "boss_frost_share")
                            if Bridge.Unit.isAlive(u) then SpireSkills.syncHeroBaseStats(u) end
                        end,
                    })
                end
            end
        end
        if shared and Bridge.Player and type(Bridge.Player.broadcast) == "function" then
            Bridge.Player.broadcast("|cff4ade80【极寒分摊成功！】|r伤害大幅减免，圈内友军获得 4 秒技能增伤 +18%！", 3.5)
        end
    end)
    return true
end

function BossAI.triggerIcePrison(targetHero)
    if not _ctx or not Bridge.Unit.isAlive(_ctx.boss) or not targetHero or not Bridge.Unit.isAlive(targetHero) then
        return false
    end
    local c = _ctx
    local hx, hy = Bridge.Unit.getXY(targetHero)
    hx, hy = clampToRoom((hx or c.room.cx) + 60, hy or c.room.cy, c.room)
    local prisonHp = math.max(300, math.floor((c.fstats.mobHp or 2000) * 0.75))
    local scope = "spire_f" .. tostring(c.floor)
    local prison = Bridge.Unit.create(Bridge.Player.get(12), Bridge.Util.s2id("uske"), hx, hy, 270)
    if not prison or prison == 0 then
        return false
    end
    if Bridge.Unit.setMaxHp then Bridge.Unit.setMaxHp(prison, prisonHp, true) end
    if Bridge.Unit.setBaseDamage then Bridge.Unit.setBaseDamage(prison, 1) end
    if Bridge.Unit.setMoveSpeed then pcall(Bridge.Unit.setMoveSpeed, prison, 0) end
    if Bridge.Unit.setScale then pcall(Bridge.Unit.setScale, prison, 1.4, 1.4, 1.4) end
    Entity.register(prison, { kind = "boss_prison", scope = scope, tags = { enemy = true, boss_prison = true } })

    BuffManager.apply(targetHero, { key = "boss_ice_prison", duration = 5.0, pausesUnit = true })
    local fx = trackFx(VFX.frostNova, hx, hy, 1.35)
    local pid = Entity.getHeroPid(targetHero)
    local rec = { unit = prison, targetHero = targetHero, targetPid = pid, fx = fx }
    c.prisons[#c.prisons + 1] = rec
    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        Bridge.Player.broadcast(string.format("|cff74c0fc【寒冰囚笼！】|r玩家 %d 被冻结，队友快集火击碎冰牢解救并返还全队 CD！", (pid or 0) + 1), 4.5)
    end

    -- 5 秒未击碎自动清理囚笼单位
    scheduleAfter(5.1, function()
        for i = #c.prisons, 1, -1 do
            if c.prisons[i] == rec then
                table.remove(c.prisons, i)
                destroyTrackedFx(rec.fx)
                if Bridge.Unit.isAlive(rec.unit) and Bridge.Unit.remove then
                    pcall(Bridge.Unit.remove, rec.unit)
                end
                break
            end
        end
    end)
    return true
end

function BossAI.onUnitDeath(victim)
    if not _ctx or not victim or not _ctx.prisons then
        return false
    end
    for i = #_ctx.prisons, 1, -1 do
        local rec = _ctx.prisons[i]
        if rec.unit == victim then
            table.remove(_ctx.prisons, i)
            destroyTrackedFx(rec.fx)
            -- 立刻解除被冰封队友的眩晕，回血 12%，并返还全队 20% 当前冷却
            if rec.targetHero and Bridge.Unit.isAlive(rec.targetHero) then
                if Bridge.Unit.setPaused then
                    Bridge.Unit.setPaused(rec.targetHero, false)
                end
                local mh = Bridge.Unit.getMaxHp(rec.targetHero) or 600
                Bridge.Unit.setHp(rec.targetHero, math.min(mh, (Bridge.Unit.getHp(rec.targetHero) or mh) + math.floor(mh * 0.12)))
            end
            for hi = 1, #_ctx.humanPids do
                local h = Entity.getHero(_ctx.humanPids[hi])
                if h and Bridge.Unit.isAlive(h) then
                    local st = SpireSkills.getState(h)
                    if st and st.cooldowns then
                        for _, slot in ipairs({ "q", "w", "e", "r" }) do
                            if (st.cooldowns[slot] or 0) > 0 then
                                SpireSkills.reduceCooldowns(h, math.max(0.8, st.cooldowns[slot] * 0.25))
                                break
                            end
                        end
                    end
                end
            end
            local bx, by = Bridge.Unit.getXY(victim)
            playSfx(SFX.holy, bx, by)
            if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
                Bridge.Player.broadcast("|cff4ade80【破冰成功！】|r寒冰囚笼已击碎，全队返还技能冷却！", 3.5)
            end
            return true
        end
    end
    return false
end

-- ============================================================================
-- Act 3 (15F+ 深渊魔王): 深渊炽链(拉断反噬) + 末日陨石与星穹庇护圈
-- ============================================================================
function BossAI.triggerAbyssChain(u1, u2)
    if not _ctx or not Bridge.Unit.isAlive(_ctx.boss) or not u1 or not Bridge.Unit.isAlive(u1) then
        return false
    end
    local c = _ctx
    local x1, y1 = Bridge.Unit.getXY(u1)
    local ax, ay = x1 or c.room.cx, y1 or c.room.cy
    if u2 == nil or not Bridge.Unit.isAlive(u2) then
        -- 单人局绑锚点在玩家身旁 120 码，跑离 >= 420 码即拉断反噬
        ax, ay = clampToRoom(ax + 100, ay + 60, c.room)
    end
    if c.chain then
        destroyTrackedFx(c.chain.fx1)
        destroyTrackedFx(c.chain.fx2)
    end
    c.chain = {
        u1 = u1,
        u2 = u2,
        anchorX = ax,
        anchorY = ay,
        fx1 = trackFx(VFX.fireBurst, x1 or 0, y1 or 0, 0.9),
        fx2 = trackFx(VFX.fireBurst, ax, ay, 0.9),
        remain = 5.0,
    }
    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        local msg = (u2 ~= nil)
            and "|cffff5555【首领技能 · 深渊炽链！】|r被锁链连接的两人迅速拉开 520 码扯断锁链，可反噬深渊魔王！"
            or  "|cffff5555【首领技能 · 深渊炽链！】|r迅速跑离灼烧锚点 420 码扯断锁链反噬魔王！"
        Bridge.Player.broadcast(msg, 4.5)
    end
    return true
end

function BossAI.triggerDoomMeteor()
    if not _ctx or not Bridge.Unit.isAlive(_ctx.boss) then
        return false
    end
    local c = _ctx
    local boss = c.boss
    local safeX, safeY = clampToRoom(c.room.cx + ((c.targetCursor % 2 == 0) and -240 or 240), c.room.cy - 120, c.room)
    local safeRad = 240
    c.sanctuary = { x = safeX, y = safeY, rad = safeRad }
    local fxBeam = trackFx(VFX.beam, safeX, safeY, 1.55)
    local fxAura = trackFx(VFX.holyAura, safeX, safeY, 1.45)

    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        Bridge.Player.broadcast("|cffffd24a【终极预警 · 末日陨石！】|r2.8 秒后全屏轰炸，全员快集合进金色「星穹庇护光柱」免疫并获反攻！", 4.5)
    end

    scheduleAfter(2.8, function()
        c.sanctuary = nil
        destroyTrackedFx(fxBeam)
        destroyTrackedFx(fxAura)
        if not Bridge.Unit.isAlive(boss) then return end
        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
            Bridge.Effect.timed(VFX.shockRing, c.room.cx, c.room.cy, 1.0, 2.5, { core = true })
        end
        playSfx(SFX.cataclysm, c.room.cx, c.room.cy)
        if Bridge.Player and type(Bridge.Player.shakeAll) == "function" then
            Bridge.Player.shakeAll(16, 20, 0.45)
        end

        local allies = collectAliveAllies(c.humanPids, true)
        for i = 1, #allies do
            local u = allies[i]
            local ux, uy = Bridge.Unit.getXY(u)
            if dist(ux, uy, safeX, safeY) <= safeRad then
                local pid = Entity.getHeroPid(u)
                SpireSkills.addShield(u, math.floor((Bridge.Unit.getMaxHp(u) or 600) * 0.12), 2.0)
                if pid ~= nil then
                    BuffManager.apply(u, {
                        key = "boss_sanctuary_counter",
                        duration = 5.0,
                        onAttach = function()
                            AttrManager.setSource(pid, "boss_sanctuary", { dmgPct = 25, spellAmp = 25 })
                            SpireSkills.syncHeroBaseStats(u)
                        end,
                        onDetach = function()
                            AttrManager.removeSource(pid, "boss_sanctuary")
                            if Bridge.Unit.isAlive(u) then SpireSkills.syncHeroBaseStats(u) end
                        end,
                    })
                end
            else
                local dmg = math.max(80, math.floor((Bridge.Unit.getMaxHp(u) or 600) * 0.35))
                dealBossSkillDamage(boss, u, dmg)
            end
        end
    end)
    return true
end

-- ============================================================================
-- 主 Tick 推进（每 0.5s 由模式驱动）
-- ============================================================================
-- 终焉首领独立循环。预警记录施法位置，移动离开后不会被追踪。
local function echo(c, x, y, radius, label, fraction)
    SpireWorld.triggerHazardRing(x, y, radius, 1.8, label, function()
        if _ctx ~= c or not Bridge.Unit.isAlive(c.boss) then return end
        for _, unit in ipairs(collectAliveAllies(c.humanPids, true)) do
            local ux, uy = Bridge.Unit.getXY(unit)
            if dist(x, y, ux, uy) <= radius then
                dealBossSkillDamage(c.boss, unit, math.floor(Bridge.Unit.getMaxHp(unit) * fraction))
            end
        end
    end)
end

function BossAI.isFountainSealed(index)
    return _ctx and _ctx.sealed == index or false
end

function BossAI.onHeroCast(event)
    local c = _ctx
    if not c or not c.finalPhase or c.finalPhase < 3 or event.isAI or not event.slot
        or event.slot == "d" or not event.unit or c.echoCd > 0 or BuffManager.isPaused(c.boss)
        or not Bridge.Unit.isAlive(c.boss) then return end
    c.echoCd = 4
    local x, y = Bridge.Unit.getXY(event.unit)
    local radius = event.slot == "r" and 420 or 280
    echo(c, event.fromX or x, event.fromY or y, radius, "镜像回响 · 离开施法点", 0.32)
end

local function tickFinal(c, dt, state, humans)
    local pct = Bridge.Unit.getHp(c.boss) / math.max(1, Bridge.Unit.getMaxHp(c.boss))
    local phase = pct <= 0.15 and 4 or pct <= 0.40 and 3 or pct <= 0.60 and 2 or 1
    if phase > (c.finalPhase or 0) then
        c.finalPhase, c.pulse, c.echoCd = phase, 0, 0
        c.sealed = nil
        if state then state.finalPhase = phase end
        if phase == 3 then
            Bridge.Player.broadcast("【镜像回响】魔王模仿你的施法，施法后立即移动。", 4)
        elseif phase == 4 then
            Bridge.Player.broadcast("【终焉狂暴】每 3 秒落下一轮冲击，散开并持续移动！", 4)
        end
    end
    if BuffManager.isPaused(c.boss) then return end
    c.meteorTimer = c.meteorTimer + dt
    if c.meteorTimer >= 19 and c.finalPhase < 4 then
        c.meteorTimer = 0
        BossAI.triggerDoomMeteor()
    end
    c.echoCd = math.max(0, c.echoCd-dt)
    c.pulse = c.pulse-dt
    if c.pulse > 0 or c.sanctuary then return end
    if c.finalPhase == 1 then
        c.sealed = (c.sealed or 0) % #c.room.fountains + 1
        Bridge.Player.broadcast("【侵蚀】" .. c.room.fountains[c.sealed].label .. " 暂停恢复 8 秒，前往其他圣泉。", 4)
        c.pulse = 8
    elseif c.finalPhase == 2 then
        c.pulse = 7
    elseif c.finalPhase == 3 then
        c.pulse = 6
    else
        c.pulse = 3
    end
    local count = c.finalPhase == 4 and #humans or 1
    for _ = 1, count do
        c.targetCursor = c.targetCursor % #humans + 1
        local x, y = Bridge.Unit.getXY(humans[c.targetCursor])
        echo(c, x, y, 320, "终焉冲击", c.finalPhase == 4 and 0.40 or 0.28)
    end
end

function BossAI.tick(dt, modeState)
    if not _ctx or Match.isOver() then
        return
    end
    local c = _ctx
    local boss = c.boss
    if not boss or not Bridge.Unit.isAlive(boss) then
        return
    end

    if c.staggerVulnRemain > 0 then
        c.staggerVulnRemain = math.max(0, c.staggerVulnRemain - dt)
    end

    -- 推进深渊炽链检测
    if c.chain ~= nil then
        local ch = c.chain
        ch.remain = ch.remain - dt
        local alive1 = ch.u1 and Bridge.Unit.isAlive(ch.u1)
        local alive2 = ch.u2 == nil or Bridge.Unit.isAlive(ch.u2)
        if not alive1 or not alive2 or ch.remain <= 0 then
            destroyTrackedFx(ch.fx1)
            destroyTrackedFx(ch.fx2)
            c.chain = nil
        else
            local x1, y1 = Bridge.Unit.getXY(ch.u1)
            local x2, y2 = ch.anchorX, ch.anchorY
            if ch.u2 ~= nil then
                x2, y2 = Bridge.Unit.getXY(ch.u2)
            end
            if ch.fx1 and Bridge.Effect and type(Bridge.Effect.move) == "function" then
                pcall(Bridge.Effect.move, ch.fx1, x1 or 0, y1 or 0)
            end
            if ch.fx2 and ch.u2 ~= nil and Bridge.Effect and type(Bridge.Effect.move) == "function" then
                pcall(Bridge.Effect.move, ch.fx2, x2 or 0, y2 or 0)
            end
            local breakDist = (ch.u2 ~= nil) and 520 or 420
            if dist(x1, y1, x2, y2) >= breakDist then
                destroyTrackedFx(ch.fx1)
                destroyTrackedFx(ch.fx2)
                c.chain = nil
                local backlash = math.max(150, math.floor((Bridge.Unit.getMaxHp(boss) or 5000) * 0.035))
                Damage.fire({ source = ch.u1, target = boss, amount = backlash, type = "magic", element = "fire", isSecondary = true })
                playSfx(SFX.quake, x1, y1)
                if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
                    Bridge.Player.broadcast(string.format("|cff4ade80【深渊炽链扯断！】|r反噬魔王造成 %d 伤害！", backlash), 3.8)
                end
            else
                local burn = math.max(15, math.floor((Bridge.Unit.getMaxHp(ch.u1) or 600) * 0.025))
                dealBossSkillDamage(boss, ch.u1, burn)
                if ch.u2 ~= nil then
                    dealBossSkillDamage(boss, ch.u2, burn)
                end
            end
        end
    end

    local aliveHumans = collectAliveAllies(c.humanPids, false)
    if #aliveHumans == 0 then
        return
    end

    if c.fstats.boss.isFinal then
        tickFinal(c, dt, modeState, aliveHumans)
        return
    end
    c.shockTimer = c.shockTimer + dt
    c.specialTimer = c.specialTimer + dt
    c.meteorTimer = c.meteorTimer + dt

    local bcfg = c.fstats.boss
    local shockDmg = math.floor((bcfg and bcfg.atk or 220) * (bcfg and bcfg.shockMult or 2.15))

    -- 多点名红圈（最多同时点 2 名存活玩家，不再永远只点房主）
    local shockInterval = c.act == 1 and 8.5 or (c.act == 2 and 9.5 or 9.0)
    if c.shockTimer >= shockInterval then
        c.shockTimer = 0
        if c.act == 2 then
            c.targetCursor = (c.targetCursor % #aliveHumans) + 1
            BossAI.triggerFrostShare(aliveHumans[c.targetCursor])
        else
            local count = math.min(2, #aliveHumans)
            for k = 1, count do
                c.targetCursor = (c.targetCursor % #aliveHumans) + 1
                local tgt = aliveHumans[c.targetCursor]
                local tx, ty = Bridge.Unit.getXY(tgt)
                SpireWorld.triggerBossShock(boss, tx or c.room.cx, ty or c.room.cy, shockDmg, c.humanPids)
            end
        end
    end

    -- 各幕核心差异化合作机制
    if c.act == 1 and c.specialTimer >= 13.5 then
        c.specialTimer = 0
        local bx, by = Bridge.Unit.getXY(boss)
        local farUnit = aliveHumans[1]
        local farDist = -1
        for i = 1, #aliveHumans do
            local hx, hy = Bridge.Unit.getXY(aliveHumans[i])
            local d = dist(bx, by, hx, hy)
            if d > farDist then
                farDist = d
                farUnit = aliveHumans[i]
            end
        end
        local fx, fy = Bridge.Unit.getXY(farUnit)
        BossAI.triggerCharge(fx or c.room.cx, fy or c.room.cy)
    elseif c.act == 2 and c.specialTimer >= 15.0 then
        c.specialTimer = 0
        local allAllies = collectAliveAllies(c.humanPids, true)
        if #allAllies >= 2 then
            c.targetCursor = (c.targetCursor % #aliveHumans) + 1
            BossAI.triggerIcePrison(aliveHumans[c.targetCursor])
        else
            -- 孤狼模式降级为 1.6s 霜环预警，不死锁单人
            local hx, hy = Bridge.Unit.getXY(aliveHumans[1])
            SpireWorld.triggerBossShock(boss, hx or c.room.cx, hy or c.room.cy, math.floor(shockDmg * 0.75), c.humanPids)
        end
    elseif c.act >= 3 then
        if c.specialTimer >= 14.0 then
            c.specialTimer = 0
            local u1 = aliveHumans[1]
            local u2 = aliveHumans[2]
            if u2 == nil then
                u2 = AIPartner.getUnit()
            end
            BossAI.triggerAbyssChain(u1, u2)
        end
        if c.meteorTimer >= 19.0 then
            c.meteorTimer = 0
            BossAI.triggerDoomMeteor()
        end
    end
end

return BossAI
