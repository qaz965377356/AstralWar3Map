---[L1] 纯 Lua 统一 Buff 引擎
---挂靠唯一中心计时器（0.1s 步进），承载元素附着、减速/冻结、护盾、波次词缀状态、
---英雄专属层数（维拉共鸣等）等全部临时状态，摆脱按技能硬编码的状态表。
---
---标准生命周期：
---  onAttach(handle)   挂载（写属性源 / 建特效 / 捕获基准值）
---  onTick(handle)     周期结算（interval 步进，可选）
---  onDetach(handle)   到期 / 被移除 / 单位死亡自动回收（恢复基准 / 删特效 / 摘属性源）
---
---联机确定性：时长按中心 tick 计数递减（不使用 os.clock，各端 tick 数一致），
---活跃 Buff 存于有序数组，派发用数字 for，严禁 pairs（防异步铁律）。
---同 key 重复 apply 默认「刷新时长 + 叠层」，旧 handle 原地续用，不重复挂载。
---
---表现层：key 在 config/buff_vfx_cfg 登记过的 buff，挂载成功后自动在目标身上挂常驻特效，
---到期/被移除/死亡时自动销毁；managed=true 的 key 只登记图标（特效由其生命周期回调自管）。

local Bridge = require "bridge.engine_bridge"

---@class BuffManager
local BuffManager = {}

local TICK = 0.1 -- 中心计时器步进（秒）

---@type table[] 活跃 Buff 有序数组（handle 列表；swap-remove 保持确定性）
local _active = {}
---@type table<unit, table<string, table>> unit -> key -> handle 快速索引
local _byUnit = {}
---@type table<unit, string[]> unit -> key 有序数组（遍历/清理用，防异步）
local _unitKeys = {}
local _inited = false

---@type table<string, integer> key -> 当前常驻特效数（并发上限用）
local _vfxCountByKey = {}
local _vfxTotal = 0
local _vfxProvider = nil

---注入增益表现配置提供者（解耦 core 与业务 config）
---@param provider fun():table|nil
function BuffManager.setVfxProvider(provider)
    _vfxProvider = provider
end

---读取增益表现登记表
---@return table|nil
local function vfxConfig()
    if type(_vfxProvider) == "function" then
        local ok, cfg = pcall(_vfxProvider)
        if ok and type(cfg) == "table" then
            return cfg
        end
    end
    return nil
end

local function emitBuffEvent(name, handle)
    local loaded = package.loaded["core.event_bus"]
    if type(loaded) == "table" and type(loaded.emit) == "function" then
        loaded.emit(name, handle)
    end
end

---@param key string
---@return table|nil
local function visualOf(key)
    local cfg = vfxConfig()
    return cfg ~= nil and cfg.visuals ~= nil and cfg.visuals[key] or nil
end

---为刚挂载的 buff 挂常驻特效（未登记 / managed / 已挂 / 超并发上限 时跳过）
local function attachVisual(handle)
    if handle.vfx ~= nil then
        return
    end
    local v = visualOf(handle.key)
    if v == nil or v.managed or v.model == nil or not (Bridge.Effect and Bridge.Effect.attach) then
        return
    end
    local cfg = vfxConfig()
    local caps = cfg.caps or {}
    local perKey = _vfxCountByKey[handle.key] or 0
    if _vfxTotal >= (caps.total or 120) or perKey >= (caps.perKey or 40) then
        return
    end
    local e = Bridge.Effect.attach(v.model, handle.target, v.point or "origin")
    if e ~= nil then
        handle.vfx = e
        _vfxTotal = _vfxTotal + 1
        _vfxCountByKey[handle.key] = perKey + 1
    end
end

---销毁 buff 的常驻特效
local function detachVisual(handle)
    local e = handle.vfx
    if e == nil then
        return
    end
    handle.vfx = nil
    _vfxTotal = math.max(0, _vfxTotal - 1)
    _vfxCountByKey[handle.key] = math.max(0, (_vfxCountByKey[handle.key] or 1) - 1)
    Bridge.Effect.destroy(e)
end

