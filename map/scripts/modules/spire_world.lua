---[L3] 《碎渊高塔》实机世界交互与视觉表现接线层
---职责：
---  1. 原生 War3 技能命令卡（A005..A041）施法监听 -> 桥接 SpireSkills.cast 并播放 3D 特效与浮空文字
---  2. 房间北侧实体翼形传送门（Threshold.mdx）生成、主角走近 <= 165 码自动触发选门与销毁清理
---  3. Boss 房 9s 周期红圈预警（Danger.mdx -> 1.8s -> VfxShockwaveRing.mdx），通知 AI 伙伴闪避并校验存活/局终/距离扣血
---  4. 黑市营地三座实体模型（CommonWeaponShop / CommonPotionShop / CommonRelicAltar）装饰摆放与切房清理
---  5. 切房安全移镜、全图视野开启、星尘同步到玩家原生金币栏
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local EventBus = require "core.event_bus"
local Match = require "core.match_state"
local Damage = require "core.damage_pipeline"
local Balance = require "config.spire_balance_cfg"
local RoomsCfg = require "config.spire_rooms_cfg"
local SpireSkills = require "modules.spire_skills"
local AIPartner = require "modules.spire_ai_partner"
local VfxDirector = require "modules.spire_vfx_director"
local SkillAim = require "modules.spire_fang_aim"

local Surface = require "modules.spire_surface"
local Sound = require "modules.spire_sound"
local SpireWorld = {}

local VFX = {
    portalBeam   = [[starcourt\vfx\Threshold.mdx]],
    telegraph    = [[starcourt\vfx\Danger.mdx]],
    shockRing    = [[common\models\VfxShockwaveRing.mdx]],
    slashHeavy   = [[common\models\VfxSlashHeavyCleave.mdx]],
    slashCross   = [[common\models\VfxSlashCross.mdx]],
    fireBurst    = [[common\models\VfxSpellFireBurst.mdx]],
    frostNova    = [[common\models\VfxSpellFrostNova.mdx]],
    arcaneOrb    = [[common\models\VfxSpellArcaneOrb.mdx]],
    holyAura     = [[common\models\VfxSpellHolyAura.mdx]],
    weaponShop   = [[common\models\CommonWeaponShop.mdx]],
    potionShop   = [[common\models\CommonPotionShop.mdx]],
    relicAltar   = [[common\models\CommonRelicAltar.mdx]],
    -- 5 位首发英雄专属 3D 特效（均已导入 map/resource）
    wlCleave     = [[warlord\models\WarlordCleaveArc.mdx]],
    wlQuake      = [[warlord\models\WarlordQuakeRing.mdx]],
    wlBlood      = [[warlord\models\WarlordBloodAura.mdx]],
    wlUlt        = [[warlord\models\WarlordCataclysm.mdx]],
    dkBreath     = [[dragonknight\models\DragonBreathCone.mdx]],
    dkLance      = [[dragonknight\models\DragonLanceThrust.mdx]],
    dkDomain     = [[dragonknight\models\DragonDomainAura.mdx]],
    dkTransform  = [[dragonknight\models\DragonTransformBurst.mdx]],
    dkUlt        = [[dragonknight\models\DragonCataclysm.mdx]],
    rgPierce     = [[ranger\models\RangerPierceBeam.mdx]],
    rgVolley     = [[ranger\models\RangerFrostVolley.mdx]],
    rgTrap       = [[ranger\models\RangerGaleTrap.mdx]],
    rgUlt        = [[ranger\models\RangerStarfallRain.mdx]],
    asRing       = [[astral\models\AstralGravityRing.mdx]],
    asBolt       = [[astral\models\AstralBolt.mdx]],
}

local PORTAL_TRIGGER_RADIUS = 165.0
local BOSS_SHOCK_INTERVAL = 9.0
local BOSS_SHOCK_WARN_SEC = 1.8
local BOSS_SHOCK_RADIUS = 240.0

