---[L3] 《碎渊高塔》英雄多段技能特效与音效导演
---友方技能使用专属纹样，红色危险圈只供敌方预警。
---所有定时器和附着光环均统一托管并在 clearAll()/局终时零泄漏清理。
local Bridge = require "bridge.engine_bridge"
local Match = require "core.match_state"
local Balance = require "config.spire_balance_cfg"

local Director = {}

local function founder(name)
    return [[founders\vfx\]] .. name .. ".mdx"
end

local VFX = {
    -- 通用
    galePath = [[common\models\GalePath.mdx]],
    tidePath = [[common\models\TidePath.mdx]],
    emberSeal = [[common\models\EmberSeal.mdx]],
    galeSeal = [[common\models\GaleSeal.mdx]],
    prismSeal = [[common\models\PrismSeal.mdx]],
    tideSeal = [[common\models\TideSeal.mdx]],
    shockRing     = [[common\models\VfxShockwaveRing.mdx]],
    holyAura      = [[common\models\VfxSpellHolyAura.mdx]],
    slashCross    = [[common\models\VfxSlashCross.mdx]],
    fireBurst     = [[common\models\VfxSpellFireBurst.mdx]],
    -- 青莲剑仙 H008
    siRain        = [[swordimmortal\models\SwordImmortalRain.mdx]],
    lotusSlash    = [[swordimmortal\models\QingLotusSeal.mdx]],
    lotusStorm    = [[swordimmortal\models\LotusStorm.mdx]],
    lotusEmber    = [[swordimmortal\models\LotusEmber.mdx]],
    lotusTwin     = [[swordimmortal\models\LotusTwin.mdx]],
    lotusGuard    = [[swordimmortal\models\LotusGuard.mdx]],
    lotusBreaker  = [[swordimmortal\models\LotusBreaker.mdx]],
    lotusDescent  = [[swordimmortal\models\LotusDescent.mdx]],
    lotusCourt    = [[swordimmortal\models\LotusCourt.mdx]],
    lotusVerdict  = [[swordimmortal\models\LotusVerdict.mdx]],
    lotusContact  = [[swordimmortal\models\LotusContact.mdx]],
    -- 斗神·破军 H001
    wlQuake       = [[warlord\models\WarlordQuakeRing.mdx]],
    wlBlood       = [[warlord\models\WarlordBloodAura.mdx]],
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
    H004 = [[common\models\AegisCoda.mdx]],
    H005 = [[common\models\EmberCoda.mdx]],
    H007 = [[common\models\GaleCoda.mdx]],
    H008 = [[common\models\LotusCoda.mdx]],
    H009 = [[common\models\PrismCoda.mdx]],
    H010 = [[common\models\TideCoda.mdx]],
}

