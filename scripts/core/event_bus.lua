---[L1] 全局事件总线（七大核心钩子）
---所有玩法系统（肉鸽天赋 / 暗金装备特效 / 英雄被动 / 波次词缀 / 挑战统计）通过订阅
---标准钩子实现解耦，禁止业务模块互相 require 形成网状依赖。
---
---钩子清单：
---  ON_DAMAGE_PRE(ctx)                伤害计算前（护盾吸收 / 增减伤 / 元素转化）
---  ON_DAMAGE_POST(ctx)               伤害结算后（暗金特效触发 / 伤害统计 / 亡语）
---  ON_ELEMENT_REACT(ctx)             元素反应触发（维拉共鸣叠层 / 试炼碑计数 / 反应天赋）
---  ON_UNIT_KILL(ctx)                 敌方单位被击杀（掉落 / 词缀亡语 / 挑战与悬赏结算）
---  ON_SPELL_CAST(ctx)                英雄施法（冷却缩减 / 施法联动天赋 / 白板技能派发）
---  ON_EQUIP_CHANGED(pid, slot, oldItem, newItem)  装备穿脱 / 升星 / 洗炼（属性池重算 + UI 刷新）
---  ON_WAVE_STATE(waveNum, phase, affixes)        波次状态切换（prepare / spawn / clear / reward）
---
---联机防异步铁律：监听器一律有序数组 + 数字 for 派发，严禁 pairs。
---ctx 为每次事件新建的普通表，订阅方只读；需要修改伤害走向的字段见 damage_pipeline 注释。

---@class EventBus
local EventBus = {}

local Bridge = require "bridge.engine_bridge"

---@type table<string, { fn:function, prio:number, seq:integer }[]> 事件名 -> 有序监听器数组
local _listeners = {}
local _seq = 0

---订阅事件（支持可选优先级：数值越大越先执行，同优先级按注册顺序；严禁无序遍历）
---@param name string 事件名（ON_DAMAGE_PRE 等核心钩子或自定义字符串事件）
---@param fn function 监听函数
---@param priority number|nil 优先级（默认 0）
---@return function 取消订阅函数
function EventBus.on(name, fn, priority)
    if type(name) ~= "string" or type(fn) ~= "function" then
        return function() end
    end
    local prio = tonumber(priority) or 0
    _seq = _seq + 1
    local rec = { fn = fn, prio = prio, seq = _seq }
    local list = _listeners[name]
    if list == nil then
        list = { rec }
        _listeners[name] = list
    else
        local inserted = false
        for i = 1, #list do
            if prio > list[i].prio then
                table.insert(list, i, rec)
                inserted = true
                break
            end
        end
        if not inserted then
            list[#list + 1] = rec
        end
    end
    return function()
        for i = #list, 1, -1 do
            if list[i] == rec then
                table.remove(list, i)
            end
        end
    end
end

---派发事件（有序数组 + 数字 for；单个监听器出错只记日志不影响后续）
---@param name string
---@param ... any 事件参数
function EventBus.emit(name, ...)
    local list = _listeners[name]
    if list == nil or #list == 0 then
        return
    end
    local snap = {}
    for i = 1, #list do
        snap[i] = list[i].fn
    end
    for i = 1, #snap do
        local ok, err = pcall(snap[i], ...)
        if not ok then
            Bridge.Log.error("[EventBus] 事件 " .. name .. " 监听器执行失败: " .. tostring(err))
        end
    end
end

---读取事件当前监听器数量（测试/审计用）
---@param name string
---@return integer
function EventBus.count(name)
    local list = _listeners[name]
    return list ~= nil and #list or 0
end

------------------------------------------------------------------
-- 语义化派发辅助：新钩子与旧版字符串事件同时派发，存量监听零迁移
------------------------------------------------------------------

---敌方单位被击杀
---@param ctx { killer:unit|nil, victim:unit, kind:string, wave:integer|nil }
function EventBus.emitUnitKill(ctx)
    EventBus.emit("ON_UNIT_KILL", ctx)
    -- 旧版通道：kind = normal/elite/boss/finalboss/enemyhero/challenge
    EventBus.emit("enemy.killed", ctx.kind)
end

---波次状态切换
---@param waveNum integer 当前波数
---@param phase string prepare|spawn|clear|reward
---@param affixes string[]|nil 本波词缀 key 列表
---@param seconds number|nil prepare 阶段的倒计时秒数（旧版通道透传）
function EventBus.emitWaveState(waveNum, phase, affixes, seconds)
    EventBus.emit("ON_WAVE_STATE", waveNum, phase, affixes)
    if phase == "prepare" then
        -- 旧版通道：倒计时开始（存量监听方 events.lua 等）
        EventBus.emit("wave.countdown", waveNum, seconds)
    end
end

Bridge.Log.info("[EventBus] 全局事件总线就绪")

return EventBus