local _inited = false
local _abilToSlot = {} -- s2id(abil) -> { heroId, slot }
local _activePortals = {}   -- { { index, x, y, kind, label, fx }, ... }
local _roomProps = {}       -- 房间装饰特效句柄列表（商店建筑/祭坛等）
local _tempEffects = {}     -- 临时持久特效集合（key=fx, val=单调序号，切房按确定性顺序回收）
local _pendingTimers = {}   -- 待清理的定时器集合（key=timer, val=单调序号）
local _worldSeq = 0
local _fountains = {}
local _visitors = {}
local _travelReady = {}
local _worldTime = 0
-- 底面由 W3E 原生地砖承载。立体镶件各自以本地中心为锚，不依赖相机或地面 image。
local courtProps = {}
local scenery = Bridge.Scenery or Bridge.Effect
local function drawCourt(room)
    local function place(name, x, y, yaw, scale)
        local fx = scenery.create([[court\]] .. name .. ".mdx", x, y,
            {yawDeg=yaw, scale=scale or 1, core=true})
        if fx then courtProps[#courtProps+1] = fx end
    end
    place("Compass",room.cx,room.cy,0)
    for i = 1, #room.fountains do
        local f = room.fountains[i]
        local dx, dy = (f.x-room.cx)/2048, (f.y-room.cy)/2048
        local yaw = math.deg(math.atan(dy, dx)) - 90
        place("Causeway",room.cx+dx*1216,room.cy+dy*1216,yaw)
        place("Well_"..f.id,f.x,f.y,yaw)
        place("Gate_"..f.id,room.cx+dx*2880,room.cy+dy*2880,yaw,dy<0 and 0.65 or 0.88)
        -- 外沿按 896 码分段。四向顶点已经烘焙到世界朝向，避免再对大网格做矩阵旋转。
        for segment = 0,5 do
            local offset = (segment-2.5)*896
            place("Rim_"..f.id.."_"..segment,room.cx+dx*2560+dy*offset,room.cy+dy*2560-dx*offset,0)
        end
    end
    -- 四块星轨按世界朝向烘焙。星仪移到每座泉台后方的门槛，外半径不越过可走边界。
    for i,side in ipairs({"north", "east", "south", "west"}) do
        local sx, sy = i <= 2 and 1 or -1, (i == 1 or i == 4) and 1 or -1
        place("Orbit_"..side,room.cx+sx*1408,room.cy+sy*1408,0)
        local dx,dy = (sx-sy)/2,(sx+sy)/2
        place("Orrery",room.cx+dx*2688,room.cy+dy*2688,0,0.24)
    end
end

local function clearFountains()
    for i = 1, #_visitors do Bridge.Unit.remove(_visitors[i].unit) end
    _visitors = {}
    for i = 1, #courtProps do scenery.destroy(courtProps[i]) end
    courtProps = {}
    for i = 1, #_fountains do
        local rec = _fountains[i]
        Bridge.Unit.remove(rec.unit)
        if rec.tag and Bridge.Effect.destroyLabel then Bridge.Effect.destroyLabel(rec.tag) end
        if rec.fx then Bridge.Effect.destroy(rec.fx) end
    end
    _fountains, _travelReady = {}, {}
end

local function nextWorldSeq()
    _worldSeq = _worldSeq + 1
    return _worldSeq
end
local _revealedPids = {}    -- pid -> true（避免切房反复创建 fogmodifier 句柄）
local _bossShockElapsed = 0
local _onPortalEntered = nil

local function safeDestroyFx(fx)
    if fx ~= nil then
        _tempEffects[fx] = nil
        if Bridge.Effect and type(Bridge.Effect.destroy) == "function" then
            pcall(Bridge.Effect.destroy, fx)
        end
    end
end

local function createFxAt(modelPath, x, y, scale)
    if not Bridge.Effect then
        return nil
    end
    if type(Bridge.Effect.create) == "function" then
        local opts = type(scale) == "table" and scale or (scale and {scale=scale} or nil)
        return Bridge.Effect.create(modelPath, x, y, opts)
    end
    return nil
end

local function playBurstAt(modelPath, x, y, scale, duration)
    if not Bridge.Effect then
        return
    end
    if type(Bridge.Effect.timed) == "function" then
        Bridge.Effect.timed(modelPath, x, y, duration or 1.2, scale)
    elseif type(Bridge.Effect.burst) == "function" then
        Bridge.Effect.burst(modelPath, x, y, scale and { scale = scale } or nil)
    end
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

local function floatText(text, x, y, colorHex)
    if Bridge.Effect and type(Bridge.Effect.floatText) == "function" then
        local r, g, b = parseHexRgb(colorHex)
        Bridge.Effect.floatText(text, x, y, { r = r, g = g, b = b, lifespan = 1.4, fadepoint = 0.7 })
    end
end

local function buildAbilityMap()
    _abilToSlot = {}
    for i = 1, #Balance.heroOrder do
        local hid = Balance.heroOrder[i]
        local hcfg = Balance.heroes[hid]
        if hcfg and hcfg.skills then
            for _, slot in ipairs({ "q", "w", "e", "r", "d" }) do
                local sc = hcfg.skills[slot]
                if sc and sc.id then
                    _abilToSlot[Bridge.Util.s2id(sc.id)] = { heroId = hid, slot = slot }
                end
            end
        end
    end
    -- 赤龙骑士变身真龙 (H006) 后的 Q/W/E/R 技能同样桥接到 H005 对应槽位
    for _, slot in ipairs({"q","w","e","r"}) do
        local id = Balance.heroes.H005.skills[slot].dragonId
        _abilToSlot[Bridge.Util.s2id(id)] = { heroId = "H005", slot = slot, dragon = true }
    end
end

---根据英雄与技能槽播放 5 位首发英雄全套原版多段特效与音效
function SpireWorld.playSkillVfx(heroId, slot, x, y, opts)
    VfxDirector.playHeroSkill(heroId, slot, x, y, opts)
end

---清理全部当前房间的传送门光柱、常驻铭牌、商店建筑装饰与延迟红圈定时器
function SpireWorld.clearRoomVisuals()
    SkillAim.cancel()
    clearFountains()
    for i = 1, #_activePortals do
        safeDestroyFx(_activePortals[i].fx)
        if _activePortals[i].labelTag ~= nil and Bridge.Effect and type(Bridge.Effect.destroyLabel) == "function" then
            Bridge.Effect.destroyLabel(_activePortals[i].labelTag)
        end
    end
    _activePortals = {}

    for i = 1, #_roomProps do
        safeDestroyFx(_roomProps[i])
    end
    _roomProps = {}

    local tmpPairs = {}
    for fx, ord in pairs(_tempEffects) do
        tmpPairs[#tmpPairs + 1] = { h = fx, ord = ord }
    end
    _tempEffects = {}
    table.sort(tmpPairs, function(a, b) return a.ord < b.ord end)
    for i = 1, #tmpPairs do
        safeDestroyFx(tmpPairs[i].h)
    end

    local timerPairs = {}
    for t, ord in pairs(_pendingTimers) do
        timerPairs[#timerPairs + 1] = { h = t, ord = ord }
    end
    _pendingTimers = {}
    table.sort(timerPairs, function(a, b) return a.ord < b.ord end)
    for i = 1, #timerPairs do
        local t = timerPairs[i].h
        if t and t.cancel then
            pcall(t.cancel)
        end
    end
    VfxDirector.clearAll()
    if SpireSkills and type(SpireSkills.clearActiveChannels) == "function" then
        SpireSkills.clearActiveChannels()
    end
    _bossShockElapsed = 0
end

---在房间北侧生成 1~3 座实体翼形传送门（Threshold.mdx）+ 常驻 3 行彩色关卡与奖励铭牌
function SpireWorld.spawnPortals(roomId, portals)
    for i = 1, #_activePortals do
        safeDestroyFx(_activePortals[i].fx)
        if _activePortals[i].labelTag ~= nil and Bridge.Effect and type(Bridge.Effect.destroyLabel) == "function" then
            Bridge.Effect.destroyLabel(_activePortals[i].labelTag)
        end
    end
    _activePortals = {}
    local room = RoomsCfg.byId[roomId]
    if not room or not portals or #portals == 0 then
        return _activePortals
    end

    local slots = room.portals
    local count = math.min(#portals, #slots)
    -- 若只有 1 座门（如 Boss 门），放正中 slots[2]
    local slotMap = count == 1 and { 2 } or (count == 2 and { 1, 3 } or { 1, 2, 3 })

    for i = 1, count do
        local p = portals[i]
        local pos = slots[slotMap[i]] or slots[1]
        local meta = RoomsCfg.kindMeta[p.kind] or RoomsCfg.kindMeta.combat
        local fx = createFxAt(VFX.portalBeam, pos.x, pos.y, 1.35)
        local titleColor = meta.color or "ffd24a"
        local rewardHint = p.rewardHint or meta.desc or "击败守卫获得奖励"
        local boardText = string.format(
            "|cff%s【%d号门 · %s】|r\n|cffffffff%s|r\n|cff99ffaa%s|r",
            titleColor, i, meta.label or p.kind, p.label or "", rewardHint
        )
        local labelTag = nil
        if Bridge.Effect and type(Bridge.Effect.staticLabel) == "function" then
            labelTag = Bridge.Effect.staticLabel(boardText, pos.x - 160, pos.y + 40, { size = 0.020, z = 110 })
        else
            floatText(boardText, pos.x, pos.y, titleColor)
        end
        _activePortals[#_activePortals + 1] = {
            index = i,
            x = pos.x,
            y = pos.y,
            kind = p.kind,
            roomId = p.roomId,
            label = p.label,
            rewardHint = rewardHint,
            fx = fx,
            labelTag = labelTag,
        }
    end
    return _activePortals
end

function SpireWorld.getActivePortals()
    return _activePortals
end

---进入黑市或虚空秘室时摆放实体模型（复用 CommonWeaponShop / CommonPotionShop / CommonRelicAltar）
function SpireWorld.spawnRoomProps(roomId, roomKind)
    for i = 1, #_roomProps do
        safeDestroyFx(_roomProps[i])
    end
    _roomProps = {}
    local room = RoomsCfg.byId[roomId]
    if not room then
        return
    end
    if roomKind == "shop" then
        _roomProps[#_roomProps + 1] = createFxAt(VFX.weaponShop, room.cx - 420, room.cy + 260, 1.0)
        _roomProps[#_roomProps + 1] = createFxAt(VFX.potionShop, room.cx,       room.cy + 300, 1.0)
        _roomProps[#_roomProps + 1] = createFxAt(VFX.relicAltar, room.cx + 420, room.cy + 260, 1.0)
    elseif roomKind == "event" then
        _roomProps[#_roomProps + 1] = createFxAt(VFX.relicAltar, room.cx, room.cy + 140, 1.15)
    elseif roomKind == "hub" then
        _roomProps[#_roomProps + 1] = createFxAt(VFX.relicAltar, room.cx - 380, room.cy + 220, 1.05)
        _roomProps[#_roomProps + 1] = createFxAt(VFX.portalBeam, room.cx,       room.cy + 580, 1.50)
    end
end

-- 只用中立被动的普通单位和原生移动，不注册英雄、敌人或额外计时器。
local function spawnVisitors(visitors)
    if not visitors or not Bridge.Unit.issueMove then return end
    for i = 1, #visitors do
        local cfg = visitors[i]
        local start = cfg.route[1]
        local u = Bridge.Unit.create(Bridge.Player.get(15), cfg.id, start[1], start[2], cfg.facing)
        if u and u ~= 0 then
            if Bridge.Unit.removeGuardPosition then Bridge.Unit.removeGuardPosition(u) end
            _visitors[#_visitors + 1] = { unit = u, cfg = cfg, index = 1, wait = cfg.pause }
        end
    end
end

local function tickVisitors(dt)
    for i = 1, #_visitors do
        local v = _visitors[i]
        local route = v.cfg.route
        if Bridge.Unit.isAlive(v.unit) then
            if v.wait then
                v.wait = v.wait - dt
                if v.wait <= 0 then
                    v.index = v.index % #route + 1
                    local dest = route[v.index]
                    Bridge.Unit.issueMove(v.unit, dest[1], dest[2])
                    v.x, v.y = Bridge.Unit.getXY(v.unit)
                    v.wait, v.stuck = nil, 0
                end
            else
                local x, y = Bridge.Unit.getXY(v.unit)
                local dest = route[v.index]
                -- 到站小憩。若连续三秒没有进展则改走下一站，避免反复下令打断步态。
                v.stuck = (x-v.x)^2 + (y-v.y)^2 < 8^2 and v.stuck + dt or 0
                v.x, v.y = x, y
                if (x-dest[1])^2 + (y-dest[2])^2 <= 64^2 or v.stuck >= 3 then
                    v.wait = v.cfg.pause
                end
            end
        end
    end
end

---实体圣泉独立管理，避免铭牌混入需要坐标和索引的传送门数组。
function SpireWorld.spawnArenaFountains(room)
    clearFountains()
    if not room or not room.fountains then return end
    if room.courtArt then drawCourt(room) end
    spawnVisitors(room.visitors)
    for i = 1, #room.fountains do
        local f = room.fountains[i]
        local u = Bridge.Unit.create(Bridge.Player.get(15), room.fountainUnit, f.x, f.y, 270)
        if u and u ~= 0 then
            local rec = { unit = u, point = f, cooldown = room.fountainTravelCooldown }
            _fountains[#_fountains + 1] = rec
            rec.fx = createFxAt([[common\models\SpringTide.mdx]], f.x, f.y, 1.0)
            if Bridge.Effect and Bridge.Effect.staticLabel then
                local text = "|cff83ffe1" .. f.label .. "|r\n|cffffffff右键传送 · " .. rec.cooldown .. "秒冷却  靠近恢复|r"
                rec.tag = Bridge.Effect.staticLabel(text, f.x - 132, f.y + 48, { size = 0.017, z = 170 })
            end
        end
    end
end

local function canTravel(u, pid)
    local st = SpireSkills.getState(u)
    return not Match.isOver() and st and not st.isAI and Entity.getHero(pid) == u
        and Bridge.Unit.isAlive(u) and not SpireSkills.isBeaming(u)
        and not (Bridge.Unit.isPaused and Bridge.Unit.isPaused(u))
end

-- 只响应同步的 smart（右键）指令，延后一帧执行，避免原指令把英雄拉回建筑中心。
local function onFountainOrder(u, order, target)
    if order ~= 851971 or not target then return end
    local pid = Entity.getHeroPid(u)
    if pid == nil then return end
    for i = 1, #_fountains do
        local rec = _fountains[i]
        if rec.unit == target and canTravel(u, pid) then
            local f = rec.point
            local x, y = Bridge.Unit.getXY(u)
            if (x - f.x)^2 + (y - f.y)^2 <= Balance.survival.horde.fountainRadius^2 then return end
            local player = Bridge.Player.get(pid)
            local remaining = (_travelReady[pid] or 0) - _worldTime
            if remaining > 0 then
                Bridge.Player.msg(player, "圣泉传送还需 " .. math.ceil(remaining) .. " 秒", 1.5)
                return
            end
            local timer
            timer = Bridge.Timer.after(0.03, function()
                _pendingTimers[timer] = nil
                if _fountains[i] ~= rec or not canTravel(u, pid) or not Bridge.Unit.isAlive(target)
                    or (_travelReady[pid] or 0) > _worldTime then return end
                _travelReady[pid] = _worldTime + rec.cooldown
                local dist = math.sqrt(f.x * f.x + f.y * f.y)
                local dx, dy = f.x / dist, f.y / dist
                local side = (pid % 4 - 1.5) * 76
                local tx, ty = f.x - dx * 168 + dy * side, f.y - dy * 168 - dx * side
                playBurstAt([[common\models\SpringArrival.mdx]], x, y, 0.72, 0.86)
                Bridge.Unit.setXY(u, tx, ty)
                local ux, uy = Bridge.Unit.getXY(u)
                playBurstAt([[common\models\SpringArrival.mdx]], ux, uy, 1.0, 0.86)
                if Bridge.Player.panCamera then Bridge.Player.panCamera(player, ux, uy, 0.15) end
            end)
            if timer then _pendingTimers[timer] = nextWorldSeq() end
            return
        end
    end
end

---切房后安全聚焦本机镜头并选中英雄（绝不在 GetLocalPlayer 分支改同步状态）
function SpireWorld.focusCameraOnRoom(humanPids, roomId)
    local room = RoomsCfg.byId[roomId]
    if not room then
        return
    end
    local cb = room.cameraBounds
    local minX = cb and cb.minX or (room.cx - room.hx + 96)
    local maxX = cb and cb.maxX or (room.cx + room.hx - 96)
    local minY = cb and cb.minY or (room.cy - room.hy + 96)
    local maxY = cb and cb.maxY or (room.cy + room.hy - 96)

    for i = 1, #humanPids do
        local pid = humanPids[i]
        local p = Bridge.Player.get(pid)
        local hero = Entity.getHero(pid)
        if not _revealedPids[pid] and Bridge.Player.revealMapFor then
            _revealedPids[pid] = true
            Bridge.Player.revealMapFor(p)
        end
        if Bridge.Player.setCameraBounds then
            Bridge.Player.setCameraBounds(p, minX, minY, maxX, maxY)
        end
        local fx, fy = room.heroSpawn.x, room.heroSpawn.y
        if hero and Bridge.Unit.isAlive(hero) then
            local hx, hy = Bridge.Unit.getXY(hero)
            if hx ~= nil and hy ~= nil then
                fx, fy = hx, hy
            end
        end
        if Bridge.Player.panCamera then
            Bridge.Player.panCamera(p, fx, fy, 0.0)
        end
        if Bridge.Player.setCameraDistance then
            Bridge.Player.setCameraDistance(p, room.cameraDistance or 1950, 0.15)
        end
        if hero and Bridge.Player.selectUnit then
            Bridge.Player.selectUnit(p, hero)
        end
        -- 延迟 0.15s 补焦一次，避免 War3 首帧默认出生点移镜覆盖（受 _pendingTimers 托管防切房串焦）
        if Bridge.Timer and type(Bridge.Timer.after) == "function" then
            local camTimer
            camTimer = Bridge.Timer.after(0.15, function()
                if camTimer then _pendingTimers[camTimer] = nil end
                if Match.isOver() then return end
                local curHero = Entity.getHero(pid)
                local cx2, cy2 = fx, fy
                if curHero and Bridge.Unit.isAlive(curHero) then
                    local hx2, hy2 = Bridge.Unit.getXY(curHero)
                    if hx2 ~= nil and hy2 ~= nil then
                        cx2, cy2 = hx2, hy2
                    end
                end
                if Bridge.Player.panCamera then
                    Bridge.Player.panCamera(p, cx2, cy2, 0.05)
                end
                if curHero and Bridge.Player.selectUnit then
                    Bridge.Player.selectUnit(p, curHero)
                end
            end)
            if camTimer then _pendingTimers[camTimer] = nextWorldSeq() end
        end
    end
end

---同步星尘到 War3 原生金币栏，直观可见
function SpireWorld.syncGoldDisplay(pid, stardust)
    if not Bridge.Player then
        return
    end
    if type(Bridge.Player.getGold) == "function" and type(Bridge.Player.addGold) == "function" then
        local p = Bridge.Player.get(pid)
        local cur = Bridge.Player.getGold(p) or 0
        local diff = math.floor(stardust or 0) - cur
        if diff ~= 0 then
            Bridge.Player.addGold(p, diff)
        end
    end
end

---在战场生成受切房托管的持久交互法阵/光柱特效（切房或局终自动回收，零句柄泄漏）
function SpireWorld.spawnPersistentZone(modelPath, x, y, scale)
    local fx = createFxAt(modelPath, x, y, scale or 1.0)
    if fx ~= nil then
        _tempEffects[fx] = nextWorldSeq()
    end
    return fx
end

---销毁单个由 spawnPersistentZone 创建的持久特效
function SpireWorld.destroyZoneFx(fx)
    safeDestroyFx(fx)
end

---通用红圈预警落雷/危险区（可供房间天穹雷暴与雷棘精英复用，敌我通吃或自定义回调）
function SpireWorld.triggerHazardRing(x, y, radius, warnSec, labelText, onDetonate)
    if Match.isOver() then return nil end
    local rad = radius or 200
    local dur = warnSec or 1.6
    local warnFx = createFxAt(VFX.telegraph, x, y, Surface.options(x,y,rad,200,{speed=1/dur}))
    if warnFx ~= nil then
        _tempEffects[warnFx] = nextWorldSeq()
    end
    if labelText then
        floatText(labelText, x, y, "ff5566")
    end
    AIPartner.registerDangerZone(x, y, rad, dur)
    local handle = nil
    if Bridge.Timer and type(Bridge.Timer.after) == "function" then
        handle = Bridge.Timer.after(dur, function()
            if handle then _pendingTimers[handle] = nil end
            safeDestroyFx(warnFx)
            if Match.isOver() then return end
            playBurstAt(VFX.shockRing, x, y, rad / 240.0)
            Sound.cue("StoneA", x, y, 65, .93, .21)
            if type(onDetonate) == "function" then
                onDetonate(x, y, rad)
            end
        end)
        if handle then _pendingTimers[handle] = nextWorldSeq() end
    end
    return handle
end

---触发一次 Boss 红圈重击预警（1.8s 后结算，通知 AI 伙伴躲避，到期复核局终/存活/距离）
function SpireWorld.triggerBossShock(bossUnit, targetX, targetY, shockDamage, humanPids)
    if Match.isOver() or not bossUnit or not Bridge.Unit.isAlive(bossUnit) then
        return nil
    end
    local warnFx = createFxAt(VFX.telegraph, targetX, targetY,
        Surface.options(targetX,targetY,BOSS_SHOCK_RADIUS,200,{speed=1/BOSS_SHOCK_WARN_SEC}))
    if warnFx ~= nil then
        _tempEffects[warnFx] = nextWorldSeq()
    end
    floatText("|cffff4444危险！快闪避！|r", targetX, targetY, "ff4444")
    AIPartner.registerDangerZone(targetX, targetY, BOSS_SHOCK_RADIUS, BOSS_SHOCK_WARN_SEC)

    local handle = nil
    handle = Bridge.Timer.after(BOSS_SHOCK_WARN_SEC, function()
        if handle then _pendingTimers[handle] = nil end
        safeDestroyFx(warnFx)
        if Match.isOver() or not Bridge.Unit.isAlive(bossUnit) then
            return
        end
        playBurstAt(VFX.shockRing, targetX, targetY, BOSS_SHOCK_RADIUS / 250.0)
        Sound.cue("StoneB",targetX,targetY,71,.93,.21)
        local victims = {}
        for i = 1, #humanPids do
            local h = Entity.getHero(humanPids[i])
            if h and Bridge.Unit.isAlive(h) then
                victims[#victims + 1] = h
            end
        end
        local ai = AIPartner.getUnit()
        if ai and Bridge.Unit.isAlive(ai) then
            victims[#victims + 1] = ai
        end
        local r2 = BOSS_SHOCK_RADIUS * BOSS_SHOCK_RADIUS
        for i = 1, #victims do
            local v = victims[i]
            local vx, vy = Bridge.Unit.getXY(v)
            local dx, dy = (vx or 0) - targetX, (vy or 0) - targetY
            if dx * dx + dy * dy <= r2 then
                local afterShield = SpireSkills.absorbDamage(v, shockDamage)
                if afterShield > 0 then
                    Damage.fire({
                        source = bossUnit,
                        target = v,
                        amount = afterShield,
                        type = "magic",
                        isSecondary = true,
                    })
                end
            end
        end
    end)
    if handle then _pendingTimers[handle] = nextWorldSeq() end
    return handle
end

---每 0.5s 确定性驱动：检测主角步入传送门 & 驱动 Boss 红圈周期
function SpireWorld.tick(dt, modeState)
    if not modeState or Match.isOver() then
        return
    end
    _worldTime = _worldTime + dt
    tickVisitors(dt)
    -- 1. 检测主角是否步入北侧传送门（<= 165 码触发；若全队任一玩家仍有未完成三选一则暂缓切房）
    if #_activePortals > 0 and type(_onPortalEntered) == "function" then
        local Draft = require "systems.draft_system"
        local anyPending = false
        if type(Draft.getPending) == "function" then
            local pids = modeState.humanPids or { modeState.leaderPid }
            for i = 1, #pids do
                if Draft.getPending(pids[i]) ~= nil then
                    anyPending = true
                    break
                end
            end
        end
        if not anyPending then
            local leader = Entity.getHero(modeState.leaderPid)
            if leader and Bridge.Unit.isAlive(leader) then
                local lx, ly = Bridge.Unit.getXY(leader)
                local r2 = PORTAL_TRIGGER_RADIUS * PORTAL_TRIGGER_RADIUS
                for i = 1, #_activePortals do
                    local p = _activePortals[i]
                    local dx, dy = (lx or 0) - p.x, (ly or 0) - p.y
                    if dx * dx + dy * dy <= r2 then
                        local idx = p.index
                        local entered = _onPortalEntered(idx)
                        if entered ~= false then
                            -- 若回调未自行清场则补清
                            if #_activePortals > 0 and _activePortals[1] == p then
                                SpireWorld.clearRoomVisuals()
                            end
                        end
                        return
                    end
                end
            end
        end
    end

    -- 2. Boss 机制已迁移至 modules.spire_boss_ai 统一驱动（本函数保留 triggerBossShock 供其调用与单测兼容）
end

---初始化原生命令卡施法监听与传送门回调
function SpireWorld.init(opts)
    opts = opts or {}
    _onPortalEntered = opts.onPortalEntered
    buildAbilityMap()
    if _inited then
        return
    end
    _inited = true
    SkillAim.init(_abilToSlot)
    if Bridge.Event and Bridge.Event.onTargetOrder then Bridge.Event.onTargetOrder(onFountainOrder) end

    if Bridge.Event and type(Bridge.Event.onSpellEffect) == "function" then
        Bridge.Event.onSpellEffect(nil, function(caster, abilId, tx, ty, targetUnit)
            if Match.isOver() or not caster then
                return
            end
            local info = _abilToSlot[abilId]
            if not info then
                return
            end
            local st = SpireSkills.getState(caster)
            SkillAim.cancel(caster)
            -- 转职前的技能事件不能按新英雄的同名槽位重放。
            if not st or st.isAI or st.heroId ~= info.heroId then
                return
            end
            local cx, cy = Bridge.Unit.getXY(caster)
            local fx, fy = tx, ty
            if targetUnit ~= nil and targetUnit ~= 0 then
                fx, fy = Bridge.Unit.getXY(targetUnit)
            elseif fx == nil or fy == nil then
                fx, fy = cx or 0, cy or 0
            end
            -- 保留 Lua 冷却校验作为双保险（0.25s 容差防原生计时器提前 1 帧），彻底杜绝 0 CD 漏洞
            local ok, res = SpireSkills.cast(caster, info.slot, { tx = fx, ty = fy, fromNative = true })
            if not ok then
                local owner = Bridge.Player.owner(caster)
                if owner then
                    if res == "locked" then
                        Bridge.Player.msg(owner, "|cffff6666该技能尚未解锁，提升英雄等级自动开放！|r", 2.5)
                    elseif res == "cooldown" then
                        local rem = st.cooldowns[info.slot] or 0
                        Bridge.Player.msg(owner, string.format("|cffffaa44技能冷却中（剩余 %.1f 秒）|r", rem), 1.6)
                    elseif res == "low_mana_for_dragon" then
                        Bridge.Player.msg(owner, "|cffff9933法力不足 50%，无法化身炽焰真龙！|r", 2.5)
                    elseif res == "low_mana" then
                        Bridge.Player.msg(owner, "|cff66bbff法力不足！|r", 2.0)
                    end
                end
            end
        end)
    end

    -- 统一监听主角与 AI 伙伴施法事件，播放专属 3D 特效与浮空反馈
    EventBus.on("ON_SPELL_CAST", function(evt)
        if not evt or not evt.heroId or not evt.slot then
            return
        end
        local ex, ey = evt.tx, evt.ty
        if (ex == nil or ey == nil) and evt.unit then
            ex, ey = Bridge.Unit.getXY(evt.unit)
        end
        ex, ey = ex or 0, ey or 0
        SpireWorld.playSkillVfx(evt.heroId, evt.slot, ex, ey, {
            caster = evt.unit,
            pid = evt.pid,
            fromX = evt.fromX,
            fromY = evt.fromY,
            element = evt.element,
            giantSword = evt.giantSword,
            sealCount = evt.sealCount,
            fullSwordForce = evt.fullSwordForce,
            dragonForm = evt.dragonForm,
            parallelQ = evt.parallelQ,
            links = evt.links,
            actualRadius = evt.actualRadius,
            actualReach = evt.actualReach,
            actualHalfW = evt.actualHalfW,
            castYaw = evt.castYaw,
            halfAngle = evt.halfAngle,
            realmEntry = evt.realmEntry,
            realmFinish = evt.realmFinish,
            flyingLight = evt.flyingLight,
            combo = evt.combo,
            highlights = evt.highlights,
            pulled = evt.pulled,
            healedAllies = evt.healedAllies,
            stunned = evt.stunned,
            twin = evt.twin,
            healed = evt.healed,
            level = evt.level,
        })
        if evt.isAI and evt.skillName then
            local cx, cy = ex, ey
            if evt.unit then
                local ux, uy = Bridge.Unit.getXY(evt.unit)
                if ux ~= nil and uy ~= nil then cx, cy = ux, uy end
            end
            floatText("|cff66ddff[伙伴] " .. evt.skillName .. "|r", cx, cy, "66ddff")
        end
        if (evt.healed or 0) > 0 and evt.unit then
            local cx, cy = Bridge.Unit.getXY(evt.unit)
            floatText("|cff66ff88+" .. tostring(evt.healed) .. " 治疗|r", (cx or ex) + 30, (cy or ey) + 40, "66ff88")
        end
    end, 15)

    EventBus.on("ON_LOTUS_STRIKE", VfxDirector.playLotusStrike, 15)
    EventBus.on("ON_SWORD_FIELD_STEP", VfxDirector.playSwordFieldStep, 15)
    EventBus.on("ON_RANGER_PIERCE", VfxDirector.playRangerPierce, 15)
    EventBus.on("ON_WAVE_STEP", VfxDirector.playWaveStep, 15)

    EventBus.on("ON_SYNERGY_PROC", function(evt)
        if not evt or evt.pid == nil then
            return
        end
        local hero = Entity.getHero(evt.pid)
        if hero and Bridge.Unit.isAlive(hero) then
            local hx, hy = Bridge.Unit.getXY(hero)
            local posX, posY = evt.tx or hx, evt.ty or hy
            VfxDirector.playProc(evt.synergy, posX, posY, evt.tier, evt.textOffset)
            if Bridge.PlaySoundAt then
                pcall(Bridge.PlaySoundAt, [[Abilities\Spells\Orc\Shockwave\Shockwave.wav]], posX, posY, 55, 0.12)
            end
            if evt.cheatDeath and Bridge.Player and type(Bridge.Player.shakeAll) == "function" then
                Bridge.Player.shakeAll(5, 9, 0.18)
            end
        end
    end, 5)

    EventBus.on("ON_HERO_DASH", function(evt)
        if not evt then return end
        playBurstAt(VFX.asBolt, evt.fromX, evt.fromY, 1.38)
        playBurstAt(VFX.holyAura, evt.tx, evt.ty, 1.26)
        if Bridge.PlaySoundAt then
            pcall(Bridge.PlaySoundAt, [[Abilities\Weapons\SearingArrow\SearingArrowMissileLaunch1.wav]], evt.tx or 0, evt.ty or 0, 70, 0.08)
        end
    end, 10)

    EventBus.on("ON_COOP_RESCUE", function(evt)
        if not evt then return end
        -- 救援地点的解封与音效由 Coop.tickRescue 在同一帧触发。
        if Bridge.Player and type(Bridge.Player.shakeAll) == "function" then
            Bridge.Player.shakeAll(6, 10, 0.22)
        end
    end, 10)

    Match.onFinish(function()
        SpireWorld.clearRoomVisuals()
        SkillAim.stop()
    end)
end

return SpireWorld
