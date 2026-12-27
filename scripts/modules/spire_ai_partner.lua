---[L3] 《碎渊高塔》单人 AI 守护伙伴引擎（AS3）
---默认搭档：铁幕统帅·霍克（H004，专职抗伤/群疗/护盾/嘲讽破甲），也可从当前上阵名单中选择其他英雄。
---核心能力：
---  * 随主角同级成长与技能解锁，属性按角色精确缩放（不抢主角风头）
---  * 支持 3 种轻量战术指令：follow（贴身护卫）/ assault（主动突击）/ focus（集火精英与Boss）
---  * 自动保护低血主角（释放霍克 W 群疗护盾 / R 全队壁垒 / E 威慑嘲讽）
---  * 监听 Boss 红圈预警坐标，自动向安全方向位移避险
---  * 主角倒地化作灵魂墓碑时，自动赶往救援读条 3 秒拉起（每房限 1 次）
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local EventBus = require "core.event_bus"
local Match = require "core.match_state"
local Balance = require "config.spire_balance_cfg"
local SpireSkills = require "modules.spire_skills"
local WaveSkills = require "modules.spire_wave_skills"

local AIPartner = {}

local _partner = nil

local RESCUE_DURATION = 3.0

local function dist(x1, y1, x2, y2)
    local dx, dy = (x2 or 0) - (x1 or 0), (y2 or 0) - (y1 or 0)
    return math.sqrt(dx * dx + dy * dy)
end

local function pickBestEnemy(partnerUnit, leaderUnit, enemies, tactic)
    if not enemies or #enemies == 0 then
        return nil
    end
    local px, py = Bridge.Unit.getXY(partnerUnit)
    local lx, ly = px, py
    if leaderUnit ~= nil then
        local txL, tyL = Bridge.Unit.getXY(leaderUnit)
        if txL ~= nil and tyL ~= nil then
            lx, ly = txL, tyL
        end
    end
    local best = nil
    local bestScore = -1e12
    for i = 1, #enemies do
        local e = enemies[i]
        if e ~= nil and Bridge.Unit.isAlive(e) then
            local ex, ey = Bridge.Unit.getXY(e)
            local dLeader = dist(lx, ly, ex, ey)
            local dSelf = dist(px, py, ex, ey)
            local isBoss = Entity.hasTag and Entity.hasTag(e, "boss")
            local isElite = Entity.hasTag and Entity.hasTag(e, "elite")
            local score
            if tactic == "focus" then
                score = (isBoss and 5000 or 0) + (isElite and 2000 or 0) - dSelf
            elseif tactic == "assault" then
                score = -dSelf + (isElite and 400 or 0)
            else
                -- follow：优先拦截逼近主角的敌人
                score = -dLeader * 1.4 - dSelf * 0.3 + (isBoss and 300 or 0)
            end
            if score > bestScore then
                bestScore = score
                best = e
            end
        end
    end
    return best
end

---部署 AI 伙伴（单人局默认调用；多人局可跳过）
---@param ownerPid integer 主角 pid（通常为 0）
---@param heroId string|nil 默认为 Balance.defaultAIPartnerId ("H004")
---@param spawnX number
---@param spawnY number
function AIPartner.spawn(ownerPid, heroId, spawnX, spawnY)
    AIPartner.destroy()
    local hid = heroId or Balance.defaultAIPartnerId
    if not Balance.heroes[hid] then
        hid = Balance.defaultAIPartnerId
    end
    local aiPid = (ownerPid == 1) and 0 or 1
    local aiPlayer = Bridge.Player.get(aiPid)
    local unit = Bridge.Unit.create(aiPlayer, Bridge.Util.s2id(hid), spawnX or 0, spawnY or 0, 90)
    Entity.register(unit, {
        scope = "party",
        isHero = true,
        ownerPid = aiPid,
        tags = { hero = true, ai_partner = true, ally = true },
    })
    SpireSkills.registerUnit(unit, {
        heroId = hid,
        pid = aiPid,
        isAI = true,
        attrKey = unit,
    })

    _partner = {
        unit = unit,
        pid = aiPid,
        ownerPid = ownerPid,
        heroId = hid,
        tactic = "follow",
        rescueUsedInRoom = false,
        rescueProgress = 0,
        dangerZones = {},
        roomBounds = nil,
    }

    Match.onFinish(function()
        AIPartner.destroy()
    end)

    return _partner
end

