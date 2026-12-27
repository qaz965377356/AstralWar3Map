---[L3] 《碎渊高塔》英雄多段技能特效与音效导演
---友方技能使用专属纹样，红色危险圈只供敌方预警。
---所有定时器和附着光环均统一托管并在 clearAll()/局终时零泄漏清理。
local Bridge = require "bridge.engine_bridge"
local Match = require "core.match_state"
local Balance = require "config.spire_balance_cfg"

local CourtSound = require "modules.spire_sound"
local Surface = require "modules.spire_surface"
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
    asInfall      = [[astral\models\AstralInfall.mdx]],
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
    transform   = [[Abilities\Spells\Human\FlameStrike\FlameStrikeBirth1.wav]],
    dragonRoar  = [[Units\Creeps\BlackDragon\BlackDragonAttack1.wav]],
    fireHit     = [[Abilities\Weapons\FireBallMissile\FireBallMissileDeath.wav]],
    arrowHit    = [[Abilities\Weapons\SearingArrow\SearingArrowTarget1.wav]],
}

local _timers = {}
local _handles = {}
local _omens = {}
local _anchors = {}
local _rainCourt = {}
local _rain = {}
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

-- 一次性动作在命中后留出收势。只延长特效回收时间，不参与技能计时。
-- 对应 docs/py/relic_forms.cjs 的 Birth 末帧，另留 20ms。
local tailSeconds = {
    [ [[warlord\forge\SunRend.mdx]] ] = 0.900,
    [ [[warlord\forge\Earthfall.mdx]] ] = 1.080,
    [ [[warlord\forge\BloodNova.mdx]] ] = 0.710,
    [ [[warlord\forge\SkyRuin.mdx]] ] = 1.790,
    [ [[ranger\models\KestrelRime.mdx]] ] = 0.788,
    [ [[founders\vfx\Sunfall.mdx]] ] = 0.868,
    [ [[swordimmortal\models\LotusStorm.mdx]] ] = 0.904,
    [ [[swordimmortal\models\LotusVerdict.mdx]] ] = 1.290,
    [ [[jinhsi\models\TidalCut.mdx]] ] = 0.805,
    [ [[jinhsi\models\JadeAscent.mdx]] ] = 1.330,
    [ [[jinhsi\models\SunBloom.mdx]] ] = 0.882,
    [ [[jinhsi\models\Yearburst.mdx]] ] = 1.080,
    [ [[shunguang\models\PetalCut.mdx]] ] = 0.995,
    [ [[shunguang\models\CrossingEchoes.mdx]] ] = 1.030,
    [ [[wave\vfx\WingArc.mdx]] ] = 0.710,
    [ [[wave\vfx\LampMark.mdx]] ] = 0.826,
    [ [[wave\vfx\H015_VenomClaw.mdx]] ] = 1.075,
    [ [[wave\vfx\H015_WindHit.mdx]] ] = 0.751,
    [ [[wave\vfx\H015_FangBreak.mdx]] ] = 1.670,
    [ [[wave\vfx\H016_Axe.mdx]] ] = 0.965,
    [ [[wave\vfx\H016_Crater.mdx]] ] = 1.240,
    [ [[wave\vfx\H016_Sunfire.mdx]] ] = 1.070,
    [ [[wave\vfx\H017_Foxfire.mdx]] ] = 1.140,
    [ [[wave\vfx\H017_Knot.mdx]] ] = 1.110,
    [ [[wave\vfx\H017_NineTails.mdx]] ] = 1.500,
    [ [[wave\vfx\H018_Vesper.mdx]] ] = 1.380,
    [ [[wave\vfx\H018_Briar.mdx]] ] = 1.190,
    [ [[wave\vfx\H018_Coronation.mdx]] ] = 1.860,
    [ [[wave\vfx\H019_Nova.mdx]] ] = 1.150,
    [ [[wave\vfx\H019_Judgement.mdx]] ] = 2.100,
    [ [[jinhsi\models\JadeHerald.mdx]] ] = 1.145,
    [ [[jinhsi\models\Yearfall.mdx]] ] = 1.160,
    [ [[ranger\models\KestrelSunfall.mdx]] ] = 0.828,
}

local function timed(path, x, y, dur, scaleOrOpts, isCore)
    if not Bridge.Effect then return end
    if type(Bridge.Effect.timed) == "function" then
        Bridge.Effect.timed(path, x, y, math.max(dur or .8, tailSeconds[path] or 0), scaleOrOpts, { core = (isCore ~= false) })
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

local function sfx(path, x, y, cd, volume)
    if Bridge.PlaySoundAt then
        pcall(Bridge.PlaySoundAt, path, x, y, 70, cd or 0.06, {volume = volume or 70})
    end
end

