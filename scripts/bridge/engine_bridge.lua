---[L0.5] 引擎桥接层（多平台/底层访问唯一入口）
---业务代码（core / modules / ui）禁止直接调用 jass / japi / kkapi，
---所有引擎能力（计时器、受伤拦截、技能 CD 与图标改写、UI Frame、同步、音效、特效）
---必须通过本模块访问。本层职责：
---  1) 门面转发 xg 框架稳定能力（Timer / Board / Sync / UI / Util / Log）
---  2) 收编业务裸调：单位/英雄属性、指令、商店货架、受伤落地事件（onUnitDamaged）
---  3) 新增护栏：音效节流 PlaySoundSafe/PlaySoundAt、特效并发熔断、DEBUG_RESOURCE_AUDIT 资源审计
---  4) 技能实例数据写入（CD / 图标 / 标题 / 描述，KKWE japi 扩展，不可用时安全降级）
---  5) jass / japi 白名单代理：仅放行白名单内的底层访问，其余直接报错（防 API 幻觉）

local XG = require "xg.init"

---@class Bridge
local Bridge = {}

-- 开发期调试开关（发布/联机环境保持关闭）
Bridge.DEBUG_MODE = false
Bridge.DEBUG_RESOURCE_AUDIT = false

local jass = XG.jass
local japi = XG.japi

local function japiFn(name)
    if japi ~= nil and type(japi[name]) == "function" then
        return japi[name]
    end
    return nil
end

------------------------------------------------------------------
-- 门面直通（稳定能力）
------------------------------------------------------------------
Bridge.Timer = XG.Timer
Bridge.Board = XG.Board
Bridge.Sync = XG.Sync
-- UI：门面直通 + 本层追加的原生框架封装（见下方「原生界面框架桥接」），不改动 xg 模块本体
Bridge.UI = setmetatable({}, { __index = XG.UI })
Bridge.Util = XG.Util
Bridge.Log = XG.Log
-- Event：门面直通 + 本层追加 ESC 与可选热键事件封装，不改动 xg/ 只读模块
Bridge.Event = setmetatable({}, { __index = XG.Event })

local _escHandlers = {}
local _escTrigger = nil