function AIPartner.get()
    return _partner
end

function AIPartner.getUnit()
    return _partner and _partner.unit or nil
end

function AIPartner.setTactic(tactic)
    if not _partner then
        return false
    end
    if tactic == "follow" or tactic == "assault" or tactic == "focus" then
        _partner.tactic = tactic
        return true
    end
    return false
end

---登记 Boss 红圈危险区，供 AI 自动闪避
function AIPartner.registerDangerZone(x, y, radius, duration, source, laneYaw)
    if not _partner then
        return
    end
    _partner.dangerZones[#_partner.dangerZones + 1] = {
        x = x, y = y, radius = radius or 240, remain = duration or 1.8, source = source, laneYaw = laneYaw,
    }
end

-- 只撤销当前施法者留下的预警，保留场地和精英的危险区。
function AIPartner.clearDangerZones(source)
    if not _partner or not source then return end
    local zones = _partner.dangerZones
    for i = #zones, 1, -1 do
        if zones[i].source == source then table.remove(zones, i) end
    end
end

---随房传送并重置每房救援次数与冷却
function AIPartner.teleportToRoom(x, y, leaderLevel, roomBounds)
    if not _partner or not _partner.unit then
        return
    end
    local u = _partner.unit
    if not Bridge.Unit.isAlive(u) and Bridge.Unit.reviveHero then
        Bridge.Unit.reviveHero(u, x, y, true)
    end
    if Bridge.Unit.setXY then
        Bridge.Unit.setXY(u, x, y)
    end
    _partner.rescueUsedInRoom = false
    _partner.rescueProgress = 0
    _partner.dangerZones = {}
    if roomBounds ~= nil then
        _partner.roomBounds = roomBounds
    end
    if leaderLevel then
        SpireSkills.syncLevelTo(u, leaderLevel)
    end
    SpireSkills.syncHeroBaseStats(u)
    SpireSkills.onRoomCleared(u)
end

---同步主角等级与部分通用祝福属性
function AIPartner.syncWithLeader(leaderUnit)
    if not _partner or not _partner.unit or not leaderUnit then
        return
    end
    local lst = SpireSkills.getState(leaderUnit)
    if lst then
        SpireSkills.syncLevelTo(_partner.unit, lst.level)
    end
end

