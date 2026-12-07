---事件总线与原生 War3 触发器桥接模块
---统一按事件类别复用单个全局触发器，避免重复创建 trigger 句柄

local jass = require "jass.common"
local Log = require "xg.log"
local Util = require "xg.util"

---@class CoreEvent
local Event = {}

---@type table<string, table<integer, fun(...)>>
local _listeners = {}
local _nextId = 0
local _nativeInited = {}

---注册自定义事件监听器
---@param name string 事件名称
---@param fn fun(...) 回调函数
---@return fun() 取消监听函数
function Event.on(name, fn)
    local bucket = _listeners[name]
    if bucket == nil then
        bucket = {}
        _listeners[name] = bucket
    end
    _nextId = _nextId + 1
    local id = _nextId
    bucket[id] = fn

    return function()
        if bucket[id] ~= nil then
            bucket[id] = nil
        end
    end
end

---派发自定义事件
---@param name string 事件名称
---@param ... any 事件参数
function Event.emit(name, ...)
    local bucket = _listeners[name]
    if bucket == nil then
        return
    end
    for _, cb in Util.safePairs(bucket) do
        xpcall(cb, Log.errorHandle, ...)
    end
end

---确保某类玩家单位原生事件只创建一次全局触发器
---@param key string 内部事件键名
---@param eventType playerunitevent 原生玩家单位事件常量
---@param extractor fun() 事件触发时的数据提取与派发函数
local function ensurePlayerUnitTrigger(key, eventType, extractor)
    if _nativeInited[key] then
        return
    end
    _nativeInited[key] = true

    local trig = jass.CreateTrigger()
    for i = 0, 15 do
        jass.TriggerRegisterPlayerUnitEvent(trig, jass.Player(i), eventType, nil)
    end
    jass.TriggerAddAction(trig, function()
        xpcall(extractor, Log.errorHandle)
    end)
end

---监听任意单位死亡事件
---@param fn fun(dyingUnit:unit, killingUnit:unit)
---@return fun() 取消监听函数
function Event.onUnitDeath(fn)
    ensurePlayerUnitTrigger("native.unit_death", jass.EVENT_PLAYER_UNIT_DEATH, function()
        Event.emit("native.unit_death", jass.GetTriggerUnit(), jass.GetKillingUnit())
    end)
    return Event.on("native.unit_death", fn)
end

---监听任意单位受到攻击事件
---@param fn fun(attackedUnit:unit, attacker:unit)
---@return fun() 取消监听函数
function Event.onUnitAttacked(fn)
    ensurePlayerUnitTrigger("native.unit_attacked", jass.EVENT_PLAYER_UNIT_ATTACKED, function()
        Event.emit("native.unit_attacked", jass.GetTriggerUnit(), jass.GetAttacker())
    end)
    return Event.on("native.unit_attacked", fn)
end

---监听单位施放技能效果事件
---@param abilityIdOrNil integer|string|nil 指定技能ID；为 nil 时监听所有技能
---@param fn fun(caster:unit, abilityId:integer, targetX:number, targetY:number, targetUnit:unit|nil)
---@return fun() 取消监听函数
function Event.onSpellEffect(abilityIdOrNil, fn)
    ensurePlayerUnitTrigger("native.spell_effect", jass.EVENT_PLAYER_UNIT_SPELL_EFFECT, function()
        Event.emit(
            "native.spell_effect",
            jass.GetSpellAbilityUnit(),
            jass.GetSpellAbilityId(),
            jass.GetSpellTargetX(),
            jass.GetSpellTargetY(),
            jass.GetSpellTargetUnit()
        )
    end)
    if abilityIdOrNil == nil then
        return Event.on("native.spell_effect", fn)
    end
    local targetAbilId = Util.s2id(abilityIdOrNil)
    return Event.on("native.spell_effect", function(caster, abilId, tx, ty, tu)
        if abilId == targetAbilId then
            fn(caster, abilId, tx, ty, tu)
        end
    end)
end

---监听单位施法结束/提前打断事件（引导类 ANcl 蓄力释放用）
---@param abilityIdOrNil integer|string|nil 指定技能ID；为 nil 时监听所有技能
---@param fn fun(caster:unit, abilityId:integer)
---@return fun() 取消监听函数
function Event.onSpellEndCast(abilityIdOrNil, fn)
    local evEndCast = jass.EVENT_PLAYER_UNIT_SPELL_ENDCAST
    if evEndCast == nil and type(jass.ConvertPlayerUnitEvent) == "function" then
        -- common.j：EVENT_PLAYER_UNIT_SPELL_ENDCAST = 275
        evEndCast = jass.ConvertPlayerUnitEvent(275)
    end
    if evEndCast == nil then
        return function() end
    end
    ensurePlayerUnitTrigger("native.spell_endcast", evEndCast, function()
        Event.emit(
            "native.spell_endcast",
            jass.GetSpellAbilityUnit(),
            jass.GetSpellAbilityId()
        )
    end)
    if abilityIdOrNil == nil then
        return Event.on("native.spell_endcast", fn)
    end
    local targetAbilId = Util.s2id(abilityIdOrNil)
    return Event.on("native.spell_endcast", function(caster, abilId)
        if abilId == targetAbilId then
            fn(caster, abilId)
        end
    end)