-- 短音随动作事件播放，按文件分别节流。延迟命中只在实际到点时发声。
local function skillSound(cue, x, y, volume)
    if Bridge.PlaySoundAt then
        pcall(Bridge.PlaySoundAt, [[resource\SkillAudio\]] .. cue .. ".wav",
            x, y, 70, .08, {volume = volume or 89})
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
    _rainCourt = {}
    _rain = {}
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
    skillSound("H008_Verdict", tx, ty, 88)
    CourtSound.cue("Tilebreak",tx,ty,73,.78)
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
        CourtSound.cue("Sever",evt.x,evt.y,65,.81)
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
            skillSound("H008_Q", tx, ty)
        else
            timed(VFX.lotusSlash,tx,ty,.66,{scale=(opts.actualRadius or 320)/320,yawDeg=yaw},true)
            skillSound("H008_Q", tx, ty)
        end
    elseif slot == "w" then
        local path = opts.twin and VFX.lotusTwin or opts.element == "fire" and VFX.lotusEmber or VFX.lotusStorm
        timed(path,tx,ty,.69,{scale=(opts.actualRadius or 300)/300,yawDeg=yaw},true)
        skillSound("H008_W", tx, ty)
    elseif slot == "e" then
        onUnit(VFX.lotusGuard,caster,"origin",Balance.heroes.H008.skills.e.dur,{core=true})
        skillSound("H008_E", hx, hy)
    elseif slot == "r" then
        timed(VFX.lotusCourt,tx,ty,.6,{scale=(opts.actualRadius or 430)/430,yawDeg=0},true)
        skillSound("H008_R", tx, ty, 102)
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
        skillSound("H001_Q", tx, ty)
        CourtSound.cue("Sever",tx,ty,52,.85,.26)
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
        skillSound("H001_W", tx, ty)
        timed(forge("Earthfall"), tx, ty, .78, {yawDeg=deg, scale=size})
        timed(forge(opts.pulled and "Grasp" or "Rupture"), tx, ty, .45, size)
    elseif slot == "e" then
        skillSound("H001_E", hx, hy)
        onUnit(forge("BloodAegis"), caster, "origin", 1.17, {core=true})
        if opts.actualRadius then
            timed(forge("BloodNova"), hx, hy, .50, opts.actualRadius/320)
        end
    elseif slot == "r" then
        -- 圆形单次命中。剑格沿世界 X 轴展开，朝南的战场镜头也能看清两翼。
        skillSound("H001_R", tx, ty, 83)
        CourtSound.cue("Quake",tx,ty,89,.93)
        timed(forge("SkyRuin"), tx, ty, 1.40, {yawDeg=-90, scale=(opts.actualRadius or 380)/380})
    end
end

-- ============================================================================
-- 3. 炽焰龙裔·赤龙骑士 (H005)
-- ============================================================================
-- 陨石在下一次判定前就进入视野。只把特效句柄交给导演，计时和选敌都在玩法模块。
local function clearFireRain(unit)
    local index = _rain[unit]
    if not index then return end
    _rain[unit] = nil
    safeDestroy(index.field)
    for i = 2, index.count do safeDestroy(index[i]) end
end

local function fireRain(evt)
    local unit, step = evt.unit, evt.step
    if evt.phase == "inferno_clear" then clearFireRain(unit); return end
    local x, y, radius, dragon = evt.tx, evt.ty, evt.radius, evt.dragonForm
    local dir = dragon and -1 or 1
    local function site(i)
        local angle = dir * (i*137.5 - 51)
        local dist = i == 1 and 0 or i == evt.count and .23 or (.52 + .13*math.sin(i*1.36))
        local ox, oy = polar(x, y, radius * dist, angle)
        return ox, oy, angle
    end
    local function spawn(name, px, py, opts)
        if not (Bridge.Effect and Bridge.Effect.create) then return end
        local h = Bridge.Effect.create(founder(name), px, py, opts)
        if h then _handles[h] = nextSeq() end
        return h
    end
    if step == 1 then
        clearFireRain(unit)
        _rain[unit] = {count=evt.count, field=spawn("CinderField", x, y,
            Surface.options(x, y, radius, 440, {yawDeg=dragon and 42 or 0, core=true}))}
    end
    local index = _rain[unit]
    if not index then return end -- 清场或导演已重置
    local function launch(i)
        if i > evt.count then return end
        local phases = Balance.heroes.H005.skills.r.phases
        local delay = phases[i].time - phases[step].time
        local ox, oy, angle = site(i)
        local k = (i == evt.count and 1.45 or .92) * (dragon and 1.12 or 1)
        index[i] = spawn("Molten", ox, oy, {scale=k, yawDeg=angle, speed=.50/delay, core=false})
    end
    safeDestroy(index[step])
    index[step] = nil
    if step == 1 then launch(2) end
    launch(step+2)
    local ox, oy, yaw = site(step)
    if step == 1 or step == evt.count then
        local k = step == 1 and 1.03 or 1.26
        timed(founder("Caldera"), ox, oy, .84, {scale=k,yawDeg=yaw})
        if step == evt.count then
            CourtSound.cue("Caldera", ox, oy, 93, dragon and .89 or 1)
            if dragon then timed(founder("Unfurl"), ox, oy, .90, {scale=1.17,yawDeg=yaw}) end
        end
    else
        timed(founder("Spall"), ox, oy, .62, {scale=dragon and 1.06 or .93, yawDeg=yaw})
        CourtSound.cue(step%2 == 0 and "StoneA" or "StoneB", ox, oy, 66, .9 + .04 * step)
    end
end

