---[L3] 《碎渊高塔》英雄多段技能特效与音效导演
---友方技能使用专属纹样，红色危险圈只供敌方预警。
---所有定时器和附着光环均统一托管并在 clearAll()/局终时零泄漏清理。
local Bridge = require "bridge.engine_bridge"
local Match = require "core.match_state"
local Balance = require "config.spire_balance_cfg"

local Director = {}

local VFX = {
    -- 通用
    emberPath = [[common\models\EmberPath.mdx]],
    galePath = [[common\models\GalePath.mdx]],
    tidePath = [[common\models\TidePath.mdx]],
    riftSeal = [[common\models\RiftSeal.mdx]],
    aegisSeal = [[common\models\AegisSeal.mdx]],
    emberSeal = [[common\models\EmberSeal.mdx]],
    galeSeal = [[common\models\GaleSeal.mdx]],
    lotusSeal = [[common\models\LotusSeal.mdx]],
    prismSeal = [[common\models\PrismSeal.mdx]],
    tideSeal = [[common\models\TideSeal.mdx]],
    shockRing     = [[common\models\VfxShockwaveRing.mdx]],
    holyAura      = [[common\models\VfxSpellHolyAura.mdx]],
    slashCross    = [[common\models\VfxSlashCross.mdx]],
    slashHoriz    = [[common\models\VfxSlashHorizontal.mdx]],
    fireBurst     = [[common\models\VfxSpellFireBurst.mdx]],
    -- 青莲剑仙 H008
    siRain        = [[swordimmortal\models\SwordImmortalRain.mdx]],
    siGiant       = [[swordimmortal\models\SwordImmortalGiantSword.mdx]],
    siFire        = [[swordimmortal\models\SwordImmortalBoomerangFire.mdx]],
    siThunder     = [[swordimmortal\models\SwordImmortalBoomerangThunder.mdx]],
    siQi          = [[swordimmortal\models\SwordImmortalQiBolt.mdx]],
    siUlt         = [[swordimmortal\models\SwordImmortalMyriadUlt.mdx]],
    -- 斗神·破军 H001
    wlChargeAura  = [[warlord\models\WarlordChargeAura.mdx]],
    wlChargePrev  = [[warlord\models\WarlordChargePreview.mdx]],
    heavyCleave   = [[common\models\VfxSlashHeavyCleave.mdx]],
    wlCleave      = [[warlord\models\WarlordCleaveArc.mdx]],
    wlQuake       = [[warlord\models\WarlordQuakeRing.mdx]],
    wlBlood       = [[warlord\models\WarlordBloodAura.mdx]],
    wlUlt         = [[warlord\models\WarlordCataclysm.mdx]],
    -- 炽焰龙裔·赤龙骑士 H005
    dkTransform   = [[dragonknight\models\DragonTransformBurst.mdx]],
    dkLance       = [[dragonknight\models\DragonLanceThrust.mdx]],
    dkBreath      = [[dragonknight\models\DragonBreathCone.mdx]],
    dkMeteor      = [[dragonknight\models\DragonMeteorStrike.mdx]],
    dkDomain      = [[dragonknight\models\DragonDomainAura.mdx]],
    dkUlt         = [[dragonknight\models\DragonCataclysm.mdx]],
    -- 逐风游侠·希尔维娅 H007
    rgDraw        = [[ranger\models\KestrelDraw.mdx]],
    rgArrow       = [[ranger\models\KestrelPierce.mdx]],
    rgHit         = [[ranger\models\KestrelHit.mdx]],
    rgSplit       = [[ranger\models\RangerSplitArrow.mdx]],
    rgPierce      = [[ranger\models\RangerWindLance.mdx]],
    rgVolley      = [[ranger\models\KestrelRime.mdx]],
    rgTrap        = [[wave\vfx\WindCrease.mdx]],
    rgUlt         = [[ranger\models\KestrelSunfall.mdx]],
    -- 星穹圣女·露米娜 H009
    asBeamRay     = [[astral\models\AstralBeamRay.mdx]],
    asBeamImp     = [[astral\models\AstralBeamImpact.mdx]],
    asLane        = [[astral\models\LuminaLane.mdx]],
    asPrism       = [[astral\models\LuminaPrism.mdx]],
    asLink        = [[astral\models\LuminaLink.mdx]],
    asSpark       = [[astral\models\LuminaSpark.mdx]],
    asLance       = [[astral\models\AstralPrismLance.mdx]],
    asRing        = [[astral\models\AstralGravityRing.mdx]],
    asBolt        = [[astral\models\AstralBolt.mdx]],
    -- 深海蓝鲸·大肥鱼 H010
    dfBolt        = [[dafeiyu\models\WhaleBubbleBolt.mdx]],
    dfJet         = [[dafeiyu\models\WhaleHydroJet.mdx]],
    dfVortex      = [[dafeiyu\models\WhaleVortexRing.mdx]],
    dfMaelstrom   = [[dafeiyu\models\WhaleMaelstrom.mdx]],
    dfSplash      = [[dafeiyu\models\WhaleTideSplash.mdx]],
    dfSpiritUlt   = [[dafeiyu\models\WhaleSpiritUlt.mdx]],
    -- War3 原生经典配合特效（霍克 H004 与 4 英雄辅效）
    warStomp      = [[Abilities\Spells\Orc\WarStomp\WarStompCaster.mdx]],
    thunderClap   = [[Abilities\Spells\Human\Thunderclap\ThunderClapCaster.mdx]],
    monsoon       = [[Abilities\Spells\Other\Monsoon\MonsoonBoltTarget.mdx]],
    fireExplode   = [[Abilities\Spells\Other\Incinerate\FireLordDeathExplode.mdx]],
    flameRing     = [[Abilities\Spells\Human\FlameStrike\FlameStrike1.mdx]],
    fireEmbers    = [[Abilities\Spells\Human\FlameStrike\FlameStrikeEmbers.mdx]],
    frostNova     = [[Abilities\Spells\Undead\FrostNova\FrostNovaTarget.mdx]],
    starfallCast  = [[Abilities\Spells\NightElf\Starfall\StarfallCaster.mdx]],
    starfallHit   = [[Abilities\Spells\NightElf\Starfall\StarfallTarget.mdx]],
    holyBolt      = [[Abilities\Spells\Human\HolyBolt\HolyBoltSpecialArt.mdx]],
    divineShield  = [[Abilities\Spells\Human\DivineShield\DivineShieldTarget.mdx]],
    devotion      = [[Abilities\Spells\Human\DevotionAura\DevotionAura.mdl]],
    resurrect     = [[Abilities\Spells\Human\Resurrect\ResurrectCaster.mdx]],
    innerFire     = [[Abilities\Spells\Human\InnerFire\InnerFireTarget.mdl]],
    commandAura   = [[Abilities\Spells\Orc\CommandAura\CommandAura.mdl]],
    markChaos     = [[Abilities\Spells\Human\MarkOfChaos\MarkOfChaosTarget.mdl]],
}

-- 单次短动画，随模型自行消散。连招只在首个有效交点播放，避免按敌群数量增殖。
local signatures = {
    H001 = [[common\models\RiftCoda.mdx]],
    H004 = [[common\models\AegisCoda.mdx]],
    H005 = [[common\models\EmberCoda.mdx]],
    H007 = [[common\models\GaleCoda.mdx]],
    H008 = [[common\models\LotusCoda.mdx]],
    H009 = [[common\models\PrismCoda.mdx]],
    H010 = [[common\models\TideCoda.mdx]],
}

local sparks = {
    H001 = [[common\models\RiftSpark.mdx]],
    H004 = [[common\models\AegisSpark.mdx]],
    H005 = [[common\models\EmberSpark.mdx]],
    H007 = [[common\models\GaleSpark.mdx]],
    H008 = [[common\models\LotusSpark.mdx]],
    H009 = [[common\models\PrismSpark.mdx]],
    H010 = [[common\models\TideSpark.mdx]],
}

