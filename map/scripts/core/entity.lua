---[L1] 通用单位/实体注册表与玩家英雄运行时状态
---为防守 / 肉鸽爬塔 / 生存 / 对抗共用，提供标签、阵营归属、作用域一键清场与英雄状态绑定，
---替代业务侧全局状态表对英雄和单位数据的分散挂载。
---联机确定性：全部遍历严格基于有序数组（防异步铁律）。

local Bridge = require "bridge.engine_bridge"

---@class CoreEntity
local Entity = {}

local _order = {}
local _byUnit = {}
local _globals = {}

local _heroByPid = {}
local _pidByHero = {}
local _heroOptionByPid = {}
local _heroSpecWidgetByPid = {}
local _heroPassiveKeyByPid = {}
local _heroSpecByPid = {}

local _inited = false

local function normalizeTags(tags)
    local map = {}
    if type(tags) ~= "table" then
        return map
    end
    for i = 1, #tags do
        local t = tags[i]
        if type(t) == "string" and t ~= "" then
            map[t] = true
        end
    end
    for k, v in Bridge.Util.safePairs(tags) do
        if type(k) == "string" and v == true then
            map[k] = true
        end
    end
    return map
end

local function removeFromOrder(rec)
    for i = #_order, 1, -1 do
        if _order[i] == rec then
            table.remove(_order, i)
            return
        end
    end
end

