---[L2] 通用英雄注册、创建与复活系统（无防守模式/基地/波次耦合）
---支持模式声明注册英雄列表、生成英雄并写入 Entity / StatApplier / AttrManager、
---触发 ON_HERO_CREATED / ON_HERO_REVIVED，以及统一复活重放属性。

local Bridge = require "bridge.engine_bridge"
local Events = require "core.event_bus"
local Entity = require "core.entity"
local Team = require "core.team"
local AttrManager = require "core.attr_manager"
local StatApplier = require "core.stat_applier"

---@class HeroRegistry
local HeroRegistry = {}

local _defs = {}
local _order = {}
local _inited = {}
local _defaultApplierBound = false

---注册通用 StatApplier 适配器作为 AttrManager 默认单向应用器（供未使用 equip_system 的模式复用）
function HeroRegistry.bindDefaultApplier()
    if _defaultApplierBound then
        return
    end
    _defaultApplierBound = true
    AttrManager.setApplier(function(target, total)
        local unit = type(target) == "number" and Entity.getHero(target) or target
        if unit ~= nil and unit ~= 0 then
            StatApplier.apply(unit, total)
        end
    end)
end

---注册一位英雄定义
---@param def { id:string, unitType:string, name:string|nil, tag:string|nil, primary:string|nil, icon:string|nil, specWidget:string|nil, initFn:fun()|nil, reviveFn:fun(hero:unit, pid:integer)|nil, statConfig:table|nil }
function HeroRegistry.register(def)
    if type(def) ~= "table" or type(def.id) ~= "string" or def.id == "" then
        return false
    end
    if _defs[def.id] == nil then
        _order[#_order + 1] = def.id
    end
    _defs[def.id] = def
    return true
end

---查询英雄定义
---@param id string
---@return table|nil
function HeroRegistry.get(id)
    return _defs[id]
end

---按注册顺序返回全部英雄定义列表
---@return table[]
function HeroRegistry.list()
    local out = {}
    for i = 1, #_order do
        out[i] = _defs[_order[i]]
    end
    return out
end

---初始化单个或全部已注册英雄技能处理器（幂等）
---@param id string|nil
function HeroRegistry.initHero(id)
    local def = _defs[id]
    if def ~= nil and not _inited[id] then
        _inited[id] = true
        if type(def.initFn) == "function" then
            def.initFn()
        end
    end
end

function HeroRegistry.initAll(bindApplier)
    if bindApplier ~= false then
        HeroRegistry.bindDefaultApplier()
    end
    for i = 1, #_order do
        HeroRegistry.initHero(_order[i])
    end
end

---生成英雄并完成 Entity / StatApplier / AttrManager 绑定与事件通知
---@param player any
---@param opts { id:string|nil, option:table|nil, unitType:string|nil, x:number|nil, y:number|nil, facing:number|nil, scope:string|nil, useDefaultApplier:boolean|nil, statConfig:table|nil }
---@return unit|nil
function HeroRegistry.spawnHero(player, opts)
    opts = opts or {}
    local option = opts.option
    local id = opts.id or (option ~= nil and option.id) or nil
    local def = id ~= nil and _defs[id] or nil
    if option == nil and def ~= nil then
        option = {
            id = def.id,
            unitType = def.unitType,
            name = def.name,
            tag = def.tag,
            primary = def.primary,
            icon = def.icon,
            specWidget = def.specWidget,
        }
    end
    local unitType = opts.unitType or (option and option.unitType) or (def and def.unitType)
    if player == nil or unitType == nil then
        return nil
    end

    if opts.useDefaultApplier ~= false then
        HeroRegistry.bindDefaultApplier()
    end
    if def ~= nil then
        HeroRegistry.initHero(def.id)
    end

    local pid = Bridge.Player.idOf(player)
    local sx, sy, sf = opts.x, opts.y, opts.facing
    if sx == nil or sy == nil then
        local tx, ty = Team.getSpawnPoint(pid)
        sx = sx or tx
        sy = sy or ty
    end
    local unit = Bridge.Unit.create(player, unitType, sx or 0, sy or 0, sf or 270)
    if unit == nil or unit == 0 then
        return nil
    end

    Entity.register(unit, {
        kind = "hero",
        ownerPid = pid,
        scope = opts.scope or "hero",
        tags = { "hero" },
    })
    Entity.bindHero(pid, unit, option)
    local specWidget = (option and option.specWidget) or (def and def.specWidget)
    if specWidget ~= nil then
        Entity.setHeroSpecWidget(pid, specWidget)
    end

    local statCfg = opts.statConfig or (def and def.statConfig) or {
        primary = (option and option.primary) or (def and def.primary) or "str",
    }
    StatApplier.registerUnit(unit, statCfg)

    Events.emit("ON_HERO_CREATED", {
        player = player,
        pid = pid,
        hero = unit,
        option = option,
        def = def,
    })

    AttrManager.recalc(pid)
    return unit
end

---复活英雄并恢复属性与局外加成
---@param unit unit
---@param x number|nil
---@param y number|nil
---@return boolean
function HeroRegistry.reviveHero(unit, x, y)
    if unit == nil or unit == 0 then
        return false
    end
    local pid = Entity.getHeroPid(unit)
    local rx, ry = x, y
    if (rx == nil or ry == nil) and pid ~= nil then
        local tx, ty = Team.getSpawnPoint(pid)
        rx = rx or tx
        ry = ry or ty
    end
    if rx == nil or ry == nil then
        local ux, uy = Bridge.Unit.getXY(unit)
        rx = rx or ux or 0
        ry = ry or uy or 0
    end
    Bridge.Unit.reviveHero(unit, rx, ry, true)

    local option = pid ~= nil and Entity.getHeroOption(pid) or nil
    local def = option ~= nil and option.id ~= nil and _defs[option.id] or nil
    if def ~= nil and type(def.reviveFn) == "function" then
        def.reviveFn(unit, pid)
    end

    if pid ~= nil then
        StatApplier.onRevived(unit, AttrManager.getTotal(pid))
        Events.emit("ON_HERO_REVIVED", {
            pid = pid,
            hero = unit,
        })
        AttrManager.recalc(pid)
    end
    return true
end

function HeroRegistry.reset()
    _defs = {}
    _order = {}
    _inited = {}
    _defaultApplierBound = false
end

return HeroRegistry