local function playDragonKnight(caster, slot, tx, ty, opts)
    opts = opts or {}
    local hx, hy = getUnitXY(caster, tx, ty)
    local deg = resolveVisualYaw(caster, hx, hy, tx, ty, opts)
    local isDragon = opts.dragonForm == true

    if slot == "d" then
        skillSound(isDragon and "H005_D" or "H005_Human", hx, hy, isDragon and 99 or 82)
        if isDragon then
            timed(founder("Unfurl"), hx, hy, .80, {yawDeg = deg})
        else
            onUnit(founder("Scales"), caster, "origin", .78)
        end
        floatText(isDragon and "|cffff5522真龙降临！|r" or "|cffffcc66重归人躯|r", hx, hy, "ff5522")
    elseif slot == "q" then
        if isDragon then
            skillSound("H005_Breath", hx, hy, 95)
            deg = opts.castYaw or deg
            local reach = opts.actualReach or 750
            pathFx(founder("Breath"), hx, hy, deg, reach, opts.actualHalfW or 335,
                {length = 750, width = 335, duration = .66})
            onUnit(founder("Kindle"), caster, "weapon", .30)
        else
            skillSound("H005_Q", tx, ty)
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
            skillSound("H005_W", tx, ty)
            -- 龙形 W 单次范围命中，三道石刺在同一帧破土，尾焰按角度错开。
            for k = 1, 3 do
                local ox, oy = polar(tx, ty, (opts.actualRadius or 310) * .49, deg + (k - 1) * 120)
                timed(founder("Spall"), ox, oy, .62, {yawDeg=deg+k*120, scale=.72+k*.05}, k==1)
            end
        else
            skillSound("H005_W", hx, hy)
            timed(founder("Spines"), hx, hy, .55, {yawDeg = deg})
        end
    elseif slot == "e" then
        skillSound("H005_E", hx, hy)
        onUnit(founder("Scales"), caster, "origin", .78)
        timed(founder("EmberSeal"), hx, hy, .60, (opts.actualRadius or 380) / 185)
    elseif slot == "r" then
        skillSound("H005_R", tx, ty, 102)
        -- 后续音画只响应真实落点，击中空地也保留收势。
        floatText("|cffffaa41炽焰天灾|r", tx, ty, "ffad51")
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
        skillSound("H007_Q", hx, hy)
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
                skillSound("H007_W", tx, ty, 68)
                timed(VFX.rgVolley, tx, ty, .63, {scale = (opts.actualRadius or 340)/300, yawDeg = wi * 41})
            end)
        end
    elseif slot == "e" then
        skillSound("H007_E", hx, hy)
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
        skillSound("H007_R",tx,ty,79)
        local radius=opts.actualRadius or 420
        timed(founder("Sunfall"),tx,ty,.87,Surface.options(tx,ty,radius,185))
        -- The embedded sun-arrow is the one damaging strike. Five trailing
        -- flights share its bearing and leave staggered marks, without new hits.
        timed([[starcourt\vfx\Highwind.mdx]],tx,ty,2.02,{yawDeg=deg,scale=radius/420})
        floatText("|cff99ddff星陨万箭！|r",tx,ty,"99ddff")
        CourtSound.cue("Volley",tx,ty,81,.83)
        after(.38,function() CourtSound.cue("Volley",tx,ty,67,1.10) end)
        after(.79,function() CourtSound.cue("Volley",tx,ty,63,1.25) end)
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
        skillSound("H004_Q", tx, ty)
        local yaw = resolveVisualYaw(caster, hx, hy, tx, ty, opts)
        local scale = (opts.actualRadius or 290) / 185
        timed(founder("BashAegisSeal"), tx, ty, .60, jadePlane(tx, ty, jadeGround(tx, ty), scale))
        timed(founder("SunCrash"), tx, ty, .70, { scale = scale, yawDeg = yaw })
        onUnit(founder("Glint"), caster, "weapon", .30)
        for _, u in ipairs(opts.stunned or {}) do
            onUnit(founder("Daze"), u, "origin", .78)
        end
    elseif slot == "w" then
        skillSound("H004_W", hx, hy)
        timed(founder("AegisSeal"), hx, hy, .60, jadePlane(hx, hy, jadeGround(hx, hy), (opts.actualRadius or 340) / 185))
        onUnit(founder("Bulwark"), caster, "origin", .78)
        for _, u in ipairs(opts.healedAllies or {}) do
            onUnit(founder("Mend"), u, "origin", .78)
        end
    elseif slot == "e" then
        skillSound("H004_E", tx, ty)
        local scale = (opts.actualRadius or 420) / 185
        timed(founder("AegisRend"), tx, ty, .60, jadePlane(tx, ty, jadeGround(tx, ty), scale))
        timed(founder("SunShatter"), tx, ty, .72, scale)
    elseif slot == "r" then
        local size=(opts.actualRadius or 560)/560
        skillSound("H004_R",hx,hy,74)
        onUnit(founder("Bulwark"),caster,"origin",.78)
        -- The ring marks the one actual hit. The following shield sequence
        -- is the defence being raised, followed by a crest on the bearer.
        timed(founder("Edict1"),hx,hy,.66,jadePlane(hx,hy,jadeGround(hx,hy),560*size/185))
        timed([[starcourt\vfx\Rampart.mdx]],hx,hy,2.25,{scale=size,z=jadeGround(hx,hy)+12})
        timed(founder("SunMantle"),hx,hy,2.16,.58*size)
        CourtSound.cue("Guard",hx,hy,85,.81)
        after(.24,function() CourtSound.cue("Guard",hx,hy,65,1.01) end)
        after(.48,function() CourtSound.cue("Guard",hx,hy,61,1.18) end)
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
        skillSound("H009_Q", hx, hy)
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
        skillSound("H009_W", tx, ty)
        -- W 命中即牵引，外缘半径 196 随判定缩放。收束后接原有星印，E 仍用瞬步环。
        timed(VFX.asInfall, tx, ty, 0.95, (opts.actualRadius or 320) / 196)
        after(0.42, function()
            skillSound("H009_Seal", tx, ty)
            timed(VFX.prismSeal, tx, ty, 0.86, (opts.actualRadius or 320) / 185)
        end)
    elseif slot == "e" then
        skillSound("H009_E", tx, ty)
        local fx0, fy0 = opts.fromX, opts.fromY
        if fx0 ~= nil and fy0 ~= nil then
            local bdx, bdy = (tx or fx0) - fx0, (ty or fy0) - fy0
            local bdist = math.sqrt(bdx * bdx + bdy * bdy)
            if bdist > 35 then
                local byaw = angleDeg(fx0, fy0, tx, ty)
                -- 起点残留光翼星环 + 沿位移方向拉伸的光轨残影
                timed(VFX.asRing, fx0, fy0, 0.55, 0.75, false)
                local dz=terZ(fx0,fy0)-terZ(tx,ty)
                timed(VFX.asLance, fx0, fy0, 0.48, {
                    scaleX=math.sqrt(bdist*bdist+dz*dz)/555,
                    scaleY=.68, scaleZ=.68,
                    yawDeg=byaw, pitchDeg=math.deg(math.atan(dz,bdist)),
                    z=terZ(fx0,fy0)+68, pathEnd={tx,ty,terZ(tx,ty)+68},
                }, false)
            end
        end
        if opts.actualRadius then timed(VFX.prismSeal, tx, ty, 0.86, opts.actualRadius/185) end
        timed(VFX.asRing, tx, ty, 0.72, 1.05)
        onUnit(VFX.divineShield, caster, "origin", 3.2)
        floatText("|cff7ceeff光翼瞬步！|r", tx, ty, "7ceeff")
    elseif slot == "r" then
        -- 保留冠冕发射的短促响声。长音轨和终段吸气由升空状态回收。
        skillSound("H009_R", hx, hy, 57)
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
    local function waterJet(x,y,angle,reach,w,h,life,core)
        local ex,ey = polar(x,y,reach,angle)
        local z,ez = terZ(x,y)+52,terZ(ex,ey)+52
        local dz = z-ez
        timed(VFX.dfJet, x, y, life, {
            scaleX=math.sqrt(reach*reach+dz*dz)/620, scaleY=w, scaleZ=h, yawDeg=angle,
            pitchDeg=math.deg(math.atan(dz,reach)), pathEnd={ex,ey,ez}, z=z,
        },core)
    end
    local yaw = resolveVisualYaw(caster, hx, hy, tx, ty, opts)
    if slot == "q" then
        local qReach = opts.actualReach or 720
        local qHalfW = opts.actualHalfW or 145
        pathFx(VFX.tidePath, hx, hy, yaw, qReach, qHalfW)
        local widthScale = math.max(1.40, qHalfW / 64.0)
        skillSound("H010_Q", hx, hy)
        waterJet(hx,hy,yaw,qReach,widthScale,.88*widthScale,.82,true)
        if opts.parallelQ then
            for _,off in ipairs({-22,22}) do
                pathFx(VFX.tidePath, hx, hy, yaw+off, qReach, qHalfW)
                waterJet(hx,hy,yaw+off,qReach,.90*widthScale,.80*widthScale,.64,true)
            end
        end
        for _, link in ipairs(opts.links or {}) do
            timed(VFX.dfSplash, link[3], link[4], 0.55, 0.52)
        end
        local mx, my = polar(hx, hy, qReach, yaw)
        timed(VFX.dfSplash, mx, my, 0.62, math.max(0.92, qHalfW / 115.0), true)
    elseif slot == "w" then
        local wRad = opts.actualRadius or 330
        skillSound("H010_W", tx, ty)
        -- W 独立的 1320 ms Birth 在 420 ms 喷发。R 仍用持续旋转的召唤阵。
        timed(VFX.dfMaelstrom, tx, ty, 1.37, wRad / 190.0, true)
        after(0.42, function()
            skillSound("H010_Surge", tx, ty)
        end)
    elseif slot == "e" then
        local eRad = opts.actualRadius or 180
        skillSound("H010_E", tx, ty)
        local fx0, fy0 = opts.fromX, opts.fromY
        if fx0 ~= nil and fy0 ~= nil then
            local bdx, bdy = (tx or fx0) - fx0, (ty or fy0) - fy0
            local bdist = math.sqrt(bdx * bdx + bdy * bdy)
            if bdist > 35 then
                local byaw = angleDeg(fx0, fy0, tx, ty)
                timed(VFX.dfSplash, fx0, fy0, 0.58, 0.88, true)
                waterJet(fx0,fy0,byaw,bdist,.72,.72,.52,false)
            end
        end
        timed(VFX.tideSeal, tx, ty, 0.86, eRad / 185)
        timed(VFX.dfSplash, tx, ty, 0.55, 0.68, true)
        floatText("|cff56d4ff鲸尾潜跃！|r", tx, ty, "56d4ff")
    elseif slot == "r" then
        local rRad = opts.actualRadius or 450
        skillSound("H010_R", hx, hy, 102)
        if Bridge.Player and type(Bridge.Player.shakeAll) == "function" then
            pcall(Bridge.Player.shakeAll, 11, 14, 0.36)
        end
        -- 大招已有吞吸涡和每一波的潮冠，保留中心区域给受击单位。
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
        skillSound("H011_Q", x, y)
    elseif slot == "w" then
        timed([[jinhsi\models\JadeDial.mdx]], x,y,.98,jadePlane(x,y,ground,345/455))
        timed([[jinhsi\models\JadeAscent.mdx]], x,y,.87,{z=ground, yawDeg=yaw})
        skillSound("H011_W", x, y)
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
        skillSound("H011_E", x, y)
    elseif slot == "r" then
        timed([[jinhsi\models\JadeDial.mdx]], x,y,.98,jadePlane(x,y,ground))
        timed([[jinhsi\models\Yearfall.mdx]], x,y,.94,{z=ground,yawDeg=yaw})
        skillSound("H011_R", x, y, 102)
    end