---登记单位的 key（有序，防重复）
local function addUnitKey(target, key)
    local keys = _unitKeys[target]
    if keys == nil then
        keys = {}
        _unitKeys[target] = keys
    end
    for i = 1, #keys do
        if keys[i] == key then
            return
        end
    end
    keys[#keys + 1] = key
end

---移除单位的 key
local function removeUnitKey(target, key)
    local keys = _unitKeys[target]
    if keys == nil then
        return
    end
    for i = 1, #keys do
        if keys[i] == key then
            keys[i] = keys[#keys]
            keys[#keys] = nil
            return
        end
    end
end

---将秒数换算为 tick 数（四舍五入，至少 1）
---@param seconds number
---@return integer
local function toTicks(seconds)
    return math.max(1, math.floor(seconds / TICK + 0.5))
end

---从有序数组中摘除 handle（swap-remove，顺序变化但不引入无序遍历）
local function removeFromActive(handle)
    for i = 1, #_active do
        if _active[i] == handle then
            _active[i] = _active[#_active]
            _active[#_active] = nil
            return
        end
    end
end

-- 原生 PauseUnit 只有一个开关；每个带 pausesUnit 的 Buff 各持有一份。
-- 不修改单位移速或指令。原本已经暂停的单位不由本系统恢复。
local pausesByUnit = {}
local function acquirePause(target)
    local held = pausesByUnit[target]
    if held then
        held.count = held.count + 1
        return
    end
    local owned = not Bridge.Unit.isPaused(target)
    pausesByUnit[target] = { count = 1, owned = owned }
    if owned then Bridge.Unit.setPaused(target, true) end
end

local function releasePause(target)
    local held = pausesByUnit[target]
    held.count = held.count - 1
    if held.count > 0 then return end
    pausesByUnit[target] = nil
    -- 尸体可能用同一句柄复活，因此不能按 isAlive 跳过；已移除的句柄则不能写。
    if held.owned and Bridge.Unit.typeId(target) ~= 0 then Bridge.Unit.setPaused(target, false) end
end

---执行卸载（调 onDetach + 清索引）
local function detach(handle)
    if handle.detached then
        return
    end
    handle.detached = true
    removeFromActive(handle)
    local idx = _byUnit[handle.target]
    if idx ~= nil and idx[handle.key] == handle then
        idx[handle.key] = nil
        removeUnitKey(handle.target, handle.key)
        local keys = _unitKeys[handle.target]
        if keys == nil or #keys == 0 then
            _byUnit[handle.target] = nil
            _unitKeys[handle.target] = nil
        end
    end
    if handle.def.pausesUnit then releasePause(handle.target) end
    detachVisual(handle)
    if handle.def.onDetach ~= nil then
        local ok, err = pcall(handle.def.onDetach, handle)
        if not ok then
            Bridge.Log.error("[Buff] onDetach " .. tostring(handle.key) .. " 失败: " .. tostring(err))
        end
    end
    emitBuffEvent("ON_BUFF_DETACH", handle)
end

---向目标施加 Buff
---def = {
---   key        string   同类互斥/刷新标识（必填）
---   duration   number   持续秒数（必填）
---   interval   number|nil onTick 周期（秒，0.1 的整数倍）
---   maxStacks  integer|nil 层数上限（默认 1）
---   stackDelta integer|nil 重复 apply 每次叠层数（默认 0：仅刷新时长）
---   data       table|nil 附加数据（挂到 handle.data）
---   onAttach/onRefresh/onTick/onDetach function|nil 生命周期回调（handle 为入参）
--- }
---@param target unit
---@param def table
---@return table|nil handle（目标无效时为 nil）
function BuffManager.apply(target, def)
    if target == nil or target == 0 or type(def) ~= "table" or def.key == nil then
        return nil
    end
    local idx = _byUnit[target]
    if idx == nil then
        idx = {}
        _byUnit[target] = idx
    end
    local handle = idx[def.key]
    if handle ~= nil and not handle.detached then
        -- 刷新：时长重置为满（与原元素附着刷新语义一致，取 max 防短时长缩短剩余时间）+ 叠层
        local fullTicks = toTicks(def.duration)
        if fullTicks > handle.expireTick then
            handle.expireTick = fullTicks
        end
        local maxStacks = def.maxStacks or handle.def.maxStacks or 1
        handle.stacks = math.min(handle.stacks + (def.stackDelta or 0), maxStacks)
        -- 首次挂载时若因并发上限跳过了特效，刷新时再尝试补挂
        attachVisual(handle)
        if def.onRefresh ~= nil then
            local ok, err = pcall(def.onRefresh, handle)
            if not ok then
                Bridge.Log.error("[Buff] onRefresh " .. tostring(def.key) .. " 失败: " .. tostring(err))
            end
        end
        return handle
    end

    handle = {
        target = target,
        key = def.key,
        def = def,
        expireTick = toTicks(def.duration),
        stacks = 1,
        tickCount = 0,
        nextTickIn = def.interval ~= nil and toTicks(def.interval) or nil,
        data = def.data,
        detached = false,
    }
    idx[def.key] = handle
    addUnitKey(target, def.key)
    _active[#_active + 1] = handle
    if def.pausesUnit then acquirePause(target) end -- 同 key 刷新走前面的分支，不重复持有
    if def.onAttach ~= nil then
        local ok, err = pcall(def.onAttach, handle)
        if not ok then
            Bridge.Log.error("[Buff] onAttach " .. tostring(def.key) .. " 失败: " .. tostring(err))
            detach(handle)
            return nil
        end
    end
    attachVisual(handle)
    emitBuffEvent("ON_BUFF_APPLY", handle)
    return handle
end

---按驱散类型移除目标身上的 Buff（dispelType 为 nil 时不限制类型）
---@param target unit
---@param dispelType string|nil 如 "debuff" / "buff" / "magic"
---@param maxCount integer|nil 最多驱散数量（nil 表示全部）
---@return integer removed
function BuffManager.dispel(target, dispelType, maxCount)
    if target == nil or target == 0 then
        return 0
    end
    local keys = _unitKeys[target]
    if keys == nil then
        return 0
    end
    local snapshot = {}
    for i = 1, #keys do
        snapshot[i] = keys[i]
    end
    local removed = 0
    for i = 1, #snapshot do
        if maxCount ~= nil and removed >= maxCount then
            break
        end
        local idx = _byUnit[target]
        local h = idx ~= nil and idx[snapshot[i]] or nil
        if h ~= nil and not h.detached then
            local matches = dispelType == nil or h.def.dispelType == dispelType
            if not matches and dispelType ~= nil then
                local v = visualOf(h.key)
                if v ~= nil and v.kind == dispelType then
                    matches = true
                end
            end
            if matches then
                detach(h)
                removed = removed + 1
            end
        end
    end
    return removed
end

---读取目标身上「可见」的状态（已登记表现的 buff；有序数组快照，纯读，供状态栏 UI 使用）
---@param target unit
---@return table[] { key, name, kind, icon, tip, remain, stacks }
function BuffManager.listVisual(target)
    local out = {}
    if target == nil or target == 0 then
        return out
    end
    local keys = _unitKeys[target]
    if keys == nil then
        return out
    end
    local idx = _byUnit[target]
    if idx == nil then
        return out
    end
    for i = 1, #keys do
        local h = idx[keys[i]]
        if h ~= nil and not h.detached then
            local v = visualOf(h.key)
            if v ~= nil then
                local name, icon = v.name, v.icon
                local byData = v.byData
                if byData ~= nil and h.data ~= nil and byData[h.data[byData.field]] ~= nil then
                    local alt = byData[h.data[byData.field]]
                    name = alt.name or name
                    icon = alt.icon or icon
                end
                out[#out + 1] = {
                    key = h.key,
                    name = name or h.key,
                    kind = v.kind or "buff",
                    icon = icon,
                    tip = v.tip,
                    remain = math.max(0, h.expireTick * TICK),
                    stacks = h.stacks or 1,
                    hideRemain = v.noCountdown == true,
                }
            end
        end
    end
    return out
end

---查询目标身上某 buff 是否带有常驻特效（测试/审计用）
---@param target unit
---@param key string
---@return boolean
function BuffManager.hasVisual(target, key)
    local idx = _byUnit[target]
    local h = idx ~= nil and idx[key] or nil
    return h ~= nil and not h.detached and h.vfx ~= nil
end

---当前常驻 buff 特效总数（测试/审计用）
---@return integer
function BuffManager.visualCount()
    return _vfxTotal
end

---移除目标身上指定 key 的 Buff
---@param target unit
---@param key string
function BuffManager.remove(target, key)
    local idx = _byUnit[target]
    if idx ~= nil and idx[key] ~= nil then
        detach(idx[key])
    end
end

---读取目标身上指定 key 的 Buff handle（不存在或已过期返回 nil）
---@param target unit
---@param key string
---@return table|nil
function BuffManager.get(target, key)
    local idx = _byUnit[target]
    local handle = idx ~= nil and idx[key] or nil
    if handle ~= nil and not handle.detached then
        return handle
    end
    return nil
end

---读取目标身上全部活跃 Buff（有序数组快照；UI 展示/测试用）
---@param target unit
---@return table[]
function BuffManager.list(target)
    local out = {}
    local keys = _unitKeys[target]
    if keys ~= nil then
        for i = 1, #keys do
            local h = _byUnit[target][keys[i]]
            if h ~= nil and not h.detached then
                out[#out + 1] = h
            end
        end
    end
    return out
end

---查询单位当前是否正被 Buff 层或原生暂停控制（供蓄力等读条状态做硬控中断检查）
---@param target unit
---@return boolean
function BuffManager.isPaused(target)
    if target == nil or target == 0 then
        return false
    end
    local held = pausesByUnit[target]
    if held ~= nil and held.count > 0 then
        return true
    end
    return Bridge.Unit.isPaused(target) == true
end

---移除目标身上全部 Buff（死亡/移除单位时调用）
---@param target unit
function BuffManager.removeAll(target)
    local keys = _unitKeys[target]
    if keys == nil then
        return
    end
    -- 先收集再卸载，避免遍历中修改（防异步铁律）
    local snapshot = {}
    for i = 1, #keys do
        snapshot[i] = keys[i]
    end
    for i = 1, #snapshot do
        local h = _byUnit[target] ~= nil and _byUnit[target][snapshot[i]] or nil
        if h ~= nil then
            detach(h)
        end
    end
    if _byUnit[target] ~= nil and #(_unitKeys[target] or {}) == 0 then
        _byUnit[target] = nil
        _unitKeys[target] = nil
    end
end

---活跃 Buff 总数（审计/测试用）
---@return integer
function BuffManager.countActive()
    return #_active
end

---初始化：中心 0.1s tick + 死亡自动回收
function BuffManager.init()
    if _inited then
        return
    end
    _inited = true

    Bridge.Timer.every(TICK, function()
        -- 快照遍历：防 onTick / onDetach 引发 swap-remove 导致漏检、重复 tick 或空引用
        local snap = {}
        for i = 1, #_active do
            snap[i] = _active[i]
        end
        for i = 1, #snap do
            local handle = snap[i]
            if handle ~= nil and not handle.detached then
                handle.expireTick = handle.expireTick - 1
                local expired = handle.expireTick <= 0
                local dead = not Bridge.Unit.isAlive(handle.target)
                if expired or dead then
                    detach(handle)
                elseif handle.nextTickIn ~= nil then
                    handle.tickCount = handle.tickCount + 1
                    handle.nextTickIn = handle.nextTickIn - 1
                    if handle.nextTickIn <= 0 then
                        handle.nextTickIn = toTicks(handle.def.interval)
                        if handle.def.onTick ~= nil then
                            local ok, stop = pcall(handle.def.onTick, handle)
                            if not ok then
                                Bridge.Log.error("[Buff] onTick " .. tostring(handle.key)
                                    .. " 失败: " .. tostring(stop))
                            elseif stop == false and not handle.detached then
                                detach(handle)
                            end
                        end
                    end
                end
            end
        end
    end)

    -- 死亡自动回收：onDetach 负责恢复基准值（回调内自行判断 isAlive 跳过恢复动作）
    Bridge.Event.onUnitDeath(function(dyingUnit)
        BuffManager.removeAll(dyingUnit)
    end)

    Bridge.Log.info("[BuffManager] 统一 Buff 引擎就绪（中心 0.1s tick）")
end

return BuffManager