local sparks = {
    H004 = founder("Fracture"),
    H005 = [[common\models\EmberSpark.mdx]],
    H007 = founder("Rime"),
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
local _omens = {}
local _anchors = {}
local _kotori = { w = {}, r = {} }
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
    if shape then length, width = shape.length, shape.width or width end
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
    _omens = {}
    _anchors = {}
    _kotori = { w = {}, r = {} }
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
local function lotusImpact(tx, ty, radius, yaw)
    timed(VFX.lotusVerdict, tx, ty, .85, {scale=radius/430, yawDeg=yaw}, true)
    sfx(SFX.slam,tx,ty,.09)
end

-- 后两拍只在真实伤害时钟到点后播放。转身、移动不会带走已锁定的剑阵。
function Director.playLotusStrike(evt)
    if evt.kind == "hit" or evt.kind == "back" then
        local hit = evt.kind == "hit"
        timed(VFX.lotusContact, evt.x, evt.y, .4, {scale=hit and 1 or .5,
            z=(Bridge.Effect.getTerrainZ and Bridge.Effect.getTerrainZ(evt.x,evt.y) or 0) + (hit and 0 or 74),
            yawDeg=evt.index*90}, true)
        if hit then sfx(SFX.slice,evt.x,evt.y,.12) end
    elseif evt.phase == 2 then
        timed(VFX.lotusDescent, evt.x, evt.y, .64, {scale=evt.radius/430, yawDeg=0}, true)
        sfx(SFX.shockwave,evt.x,evt.y,.1)
    elseif evt.phase == 3 then
        lotusImpact(evt.x,evt.y,evt.radius,0)
    end
end

local function playSwordImmortal(caster, slot, tx, ty, opts)
    local hx,hy = getUnitXY(caster,tx,ty)
    local yaw = resolveVisualYaw(caster,hx,hy,tx,ty,opts)
    if slot == "q" then
        if opts.giantSword then
            timed(VFX.lotusBreaker,tx,ty,.71,{scale=(opts.actualRadius or 320)/320,yawDeg=yaw},true)
            sfx(SFX.slam,tx,ty,.09)
        else
            timed(VFX.lotusSlash,tx,ty,.66,{scale=(opts.actualRadius or 320)/320,yawDeg=yaw},true)
            sfx(SFX.cleave,tx,ty,.09)
        end
    elseif slot == "w" then
        local path = opts.twin and VFX.lotusTwin or opts.element == "fire" and VFX.lotusEmber or VFX.lotusStorm
        timed(path,tx,ty,.69,{scale=(opts.actualRadius or 300)/300,yawDeg=yaw},true)
        sfx(SFX.shockwave,tx,ty,.1)
    elseif slot == "e" then
        onUnit(VFX.lotusGuard,caster,"origin",Balance.heroes.H008.skills.e.dur,{core=true})
        sfx(SFX.holy,hx,hy,.1)
    elseif slot == "r" then
        timed(VFX.lotusCourt,tx,ty,.6,{scale=(opts.actualRadius or 430)/430,yawDeg=0},true)
        sfx(SFX.slice,tx,ty,.1)
    end
end

-- ============================================================================
-- 2. 斗神·破军 (H001)
-- ============================================================================
local function forge(name)
    return [[warlord\forge\]] .. name .. ".mdx"
end

local function playWarlord(caster, slot, tx, ty, opts)
    local hx, hy = getUnitXY(caster, tx, ty)
    local ox, oy = opts.fromX or hx, opts.fromY or hy
    local deg = resolveVisualYaw(caster, ox, oy, tx, ty, opts)
    -- 四招均在施法事件内结算。主轮廓同步出现，余光由模型自身收尾。
    if slot == "q" then
        sfx(SFX.cleave, tx, ty, .05)
        timed(forge("SunRend"), tx, ty, .66, {yawDeg=deg, scale=(opts.actualRadius or 340)/340})
        if opts.combo then
            if (opts.healed or 0) > 0 then
                onUnit(forge("BloodReturn"), caster, "origin", .73, {core=true})
            end
            floatText("|cffffdf91" .. opts.combo.name .. " ×" .. opts.combo.count .. "|r",
                      opts.combo.x, opts.combo.y, "ffdf91")
        end
    elseif slot == "w" then
        local reach = math.sqrt((tx-ox)^2 + (ty-oy)^2)
        if reach > 64 then
            pathFx(forge("LeapTrace"), ox, oy, deg, reach, 46,
                   {length=600, width=46, duration=.36, height=math.min(1, reach/360)})
        end
        local size = (opts.actualRadius or 300)/300
        sfx(SFX.slam, tx, ty, .05)
        timed(forge("Earthfall"), tx, ty, .78, {yawDeg=deg, scale=size})
        timed(forge(opts.pulled and "Grasp" or "Rupture"), tx, ty, .45, size)
    elseif slot == "e" then
        sfx(SFX.berserk, hx, hy, .06)
        onUnit(forge("BloodAegis"), caster, "origin", 1.17, {core=true})
        if opts.actualRadius then
            timed(forge("BloodNova"), hx, hy, .50, opts.actualRadius/320)
        end
    elseif slot == "r" then
        -- 圆形单次命中。剑格沿世界 X 轴展开，朝南的战场镜头也能看清两翼。
        sfx(SFX.cataclysm, tx, ty, .05)
        sfx(SFX.quake, tx, ty, .05)
        timed(forge("SkyRuin"), tx, ty, 1.40, {yawDeg=-90, scale=(opts.actualRadius or 380)/380})
    end
end

-- ============================================================================
-- 3. 炽焰龙裔·赤龙骑士 (H005)
-- ============================================================================
local function playDragonKnight(caster, slot, tx, ty, opts)
    opts = opts or {}
    local hx, hy = getUnitXY(caster, tx, ty)
    local deg = resolveVisualYaw(caster, hx, hy, tx, ty, opts)
    local isDragon = opts.dragonForm == true

    if slot == "d" then
        sfx(isDragon and SFX.dragonRoar or SFX.transform, hx, hy, 0.05)
        if isDragon then
            timed(founder("Unfurl"), hx, hy, .80, {yawDeg = deg})
        else
            onUnit(founder("Scales"), caster, "origin", .78)
        end
        floatText(isDragon and "|cffff5522真龙降临！|r" or "|cffffcc66重归人躯|r", hx, hy, "ff5522")
    elseif slot == "q" then
        if isDragon then
            sfx(SFX.dragonRoar, hx, hy, 0.05)
            deg = opts.castYaw or deg
            local reach = opts.actualReach or 750
            pathFx(founder("Breath"), hx, hy, deg, reach, opts.actualHalfW or 335,
                {length = 750, width = 335, duration = .66})
            onUnit(founder("Kindle"), caster, "weapon", .30)
        else
            sfx(SFX.slice, tx, ty, 0.05)
            timed(founder("EmberSeal"), tx, ty, .60, (opts.actualRadius or 330) / 185)
            onUnit(founder("Kindle"), caster, "weapon", .30)
            timed(founder("DragonTalon"), tx, ty, .55, {yawDeg = deg})
        end
    elseif slot == "w" then
        timed(founder("EmberSeal"), tx, ty, .60, (opts.actualRadius or 310) / 185)
        if opts.combo then
            if isDragon then
                timed(founder("DragonTalon"), opts.combo.x, opts.combo.y, .55, .85)
            else
                onUnit(founder("Recharge"), caster, "origin", .51)
            end
        end
        if isDragon then
            sfx(SFX.fireLaunch, tx, ty, 0.05)
            for k = 1, 3 do
                after((k - 1) * 0.16, function()
                    local ox, oy = polar(tx, ty, (opts.actualRadius or 310) * .49, deg + (k - 1) * 120)
                    timed(founder("Molten"), ox, oy, .55, 1)
                    sfx(SFX.fireHit, ox, oy, 0.05)
                end)
            end
        else
            sfx(SFX.fireLaunch, hx, hy, 0.05)
            timed(founder("Spines"), hx, hy, .55, {yawDeg = deg})
        end
    elseif slot == "e" then
        sfx(SFX.transform, hx, hy, 0.06)
        onUnit(founder("Scales"), caster, "origin", .78)
        timed(founder("EmberSeal"), hx, hy, .60, (opts.actualRadius or 380) / 185)
    elseif slot == "r" then
        sfx(SFX.cataclysm, tx, ty, 0.05)
        sfx(SFX.dragonRoar, tx, ty, 0.05)
        floatText("|cffff4411炽焰天灾！|r", tx, ty, "ff4411")
        timed(founder("EmberSeal"), tx, ty, .60, (opts.actualRadius or 440) / 185)
        timed(founder("Caldera"), tx, ty, .55, 1)
        for k = 1, 6 do
            after((k - 1) * 0.15, function()
                local ox, oy = polar(tx, ty, (opts.actualRadius or 440) * (.16 + k * .082), 65 + k * 137)
                timed(founder("Molten"), ox, oy, .55, .91, false)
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
        -- 即时走廊先亮，选点爆发随箭锋。碎霜交点已有 GaleCoda，避免双闪。
        after(.12, function()
            sfx(SFX.arrowHit, tx, ty, .05)
            if not opts.combo then timed(founder("GaleSeal"), tx, ty, .60, (opts.actualRadius or 260) / 185) end
        end)
    elseif slot == "w" then
        timed(founder("GaleSeal"), tx, ty, .60, (opts.actualRadius or 340) / 185)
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
        timed(founder("GaleSeal"), tx, ty, .60, (opts.actualRadius or 320) / 185)
        for _, link in ipairs(opts.links or {}) do
            local x, y, ex, ey = table.unpack(link)
            local yaw = angleDeg(x, y, ex, ey)
            pathFx(VFX.galePath, x, y, yaw, math.sqrt((ex-x)^2+(ey-y)^2), 16)
            timed(VFX.rgSplit, ex, ey, 0.55, {scale = 0.90, yawDeg = yaw})
        end
        floatText("|cff66ffbb逐风步！|r", hx, hy, "66ffbb")
    elseif slot == "r" then
        sfx(SFX.cataclysm, tx, ty, 0.05)
        timed(founder("Sunfall"), tx, ty, .60, (opts.actualRadius or 420) / 185)
        floatText("|cff99ddff星陨万箭！|r", tx, ty, "99ddff")
        for wi = 1, 5 do
            after((wi - 1) * 0.20, function()
                sfx(SFX.arrowHit, tx, ty, 0.05)
                timed(VFX.rgUlt, tx, ty, .63, {scale = (opts.actualRadius or 420)/300, yawDeg = wi * 53})
            end)
        end
    end
end

local function jadeGround(x, y)
    return Bridge.Effect and Bridge.Effect.getTerrainZ and Bridge.Effect.getTerrainZ(x, y) or 0
end

-- 单独倾斜地面层，不把坡度传给空中部件或命中判定。
local function jadePlane(x,y,z,scale)
    local dx = (jadeGround(x+160,y)-jadeGround(x-160,y))/320
    local dy = (jadeGround(x,y+160)-jadeGround(x,y-160))/320
    return { groundPlane=true, z=z, scale=scale or 1, yawDeg=math.deg(math.atan(dy,dx)),
        pitchDeg=-math.deg(math.atan(math.sqrt(dx*dx+dy*dy))) }
end

-- ============================================================================
-- 5. 铁幕统帅·霍克 (H004 · 守护抗伤辅助 / AI 默认搭档)
-- ============================================================================
local function playHawke(caster, slot, tx, ty, opts)
    local hx, hy = getUnitXY(caster, tx, ty)
    if slot == "q" then
        sfx(SFX.slam, tx, ty, 0.05)
        local yaw = resolveVisualYaw(caster, hx, hy, tx, ty, opts)
        local scale = (opts.actualRadius or 290) / 185
        timed(founder("BashAegisSeal"), tx, ty, .60, jadePlane(tx, ty, jadeGround(tx, ty), scale))
        timed(founder("SunCrash"), tx, ty, .70, { scale = scale, yawDeg = yaw })
        onUnit(founder("Glint"), caster, "weapon", .30)
        for _, u in ipairs(opts.stunned or {}) do
            onUnit(founder("Daze"), u, "origin", .78)
        end
    elseif slot == "w" then
        sfx(SFX.holy, hx, hy, 0.05)
        timed(founder("AegisSeal"), hx, hy, .60, jadePlane(hx, hy, jadeGround(hx, hy), (opts.actualRadius or 340) / 185))
        onUnit(founder("Bulwark"), caster, "origin", .78)
        for _, u in ipairs(opts.healedAllies or {}) do
            onUnit(founder("Mend"), u, "origin", .78)
        end
    elseif slot == "e" then
        sfx(SFX.roar, tx, ty, 0.05)
        local scale = (opts.actualRadius or 420) / 185
        timed(founder("AegisRend"), tx, ty, .60, jadePlane(tx, ty, jadeGround(tx, ty), scale))
        timed(founder("SunShatter"), tx, ty, .72, scale)
    elseif slot == "r" then
        sfx(SFX.roar, hx, hy, 0.05)
        sfx(SFX.holy, hx, hy, 0.05)
        onUnit(founder("Bulwark"), caster, "origin", .78)
        -- 金翼固定在号令中心，跨三拍只创建一次。
        timed(founder("SunMantle"), hx, hy, 2.16, (opts.actualRadius or 560) / 560)
        for p = 1, 3 do
            after((p - 1) * 0.75, function()
                timed(founder("Edict" .. p), hx, hy, .66, jadePlane(hx, hy, jadeGround(hx, hy), (opts.actualRadius or 560) / 185))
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

local function playJinhsi(slot, x, y, opts)
    local ox, oy = opts.fromX or x, opts.fromY or y
    local yaw = resolveVisualYaw(opts.caster, ox, oy, x, y, opts)
    local reach = opts.actualReach or math.sqrt((x-ox)^2 + (y-oy)^2)
    local ground = jadeGround(x,y)
    if slot == "q" then
        pathFx([[jinhsi\models\TidalWake.mdx]], ox, oy, yaw, reach, opts.actualHalfW or 150,
            { length = 600, width = 150, duration = .50 })
        -- 仅按同步施法距离决定数量，避免贴身时两道残影盖住本体。
        for i = 1, math.min(2, math.floor(reach/175)) do
            local px, py = polar(ox,oy,reach*i/3,yaw)
            timed([[jinhsi\models\TidalEcho.mdx]], px,py,.37,
                { z=jadeGround(px,py), yawDeg=yaw, scale=1.15 }, false)
        end
        timed([[jinhsi\models\TidalCut.mdx]], x,y,.56,{z=ground, yawDeg=yaw})
        sfx(SFX.slice,x,y,.05)
    elseif slot == "w" then
        timed([[jinhsi\models\JadeDial.mdx]], x,y,.98,jadePlane(x,y,ground,345/455))
        timed([[jinhsi\models\JadeAscent.mdx]], x,y,.87,{z=ground, yawDeg=yaw})
        sfx(SFX.holy,x,y,.05)
        if opts.combo then floatText("合璧  +25", x,y,"95edff") end
    elseif slot == "e" then
        -- 龙口原点与光束起点重合。地形只影响视觉，贴身时也可向正下方吐息。
        local advance = math.min(117,reach*.26)
        local mx,my = polar(ox,oy,advance,yaw)
        local mz = jadeGround(mx,my)+185
        local flat,dz = reach-advance,mz-(ground+8)
        local width = .80 + (opts.sealCount or 0)*.34
        timed([[jinhsi\models\JadeHerald.mdx]], mx,my,.73,{z=mz,yawDeg=yaw})
        timed([[jinhsi\models\SunThread.mdx]], mx,my,.50,{
            z=mz, yawDeg=yaw, pitchDeg=math.deg(math.atan(dz,flat)),
            scaleX=math.sqrt(flat*flat+dz*dz)/600, scaleY=width, scaleZ=width,
            pathEnd={x,y,ground+8}})
        timed([[jinhsi\models\SunBloom.mdx]], x,y,.63,jadePlane(x,y,ground))
        sfx(SFX.shockwave,x,y,.06)
    elseif slot == "r" then
        timed([[jinhsi\models\JadeDial.mdx]], x,y,.98,jadePlane(x,y,ground))
        timed([[jinhsi\models\Yearfall.mdx]], x,y,.94,{z=ground,yawDeg=yaw})
        sfx(SFX.dragonRoar,x,y,.1)
    end
end

-- 落地冲击由实际结算帧触发，空挥不播命中音。
function Director.playSwordFieldStep(evt)
    if evt.heroId == "H011" then
        timed([[jinhsi\models\Yearburst.mdx]], evt.tx,evt.ty,.70,jadePlane(evt.tx,evt.ty,jadeGround(evt.tx,evt.ty)))
    end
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

-- 琴里可在炮阵蓄力时离开。W 和 R 分开持有，打断、切房和重放只回收对应预告。
local function kotoriStep(ev)
    local x, y, slot = ev.fromX, ev.fromY, ev.slot
    local yaw = math.deg(ev.yaw or 0) % 360
    local function fx(name) return waveModel("H016_" .. name) end
    local function groundBurst(px, py, size)
        timed(fx("Crater"), px, py, .96, jadePlane(px, py, jadeGround(px,py)+3, size))
    end
    local function release(key)
        local owner = _kotori[key]
        safeDestroy(owner[ev.unit])
        owner[ev.unit] = nil
    end
    if ev.phase == "clear" then
        release("w")
        release("r")
    elseif ev.phase == "lock" then
        release(slot)
        local slam = slot == "w"
        if slam then x, y = ev.tx, ev.ty end
        if Bridge.Effect and Bridge.Effect.create then
            local transform = slam and jadePlane(x,y,jadeGround(x,y)+3) or {yawDeg=yaw}
            local handle = Bridge.Effect.create(fx(slam and "Brand" or "Crown"), x, y, transform)
            if handle then
                _kotori[slot][ev.unit] = handle
                _handles[handle] = nextSeq()
            end
        end
        sfx(slam and SFX.fireLaunch or SFX.transform, x, y, .06)
    elseif slot == "q" then
        timed(fx("Axe"), x, y, .66, {yawDeg=yaw})
        sfx(SFX.cleave, x, y, .05)
        if ev.combo then
            local p = ev.combo
            groundBurst(p.x, p.y, .51)
            floatText("爆芯 ×" .. p.count, p.x, p.y, "ffaf52")
            sfx(SFX.fireHit, p.x, p.y, .05)
        end
    elseif slot == "w" then
        release("w")
        groundBurst(ev.tx, ev.ty, 1)
        sfx(SFX.slam, ev.tx, ev.ty, .05)
    elseif slot == "r" and ev.step == 2 then
        -- 再爆沿一次矩形判定铺开，地面裂隙从施法原点贯穿到远端。
        pathFx(fx("Fault"), x, y, yaw, ev.reach, ev.halfWidth,
            {length=1060, width=160, duration=1.12})
        sfx(SFX.quake, ev.tx, ev.ty, .08)
    else
        local heavy = slot == "r"
        if heavy then release("r") end
        local ground = Bridge.Effect.getTerrainZ
        -- 从炮口出光，矩阵只拉伸炮口到原判定远端的剩余距离。
        local muzzle = heavy and 106 or 87
        local reach = ev.reach - muzzle
        local z = (ground and ground(x,y) or 0) + (heavy and 122 or 82)
        x, y = polar(x, y, muzzle, yaw)
        local dest = (ground and ground(ev.tx,ev.ty) or 0) + 18
        local dz = z-dest
        local size = (heavy or ev.step == 3) and 1 or .68
        timed(fx(heavy and "Sunfire" or "Salvo"), x, y, heavy and .75 or .41, {
            z=z, yawDeg=yaw, pitchDeg=math.deg(math.atan(dz,reach)), pathEnd={ev.tx,ev.ty,dest},
            scaleX=math.sqrt(reach^2 + dz^2)/(heavy and 1060 or 810), scaleY=size, scaleZ=size,
        })
        sfx(heavy and SFX.cataclysm or SFX.fireLaunch, x, y, .05)
        if heavy then
            if Bridge.Player and Bridge.Player.shakeAll then Bridge.Player.shakeAll(8, 12, .24) end
        end
    end
end

-- 每个施法单位的两种落点预兆独立回收，避免 E 抢走 R 的双翼。
local function remiStep(evt)
    local u, slot, phase = evt.unit, evt.slot, evt.phase
    local x, y, r = evt.tx, evt.ty, evt.radius
    local function release(key)
        local list = _omens[u]
        if not list then return end
        for _, fx in ipairs(list[key] or {}) do safeDestroy(fx) end
        list[key] = nil
        if not list.e and not list.r then _omens[u] = nil end
    end
    if phase == "clear" then
        release("e")
        release("r")
    elseif phase == "omen" then
        release(slot)
        local group = {}
        _omens[u] = _omens[u] or {}
        _omens[u][slot] = group
        local function hold(name, base)
            if not (Bridge.Effect and Bridge.Effect.create) then return end
            local fx = Bridge.Effect.create(waveModel("H018_" .. name), x, y, { scale = r/base, core = true })
            if fx then
                group[#group + 1] = fx
                _handles[fx] = nextSeq()
            end
        end
        hold("Omen", 300)
        if slot == "r" then hold("Eclipse", 380) end
    elseif phase == "vesper" then
        timed(waveModel("H018_Vesper"), x, y, 1.10, r/245)
        sfx(SFX.slice, x, y, .05)
    elseif phase == "flight" then
        local ax, ay = evt.fromX, evt.fromY
        pathFx(waveModel("H018_CrimsonStep"), ax, ay, angleDeg(ax, ay, x, y),
            math.sqrt((x-ax)^2+(y-ay)^2), evt.halfWidth, {length=600, duration=.70})
        sfx(SFX.shockwave, x, y, .06)
    elseif phase == "briar" then
        release(slot)
        timed(waveModel("H018_Briar"), x, y, .90, r/270)
        sfx(SFX.cleave, x, y, .06)
    elseif phase == "impact" and evt.combo then
        floatText(evt.combo.name, evt.combo.x, evt.combo.y, "ff9aab")
    elseif phase == "coronation" then
        release(slot)
        timed(waveModel("H018_Coronation"), x, y, 1.38, r/380)
        sfx(SFX.cataclysm, x, y, .08)
    end
end

function Director.playWaveStep(evt)
    local x, y, phase = evt.tx, evt.ty, evt.phase
    if phase == "feast" then
        floatText("夜宴", x, y, "ff7397")
    elseif evt.heroId == "H018" then
        remiStep(evt)
    elseif phase == "chimes" then
        floatText("三响铃", x, y, "ffdd82")
    elseif evt.heroId == "H017" then
        if phase == "place" then
            anchor(evt, "H017_Familiar", 1)
            timed(waveModel("H017_Foxfire"), x, y, .86, evt.radius/210)
            sfx(SFX.fireLaunch, x, y, .06)
        elseif phase == "clear" or phase == "fox_clear" then
            anchor(evt)
        elseif phase == "festival" then
            -- 三拍共用地裂和气浪，第二拍从第一拍灯芯停留的位置收束。
            local scale = evt.radius/330
            timed(waveModel("H017_Festival"), x, y, .86, scale)
            if evt.step == 3 then
                timed(waveModel("H017_NineTails"), x, y, .99, scale)
                sfx(SFX.cataclysm, x, y, .08)
            else
                local accent = evt.step == 1 and "H017_Lanterns" or "H017_Converge"
                timed(waveModel(accent), x, y, .83, scale)
                sfx(SFX.fireLaunch, x, y, .05)
            end
        elseif phase == "stride" or phase == "gather" then
            if phase == "gather" then
                anchor(evt)
                timed(waveModel("H017_Knot"), x, y, .86, evt.radius/235)
            end
            if evt.fromX then
                local ax, ay = evt.fromX, evt.fromY
                local name = phase == "stride" and "H017_Stride" or "H017_Recall"
                pathFx(waveModel(name), ax, ay, angleDeg(ax, ay, x, y),
                    math.sqrt((x-ax)^2 + (y-ay)^2), evt.halfWidth, {length=600, duration=.64})
            end
            sfx(SFX.slice, x, y, .06)
        end
    elseif phase == "rekindle" then
        timed(waveModel("H016_Rekindle"), x, y, .96, 1)
        floatText("不灭之焰", x, y, "ffcb63")
    elseif evt.heroId == "H016" then
        kotoriStep(evt)
    elseif phase == "clear" or phase == "wing_clear" or phase == "lamp_clear" then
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
    if heroId == "H017" then
        if opts and opts.combo then floatText(opts.combo.name, opts.combo.x, opts.combo.y, "ffd581") end
        return
    end
    if heroId == "H018" or heroId == "H016" or (hero and hero.reservedSkills) then return end
    opts = opts or {}
    local caster = opts.caster
    local model = signatures[heroId]
    -- 起手时短暂勾出至多三个存活目标，环绕脚下，不与敌方红圈或头顶血条争位。
    if sparks[heroId] and opts.highlights then
        for i = 1, math.min(3, #opts.highlights) do
            onUnit(sparks[heroId], opts.highlights[i], "origin", heroId == "H007" and .57 or .78, { core = true, scale = 1.35 })
        end
    end
    local hit = opts.combo
    if model and hit then
        if not (heroId == "H008" and opts.giantSword) then
            timed(model, hit.x, hit.y, 0.84, { scale = heroId == "H007" and .76 or 1.18, yawDeg = opts.castYaw or 0 })
        end
        floatText("|cffffdf91" .. hit.name .. " ×" .. hit.count .. "|r", hit.x, hit.y, "ffdf91")
    elseif model and slot == "r" and heroId == "H010" then
        timed(model, tx, ty, 0.84, { scale = 1.62, yawDeg = opts.castYaw or 0 })
    elseif model and (heroId == "H009" or heroId == "H010") and (slot == "e" or slot == "d") then
        local x, y = getUnitXY(caster, tx, ty)
        timed(model, x, y, 0.84, 0.94)
    end
    if heroId == "H013" or heroId == "H014" or heroId == "H015" then
        playWaveHero(heroId, slot, tx, ty, opts)
    elseif heroId == "H011" then
        playJinhsi(slot, tx, ty, opts)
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
