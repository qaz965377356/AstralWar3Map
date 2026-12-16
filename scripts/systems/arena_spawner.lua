---[L2] 通用房间 / 区域刷怪与清场判定系统（肉鸽爬塔 / 生存刷怪共用）
---自动将生成单位登记进 Entity.register(scope) 并监听死亡；
---全部敌军清空时回调 onClear；支持切房时按 scope 清理非英雄单位与残留投射物。

local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local Projectile = require "core.projectile"

---@class ArenaSpawner
local Arena = {}

local _rooms = {} -- [scope] = { owner = any, units = unit[], cleared = false, autoClear = true, onClear = fn, onWaveEmpty = fn }
local _unitScope = {} -- [unit] = scope
local _deathBound = false

-- 无死亡事件的撤离也需要移出存活计数。
function Arena.detachUnit(deadUnit)
    if deadUnit == nil then
        return
    end
    local scope = _unitScope[deadUnit]
    if scope == nil then
        return
    end
    _unitScope[deadUnit] = nil
    local room = _rooms[scope]
    if room == nil then
        return
    end
    for i = #room.units, 1, -1 do
        if room.units[i] == deadUnit then
            table.remove(room.units, i)
            break
        end
    end
    return room
end

local function onUnitKilled(deadUnit)
    local scope = _unitScope[deadUnit]
    local room = Arena.detachUnit(deadUnit)
    if room and #room.units == 0 and not room.cleared then
        if room.autoClear ~= false then
            room.cleared = true
            if type(room.onClear) == "function" then
                room.onClear(scope)
            end
        elseif type(room.onWaveEmpty) == "function" then
            room.onWaveEmpty(scope)
        end
    end
end

local function ensureDeathListener()
    if _deathBound then
        return
    end
    _deathBound = true
    if Bridge.Event ~= nil and type(Bridge.Event.onUnitDeath) == "function" then
        Bridge.Event.onUnitDeath(function(dead)
            onUnitKilled(dead)
        end)
    end
end