end

---监听单位拾取物品事件
---@param fn fun(unit:unit, item:item, itemId:integer)
---@return fun() 取消监听函数
function Event.onPickupItem(fn)
    ensurePlayerUnitTrigger("native.pickup_item", jass.EVENT_PLAYER_UNIT_PICKUP_ITEM, function()
        local it = jass.GetManipulatedItem()
        local itemId = it ~= nil and jass.GetItemTypeId(it) or 0
        Event.emit("native.pickup_item", jass.GetManipulatingUnit(), it, itemId)
    end)
    return Event.on("native.pickup_item", fn)
end

---监听单位丢弃物品事件
---@param fn fun(unit:unit, item:item, itemId:integer)
---@return fun() 取消监听函数
function Event.onDropItem(fn)
    if jass.EVENT_PLAYER_UNIT_DROP_ITEM == nil then
        return function() end
    end
    ensurePlayerUnitTrigger("native.drop_item", jass.EVENT_PLAYER_UNIT_DROP_ITEM, function()
        local it = jass.GetManipulatedItem()
        local itemId = it ~= nil and jass.GetItemTypeId(it) or 0
        Event.emit("native.drop_item", jass.GetManipulatingUnit(), it, itemId)
    end)
    return Event.on("native.drop_item", fn)
end

---监听商店售出物品事件（任意玩家从带「出售物品」能力的单位处购买成功）
---@param fn fun(sellingUnit:unit, buyingUnit:unit, soldItem:item, itemId:integer)
---@return fun() 取消监听函数
function Event.onSellItem(fn)
    ensurePlayerUnitTrigger("native.sell_item", jass.EVENT_PLAYER_UNIT_SELL_ITEM, function()
        local it = jass.GetSoldItem()
        local itemId = it ~= nil and jass.GetItemTypeId(it) or 0
        Event.emit("native.sell_item", jass.GetSellingUnit(), jass.GetBuyingUnit(), it, itemId)
    end)
    return Event.on("native.sell_item", fn)
end

---监听英雄升级事件
---@param fn fun(hero:unit)
---@return fun() 取消监听函数
function Event.onHeroLevelUp(fn)
    ensurePlayerUnitTrigger("native.hero_level", jass.EVENT_PLAYER_HERO_LEVEL, function()
        Event.emit("native.hero_level", jass.GetTriggerUnit())
    end)
    return Event.on("native.hero_level", fn)
end

---监听玩家断线/离开游戏事件（EVENT_PLAYER_LEAVE）
---@param fn fun(player:player) 回调函数
---@return fun() 取消监听函数
function Event.onPlayerLeave(fn)
    local evLeave = jass.EVENT_PLAYER_LEAVE
    if evLeave == nil and type(jass.ConvertPlayerEvent) == "function" then
        evLeave = jass.ConvertPlayerEvent(11)
    end
    if evLeave == nil then
        return function() end
    end
    if not _nativeInited["native.player_leave"] then
        _nativeInited["native.player_leave"] = true
        local trig = jass.CreateTrigger()
        for i = 0, 15 do
            jass.TriggerRegisterPlayerEvent(trig, jass.Player(i), evLeave)
        end
        jass.TriggerAddAction(trig, function()
            xpcall(function()
                Event.emit("native.player_leave", jass.GetTriggerPlayer())
            end, Log.errorHandle)
        end)
    end
    return Event.on("native.player_leave", fn)
end

---监听玩家聊天指令
---@param prefix string 匹配文本或前缀
---@param exact boolean 是否精确匹配（false 时严格校验前缀）
---@param fn fun(player:player, fullText:string) 回调函数
---@return trigger 创建的聊天触发器句柄
function Event.onChat(prefix, exact, fn)
    local trig = jass.CreateTrigger()
    local isExact = exact == true
    for i = 0, 15 do
        jass.TriggerRegisterPlayerChatEvent(trig, jass.Player(i), prefix, isExact)
    end
    jass.TriggerAddAction(trig, function()
        local p = jass.GetTriggerPlayer()
        local msg = jass.GetEventPlayerChatString() or ""
        if not isExact and string.sub(msg, 1, #prefix) ~= prefix then
            return
        end
        xpcall(fn, Log.errorHandle, p, msg)
    end)
    return trig
end

return Event
