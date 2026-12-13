---[L2] 通用 N 选 1 抽卡/肉鸽选卡引擎
---负责卡池注册、确定性加权无重复抽取、重随、选中裁决与次数累计，并可选驱动 ui_core.panel_draft。

local Bridge = require "bridge.engine_bridge"
local Events = require "core.event_bus"
local PanelDraft = require "ui_core.panel_draft"

---@class DraftSystem
local Draft = {}

local _pools = {}
local _pending = {}
local _acquired = {}
local _panelBound = false

local function ensureAcquired(pid)
    if _acquired[pid] == nil then
        _acquired[pid] = {}
    end
    return _acquired[pid]
end

local function ensurePanelBound()
    if _panelBound then
        return
    end
    _panelBound = true
    PanelDraft.configure({
        onPick = function(p, idx)
            if p ~= nil then
                local pid = Bridge.Player.idOf(p)
                Draft.pick(pid, idx, { player = p })
            end
        end,
        onReroll = function(p)
            if p ~= nil then
                local pid = Bridge.Player.idOf(p)
                Draft.reroll(pid)
            end
        end,
        onSkip = function(p)
            if p ~= nil then
                local pid = Bridge.Player.idOf(p)
                Draft.skip(pid, { player = p })
            end
        end,
    })
end

---注册或替换抽取池
---@param poolId string
---@param items { id:string, title:string|nil, name:string|nil, desc:string|nil, icon:string|nil, rarity:integer|nil, weight:number|nil, maxStacks:integer|nil, apply:fun(pid:integer, ctx:table, item:table)|nil }[]
function Draft.registerPool(poolId, items)
    if type(poolId) ~= "string" or poolId == "" then
        return
    end
    local copy = {}
    if type(items) == "table" then
        for i = 1, #items do
            copy[i] = items[i]
        end
    end
    _pools[poolId] = copy
end

---查询某玩家已选择某卡的次数
---@param pid integer
---@param itemId string
---@return integer
function Draft.getAcquiredCount(pid, itemId)
    local rec = _acquired[pid]
    return (rec ~= nil and rec[itemId]) or 0
end

local function buildCandidates(poolId, pid, filter)
    local raw = _pools[poolId] or {}
    local out = {}
    for i = 1, #raw do
        local item = raw[i]
        local maxStacks = item.maxStacks
        local owned = Draft.getAcquiredCount(pid, item.id)
        local okStacks = maxStacks == nil or owned < maxStacks
        local okFilter = filter == nil or filter(item, pid, owned) == true
        if okStacks and okFilter then
            out[#out + 1] = {
                item = item,
                weight = math.max(0.0001, tonumber(item.weight) or 1),
            }
        end
    end
    return out
end