---登记单位到实体注册表（同单位重复登记时原地更新字段）
---@param unit unit
---@param opts { tags:table|nil, teamId:string|nil, ownerPid:integer|nil, scope:string|nil, data:table|nil, isHero:boolean|nil, onDestroy:fun(u:unit, rec:table)|nil }|nil
---@return table|nil rec
function Entity.register(unit, opts)
    if unit == nil or unit == 0 then
        return nil
    end
    opts = opts or {}
    local rec = _byUnit[unit]
    if rec == nil then
        rec = {
            unit = unit,
            kind = opts.kind,
            tags = normalizeTags(opts.tags),
            teamId = opts.teamId,
            ownerPid = opts.ownerPid,
            scope = opts.scope,
            data = opts.data or {},
            isHero = opts.isHero == true,
            onDestroy = opts.onDestroy,
        }
        _byUnit[unit] = rec
        _order[#_order + 1] = rec
    else
        if opts.tags ~= nil then
            local extra = normalizeTags(opts.tags)
            for t in Bridge.Util.safePairs(extra) do
                rec.tags[t] = true
            end
        end
        if opts.teamId ~= nil then rec.teamId = opts.teamId end
        if opts.ownerPid ~= nil then rec.ownerPid = opts.ownerPid end
        if opts.scope ~= nil then rec.scope = opts.scope end
        if opts.data ~= nil then
            for k, v in Bridge.Util.safePairs(opts.data) do
                rec.data[k] = v
            end
        end
        if opts.isHero ~= nil then rec.isHero = opts.isHero == true end
        if opts.onDestroy ~= nil then rec.onDestroy = opts.onDestroy end
    end
    if rec.isHero then
        rec.tags.hero = true
    end
    return rec
end

---注销单位并触发 onDestroy 回调
---@param unit unit|nil
function Entity.unregister(unit)
    if unit == nil or unit == 0 then
        return
    end
    local rec = _byUnit[unit]
    if rec == nil then
        return
    end
    _byUnit[unit] = nil
    local heroPid = _pidByHero[unit]
    if heroPid ~= nil then
        _pidByHero[unit] = nil
        if _heroByPid[heroPid] == unit then
            _heroByPid[heroPid] = nil
        end
    end
    removeFromOrder(rec)
    if type(rec.onDestroy) == "function" then
        local ok, err = pcall(rec.onDestroy, unit, rec)
        if not ok then
            Bridge.Log.error("[Entity] onDestroy 失败: " .. tostring(err))
        end
    end
end

---获取实体记录
---@param unit unit|nil
---@return table|nil
function Entity.get(unit)
    if unit == nil or unit == 0 then
        return nil
    end
    return _byUnit[unit]
end

---添加标签（未注册单位会自动注册）
---@param unit unit
---@param tag string
function Entity.addTag(unit, tag)
    if unit == nil or unit == 0 or type(tag) ~= "string" or tag == "" then
        return
    end
    local rec = _byUnit[unit] or Entity.register(unit)
    if rec ~= nil then
        rec.tags[tag] = true
    end
end

---移除标签
---@param unit unit
---@param tag string
function Entity.removeTag(unit, tag)
    local rec = _byUnit[unit]
    if rec ~= nil and type(tag) == "string" then
        rec.tags[tag] = nil
    end
end

---判断单位是否带指定标签
---@param unit unit|nil
---@param tag string
---@return boolean
function Entity.hasTag(unit, tag)
    local rec = unit ~= nil and _byUnit[unit] or nil
    return rec ~= nil and rec.tags[tag] == true
end

---写入单位自定义键值
---@param unit unit
---@param key string
---@param value any
function Entity.setData(unit, key, value)
    if unit == nil or unit == 0 or key == nil then
        return
    end
    local rec = _byUnit[unit] or Entity.register(unit)
    if rec ~= nil then
        rec.data[key] = value
    end
end

---读取单位自定义键值
---@param unit unit|nil
---@param key string
---@return any
function Entity.getData(unit, key)
    local rec = unit ~= nil and _byUnit[unit] or nil
    return rec ~= nil and rec.data[key] or nil
end

---写入跨英雄全局状态（如光环激活标记等，替代业务模块全局散落字段）
---@param key string
---@param value any
function Entity.setGlobal(key, value)
    if key ~= nil then
        _globals[key] = value
    end
end

---读取跨英雄全局状态
---@param key string
---@return any
function Entity.getGlobal(key)
    return key ~= nil and _globals[key] or nil
end

local function collectFiltered(pred)
    local out = {}
    for i = 1, #_order do
        local rec = _order[i]
        if pred(rec) then
            out[#out + 1] = rec.unit
        end
    end
    return out
end

---按标签返回有序单位数组
---@param tag string
---@return unit[]
function Entity.listByTag(tag)
    return collectFiltered(function(rec) return rec.tags[tag] == true end)
end

---按作用域返回有序单位数组
---@param scope string
---@return unit[]
function Entity.listByScope(scope)
    return collectFiltered(function(rec) return rec.scope == scope end)
end

---按阵营返回有序单位数组
---@param teamId string
---@return unit[]
function Entity.listByTeam(teamId)
    return collectFiltered(function(rec) return rec.teamId == teamId end)
end

---清理指定作用域内全部实体（如肉鸽爬塔切房清场）
---@param scope string
---@param opts { removeUnits:boolean|nil, keepTags:table<string,boolean>|nil, onEach:fun(u:unit, rec:table)|nil }|nil
---@return integer 清理数量
function Entity.clearScope(scope, opts)
    if type(scope) ~= "string" or scope == "" then
        return 0
    end
    opts = opts or {}
    local keepTags = opts.keepTags
    local targets = {}
    for i = 1, #_order do
        local rec = _order[i]
        if rec.scope == scope then
            local keep = false
            if type(keepTags) == "table" then
                for tag, enabled in Bridge.Util.safePairs(keepTags) do
                    if enabled and rec.tags[tag] == true then
                        keep = true
                        break
                    end
                end
            end
            if not keep then
                targets[#targets + 1] = rec
            end
        end
    end
    local count = 0
    for i = #targets, 1, -1 do
        local rec = targets[i]
        local u = rec.unit
        if type(opts.onEach) == "function" then
            pcall(opts.onEach, u, rec)
        end
        Entity.unregister(u)
        if opts.removeUnits and type(Bridge.Unit.remove) == "function" then
            pcall(Bridge.Unit.remove, u)
        end
        count = count + 1
    end
    return count
end

------------------------------------------------------------------
-- 玩家主英雄绑定与专属状态（跨模式共用）
------------------------------------------------------------------

---绑定玩家与主英雄实例（同时登记到实体表）
---@param pid integer
---@param hero unit
---@param option table|nil
function Entity.bindHero(pid, hero, option)
    if pid == nil or hero == nil or hero == 0 then
        return
    end
    local prev = _heroByPid[pid]
    if prev ~= nil and prev ~= hero then
        _pidByHero[prev] = nil
    end
    _heroByPid[pid] = hero
    _pidByHero[hero] = pid
    if option ~= nil then
        _heroOptionByPid[pid] = option
        if option.specWidget ~= nil then
            _heroSpecWidgetByPid[pid] = option.specWidget
        end
        if option.passiveKey ~= nil or option.specWidget ~= nil then
            _heroPassiveKeyByPid[pid] = option.passiveKey or option.specWidget
        end
    end
    Entity.register(hero, {
        tags = { "hero" },
        ownerPid = pid,
        isHero = true,
    })
end

---按玩家索引读取主英雄
---@param pid integer|nil
---@return unit|nil
function Entity.getHero(pid)
    return pid ~= nil and _heroByPid[pid] or nil
end

---按英雄句柄反查玩家索引
---@param hero unit|nil
---@return integer|nil
function Entity.getHeroPid(hero)
    if hero == nil or hero == 0 then
        return nil
    end
    return _pidByHero[hero]
end

---读取玩家选中的英雄配置项
---@param pid integer|nil
---@return table|nil
function Entity.getHeroOption(pid)
    return pid ~= nil and _heroOptionByPid[pid] or nil
end

function Entity.setHeroSpecWidget(pid, widget)
    if pid ~= nil then
        _heroSpecWidgetByPid[pid] = widget
    end
end

function Entity.getHeroSpecWidget(pid)
    return pid ~= nil and _heroSpecWidgetByPid[pid] or nil
end

function Entity.setHeroPassiveKey(pid, key)
    if pid ~= nil then
        _heroPassiveKeyByPid[pid] = key
    end
end

function Entity.getHeroPassiveKey(pid)
    return pid ~= nil and _heroPassiveKeyByPid[pid] or nil
end

---确保并读取英雄专属状态子表（如 dragonknight / hawke / warlord / passive）
---@param pid integer
---@param specKey string
---@param defaults table|nil
---@return table
function Entity.ensureHeroSpec(pid, specKey, defaults)
    assert(pid ~= nil and type(specKey) == "string", "Entity.ensureHeroSpec requires pid and specKey")
    local byPid = _heroSpecByPid[pid]
    if byPid == nil then
        byPid = {}
        _heroSpecByPid[pid] = byPid
    end
    local sub = byPid[specKey]
    if sub == nil then
        sub = {}
        if type(defaults) == "table" then
            for k, v in Bridge.Util.safePairs(defaults) do
                sub[k] = v
            end
        end
        byPid[specKey] = sub
    end
    return sub
end

---只读获取英雄专属状态子表
---@param pid integer|nil
---@param specKey string
---@return table|nil
function Entity.getHeroSpec(pid, specKey)
    if pid == nil or specKey == nil then
        return nil
    end
    local byPid = _heroSpecByPid[pid]
    return byPid ~= nil and byPid[specKey] or nil
end

---当前登记实体数量（审计/测试用）
---@return integer
function Entity.count()
    return #_order
end

---初始化死亡自动清理监听（非英雄死亡自动注销，英雄保留绑定待复活）
function Entity.init()
    if _inited then
        return
    end
    _inited = true
    if Bridge.Event ~= nil and type(Bridge.Event.onUnitDeath) == "function" then
        Bridge.Event.onUnitDeath(function(dyingUnit)
            local rec = dyingUnit ~= nil and _byUnit[dyingUnit] or nil
            if rec ~= nil and not rec.isHero then
                Entity.unregister(dyingUnit)
            end
        end)
    end
end

---重置全部注册状态（测试/新开局用）
function Entity.reset()
    _order = {}
    _byUnit = {}
    _globals = {}
    _heroByPid = {}
    _pidByHero = {}
    _heroOptionByPid = {}
    _heroSpecWidgetByPid = {}
    _heroPassiveKeyByPid = {}
    _heroSpecByPid = {}
end

return Entity