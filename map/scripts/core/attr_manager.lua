---[L1] 源追踪属性池（支持 unit 句柄与 pid 索引 + 基础加算/百分比乘区 + 可配置上限）
---禁止业务代码对英雄/单位属性做裸加减：一切属性加成（装备 / 肉鸽天赋 / 遗物 / 属性强化 /
---Buff / 局外成长）按唯一 sourceKey 挂载属性表，本模块统一汇总、计算百分比乘区与上限截断，
---再单向同步到原生单位面板。
---
---用法：
---   AttrManager.setSource(target, "equip", equipAttrTable)
---   AttrManager.setSource(target, "relics", relicAttrTable)
---   AttrManager.removeSource(target, "talent")
---   AttrManager.markDirty(target)              -- 原地修改已挂载属性表后标脏
---   AttrManager.recalc(target)                 -- 前置刷新 + 重算 + 上限截断 + 触发应用器
---   local total = AttrManager.getTotal(target) -- 只读查询（懒重算，不触发应用器）
---
---联机确定性：来源与属性键均按有序数组/排序后累加，各端结果一致（防异步铁律）。

local Bridge = require "bridge.engine_bridge"

---@class AttrManager
local AttrManager = {}

---@type table<any, { keys:string[], byKey:table<string, table>, dirty:boolean, total:table|nil }>
local _pools = {}

---@type fun(target:any, total:table)|nil 单向应用器
local _applier = nil

---@type fun(target:any)[] 前置刷新钩子列表（有序）
local _preRecalcHooks = {}

---默认汇总表形状（包含基础与可选百分比乘区，缺失按 0）
local DEFAULT_KEYS = {
    "str", "agi", "int",
    "hp", "dmg", "armor", "spd",
    "physRes", "magRes", "aspd", "atkIntervalReduce",
    "crit", "critDmg", "spellCrit", "spellCritDmg", "spellAmp",
    "leech", "thorn", "regen", "cdr",
    "cleave", "split",
    "hpPct", "dmgPct", "armorPct", "physResPct", "spdPct",
}

local PCT_BASE_MAP = {
    { pctKey = "hpPct", baseKey = "hp" },
    { pctKey = "dmgPct", baseKey = "dmg" },
    { pctKey = "armorPct", baseKey = "armor" },
    { pctKey = "physResPct", baseKey = "physRes" },
    { pctKey = "spdPct", baseKey = "spd" },
}

---默认百分比属性上限截断表（可通过 AttrManager.setCaps 覆盖）
local _caps = {
    { key = "cdr", cap = 40 },
    { key = "crit", cap = 100 },
    { key = "spellCrit", cap = 100 },
    { key = "magRes", cap = 75 },
    { key = "aspd", cap = 400 },
    { key = "atkIntervalReduce", cap = 1.00 },
}