---单步确定性 AI 决策（可供实机 Timer 与单元测试直接驱动）
---@param dt number
---@param opts table|nil { leader?, enemies?, roomBounds? }
function AIPartner.step(dt, opts)
    if not _partner or not _partner.unit then
        return { action = "none" }
    end
    local u = _partner.unit
    if not Bridge.Unit.isAlive(u) then
        return { action = "dead" }
    end

    opts = opts or {}
    local leader = opts.leader or Entity.getHero(_partner.ownerPid)
    local enemies = opts.enemies
    if enemies == nil then
        local seen = {}
        enemies = {}
        local reg = Entity.listByTag and Entity.listByTag("enemy") or {}
        for i = 1, #reg do
            local e = reg[i]
            if e ~= nil and not seen[e] and Bridge.Unit.isAlive(e) then
                seen[e] = true
                enemies[#enemies + 1] = e
            end
        end
        if Bridge.Unit and type(Bridge.Unit.enumInRange) == "function" then
            local px0, py0 = Bridge.Unit.getXY(u)
            local aiOwner = Bridge.Player and Bridge.Player.owner and Bridge.Player.owner(u) or nil
            local okE, nearE = pcall(Bridge.Unit.enumInRange, px0 or 0, py0 or 0, 1200, function(e)
                if e == nil or not Bridge.Unit.isAlive(e) then return false end
                if Bridge.Unit.isStructure and Bridge.Unit.isStructure(e) then return false end
                return aiOwner == nil or (Bridge.Unit.isEnemy and Bridge.Unit.isEnemy(e, aiOwner))
            end)
            if okE and type(nearE) == "table" then
                for i = 1, #nearE do
                    local e = nearE[i]
                    if e ~= nil and not seen[e] then
                        seen[e] = true
                        enemies[#enemies + 1] = e
                    end
                end
            end
        end
        table.sort(enemies, function(a, b)
            return (Bridge.Unit.handleId(a) or 0) < (Bridge.Unit.handleId(b) or 0)
        end)
    end

    local bounds = opts.roomBounds or _partner.roomBounds
    local function clampXY(x, y)
        if bounds ~= nil then
            if bounds.minX then x = math.max(bounds.minX, x) end
            if bounds.maxX then x = math.min(bounds.maxX, x) end
            if bounds.minY then y = math.max(bounds.minY, y) end
            if bounds.maxY then y = math.min(bounds.maxY, y) end
        end
        return x, y
    end

    -- 实机走位/攻击指令辅助（确保霍克与输出 AI 在 War3 中真实追敌、聚怪和躲避红圈）
    local function issueSafeMove(x, y)
        x, y = clampXY(x, y)
        if Bridge.Unit.issueMove then
            Bridge.Unit.issueMove(u, x, y)
        elseif Bridge.Unit.setXY then
            Bridge.Unit.setXY(u, x, y)
        end
    end

    -- 1. 更新并检查红圈危险区（优先躲避 Boss 致命红圈）
    local px, py = Bridge.Unit.getXY(u)
    local kept = {}
    local dodged = false
    for i = 1, #_partner.dangerZones do
        local dz = _partner.dangerZones[i]
        dz.remain = dz.remain - dt
        if dz.remain > 0 then
            kept[#kept + 1] = dz
            if not dodged and dist(px, py, dz.x, dz.y) < (dz.radius + 40) then
                local dx, dy = px - dz.x, py - dz.y
                local d = math.sqrt(dx * dx + dy * dy)
                if d < 1 then dx, dy, d = 1, 0, 1 end
                if dz.laneYaw then
                    -- 成排爆点沿法线跑出，避免顺着下一颗爆点跑。
                    local nx,ny = -math.sin(dz.laneYaw), math.cos(dz.laneYaw)
                    local side = dx*nx+dy*ny < 0 and -1 or 1
                    dx,dy,d = nx*side,ny*side,1
                end
                local safeX, safeY = clampXY(
                    dz.x + (dx / d) * (dz.radius + 140),
                    dz.y + (dy / d) * (dz.radius + 140)
                )
                -- AI 改为正常走位躲避红圈（取消瞬移外挂，允许在近战缠斗或减速时真实吃伤害）
                issueSafeMove(safeX, safeY)
                dodged = true
            end
        end
    end
    _partner.dangerZones = kept
    if dodged then
        return { action = "dodge_telegraph" }
    end

    -- 2. 主角倒地救援机制（每房限 1 次，3 秒拉起）
    if leader ~= nil and not Bridge.Unit.isAlive(leader) and not _partner.rescueUsedInRoom then
        local lx, ly = Bridge.Unit.getXY(leader)
        if dist(px, py, lx, ly) > 180 and Bridge.Unit.setXY then
            local rx, ry = clampXY(lx + 80, ly)
            Bridge.Unit.setXY(u, rx, ry)
        end
        _partner.rescueProgress = _partner.rescueProgress + dt
        if _partner.rescueProgress >= RESCUE_DURATION then
            _partner.rescueUsedInRoom = true
            _partner.rescueProgress = 0
            if Bridge.Unit.reviveHero then
                Bridge.Unit.reviveHero(leader, lx, ly, true)
            end
            SpireSkills.syncHeroBaseStats(leader)
            local maxHp = Bridge.Unit.getMaxHp(leader) or 600
            Bridge.Unit.setHp(leader, math.max(1, math.floor(maxHp * 0.45)))
            EventBus.emit("ON_HERO_REVIVED", { pid = _partner.ownerPid, hero = leader })
            EventBus.emit("ON_AI_RESCUED_LEADER", {
                partner = u, leader = leader, ownerPid = _partner.ownerPid,
            })
            return { action = "rescued_leader" }
        end
        return { action = "rescuing", progress = _partner.rescueProgress }
    else
        _partner.rescueProgress = 0
    end

    -- 3. 战斗决策：根据角色施放技能或普攻
    local target = pickBestEnemy(u, leader, enemies, _partner.tactic)
    if not target then
        -- 脱战随行：若主角走远，AI 伙伴自动跟上不原地发呆
        if _partner.tactic == "follow" and leader ~= nil and Bridge.Unit.isAlive(leader) then
            local lx, ly = Bridge.Unit.getXY(leader)
            if dist(px, py, lx, ly) > 260 then
                issueSafeMove(lx - 90, ly - 60)
            end
        end
        return { action = "idle" }
    end

    local allies = { u }
    if leader and Bridge.Unit.isAlive(leader) then
        allies[#allies + 1] = leader
    end

    local tx, ty = Bridge.Unit.getXY(target)
    local distToTarget = dist(px, py, tx, ty)
    local casterState = SpireSkills.getState(u)
    if not casterState then return end
    local kit = Balance.heroes[_partner.heroId].skills
    local function skillReach(key)
        local s = kit[key]
        if key == "e" and _partner.heroId == "H017" and casterState.familiar then
            local p = casterState.familiar
            return math.max(s.radius, dist(p.x, p.y, px, py) + s.halfWidth)
        end
        if key == "e" and _partner.heroId == "H013" then
            return kit.q.castRange
        end
        if _partner.heroId == "H014" and (key == "w" or key == "r") then
            return casterState.lamp and kit.q.castRange or s.radius
        end
        local range = casterState.dragonForm and s.dragonRange or s.castRange
        if s.groundReach and (casterState.incarnationRemain or 0) <= 0 then return s.groundReach end
        if range > 0 then return range end
        -- 自强化没有敌方目标，在常规交战距离内使用。自中心伤害按实际半径判断。
        return s.radius or kit.q.castRange
    end
    local castRange = skillReach("q")
    for _, key in ipairs({"w", "e", "r"}) do
        if SpireSkills.isUnlocked(u, key) then castRange = math.max(castRange, skillReach(key)) end
    end

    -- 若首选目标暂时超出射程，但 AI 自身射程内已有贴身敌人，则直接对最近贴身敌施法不发呆
    local castTx, castTy = tx, ty
    local castDist = distToTarget
    if castDist > castRange then
        local nearestDist = 1e12
        for i = 1, #enemies do
            local e = enemies[i]
            if e ~= nil and Bridge.Unit.isAlive(e) then
                local ex, ey = Bridge.Unit.getXY(e)
                local d = dist(px, py, ex, ey)
                if d < nearestDist then
                    nearestDist = d
                    castTx, castTy = ex, ey
                    castDist = d
                end
            end
        end
    end

    local leaderHpPct = 1.0
    if leader and Bridge.Unit.isAlive(leader) then
        local lm = Bridge.Unit.getMaxHp(leader) or 1
        leaderHpPct = (Bridge.Unit.getHp(leader) or lm) / lm
    end
    local selfMax = Bridge.Unit.getMaxHp(u) or 1
    local selfHpPct = (Bridge.Unit.getHp(u) or selfMax) / selfMax

    -- 霍克 H004 专属守护辅助逻辑：主角或自身低血立即远程放 R/W 护盾群疗；否则冲锋近身放 E 嘲讽/Q 盾击
    if _partner.heroId == "H004" then
        if (leaderHpPct < 0.55 or selfHpPct < 0.50) and SpireSkills.isUnlocked(u, "r") then
            local ok, res = SpireSkills.cast(u, "r", { tx = castTx, ty = castTy, enemies = enemies, allies = allies })
            if ok then return { action = "cast_r_support", result = res } end
        end
        if (leaderHpPct < 0.72 or selfHpPct < 0.65) and SpireSkills.isUnlocked(u, "w") then
            local ok, res = SpireSkills.cast(u, "w", { tx = castTx, ty = castTy, enemies = enemies, allies = allies })
            if ok then return { action = "cast_w_support", result = res } end
        end
        if castDist <= skillReach("q") then
            if castDist <= skillReach("e") and SpireSkills.isUnlocked(u, "e") then
                local ok, res = SpireSkills.cast(u, "e", { tx = castTx, ty = castTy, enemies = enemies, allies = allies })
                if ok then return { action = "cast_e_taunt", result = res } end
            end
            local ok, res = SpireSkills.cast(u, "q", { tx = castTx, ty = castTy, enemies = enemies, allies = allies })
            if ok then
                return { action = "cast_q", result = res }
            end
        end
    elseif castDist <= castRange then
        -- 赤龙骑士 AI：法力充盈时自动开启 D 真龙形态
        if _partner.heroId == "H005" and SpireSkills.isUnlocked(u, "d") then
            local st = SpireSkills.getState(u)
            if st and not st.dragonForm and st.mana >= st.maxMana * 0.60 then
                local okD, resD = SpireSkills.cast(u, "d", { tx = castTx, ty = castTy, enemies = enemies, allies = allies })
                if okD then return { action = "cast_d_dragon", result = resD } end
            end
        end
        -- 通用输出型 AI 伙伴技能轮转
        local castOrder = { "r", "w", "q", "e" }
        local hid = _partner.heroId
        if hid == "H020" then
            -- The 0.5s AI tick lands at R+1.5 inside the 0.55s window.
            -- Don't spend W just because the refresh at R+0.25 is ready.
            local gate = casterState.rainGate
            if gate and gate.window and not gate.gold then
                castOrder = { "w", "q" }
            elseif gate and not gate.gold and gate.frame < kit.r.catch then
                castOrder = { "q" }
            elseif casterState.rainMirror then
                castOrder = { "q", "r", "w" }
            else
                castOrder = { "e", "q", "r", "w" }
            end
        elseif hid == "H018" or hid == "H019" then
            castOrder = casterState.combo and { "e", "r", "q", "w" } or { "q", "r", "e", "w" }
        elseif hid == "H017" then
            castOrder = casterState.familiar and { "e", "r", "w", "q" } or { "q", "r", "w", "e" }
        elseif hid == "H014" then
            castOrder = { "q", "w", "r", "e" }
        elseif hid == "H015" or hid == "H016" then
            castOrder = { "w", "q", "e", "r" }
        elseif hid == "H013" then
            castOrder = selfHpPct < .60 and { "e", "w", "q", "r" } or { "w", "q", "r" }
        end
        for i = 1, #castOrder do
            local s = castOrder[i]
            local safe = true
            local sx, sy, inRange = castTx, castTy, castDist <= skillReach(s)
            if hid == "H020" then
                local gate = casterState.rainGate
                if s == "e" then
                    -- End beside the target, leaving room to turn the follow-up
                    -- blade. Both blades and the dash endpoint cover the target.
                    safe = castDist > 126 and selfHpPct > .33 and SpireSkills.isUnlocked(u,"q")
                        and (casterState.cooldowns.q or 0) <= .50
                        and casterState.mana >= kit.e.mp+kit.q.mp
                    if safe and inRange then
                        local ax,ay=(castTx-px)/castDist,(castTy-py)/castDist
                        sx,sy=castTx-58*ax-42*ay,castTy-58*ay+42*ax
                        for j=1,#kept do
                            local zone=kept[j]
                            if dist(sx,sy,zone.x,zone.y) <= zone.radius+40 then safe=false end
                        end
                    end
                elseif s == "w" and gate and gate.window and not gate.gold then
                    inRange = true
                elseif s == "q" and gate and gate.frame < kit.r.catch and not gate.gold then
                    safe = casterState.mana >= kit.q.mp+kit.w.mp
                end
            elseif (hid == "H013" or hid == "H016" or hid == "H017" or hid == "H018") and s == "w" then
                for j = 1, #kept do
                    local zone = kept[j]
                    if dist(castTx, castTy, zone.x, zone.y) <= zone.radius + 40 then safe = false end
                end
            elseif hid == "H017" and s == "e" then
                safe = WaveSkills.foxCovers(casterState, kit.e, castTx, castTy)
            elseif hid == "H016" and s == "q" then
                -- 等跳砸实际命中后再接斧击。
                for _, job in ipairs(casterState.waveJobs or {}) do
                    if job.slot == "w" and not job.cancelled then safe = false end
                end
            elseif hid == "H014" and casterState.lamp then
                local lamp = casterState.lamp
                local offset = dist(castTx, castTy, lamp.x, lamp.y)
                if s == "e" then
                    -- 目标仍在灯芯附近就保留移灯，避免无意义地消耗法力。
                    safe = offset > kit.w.halfWidth
                elseif s == "w" or s == "r" then
                    safe = WaveSkills.lampCovers(casterState, kit[s], castTx, castTy)
                end
            end
            if safe and inRange and SpireSkills.isUnlocked(u, s) then
                local ok, res = SpireSkills.cast(u, s, { tx = sx, ty = sy, enemies = enemies, allies = allies })
                if ok then
                    return { action = "cast_" .. s, result = res }
                end
            end
        end
    end

    if Bridge.Unit.issueAttackTarget then
        Bridge.Unit.issueAttackTarget(u, target)
    end
    return { action = "attack", target = target }
end

function AIPartner.destroy()
    if not _partner then
        return
    end
    if _partner.unit then
        SpireSkills.unregisterUnit(_partner.unit)
        Entity.unregister(_partner.unit)
        if Bridge.Unit.remove then
            Bridge.Unit.remove(_partner.unit)
        end
    end
    _partner = nil
end

return AIPartner