end

-- 落地冲击由实际结算帧触发，空挥不播命中音。
function Director.playSwordFieldStep(evt)
    if evt.heroId == "H011" then
        skillSound("H011_Impact", evt.tx, evt.ty, 103)
        timed([[jinhsi\models\Yearburst.mdx]], evt.tx,evt.ty,.70,jadePlane(evt.tx,evt.ty,jadeGround(evt.tx,evt.ty)))
    end
    local verdict = evt.heroId == "H012" and evt.slot == "r" and evt.final
    if verdict then skillSound("H012_Verdict", evt.tx, evt.ty, 101) end
    if evt.hits == 0 then return end
    if evt.final and evt.realmFinish then
        timed([[shunguang\models\EchoFlash.mdx]], evt.tx, evt.ty, .58, 1.35)
    end
    local path = evt.slot == "e" and SFX.cleave or (evt.final and SFX.slam or SFX.slice)
    -- 斩击落地和敌人受击分开处理。空放只听到前一层。
    sfx(path, evt.tx, evt.ty, 0.05, (verdict or evt.heroId == "H011") and 36 or 70)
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
        skillSound(slot == "q" and "H012_Q" or "H012_W", x, y)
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
        skillSound("H012_E", x, y)
    elseif slot == "r" then
        if opts.realmFinish then floatText("斩妄开天", x, y, "ffd0f5") end
        at([[shunguang\models\MirrorVerdict.mdx]], 1.93, 465)
        skillSound("H012_R", x, y, 102)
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
    local fx = Bridge.Effect.create(waveModel(name), evt.tx, evt.ty, {
        scale = scale, yawDeg = evt.yaw and math.deg(evt.yaw) or 0
    })
    if fx then
        _handles[fx] = nextSeq()
        _anchors[unit] = fx
    end