---配置属性上限截断表（兼容数组形式 { {key=, cap=}, ... } 与映射表 { crit = 80, cdr = 50 }）
---@param capsList table
function AttrManager.setCaps(capsList)
    if type(capsList) ~= "table" then
        return
    end
    local nextCaps = {}
    if #capsList > 0 then
        for i = 1, #capsList do
            local item = capsList[i]
            if type(item) == "table" and type(item.key) == "string" and type(item.cap) == "number" then
                nextCaps[#nextCaps + 1] = { key = item.key, cap = item.cap }
            end
        end
    else
        local mapKeys = {}
        for k, v in pairs(capsList) do
            if type(k) == "string" and type(v) == "number" then
                mapKeys[#mapKeys + 1] = k
            end
        end
        table.sort(mapKeys)
        for i = 1, #mapKeys do
            local k = mapKeys[i]
            nextCaps[#nextCaps + 1] = { key = k, cap = capsList[k] }
        end
    end
    _caps = nextCaps
end

---读取已挂载的单个属性来源表
---@param target any
---@param sourceKey string
---@return table|nil
function AttrManager.getSource(target, sourceKey)
    if target == nil or target == false or type(sourceKey) ~= "string" then
        return nil
    end
    local pool = _pools[target]
    return pool ~= nil and pool.byKey[sourceKey] or nil
end

---注册前置刷新钩子（AttrManager.recalc 执行汇总前依次调用）
---@param fn fun(target:any)
function AttrManager.addPreRecalcHook(fn)
    if type(fn) ~= "function" then
        return
    end
    for i = 1, #_preRecalcHooks do
        if _preRecalcHooks[i] == fn then
            return
        end
    end
    _preRecalcHooks[#_preRecalcHooks + 1] = fn
end

---确保 target（unit 或 pid）的池存在
local function ensurePool(target)
    local pool = _pools[target]
    if pool == nil then
        pool = { keys = {}, byKey = {}, dirty = true, total = nil }
        _pools[target] = pool
    end
    return pool
end

---挂载/替换属性来源（sourceKey 同名再挂载则替换属性表）
---@param target any 玩家索引或单位句柄
---@param sourceKey string 来源唯一标识（如 "equip" / "talent" / "upgrade" / "meta" / "relics"）
---@param attrTable table 属性表（引用保持；原地修改后调用 markDirty）
function AttrManager.setSource(target, sourceKey, attrTable)
    if target == nil or target == false or type(sourceKey) ~= "string" or type(attrTable) ~= "table" then
        return
    end
    local pool = ensurePool(target)
    if pool.byKey[sourceKey] == nil then
        pool.keys[#pool.keys + 1] = sourceKey
    end
    pool.byKey[sourceKey] = attrTable
    pool.dirty = true
end

---移除属性来源
---@param target any
---@param sourceKey string
function AttrManager.removeSource(target, sourceKey)
    local pool = target ~= nil and _pools[target] or nil
    if pool == nil or pool.byKey[sourceKey] == nil then
        return
    end
    pool.byKey[sourceKey] = nil
    for i = 1, #pool.keys do
        if pool.keys[i] == sourceKey then
            table.remove(pool.keys, i)
            break
        end
    end
    pool.dirty = true
end

---标脏（原地修改已挂载属性表后调用；重算延迟到下次 recalc / getTotal）
---@param target any
function AttrManager.markDirty(target)
    local pool = target ~= nil and _pools[target] or nil
    if pool ~= nil then
        pool.dirty = true
    end
end

---汇总来源（有序遍历 + 属性键排序累加 + 百分比乘区，不做截断不触发应用器）
---@param pool table
---@return table
local function sumSources(pool)
    local total = {}
    for i = 1, #DEFAULT_KEYS do
        total[DEFAULT_KEYS[i]] = 0
    end
    for i = 1, #pool.keys do
        local src = pool.byKey[pool.keys[i]]
        if src ~= nil then
            local sortedKeys = {}
            for key in pairs(src) do
                sortedKeys[#sortedKeys + 1] = key
            end
            table.sort(sortedKeys)
            for j = 1, #sortedKeys do
                local key = sortedKeys[j]
                local val = src[key]
                if type(val) == "number" then
                    total[key] = (total[key] or 0) + val
                end
            end
        end
    end
    for i = 1, #PCT_BASE_MAP do
        local entry = PCT_BASE_MAP[i]
        local pct = total[entry.pctKey] or 0
        if pct ~= 0 then
            total[entry.baseKey] = math.floor((total[entry.baseKey] or 0) * math.max(0, 1 + pct / 100) + 0.5)
        end
    end
    return total
end

---截断上限（有序数组遍历）
---@param total table
local function applyCaps(total)
    for i = 1, #_caps do
        local key = _caps[i].key
        if total[key] ~= nil and total[key] > _caps[i].cap then
            total[key] = _caps[i].cap
        end
    end
end

---重算汇总（+ 前置刷新 + 上限截断），并触发单向应用器
---@param target any
---@return table total
function AttrManager.recalc(target)
    for i = 1, #_preRecalcHooks do
        pcall(_preRecalcHooks[i], target)
    end
    local pool = ensurePool(target)
    local total = sumSources(pool)
    applyCaps(total)
    pool.total = total
    pool.dirty = false
    if _applier ~= nil then
        _applier(target, total)
    end
    return total
end

---读取截断后的汇总表（脏则重算；只读查询不触发应用器）
---@param target any
---@return table
function AttrManager.getTotal(target)
    local pool = ensurePool(target)
    if pool.dirty or pool.total == nil then
        local total = sumSources(pool)
        applyCaps(total)
        pool.total = total
        pool.dirty = false
    end
    return pool.total
end

---注入单向应用器（如 StatApplier 或装备适配器）
---@param applier fun(target:any, total:table)
function AttrManager.setApplier(applier)
    _applier = applier
end

---清理目标属性池（切房/单位注销/测试清理用）
---@param target any
function AttrManager.clearTarget(target)
    if target ~= nil then
        _pools[target] = nil
    end
end

---读取来源数（审计/测试用）
---@param target any
---@return integer
function AttrManager.sourceCount(target)
    local pool = target ~= nil and _pools[target] or nil
    return pool ~= nil and #pool.keys or 0
end

Bridge.Log.info("[AttrManager] 源追踪属性池就绪")

return AttrManager