---为指定玩家抽取一组不重复候选卡
---@param pid integer
---@param opts { poolId:string, count:integer|nil, title:string|nil, filter:fun(item:table, pid:integer, owned:integer):boolean|nil, canReroll:boolean|nil, showUI:boolean|nil }
---@return table[] choices
function Draft.roll(pid, opts)
    opts = opts or {}
    ensurePanelBound()
    local poolId = opts.poolId
    local count = opts.count or 3
    local candidates = buildCandidates(poolId, pid, opts.filter)
    local choices = {}

    local remaining = count
    while remaining > 0 and #candidates > 0 do
        local totalWeight = 0
        for i = 1, #candidates do
            totalWeight = totalWeight + candidates[i].weight
        end
        local r
        if Bridge.Random ~= nil and type(Bridge.Random.real) == "function" then
            r = Bridge.Random.real(0, totalWeight)
        else
            r = math.random() * totalWeight
        end
        local acc = 0
        local pickedIdx = #candidates
        for i = 1, #candidates do
            acc = acc + candidates[i].weight
            if r <= acc then
                pickedIdx = i
                break
            end
        end
        choices[#choices + 1] = candidates[pickedIdx].item
        table.remove(candidates, pickedIdx)
        remaining = remaining - 1
    end

    if #choices == 0 then
        _pending[pid] = nil
        return choices
    end

    _pending[pid] = {
        poolId = poolId,
        count = count,
        title = opts.title,
        filter = opts.filter,
        canReroll = opts.canReroll == true,
        maxRerolls = opts.maxRerolls,
        rebuildPool = opts.rebuildPool,
        canSelect = opts.canSelect,
        skipText = opts.skipText,
        onSkip = opts.onSkip,
        showUI = opts.showUI ~= false,
        choices = choices,
        rerolls = 0,
    }

    if opts.showUI ~= false then
        PanelDraft.show(pid, {
            title = opts.title or "选择强化",
            choices = choices,
            canReroll = opts.canReroll == true,
            skipText = opts.skipText,
        })
    end
    return choices
end

---重随当前待选列表
---@param pid integer
---@return table[]|nil
function Draft.reroll(pid)
    local pending = _pending[pid]
    if pending == nil or not pending.canReroll or (pending.canSelect and not pending.canSelect(pid)) then
        return nil
    end
    local curRerolls = pending.rerolls or 0
    if pending.maxRerolls ~= nil and curRerolls >= pending.maxRerolls then
        return nil
    end
    local nextRerolls = curRerolls + 1
    local stillCanReroll = pending.canReroll and (pending.maxRerolls == nil or nextRerolls < pending.maxRerolls)
    local savedSkipText = pending.skipText
    local savedOnSkip = pending.onSkip
    if pending.rebuildPool then
        Draft.registerPool(pending.poolId, pending.rebuildPool(pid, pending.choices))
    end
    local choices = Draft.roll(pid, {
        poolId = pending.poolId,
        count = pending.count,
        title = pending.title,
        filter = pending.filter,
        canReroll = stillCanReroll,
        maxRerolls = pending.maxRerolls,
        rebuildPool = pending.rebuildPool,
        canSelect = pending.canSelect,
        skipText = savedSkipText,
        onSkip = savedOnSkip,
        showUI = pending.showUI,
    })
    if _pending[pid] ~= nil then
        _pending[pid].rerolls = nextRerolls
        _pending[pid].canReroll = stillCanReroll
        _pending[pid].maxRerolls = pending.maxRerolls
    end
    Events.emit("ON_DRAFT_REROLLED", {
        pid = pid,
        poolId = pending.poolId,
        title = pending.title,
        choices = choices or {},
        canReroll = stillCanReroll,
        rerolls = nextRerolls,
    })
    return choices
end

---获取玩家当前待选列表
---@param pid integer
---@return table[]|nil
function Draft.getPending(pid)
    local rec = _pending[pid]
    return rec ~= nil and rec.choices or nil
end

---重新打开玩家当前尚未选完的三选一弹窗（防玩家误按 ESC/X 或切看面板后卡死）
---@param pid integer
---@return boolean
function Draft.reopen(pid)
    local rec = _pending[pid]
    if rec == nil or type(rec.choices) ~= "table" or #rec.choices == 0 then
        return false
    end
    return PanelDraft.show(pid, {
        title = rec.title or "选择强化",
        choices = rec.choices,
        canReroll = rec.canReroll == true,
        skipText = rec.skipText,
    })
end

---放弃本次选卡并触发可选 onSkip 回调（如保留当前进化形态换取属性）
---@param pid integer
---@param ctx table|nil
---@return boolean
function Draft.skip(pid, ctx)
    local pending = _pending[pid]
    if pending == nil or not pending.onSkip or (pending.canSelect and not pending.canSelect(pid)) then
        return false
    end
    _pending[pid] = nil
    if type(pending.onSkip) == "function" then
        pending.onSkip(pid, ctx or {}, pending)
    end
    Events.emit("ON_DRAFT_SKIPPED", {
        pid = pid,
        poolId = pending.poolId,
    })
    if pending.showUI then
        local lp = type(Bridge.Player.localPlayer) == "function" and Bridge.Player.localPlayer() or nil
        if lp ~= nil and Bridge.Player.idOf(lp) == pid then
            PanelDraft.close()
        end
    end
    return true
end

---玩家确认选择第 index 项（通常由 UiSync 同步回调驱动）
---@param pid integer
---@param index integer
---@param ctx table|nil
---@return boolean, table|nil
function Draft.pick(pid, index, ctx)
    local pending = _pending[pid]
    if pending == nil or (pending.canSelect and not pending.canSelect(pid)) then
        return false, nil
    end
    local item = pending.choices[index]
    if item == nil then
        return false, nil
    end

    _pending[pid] = nil
    local acq = ensureAcquired(pid)
    local previous = acq[item.id]
    acq[item.id] = (previous or 0) + 1

    -- 显式拒绝（如创建英雄失败）不消耗卡片。兼容没有返回值的既有奖励。
    if type(item.apply) == "function" and item.apply(pid, ctx or {}, item) == false then
        acq[item.id] = previous
        if not _pending[pid] then _pending[pid] = pending end
        return false, nil
    end
    Events.emit("ON_DRAFT_PICKED", {
        pid = pid,
        poolId = pending.poolId,
        index = index,
        item = item,
        stacks = acq[item.id],
    })

    if pending.showUI then
        local lp = type(Bridge.Player.localPlayer) == "function" and Bridge.Player.localPlayer() or nil
        if lp ~= nil and Bridge.Player.idOf(lp) == pid then
            PanelDraft.close()
        end
    end
    return true, item
end

function Draft.clear(pid)
    _pending[pid] = nil
    _acquired[pid] = nil
end

function Draft.reset()
    _pools = {}
    _pending = {}
    _acquired = {}
end

return Draft
