---[L3] 《碎渊高塔》三幕首领与终焉决战
---  * 噬骨领主：直线地刺、冲锋失衡。霜骸：分摊、囚笼，孤狼可跑出冰圈。
---  * 行刑者：十字狱火、炽链、陨石。主宰：封泉、核心、镜像回响、狂暴。
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local AttrManager = require "core.attr_manager"
local BuffManager = require "core.buff_manager"
local Damage = require "core.damage_pipeline"
local Match = require "core.match_state"
local SpireSkills = require "modules.spire_skills"
local AIPartner = require "modules.spire_ai_partner"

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

local function trackFx(path, x, y, scale, yawDeg, scaleX, speed)
    if Bridge.Effect and type(Bridge.Effect.create) == "function" then
        local fx = Bridge.Effect.create(path, x, y, {
            scale = scale or 1.0, core = true, yawDeg = yawDeg, scaleX = scaleX, speed = speed,
        })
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

-- 只用同步坐标判断交战距离，不读取本地镜头或可见性。
local CAST_RANGE = 900
local function inRange(boss, unit)
    local x, y = Bridge.Unit.getXY(boss)
    return dist(x, y, Bridge.Unit.getXY(unit)) <= CAST_RANGE
end

local function collectAliveAllies(humanPids, includeAI, nearBoss)
    local out = {}
    for i = 1, #(humanPids or {}) do
        local h = Entity.getHero(humanPids[i])
        if h and Bridge.Unit.isAlive(h) and (not nearBoss or inRange(nearBoss, h)) then
            out[#out + 1] = h
        end
    end
    if includeAI then
        local ai = AIPartner.getUnit()
        if ai and Bridge.Unit.isAlive(ai) and (not nearBoss or inRange(nearBoss, ai)) then
            out[#out + 1] = ai
        end
    end
    return out
end

-- 攻击单位以跟随移动目标。保留近距离仇恨，避免每帧重发指令打断普攻前摇。
local function pursue(c, dt)
    if BuffManager.isPaused(c.boss) then
        c.focus = nil
        return
    end
    local bx, by = Bridge.Unit.getXY(c.boss)
    local target, best, current
    for _, hero in ipairs(collectAliveAllies(c.humanPids, false)) do
        local d = dist(bx, by, Bridge.Unit.getXY(hero))
        if hero == c.focus then current = d end
        if not best or d < best then target, best = hero, d end
    end
    if current and current <= CAST_RANGE and current <= best + 160 then target = c.focus end
    local debuff = BuffManager.get(c.boss, "hawke_vuln")
    local taunt = debuff and debuff.data and debuff.data.tauntBy
    if taunt and Bridge.Unit.isAlive(taunt) then target = taunt end
    c.orderCd = (c.orderCd or 0) - dt
    if target and (target ~= c.focus or c.orderCd <= 0) then
        if Bridge.Unit.issueAttackTarget then
            Bridge.Unit.issueAttackTarget(c.boss, target)
        elseif Bridge.Unit.issueAttackMove then
            Bridge.Unit.issueAttackMove(c.boss, Bridge.Unit.getXY(target))
        end
        c.orderCd = 2
    end
    c.focus = target
end

-- 按最大生命补足高成长局的威胁，提前挑战时封顶，再走护盾和双抗。
local function heavyHit(target, base, fraction)
    local hp = Bridge.Unit.getMaxHp(target)
    return math.floor(math.min(hp * 0.46, base + hp * fraction))
end

-- 重击一半受魔抗影响、一半穿透，合为一次受击，避免重复触发反震。
local function mitigateHeavy(target, amount)
    local stats = Damage.getTargetStats(target)
    return (amount + Damage.applyMagicResist(amount, stats and stats.magRes)) * 0.5
end

local function dealBossSkillDamage(boss, target, dmg, heavy)
    if not boss or not target or not Bridge.Unit.isAlive(target) or dmg <= 0 then
        return 0
    end
    local after = SpireSkills.absorbDamage(target, dmg)
    if after > 0 then
        Damage.fire({
            source = boss,
            target = target,
            amount = heavy and mitigateHeavy(target, after) or after,
            ignoreResist = heavy == true,
            type = "magic",
            isSecondary = true,
        })
    end
    return after
end

---清理全部 Boss 机制定时器、临时特效与残余冰牢
function BossAI.clear()
    if _ctx and _ctx.castSounds then
        for _,stop in ipairs(_ctx.castSounds) do stop() end
    end
    if _ctx and _ctx.fstats.boss.optional then AIPartner.clearDangerZones(_ctx.boss) end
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
            BuffManager.remove(pr.targetHero, "boss_ice_prison")
            Entity.unregister(pr.unit)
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
        shockTimer = 7,
        specialTimer = act == 1 and 8.5 or 0,
        meteorTimer = 0,
        targetCursor = 0,
        staggerVulnRemain = 0,
        prisons = {},   -- { unit, targetHero, targetPid, fx }
        chain = nil,    -- { u1, u2, anchorX, anchorY, fx1, fx2, remain }
        sanctuary = nil, -- { x, y, rad }
    }
    pursue(_ctx, 0)
    return _ctx
end

function BossAI.getActiveState()
    return _ctx
end

local shockFraction = {0.30, 0.40, 0.36}
local finalFraction = 0.44

function BossAI.previewHeavyHit(target)
    local cfg = _ctx.fstats.boss
    local raw = (cfg.isFinal or cfg.optional) and heavyHit(target, 0, finalFraction)
        or heavyHit(target, math.floor(cfg.atk * cfg.shockMult), shockFraction[_ctx.act])
    local stats = Damage.getTargetStats(target)
    return mitigateHeavy(target, raw * (1 - (stats and stats.dmgReduce or 0) / 100))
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
    return dist(ux, uy, sc.x, sc.y) <= sc.radius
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
    if dist(cx, cy, Bridge.Unit.getXY(boss)) > CAST_RANGE then return false end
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
                dealBossSkillDamage(boss, victims[i], heavyHit(victims[i], chargeDmg, 0.26), true)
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
    local totalDmg = math.floor((bcfg.atk or 470) * (bcfg.shockMult or 2.15))
    if not inRange(boss, targetUnit) then return false end
    local solo = #collectAliveAllies(c.humanPids, true, boss) < 2
    local ringFx = trackFx(solo and VFX.telegraph or VFX.frostRing, tx, ty, 260 / 200.0)
    c.share = { unit = targetUnit, fx = ringFx, solo = solo }
    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        Bridge.Player.broadcast(solo and "|cff74c0fc【霜爆】|r离开红圈，2.4 秒后冻结原地！"
            or "|cff5ce1e6【极寒分摊】|r靠近被点名的队友，2.4 秒后分摊伤害并获得增伤！", 3.0)
    end

    scheduleAfter(2.4, function()
        c.share = nil
        destroyTrackedFx(ringFx)
        if not Bridge.Unit.isAlive(boss) then return end
        local rx, ry = tx, ty
        if not solo and Bridge.Unit.isAlive(targetUnit) then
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
        local shared = not solo and #inside >= 2
        for i = 1, #inside do
            local u = inside[i]
            local hit = heavyHit(u, totalDmg, solo and 0.31 or shockFraction[2])
            dealBossSkillDamage(boss, u, shared and math.floor(hit * 0.60 / #inside) or hit, not shared)
            if solo and Bridge.Unit.isAlive(u) then
                BuffManager.apply(u, { key = "frost_snap", duration = 0.8, pausesUnit = true })
            end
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
    if not inRange(c.boss, targetHero) then return false end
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
                Entity.unregister(rec.unit)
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
            Entity.unregister(rec.unit)
            destroyTrackedFx(rec.fx)
            -- 立刻解除被冰封队友的眩晕，回血 12%，并返还全队 20% 当前冷却
            if rec.targetHero and Bridge.Unit.isAlive(rec.targetHero) then
                BuffManager.remove(rec.targetHero, "boss_ice_prison")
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
    if not inRange(c.boss, u1) then return false end
    if u2 and Bridge.Unit.isAlive(u2) and not inRange(c.boss, u2) then u2 = nil end
    local x1, y1 = Bridge.Unit.getXY(u1)
    local ax, ay = x1 or c.room.cx, y1 or c.room.cy
    if u2 == nil or not Bridge.Unit.isAlive(u2) then
        u2 = nil
        -- 单人局绑锚点在玩家身旁 120 码，跑离 >= 420 码即拉断反噬
        ax, ay = clampToRoom(ax + 100, ay + 60, c.room)
    else
        ax, ay = Bridge.Unit.getXY(u2)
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
        fx1 = trackFx(VFX.telegraph, x1, y1, 0.63),
        fx2 = trackFx(VFX.telegraph, ax, ay, 0.63),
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
    local allies = collectAliveAllies(c.humanPids, false, boss)
    if #allies == 0 then return false end
    local x, y = Bridge.Unit.getXY(allies[c.targetCursor % #allies + 1])
    local safeX, safeY = clampToRoom(x + (x > c.room.cx and -390 or 390), y, c.room)
    local safeRad = 240
    c.sanctuary = { x = safeX, y = safeY, radius = safeRad }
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
                dealBossSkillDamage(boss, u, dmg, true)
            end
        end
    end)
    return true
end

-- ============================================================================
-- 主 Tick 推进（每 0.5s 由模式驱动）
-- ============================================================================
-- 预警与命中共用同一组固定圆心。一次施法只结算一次，转场时随 Boss 清理。
local function telegraph(c, points, radius, label, fraction, base, delay)
    delay = delay or 1.8
    for i, point in ipairs(points) do
        point.fx = trackFx(VFX.telegraph, point.x, point.y, radius / 200)
        AIPartner.registerDangerZone(point.x, point.y, radius, delay)
        if (i == 1 or c.fstats.boss.isFinal) and Bridge.Effect.floatText then
            Bridge.Effect.floatText(label, point.x, point.y, {
                r = 255, g = 111, b = 72, size = 0.023, lifespan = delay, fadepoint = delay - 0.5,
            })
        end
    end
    scheduleAfter(delay, function()
        for _, p in ipairs(points) do destroyTrackedFx(p.fx) end
        if _ctx ~= c or not Bridge.Unit.isAlive(c.boss) then return end
        for i, p in ipairs(points) do
            local model = c.act == 1 and VFX.shockRing or (c.act == 2 and VFX.frostNova or VFX.fireBurst)
            Bridge.Effect.timed(model, p.x, p.y, 0.82, radius / 155, {core = i == 1})
        end
        playSfx(SFX.quake, points[1].x, points[1].y)
        for _, unit in ipairs(collectAliveAllies(c.humanPids, true)) do
            local ux, uy = Bridge.Unit.getXY(unit)
            for _, p in ipairs(points) do
                if dist(p.x, p.y, ux, uy) <= radius then
                    dealBossSkillDamage(c.boss, unit, heavyHit(unit, base or 0, fraction), true)
                    break
                end
            end
        end
    end)
end

local function signature(c, target, base, enraged)
    local x, y = Bridge.Unit.getXY(target)
    local points = {{x=x, y=y}}
    local windup = enraged and 1.45 or 1.8
    if c.act == 1 then
        local bx, by = Bridge.Unit.getXY(c.boss)
        local angle = math.atan(y-by, x-bx)
        for _, step in ipairs({-2, -1, 1, 2}) do
            points[#points+1] = {x=x+step*235*math.cos(angle), y=y+step*235*math.sin(angle)}
        end
        telegraph(c, points, 155, "裂地刺 · 向侧面躲", shockFraction[1], base, windup)
    elseif c.act == 2 then
        -- 三点夹击，孤狼可以从南北缺口离开。
        points[2], points[3] = {x=x-300,y=y}, {x=x+300,y=y}
        telegraph(c, points, 200, "冰棱 · 上下躲避", 0.32, base, windup)
    else
        local offset = enraged and math.pi / 4 or 0
        for i = 0, 3 do
            local angle = offset + i * math.pi / 2
            points[#points+1] = {x=x+290*math.cos(angle), y=y+290*math.sin(angle)}
        end
        telegraph(c, points, 185, enraged and "斜十字 · 直走" or "十字狱火 · 斜走", shockFraction[3], base, windup)
    end
end

function BossAI.isFountainSealed(index)
    return _ctx and _ctx.sealed == index or false
end

function BossAI.onHeroCast(event)
    local c = _ctx
    if not c or not c.finalPhase or c.finalPhase < 3 or event.isAI or not event.slot
        or event.slot == "d" or not event.unit or c.echoCd > 0 or BuffManager.isPaused(c.boss)
        or not Bridge.Unit.isAlive(c.boss) or not inRange(c.boss, event.unit) then return end
    c.echoCd = 4
    local x, y = Bridge.Unit.getXY(event.unit)
    local radius = event.slot == "r" and 420 or 280
    telegraph(c, {{x=event.fromX or x, y=event.fromY or y}}, radius, "镜像回响 · 离开施法点", 0.36)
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
    if #humans == 0 or BuffManager.isPaused(c.boss) then return end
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
        Bridge.Player.broadcast("【侵蚀】" .. c.room.fountains[c.sealed].label .. " 暂停恢复 6 秒，前往其他圣泉。", 4)
        c.pulse = 6
    elseif c.finalPhase == 2 then
        c.pulse = 5
    elseif c.finalPhase == 3 then
        c.pulse = 4.5
    else
        c.pulse = 3
    end
    local count = c.finalPhase == 4 and #humans or 1
    local points = {}
    for _ = 1, count do
        c.targetCursor = c.targetCursor % #humans + 1
        local x, y = Bridge.Unit.getXY(humans[c.targetCursor])
        points[#points+1] = {x=x, y=y}
    end
    telegraph(c, points, 320, "终焉冲击", c.finalPhase == 4 and finalFraction or 0.34)
end

-- 白齿圈给出判定边界。镜头里的光、蝠群与碎屑可以越过圈沿。
-- contact 对齐伤害；life 覆盖模型和音轨的完整尾段，单位为秒。
local remiAttacks = {
    { hint = "散开", radius = 220, delay = 1.4, fraction = .26, clips = {
        { name="Eclipse", title="蝠群结界", scale=.79, contact=1.40, life=4.99, impact="Undertow" },
        { name="Crescent", title="绯月旋斩", scale=1.13, contact=.55, life=1.86, impact="Cleave" },
        { name="Vortex", title="猩红绞旋", scale=1.16, contact=1.32, life=3.88, impact="Fault", burst=1.33 },
        { name="Shift", title="瞬影", scale=1.22, contact=.31, life=1.60, travel=624, impact="Shatter", burst=.77 },
        { name="Comet", title="红翼掠地", scale=.94, contact=1.40, life=3.70, impact="Wake", burst=.94 },
    }},
    { hint = "前后避让", radius = 195, delay = 1.55, fraction = .32, clips = {
        { name="Thorns", title="绯棘绽放", scale=.58, contact=.74, life=2.64, impact="Shatter", burst=.91 },
        { name="Rupture", title="暗影坠击", scale=.58, contact=.19, life=2.22, impact="Fault" },
        { name="Crater", title="崩月", scale=.50, contact=1.22, life=3.38, turn=193.43, impact="Fault", burst=1.12 },
    }},
    { hint = "离开星阵", radius = 335, delay = 1.95, fraction = .44, clips = {
        { name="Nightfall", title="冈格尼尔", scale=1.04, contact=1.95, life=6.39, travel=1135, impact="Fallout" },
        { name="Judgment", title="红月审判", scale=.83, contact=1.95, life=5.522, impact="Tribunal" },
    }},
}

local function playRemiClip(c, attack, clip, points, x, y, bx, by)
    local effects, stopSound = {}, nil
    local function spawn(path, px, py, scale, yaw, sx)
        local fx = trackFx(path, px, py, scale, yaw, sx)
        if fx then effects[#effects+1] = fx end
    end
    local function begin()
        if _ctx ~= c or not Bridge.Unit.isAlive(c.boss) then return end
        local model = [[Crimson\FX\]]..clip.name
        for _,p in ipairs(points) do
            local angle = math.atan(p.y-by, p.x-bx)
            p.yaw = math.deg(angle) + (clip.turn or 0)
            local sx
            if clip.travel then
                sx = math.max(.41, dist(bx,by,p.x,p.y)/clip.travel)
            end
            if clip.name == "Nightfall" then
                local offset = sx * clip.travel
                spawn(model.."Charge.mdx", p.x-offset*math.cos(angle), p.y-offset*math.sin(angle), 1.12, p.yaw)
                spawn(model.."Impact.mdx", p.x, p.y, clip.scale, p.yaw)
            end
            spawn(model..".mdx", p.x, p.y, clip.scale, p.yaw, sx)
        end
        -- 双阵共用一条音轨。长招余音可跨入下一拍，每次施法独立回收。
        stopSound = Bridge.startCastSound([[resource\Crimson\Audio\]]..clip.name..".wav", x, y, 86)
        if stopSound then
            c.castSounds = c.castSounds or {}
            c.castSounds[#c.castSounds+1] = stopSound
        end
    end
    local lead = attack.delay - clip.contact
    if lead > 0 then scheduleAfter(lead, begin) else begin() end
    scheduleAfter(lead + clip.life, function()
        if _ctx ~= c then return end
        for _,fx in ipairs(effects) do destroyTrackedFx(fx) end
        if stopSound then
            for i,stop in ipairs(c.castSounds) do
                if stop == stopSound then
                    table.remove(c.castSounds,i)
                    stop()
                    break
                end
            end
        end
    end)
    return function()
        for _,p in ipairs(points) do
            spawn([[wave\vfx\Remi]]..clip.impact..".mdx", p.x, p.y, clip.burst or 1, p.yaw)
        end
    end
end

-- 红翼掠地的六个爆点烘焙在同一模型里，各自预警。其余招式每个落点一个圈。
local function remiWaves(attack, clip, points, yaw)
    if clip.name ~= "Comet" then
        return {{points=points, radius=attack.radius, delay=attack.delay}}
    end
    local waves, origin = {}, points[1]
    for i=0,5 do
        local dx = (423-198*i)*clip.scale
        local p = {x=origin.x+dx*math.cos(yaw),y=origin.y+dx*math.sin(yaw)}
        waves[#waves+1] = {points={p}, radius=96, delay=attack.delay+.083*i}
    end
    return waves
end

-- 第一拍记下脚下位置。第二拍封左右两翼，沿朝向进退可穿过空隙。
-- 半血后每三拍以红月收束，命中时给玩家反攻窗口。
local function tickRemi(c, dt, humans)
    if #humans == 0 or BuffManager.isPaused(c.boss) then return end
    c.remiCd = (c.remiCd or 2) - dt
    if c.remiCd > 0 then return end
    local low = Bridge.Unit.getHp(c.boss) <= .5 * Bridge.Unit.getMaxHp(c.boss)
    if low and not c.redMoon then
        c.redMoon, c.beat = true, 2
        Bridge.Player.broadcast("|cffff7397红月升起|r · 离开星阵，爆发后反击！", 3.5)
    end
    c.beat = (c.beat or 0) % (low and 3 or 2) + 1
    c.remiCd = low and 4.5 or 5.5
    c.targetCursor = c.targetCursor % #humans + 1
    local x,y = Bridge.Unit.getXY(humans[c.targetCursor])
    local bx,by = Bridge.Unit.getXY(c.boss)
    local yaw = math.atan(y-by,x-bx)
    local spell = c.beat
    local attack = remiAttacks[spell]
    c.remiClips = c.remiClips or {}
    local index = (c.remiClips[spell] or 0) % #attack.clips + 1
    c.remiClips[spell] = index
    local clip = attack.clips[index]
    local points = {{x=x, y=y}}
    if spell == 2 then
        points = {}
        for _, side in ipairs({-1,1}) do
            local px,py = clampToRoom(x-side*306*math.sin(yaw), y+side*306*math.cos(yaw), c.room)
            points[#points+1] = {x=px, y=py}
        end
    end
    if Bridge.Unit.setAnimation then Bridge.Unit.setAnimation(c.boss, spell == 3 and "spell slam" or "spell two") end
    local waves = remiWaves(attack,clip,points,yaw)
    if Bridge.Effect.floatText then
        local hint = #waves>1 and "横向闪避" or attack.hint
        Bridge.Effect.floatText(clip.title.." · "..hint, x,y,
            {r=255,g=134,b=163,size=.023,lifespan=attack.delay,fadepoint=attack.delay-.35})
    end
    for _,wave in ipairs(waves) do
        for _,p in ipairs(wave.points) do
            -- 动画在 1800ms 收至圆心，外圈始终标记真实半径。
            p.fx = trackFx([[wave\vfx\H018_Warning.mdx]],p.x,p.y,wave.radius/300,nil,nil,1.8/wave.delay)
            AIPartner.registerDangerZone(p.x,p.y,wave.radius,wave.delay,c.boss,#waves>1 and yaw or nil)
        end
    end
    local burst = playRemiClip(c,attack,clip,points,x,y,bx,by)
    local hit = {}
    for i,wave in ipairs(waves) do
        scheduleAfter(wave.delay, function()
            if _ctx ~= c or not Bridge.Unit.isAlive(c.boss) then return end
            for _,p in ipairs(wave.points) do destroyTrackedFx(p.fx) end
            if i == #waves then AIPartner.clearDangerZones(c.boss) end
            if i == 1 then
                burst()
                if spell == 3 then c.staggerVulnRemain = 2.5 end
                if Bridge.Player.shakeAll then
                    Bridge.Player.shakeAll(spell == 3 and 13 or 6, 18, spell == 3 and .28 or .15)
                end
            end
            for _,u in ipairs(collectAliveAllies(c.humanPids,true)) do
                if _ctx ~= c or not Bridge.Unit.isAlive(c.boss) then return end
                if not hit[u] then
                    local ux,uy = Bridge.Unit.getXY(u)
                    for _,p in ipairs(wave.points) do
                        if dist(p.x,p.y,ux,uy) <= wave.radius then
                            hit[u] = true
                            dealBossSkillDamage(c.boss,u,heavyHit(u,0,attack.fraction),true)
                            break
                        end
                    end
                end
            end
        end)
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

    if c.share and not c.share.solo and c.share.fx and Bridge.Effect.move and Bridge.Unit.isAlive(c.share.unit) then
        local x, y = Bridge.Unit.getXY(c.share.unit)
        Bridge.Effect.move(c.share.fx, x, y)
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
                dealBossSkillDamage(boss, ch.u1, math.floor(Bridge.Unit.getMaxHp(ch.u1) * 0.045))
                if ch.u2 ~= nil then
                    dealBossSkillDamage(boss, ch.u2, math.floor(Bridge.Unit.getMaxHp(ch.u2) * 0.045))
                end
            end
        end
    end

    if _ctx ~= c or not Bridge.Unit.isAlive(boss) then return end
    pursue(c, dt)
    local aliveHumans = collectAliveAllies(c.humanPids, false, boss)

    if c.fstats.boss.optional then
        tickRemi(c, dt, aliveHumans)
        return
    end
    if c.fstats.boss.isFinal then
        tickFinal(c, dt, modeState, aliveHumans)
        return
    end
    if #aliveHumans == 0 or BuffManager.isPaused(boss) then return end
    c.shockTimer = c.shockTimer + dt
    c.specialTimer = c.specialTimer + dt
    c.meteorTimer = c.meteorTimer + dt

    local bcfg = c.fstats.boss
    local shockDmg = math.floor((bcfg and bcfg.atk or 220) * (bcfg and bcfg.shockMult or 2.15))

    local enraged = Bridge.Unit.getHp(boss) <= Bridge.Unit.getMaxHp(boss) * 0.50
    local shockInterval = (c.act == 1 and 8.5 or (c.act == 2 and 9.5 or 9.0)) - (enraged and 3 or 0)
    if c.shockTimer >= shockInterval and not c.sanctuary and not c.chain and #c.prisons == 0
        and (c.act ~= 3 or c.meteorTimer < 17) then
        c.shockTimer = 0
        c.targetCursor = (c.targetCursor % #aliveHumans) + 1
        local target = aliveHumans[c.targetCursor]
        if c.act == 2 then
            BossAI.triggerFrostShare(target)
        else
            signature(c, target, shockDmg, enraged)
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
        local allAllies = collectAliveAllies(c.humanPids, true, boss)
        if #allAllies >= 2 then
            c.targetCursor = (c.targetCursor % #aliveHumans) + 1
            BossAI.triggerIcePrison(aliveHumans[c.targetCursor])
        else
            signature(c, aliveHumans[1], shockDmg, enraged)
        end
    elseif c.act >= 3 then
        if c.specialTimer >= (c.chainOpened and 9.5 or 4.5) and not c.sanctuary and c.meteorTimer <= 14 then
            c.chainOpened = true
            c.specialTimer = 0
            local index = (c.chainCursor or 0) % #aliveHumans + 1
            c.chainCursor = index
            local u1 = aliveHumans[index]
            local u2 = #aliveHumans > 1 and aliveHumans[index % #aliveHumans + 1] or AIPartner.getUnit()
            BossAI.triggerAbyssChain(u1, u2)
        end
        if c.meteorTimer >= 19.0 then
            c.meteorTimer = 0
            BossAI.triggerDoomMeteor()
        end
    end
end

return BossAI