local SFX = {
    cleave      = [[Sound\Units\Combat\MetalHeavyChopFlesh1.wav]],
    slice       = [[Sound\Units\Combat\MetalHeavySliceMetal1.wav]],
    shockwave   = [[Abilities\Spells\Orc\Shockwave\Shockwave.wav]],
    slam        = [[Units\Orc\HeroTaurenChieftain\WarStompBirth1.wav]],
    quake       = [[Abilities\Spells\Orc\EarthQuake\EarthquakeRock.wav]],
    berserk     = [[Units\Orc\Grunt\BerserkerCaster.wav]],
    roar        = [[Abilities\Spells\NightElf\BattleRoar\BattleRoar.wav]],
    cataclysm   = [[Abilities\Spells\Human\FlameStrike\FlameStrikeTargetWaveNonLoop1.wav]],
    transform   = [[Abilities\Spells\Human\FlameStrike\FlameStrikeBirth1.wav]],
    dragonRoar  = [[Units\Creeps\BlackDragon\BlackDragonAttack1.wav]],
    fireLaunch  = [[Abilities\Weapons\FireBallMissile\FireBallMissileLaunch1.wav]],
    fireHit     = [[Abilities\Weapons\FireBallMissile\FireBallMissileDeath.wav]],
    arrow       = [[Abilities\Weapons\SearingArrow\SearingArrowMissileLaunch1.wav]],
    arrowHit    = [[Abilities\Weapons\SearingArrow\SearingArrowTarget1.wav]],
    holy        = [[Abilities\Spells\Human\HolyBolt\HolyBolt.wav]],
    frost       = [[Abilities\Spells\Orc\Shockwave\Shockwave.wav]],
}

local _timers = {}
local _handles = {}
local _anchors = {}
local _seq = 0

local function nextSeq()
    _seq = _seq + 1
    return _seq
end

local function parseHexRgb(hexStr)
    if type(hexStr) == "string" and #hexStr >= 6 then
        local r = tonumber(hexStr:sub(1, 2), 16)
        local g = tonumber(hexStr:sub(3, 4), 16)
        local b = tonumber(hexStr:sub(5, 6), 16)
        if r and g and b then
            return r, g, b
        end
    end
    return 255, 210, 74
end

local function getUnitXY(u, fbX, fbY)
    if u ~= nil and u ~= 0 then
        local ux, uy = Bridge.Unit.getXY(u)
        if ux ~= nil and uy ~= nil then
            return ux, uy
        end
    end
    return fbX or 0, fbY or 0
end

local function polar(cx, cy, dist, deg)
    local r = math.rad(deg)
    return cx + math.cos(r) * dist, cy + math.sin(r) * dist
end

local function angleDeg(x1, y1, x2, y2)
    if Bridge.Util and type(Bridge.Util.angleBetween) == "function" then
        return Bridge.Util.angleBetween(x1 or 0, y1 or 0, x2 or 0, y2 or 0)
    end
    return math.deg(math.atan((y2 or 0) - (y1 or 0), (x2 or 0) - (x1 or 0)))
end

---优先复用伤害引擎透传的单一真源 castYaw；仅在缺省时按统一 24 码贴身死区回退英雄面向角
local function resolveVisualYaw(caster, hx, hy, tx, ty, opts)
    if opts and type(opts.castYaw) == "number" then
        return opts.castYaw
    end
    local dx, dy = (tx or hx) - hx, (ty or hy) - hy
    local dist = math.sqrt(dx * dx + dy * dy)
    if dist < 24 and caster and Bridge.Unit and type(Bridge.Unit.getFacing) == "function" then
        return Bridge.Unit.getFacing(caster) or 0
    end
    return angleDeg(hx, hy, tx, ty)
end

local function safeDestroy(fx)
    if fx ~= nil then
        _handles[fx] = nil
        if Bridge.Effect and type(Bridge.Effect.destroy) == "function" then
            pcall(Bridge.Effect.destroy, fx)
        end
    end
end

local function timed(path, x, y, dur, scaleOrOpts, isCore)
    if not Bridge.Effect then return end
    if type(Bridge.Effect.timed) == "function" then
        Bridge.Effect.timed(path, x, y, dur or 0.8, scaleOrOpts, { core = (isCore ~= false) })
    elseif type(Bridge.Effect.burst) == "function" then
        Bridge.Effect.burst(path, x, y, { core = true })
    end
end

-- 走廊两边的光轨是实际判定宽度。地形仅影响视觉俯仰，不反向参与伤害计算。
local function pathFx(model, x, y, yaw, reach, halfWidth, shape)
    if reach < 1 then return end
    -- SilkStep 的末端飘带比标准 600 码光轨长 9.76 码。
    local length = model == [[shunguang\models\SilkStep.mdx]] and 609.7625 or 600
    local width = 100
    if model == VFX.rgPierce then length, width = 273, 127 end
    if shape then length = shape.length end
    local ex, ey = polar(x, y, reach, yaw)
    local height = Bridge.Effect and Bridge.Effect.getTerrainZ
    local z = height and height(x,y) or 0
    local dz = z - (height and height(ex,ey) or 0)
    timed(model, x, y, shape and shape.duration or .82, {
        z = z, yawDeg = yaw, pitchDeg = math.deg(math.atan(dz,reach)), pathEnd = {ex, ey, z-dz},
        scaleX = math.sqrt(reach^2+dz^2)/length, scaleY = halfWidth/width, scaleZ = shape and shape.height or 1})
end

local function onUnit(path, u, attachPt, dur, opts)
    if not u or not Bridge.Effect then return end
    if type(Bridge.Effect.onUnit) == "function" then
        local fx = Bridge.Effect.onUnit(path, u, attachPt or "origin", dur or 1.2, opts)
        if fx and opts and opts.scale and Bridge.Effect.setScale then
            Bridge.Effect.setScale(fx, opts.scale)
        end
    elseif type(Bridge.Effect.attach) == "function" then
        local fx = Bridge.Effect.attach(path, u, attachPt or "origin")
        if fx then
            _handles[fx] = nextSeq()
            if Bridge.Timer and type(Bridge.Timer.after) == "function" then
                local th
                th = Bridge.Timer.after(dur or 1.2, function()
                    if th then _timers[th] = nil end
                    safeDestroy(fx)
                end)
                if th then _timers[th] = nextSeq() end
            end
        end
    end
end

local function sfx(path, x, y, cd)
    if Bridge.PlaySoundAt then
        pcall(Bridge.PlaySoundAt, path, x, y, 70, cd or 0.06)
    end
end

local function floatText(text, x, y, colorHex)
    if Bridge.Effect and type(Bridge.Effect.floatText) == "function" then
        local r, g, b = parseHexRgb(colorHex)
        Bridge.Effect.floatText(text, x, y, { r = r, g = g, b = b, lifespan = 1.4, fadepoint = 0.7 })
    end
end

local function after(delay, fn)
    if delay <= 0 then
        fn()
    elseif Bridge.Timer and type(Bridge.Timer.after) == "function" then
        local th
        th = Bridge.Timer.after(delay, function()
            if th then _timers[th] = nil end
            if not Match.isOver() then fn() end
        end)
        if th then _timers[th] = nextSeq() end
    end
end

local burstModels = {
    cleave = VFX.slashCross,
    blood = VFX.wlQuake, ember = VFX.fireBurst, swords = VFX.siRain,
    tide = VFX.dfSplash, frenzy = VFX.shockRing,
}