end

local function wingPath(ax, ay, bx, by, width, name)
    local path = name or "WingPath"
    local span = path == "WingLock" and .20 or (path == "WingReturn" and .70 or .64)
    pathFx(waveModel(path), ax, ay, angleDeg(ax, ay, bx, by),
        math.sqrt((bx-ax)^2+(by-ay)^2), width, {length=600, duration=span})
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
        skillSound(slam and "H016_W" or "H016_R", x, y)
    elseif slot == "q" then
        timed(fx("Axe"), x, y, .66, {yawDeg=yaw})
        skillSound("H016_Q", x, y)
        if ev.combo then
            local p = ev.combo
            groundBurst(p.x, p.y, .51)
            floatText("爆芯 ×" .. p.count, p.x, p.y, "ffaf52")
            sfx(SFX.fireHit, p.x, p.y, .05)
        end
    elseif slot == "w" then
        release("w")
        groundBurst(ev.tx, ev.ty, 1)
        skillSound("H016_Land", ev.tx, ev.ty)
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
        skillSound(heavy and "H016_Sun" or "H016_E", x, y, heavy and 103 or 76)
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
        skillSound(slot == "r" and "H018_R" or "H018_E", x, y)
        if slot == "r" then hold("Eclipse", 380) end
    elseif phase == "vesper" then
        timed(waveModel("H018_Vesper"), x, y, 1.10, r/245)
        if slot == "q" then skillSound("H018_Q", x, y) end
    elseif phase == "flight" then
        local ax, ay = evt.fromX, evt.fromY
        pathFx(waveModel("H018_CrimsonStep"), ax, ay, angleDeg(ax, ay, x, y),
            math.sqrt((x-ax)^2+(y-ay)^2), evt.halfWidth, {length=600, duration=.70})
        skillSound("H018_W", x, y)
    elseif phase == "briar" then
        release(slot)
        timed(waveModel("H018_Briar"), x, y, .90, r/270)
        skillSound("H018_Briar", x, y)
    elseif phase == "impact" and evt.combo then
        floatText(evt.combo.name, evt.combo.x, evt.combo.y, "ff9aab")
    elseif phase == "coronation" then
        release(slot)
        timed(waveModel("H018_Coronation"), x, y, 1.38, r/380)
        skillSound("H018_Crown", x, y, 102)
    end
