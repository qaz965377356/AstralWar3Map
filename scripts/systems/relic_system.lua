---[L2] 通用被动遗物 / 祝福词条系统（肉鸽 / 生存 / 卡牌构筑共用）
---支持定义词条的静态属性加成（汇聚后统一写入 AttrManager `"relics"` 来源）与事件钩子，
---按玩家获取顺序依次触发事件回调（确定性顺序，不依赖 pairs）。

local Events = require "core.event_bus"
local AttrManager = require "core.attr_manager"
local Entity = require "core.entity"

---@class RelicSystem
local Relics = {}

local _defs = {}
local _owned = {} -- [pid] = { { id=..., stacks=... }, ... }
local _hooksBound = false

local EVENT_HOOK_MAP = {
    { eventName = "ON_DAMAGE_PRE",  hookField = "onDamagePre" },
    { eventName = "ON_DAMAGE_POST", hookField = "onDamagePost" },
    { eventName = "ON_UNIT_KILL",   hookField = "onKill" },
    { eventName = "ON_SPELL_CAST",  hookField = "onSpellCast" },
    { eventName = "ON_BUFF_APPLY",  hookField = "onBuffApply" },
}

local function resolveEventPid(ev)
    if type(ev) ~= "table" then
        return nil
    end
    if ev.pid ~= nil then
        return ev.pid
    end
    local candidate = ev.source or ev.killer or ev.attacker or ev.caster or ev.unit or ev.target
    if candidate ~= nil then
        local pid = Entity.getHeroPid(candidate)
        if pid ~= nil then
            return pid
        end
        local rec = Entity.get(candidate)
        if rec ~= nil and rec.ownerPid ~= nil then
            return rec.ownerPid
        end
    end
    return nil
end

local function ensureHooks()
    if _hooksBound then
        return
    end
    _hooksBound = true
    for i = 1, #EVENT_HOOK_MAP do
        local mapping = EVENT_HOOK_MAP[i]
        Events.on(mapping.eventName, function(ev)
            local pid = resolveEventPid(ev)
            if pid == nil then
                return
            end
            local list = _owned[pid]
            if list == nil then
                return
            end
            local snap = {}
            for j = 1, #list do
                snap[j] = list[j]
            end
            for j = 1, #snap do
                local entry = snap[j]
                local def = entry ~= nil and _defs[entry.id] or nil
                local fn = def ~= nil and def[mapping.hookField] or nil
                if type(fn) == "function" then
                    fn(ev, entry.stacks, pid, def)
                end
            end
        end, 30)
    end
end

local function syncAttrs(pid)
    local list = _owned[pid]
    local total = {}
    if list ~= nil then
        for i = 1, #list do
            local entry = list[i]
            local def = _defs[entry.id]
            if def ~= nil and type(def.attrs) == "table" then
                local keys = {}
                for k in pairs(def.attrs) do
                    keys[#keys + 1] = k
                end
                table.sort(keys)
                for j = 1, #keys do
                    local k = keys[j]
                    local v = def.attrs[k]
                    if type(v) == "number" then
                        total[k] = (total[k] or 0) + v * entry.stacks
                    end
                end
            end
        end
    end
    AttrManager.setSource(pid, "relics", total)
    AttrManager.recalc(pid)
end

---定义遗物/词条
---@param def { id:string, name:string, desc:string|nil, maxStacks:integer|nil, attrs:table|nil, onGrant:fun(pid:integer, stacks:integer)|nil, onRemove:fun(pid:integer, prevStacks:integer)|nil, onDamagePre:function|nil, onDamagePost:function|nil, onKill:function|nil, onSpellCast:function|nil, onBuffApply:function|nil }
function Relics.define(def)
    if type(def) == "table" and type(def.id) == "string" and def.id ~= "" then
        _defs[def.id] = def
        return true
    end
    return false
end

function Relics.init()
    ensureHooks()
end

---授予玩家指定遗物并累加层数，自动重算属性
---@param pid integer
---@param relicId string
---@param stacks integer|nil
---@return integer newStacks
function Relics.grant(pid, relicId, stacks)
    local def = _defs[relicId]
    if pid == nil or def == nil then
        return 0
    end
    ensureHooks()
    local add = stacks or 1
    local list = _owned[pid]
    if list == nil then
        list = {}
        _owned[pid] = list
    end

    local entry = nil
    for i = 1, #list do
        if list[i].id == relicId then
            entry = list[i]
            break
        end
    end
    if entry == nil then
        entry = { id = relicId, stacks = 0 }
        list[#list + 1] = entry
    end

    local maxStacks = def.maxStacks or 99
    entry.stacks = math.max(0, math.min(maxStacks, entry.stacks + add))
    syncAttrs(pid)
    if type(def.onGrant) == "function" then
        def.onGrant(pid, entry.stacks)
    end
    return entry.stacks
end

---移除玩家遗物
---@param pid integer
---@param relicId string
---@return boolean
function Relics.remove(pid, relicId)
    local list = _owned[pid]
    if list == nil then
        return false
    end
    for i = 1, #list do
        if list[i].id == relicId then
            local prev = list[i].stacks
            table.remove(list, i)
            local def = _defs[relicId]
            if def ~= nil and type(def.onRemove) == "function" then
                def.onRemove(pid, prev)
            end
            syncAttrs(pid)
            return true
        end
    end
    return false
end

---查询堆叠层数（不传 relicId 返回总层数）
---@param pid integer
---@param relicId string|nil
---@return integer
function Relics.count(pid, relicId)
    local list = _owned[pid]
    if list == nil then
        return 0
    end
    if relicId ~= nil then
        for i = 1, #list do
            if list[i].id == relicId then
                return list[i].stacks
            end
        end
        return 0
    end
    local total = 0
    for i = 1, #list do
        total = total + list[i].stacks
    end
    return total
end

---按获取顺序返回玩家遗物列表
---@param pid integer
---@return table[]
function Relics.list(pid)
    local list = _owned[pid]
    local out = {}
    if list ~= nil then
        for i = 1, #list do
            local e = list[i]
            out[i] = { id = e.id, stacks = e.stacks, def = _defs[e.id] }
        end
    end
    return out
end

function Relics.clearAll(pid)
    local list = _owned[pid]
    if list == nil then
        return
    end
    for i = #list, 1, -1 do
        local e = list[i]
        local def = _defs[e.id]
        if def ~= nil and type(def.onRemove) == "function" then
            def.onRemove(pid, e.stacks)
        end
    end
    _owned[pid] = nil
    AttrManager.setSource(pid, "relics", {})
    AttrManager.recalc(pid)
end

function Relics.reset()
    _defs = {}
    _owned = {}
end

return Relics
