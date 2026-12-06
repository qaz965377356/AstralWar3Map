---[L1] 原生普攻落地守卫与伤害吸收/免死补偿工具
---从 equip_system 抽离：任何模式（即便未安装防守装备系统）调用 Damage.fire 时均可防止自身系统伤害
---回流触发原生受击回调；同时提供护盾吸收/致死拦截的统一引擎补偿算法。

local Bridge = require "bridge.engine_bridge"
local Match = require "core.match_state"

---@class CoreCombatNative
local CombatNative = {}

local _guardDepth = 0
local _watched = {}
local _cushionState = {} -- unit -> { oldMax = number, pending = integer }

---开启/关闭系统内部伤害守卫（支持嵌套调用）
---@param flag boolean
function CombatNative.markSystemDamage(flag)
    if flag == true then
        _guardDepth = _guardDepth + 1
    elseif _guardDepth > 0 then
        _guardDepth = _guardDepth - 1
    end
end

---当前是否处于系统伤害守卫中
---@return boolean
function CombatNative.isSystemDamage()
    return _guardDepth > 0
end

---当前守卫深度（测试/审计用）
---@return integer
function CombatNative.guardDepth()
    return _guardDepth
end

---为单位绑定原生受击落地回调（自动屏蔽系统伤害守卫与终局状态，且避免重复挂载）
---@param unit unit
---@param handler fun(amount:number, source:unit, target:unit)
---@return function unsub
function CombatNative.watchUnit(unit, handler)
    if unit == nil or unit == 0 or type(handler) ~= "function" or type(Bridge.onUnitDamaged) ~= "function" then
        return function() end
    end
    if _watched[unit] ~= nil then
        _watched[unit]()
        _watched[unit] = nil
    end
    local unsub = Bridge.onUnitDamaged(unit, function(amount, source, target)
        if Match.isOver() or _guardDepth > 0 then
            return
        end
        handler(amount, source, target)
    end)
    _watched[unit] = unsub
    return function()
        if _watched[unit] == unsub then
            _watched[unit] = nil
        end
        if type(unsub) == "function" then
            unsub()
        end
    end
end

---补偿原生受击中的护盾吸收或免死扣血（规避 EVENT_UNIT_DAMAGED 先触发后扣血的引擎机制）
---@param target unit
---@param amount number 原始即将落地伤害
---@param absorbed number 吸收量
---@param preventLethal boolean|nil 是否触发免死锁血 1 点
function CombatNative.applyDamageAbsorption(target, amount, absorbed, preventLethal)
    if target == nil or target == 0 or not Bridge.Unit.isAlive(target) then
        return
    end
    local rawAmt = amount or 0
    local effAbsorbed = math.min(rawAmt, math.max(0, absorbed or 0))
    if effAbsorbed <= 0 and not preventLethal then
        return
    end
    local curHp = Bridge.Unit.getHp(target)
    local maxHp = Bridge.Unit.getMaxHp(target)
    local effective = rawAmt - effAbsorbed
    local netSurvivable = (curHp - effective) > 0.5
    -- 仅当需要免死或净伤害可存活时才防止原生伤害误杀；若扣除护盾后依然致死且不免死，让单位正常死亡
    if not preventLethal and not netSurvivable then
        return
    end
    local rawWouldKill = (curHp - rawAmt) <= 0.5
    if preventLethal or rawWouldKill then
        local targetHp = preventLethal and math.max(1, math.min(maxHp, curHp - effective)) or math.min(maxHp, math.max(1, curHp - effective))
        if preventLethal and (curHp - effective) <= 0.5 then
            targetHp = 1
        end
        local cs = _cushionState[target]
        if cs == nil then
            cs = { oldMax = maxHp, pending = 0, raised = false }
            _cushionState[target] = cs
        end
        cs.pending = cs.pending + 1
        local needHp = rawAmt + 2
        if needHp > Bridge.Unit.getMaxHp(target) then
            cs.raised = true
            Bridge.Unit.setMaxHp(target, rawAmt + 10, true)
        else
            Bridge.Unit.setHp(target, math.min(Bridge.Unit.getMaxHp(target), needHp))
        end
        Bridge.Timer.after(0, function()
            local curCs = _cushionState[target]
            if curCs ~= nil then
                curCs.pending = curCs.pending - 1
                if curCs.pending <= 0 then
                    _cushionState[target] = nil
                    if Bridge.Unit.isAlive(target) then
                        if curCs.raised then
                            Bridge.Unit.setMaxHp(target, curCs.oldMax, false)
                        end
                        Bridge.Unit.setHp(target, math.min(curCs.oldMax, targetHp))
                    end
                end
            elseif Bridge.Unit.isAlive(target) then
                Bridge.Unit.setHp(target, targetHp)
            end
        end)
    elseif curHp + effAbsorbed <= maxHp then
        Bridge.Unit.heal(target, effAbsorbed)
    else
        Bridge.Timer.after(0, function()
            if Bridge.Unit.isAlive(target) then
                Bridge.Unit.heal(target, effAbsorbed)
            end
        end)
    end
end

---重置守卫状态（测试用）
function CombatNative.reset()
    _guardDepth = 0
    _watched = {}
    _cushionState = {}
end

return CombatNative