end

-- 星痕落点预兆按单位与槽位独立持有；E/R 同时施放时互不回收对方的预警。
local function sereaStep(evt)
    local u, slot, phase = evt.unit, evt.slot, evt.phase
    local x, y, r = evt.tx, evt.ty, evt.radius
    local hw = evt.halfWidth or 90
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
    elseif phase == "lance" then
        local ax, ay, reach = evt.fromX, evt.fromY, evt.reach or 680
        pathFx(waveModel("H019_Lance"), ax, ay, angleDeg(ax, ay, x, y), reach, hw,
            { length = 680, width = 100, duration = .58, height = 1 })
        skillSound("H019_Q", ax, ay)
    elseif phase == "return" then
        local ax, ay = evt.fromX, evt.fromY
        local reach = math.sqrt((x - ax)^2 + (y - ay)^2)
        pathFx(waveModel("H019_Return"), ax, ay, angleDeg(ax, ay, x, y), reach, hw,
            { length = 680, width = 100, duration = .54, height = 1 })
        skillSound("H019_Return", x, y, 93)
    elseif phase == "flight" then
        local ax, ay = evt.fromX, evt.fromY
        local reach = math.sqrt((x - ax)^2 + (y - ay)^2)
        pathFx(waveModel("H019_WingCut"), ax, ay, angleDeg(ax, ay, x, y), reach, hw,
            { length = 480, width = 100, duration = .64, height = 1 })
        skillSound("H019_W", x, y)
    elseif phase == "omen" then
        release(slot)
        _omens[u] = _omens[u] or {}
        local group = {}
        _omens[u][slot] = group
        if Bridge.Effect and Bridge.Effect.create then
            -- 剑身与其足下的 420 码预警同模，E/R 两槽各自持有一个句柄。
            local verdict = slot == "r"
            local base = verdict and 420 or 260
            local model = verdict and [[starcourt\vfx\DawnBlade.mdx]] or waveModel("H019_Omen")
            local fx = Bridge.Effect.create(model, x, y, {scale=(r or base)/base, z=jadeGround(x,y), core=true})
            if fx then
                group[#group + 1] = fx
                _handles[fx] = nextSeq()
            end
        end
        skillSound(slot == "r" and "H019_R" or "H019_E", x, y, slot == "r" and 101 or 86)
    elseif phase == "impact" then
        release(slot)
        timed(waveModel("H019_Nova"), x, y, .84, (r or 260) / 260)
        skillSound("H019_Nova", x, y)
        if evt.combo then floatText(evt.combo.name, evt.combo.x, evt.combo.y, "9fe8ff") end
    elseif phase == "judgement" then
        release(slot)
        timed(waveModel("H019_Judgement"), x, y, 1.48, (r or 420) / 420)
        skillSound("H019_Judgement", x, y, 104)
        if Bridge.Player and Bridge.Player.shakeAll then Bridge.Player.shakeAll(6, 10, .2) end
    end
end

-- 听澜的伞、镜和月门有各自的归属。一个人接雨、切房或死亡时，
-- 不提前撤掉其他施法者的模型。所有命中和格挡都由技能模块决定。
local function rainModel(name)
    return [[rain\vfx\]] .. name .. ".mdx"
end

local function rainStep(evt)
    local unit, phase = evt.unit, evt.phase
    local x, y = evt.tx, evt.ty
    local ux, uy = getUnitXY(unit, x, y)
    local list = _rainCourt[unit]
    local function release(key)
        if not list or not list[key] then return end
        local owned = list[key]
        list[key] = nil
        if owned.timer then
            _timers[owned.timer] = nil
            if owned.timer.cancel then owned.timer.cancel() end
        end
        safeDestroy(owned.fx)
        if not next(list) then _rainCourt[unit] = nil end
    end
    local function hold(key, name, px, py, opts, duration)
        release(key)
        local fx
        if not Bridge.Effect then return end
        if opts == "origin" and Bridge.Effect.attach then
            fx = Bridge.Effect.attach(rainModel(name),unit,"origin",{core=true})
        elseif Bridge.Effect.create then
            fx = Bridge.Effect.create(rainModel(name),px,py,type(opts)=="table" and opts or {core=true})
        end
        if not fx then return end
        list = list or {}
        _rainCourt[unit] = list
        local owned = {fx=fx}
        list[key]=owned
        _handles[fx]=nextSeq()
        if duration and Bridge.Timer and Bridge.Timer.after then
            owned.timer=Bridge.Timer.after(duration,function()
                _timers[owned.timer]=nil
                owned.timer=nil
                if _rainCourt[unit]==list and list[key]==owned then release(key) end
            end)
            if owned.timer then _timers[owned.timer]=nextSeq() end
        end
    end
    -- Keep the floor continuous on slopes. The gate and the fish remain
    -- upright. Roof and pillar bases stand in the back third of the pool.
    local function plane(scale)
        local opts=jadePlane(x,y,jadeGround(x,y)+2,scale)
        opts.core=true
        return opts
    end
    local function close()
        for _,key in ipairs({"water","gate","fish","drop","pearl","ring1","ring2","bloom"}) do release(key) end
    end
    if phase=="clear" then
        close()
        release("guard")
        release("mirror")
        return
    end
    if phase=="cut" then
        pathFx(rainModel(evt.echo and "Refraction" or "Shear"),evt.fromX,evt.fromY,math.deg(evt.yaw),
            evt.reach,evt.halfWidth,{length=640,width=134,duration=.76})
        skillSound(evt.echo and "H020_Cross" or "H020_Q",evt.fromX,evt.fromY,evt.echo and 72 or 88)
    elseif phase=="contact" then
        timed(rainModel(evt.twin and "Brocade" or "Nick"),x,y,evt.twin and .76 or .62,
            {scale=evt.twin and 1.05 or .78,yawDeg=math.deg(evt.yaw)})
        if evt.accent then skillSound(evt.twin and "H020_Twin" or "H020_Contact",x,y,evt.twin and 79 or 63) end
    elseif phase=="join" then
        floatText("合流 ×"..evt.combo.count,x,y,"9deae3")
    elseif phase=="step" then
        hold("mirror","Mirror",evt.fromX,evt.fromY,{yawDeg=math.deg(evt.yaw),scale=.89,core=true})
        pathFx(rainModel("Slip"),evt.fromX,evt.fromY,math.deg(evt.yaw),evt.reach,evt.halfWidth,
            {length=440,width=88,duration=.68})
        skillSound("H020_E",x,y,85)
    elseif phase=="reflect" or phase=="vanish" then
        release("mirror")
        timed(rainModel("Shatter"),x,y,.61,phase=="reflect" and 1 or .65)
    elseif phase=="guard" then
        hold("guard","Mantle",ux,uy,"origin")
        skillSound("H020_W",ux,uy,92)
    elseif phase=="parry" then
        release("guard")
        timed(rainModel(evt.perfect and "Reversal" or "OpenFan"),x,y,.80,plane(evt.radius/294))
        skillSound(evt.perfect and "H020_Parry" or "H020_Turn",x,y,evt.perfect and 86 or 70)
        if evt.perfect then floatText(evt.blocked and "伞反  Q 就绪" or "接雨  Q 就绪",x,y,"ffdb77") end
    elseif phase=="open" then
        close()
        local size=evt.radius/400
        hold("water","RainCourt",x,y,plane(size),3.08)
        hold("gate","MoonGate",x,y+116*size,{scale=size,core=true},3.04)
        hold("fish","Pilgrims",x,y,{scale=size,core=true},1.84)
        skillSound("H020_R",x,y,98)
    elseif phase=="tide" then
        hold(evt.second and "ring2" or "ring1","Ripple",x,y,plane(evt.radius/400),.60)
        if evt.second then skillSound("H020_Spring",x,y,61) end
    elseif phase=="pearl" then
        hold("pearl","Pearl",ux,uy,"origin")
        skillSound("H020_Signal",ux,uy,101)
    elseif phase=="crest" then
        release("pearl")
        hold("drop",evt.gold and "Aureate" or "Rainfall",x,y,{core=true},evt.gold and 1.045 or .91)
        skillSound(evt.gold and "H020_Breach" or "H020_Pearl",x,y,evt.gold and 91 or 79)
    elseif phase=="deluge" then
        hold("bloom",evt.gold and "Cloudbreak" or "Cascade",x,y,plane(evt.radius/400),1.14)
        skillSound(evt.gold and "H020_Gold" or "H020_Fall",x,y,evt.gold and 105 or 94)
    elseif phase=="close" then
        close()
    end
end

function Director.playWaveStep(evt)
    local x, y, phase = evt.tx, evt.ty, evt.phase
    if evt.heroId == "H005" and (phase == "impact" or phase == "inferno_clear") then
        fireRain(evt)
    elseif phase == "dew" then
        timed(rainModel("Dew"),x,y,.61,.91)
    elseif evt.heroId == "H020" then
        rainStep(evt)
    elseif phase == "feast" then
        floatText("夜宴", x, y, "ff7397")
    elseif evt.heroId == "H018" then
        remiStep(evt)
    elseif evt.heroId == "H019" then
        sereaStep(evt)
    elseif phase == "chimes" then
        floatText("三响铃", x, y, "ffdd82")
    elseif evt.heroId == "H017" then
        if phase == "place" then
            anchor(evt, "H017_Familiar", 1)
            timed(waveModel("H017_Foxfire"), x, y, .86, evt.radius/210)
            skillSound("H017_Q", x, y)
        elseif phase == "clear" or phase == "fox_clear" then
            anchor(evt)
        elseif phase == "festival" then
            -- 三拍共用地裂和气浪，第二拍从第一拍灯芯停留的位置收束。
            local scale = evt.radius/330
            timed(waveModel("H017_Festival"), x, y, .86, scale)
            if evt.step == 3 then
                timed(waveModel("H017_NineTails"), x, y, .99, scale)
                skillSound("H017_Finale", x, y, 102)
            else
                local accent = evt.step == 1 and "H017_Lanterns" or "H017_Converge"
                timed(waveModel(accent), x, y, .83, scale)
                skillSound(evt.step == 1 and "H017_R" or "H017_Gather", x, y)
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
            skillSound(phase == "stride" and "H017_W" or "H017_E", x, y)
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
        if evt.previousX and evt.slot == "e" then
            local px, py = evt.previousX, evt.previousY
            pathFx(waveModel("LampTransfer"), px, py, angleDeg(px, py, x, y),
                math.sqrt((x-px)^2 + (y-py)^2), 100, { length = 600, duration = .55 })
        end
        anchor(evt, "SoulLantern", .96)
    elseif phase == "recall" then
        wingPath(evt.fromX, evt.fromY, x, y, evt.halfWidth or 75, "WingReturn")
        CourtSound.cue("Recall", x, y, 70)
    elseif evt.heroId == "H013" then
        for i, p in ipairs(evt.points) do
            if phase == "gather" then
                timed(waveModel("WingEcho"), p.x, p.y, 1, { yawDeg = angleDeg(p.x, p.y, x, y), scale = 1.15 })
            else
                wingPath(p.x, p.y, x, y, evt.halfWidth, phase == "lock" and "WingLock" or "WingReturn")
            end
        end
        if phase == "lock" then
            CourtSound.cue("Draw", x, y, 77)
            timed(waveModel("WingSeal"), x, y, .20, Surface.options(x, y, evt.radius, 100))
        elseif phase == "impact" then
            timed(waveModel("WingHeart"), x, y, .79, evt.radius/100)
            CourtSound.cue("Recall", x, y, 93, .89)
        end
    elseif evt.heroId == "H014" then
        -- 一轮的预告和命中共用同一份锁定快照，不跟随 E 再次取位。
        for i = 0, 3 do
            pathFx(waveModel(phase == "lock" and "LampLock" or "LampPath"), x, y, math.deg(evt.yaw) + i*90,
                evt.radius, evt.halfWidth, { length = 600, duration = phase == "lock" and .20 or .64 })
        end
        if phase == "lock" then
            CourtSound.cue("Latch", x, y, 68, .94 + .04*(evt.step or 1))
        elseif phase == "impact" then
            if evt.combo then floatText(evt.combo.name, x, y, "ffd581") end
            if evt.slot == "r" and evt.step == 3 then timed(waveModel("LampBloom"), x, y, .95, .84) end
            CourtSound.cue("Tilebreak", x, y, evt.step == 3 and 80 or 61, 1.09 - .045*(evt.step or 1))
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
        if rupture and evt.points[1] then
            local p = evt.points[1]
            CourtSound.cue(final and "Bisect" or "Splinter",p.x,p.y,final and 89 or 59,
                final and .93 or .84+.12*evt.step)
        end
    end
end

local function playWaveHero(id, slot, tx, ty, opts)
    local x, y = opts.fromX or tx, opts.fromY or ty
    local yaw = resolveVisualYaw(opts.caster, x, y, tx, ty, opts)
    if opts.combo then floatText(opts.combo.name, opts.combo.x, opts.combo.y, "ffe697") end
    if id == "H013" then
        skillSound("H013_" .. slot:upper(), x, y)
        if slot == "q" then
            timed(waveModel("WingArc"), x, y, .42, {yawDeg = yaw})
        elseif slot == "w" then
            wingPath(x, y, tx, ty, opts.actualHalfW or 75)
        elseif slot == "e" then
            onUnit(waveModel("SoulWard"), opts.caster, "origin", 2.0, {core = true})
        end
    elseif id == "H014" then
        skillSound("H014_" .. slot:upper(), tx, ty)
        if slot == "q" or slot == "e" then
            timed(waveModel("LampMark"), tx, ty, .55, Surface.options(tx, ty, opts.actualRadius or 210, 100))
        end
    elseif slot == "q" then
        local fan = (opts.halfAngle or 55) > 55
        timed(fangModel(fan and "VenomFan" or "VenomClaw"), x, y, .84, {yawDeg = yaw})
        skillSound("H015_Q", x, y)
    elseif slot == "w" then
        pathFx(fangModel("LightWhip"), x, y, yaw, opts.actualReach or 680, 100, {length=680, duration=.96})
        skillSound("H015_W", x, y)
    elseif slot == "e" then
        local reach, half = opts.actualReach or 760, opts.halfAngle or 24
        -- 一次创建，MDX 骨骼在 500 ms 走完本地 +X；没有逐帧创建的碎片句柄。
        for i = -2, 2 do
            pathFx(fangModel(i == 0 and "WindScar" or "WindWing"), x, y, yaw + i*half*.4, reach, 100,
                {length=760, duration=1.05, height=1 - .15*math.abs(i)})
        end
        skillSound("H015_E", x, y)
    elseif slot == "r" then
        timed(fangModel("FangCut"), x, y, .82, {yawDeg = yaw})
        pathFx(fangModel("FangPath"), x, y, yaw, opts.actualReach or 650, opts.actualHalfW or 110,
            {length=600, duration=.89})
        skillSound("H015_R", x, y, 102)
    end
end

---按 heroId 分发多段特效与音效
function Director.playHeroSkill(heroId, slot, tx, ty, opts)
    local hero = Balance.heroes[heroId]
    if heroId == "H017" then
        if opts and opts.combo then floatText(opts.combo.name, opts.combo.x, opts.combo.y, "ffd581") end
        return
    end
    if heroId == "H020" or heroId == "H018" or heroId == "H019" or heroId == "H016" or (hero and hero.reservedSkills) then return end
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