-- 短促的被动触发只在作用点出一次主效果。技能叠放时文字分层，避免和红圈混淆。
local procs = {
    flame   = {VFX.fireBurst, VFX.emberSeal, "烈焰爆震", "ff9954", 1.65},
    thunder = {VFX.monsoon, VFX.galeSeal, "天雷", "69f3ff", 1.35},
    frost   = {[[common\models\VfxSpellFrostNova.mdx]], VFX.tideSeal, "寒霜新星", "81cdff", 1.65},
    blood   = {VFX.wlBlood, VFX.holyAura, "嗜血复生", "ff7788", 1.65},
    arcane  = {[[common\models\VfxSpellArcaneOrb.mdx]], VFX.prismSeal, "奥术齐射", "e295ff", 1.85},
    bolt    = {VFX.monsoon, nil, "连锁雷击", "65ecff", 1.25},
    orb     = {[[common\models\VfxSpellArcaneOrb.mdx]], nil, "追击法球", "dab0ff", 1.65},
    nova    = {[[common\models\VfxSpellFrostNova.mdx]], nil, "霜环", "81cdff", 1.50},
    thorns  = {VFX.wlQuake, nil, nil, nil, 1.10},
}

function Director.playProc(kind, x, y, tier, offset)
    local p = procs[kind]
    if not p or Match.isOver() then return end
    timed(p[1], x, y, 0.92, p[5], kind ~= "thorns")
    if p[2] then timed(p[2], x, y, 0.86, 1.18) end
    if p[3] then
        floatText(p[3] .. (tier and (" · " .. tier .. "件") or ""), x, y + (offset or 0), p[4])
    end
end

function Director.playResonance(kind, hero, posX, posY, targets, limit)
    if kind == "arrows" or kind == "prism" then
        local heroX, heroY = Bridge.Unit.getXY(hero)
        for index = 1, limit do
            local destX, destY = Bridge.Unit.getXY(targets[index])
            local yaw = angleDeg(heroX, heroY, destX, destY)
            timed(kind == "arrows" and VFX.rgSplit or VFX.asLance, destX, destY, 0.66,
                { scale = 1.05, yawDeg = yaw }, index == 1)
        end
        return
    end
    local large = kind == "frenzy"
    timed(burstModels[kind], posX, posY, 0.88, large and 1.35 or 1.12, true)
    if kind == "frenzy" then
        timed(VFX.slashCross, posX, posY, 0.52, 1.35)
        sfx(SFX.shockwave, posX, posY, 0.5)
    end
end

function Director.playStreak(hero, count, refund)
    local posX, posY = Bridge.Unit.getXY(hero)
    local title = count >= 100 and "无双" or (count >= 30 and "破阵" or "连斩")
    local color = count >= 100 and "ff805b" or (count >= 30 and "ffd166" or "67e8f9")
    floatText(string.format("%s ×%d  冷却 -%d秒", title, count, refund), posX, posY, color)
    timed(VFX.holyAura, posX, posY, 0.85, 1.18, true)
end