---监听玩家按下 ESC（原生 EVENT_PLAYER_END_CINEMATIC，跨版本 100% 可用）
---@param fn fun(p:player)
---@return fun() 取消监听
function Bridge.Event.onEsc(fn)
    if type(fn) ~= "function" then
        return function() end
    end
    if _escTrigger == nil and type(jass.CreateTrigger) == "function"
        and type(jass.TriggerRegisterPlayerEvent) == "function" then
        local evEsc = jass.EVENT_PLAYER_END_CINEMATIC
        if evEsc == nil and type(jass.ConvertPlayerEvent) == "function" then
            evEsc = jass.ConvertPlayerEvent(17)
        end
        if evEsc ~= nil then
            local trig = jass.CreateTrigger()
            for i = 0, 15 do
                jass.TriggerRegisterPlayerEvent(trig, jass.Player(i), evEsc)
            end
            jass.TriggerAddAction(trig, function()
                local p = jass.GetTriggerPlayer()
                local snap = {}
                for i = 1, #_escHandlers do snap[i] = _escHandlers[i] end
                for i = 1, #snap do
                    xpcall(snap[i], Bridge.Log.errorHandle, p)
                end
            end)
            _escTrigger = trig
        end
    end
    _escHandlers[#_escHandlers + 1] = fn
    return function()
        for i = #_escHandlers, 1, -1 do
            if _escHandlers[i] == fn then
                table.remove(_escHandlers, i)
            end
        end
    end
end

local _keyHandlers = {}
local _keyDispatchers = {}
-- 禁止绑定的系统危险/冲突键码：
-- 0x73=F4 (Alt+F4 关闭窗口时触发帧操作会闪退)
-- 0x75=F6 (War3 原生快速保存)
-- 0x79=F10 (系统菜单) / 0x7A=F11 (盟友) / 0x7B=F12 (消息记录)
local FORBIDDEN_HOTKEYS = {
    [0x73] = "F4",
    [0x75] = "F6",
    [0x79] = "F10",
    [0x7A] = "F11",
    [0x7B] = "F12",
}
local MODIFIER_VKS = { 0x10, 0x11, 0x12, 0xA4, 0xA5 } -- Shift / Ctrl / Alt / LAlt / RAlt

local function isAnyModifierDown()
    if japi == nil or type(japi.DzIsKeyDown) ~= "function" then
        return false
    end
    for i = 1, #MODIFIER_VKS do
        local ok, down = pcall(japi.DzIsKeyDown, MODIFIER_VKS[i])
        if ok and down == true then
            return true
        end
    end
    return false
end

---监听本地键盘按下事件（KKWE DzTriggerRegisterKeyEventByCode，纯本地异步；不可用时静默降级）
---回调仅允许切换本地 UI 或发送 UiSync.request，禁止直接改同步游戏状态。
---硬屏蔽 F4/F6/F10/F11/F12 及 Alt/Ctrl/Shift 组合键，避免 Alt+F4 闪退与原生快捷键冲突。
---@param vkCode integer Windows 虚拟键码（如 F2=0x71, F3=0x72, F5=0x74, F7=0x76, V=0x56, T=0x54）
---@param fn fun()
---@return fun() 取消监听
function Bridge.Event.onKeyDown(vkCode, fn)
    if type(vkCode) ~= "number" or type(fn) ~= "function" then
        return function() end
    end
    if FORBIDDEN_HOTKEYS[vkCode] ~= nil then
        Bridge.Log.warn("[Bridge] 拒绝绑定受保护系统热键:", FORBIDDEN_HOTKEYS[vkCode])
        return function() end
    end
    local bucket = _keyHandlers[vkCode]
    if bucket == nil then
        bucket = {}
        _keyHandlers[vkCode] = bucket
    end
    bucket[#bucket + 1] = fn

    if _keyDispatchers[vkCode] == nil and japi ~= nil
        and type(japi.DzTriggerRegisterKeyEventByCode) == "function" then
        local dispatcher = function()
            -- 游戏窗口未激活时不响应热键
            if type(japi.DzIsWindowActive) == "function" then
                local okWin, active = pcall(japi.DzIsWindowActive)
                if okWin and active == false then
                    return
                end
            end
            -- 聊天输入框打开时不响应热键，防止打字误触
            if type(japi.DzIsChatBoxOpen) == "function" then
                local okChat, isOpen = pcall(japi.DzIsChatBoxOpen)
                if okChat and isOpen == true then
                    return
                end
            end
            -- 按住 Alt / Ctrl / Shift 组合键时不触发单键热键（彻底杜绝 Alt 组合误触）
            if isAnyModifierDown() then
                return
            end
            local list = _keyHandlers[vkCode]
            if list == nil then
                return
            end
            local snap = {}
            for i = 1, #list do snap[i] = list[i] end
            for i = 1, #snap do
                xpcall(snap[i], Bridge.Log.errorHandle)
            end
        end
        _keyDispatchers[vkCode] = dispatcher
        pcall(japi.DzTriggerRegisterKeyEventByCode, nil, vkCode, 1, false, dispatcher)
    end

    return function()
        local list = _keyHandlers[vkCode]
        if list ~= nil then
            for i = #list, 1, -1 do
                if list[i] == fn then
                    table.remove(list, i)
                end
            end
        end
    end
end

local _targetOrderHandlers = {}
local _targetOrderTrigger = nil

---监听单位发布目标指令事件（同步事件，EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER）
---回调签名：fn(unit, orderId, targetUnit, targetItem)
---@param fn fun(u:unit, orderId:integer, targetUnit:unit|nil, targetItem:item|nil)
---@return fun() 取消监听
function Bridge.Event.onTargetOrder(fn)
    if type(fn) ~= "function" then
        return function() end
    end
    if _targetOrderTrigger == nil and type(jass.CreateTrigger) == "function"
        and type(jass.TriggerRegisterPlayerUnitEvent) == "function" then
        local ev = jass.EVENT_PLAYER_UNIT_ISSUED_TARGET_ORDER
        if ev == nil and type(jass.ConvertPlayerUnitEvent) == "function" then
            ev = jass.ConvertPlayerUnitEvent(40)
        end
        if ev ~= nil then
            local trig = jass.CreateTrigger()
            for i = 0, 15 do
                jass.TriggerRegisterPlayerUnitEvent(trig, jass.Player(i), ev, nil)
            end
            jass.TriggerAddAction(trig, function()
                local u = jass.GetTriggerUnit()
                local orderId = type(jass.GetIssuedOrderId) == "function" and jass.GetIssuedOrderId() or 0
                local targetUnit = type(jass.GetOrderTargetUnit) == "function" and jass.GetOrderTargetUnit() or nil
                local targetItem = type(jass.GetOrderTargetItem) == "function" and jass.GetOrderTargetItem() or nil
                local snap = {}
                for i = 1, #_targetOrderHandlers do snap[i] = _targetOrderHandlers[i] end
                for i = 1, #snap do
                    xpcall(snap[i], Bridge.Log.errorHandle, u, orderId, targetUnit, targetItem)
                end
            end)
            _targetOrderTrigger = trig
        end
    end
    _targetOrderHandlers[#_targetOrderHandlers + 1] = fn
    return function()
        for i = #_targetOrderHandlers, 1, -1 do
            if _targetOrderHandlers[i] == fn then
                table.remove(_targetOrderHandlers, i)
            end
        end
    end
end

------------------------------------------------------------------
-- 玩家桥接（收编 GetPlayerId / GetOwningPlayer / GetLocalPlayer 等裸调）
------------------------------------------------------------------
Bridge.Player = setmetatable({}, { __index = XG.Player })

---全队事件信号
function Bridge.Player.pingObjective(x, y)
    if type(jass.PingMinimapEx) == "function" then
        jass.PingMinimapEx(x, y, 3, 255, 196, 72, true)
    end
end

---单位/玩家句柄 -> 玩家索引
function Bridge.Player.idOf(p)
    if p == nil or p == 0 then
        return -1
    end
    return jass.GetPlayerId(p)
end

---单位 -> 归属玩家
function Bridge.Player.owner(u)
    if u == nil or u == 0 then
        return nil
    end
    return jass.GetOwningPlayer(u)
end

---本地玩家（仅允许在纯本地视觉/听觉分支使用，严禁改游戏状态）
function Bridge.Player.localPlayer()
    return jass.GetLocalPlayer()
end

---本地玩家索引（-1 = 不可用）
function Bridge.Player.localId()
    local lp = jass.GetLocalPlayer()
    if lp == nil or lp == 0 then
        return -1
    end
    return jass.GetPlayerId(lp)
end

---是否本机玩家（UI 门控专用）
function Bridge.Player.isLocal(p)
    if p == nil then
        return false
    end
    local lp = jass.GetLocalPlayer()
    return lp ~= nil and lp ~= 0 and jass.GetPlayerId(lp) == jass.GetPlayerId(p)
end

function Bridge.Player.name(p)
    if p == nil then
        return "?"
    end
    return jass.GetPlayerName(p) or "?"
end

function Bridge.Player.controller(p)
    if p == nil then
        return nil
    end
    return jass.GetPlayerController(p)
end

function Bridge.Player.isUser(p)
    return Bridge.Player.controller(p) == jass.MAP_CONTROL_USER
end

function Bridge.Player.isComputer(p)
    return Bridge.Player.controller(p) == jass.MAP_CONTROL_COMPUTER
end

function Bridge.Player.slotState(p)
    if p == nil then
        return nil
    end
    return jass.GetPlayerSlotState(p)
end

function Bridge.Player.setName(p, name)
    if p ~= nil and p ~= 0 then
        jass.SetPlayerName(p, name)
    end
end

function Bridge.Player.setState(p, state, value)
    if p ~= nil and p ~= 0 then
        jass.SetPlayerState(p, state, value)
    end
end

function Bridge.Player.setController(p, controller)
    if p ~= nil and p ~= 0 then
        jass.SetPlayerController(p, controller)
    end
end

---为全部在线人类玩家触发本地安全镜头震动（战斗打击/Boss大招反馈）
---@param mag number|nil
---@param vel number|nil
---@param duration number|nil
function Bridge.Player.shakeAll(mag, vel, duration)
    if type(Bridge.Player.shakeCamera) ~= "function" then
        return
    end
    local users = Bridge.Player.activeUsers()
    for i = 1, #users do
        Bridge.Player.shakeCamera(users[i], mag, vel, duration)
    end
end

------------------------------------------------------------------
-- 单位桥接（在 xg.Unit 之上补齐业务常用封装）
------------------------------------------------------------------
local unitExt = {}

---设置单位移速
function unitExt.setMoveSpeed(u, speed)
    if u ~= nil and u ~= 0 and speed ~= nil then
        jass.SetUnitMoveSpeed(u, speed)
    end
end

---读取单位移速
function unitExt.getMoveSpeed(u)
    if u == nil or u == 0 then
        return 0
    end
    return jass.GetUnitMoveSpeed(u) or 0
end

---移除单位技能（支持四字符字符串或整数 ID）
function unitExt.removeAbility(u, abilId)
    if u ~= nil and u ~= 0 and abilId ~= nil then
        local id = type(abilId) == "string" and Bridge.Util.s2id(abilId) or abilId
        jass.UnitRemoveAbility(u, id)
    end
end

---读取单位技能等级（未习得返回 0；支持四字符字符串或整数 ID）
function unitExt.getAbilityLevel(u, abilId)
    if u == nil or u == 0 or abilId == nil then
        return 0
    end
    local id = type(abilId) == "string" and Bridge.Util.s2id(abilId) or abilId
    return jass.GetUnitAbilityLevel(u, id) or 0
end

---将技能标记为永久（防止变形时被引擎移除；支持四字符字符串或整数 ID）
function unitExt.makeAbilityPermanent(u, abilId)
    if u ~= nil and u ~= 0 and abilId ~= nil and type(jass.UnitMakeAbilityPermanent) == "function" then
        local id = type(abilId) == "string" and Bridge.Util.s2id(abilId) or abilId
        pcall(jass.UnitMakeAbilityPermanent, u, true, id)
    end
end

---通过 Reverse Bear Form (Abrf) 执行零按钮残留的瞬间双英雄真变形
function unitExt.morphViaReverseBearForm(u, morphAbilId)
    if u == nil or u == 0 or morphAbilId == nil then
        return false
    end
    local id = type(morphAbilId) == "string" and Bridge.Util.s2id(morphAbilId) or morphAbilId
    if type(jass.UnitAddAbility) ~= "function" or type(jass.UnitRemoveAbility) ~= "function" then
        return false
    end
    jass.UnitAddAbility(u, id)
    jass.UnitRemoveAbility(u, id)
    return true
end

---设置/解除无敌
function unitExt.setInvulnerable(u, flag)
    if u ~= nil and u ~= 0 then
        jass.SetUnitInvulnerable(u, flag and true or false)
    end
end

---查询原生暂停状态，供控制效果保留之前已有的暂停。
function unitExt.isPaused(u)
    return u ~= nil and u ~= 0 and jass.IsUnitPaused(u)
end

---暂停/恢复单位（由 Buff 层协调重叠控制）
function unitExt.setPaused(u, flag)
    if u ~= nil and u ~= 0 then
        jass.PauseUnit(u, flag and true or false)
    end
end

---切换同一 MDX 内的 Alternate 动作组，不替换单位或中断施法。
function unitExt.setAlternate(u, enabled)
    if u ~= nil and u ~= 0 and type(jass.AddUnitAnimationProperties) == "function" then
        jass.AddUnitAnimationProperties(u, "alternate", enabled)
    end
end

---播放单位动画
function unitExt.setAnimation(u, animName)
    if u ~= nil and u ~= 0 and animName ~= nil then
        jass.SetUnitAnimation(u, animName)
    end
end

---设置单位动画播放速度倍率（1.0 为正常速度，0.06 可做蓄力顶点悬停）
function unitExt.setTimeScale(u, scale)
    if u ~= nil and u ~= 0 and scale ~= nil and type(jass.SetUnitTimeScale) == "function" then
        jass.SetUnitTimeScale(u, scale)
    end
end

local _flyEnabledByHandle = {}
local _AMRF_ID = nil

---通过临时添加并移除风暴之鸦形态(Amrf)使地面单位响应飞行高度（幂等，不依赖可能复用的 handleId 缓存）
function unitExt.enableFly(u)
    if u == nil or u == 0 then
        return
    end
    if _AMRF_ID == nil and type(Bridge.Util) == "table" and type(Bridge.Util.s2id) == "function" then
        _AMRF_ID = Bridge.Util.s2id("Amrf")
    end
    if _AMRF_ID ~= nil and type(jass.UnitAddAbility) == "function" and type(jass.UnitRemoveAbility) == "function" then
        jass.UnitAddAbility(u, _AMRF_ID)
        jass.UnitRemoveAbility(u, _AMRF_ID)
    end
end

---获取单位当前面向角度（度，0..360）
function unitExt.getFacing(u)
    if u ~= nil and u ~= 0 and type(jass.GetUnitFacing) == "function" then
        local ok, deg = pcall(jass.GetUnitFacing, u)
        if ok and type(deg) == "number" then
            return deg
        end
    end
    return 0
end

---设置单位面向角度（度）
function unitExt.setFacing(u, deg)
    if u ~= nil and u ~= 0 and deg ~= nil and type(jass.SetUnitFacing) == "function" then
        jass.SetUnitFacing(u, deg)
    end
end

---设置单位飞行高度
function unitExt.setFlyHeight(u, height, speed)
    if u ~= nil and u ~= 0 and height ~= nil then
        jass.SetUnitFlyHeight(u, height, speed or 0)
    end
end

---设置单位三轴缩放
function unitExt.setScale(u, x, y, z)
    if u ~= nil and u ~= 0 and x ~= nil then
        jass.SetUnitScale(u, x, y or x, z or x)
    end
end

---设置单位颜色（PLAYER_COLOR_* 常量）
function unitExt.setColor(u, playerColor)
    if u ~= nil and u ~= 0 and playerColor ~= nil then
        jass.SetUnitColor(u, playerColor)
    end
end

---可靠清零 1 级自定义技能的原生命令卡冷却（KKWE 1.27a 移除+重挂确定生效，不依赖不稳定的 DzSetUnitAbilityCool）
function unitExt.resetAbilityCooldown(u, abilId)
    if u == nil or u == 0 or abilId == nil then
        return
    end
    if type(jass.GetUnitAbilityLevel) == "function" and jass.GetUnitAbilityLevel(u, abilId) <= 0 then
        return
    end
    if type(jass.UnitRemoveAbility) == "function" and type(jass.UnitAddAbility) == "function" then
        jass.UnitRemoveAbility(u, abilId)
        jass.UnitAddAbility(u, abilId)
    end
end

---单位类型 ID（整数）
function unitExt.typeId(u)
    if u == nil or u == 0 then
        return 0
    end
    return jass.GetUnitTypeId(u)
end

---单位名称
function unitExt.name(u)
    if u == nil or u == 0 then
        return ""
    end
    return jass.GetUnitName(u) or ""
end

---单位等级（原生 GetUnitLevel；普通单位与英雄通用，英雄等级请优先用 Bridge.Hero.getLevel）
function unitExt.getLevel(u)
    if u == nil or u == 0 or type(jass.GetUnitLevel) ~= "function" then
        return 0
    end
    return jass.GetUnitLevel(u) or 0
end

---句柄 ID（确定性排序用）
function unitExt.handleId(u)
    if u == nil or u == 0 then
        return 0
    end
    return jass.GetHandleId(u)
end

---攻击移动指令
function unitExt.orderPoint(u, order, x, y)
    if u ~= nil and u ~= 0 and order ~= nil then
        jass.IssuePointOrder(u, order, x, y)
    end
end

---无目标指令（雷霆一击/化身/召唤水元素等即时技能）
function unitExt.orderInstant(u, order)
    if u ~= nil and u ~= 0 and order ~= nil and type(jass.IssueImmediateOrder) == "function" then
        pcall(jass.IssueImmediateOrder, u, order)
    end
end

---目标指令
function unitExt.orderTarget(u, order, target)
    if u ~= nil and u ~= 0 and order ~= nil and target ~= nil then
        jass.IssueTargetOrder(u, order, target)
    end
end

---真实伤害（无视护甲类型，DAMAGE_TYPE_UNIVERSAL）
function unitExt.damageTrue(source, target, amount)
    if source == nil or source == 0 or target == nil or target == 0
        or amount == nil or amount <= 0 or not XG.Unit.isAlive(target) then
        return false
    end
    return jass.UnitDamageTarget(source, target, amount, true, false,
        jass.ATTACK_TYPE_NORMAL, jass.DAMAGE_TYPE_UNIVERSAL, jass.WEAPON_TYPE_WHOKNOWS)
end

---读取单位当前法力值
function unitExt.getMana(u)
    if u == nil or u == 0 then
        return 0
    end
    return XG.Unit.getState(u, jass.UNIT_STATE_MANA)
end

---读取单位最大法力值
function unitExt.getMaxMana(u)
    if u == nil or u == 0 then
        return 0
    end
    return XG.Unit.getState(u, jass.UNIT_STATE_MAX_MANA)
end

---设置单位当前法力值
function unitExt.setMana(u, mp)
    if u == nil or u == 0 or mp == nil then
        return
    end
    local maxMp = unitExt.getMaxMana(u)
    local clamped = math.max(0, maxMp > 0 and math.min(mp, maxMp) or mp)
    XG.Unit.setState(u, jass.UNIT_STATE_MANA, clamped)
end

---设置单位最大法力值（依赖 yd_jass_api japi.SetUnitState，不可用时安全跳过）
function unitExt.setMaxMana(u, maxMp, fill)
    if u == nil or u == 0 or maxMp == nil or maxMp <= 0 then
        return
    end
    if japi ~= nil and type(japi.SetUnitState) == "function" and jass.UNIT_STATE_MAX_MANA ~= nil then
        pcall(japi.SetUnitState, u, jass.UNIT_STATE_MAX_MANA, maxMp)
        if fill then
            pcall(jass.SetUnitState, u, jass.UNIT_STATE_MANA, maxMp)
        end
    end
end

local _stateArmorKey
---设置单位基础护甲（ConvertUnitState(0x20)，yd_jass_api 扩展；不可用时静默跳过）
function unitExt.setArmor(u, armor)
    if u == nil or u == 0 or armor == nil then
        return
    end
    if _stateArmorKey == nil and type(jass.ConvertUnitState) == "function" then
        _stateArmorKey = jass.ConvertUnitState(0x20)
    end
    if _stateArmorKey ~= nil and japi ~= nil and type(japi.SetUnitState) == "function" then
        pcall(japi.SetUnitState, u, _stateArmorKey, armor)
    end
end

---读取单位基础攻击（ConvertUnitState(0x12)）
function unitExt.getBaseDamage(u)
    if u == nil or u == 0 then
        return 0
    end
    return XG.Unit.getState(u, Bridge.Unit.baseDamageState())
end

---读取单位实时攻击间隔（ConvertUnitState(0x25)）
function unitExt.getAttackInterval(u)
    if type(XG.Unit.getAttackInterval) == "function" then
        return XG.Unit.getAttackInterval(u)
    end
    return nil
end

---实时设置单位攻击间隔（ConvertUnitState(0x25)）
function unitExt.setAttackInterval(u, interval)
    if type(XG.Unit.setAttackInterval) == "function" then
        XG.Unit.setAttackInterval(u, interval)
    end
end

---读取单位实时攻击速度倍率（ConvertUnitState(0x51)）
function unitExt.getAttackSpeed(u)
    if type(XG.Unit.getAttackSpeed) == "function" then
        return XG.Unit.getAttackSpeed(u)
    end
    return nil
end

---实时设置单位攻击速度倍率（ConvertUnitState(0x51)）
function unitExt.setAttackSpeed(u, speedFactor)
    if type(XG.Unit.setAttackSpeed) == "function" then
        XG.Unit.setAttackSpeed(u, speedFactor)
    end
end

---解除引擎攻速上下限（需在开局调用一次）
function unitExt.unlockAttackSpeedLimit(minFactor, maxFactor)
    if type(XG.Unit.unlockAttackSpeedLimit) == "function" then
        XG.Unit.unlockAttackSpeedLimit(minFactor, maxFactor)
    end
end

---设置单位原生鼠标指向 UI 与原版血条显隐
function unitExt.setPreselectUIVisible(u, visible)
    if type(XG.Unit.setPreselectUIVisible) == "function" then
        XG.Unit.setPreselectUIVisible(u, visible)
    end
end

---在 EVENT_UNIT_DAMAGED 栈内直接改写本次即将扣血伤害（依赖 EXSetEventDamage；不可用时返回 false）
---@param amount number
---@return boolean
function unitExt.setEventDamage(amount)
    local fn = japiFn("EXSetEventDamage")
    if fn == nil or type(amount) ~= "number" then
        return false
    end
    local ok, changed = pcall(fn, math.max(0, amount))
    return ok and changed == true
end

---单位是否被某玩家选中（标准原生 IsUnitSelected；只读，可在本机 UI 刷新中使用）
---@param u unit|nil
---@param p player|nil
---@return boolean
function unitExt.isSelected(u, p)
    if u == nil or u == 0 or p == nil or type(jass.IsUnitSelected) ~= "function" then
        return false
    end
    return jass.IsUnitSelected(u, p) == true
end

Bridge.Unit = setmetatable(unitExt, { __index = XG.Unit })

------------------------------------------------------------------
-- 英雄桥接（三维属性 / 等级 / 学技能）
------------------------------------------------------------------
Bridge.Hero = {}

local HERO_ATTR = { str = "Str", agi = "Agi", int = "Int" }

---设置英雄三维属性（key = "str" | "agi" | "int"，permanent 默认 true）
function Bridge.Hero.setAttr(u, key, value, permanent)
    if u == nil or u == 0 or key == nil or value == nil then
        return
    end
    local v = math.floor(value)
    local perm = permanent ~= false
    local suffix = HERO_ATTR[key]
    if suffix == "Str" then
        jass.SetHeroStr(u, v, perm)
    elseif suffix == "Agi" then
        jass.SetHeroAgi(u, v, perm)
    elseif suffix == "Int" then
        jass.SetHeroInt(u, v, perm)
    end
end

---读取英雄三维属性（includeBonuses 默认 false；传 true 含绿字加成）
function Bridge.Hero.getAttr(u, key, includeBonuses)
    if u == nil or u == 0 or key == nil then
        return 0
    end
    local inc = includeBonuses == true
    local suffix = HERO_ATTR[key]
    if suffix == "Str" then
        return jass.GetHeroStr(u, inc) or 0
    elseif suffix == "Agi" then
        return jass.GetHeroAgi(u, inc) or 0
    elseif suffix == "Int" then
        return jass.GetHeroInt(u, inc) or 0
    end
    return 0
end

---设置英雄等级（flash = 是否播放升级特效）
function Bridge.Hero.setLevel(u, level, flash)
    if u ~= nil and u ~= 0 and level ~= nil then
        jass.SetHeroLevel(u, level, flash ~= false)
    end
end

-- 三维属性直通封装（力量/敏捷/智力）
function Bridge.Hero.setStr(u, v, perm) Bridge.Hero.setAttr(u, "str", v, perm) end
function Bridge.Hero.getStr(u, inc) return Bridge.Hero.getAttr(u, "str", inc) end
function Bridge.Hero.setAgi(u, v, perm) Bridge.Hero.setAttr(u, "agi", v, perm) end
function Bridge.Hero.getAgi(u, inc) return Bridge.Hero.getAttr(u, "agi", inc) end
function Bridge.Hero.setInt(u, v, perm) Bridge.Hero.setAttr(u, "int", v, perm) end
function Bridge.Hero.getInt(u, inc) return Bridge.Hero.getAttr(u, "int", inc) end

---基础攻击 UnitState 键（ConvertUnitState(0x12)，惰性求值缓存）
local _stateBaseDamageKey
function Bridge.Unit.baseDamageState()
    if _stateBaseDamageKey == nil then
        _stateBaseDamageKey = jass.ConvertUnitState(0x12)
    end
    return _stateBaseDamageKey
end

---学习英雄技能（升级技能等级）
function Bridge.Hero.learnSkill(u, abilId)
    if u ~= nil and u ~= 0 and abilId ~= nil then
        jass.SelectHeroSkill(u, abilId)
    end
end

---读取英雄等级
function Bridge.Hero.getLevel(u)
    if u == nil or u == 0 then
        return 0
    end
    return jass.GetHeroLevel(u) or 0
end

------------------------------------------------------------------
-- 商店 / 物品桥接
------------------------------------------------------------------
Bridge.Stock = {}

---向商店货架添加商品库存
function Bridge.Stock.add(unit, itemIdInt, cur, max)
    if unit ~= nil and unit ~= 0 and itemIdInt ~= nil then
        jass.AddItemToStock(unit, itemIdInt, cur or 1, max or 1)
    end
end

---直接给单位塞入物品（原生物品）
Bridge.Item = {}

function Bridge.Item.addById(unit, itemIdInt)
    if unit == nil or unit == 0 or itemIdInt == nil then
        return nil
    end
    local invSize = Bridge.Item.inventorySize(unit)
    if invSize > 0 then
        local hasSlot = false
        for pos = 0, invSize - 1 do
            if Bridge.Item.inSlot(unit, pos) == nil then
                hasSlot = true
                break
            end
        end
        if not hasSlot then
            return nil
        end
    end
    local item = jass.UnitAddItemById(unit, itemIdInt)
    if item ~= nil and item ~= 0 and type(jass.IsItemOwned) == "function" and not jass.IsItemOwned(item) then
        if type(jass.RemoveItem) == "function" then
            jass.RemoveItem(item)
        end
        return nil
    end
    return item
end

---读取单位原生物品栏格数（缺失 API 时返回 0，兼容易测试环境）
function Bridge.Item.inventorySize(unit)
    if unit == nil or unit == 0 or type(jass.UnitInventorySize) ~= "function" then
        return 0
    end
    return jass.UnitInventorySize(unit) or 0
end

---读取单位指定原生物品格（pos 从 0 开始）
function Bridge.Item.inSlot(unit, pos)
    if unit == nil or unit == 0 or type(jass.UnitItemInSlot) ~= "function" then
        return nil
    end
    return jass.UnitItemInSlot(unit, pos)
end

---读取物品类型 ID
function Bridge.Item.typeId(item)
    if item == nil or item == 0 or type(jass.GetItemTypeId) ~= "function" then
        return 0
    end
    return jass.GetItemTypeId(item) or 0
end

---在地面创建物品
function Bridge.Item.createAt(itemIdInt, x, y)
    if itemIdInt == nil or type(jass.CreateItem) ~= "function" then
        return nil
    end
    return jass.CreateItem(itemIdInt, x, y)
end

---从指定原生物品格移除物品（不销毁）
function Bridge.Item.removeFromSlot(unit, pos)
    if unit == nil or unit == 0 or type(jass.UnitRemoveItemFromSlot) ~= "function" then
        return nil
    end
    return jass.UnitRemoveItemFromSlot(unit, pos)
end

---销毁物品句柄
function Bridge.Item.destroy(item)
    if item ~= nil and item ~= 0 and type(jass.RemoveItem) == "function" then
        jass.RemoveItem(item)
    end
end

---读取物品句柄 ID（确定性排序用）
function Bridge.Item.handleId(item)
    if item == nil or item == 0 or type(jass.GetHandleId) ~= "function" then
        return 0
    end
    return jass.GetHandleId(item) or 0
end

---读取物品地面坐标
function Bridge.Item.getXY(item)
    if item == nil or item == 0 or type(jass.GetItemX) ~= "function" or type(jass.GetItemY) ~= "function" then
        return 0, 0
    end
    return jass.GetItemX(item) or 0, jass.GetItemY(item) or 0
end

---物品是否已被单位持有（true 表示在某单位物品栏中，false 表示在地面）
function Bridge.Item.isOwned(item)
    if item == nil or item == 0 or type(jass.IsItemOwned) ~= "function" then
        return false
    end
    return jass.IsItemOwned(item) == true
end

---物品是否存活（未被销毁）
function Bridge.Item.isAlive(item)
    if item == nil or item == 0 then
        return false
    end
    if type(jass.GetWidgetLife) == "function" then
        return (jass.GetWidgetLife(item) or 0) > 0
    end
    return true
end

---确定性枚举指定圆形范围内的地面物品（自动回收 Rect，按 handleId 升序）
---@param x number
---@param y number
---@param radius number
---@param filterFn fun(item:item):boolean|nil
---@return item[]
function Bridge.Item.enumInRange(x, y, radius, filterFn)
    local out = {}
    if type(jass.Rect) ~= "function" or type(jass.EnumItemsInRect) ~= "function"
        or type(jass.GetEnumItem) ~= "function" then
        return out
    end
    local r = math.max(1, tonumber(radius) or 0)
    local rect = jass.Rect(x - r, y - r, x + r, y + r)
    if rect == nil or rect == 0 then
        return out
    end
    local r2 = r * r
    pcall(jass.EnumItemsInRect, rect, nil, function()
        local it = jass.GetEnumItem()
        if it ~= nil and it ~= 0 and Bridge.Item.isAlive(it) and not Bridge.Item.isOwned(it) then
            local ix, iy = Bridge.Item.getXY(it)
            local dx, dy = ix - x, iy - y
            if dx * dx + dy * dy <= r2 then
                if filterFn == nil or filterFn(it) then
                    out[#out + 1] = it
                end
            end
        end
    end)
    if type(jass.RemoveRect) == "function" then
        pcall(jass.RemoveRect, rect)
    end
    table.sort(out, function(a, b)
        return Bridge.Item.handleId(a) < Bridge.Item.handleId(b)
    end)
    return out
end

---建筑桥接（金矿储量等）
Bridge.Building = {}

function Bridge.Building.setResourceAmount(unit, amount)
    if unit ~= nil and unit ~= 0 and amount ~= nil then
        jass.SetResourceAmount(unit, amount)
    end
end

------------------------------------------------------------------
-- 单位受伤落地事件（单一共享触发器 + 异步延迟重建，根除 War3 1.27a 同步 DestroyTrigger 闪退）
---同一单位允许多个监听（有序数组派发）；回调签名 fn(damage, source, triggeredUnit)。
---重要：绝不在 EVENT_UNIT_DAMAGED / EVENT_PLAYER_UNIT_DEATH 执行栈内同步调用 DestroyTrigger，
---避免破坏 War3 1.27a 底层触发器堆导致战斗一段时间后按 F10 打开菜单闪退。
------------------------------------------------------------------
local _damagedHandlers = {}    -- handleId -> { fn... }
local _damagedUnits = {}       -- handleId -> unit
local _damagedRegistered = {}  -- handleId -> true（是否已注册到当前共享触发器，仅在重建触发器时清空）
local _damagedDeadKeys = {}    -- handleId -> true（已计入死槽的 handleId，防重复计数）
local _sharedDamagedTrig = nil
local _damagedDeadCount = 0
local _damagedRecyclePending = false
local _damagedCleanupInited = false
local DAMAGED_RECYCLE_THRESHOLD = 200

local function dispatchSharedDamaged()
    local triggered = jass.GetTriggerUnit()
    if triggered == nil or triggered == 0 then
        return
    end
    local key = jass.GetHandleId(triggered)
    local handlers = _damagedHandlers[key]
    if handlers == nil then
        return
    end
    local dmg = jass.GetEventDamage()
    local source = jass.GetEventDamageSource()
    -- 快照长度并逐个安全派发，避免回调内注销/死亡破坏遍历
    local snapshot = {}
    for i = 1, #handlers do
        snapshot[i] = handlers[i]
    end
    for i = 1, #snapshot do
        xpcall(snapshot[i], Bridge.Log.errorHandle, dmg, source, triggered)
    end
end

local function createSharedDamagedTrigger()
    local trig = jass.CreateTrigger()
    jass.TriggerAddAction(trig, dispatchSharedDamaged)
    return trig
end

local function recycleSharedDamagedTrigger()
    _damagedRecyclePending = false
    if _sharedDamagedTrig == nil then
        _damagedDeadCount = 0
        return
    end
    local oldTrig = _sharedDamagedTrig
    local nextTrig = createSharedDamagedTrigger()
    _sharedDamagedTrig = nextTrig
    _damagedRegistered = {}
    _damagedDeadKeys = {}
    _damagedDeadCount = 0

    for key, u in Bridge.Util.safePairs(_damagedUnits) do
        local handlers = _damagedHandlers[key]
        if handlers ~= nil and #handlers > 0 and u ~= nil and u ~= 0
            and (XG.Unit.isHero(u) or XG.Unit.isAlive(u)) then
            jass.TriggerRegisterUnitEvent(nextTrig, u, jass.EVENT_UNIT_DAMAGED)
            _damagedRegistered[key] = true
        else
            _damagedHandlers[key] = nil
            _damagedUnits[key] = nil
        end
    end

    if type(jass.DisableTrigger) == "function" then
        pcall(jass.DisableTrigger, oldTrig)
    end
    -- 延迟 5 秒再销毁旧触发器，确保完全脱离任何运行中的事件帧栈
    XG.Timer.after(5.0, function()
        if type(jass.TriggerClearActions) == "function" then
            pcall(jass.TriggerClearActions, oldTrig)
        end
        if type(jass.DestroyTrigger) == "function" then
            pcall(jass.DestroyTrigger, oldTrig)
        end
    end)
end

local function cleanupDamagedKey(key)
    _damagedHandlers[key] = nil
    _damagedUnits[key] = nil
    -- 注意：不清除 _damagedRegistered[key]，因旧 _sharedDamagedTrig 仍持有该单位事件注册，
    -- 仅记录死槽数以触发延迟重建，防止同单位重挂时重复注册导致受伤回调双倍触发！
    if _damagedRegistered[key] and not _damagedDeadKeys[key] then
        _damagedDeadKeys[key] = true
        _damagedDeadCount = _damagedDeadCount + 1
        if _damagedDeadCount >= DAMAGED_RECYCLE_THRESHOLD and not _damagedRecyclePending then
            _damagedRecyclePending = true
            XG.Timer.after(1.0, recycleSharedDamagedTrigger)
        end
    end
end

local function ensureDamagedDeathCleanup()
    if _damagedCleanupInited then
        return
    end
    _damagedCleanupInited = true
    XG.Event.onUnitDeath(function(dyingUnit)
        if dyingUnit == nil or dyingUnit == 0 or XG.Unit.isHero(dyingUnit) then
            return
        end
        local key = jass.GetHandleId(dyingUnit)
        if _damagedHandlers[key] ~= nil or _damagedRegistered[key] then
            cleanupDamagedKey(key)
        end
    end)
end

function Bridge.onUnitDamaged(u, fn)
    if u == nil or u == 0 or type(fn) ~= "function" then
        return function() end
    end
    ensureDamagedDeathCleanup()
    if _sharedDamagedTrig == nil then
        _sharedDamagedTrig = createSharedDamagedTrigger()
    end
    local key = jass.GetHandleId(u)
    local list = _damagedHandlers[key]
    if list == nil then
        list = {}
        _damagedHandlers[key] = list
    end
    list[#list + 1] = fn
    _damagedUnits[key] = u
    _damagedDeadKeys[key] = nil
    if not _damagedRegistered[key] then
        jass.TriggerRegisterUnitEvent(_sharedDamagedTrig, u, jass.EVENT_UNIT_DAMAGED)
        _damagedRegistered[key] = true
    end
    return function()
        local handlers = _damagedHandlers[key]
        if handlers ~= nil then
            for i = #handlers, 1, -1 do
                if handlers[i] == fn then
                    table.remove(handlers, i)
                end
            end
            if #handlers == 0 then
                cleanupDamagedKey(key)
            end
        end
    end
end

------------------------------------------------------------------
-- 单位选中 / 取消选中事件桥接（单个全局触发器各一，零泄露）
---注意：选中事件是本地异步事件（只在操作者的客户端触发），回调内只允许更新本机 UI 状态，
---严禁改单位/金币/计时器/特效或调用 math.random。
------------------------------------------------------------------
local _selectedHandlers = {}
local _deselectedHandlers = {}
local _selectionTriggers = nil -- { select = trigger, deselect = trigger }

local function ensureSelectionTriggers()
    if _selectionTriggers ~= nil then
        return true
    end
    local evSelected = jass.EVENT_PLAYER_UNIT_SELECTED
    local evDeselected = jass.EVENT_PLAYER_UNIT_DESELECTED
    if evSelected == nil and type(jass.ConvertPlayerUnitEvent) == "function" then
        -- common.j：EVENT_PLAYER_UNIT_SELECTED = 24，EVENT_PLAYER_UNIT_DESELECTED = 25
        evSelected = jass.ConvertPlayerUnitEvent(24)
        evDeselected = jass.ConvertPlayerUnitEvent(25)
    end
    if evSelected == nil or evDeselected == nil then
        return false
    end

    local function build(eventType, handlers)
        local trig = jass.CreateTrigger()
        for i = 0, 15 do
            jass.TriggerRegisterPlayerUnitEvent(trig, jass.Player(i), eventType, nil)
        end
        jass.TriggerAddAction(trig, function()
            local u = jass.GetTriggerUnit()
            local p = jass.GetTriggerPlayer()
            if u == nil then
                return
            end
            local snap = {}
            for i = 1, #handlers do snap[i] = handlers[i] end
            for i = 1, #snap do
                xpcall(snap[i], Bridge.Log.errorHandle, u, p)
            end
        end)
        return trig
    end

    _selectionTriggers = {
        select = build(evSelected, _selectedHandlers),
        deselect = build(evDeselected, _deselectedHandlers),
    }
    return true
end

---监听单位被选中（本地异步上下文）
---@param fn fun(unit:unit, player:player)
---@return fun() 取消监听
function Bridge.onUnitSelected(fn)
    ensureSelectionTriggers()
    _selectedHandlers[#_selectedHandlers + 1] = fn
    return function()
        for i = #_selectedHandlers, 1, -1 do
            if _selectedHandlers[i] == fn then
                table.remove(_selectedHandlers, i)
            end
        end
    end
end

---监听单位被取消选中（本地异步上下文）
---@param fn fun(unit:unit, player:player)
---@return fun() 取消监听
function Bridge.onUnitDeselected(fn)
    ensureSelectionTriggers()
    _deselectedHandlers[#_deselectedHandlers + 1] = fn
    return function()
        for i = #_deselectedHandlers, 1, -1 do
            if _deselectedHandlers[i] == fn then
                table.remove(_deselectedHandlers, i)
            end
        end
    end
end

------------------------------------------------------------------
-- 技能实例数据写入（KKWE japi 扩展；不可用时静默降级）
------------------------------------------------------------------
---改写技能实例冷却（传 nil maxCool 时默认补齐 cool 防止清零原生 CD；仅在外部显式需要时调用）
function Bridge.setAbilityCooldown(u, abilId, cool, maxCool)
    if u == nil or u == 0 or abilId == nil or cool == nil then
        return
    end
    local fn = japiFn("DzSetUnitAbilityCool")
    if fn ~= nil then
        pcall(fn, u, abilId, cool, maxCool or cool)
    end
end

---同步原生命令卡的射程或圆形指示器，不修改施法状态和冷却。
function Bridge.setAbilityTargeting(u, abilId, range, area)
    if u == nil or u == 0 or not abilId then return end
    local setRange = japiFn("DzSetUnitAbilityRange")
    local setArea = japiFn("DzSetUnitAbilityArea")
    if range and setRange then pcall(setRange, u, abilId, range) end
    if area and setArea then pcall(setArea, u, abilId, area) end
end

---KKAPI.j 的本地技能预选事件。技能 ID 只在回调中有效，0 表示预选结束。
---只用于本地显示。KKWE 没有对应的注销接口，取消监听时断开 Lua 引用。
function Bridge.Event.onLocalSpellTarget(fn)
    local register = japiFn("DzRegisterOnTargetLocal")
    local selected = japiFn("DzGetOnTargetAbilId")
    if not register or not selected or type(fn) ~= "function" then return nil end
    local listener = fn
    local function dispatch()
        if not listener then return end
        local ok, id = pcall(selected)
        xpcall(listener, Bridge.Log.errorHandle, ok and id or 0)
    end
    if not pcall(register, dispatch) then return nil end
    return function() listener = nil end
end

---改写技能图标
function Bridge.setAbilityArt(u, abilId, artPath)
    local fn = japiFn("DzSetUnitAbilityArt")
    if fn ~= nil and u ~= nil and u ~= 0 then
        pcall(fn, u, abilId, artPath)
    end
end

---改写技能标题
function Bridge.setAbilityTip(u, abilId, tip)
    local fn = japiFn("DzSetUnitAbilityTip")
    if fn ~= nil and u ~= nil and u ~= 0 then
        pcall(fn, u, abilId, tip)
    end
end

---改写技能详细描述（优先 KKAPI DzSetUnitAbilityUberTip，降级兼容 YDWE EXGetUnitAbility + EXSetAbilityDataString）
function Bridge.setAbilityUberTip(u, abilId, tip)
    if u == nil or u == 0 or abilId == nil or tip == nil then
        return
    end
    local id = type(abilId) == "string" and Bridge.Util.s2id(abilId) or abilId
    local fn = japiFn("DzSetUnitAbilityUberTip")
    if fn ~= nil then
        pcall(fn, u, id, tip)
        return
    end
    local getAbil = japiFn("EXGetUnitAbility")
    local setStr = japiFn("EXSetAbilityDataString")
    if getAbil ~= nil and setStr ~= nil then
        local ok, ab = pcall(getAbil, u, id)
        if ok and ab ~= nil and ab ~= 0 then
            -- ABILITY_DATA_UBERTIP = 218
            pcall(setStr, ab, 1, 218, tip)
        end
    end
end

------------------------------------------------------------------
-- 原生界面框架桥接（KKWE japi：原生 SimpleFrame 查找 / 显隐 / 几何）
---引擎实际注册了 DzSimpleFrameFindByName / DzSimpleFrameShow / DzFrameGetPortrait / DzFrameGetPointX/Y 等，
---但 xg/engine/kkapi.lua 未封装；在此提供语义入口，接口不可用时一律静默降级（返回 nil / false）。
---显隐原生框架只影响本机画面（纯本地视觉），允许在 UI 刷新中调用。
------------------------------------------------------------------
local function validFrame(frame)
    return frame ~= nil and frame ~= 0
end

---按名称查找原生 SimpleFrame（如 "SimpleInfoPanelUnitDetail"）；找不到返回 nil
---@param name string
---@param id integer|nil
---@return any|nil
function Bridge.UI.findSimpleFrame(name, id)
    local fn = japiFn("DzSimpleFrameFindByName")
    if fn == nil or name == nil then
        return nil
    end
    local ok, frame = pcall(fn, name, id or 0)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---按名称查找普通 Frame；找不到返回 nil
---@param name string
---@param id integer|nil
---@return any|nil
function Bridge.UI.findFrame(name, id)
    local fn = japiFn("DzFrameFindByName")
    if fn == nil or name == nil then
        return nil
    end
    local ok, frame = pcall(fn, name, id or 0)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---显示/隐藏原生 SimpleFrame（接口不可用返回 false）
---@param frame any
---@param show boolean
---@return boolean
function Bridge.UI.setSimpleFrameVisible(frame, show)
    local fn = japiFn("DzSimpleFrameShow")
    if fn == nil or not validFrame(frame) then
        return false
    end
    local ok = pcall(fn, frame, show == true)
    return ok
end

---获取原生物品栏第 slot 格的按钮（不可用返回 nil）
---@param slot integer 格位索引（按引擎实际 0/1 基，由调用方探测）
---@return any|nil
function Bridge.UI.getInventoryBarButton(slot)
    local fn = japiFn("DzGetInventoryBarButton")
    if fn == nil then
        return nil
    end
    local ok, frame = pcall(fn, slot)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---查询当前鼠标悬停所在的 UI 帧（纯本地只读；返回 frameOrNil, supported）
---@return any|nil, boolean
function Bridge.UI.getMouseFocusFrame()
    local fn = japiFn("DzFrameGetMouse")
    if fn == nil then
        return nil, false
    end
    local ok, frame = pcall(fn)
    if not ok then
        return nil, false
    end
    return validFrame(frame) and frame or nil, true
end

---查询当前鼠标指针指向的世界地形坐标 (x, y)（纯本地只读，严禁直接用于同步状态，须经 UiSync 上行）
---@return number|nil, number|nil
function Bridge.UI.getMouseTerrainXY()
    local fnX = japiFn("DzGetMouseTerrainX")
    local fnY = japiFn("DzGetMouseTerrainY")
    if fnX == nil or fnY == nil then
        return nil, nil
    end
    local okX, mx = pcall(fnX)
    local okY, my = pcall(fnY)
    if not okX or not okY then
        return nil, nil
    end
    mx = tonumber(mx)
    my = tonumber(my)
    if mx == nil or my == nil or mx ~= mx or my ~= my or math.abs(mx) > 32768 or math.abs(my) > 32768 then
        return nil, nil
    end
    return mx, my
end

---查询游戏窗口当前是否处于激活状态（纯本地只读；接口缺失时默认 true）
---@return boolean
function Bridge.UI.isWindowActive()
    local fn = japiFn("DzIsWindowActive")
    if fn == nil then
        return true
    end
    local ok, active = pcall(fn)
    if ok and active == false then
        return false
    end
    return true
end

---获取原生头像框架（自绘状态栏的锚点）；不可用返回 nil
---@return any|nil
function Bridge.UI.getPortrait()
    local fn = japiFn("DzFrameGetPortrait")
    if fn == nil then
        return nil
    end
    local ok, frame = pcall(fn)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---显示/隐藏原生 3D 头像框架（纯本地视觉；自绘状态栏开启时隐藏，关闭时恢复）
---@param show boolean
---@return boolean
function Bridge.UI.setPortraitVisible(show)
    local portrait = Bridge.UI.getPortrait()
    local fn = japiFn("DzFrameShow")
    if fn == nil or not validFrame(portrait) then
        return false
    end
    local ok = pcall(fn, portrait, show == true)
    return ok
end

local _nativeInterfaceHidden = false

---隐藏原版 War3 顶栏/底栏/黑边等全套原生边框（纯本地视觉，供全自定义 UI 模式调用一次）
---@return boolean
function Bridge.UI.hideNativeInterface()
    if _nativeInterfaceHidden then
        return true
    end
    local hideFn = japiFn("DzFrameHideInterface")
    if hideFn == nil then
        return false
    end
    local ok = pcall(hideFn)
    if not ok then
        return false
    end
    local borderFn = japiFn("DzFrameEditBlackBorders")
    if borderFn ~= nil then
        pcall(borderFn, 0.0, 0.0)
    end
    local unlockFn = japiFn("DzFrameUnlockMouseRectLimit")
    if unlockFn ~= nil then
        pcall(unlockFn, true)
    end
    _nativeInterfaceHidden = true
    return true
end

---原生界面是否已被 hideNativeInterface 隐藏
---@return boolean
function Bridge.UI.isNativeInterfaceHidden()
    return _nativeInterfaceHidden == true
end

---获取原生小地图控件
---@return any|nil
function Bridge.UI.getMinimap()
    local fn = japiFn("DzFrameGetMinimap")
    if fn == nil then
        return nil
    end
    local ok, frame = pcall(fn)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---获取原生技能命令卡按钮 (row: 0..2, col: 0..3)
---@param row integer
---@param col integer
---@return any|nil
function Bridge.UI.getCommandBarButton(row, col)
    local fn = japiFn("DzFrameGetCommandBarButton")
    if fn == nil then
        return nil
    end
    local ok, frame = pcall(fn, row, col)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---获取原生物品栏按钮（优先 DzFrameGetItemBarButton，回退 DzGetInventoryBarButton）
---@param slot integer
---@return any|nil
function Bridge.UI.getItemBarButton(slot)
    local fn = japiFn("DzFrameGetItemBarButton") or japiFn("DzGetInventoryBarButton")
    if fn == nil then
        return nil
    end
    local ok, frame = pcall(fn, slot)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---获取原生左上角英雄头像按钮
---@param index integer
---@return any|nil
function Bridge.UI.getHeroBarButton(index)
    local fn = japiFn("DzFrameGetHeroBarButton")
    if fn == nil then
        return nil
    end
    local ok, frame = pcall(fn, index)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---获取原生 Tooltip 框架
---@return any|nil
function Bridge.UI.getTooltip()
    local fn = japiFn("DzFrameGetTooltip")
    if fn == nil then
        return nil
    end
    local ok, frame = pcall(fn)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---获取原生单位提示消息框
---@return any|nil
function Bridge.UI.getUnitMessage()
    local fn = japiFn("DzFrameGetUnitMessage")
    if fn == nil then
        return nil
    end
    local ok, frame = pcall(fn)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---获取原生聊天消息框
---@return any|nil
function Bridge.UI.getChatMessage()
    local fn = japiFn("DzFrameGetChatMessage")
    if fn == nil then
        return nil
    end
    local ok, frame = pcall(fn)
    if ok and validFrame(frame) then
        return frame
    end
    return nil
end

---当前环境是否拥有独立于 GameUI 之下的 LowerLevelFrame（供控制台底板垫在原生技能栏下层）
---@return boolean
function Bridge.UI.hasLowerLevelFrame()
    local fn = japiFn("DzFrameGetLowerLevelFrame")
    if fn == nil then
        return false
    end
    local ok, frame = pcall(fn)
    local gameUI = Bridge.UI.getGameUI()
    return ok and validFrame(frame) and frame ~= gameUI
end

---获取低于控制台的底层 Frame（供头顶血条/底层控制台挂载；不可用时回退 GameUI）
---@return any|nil
function Bridge.UI.getLowerLevelFrame()
    local fn = japiFn("DzFrameGetLowerLevelFrame")
    if fn ~= nil then
        local ok, frame = pcall(fn)
        if ok and validFrame(frame) then
            return frame
        end
    end
    return Bridge.UI.getGameUI()
end

---设置控件层级
---@param frame any
---@param level integer
function Bridge.UI.setFrameLevel(frame, level)
    local fn = japiFn("DzFrameSetLevel")
    if fn ~= nil and validFrame(frame) and type(level) == "number" then
        pcall(fn, frame, level)
    end
end

---重定位并显示原生控件（常用于隐藏原生黑底后将小地图/物品格/技能格搬入自绘框架）
---@param frame any
---@param anchor integer
---@param x number
---@param y number
---@param w number|nil
---@param h number|nil
---@param showFlag boolean|nil 默认 true；传 false 时跳过强制显隐
---@return boolean
function Bridge.UI.repositionNativeFrame(frame, anchor, x, y, w, h, showFlag)
    if not validFrame(frame) then
        return false
    end
    local clearFn = japiFn("DzFrameClearAllPoints")
    local absFn = japiFn("DzFrameSetAbsolutePoint")
    local sizeFn = japiFn("DzFrameSetSize")
    local showFn = japiFn("DzFrameShow")
    if clearFn ~= nil then
        pcall(clearFn, frame)
    end
    if absFn ~= nil then
        pcall(absFn, frame, anchor, x, y)
    end
    if sizeFn ~= nil and w ~= nil and h ~= nil then
        pcall(sizeFn, frame, w, h)
    end
    if showFlag ~= false and showFn ~= nil then
        pcall(showFn, frame, true)
    end
    return absFn ~= nil
end

---将 Frame 绑定到单位实时 3D 世界坐标（KKWE DzFrameBindWidget，用于零抖动头顶血条）
---@param frame any
---@param unit any
---@param wx number|nil
---@param wy number|nil
---@param wz number|nil
---@param sx number|nil
---@param sy number|nil
---@param fogVis boolean|nil
---@param unitVis boolean|nil
---@param deadVis boolean|nil
---@return boolean
function Bridge.UI.bindToUnit(frame, unit, wx, wy, wz, sx, sy, fogVis, unitVis, deadVis)
    local fn = japiFn("DzFrameBindWidget")
    if fn == nil or not validFrame(frame) or not validFrame(unit) then
        return false
    end
    local ok = pcall(fn, frame, unit, wx or 0, wy or 0, wz or 0, sx or 0, sy or 0,
        fogVis == true, unitVis ~= false, deadVis == true)
    return ok == true
end

---解除 Frame 的世界坐标/单位绑定
---@param frame any
function Bridge.UI.unbindFrame(frame)
    local fn = japiFn("DzFrameUnBind")
    if fn ~= nil and validFrame(frame) then
        pcall(fn, frame)
    end
end

---为绑定的世界坐标 Frame 添加屏幕隐藏区域（防止头顶血条压盖底部控制台）
---@param frame any
---@param left number
---@param bottom number
---@param right number
---@param top number
---@param w number
---@param h number
function Bridge.UI.addBindHideRect(frame, left, bottom, right, top, w, h)
    local fn = japiFn("DzFrameBindAddHideRect")
    if fn ~= nil and validFrame(frame) then
        pcall(fn, frame, left, bottom, right, top, w, h)
    end
end

---设置文本控件对齐方式
---@param frame any
---@param align integer
function Bridge.UI.setTextAlignment(frame, align)
    local fn = japiFn("DzFrameSetTextAlignment")
    if fn ~= nil and validFrame(frame) and type(align) == "number" then
        pcall(fn, frame, align)
    end
end

---设置文本控件字体与字号
---@param frame any
---@param fontPath string|nil
---@param size number
---@param flags integer|nil
function Bridge.UI.setFont(frame, fontPath, size, flags)
    local fn = japiFn("DzFrameSetFont")
    if fn ~= nil and validFrame(frame) and type(size) == "number" then
        local fp = fontPath or (XG.UI ~= nil and XG.UI.DEFAULT_FONT) or [[Fonts\dfst-m3u.ttf]]
        pcall(fn, frame, fp, size, flags or 0)
    end
end

---安全设置文本控件内容
---@param frame any
---@param text string|number|nil
function Bridge.UI.setText(frame, text)
    local fn = japiFn("DzFrameSetText")
    if fn ~= nil and validFrame(frame) then
        pcall(fn, frame, text ~= nil and tostring(text) or "")
    end
end

---安全设置界面宽高
---@param frame any
---@param w number
---@param h number
function Bridge.UI.setSize(frame, w, h)
    local fn = japiFn("DzFrameSetSize")
    if fn ~= nil and validFrame(frame) and w ~= nil and h ~= nil then
        pcall(fn, frame, w, h)
    end
end

---为 TEXT 控件添加阴影
---@param frame any
---@param ox number|nil
---@param oy number|nil
function Bridge.UI.addTextShadow(frame, ox, oy)
    if XG.UI ~= nil and type(XG.UI.addTextShadow) == "function" then
        XG.UI.addTextShadow(frame, ox, oy)
    end
end

---获取框架的父框架
---@param frame any
---@return any|nil
function Bridge.UI.getFrameParent(frame)
    local fn = japiFn("DzFrameGetParent")
    if fn == nil or not validFrame(frame) then
        return nil
    end
    local ok, parent = pcall(fn, frame)
    if ok and validFrame(parent) then
        return parent
    end
    return nil
end

---获取框架的全局名称（无名返回 ""）
---@param frame any
---@return string
function Bridge.UI.getFrameName(frame)
    local fn = japiFn("DzFrameGetName")
    if fn == nil or not validFrame(frame) then
        return ""
    end
    local ok, name = pcall(fn, frame)
    return ok and name or ""
end

---获取第 index 个子框架（从 0 开始）；越界返回 nil
---@param frame any
---@param index integer
---@return any|nil
function Bridge.UI.getFrameChild(frame, index)
    local fn = japiFn("DzFrameGetChild")
    if fn == nil or not validFrame(frame) then
        return nil
    end
    local ok, child = pcall(fn, frame, index)
    if ok and validFrame(child) then
        return child
    end
    return nil
end

---获取子框架数量（接口不可用返回 0）
---@param frame any
---@return integer
function Bridge.UI.getFrameChildCount(frame)
    local fn = japiFn("DzFrameGetChildrenCount")
    if fn == nil or not validFrame(frame) then
        return 0
    end
    local ok, count = pcall(fn, frame)
    return ok and type(count) == "number" and count or 0
end

---读取框架在屏幕坐标系的矩形（宽 0..0.8，高 0..0.6，左下角为原点）
---优先读四个方向锚点，失败时退回「中心锚点 + 实际宽高」；仍失败返回 nil
---@param frame any
---@return table|nil { left, right, bottom, top, w, h }
function Bridge.UI.getFrameRect(frame)
    if not validFrame(frame) then
        return nil
    end
    local getPointX = japiFn("DzFrameGetPointX")
    local getPointY = japiFn("DzFrameGetPointY")
    if getPointX ~= nil and getPointY ~= nil then
        local okL, left = pcall(getPointX, frame, XG.UI.Anchor.LEFT)
        local okR, right = pcall(getPointX, frame, XG.UI.Anchor.RIGHT)
        local okB, bottom = pcall(getPointY, frame, XG.UI.Anchor.BOTTOM)
        local okT, top = pcall(getPointY, frame, XG.UI.Anchor.TOP)
        if okL and okR and okB and okT
            and type(left) == "number" and type(right) == "number"
            and type(bottom) == "number" and type(top) == "number"
            and right > left and top > bottom then
            return { left = left, right = right, bottom = bottom, top = top, w = right - left, h = top - bottom }
        end
    end
    local getWidth = japiFn("DzFrameGetRealWidth")
    local getHeight = japiFn("DzFrameGetRealHeight")
    if getPointX ~= nil and getPointY ~= nil and getWidth ~= nil and getHeight ~= nil then
        local okX, cx = pcall(getPointX, frame, XG.UI.Anchor.CENTER)
        local okY, cy = pcall(getPointY, frame, XG.UI.Anchor.CENTER)
        local okW, w = pcall(getWidth, frame)
        local okH, h = pcall(getHeight, frame)
        if okX and okY and okW and okH
            and type(cx) == "number" and type(cy) == "number"
            and type(w) == "number" and type(h) == "number"
            and w > 0 and h > 0 then
            return { left = cx - w / 2, right = cx + w / 2, bottom = cy - h / 2, top = cy + h / 2, w = w, h = h }
        end
    end
    return nil
end

---按名称关键词在直接子框架中查找（namePart 为 Lua 模式，大小写不敏感）；返回有序数组
---@param parent any
---@param pattern string Lua 模式（如 "Inventory"）
---@return any[]
function Bridge.UI.findChildrenByPattern(parent, pattern)
    local out = {}
    if not validFrame(parent) then
        return out
    end
    local count = Bridge.UI.getFrameChildCount(parent)
    for i = 0, count - 1 do
        local child = Bridge.UI.getFrameChild(parent, i)
        if validFrame(child) then
            local name = Bridge.UI.getFrameName(child)
            if name ~= nil and name ~= "" and string.find(string.lower(name), string.lower(pattern)) ~= nil then
                out[#out + 1] = child
            end
        end
    end
    return out
end

---导出框架树文本行（-uidump 调试用；深度/节点数受限）
---@param root any
---@param maxDepth integer|nil
---@param maxNodes integer|nil
---@return string[]
function Bridge.UI.describeFrameTree(root, maxDepth, maxNodes)
    local lines = {}
    local budget = maxNodes or 600
    local function walk(frame, depth)
        if budget <= 0 or depth > (maxDepth or 6) then
            return
        end
        budget = budget - 1
        local name = Bridge.UI.getFrameName(frame)
        local rect = Bridge.UI.getFrameRect(frame)
        local rectText = ""
        if rect ~= nil then
            rectText = string.format("  [x %.3f~%.3f  y %.3f~%.3f]", rect.left, rect.right, rect.bottom, rect.top)
        end
        local childCount = Bridge.UI.getFrameChildCount(frame)
        lines[#lines + 1] = string.format("%s%s%s  children=%d",
            string.rep("  ", depth), name ~= "" and name or "(无名)", rectText, childCount)
        for i = 0, math.min(childCount, 64) - 1 do
            local child = Bridge.UI.getFrameChild(frame, i)
            if validFrame(child) then
                walk(child, depth + 1)
            end
        end
    end
    if validFrame(root) then
        walk(root, 0)
    end
    return lines
end

------------------------------------------------------------------
-- 确定性同步时钟（防止 os.clock() 在联机端差异导致 Handle 分配异步）
------------------------------------------------------------------
local _syncClockTimer = nil
if type(jass.CreateTimer) == "function"
    and type(jass.TimerStart) == "function"
    and type(jass.TimerGetElapsed) == "function" then
    local okClock, clk = pcall(jass.CreateTimer)
    if okClock and clk ~= nil and clk ~= 0 then
        local okStart = pcall(jass.TimerStart, clk, 1e9, false, nil)
        if okStart then
            _syncClockTimer = clk
        end
    end
end

local function syncNow()
    if _syncClockTimer ~= nil then
        local okElapsed, elapsed = pcall(jass.TimerGetElapsed, _syncClockTimer)
        if okElapsed and type(elapsed) == "number" then
            return elapsed
        end
    end
    return os.clock()
end

---获取确定性同步游戏时钟（秒；跨形态冷却继承专用）
---@return number
function Bridge.now()
    return syncNow()
end

------------------------------------------------------------------
-- 联机同步随机数（严格走 War3 引擎 GetRandomInt/GetRandomReal，杜绝 Lua math.random 异步）
------------------------------------------------------------------
Bridge.Random = {}

---返回 [lo, hi] 区间内全端同步随机整数
---@param lo integer
---@param hi integer
---@return integer
function Bridge.Random.int(lo, hi)
    local a = math.floor(tonumber(lo) or 0)
    local b = math.floor(tonumber(hi) or a)
    if b < a then
        a, b = b, a
    end
    if type(jass.GetRandomInt) == "function" then
        local ok, v = pcall(jass.GetRandomInt, a, b)
        if ok and type(v) == "number" then
            return math.floor(v)
        end
    end
    return math.random(a, b)
end

---返回 [lo, hi] 区间内全端同步随机实数（无参时返回 [0, 1]）
---@param lo number|nil
---@param hi number|nil
---@return number
function Bridge.Random.real(lo, hi)
    local a = tonumber(lo) or 0.0
    local b = tonumber(hi) or 1.0
    if b < a then
        a, b = b, a
    end
    if type(jass.GetRandomReal) == "function" then
        local ok, v = pcall(jass.GetRandomReal, a, b)
        if ok and type(v) == "number" then
            return v
        end
    end
    return a + math.random() * (b - a)
end

------------------------------------------------------------------
-- 音效预热、节流与视距衰减播放（War3 1.27a / KKWE 高可靠方案）
---1) PreloadSound 预先触发 MPQ 解码并缓存时长，避免 1.27a 首次播放吞音；
---2) 显式初始化 SetSoundDuration / SetSoundChannel / SetSoundPitch，
---   避免未设时长被 KillSoundWhenDone 瞬间掐断导致完全静音；
---3) 使用 2D 音轨 + 本机镜头平面距离衰减 SetSoundVolume，既保留空间远近感，
---   又彻底免疫 KKWE/Win10+ 下 3D EAX 静音、拉高视距无声及立体声不兼容问题；
---   同步状态（句柄创建/启动/回收）全端一致，仅本地音量读镜头，绝不同步分叉。
------------------------------------------------------------------
local _soundLast = {}
local _soundDurations = {}
local _soundPreloaded = {}

local function getSoundDurationMs(path)
    local cached = _soundDurations[path]
    if cached ~= nil then
        return cached
    end
    local dur = 0
    if type(jass.GetSoundFileDuration) == "function" then
        local ok, val = pcall(jass.GetSoundFileDuration, path)
        if ok and type(val) == "number" and val > 0 then
            dur = math.floor(val)
        end
    end
    if dur < 600 then
        dur = 2500
    end
    _soundDurations[path] = dur
    return dur
end

local function computeLocalSpatialVolume(x, y, baseVol)
    local vol = math.max(0, math.min(127, math.floor((baseVol or 120) + 0.5)))
    if x == nil or y == nil then
        return vol
    end
    if type(jass.GetCameraTargetPositionX) ~= "function" or type(jass.GetCameraTargetPositionY) ~= "function" then
        return vol
    end
    local okX, camX = pcall(jass.GetCameraTargetPositionX)
    local okY, camY = pcall(jass.GetCameraTargetPositionY)
    if not okX or not okY or type(camX) ~= "number" or type(camY) ~= "number" then
        return vol
    end
    local dx = x - camX
    local dy = y - camY
    local dist = math.sqrt(dx * dx + dy * dy)
    if dist <= 1350 then
        return vol
    end
    if dist >= 3900 then
        return 0
    end
    local ratio = 1.0 - 0.78 * ((dist - 1350) / 2550)
    return math.max(18, math.min(127, math.floor(vol * ratio + 0.5)))
end

---预热音效文件（防止 War3 1.27a 首次播放吞音，幂等可重复调用）
---@param path string
---@return boolean
function Bridge.PreloadSound(path)
    if path == nil or path == "" then
        return false
    end
    if _soundPreloaded[path] then
        return true
    end
    _soundPreloaded[path] = true
    local dur = getSoundDurationMs(path)
    if type(jass.CreateSound) ~= "function" then
        return false
    end
    local ok, snd = pcall(jass.CreateSound, path, false, false, false, 10, 10, "")
    if not ok or snd == nil or snd == 0 then
        return false
    end
    if type(jass.SetSoundDuration) == "function" then
        pcall(jass.SetSoundDuration, snd, dur)
    end
    if type(jass.SetSoundVolume) == "function" then
        pcall(jass.SetSoundVolume, snd, 0)
    end
    if type(jass.StartSound) == "function" then
        pcall(jass.StartSound, snd)
    end
    if type(jass.StopSound) == "function" then
        pcall(jass.StopSound, snd, true, false)
    elseif type(jass.KillSoundWhenDone) == "function" then
        pcall(jass.KillSoundWhenDone, snd)
    end
    return true
end

local _masterVolumeScale = 1.0
local _musicVolumeScale = 1.0
local background

---本地音乐通道独立于技能音效，主音量调整时保留玩家的音乐比例。
function Bridge.setMusicVolume(scale, targetPlayer)
    if targetPlayer ~= nil and jass.GetLocalPlayer() ~= targetPlayer then return end
    _musicVolumeScale = math.max(0, math.min(1, tonumber(scale) or 0))
    local volume = math.floor(127 * _masterVolumeScale * _musicVolumeScale + 0.5)
    if background and background.sound then
        pcall(jass.SetSoundVolume, background.sound, background.fallback and 0 or volume)
    end
    if type(jass.SetMusicVolume) == "function" then
        pcall(jass.SetMusicVolume, volume)
    end
end

-- 长音轨单独持有一个循环 2D 声音，不能走短音效的预播、节流和 KillSoundWhenDone。
-- 后端选择只影响本机声音，创建、检查与销毁句柄均在同步时点执行。
function Bridge.startBackgroundMusic(path, durationMs)
    if background then return end
    local track = {}
    background = track
    local function useMusicChannel()
        track.fallback = true
        Bridge.setMusicVolume(_musicVolumeScale)
        pcall(jass.SetMapMusic, path, false, 0)
        pcall(jass.PlayMusic, path)
    end
    local ok, sound = pcall(jass.CreateSound, path, true, false, false, 10, 10, "")
    if ok and sound and sound ~= 0 then
        track.sound = sound
        pcall(jass.SetSoundDuration, sound, durationMs)
        pcall(jass.SetSoundChannel, sound, 0)
        pcall(jass.SetSoundPitch, sound, 1.0)
        Bridge.setMusicVolume(_musicVolumeScale)
        if not pcall(jass.StartSound, sound) then useMusicChannel() end
    else
        useMusicChannel()
    end
    Bridge.Timer.after(3, function()
        if background ~= track or track.fallback then return end
        local checked, playing = pcall(jass.GetSoundIsPlaying, sound)
        if checked and not playing then useMusicChannel() end
    end)
end

function Bridge.stopBackgroundMusic()
    if not background then return end
    if background.sound then pcall(jass.StopSound, background.sound, true, true) end
    if background.fallback then
        pcall(jass.ClearMapMusic)
        pcall(jass.StopMusic, true)
    end
    background = nil
end

---设置本机全局音量比例（0.0 ~ 1.0）：同步缩放 8 组原生音量通道、BGM 与 Lua 自定义音效
---@param scale number 0.0..1.0（如 0.5 表示减半）
---@param targetPlayer player|nil 传入时仅对该本地玩家生效；为 nil 时对本机生效
function Bridge.setMasterVolume(scale, targetPlayer)
    local s = math.max(0.0, math.min(1.0, tonumber(scale) or 0.5))
    if targetPlayer ~= nil and type(jass.GetLocalPlayer) == "function" then
        if jass.GetLocalPlayer() ~= targetPlayer then
            return s
        end
    end
    _masterVolumeScale = s
    if type(jass.VolumeGroupSetVolume) == "function" and type(jass.ConvertVolumeGroup) == "function" then
        for idx = 0, 7 do
            local ok, vg = pcall(jass.ConvertVolumeGroup, idx)
            if ok and vg ~= nil then
                pcall(jass.VolumeGroupSetVolume, vg, s)
            end
        end
    end
    Bridge.setMusicVolume(_musicVolumeScale)
    return s
end

function Bridge.getMasterVolume()
    return _masterVolumeScale
end

local function playSoundInternal(path, x, y, opts, managed)
    if type(jass.CreateSound) ~= "function" or type(jass.StartSound) ~= "function" then
        return false
    end
    if not _soundPreloaded[path] then
        Bridge.PreloadSound(path)
    end
    local dur = getSoundDurationMs(path)
    if managed and opts and opts.durationMs then
        dur = math.max(dur,math.ceil(opts.durationMs))
    end
    local ok, snd = pcall(jass.CreateSound, path, false, false, false, 10, 10, "")
    if not ok or snd == nil or snd == 0 then
        return false
    end
    local o = type(opts) == "table" and opts or nil
    local baseVol = ((o and o.volume) or 120) * _masterVolumeScale
    local pitch = (o and o.pitch) or 1.0
    local channel = (o and o.channel) or 0
    if type(jass.SetSoundDuration) == "function" then
        pcall(jass.SetSoundDuration, snd, dur)
    end
    if type(jass.SetSoundChannel) == "function" then
        pcall(jass.SetSoundChannel, snd, channel)
    end
    if type(jass.SetSoundPitch) == "function" then
        pcall(jass.SetSoundPitch, snd, pitch)
    end
    if type(jass.SetSoundVolume) == "function" then
        local vol = (x ~= nil and y ~= nil) and computeLocalSpatialVolume(x, y, baseVol) or math.max(0, math.min(127, math.floor(baseVol + 0.5)))
        pcall(jass.SetSoundVolume, snd, vol)
    end
    pcall(jass.StartSound, snd)
    if managed and type(jass.StopSound) == "function" then
        return true, function()
            if snd then
                pcall(jass.StopSound, snd, true, false)
                snd = nil
            end
        end
    end
    if type(jass.KillSoundWhenDone) == "function" then
        pcall(jass.KillSoundWhenDone, snd)
    end
    return true
end

---长施法音轨。调用方须在自然结束和提前取消时调用返回的回收函数。
function Bridge.startCastSound(path, x, y, volume, pitch, durationMs)
    local _, stop = playSoundInternal(path, x, y,
        {volume=volume,pitch=pitch,durationMs=durationMs},true)
    return stop
end

function Bridge.PlaySoundSafe(path, cooldown, opts)
    if path == nil or path == "" then
        if Bridge.DEBUG_RESOURCE_AUDIT then
            Bridge.Log.warn("[Bridge][Audit] 尝试播放空音效路径")
        end
        return false
    end
    local now = syncNow()
    local cd = cooldown or 0.1
    local last = _soundLast[path]
    if last ~= nil and now - last < cd then
        return false
    end
    _soundLast[path] = now
    playSoundInternal(path, nil, nil, opts)
    return true
end

---带节流与镜头空间衰减的技能音效，播放结束后自动回收
---@param path string
---@param x number
---@param y number
---@param z number|nil
---@param cooldown number|nil
---@param opts table|nil { volume?: 0..127, pitch?: number, channel?: integer }
function Bridge.PlaySoundAt(path, x, y, z, cooldown, opts)
    if path == nil or path == "" then
        return false
    end
    local now = syncNow()
    local cd = cooldown or 0.08
    local last = _soundLast[path]
    if last ~= nil and now - last < cd then
        return false
    end
    _soundLast[path] = now
    return playSoundInternal(path, x, y, opts)
end

---批量叠层播放复合音效（如重击+金属斩+烈焰爆裂），支持延迟错峰
---@param layers table[] 每项 { path, volume?, pitch?, delay?, cd?, channel? }
---@param x number
---@param y number
---@param z number|nil
function Bridge.PlaySoundLayer(layers, x, y, z)
    if type(layers) ~= "table" then
        return
    end
    for i = 1, #layers do
        local item = layers[i]
        if type(item) == "table" and item.path ~= nil and item.path ~= "" then
            local delay = item.delay or 0
            local opts = {
                volume = item.volume or 122,
                pitch = item.pitch or 1.0,
                channel = item.channel or 0,
            }
            if delay <= 0 then
                Bridge.PlaySoundAt(item.path, x, y, z or 60, item.cd or 0.06, opts)
            else
                Bridge.Timer.after(delay, function()
                    Bridge.PlaySoundAt(item.path, x, y, z or 60, item.cd or 0.06, opts)
                end)
            end
        end
    end
end

------------------------------------------------------------------
-- 特效并发熔断 + 活跃句柄硬上限 + 漂浮字池护栏（防 War3 1.27a DX9/TextTag 溢出闪退）
---高频受击/反应特效超限自动跳过非核心特效保帧率，全端使用同步时钟保证零异步
------------------------------------------------------------------
local EFFECT_WINDOW = 0.25       -- 滑动突发窗口（秒）
local EFFECT_WINDOW_CAP = 28     -- 0.25s 窗口内非核心特效上限（防粒子池瞬时爆表）
local EFFECT_CELL_CD = 0.06      -- 同模型同 128 格内非核心特效去重间隔（秒）
local MAX_ACTIVE_EFFECTS = 64    -- 非核心特效并发活跃硬上限
local MAX_CORE_ACTIVE = 96       -- 含核心特效在内的绝对并发安全上限
local FLOAT_TEXT_WINDOW = 1.50   -- 漂浮字统计窗口（秒）
local FLOAT_TEXT_CAP = 36        -- 1.5s 窗口内漂浮字上限（为传送门常驻铭牌永久预留 64 槽，绝不击穿 War3 100 上限）
local FLOAT_TEXT_PRIORITY_CAP = 44 -- 暴击/高伤飘字额外预留 8 槽，仍为常驻铭牌留足 56 槽（远低于 War3 100 上限）

local _fxBurstStamps = {}
local _fxCellLast = {}
local _fxActiveCount = 0
local _fxTracked = setmetatable({}, { __mode = "k" })
local _fxAuditCreated = 0
local _floatTextStamps = {}

local function trackFxCreated(e)
    if e ~= nil and not _fxTracked[e] then
        _fxTracked[e] = true
        _fxActiveCount = _fxActiveCount + 1
    end
    return e
end

local function trackFxDestroyed(e)
    if e ~= nil and _fxTracked[e] then
        _fxTracked[e] = nil
        _fxActiveCount = math.max(0, _fxActiveCount - 1)
    end
end

---@param modelPath string
---@param isCore boolean|nil 核心特效（BOSS/技能主体）不受普通突发窗口限制，仍受绝对硬上限保护
---@param x number|nil
---@param y number|nil
---@return boolean 是否放行
local function fxAdmit(modelPath, isCore, x, y)
    if modelPath == nil or modelPath == "" then
        if Bridge.DEBUG_RESOURCE_AUDIT then
            Bridge.Log.warn("[Bridge][Audit] 空特效模型路径被拦截")
        end
        return false
    end
    if _fxActiveCount >= (isCore and MAX_CORE_ACTIVE or MAX_ACTIVE_EFFECTS) then
        if Bridge.DEBUG_RESOURCE_AUDIT then
            Bridge.Log.warn(string.format("[Bridge][Audit] 活跃特效达上限 (%d)，跳过 %s",
                _fxActiveCount, tostring(modelPath)))
        end
        return false
    end
    if isCore then
        return true
    end
    local now = syncNow()
    if x ~= nil and y ~= nil then
        local cellKey = modelPath .. "|" .. tostring(math.floor(x / 128)) .. "," .. tostring(math.floor(y / 128))
        local last = _fxCellLast[cellKey]
        if last ~= nil and now - last < EFFECT_CELL_CD then
            return false
        end
        _fxCellLast[cellKey] = now
    end
    -- 滑动窗口计数（全端同 syncNow，保证各端丢弃决策完全一致）
    local keep = {}
    local count = 1
    for i = 1, #_fxBurstStamps do
        if now - _fxBurstStamps[i] < EFFECT_WINDOW then
            keep[#keep + 1] = _fxBurstStamps[i]
            count = count + 1
        end
    end
    _fxBurstStamps = keep
    if count > EFFECT_WINDOW_CAP then
        if Bridge.DEBUG_RESOURCE_AUDIT then
            Bridge.Log.warn(string.format("[Bridge][Audit] 特效熔断触发（窗口 %.2fs 内 %d 个），跳过 %s",
                EFFECT_WINDOW, count, tostring(modelPath)))
        end
        return false
    end
    _fxBurstStamps[#_fxBurstStamps + 1] = now
    return true
end

---护栏特效门面（签名与 xg.Effect 完全一致；timed/create/onUnit 均纳入并发上限管理）
Bridge.Effect = setmetatable({}, { __index = XG.Effect })

---只切换已分配句柄的本地可见性，不能在本地事件中创建或销毁特效。
function Bridge.Effect.setVisible(fx, visible)
    local show = japiFn("DzSetEffectVisible")
    if fx and show then pcall(show, fx, visible == true) end
end

function Bridge.Effect.moveLabel(tag, x, y, z)
    if tag ~= nil and type(jass.SetTextTagPos) == "function" then
        jass.SetTextTagPos(tag, x, y, z)
    end
end

---获取当前受追踪的活跃特效数（供性能压测与调试诊断）
function Bridge.Effect.activeCount()
    return _fxActiveCount
end

---重置特效熔断统计（切图/测试隔离专用）
function Bridge.Effect.resetBudget()
    _fxBurstStamps = {}
    _fxCellLast = {}
    _floatTextStamps = {}
    _fxActiveCount = 0
    _fxTracked = setmetatable({}, { __mode = "k" })
end

-- 常驻场景模型有独立的硬上限，切房显式销毁，不占用技能和预警的突发额度。
Bridge.Scenery = {}
local scenery, sceneryCount = {}, 0
function Bridge.Scenery.create(path, x, y, opts)
    if sceneryCount >= 45 or not path or path == "" then return nil end
    local fx = XG.Effect.create(path, x, y, opts)
    if not fx or fx == 0 then return nil end
    scenery[fx] = true
    sceneryCount = sceneryCount + 1
    return fx
end

function Bridge.Scenery.destroy(fx)
    if not scenery[fx] then return end
    scenery[fx] = nil
    sceneryCount = sceneryCount - 1
    XG.Effect.destroy(fx)
end

---创建持久可移动特效（纳入活跃上限追踪）
function Bridge.Effect.create(modelPath, x, y, opts)
    local isCore = type(opts) ~= "table" or opts.core ~= false
    if not fxAdmit(modelPath, isCore, x, y) then
        return nil
    end
    if Bridge.DEBUG_RESOURCE_AUDIT then
        _fxAuditCreated = (_fxAuditCreated or 0) + 1
    end
    return trackFxCreated(XG.Effect.create(modelPath, x, y, opts))
end

---销毁持久特效句柄（同步扣减活跃计数）
function Bridge.Effect.destroy(e)
    trackFxDestroyed(e)
    XG.Effect.destroy(e)
end

---持久绑定特效到单位附加点（调用方通过 destroy 销毁）
function Bridge.Effect.attach(modelPath, unit, attachPoint, opts)
    local core = type(opts) ~= "table" or opts.core ~= false
    if not fxAdmit(modelPath, core) then
        return nil
    end
    if Bridge.DEBUG_RESOURCE_AUDIT then
        _fxAuditCreated = (_fxAuditCreated or 0) + 1
    end
    return trackFxCreated(XG.Effect.attach(modelPath, unit, attachPoint))
end

---在单位附加点播放限时或一次性特效（纳入活跃上限追踪）
function Bridge.Effect.onUnit(modelPath, unit, attachPoint, duration, opts)
    local isCore = type(opts) == "table" and opts.core or false
    if not fxAdmit(modelPath, isCore) then
        return nil
    end
    if Bridge.DEBUG_RESOURCE_AUDIT then
        _fxAuditCreated = (_fxAuditCreated or 0) + 1
    end
    if duration == nil or duration <= 0 then
        XG.Effect.onUnit(modelPath, unit, attachPoint, duration)
        return nil
    end
    local fx = trackFxCreated(XG.Effect.attach(modelPath, unit, attachPoint or "origin"))
    if fx ~= nil then
        Bridge.Timer.after(duration, function()
            Bridge.Effect.destroy(fx)
        end)
    end
    return fx
end

---一次性特效（带熔断与同格去重）
function Bridge.Effect.burst(modelPath, x, y, opts)
    local isCore = type(opts) == "table" and opts.core or false
    if not fxAdmit(modelPath, isCore, x, y) then
        return nil
    end
    if Bridge.DEBUG_RESOURCE_AUDIT then
        _fxAuditCreated = (_fxAuditCreated or 0) + 1
    end
    return XG.Effect.burst(modelPath, x, y)
end

---限时特效（带熔断与活跃计数；到期自动回收）
function Bridge.Effect.timed(modelPath, x, y, duration, optsScale, opts)
    local isCore = type(opts) == "table" and opts.core or false
    if not fxAdmit(modelPath, isCore, x, y) then
        return nil
    end
    if Bridge.DEBUG_RESOURCE_AUDIT then
        _fxAuditCreated = (_fxAuditCreated or 0) + 1
    end
    local createOpts
    if type(optsScale) == "table" then
        createOpts = optsScale
    elseif optsScale ~= nil then
        createOpts = { scale = optsScale }
    end
    local fx = trackFxCreated(XG.Effect.create(modelPath, x, y, createOpts))
    if fx ~= nil then
        Bridge.Timer.after(duration or 1.0, function()
            Bridge.Effect.destroy(fx)
        end)
    end
    return fx
end

---带 TextTag 池防溢出护栏的漂浮文字（永久保留 64 槽给常驻铭牌，全端同步截流）
function Bridge.Effect.floatText(text, x, y, opts)
    local now = syncNow()
    local keep = {}
    for i = 1, #_floatTextStamps do
        if now - _floatTextStamps[i] < FLOAT_TEXT_WINDOW then
            keep[#keep + 1] = _floatTextStamps[i]
        end
    end
    _floatTextStamps = keep
    local cap = (type(opts) == "table" and opts.priority == true) and FLOAT_TEXT_PRIORITY_CAP or FLOAT_TEXT_CAP
    if #_floatTextStamps >= cap then
        return nil
    end
    _floatTextStamps[#_floatTextStamps + 1] = now
    return XG.Effect.floatText(text, x, y, opts)
end

---动态调整已有特效的缩放倍数（同步更新 XG 内部缩放追踪表）
function Bridge.Effect.setScale(e, scale)
    XG.Effect.setScale(e, scale)
end

---动态更新已有特效的水平朝向角
function Bridge.Effect.setYaw(e, yawDeg, scaleOverride)
    XG.Effect.setYaw(e, yawDeg, scaleOverride)
end

---查询坐标地形高度（仅供视觉特效世界 Z 轴补正使用）
function Bridge.Effect.getTerrainZ(x, y)
    if type(XG.Effect.getTerrainZ) == "function" then
        return XG.Effect.getTerrainZ(x, y)
    end
    return 0
end

---动态更新已有特效的 3D 偏航/俯仰/缩放姿态（支持三轴非等比缩放，供持续光束扫射使用）
function Bridge.Effect.setTransform(e, yawDeg, pitchDeg, scaleX, scaleY, scaleZ)
    if type(XG.Effect.setTransform) == "function" then
        XG.Effect.setTransform(e, yawDeg, pitchDeg, scaleX, scaleY, scaleZ)
    else
        XG.Effect.setYaw(e, yawDeg, scaleX)
    end
end

------------------------------------------------------------------
-- 存档驱动桥接（平台服务端存档 + 严格单人 DEBUG 本地文件降级）
------------------------------------------------------------------
Bridge.Archive = {}

---检测当前运行环境是否具备平台服务端存档接口（DzAPI / KKAPI）
---@return boolean
function Bridge.Archive.isServerAvailable()
    local dz = XG.dzapi
    return dz ~= nil
        and type(dz.DzAPI_Map_SaveServerValue) == "function"
        and type(dz.DzAPI_Map_GetServerValue) == "function"
        and type(dz.DzAPI_Map_GetServerValueErrorCode) == "function"
        and japi ~= nil
        and type(japi.RequestExtraStringData) == "function"
        and type(japi.RequestExtraBooleanData) == "function"
        and type(japi.RequestExtraIntegerData) == "function"
end

---读取玩家服务端存档键值
---@param player player
---@param key string
---@return string|nil value, integer errCode
function Bridge.Archive.loadServer(player, key)
    if player == nil or type(key) ~= "string" or key == "" or not Bridge.Archive.isServerAvailable() then
        return nil, -1
    end
    local dz = XG.dzapi
    local okCode, errCode = pcall(dz.DzAPI_Map_GetServerValueErrorCode, player)
    if not okCode or type(errCode) ~= "number" or errCode ~= 0 then
        return nil, type(errCode) == "number" and errCode or -1
    end
    local okVal, val = pcall(dz.DzAPI_Map_GetServerValue, player, key)
    if not okVal then
        return nil, -1
    end
    return val, 0
end

---写入玩家服务端存档键值
---@param player player
---@param key string
---@param value string
---@return boolean
function Bridge.Archive.saveServer(player, key, value)
    if player == nil or type(key) ~= "string" or key == "" or not Bridge.Archive.isServerAvailable() then
        return false
    end
    local ok, res = pcall(XG.dzapi.DzAPI_Map_SaveServerValue, player, key, tostring(value or ""))
    return ok and res == true
end

---上报平台地图统计字段（DzAPI_Map_Stat_SetStat；非平台环境安全跳过）
---@param player player
---@param key string
---@param value any
---@return boolean
function Bridge.Archive.reportStat(player, key, value)
    if player == nil or type(key) ~= "string" or key == "" or not Bridge.Archive.isServerAvailable() then
        return false
    end
    local dz = XG.dzapi
    if dz == nil or type(dz.DzAPI_Map_Stat_SetStat) ~= "function" then
        return false
    end
    local ok = pcall(dz.DzAPI_Map_Stat_SetStat, player, key, tostring(value or ""))
    return ok == true
end

---是否允许本地文件降级持久化（严格限定单人且 Bridge.DEBUG_MODE 为真，且未接入平台服务端存档时才允许）
---@return boolean
function Bridge.Archive.isLocalFallbackAllowed()
    if Bridge.Archive.isServerAvailable() then
        return false
    end
    if Bridge.DEBUG_MODE ~= true then
        return false
    end
    local users = Bridge.Player.activeUsers()
    return type(users) == "table" and #users <= 1
end

---单人调试模式下读取本地存档文件
---@param path string
---@return string|nil
function Bridge.Archive.loadLocalFile(path)
    if not Bridge.Archive.isLocalFallbackAllowed() or type(path) ~= "string" or path == "" then
        return nil
    end
    if type(io) ~= "table" or type(io.open) ~= "function" then
        return nil
    end
    local ok, fh = pcall(io.open, path, "rb")
    if not ok or fh == nil then
        return nil
    end
    local okRead, content = pcall(function()
        return fh:read("*a")
    end)
    pcall(function() fh:close() end)
    if not okRead then
        return nil
    end
    return content
end

---单人调试模式下写入本地存档文件
---@param path string
---@param content string
---@return boolean
function Bridge.Archive.saveLocalFile(path, content)
    if not Bridge.Archive.isLocalFallbackAllowed() or type(path) ~= "string" or path == "" then
        return false
    end
    if type(io) ~= "table" or type(io.open) ~= "function" then
        return false
    end
    local ok, fh = pcall(io.open, path, "wb")
    if not ok or fh == nil then
        return false
    end
    local okWrite = pcall(function()
        fh:write(tostring(content or ""))
    end)
    pcall(function() fh:close() end)
    return okWrite == true
end

------------------------------------------------------------------
-- jass / japi 白名单代理（防 API 幻觉：白名单外访问直接报错）
------------------------------------------------------------------
local JASS_ALLOW = {
    -- 常量（业务残存引用；新增代码请使用语义封装或 Bridge.CONST）
    UNIT_STATE_MANA = true,
    UNIT_STATE_MAX_MANA = true,
    UNIT_STATE_LIFE = true,
    UNIT_STATE_MAX_LIFE = true,
    PLAYER_STATE_RESOURCE_GOLD = true,
    PLAYER_STATE_RESOURCE_LUMBER = true,
    PLAYER_SLOT_STATE_PLAYING = true,
    PLAYER_SLOT_STATE_EMPTY = true,
    PLAYER_SLOT_STATE_LEFT = true,
    PLAYER_COLOR_RED = true,
    WEAPON_TYPE_WHOKNOWS = true,
    ATTACK_TYPE_NORMAL = true,
    DAMAGE_TYPE_UNIVERSAL = true,
    -- 函数（残存低阶用法，逐步收编）
    GetUnitState = true,
    SetUnitState = true,
    ConvertUnitState = true,
    SetUnitFlyHeight = true,
    GetWidgetLife = true,
}

local JAPI_ALLOW = {
    DzCreateFrameByTagName = true,
    DzFrameSetSize = true,
    DzFrameSetAllPoints = true,
    DzFrameSetText = true,
    DzDestroyFrame = true,
}

local function makeProxy(source, allow, tag)
    return setmetatable({}, {
        __index = function(_, k)
            if allow[k] then
                return source[k]
            end
            error("[Bridge] 禁止绕过桥接层调用底层 API: " .. tag .. "." .. tostring(k)
                .. "（请在 bridge/engine_bridge.lua 增加语义封装）", 2)
        end,
        __newindex = function()
            error("[Bridge] 禁止写入底层代理表 " .. tag, 2)
        end,
    })
end

---白名单底层代理（残存调用迁移过渡用；新代码一律用语义封装）
Bridge.jass = makeProxy(jass, JASS_ALLOW, "jass")
Bridge.japi = makeProxy(japi or {}, JAPI_ALLOW, "japi")

---常用底层常量直通（只读）
Bridge.CONST = {
    UNIT_STATE_LIFE = jass.UNIT_STATE_LIFE,
    UNIT_STATE_MAX_LIFE = jass.UNIT_STATE_MAX_LIFE,
    UNIT_STATE_MANA = jass.UNIT_STATE_MANA,
    UNIT_STATE_MAX_MANA = jass.UNIT_STATE_MAX_MANA,
    PLAYER_STATE_RESOURCE_GOLD = jass.PLAYER_STATE_RESOURCE_GOLD,
    PLAYER_SLOT_STATE_PLAYING = jass.PLAYER_SLOT_STATE_PLAYING,
    MAP_CONTROL_USER = jass.MAP_CONTROL_USER,
    MAP_CONTROL_COMPUTER = jass.MAP_CONTROL_COMPUTER,
    PLAYER_COLOR_RED = jass.PLAYER_COLOR_RED,
}

------------------------------------------------------------------
-- 资源审计周期任务
------------------------------------------------------------------
if Bridge.DEBUG_RESOURCE_AUDIT then
    Bridge.Timer.every(5.0, function()
        Bridge.Log.info(string.format("[Bridge][Audit] 特效创建累计: %d", _fxAuditCreated or 0))
    end)
end

Bridge.Log.info("[Bridge] 引擎桥接层初始化完成")

return Bridge