local function spawnEntries(room, scope, waves, defaultOwner)
    local spawned = {}
    for w = 1, #waves do
        local entry = waves[w]
        local count = math.max(0, math.floor(entry.count or 1))
        local uOwner = entry.owner or defaultOwner
        local cx = entry.x or 0
        local cy = entry.y or 0
        local spread = entry.spread or 0
        local facing = entry.facing or 270
        for i = 1, count do
            local ang = count > 1 and ((i - 1) / count) * math.pi * 2 or 0
            local ux = cx + (spread > 0 and math.cos(ang) * spread or 0)
            local uy = cy + (spread > 0 and math.sin(ang) * spread or 0)
            local u = Bridge.Unit.create(uOwner, entry.unitType, ux, uy, facing)
            if u ~= nil and u ~= 0 then
                -- 清除怪物自带的 War3 原生魔法免疫技能，避免法师英雄无法造成技能伤害
                if type(Bridge.Unit.removeAbility) == "function" and Bridge.Util and type(Bridge.Util.s2id) == "function" then
                    for _, immId in ipairs({ "ACmi", "Amim", "ACm2", "ACm3" }) do
                        pcall(Bridge.Unit.removeAbility, u, Bridge.Util.s2id(immId))
                    end
                end
                if type(Bridge.Unit.removeGuardPosition) == "function" then
                    Bridge.Unit.removeGuardPosition(u)
                end
                if entry.hp ~= nil and type(Bridge.Unit.setMaxHp) == "function" then
                    Bridge.Unit.setMaxHp(u, entry.hp, true)
                    if type(Bridge.Unit.setHp) == "function" then
                        Bridge.Unit.setHp(u, entry.hp)
                    end
                end
                if entry.dmg ~= nil and type(Bridge.Unit.setBaseDamage) == "function" then
                    Bridge.Unit.setBaseDamage(u, entry.dmg)
                end
                if entry.armor ~= nil and type(Bridge.Unit.setArmor) == "function" then
                    Bridge.Unit.setArmor(u, entry.armor)
                end
                if entry.scale and Bridge.Unit.setScale then
                    Bridge.Unit.setScale(u, entry.scale, entry.scale, entry.scale)
                end
                if entry.speed and Bridge.Unit.setMoveSpeed then
                    Bridge.Unit.setMoveSpeed(u, entry.speed)
                end
                Entity.register(u, {
                    kind = entry.kind or "enemy",
                    scope = scope,
                    tags = entry.tags or { "enemy" },
                })
                _unitScope[u] = scope
                room.units[#room.units + 1] = u
                spawned[#spawned + 1] = u
            end
        end
    end
    return spawned
end

function Arena.init()
    ensureDeathListener()
end

---在指定房间/波次作用域内按配置刷出敌军
---@param opts { scope:string|nil, owner:any|nil, waves:table[], autoClear:boolean|nil, onClear:fun(scope:string)|nil, onWaveEmpty:fun(scope:string)|nil }
---@return unit[] spawned
function Arena.startRoom(opts)
    opts = opts or {}
    ensureDeathListener()
    local scope = opts.scope or "room"
    local owner = opts.owner or (type(Bridge.Player.get) == "function" and Bridge.Player.get(12) or nil)
    local waves = opts.waves or {}

    local prevRoom = _rooms[scope]
    if prevRoom ~= nil and type(prevRoom.units) == "table" then
        for i = 1, #prevRoom.units do
            _unitScope[prevRoom.units[i]] = nil
        end
    end

    local room = {
        owner = owner,
        units = {},
        cleared = false,
        autoClear = opts.autoClear ~= false,
        onClear = opts.onClear,
        onWaveEmpty = opts.onWaveEmpty,
    }
    _rooms[scope] = room

    local spawned = spawnEntries(room, scope, waves, owner)

    if room.autoClear and #room.units == 0 and not room.cleared then
        room.cleared = true
        if type(room.onClear) == "function" then
            room.onClear(scope)
        end
    end

    return spawned
end

---向进行中的房间追加刷出一批增援敌军
---@param scope string
---@param waves table[]
---@param owner any|nil
---@return unit[] spawned
function Arena.spawnWave(scope, waves, owner)
    ensureDeathListener()
    local room = _rooms[scope]
    if room == nil or room.cleared or type(waves) ~= "table" then
        return {}
    end
    local defOwner = owner or room.owner or (type(Bridge.Player.get) == "function" and Bridge.Player.get(12) or nil)
    return spawnEntries(room, scope, waves, defOwner)
end

---动态切换房间是否在当前单位清空时自动触发 onClear
---@param scope string
---@param enabled boolean
function Arena.setAutoClear(scope, enabled)
    local room = _rooms[scope]
    if room == nil then
        return
    end
    room.autoClear = enabled == true
    if room.autoClear and #room.units == 0 and not room.cleared then
        room.cleared = true
        if type(room.onClear) == "function" then
            room.onClear(scope)
        end
    end
end

---主动结束房间战斗（供限时生存到点或斩首首领结房使用，防重入）
---@param scope string
---@param opts { removeRemaining:boolean|nil, triggerOnClear:boolean|nil }|nil
---@return boolean
function Arena.completeRoom(scope, opts)
    opts = opts or {}
    local room = _rooms[scope]
    if room == nil or room.cleared then
        return false
    end
    room.cleared = true
    local cb = room.onClear
    for i = 1, #room.units do
        _unitScope[room.units[i]] = nil
    end
    room.units = {}
    if opts.removeRemaining ~= false then
        Projectile.clearScope(scope)
        Entity.clearScope(scope, {
            keepTags = { hero = true },
            removeUnits = true,
        })
    end
    if opts.triggerOnClear ~= false and type(cb) == "function" then
        cb(scope)
    end
    return true
end

---读取某作用域内当前存活的刷怪单位数
---@param scope string
---@return integer
function Arena.aliveCount(scope)
    local room = _rooms[scope]
    return room ~= nil and #room.units or 0
end

---清理某作用域（删除未死亡敌军 + 清空残留弹道 + 保留英雄）
---@param scope string
---@param opts { destroy:boolean|nil }|nil
---@return integer removedCount
function Arena.cleanupRoom(scope, opts)
    local room = _rooms[scope]
    if room ~= nil then
        for i = 1, #room.units do
            _unitScope[room.units[i]] = nil
        end
        _rooms[scope] = nil
    end
    Projectile.clearScope(scope)
    return Entity.clearScope(scope, {
        keepTags = { hero = true },
        removeUnits = not (opts and opts.destroy == false),
    })
end

function Arena.reset()
    _rooms = {}
    _unitScope = {}
end

return Arena