function Director.clearAll()
    _anchors = {}
    local timerPairs = {}
    for th, ord in pairs(_timers) do
        timerPairs[#timerPairs + 1] = { h = th, ord = ord }
    end
    _timers = {}
    table.sort(timerPairs, function(a, b) return a.ord < b.ord end)
    for i = 1, #timerPairs do
        local th = timerPairs[i].h
        if th and th.cancel then pcall(th.cancel) end
    end

    local fxPairs = {}
    for fx, ord in pairs(_handles) do
        fxPairs[#fxPairs + 1] = { h = fx, ord = ord }
    end
    _handles = {}
    table.sort(fxPairs, function(a, b) return a.ord < b.ord end)
    for i = 1, #fxPairs do
        safeDestroy(fxPairs[i].h)
    end
end

-- ============================================================================
-- 1. 青莲剑仙·清玄 (H008)
-- ============================================================================
local function playSwordImmortal(caster, slot, tx, ty, opts)
    opts = opts or {}
    if slot == "q" then
        local isGiant = opts.giantSword == true
        sfx(SFX.shockwave, tx, ty, 0.06)
        floatText(isGiant and "|cffffe15f太虚巨剑！|r" or "|cff78fadc青莲剑雨|r", tx, ty, isGiant and "ffe15f" or "78fadc")
        if isGiant then
            -- Keep the radial lotus and blade centred on the target at every cast angle.
            timed(VFX.siGiant, tx, ty, 0.88, { scale = (opts.actualRadius or 320) / 355, yawDeg = 0 }, true)
            after(0.24, function()
                sfx(SFX.slam, tx, ty, 0.05)
                sfx(SFX.quake, tx, ty, 0.05)
            end)
            return
        end
        timed(VFX.lotusSeal, tx, ty, 0.86, (opts.actualRadius or 320) / 185)
        for wi, delay in ipairs({ 0.0, 0.20, 0.40 }) do
            after(delay, function()
                local baseDeg = (wi - 1) * 55
                for k = 1, 2 do
                    local deg = baseDeg + (k - 1) * 180
                    local ox, oy = polar(tx, ty, (k == 1) and 55 or 145, deg)
                    timed(VFX.siRain, ox, oy, 0.62, { scale = (k == 1) and 1.08 or 0.96, yawDeg = deg + 90 })
                end
                if wi == 3 then timed(VFX.siQi, tx, ty, 0.56, 0.82) end
            end)
        end
    elseif slot == "w" then
        -- 1:1 复刻原版青莲剑仙 W 剑雷火：严禁传硬编码绝对 z（模型自身已抬升 z=64，传绝对 z 会埋入悬崖地面之下！）
        local isFire = (opts.element == "fire")
        local model = isFire and VFX.siFire or VFX.siThunder
        local hx, hy = getUnitXY(caster, tx, ty)
        local endX, endY = tx, ty
        timed(VFX.lotusSeal, tx, ty, 0.86, (opts.actualRadius or 300) / 185)
        local startDeg = angleDeg(hx, hy, endX, endY)
        local boomScale = 1.32

        sfx(isFire and SFX.fireLaunch or SFX.slice, hx, hy, 0.05)
        floatText(isFire and "|cffff9b55剑雷火 · 离火!|r" or "|cff87b9ff剑雷火 · 天雷!|r", hx, hy, isFire and "ff9b55" or "87b9ff")

        local function spawnWake(wx, wy, yawDeg)
            if isFire then
                timed(VFX.fireEmbers, wx, wy, 0.55, 0.90, false)
                timed(VFX.fireExplode, wx, wy, 0.40, 0.62, false)
            else
                timed(VFX.monsoon, wx, wy, 0.45, 0.68, false)
                timed(VFX.slashHoriz, wx, wy, 0.36, { scale = 0.78, yawDeg = yawDeg }, false)
            end
        end

        local fx = Bridge.Effect and type(Bridge.Effect.create) == "function"
            and Bridge.Effect.create(model, hx, hy, { scale = boomScale, yawDeg = startDeg }) or nil
        if fx and type(Bridge.Effect.move) == "function" and Bridge.Timer and type(Bridge.Timer.every) == "function" then
            _handles[fx] = nextSeq()
            local dt, wakePeriod = 0.03, 0.15
            local curX, curY = hx, hy
            local phase = "out"
            local hoverElapsed, hoverStage, totalElapsed, wakeAccum = 0, 0, 0, 0
            local th = nil
            th = Bridge.Timer.every(dt, function()
                totalElapsed = totalElapsed + dt
                -- 悬停时清空拖尾计时，避免折返第一帧集中补发。
                wakeAccum = phase == "hover" and 0 or wakeAccum + dt
                if Match.isOver() or totalElapsed > 2.60 then
                    if th then _timers[th] = nil end
                    safeDestroy(fx)
                    if th and th.cancel then th.cancel() end
                    return false
                end
                if phase == "out" then
                    local odx, ody = endX - curX, endY - curY
                    local remain = math.sqrt(odx * odx + ody * ody)
                    local step = 1100 * dt
                    local flyDeg = angleDeg(curX, curY, endX, endY)
                    if remain <= step + 12 then
                        curX, curY = endX, endY
                        phase = "hover"
                        Bridge.Effect.move(fx, curX, curY)
                        timed(VFX.shockRing, curX, curY, 0.65, 1.05, true)
                        -- 落点已有独立冲击环，无需在最后一段尾迹上叠放同款特效。
                    else
                        curX = curX + (odx / remain) * step
                        curY = curY + (ody / remain) * step
                        Bridge.Effect.move(fx, curX, curY)
                        if type(Bridge.Effect.setYaw) == "function" then
                            Bridge.Effect.setYaw(fx, flyDeg, boomScale)
                        end
                        if wakeAccum >= wakePeriod - 1e-4 then
                            wakeAccum = wakeAccum - wakePeriod
                            spawnWake(curX, curY, flyDeg)
                        end
                    end
                elseif phase == "hover" then
                    hoverElapsed = hoverElapsed + dt
                    if hoverStage == 0 and hoverElapsed >= 0.12 then
                        hoverStage = 1
                        timed(isFire and VFX.fireBurst or VFX.thunderClap, curX, curY, 0.72, 1.15, true)
                        timed(VFX.shockRing, curX, curY, 0.55, 0.95, true)
                        sfx(SFX.fireHit, curX, curY, 0.05)
                    elseif hoverStage == 1 and hoverElapsed >= 0.38 then
                        hoverStage = 2
                        timed(isFire and VFX.flameRing or VFX.monsoon, curX, curY, 0.65, 0.95, true)
                    end
                    if hoverElapsed >= 0.45 then
                        phase = "return"
                    end
                else
                    local rx, ry = hx, hy
                    if caster and Bridge.Unit.isAlive(caster) then
                        rx, ry = getUnitXY(caster, hx, hy)
                    end
                    local bdx, bdy = rx - curX, ry - curY
                    local remain = math.sqrt(bdx * bdx + bdy * bdy)
                    local step = 1280 * dt
                    local backDeg = angleDeg(curX, curY, rx, ry)
                    if remain <= step + 40 then
                        if th then _timers[th] = nil end
                        safeDestroy(fx)
                        if th and th.cancel then th.cancel() end
                        return false
                    else
                        curX = curX + (bdx / remain) * step
                        curY = curY + (bdy / remain) * step
                        Bridge.Effect.move(fx, curX, curY)
                        if type(Bridge.Effect.setYaw) == "function" then
                            Bridge.Effect.setYaw(fx, backDeg, boomScale)
                        end
                        if wakeAccum >= wakePeriod - 1e-4 then
                            wakeAccum = wakeAccum - wakePeriod
                            spawnWake(curX, curY, backDeg)
                        end
                    end
                end
            end)
            if th then _timers[th] = nextSeq() end
        else
            timed(model, endX, endY, 0.95, { scale = boomScale, yawDeg = startDeg }, true)
            timed(isFire and VFX.fireBurst or VFX.monsoon, endX, endY, 0.70, 1.05, true)
        end
    elseif slot == "e" then
        timed(VFX.siQi, tx, ty, 0.95, 1.25)
        onUnit(VFX.lotusSeal, caster, "origin", 0.86)
        floatText("|cff78fadc青莲剑心|r", tx, ty, "78fadc")
    elseif slot == "r" then
        local waveScale = (opts.actualRadius or 430) / 355
        sfx(SFX.holy, tx, ty, 0.05)
        sfx(SFX.cataclysm, tx, ty, 0.05)
        floatText("|cffffd24a万剑归宗！|r", tx, ty, "ffd24a")
        timed(VFX.siUlt, tx, ty, 1.26, { scale = 1.04, yawDeg = 0 }, true)

        local waveDelays = { 0.14, 0.36, 0.58, 0.80 }
        for wi = 1, 4 do
            after(waveDelays[wi], function()
                sfx(SFX.slice, tx, ty, 0.04)
                local baseYaw = (wi - 1) * 38
                local ringR = (wi % 2 == 1) and 135 or 205
                for k = 1, 3 do
                    local ang = baseYaw + k * 120 + (wi * 18)
                    local ox, oy = polar(tx, ty, ringR, ang)
                    timed(VFX.siRain, ox, oy, 0.42, { scale = 0.81, yawDeg = ang }, false)
                end
            end)
        end

        after(1.02, function()
            sfx(SFX.slice, tx, ty, 0.05)
            timed(VFX.siGiant, tx, ty, 0.96, { scale = waveScale, yawDeg = 0 }, true)
        end)
        after(1.26, function()
            sfx(SFX.slam, tx, ty, 0.05)
            if Bridge.Player and type(Bridge.Player.shakeAll) == "function" then
                pcall(Bridge.Player.shakeAll, 10, 14, 0.30)
            end
        end)
    end
end

-- ============================================================================
-- 2. 斗神·破军 (H001)
-- ============================================================================
local function playWarlord(caster, slot, tx, ty, opts)
    local hx, hy = getUnitXY(caster, tx, ty)
    local deg = resolveVisualYaw(caster, hx, hy, tx, ty, opts)

    if slot == "q" then
        local waveScale = (opts.actualRadius or 340) / 218
        timed(VFX.wlChargeAura, hx, hy, 0.33, .92)
        after(0.16, function()
            sfx(SFX.cleave, tx, ty, 0.05)
            sfx(SFX.slice, tx, ty, 0.05)
            timed(VFX.wlCleave, tx, ty, 0.65, { scale = waveScale, yawDeg = deg })
            floatText("|cffff6633断岳蓄力斩！|r", tx, ty, "ff6633")
        end)
    elseif slot == "w" then
        sfx(SFX.slam, tx, ty, 0.05)
        sfx(SFX.quake, tx, ty, 0.05)
        local dx, dy = tx - (opts.fromX or tx), ty - (opts.fromY or ty)
        if dx*dx + dy*dy > 64*64 then
            timed(VFX.wlChargePrev, opts.fromX, opts.fromY, 0.35, {
                yawDeg = angleDeg(opts.fromX, opts.fromY, tx, ty), scale = 0.92 })
        end
        timed(VFX.wlQuake, tx, ty, 0.95, 1.35)
        timed(VFX.riftSeal, tx, ty, 0.86, (opts.actualRadius or 300) / 185)
        floatText("|cffff9933破阵碎甲！|r", tx, ty, "ff9933")
    elseif slot == "e" then
        sfx(SFX.berserk, hx, hy, 0.06)
        sfx(SFX.roar, hx, hy, 0.06)
        if opts.actualRadius then timed(VFX.riftSeal, hx, hy, 0.86, opts.actualRadius / 185) end
        onUnit(VFX.wlBlood, caster, "origin", 5.5)
        onUnit(VFX.innerFire, caster, "overhead", 5.5)
        timed(VFX.shockRing, hx, hy, 0.70, 1.1)
        floatText("|cffff3333燃血战体！|r", hx, hy, "ff3333")
    elseif slot == "r" then
        -- 原版三段近战天崩斩（0s / 0.26s / 0.56s）
        floatText("|cffff4422斗神 · 天崩三连斩！|r", tx, ty, "ff4422")
        for seg = 1, 3 do
            after((seg - 1) * 0.27, function()
                local ox, oy = polar(tx, ty, (seg - 3) * 65, deg)
                if seg < 3 then
                    sfx(seg == 1 and SFX.cleave or SFX.slice, ox, oy, 0.05)
                    timed(VFX.heavyCleave, ox, oy, 0.46, { scale = 1.18 + seg * 0.10, yawDeg = deg + (seg == 1 and -30 or 210) })
                else
                    sfx(SFX.cataclysm, ox, oy, 0.05)
                    sfx(SFX.slam, ox, oy, 0.05)
                    timed(VFX.wlUlt, ox, oy, 0.80, { scale = 1.10, yawDeg = deg })
                    timed(VFX.wlQuake, tx, ty, 0.70, (opts.actualRadius or 380) / 280)
                end
            end)
        end
    end
end

-- ============================================================================
-- 3. 炽焰龙裔·赤龙骑士 (H005)
-- ============================================================================
local function playDragonKnight(caster, slot, tx, ty, opts)
    opts = opts or {}
    local hx, hy = getUnitXY(caster, tx, ty)
    local deg = angleDeg(hx, hy, tx, ty)
    local isDragon = opts.dragonForm == true

    if slot == "d" then
        sfx(isDragon and SFX.dragonRoar or SFX.transform, hx, hy, 0.05)
        timed(VFX.dkTransform, hx, hy, 1.05, 1.45)
        timed(VFX.emberSeal, hx, hy, 0.86, 1.30)
        if isDragon then onUnit(VFX.dkDomain, caster, "origin", 6.0) end
        floatText(isDragon and "|cffff5522真龙降临！|r" or "|cffffcc66重归人躯|r", hx, hy, "ff5522")
    elseif slot == "q" then
        if isDragon then
            sfx(SFX.dragonRoar, hx, hy, 0.05)
            deg = opts.castYaw or deg
            local reach = opts.actualReach or 750
            pathFx(VFX.emberPath, hx, hy, deg, reach, opts.actualHalfW or 335)
            timed(VFX.dkBreath, hx, hy, 0.90, {
                scaleX = reach / 395, scaleY = (opts.actualHalfW or 335) / 175, scaleZ = 1, yawDeg = deg })
            for k = 1, 3 do
                after((k - 1) * 0.12, function()
                    local ox, oy = polar(hx, hy, reach * k / 3, deg)
                    timed(VFX.fireExplode, ox, oy, 0.60, 1.05)
                end)
            end
        else
            sfx(SFX.slice, tx, ty, 0.05)
            timed(VFX.emberSeal, tx, ty, 0.86, (opts.actualRadius or 330) / 185)
            timed(VFX.dkLance, hx, hy, 0.65, { scale = 1.20, yawDeg = deg })
            timed(VFX.fireExplode, tx, ty, 0.55, 0.90)
        end
    elseif slot == "w" then
        timed(VFX.emberSeal, tx, ty, 0.86, (opts.actualRadius or 310) / 185)
        if isDragon then
            sfx(SFX.fireLaunch, tx, ty, 0.05)
            for k = 1, 3 do
                after((k - 1) * 0.16, function()
                    local ox, oy = polar(tx, ty, (k == 1) and 0 or 120, k * 140)
                    timed(VFX.dkMeteor, ox, oy, 0.85, 1.15)
                    timed(VFX.fireExplode, ox, oy, 0.65, 1.05)
                    sfx(SFX.fireHit, ox, oy, 0.05)
                end)
            end
        else
            sfx(SFX.fireLaunch, hx, hy, 0.05)
            timed(VFX.dkLance, tx, ty, 0.72, { scale = 1.25, yawDeg = deg })
            timed(VFX.warStomp, tx, ty, 0.70, 1.05)
        end
    elseif slot == "e" then
        sfx(SFX.transform, hx, hy, 0.06)
        timed(VFX.dkDomain, hx, hy, 1.20, 1.35)
        timed(VFX.emberSeal, hx, hy, 0.86, (opts.actualRadius or 380) / 185)
        onUnit(VFX.innerFire, caster, "overhead", 5.5)
    elseif slot == "r" then
        sfx(SFX.cataclysm, tx, ty, 0.05)
        sfx(SFX.dragonRoar, tx, ty, 0.05)
        floatText("|cffff4411炽焰天灾！|r", tx, ty, "ff4411")
        timed(VFX.emberSeal, tx, ty, 0.86, (opts.actualRadius or 440) / 185)
        timed(VFX.dkUlt, tx, ty, 1.45, 1.35)
        for k = 1, 6 do
            after((k - 1) * 0.15, function()
                local ox, oy = polar(tx, ty, 65 + (k % 3) * 85, k * 60)
                timed(VFX.dkMeteor, ox, oy, 0.82, 1.20)
                -- 陨石模型已有七组喷焰和碎屑，留出落点间的暗部。
                if k % 2 == 0 then sfx(SFX.fireHit, ox, oy, 0.05) end
            end)
        end
    end
end

-- ============================================================================
-- 4. 逐风游侠·希尔维娅 (H007)
-- ============================================================================
function Director.playRangerPierce(evt)
    pathFx(VFX.rgArrow, evt.x, evt.y, evt.yaw, evt.reach, evt.halfWidth, {length=600, duration=.41})
    timed(VFX.rgHit, evt.tx, evt.ty, .36, 1)
    -- 仅压缩密集怪群中的副目标火花，不影响命中和结算。
    for i = 1, math.min(5, #evt.hits) do
        local hit = evt.hits[i]
        timed(VFX.rgHit, hit.x, hit.y, .36, .8, false)
    end
end

local function playRanger(caster, slot, tx, ty, opts)
    local hx, hy = getUnitXY(caster, tx, ty)
    local deg = angleDeg(hx, hy, tx, ty)

    if slot == "q" then
        sfx(SFX.arrow, hx, hy, 0.05)
        local distance = opts.actualReach or 920
        deg = opts.castYaw or deg
        pathFx(VFX.rgPierce, hx, hy, deg, distance, opts.actualHalfW or 92)
        pathFx(VFX.rgArrow, hx, hy, deg, distance, opts.actualHalfW or 92, {length=600, duration=.41})
        after(0.12, function()
            sfx(SFX.arrowHit, tx, ty, 0.05)
            if not opts.combo then timed(VFX.galeSeal, tx, ty, 0.72, (opts.actualRadius or 260) / 185) end
        end)
    elseif slot == "w" then
        timed(VFX.galeSeal, tx, ty, 0.86, (opts.actualRadius or 340) / 185)
        floatText("|cff74c0fc霜风箭雨|r", tx, ty, "74c0fc")
        for wi = 1, 3 do
            after((wi - 1) * 0.22, function()
                sfx(SFX.arrow, tx, ty, 0.05)
                timed(VFX.rgVolley, tx, ty, .63, {scale = (opts.actualRadius or 340)/300, yawDeg = wi * 41})
            end)
        end
    elseif slot == "e" then
        sfx(SFX.shockwave, hx, hy, 0.06)
        timed(VFX.rgDraw, hx, hy, .66, 1)
        timed(VFX.rgTrap, tx, ty, 0.54, 1.38)
        timed(VFX.galeSeal, tx, ty, 0.86, (opts.actualRadius or 320) / 185)
        for _, link in ipairs(opts.links or {}) do
            local x, y, ex, ey = table.unpack(link)
            local yaw = angleDeg(x, y, ex, ey)
            pathFx(VFX.galePath, x, y, yaw, math.sqrt((ex-x)^2+(ey-y)^2), 16)
            timed(VFX.rgSplit, ex, ey, 0.55, {scale = 0.90, yawDeg = yaw})
        end
        floatText("|cff66ffbb逐风步！|r", hx, hy, "66ffbb")
    elseif slot == "r" then
        sfx(SFX.cataclysm, tx, ty, 0.05)
        timed(VFX.starfallCast, hx, hy, 0.90, 1.15)
        timed(VFX.galeSeal, tx, ty, 0.86, (opts.actualRadius or 420) / 185)
        floatText("|cff99ddff星陨万箭！|r", tx, ty, "99ddff")
        for wi = 1, 5 do
            after((wi - 1) * 0.20, function()
                sfx(SFX.arrowHit, tx, ty, 0.05)
                timed(VFX.rgUlt, tx, ty, .63, {scale = (opts.actualRadius or 420)/300, yawDeg = wi * 53})
            end)
        end
    end
end

-- ============================================================================
-- 5. 铁幕统帅·霍克 (H004 · 守护抗伤辅助 / AI 默认搭档)
-- ============================================================================
local function playHawke(caster, slot, tx, ty, opts)
    local hx, hy = getUnitXY(caster, tx, ty)
    if slot == "q" then
        sfx(SFX.slam, tx, ty, 0.05)
        timed(VFX.aegisSeal, tx, ty, 0.86, (opts.actualRadius or 290) / 185)
        onUnit(VFX.divineShield, caster, "origin", 1.8)
    elseif slot == "w" then
        sfx(SFX.holy, hx, hy, 0.05)
        timed(VFX.holyAura, hx, hy, 1.15, 1.35)
        timed(VFX.aegisSeal, hx, hy, 0.86, (opts.actualRadius or 340) / 185)
        onUnit(VFX.divineShield, caster, "origin", 4.5)
        onUnit(VFX.devotion, caster, "origin", 4.5)
    elseif slot == "e" then
        sfx(SFX.roar, tx, ty, 0.05)
        timed(VFX.warStomp, tx, ty, 0.95, 1.40)
        timed(VFX.aegisSeal, tx, ty, 0.86, (opts.actualRadius or 420) / 185)
    elseif slot == "r" then
        sfx(SFX.roar, hx, hy, 0.05)
        sfx(SFX.holy, hx, hy, 0.05)
        timed(VFX.resurrect, hx, hy, 1.20, 1.45)
        timed(VFX.holyAura, hx, hy, 1.45, 1.85)
        onUnit(VFX.commandAura, caster, "origin", 6.0)
        for p = 1, 3 do
            after((p - 1) * 0.75, function()
                timed(VFX.aegisSeal, hx, hy, 0.86, (opts.actualRadius or 560) / 185)
            end)
        end
    end
end

-- ============================================================================
-- 6. 星穹圣女·露米娜 (H009 · 二次元升空光波炮台)
-- ============================================================================
local function playAstralMaiden(caster, slot, tx, ty, opts)
    opts = opts or {}
    local hx, hy = getUnitXY(caster, tx, ty)
    local function terZ(x, y)
        if Bridge.Effect and type(Bridge.Effect.getTerrainZ) == "function" then
            return Bridge.Effect.getTerrainZ(x, y) or 0
        end
        return 0
    end
    local dx, dy = (tx or hx) - hx, (ty or hy) - hy
    local dist = math.sqrt(dx * dx + dy * dy)
    local yaw
    if dist < 8 and caster and Bridge.Unit and type(Bridge.Unit.getFacing) == "function" then
        yaw = Bridge.Unit.getFacing(caster) or 0
    else
        yaw = angleDeg(hx, hy, tx, ty)
    end
    if slot == "q" then
        sfx(SFX.arrow, hx, hy, 0.05)
        yaw = opts.castYaw or yaw
        local reach = opts.actualReach or 680
        -- 首击瞬发，地面两缘覆盖完整判定。攻击动作 220ms 的星盘位于身前约 40 码。
        pathFx(VFX.asLane, hx, hy, yaw, reach, opts.actualHalfW or 135, {length = 600, duration = .54})
        local function ray(model, x, y, z, ex, ey, ez, length, duration)
            local dx, dy, dz = ex-x, ey-y, z-ez
            local d = math.sqrt(dx*dx + dy*dy)
            if d < 1 then return end
            timed(model, x, y, duration, {
                scaleX = math.sqrt(d*d+dz*dz)/length, scaleY = 1, scaleZ = 1,
                yawDeg = angleDeg(x,y,ex,ey), pitchDeg = math.deg(math.atan(dz,d)),
                z = z, pathEnd = {ex, ey, ez},
            }, true)
        end
        local sx, sy = polar(hx, hy, math.min(40,reach*.5), yaw)
        local tipX, tipY = polar(hx, hy, reach, yaw)
        ray(VFX.asPrism, sx, sy, terZ(hx,hy)+92, tipX, tipY, terZ(tipX,tipY)+58, 640, .63)
        -- 仅在真实折射节点绽放一次；同位目标仍有接触闪光，不创建零长度光束。
        for i, link in ipairs(opts.links or {}) do
            local x,y,ex,ey = table.unpack(link)
            local z, ez = terZ(x,y)+58, terZ(ex,ey)+58
            if i == 1 then timed(VFX.asSpark, x, y, .41, {z=z}, true) end
            ray(VFX.asLink, x, y, z, ex, ey, ez, 400, .44)
            timed(VFX.asSpark, ex, ey, .41, {z=ez}, true)
        end
    elseif slot == "w" then
        sfx(SFX.holy, tx, ty, 0.05)
        -- AstralGravityRing 外径 196，scale=1.58 对应视觉半径 ~310 码，贴合 W 320 码牵引范围
        timed(VFX.asRing, tx, ty, 0.95, (opts.actualRadius or 320) / 196)
        after(0.42, function()
            sfx(SFX.shockwave, tx, ty, 0.05)
            timed(VFX.prismSeal, tx, ty, 0.86, (opts.actualRadius or 320) / 185)
        end)
    elseif slot == "e" then
        sfx(SFX.holy, tx, ty, 0.05)
        local fx0, fy0 = opts.fromX, opts.fromY
        if fx0 ~= nil and fy0 ~= nil then
            local bdx, bdy = (tx or fx0) - fx0, (ty or fy0) - fy0
            local bdist = math.sqrt(bdx * bdx + bdy * bdy)
            if bdist > 35 then
                local byaw = angleDeg(fx0, fy0, tx, ty)
                -- 起点残留光翼星环 + 沿位移方向拉伸的光轨残影
                timed(VFX.asRing, fx0, fy0, 0.55, 0.75, false)
                timed(VFX.asLance, fx0, fy0, 0.48, {
                    scaleX = math.max(0.25, math.min(1.15, bdist / 555)),
                    scaleY = 0.68,
                    scaleZ = 0.68,
                    yawDeg = byaw,
                    z = terZ(fx0, fy0) + 68,
                }, false)
            end
        end
        if opts.actualRadius then timed(VFX.prismSeal, tx, ty, 0.86, opts.actualRadius/185) end
        timed(VFX.asRing, tx, ty, 0.72, 1.05)
        onUnit(VFX.divineShield, caster, "origin", 3.2)
        floatText("|cff7ceeff光翼瞬步！|r", tx, ty, "7ceeff")
    elseif slot == "r" then
        -- 星冠阵自带升空起势，三枚持续特效由 SpireSkills 驱动。
        sfx(SFX.holy, hx, hy, 0.05)
        sfx(SFX.cataclysm, hx, hy, 0.05)
        floatText("|cffffd24a天穹极光·星冠扫射！|r", hx, hy, "ffd24a")
    end
end

-- ============================================================================
-- 7. 深海蓝鲸·大肥鱼 (H010 · 水系思维链蓝鲸法核)
-- ============================================================================
local function playDafeiyu(caster, slot, tx, ty, opts)
    opts = opts or {}
    local hx, hy = getUnitXY(caster, tx, ty)
    local function terZ(x, y)
        if Bridge.Effect and type(Bridge.Effect.getTerrainZ) == "function" then
            return Bridge.Effect.getTerrainZ(x, y) or 0
        end
        return 0
    end
    local yaw = resolveVisualYaw(caster, hx, hy, tx, ty, opts)
    if slot == "q" then
        local qReach = opts.actualReach or 720
        local qHalfW = opts.actualHalfW or 145
        pathFx(VFX.tidePath, hx, hy, yaw, qReach, qHalfW)
        local lenScale = qReach / 620.0
        local widthScale = math.max(1.40, qHalfW / 64.0)
        sfx(SFX.frost, hx, hy, 0.05)
        local sz = terZ(hx, hy) + 52
        timed(VFX.dfJet, hx, hy, 0.82, { scaleX = lenScale, scaleY = widthScale, scaleZ = widthScale * 0.88, yawDeg = yaw, z = sz }, true)
        if opts.parallelQ then
            for _,off in ipairs({-22,22}) do pathFx(VFX.tidePath, hx, hy, yaw+off, qReach, qHalfW) end
            timed(VFX.dfJet, hx, hy, 0.64, { scaleX = lenScale, scaleY = widthScale * 0.90, scaleZ = widthScale * 0.80, yawDeg = yaw + 22, z = sz }, true)
            timed(VFX.dfJet, hx, hy, 0.64, { scaleX = lenScale, scaleY = widthScale * 0.90, scaleZ = widthScale * 0.80, yawDeg = yaw - 22, z = sz }, true)
        end
        for _, link in ipairs(opts.links or {}) do
            timed(VFX.dfSplash, link[3], link[4], 0.55, 0.52)
        end
        local mx, my = polar(hx, hy, qReach, yaw)
        timed(VFX.dfSplash, mx, my, 0.62, math.max(0.92, qHalfW / 115.0), true)
    elseif slot == "w" then
        local wRad = opts.actualRadius or 330
        sfx(SFX.frost, tx, ty, 0.05)
        -- W 独立的 1320 ms Birth 在 420 ms 喷发。R 仍用持续旋转的召唤阵。
        timed(VFX.dfMaelstrom, tx, ty, 1.37, wRad / 190.0, true)
        after(0.42, function()
            sfx(SFX.shockwave, tx, ty, 0.05)
        end)
    elseif slot == "e" then
        local eRad = opts.actualRadius or 180
        sfx(SFX.frost, tx, ty, 0.05)
        local fx0, fy0 = opts.fromX, opts.fromY
        if fx0 ~= nil and fy0 ~= nil then
            local bdx, bdy = (tx or fx0) - fx0, (ty or fy0) - fy0
            local bdist = math.sqrt(bdx * bdx + bdy * bdy)
            if bdist > 35 then
                local byaw = angleDeg(fx0, fy0, tx, ty)
                timed(VFX.dfSplash, fx0, fy0, 0.58, 0.88, true)
                timed(VFX.dfJet, fx0, fy0, 0.52, {
                    scaleX = math.max(0.24, math.min(1.05, bdist / 620)),
                    scaleY = 0.72,
                    scaleZ = 0.72,
                    yawDeg = byaw,
                    z = terZ(fx0, fy0) + 52,
                }, false)
            end
        end
        timed(VFX.tideSeal, tx, ty, 0.86, eRad / 185)
        timed(VFX.dfSplash, tx, ty, 0.55, 0.68, true)
        floatText("|cff56d4ff鲸尾潜跃！|r", tx, ty, "56d4ff")
    elseif slot == "r" then
        local rRad = opts.actualRadius or 450
        sfx(SFX.frost, hx, hy, 0.05)
        sfx(SFX.cataclysm, tx, ty, 0.05)
        if Bridge.Player and type(Bridge.Player.shakeAll) == "function" then
            pcall(Bridge.Player.shakeAll, 11, 14, 0.36)
        end
        timed(VFX.tideSeal, tx, ty, 0.86, rRad / 185)
        timed(VFX.dfVortex, tx, ty, 2.35, rRad / 190.0, true)
        timed(VFX.dfSpiritUlt, tx, ty, 2.15, { scale = rRad / 245.0, yawDeg = yaw, z = terZ(tx, ty) + 8 }, true)
        floatText("|cff7ceeff巨鲸吞海·深度共振！|r", tx, ty, "7ceeff")
    end
end

-- 由剑阵的实际结算步进驱动，空挥和取消都不补播命中音。
function Director.playSwordFieldStep(evt)
    if evt.hits == 0 then return end
    if evt.final and evt.realmFinish then
        timed([[shunguang\models\EchoFlash.mdx]], evt.tx, evt.ty, .58, 1.35)
    end
    local path = evt.slot == "e" and SFX.cleave or (evt.final and SFX.slam or SFX.slice)
    sfx(path, evt.tx, evt.ty, 0.05)
end

local function playShunguang(slot, x, y, opts)
    local ox, oy = opts.fromX or x, opts.fromY or y
    local yaw = resolveVisualYaw(opts.caster, ox, oy, x, y, opts)
    local function at(model, duration, radius, angle)
        local ground = Bridge.Effect.getTerrainZ and Bridge.Effect.getTerrainZ(x,y) or 0
        local scale = (opts.actualRadius or radius) / radius
        timed(model, x, y, duration, { yawDeg = angle or yaw, z = ground, scale = scale }, true)
    end
    if opts.realmEntry then floatText("明心境", ox, oy, "fbd8ab") end
    if slot == "q" or slot == "w" then
        local dist = math.sqrt((x-ox)^2 + (y-oy)^2)
        pathFx([[shunguang\models\SilkStep.mdx]], ox, oy, yaw, dist, slot == "w" and 100 or 36)
        if slot == "w" then
            at([[shunguang\models\SwordEcho.mdx]], 0.58, 265, yaw+56)
            at([[shunguang\models\SwordEcho.mdx]], 0.58, 265, yaw-56)
            at([[shunguang\models\CrossingEchoes.mdx]], 0.75, 265)
        else
            at([[shunguang\models\PetalCut.mdx]], 0.72, 240)
        end
        sfx(SFX.slice, x, y, 0.05)
        local hit = opts.combo
        if slot == "w" and hit then
            local z = Bridge.Effect.getTerrainZ(hit.x, hit.y)
            timed([[shunguang\models\EchoFlash.mdx]], hit.x, hit.y, 0.58, { z = z, yawDeg = yaw })
            sfx([[resource\shunguang\audio\EchoChime.wav]], hit.x, hit.y, 0)
            if opts.pid ~= nil and Bridge.Effect.floatText then
                Bridge.Effect.floatText("|cffffdf91" .. hit.name .. " ×" .. hit.count .. "|r", hit.x, hit.y,
                    { visibleTo = Bridge.Player.get(opts.pid), priority = true, z = 112, lifespan = 1.1, fadepoint = 0.6 })
            end
        end
    elseif slot == "e" then
        if opts.flyingLight then
            pathFx([[shunguang\models\SilkStep.mdx]], ox, oy, yaw, opts.actualReach, opts.actualHalfW)
        end
        at([[shunguang\models\SpiralRain.mdx]], 1.13, 330)
        if opts.fullSwordForce then
            at([[shunguang\models\SixfoldSeal.mdx]], 0.62, 330)
        end
        sfx(SFX.holy, x, y, 0.05)
    elseif slot == "r" then
        if opts.realmFinish then floatText("斩妄开天", x, y, "ffd0f5") end
        at([[shunguang\models\MirrorVerdict.mdx]], 1.93, 465)
        sfx(SFX.transform, x, y, 0.05)
    end
end

local function waveModel(name)
    return "wave\\vfx\\" .. name .. ".mdx"
end

local function fangModel(name)
    return waveModel("H015_" .. name)
end

-- 翼影和灯偶按施法单位持有。移动、消耗、死亡与转职立即收回旧句柄。
local function anchor(evt, name, scale)
    local unit = evt.unit
    safeDestroy(_anchors[unit])
    _anchors[unit] = nil
    if not name or not (Bridge.Effect and Bridge.Effect.create) then return end
    local fx = Bridge.Effect.create(waveModel(name), evt.tx, evt.ty, { scale = scale })
    if fx then
        _handles[fx] = nextSeq()
        _anchors[unit] = fx
    end
end

local function wingPath(ax, ay, bx, by, width)
    pathFx(waveModel("WingPath"), ax, ay, angleDeg(ax, ay, bx, by),
        math.sqrt((bx-ax)^2+(by-ay)^2), width)
end

function Director.playWaveStep(evt)
    local x, y, phase = evt.tx, evt.ty, evt.phase
    if phase == "clear" or phase == "wing_clear" or phase == "lamp_clear" then
        anchor(evt)
    elseif phase == "wing" then
        anchor(evt, "WingEcho", .93)
    elseif phase == "lamp" then
        anchor(evt, "SoulLantern", .46)
    elseif phase == "recall" then
        wingPath(evt.fromX, evt.fromY, x, y, evt.halfWidth or 75)
        sfx(SFX.slice, x, y, .06)
    elseif evt.heroId == "H013" then
        for i, p in ipairs(evt.points) do
            if phase == "gather" then
                timed(waveModel("WingEcho"), p.x, p.y, 1, { yawDeg = angleDeg(p.x, p.y, x, y), scale = 1.15 })
            else
                wingPath(p.x, p.y, x, y, phase == "lock" and 13 or evt.halfWidth)
            end
        end
        if phase == "impact" then
            timed(waveModel("WingArc"), x, y, .42, { scale = .56, yawDeg = 120 })
            sfx(SFX.cleave, x, y, .06)
        end
    elseif evt.heroId == "H014" then
        -- 一轮的预告和命中共用同一份锁定快照，不跟随 E 再次取位。
        for i = 0, 3 do
            pathFx(waveModel("LampPath"), x, y, math.deg(evt.yaw) + i*90,
                evt.radius, phase == "lock" and 10 or evt.halfWidth)
        end
        if phase == "impact" then
            if evt.combo then floatText(evt.combo.name, x, y, "ffd581") end
            if evt.slot == "r" and evt.step == 3 then timed(waveModel("LampBloom"), x, y, .84, .48) end
            sfx(SFX.holy, x, y, .05)
        end
    elseif phase == "wind_hit" then
        timed(fangModel("WindHit"), x, y, .58, {yawDeg = math.deg(evt.yaw)})
        if evt.step == 1 then sfx(SFX.slice, x, y, .05) end
    elseif phase == "rupture" or phase == "erosion" then
        -- 同簇只画一次，保留有序列表首个落点。末轮主爆占用首个落点，避免叠白。
        local rupture = phase == "rupture"
        local final = rupture and evt.step == 3
        local drawn, spacing = {}, rupture and 116 or 64
        for i = 1, #evt.points do
            local p = evt.points[i]
            local clear = true
            for j = 1, #drawn do
                local q = drawn[j]
                if (q.x-p.x)^2 + (q.y-p.y)^2 < spacing^2 then clear = false; break end
            end
            if clear then
                drawn[#drawn+1] = p
                local yaw = 27*evt.step + i*52
                if final and i == 1 then
                    timed(fangModel("FangBreak"), p.x, p.y, 1.38, {yawDeg = yaw, scale = evt.radius/170})
                elseif rupture then
                    timed(fangModel("FangCrack"), p.x, p.y, .66, {yawDeg = yaw, scale = evt.radius/170})
                else
                    timed(fangModel("VenomBite"), p.x, p.y, .60, {yawDeg = yaw})
                end
                if #drawn == 4 then break end
            end
        end
        if final then sfx(SFX.slam, x, y, .06) end
    end
end

local function playWaveHero(id, slot, tx, ty, opts)
    local x, y = opts.fromX or tx, opts.fromY or ty
    local yaw = resolveVisualYaw(opts.caster, x, y, tx, ty, opts)
    if opts.combo then floatText(opts.combo.name, opts.combo.x, opts.combo.y, "ffe697") end
    if id == "H013" then
        if slot == "q" then
            timed(waveModel("WingArc"), x, y, .42, {yawDeg = yaw})
            sfx(SFX.slice, x, y, .06)
        elseif slot == "w" then
            wingPath(x, y, tx, ty, opts.actualHalfW or 75)
        elseif slot == "e" then
            onUnit(waveModel("SoulWard"), opts.caster, "origin", 1.45, {core = true})
        end
    elseif id == "H014" then
        if slot == "q" or slot == "e" then
            timed(waveModel("LampMark"), tx, ty, .55, (opts.actualRadius or 210)/100)
            sfx(SFX.holy, tx, ty, .05)
        end
    elseif slot == "q" then
        local fan = (opts.halfAngle or 55) > 55
        timed(fangModel(fan and "VenomFan" or "VenomClaw"), x, y, .84, {yawDeg = yaw})
        sfx(SFX.slice, x, y, .05)
    elseif slot == "w" then
        pathFx(fangModel("LightWhip"), x, y, yaw, opts.actualReach or 680, 100, {length=680, duration=.96})
        sfx(SFX.shockwave, x, y, .05)
    elseif slot == "e" then
        local reach, half = opts.actualReach or 760, opts.halfAngle or 24
        -- 一次创建，MDX 骨骼在 500 ms 走完本地 +X；没有逐帧创建的碎片句柄。
        for i = -2, 2 do
            pathFx(fangModel(i == 0 and "WindScar" or "WindWing"), x, y, yaw + i*half*.4, reach, 100,
                {length=760, duration=1.05, height=1 - .15*math.abs(i)})
        end
        sfx(SFX.shockwave, x, y, .05)
    elseif slot == "r" then
        timed(fangModel("FangCut"), x, y, .82, {yawDeg = yaw})
        pathFx(fangModel("FangPath"), x, y, yaw, opts.actualReach or 650, opts.actualHalfW or 110,
            {length=600, duration=.89})
        sfx(SFX.cleave, x, y, .05)
    end
end

---按 heroId 分发多段特效与音效
function Director.playHeroSkill(heroId, slot, tx, ty, opts)
    local hero = Balance.heroes[heroId]
    if hero and hero.reservedSkills then return end
    opts = opts or {}
    local caster = opts.caster
    local model = signatures[heroId]
    -- 起手时短暂勾出至多三个存活目标，环绕脚下，不与敌方红圈或头顶血条争位。
    if sparks[heroId] and opts.highlights then
        for i = 1, #opts.highlights do
            onUnit(sparks[heroId], opts.highlights[i], "origin", 0.78, { core = true, scale = 1.35 })
        end
    end
    local hit = opts.combo
    if model and hit then
        timed(model, hit.x, hit.y, 0.84, { scale = heroId == "H007" and .76 or 1.18, yawDeg = opts.castYaw or 0 })
        floatText("|cffffdf91" .. hit.name .. " ×" .. hit.count .. "|r", hit.x, hit.y, "ffdf91")
    elseif model and slot == "r" and heroId ~= "H001" and heroId ~= "H008" and heroId ~= "H009" then
        local x, y = tx, ty
        if heroId == "H004" then x, y = getUnitXY(caster, tx, ty) end
        timed(model, x, y, 0.84, { scale = 1.62, yawDeg = opts.castYaw or 0 })
    elseif model and (slot == "e" or slot == "d") then
        local x, y = getUnitXY(caster, tx, ty)
        timed(model, x, y, 0.84, 0.94)
    end
    if heroId == "H013" or heroId == "H014" or heroId == "H015" then
        playWaveHero(heroId, slot, tx, ty, opts)
    elseif heroId == "H012" then
        playShunguang(slot, tx, ty, opts)
    elseif heroId == "H008" then
        playSwordImmortal(caster, slot, tx, ty, opts)
    elseif heroId == "H009" then
        playAstralMaiden(caster, slot, tx, ty, opts)
    elseif heroId == "H010" then
        playDafeiyu(caster, slot, tx, ty, opts)
    elseif heroId == "H001" then
        playWarlord(caster, slot, tx, ty, opts)
    elseif heroId == "H005" then
        playDragonKnight(caster, slot, tx, ty, opts)
    elseif heroId == "H007" then
        playRanger(caster, slot, tx, ty, opts)
    elseif heroId == "H004" then
        playHawke(caster, slot, tx, ty, opts)
    else
        timed(VFX.slashCross, tx, ty, 0.65, 1.1)
    end
end

return Director
