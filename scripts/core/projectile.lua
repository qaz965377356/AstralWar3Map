---[L1] 通用弹道系统（直线 / 追踪 / 抛物线 + 确定性碰撞 + 作用域/局终清理）
---由单一共享 0.05s Bridge.Timer.every 驱动所有活跃弹道，彻底避免每个技能/弹道各自开计时器或泄露特效。
---联机确定性：活跃队列倒序步进 + swap-remove；碰撞按 handleId 升序结算。

local Bridge = require "bridge.engine_bridge"
local Match = require "core.match_state"

---@class CoreProjectile
local Projectile = {}

local TICK = 0.05
local _active = {}
local _inited = false
local _timerHandle = nil

local function destroyEffect(proj)
    if proj.fx ~= nil then
        if type(Bridge.Effect.destroy) == "function" then
            Bridge.Effect.destroy(proj.fx)
        end
        proj.fx = nil
    end
end

local function removeProj(proj)
    if proj == nil then
        return
    end
    destroyEffect(proj)
    proj.active = false
    for i = 1, #_active do
        if _active[i] == proj then
            _active[i] = _active[#_active]
            _active[#_active] = nil
            return
        end
    end
end

local function removeAt(idx)
    local proj = _active[idx]
    if proj == nil then
        return
    end
    destroyEffect(proj)
    proj.active = false
    _active[idx] = _active[#_active]
    _active[#_active] = nil
end

local function stopTimerIfIdle()
    if #_active == 0 and _timerHandle ~= nil then
        if type(_timerHandle.cancel) == "function" then
            _timerHandle.cancel()
        end
        _timerHandle = nil
    end
end

local function computePosZ(proj)
    local z = proj.z0 + (proj.targetZ - proj.z0) * proj.progress
    if proj.arc > 0 then
        z = z + 4 * proj.arc * proj.progress * (1 - proj.progress)
    end
    return z
end

local function stepOne(proj)
    if proj == nil or not proj.active then
        return
    end
    if (type(Match.isCombatBlocked) == "function" and Match.isCombatBlocked())
        or (type(Match.isCombatBlocked) ~= "function" and Match.isOver()) then
        removeProj(proj)
        return
    end

    -- 追踪目标若仍有效则刷新终点
    if proj.targetUnit ~= nil then
        if Bridge.Unit.isAlive(proj.targetUnit) then
            proj.tx, proj.ty = Bridge.Unit.getXY(proj.targetUnit)
        elseif proj.stopOnTargetLost then
            if type(proj.onExpire) == "function" then
                pcall(proj.onExpire, proj)
            end
            removeProj(proj)
            return
        end
    end

    local dx = proj.tx - proj.x
    local dy = proj.ty - proj.y
    local remain = math.sqrt(dx * dx + dy * dy)
    local stepDist = proj.speed * TICK

    local arrived = false
    if remain <= stepDist or remain <= 1e-3 then
        proj.x = proj.tx
        proj.y = proj.ty
        proj.traveled = proj.traveled + remain
        arrived = true
    else
        local nx = dx / remain
        local ny = dy / remain
        proj.x = proj.x + nx * stepDist
        proj.y = proj.y + ny * stepDist
        proj.traveled = proj.traveled + stepDist
    end

    if proj.totalDist > 0 then
        proj.progress = math.min(1, proj.traveled / proj.totalDist)
    else
        proj.progress = 1
    end

    local curZ = nil
    if not proj.keepTerrainZ then
        curZ = computePosZ(proj)
    end
    if proj.fx ~= nil and type(Bridge.Effect.move) == "function" then
        Bridge.Effect.move(proj.fx, proj.x, proj.y, curZ)
    end

    -- 碰撞判定（按 handleId 升序，保证各端命中次序一致）
    if proj.radius > 0 and type(proj.onHit) == "function" then
        if proj.targetUnit ~= nil and proj.homingDirectOnly then
            if arrived and Bridge.Unit.isAlive(proj.targetUnit) and not proj.hitSet[proj.targetUnit] then
                proj.hitSet[proj.targetUnit] = true
                pcall(proj.onHit, proj, proj.targetUnit)
            end
        elseif type(Bridge.Unit.enumInRange) == "function" then
            local candidates = Bridge.Unit.enumInRange(proj.x, proj.y, proj.radius, function(u)
                if proj.hitSet[u] or u == proj.source or not Bridge.Unit.isAlive(u) then
                    return false
                end
                if proj.owner ~= nil and not Bridge.Unit.isEnemy(u, proj.owner) then
                    return false
                end
                if type(proj.hitFilter) == "function" then
                    return proj.hitFilter(u, proj) == true
                end
                return not Bridge.Unit.isStructure(u)
            end)
            table.sort(candidates, function(a, b)
                return Bridge.Unit.handleId(a) < Bridge.Unit.handleId(b)
            end)
            for c = 1, #candidates do
                if not proj.active then
                    return
                end
                local target = candidates[c]
                proj.hitSet[target] = true
                proj.hitCount = proj.hitCount + 1
                pcall(proj.onHit, proj, target)
                if not proj.active then
                    return
                end
                if not proj.pierce or (proj.maxHits ~= nil and proj.hitCount >= proj.maxHits) then
                    removeProj(proj)
                    return
                end
            end
        end
    end

    if proj.active and (arrived or (proj.maxDist ~= nil and proj.traveled >= proj.maxDist)) then
        if type(proj.onArrive) == "function" then
            pcall(proj.onArrive, proj, proj.x, proj.y)
        end
        removeProj(proj)
    end
end

local function ensureTickLoop()
    if _timerHandle ~= nil or #_active == 0 then
        return
    end
    _timerHandle = Bridge.Timer.every(TICK, function()
        if (type(Match.isCombatBlocked) == "function" and Match.isCombatBlocked())
            or (type(Match.isCombatBlocked) ~= "function" and Match.isOver()) then
            Projectile.clearAll()
            return false
        end
        local snap = {}
        for i = 1, #_active do
            snap[i] = _active[i]
        end
        for i = 1, #snap do
            stepOne(snap[i])
        end
        if #_active == 0 then
            _timerHandle = nil
            return false
        end
    end)
end

---发射一枚通用弹道
---@param opts table
---@return table|nil projHandle
function Projectile.launch(opts)
    if type(opts) ~= "table"
        or ((type(Match.isCombatBlocked) == "function" and Match.isCombatBlocked())
            or (type(Match.isCombatBlocked) ~= "function" and Match.isOver())) then
        return nil
    end
    Projectile.init()

    local sx = opts.x
    local sy = opts.y
    if (sx == nil or sy == nil) and opts.source ~= nil then
        sx, sy = Bridge.Unit.getXY(opts.source)
    end
    sx, sy = sx or 0, sy or 0

    local tx = opts.targetX
    local ty = opts.targetY
    if opts.targetUnit ~= nil and Bridge.Unit.isAlive(opts.targetUnit) then
        tx, ty = Bridge.Unit.getXY(opts.targetUnit)
    end
    tx, ty = tx or sx, ty or sy

    local dx = tx - sx
    local dy = ty - sy
    local dist = math.sqrt(dx * dx + dy * dy)
    if opts.maxDist ~= nil and opts.targetUnit == nil and dist > 0 then
        local scale = opts.maxDist / dist
        tx = sx + dx * scale
        ty = sy + dy * scale
        dist = opts.maxDist
    end

    local owner = opts.owner
    if owner == nil and opts.source ~= nil and Bridge.Player ~= nil then
        owner = Bridge.Player.owner(opts.source)
    end

    local initZ = nil
    if not opts.keepTerrainZ then
        initZ = opts.z or 50
    end
    local fx = nil
    if opts.model ~= nil and opts.model ~= "" and type(Bridge.Effect.create) == "function" then
        local yaw = Bridge.Util ~= nil and type(Bridge.Util.angleBetween) == "function"
            and Bridge.Util.angleBetween(sx, sy, tx, ty) or 0
        fx = Bridge.Effect.create(opts.model, sx, sy, {
            scale = opts.scale or 1.0,
            z = initZ,
            yawDeg = yaw,
        })
    end

    local proj = {
        active = true,
        source = opts.source,
        owner = owner,
        x = sx,
        y = sy,
        z0 = opts.z or 50,
        targetZ = opts.targetZ or opts.z or 50,
        keepTerrainZ = opts.keepTerrainZ == true,
        tx = tx,
        ty = ty,
        targetUnit = opts.targetUnit,
        homingDirectOnly = opts.homingDirectOnly == true,
        stopOnTargetLost = opts.stopOnTargetLost == true,
        speed = math.max(50, opts.speed or 700),
        maxDist = opts.maxDist,
        totalDist = math.max(1, dist),
        traveled = 0,
        progress = 0,
        radius = opts.radius or 64,
        arc = opts.arc or 0,
        pierce = opts.pierce == true,
        maxHits = opts.maxHits,
        hitFilter = opts.hitFilter,
        onHit = opts.onHit,
        onArrive = opts.onArrive,
        onExpire = opts.onExpire,
        scope = opts.scope,
        hitSet = {},
        hitCount = 0,
        fx = fx,
    }

    _active[#_active + 1] = proj
    ensureTickLoop()
    return proj
end

---提前取消一枚弹道并销毁特效
---@param handle table|nil
function Projectile.cancel(handle)
    if handle == nil or not handle.active then
        return
    end
    for i = #_active, 1, -1 do
        if _active[i] == handle then
            removeAt(i)
            break
        end
    end
    stopTimerIfIdle()
end

---清理指定作用域内全部弹道（如爬塔切房）
---@param scope string
function Projectile.clearScope(scope)
    if scope == nil then
        return
    end
    for i = #_active, 1, -1 do
        if _active[i].scope == scope then
            removeAt(i)
        end
    end
    stopTimerIfIdle()
end

---清理全部活跃弹道
function Projectile.clearAll()
    for i = #_active, 1, -1 do
        removeAt(i)
    end
    stopTimerIfIdle()
end

---当前活跃弹道数量（审计/测试用）
---@return integer
function Projectile.countActive()
    return #_active
end

---初始化终局清理监听（幂等）
function Projectile.init()
    if _inited then
        return
    end
    _inited = true
    Match.onFinish(function()
        Projectile.clearAll()
    end)
end

---重置状态（测试用）
function Projectile.reset()
    Projectile.clearAll()
end

return Projectile