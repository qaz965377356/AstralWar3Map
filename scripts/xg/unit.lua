---单位操作模块
---封装单位创建、销毁、属性修改（优先走 japi.SetUnitState 命中 yd_jass_api 扩展）、指令下达、范围选取与伤害结算

local jass = require "jass.common"
local japi = require "jass.japi"
local Util = require "xg.util"

---@class CoreUnit
local Unit = {}

---判断句柄是否有效（兼容 handle_level = 1 或 0）
---@param u any
---@return boolean
local function isValidHandle(u)
    return u ~= nil and u ~= 0
end

---创建单位
---@param owner player 归属玩家
---@param typeId integer|string 单位类型ID
---@param x number X坐标
---@param y number Y坐标
---@param facing number|nil 面向角度（默认270）
---@return unit|nil
function Unit.create(owner, typeId, x, y, facing)
    return jass.CreateUnit(owner, Util.s2id(typeId), x, y, facing or 270)
end

---移除单位
---@param u unit|nil
function Unit.remove(u)
    if isValidHandle(u) then
        jass.RemoveUnit(u)
    end
end

---杀死单位
---@param u unit|nil
function Unit.kill(u)
    if isValidHandle(u) then
        jass.KillUnit(u)
    end
end

---判断单位是否存活
---@param u unit|nil
---@return boolean
function Unit.isAlive(u)
    if not isValidHandle(u) then
        return false
    end
    return jass.GetWidgetLife(u) > 0.405 and not jass.IsUnitType(u, jass.UNIT_TYPE_DEAD)
end

---判断单位是否为英雄
---@param u unit|nil
---@return boolean
function Unit.isHero(u)
    if not isValidHandle(u) then
        return false
    end
    return jass.IsUnitType(u, jass.UNIT_TYPE_HERO)
end

---判断单位是否为建筑
---@param u unit|nil
---@return boolean
function Unit.isStructure(u)
    if not isValidHandle(u) then
        return false
    end
    return jass.IsUnitType(u, jass.UNIT_TYPE_STRUCTURE)
end

---判断单位是否为指定玩家的敌对单位
---@param u unit|nil
---@param player player|nil
---@return boolean
function Unit.isEnemy(u, player)
    if not isValidHandle(u) or not isValidHandle(player) then
        return false
    end
    return jass.IsUnitEnemy(u, player)
end

---获取单位当前坐标
---@param u unit
---@return number, number
function Unit.getXY(u)
    return jass.GetUnitX(u), jass.GetUnitY(u)
end

---设置单位当前坐标（会打断单位当前指令）
---@param u unit
---@param x number
---@param y number
function Unit.setXY(u, x, y)
    if isValidHandle(u) then
        jass.SetUnitPosition(u, x, y)
    end
end

---IsTerrainPathable 返回 true 表示该路径类型受阻。只读同步寻路网格。
function Unit.canStandAt(x, y)
    if type(jass.IsTerrainPathable) ~= "function" or jass.PATHING_TYPE_WALKABILITY == nil then
        return false
    end
    return not jass.IsTerrainPathable(x, y, jass.PATHING_TYPE_WALKABILITY)
end

function Unit.isHidden(u)
    return isValidHandle(u) and type(jass.IsUnitHidden) == "function" and jass.IsUnitHidden(u)
end

function Unit.finishBlink(u)
    if not isValidHandle(u) then return end
    if Unit.isHidden(u) then jass.ShowUnit(u, true) end
    if type(jass.GetUnitCurrentOrder) == "function" and jass.GetUnitCurrentOrder(u) == 0
        and type(jass.ResetUnitAnimation) == "function" then
        jass.ResetUnitAnimation(u)
    end
end

---不打断当前施法/移动指令设置单位坐标（使用 SetUnitX/SetUnitY，供瞬步技能在 SPELL_EFFECT 内位移而不吞原生 CD）
---@param u unit
---@param x number
---@param y number
function Unit.setXYKeepOrder(u, x, y)
    if isValidHandle(u) then
        if type(jass.SetUnitX) == "function" and type(jass.SetUnitY) == "function" then
            jass.SetUnitX(u, x)
            jass.SetUnitY(u, y)
        else
            jass.SetUnitPosition(u, x, y)
        end
    end
end

---读取单位扩展属性（优先走 japi.GetUnitState 命中 yd_jass_api，回退 jass.GetUnitState）
---@param u unit|nil
---@param state unitstate
---@return number
function Unit.getState(u, state)
    if not isValidHandle(u) or state == nil then
        return 0
    end
    if japi ~= nil and type(japi.GetUnitState) == "function" then
        return japi.GetUnitState(u, state) or 0
    end
    return jass.GetUnitState(u, state) or 0
end

---设置单位扩展属性（优先走 japi.SetUnitState 命中 yd_jass_api，回退 jass.SetUnitState）
---@param u unit|nil
---@param state unitstate
---@param value number
function Unit.setState(u, state, value)
    if not isValidHandle(u) or state == nil or value == nil then
        return
    end
    if japi ~= nil and type(japi.SetUnitState) == "function" then
        japi.SetUnitState(u, state, value)
    else
        jass.SetUnitState(u, state, value)
    end
end

---获取单位当前生命值
---@param u unit
---@return number
function Unit.getHp(u)
    return jass.GetUnitState(u, jass.UNIT_STATE_LIFE)
end

---获取单位最大生命值
---@param u unit
---@return number
function Unit.getMaxHp(u)
    return Unit.getState(u, jass.UNIT_STATE_MAX_LIFE)
end

---设置单位当前生命值
---@param u unit
---@param hp number
function Unit.setHp(u, hp)
    if not isValidHandle(u) then
        return
    end
    local maxHp = Unit.getMaxHp(u)
    local clamped = Util.clamp(hp, 0, maxHp)
    jass.SetUnitState(u, jass.UNIT_STATE_LIFE, clamped)
end

---设置单位最大生命值（依赖 yd_jass_api japi.SetUnitState）
---@param u unit|nil
---@param maxHp number 最大生命值（必须 > 0）
---@param fillLife boolean|nil 是否同时将当前生命补满（默认 true）
function Unit.setMaxHp(u, maxHp, fillLife)
    if not isValidHandle(u) or maxHp == nil or maxHp <= 0 then
        return
    end
    pcall(Unit.setState, u, jass.UNIT_STATE_MAX_LIFE, maxHp)
    if fillLife ~= false then
        jass.SetUnitState(u, jass.UNIT_STATE_LIFE, maxHp)
    end
end

---设置单位最大魔法值（依赖 yd_jass_api japi.SetUnitState）
---@param u unit|nil
---@param maxMana number 最大魔法值（>= 0）
---@param fillMana boolean|nil 是否同时将当前魔法补满（默认 true）
function Unit.setMaxMana(u, maxMana, fillMana)
    if not isValidHandle(u) or maxMana == nil or maxMana < 0 then
        return
    end
    pcall(Unit.setState, u, jass.UNIT_STATE_MAX_MANA, maxMana)
    if fillMana ~= false then
        jass.SetUnitState(u, jass.UNIT_STATE_MANA, maxMana)
    end
end

---设置单位基础攻击伤害（ConvertUnitState(0x12)）
---@param u unit|nil
---@param dmg number 基础伤害
function Unit.setBaseDamage(u, dmg)
    if not isValidHandle(u) or dmg == nil then
        return
    end
    pcall(Unit.setState, u, jass.ConvertUnitState(0x12), dmg)
end

---获取单位当前护甲（ConvertUnitState(0x20)）
---@param u unit|nil
---@return number
function Unit.getArmor(u)
    if not isValidHandle(u) then
        return 0
    end
    local ok, val = pcall(Unit.getState, u, jass.ConvertUnitState(0x20))
    if ok and type(val) == "number" then
        return val
    end
    return 0
end

---设置单位护甲（ConvertUnitState(0x20)）
---@param u unit|nil
---@param armor number 护甲值
function Unit.setArmor(u, armor)
    if not isValidHandle(u) or armor == nil then
        return
    end
    pcall(Unit.setState, u, jass.ConvertUnitState(0x20), armor)
end

---按增量增减单位护甲
---@param u unit|nil
---@param delta number 护甲变化量（可为负）
function Unit.addArmor(u, delta)
    if not isValidHandle(u) or delta == nil or delta == 0 then
        return
    end
    Unit.setArmor(u, Unit.getArmor(u) + delta)
end

---治疗单位（不超过最大生命值）
---@param u unit
---@param amount number 治疗量
function Unit.heal(u, amount)
    if not Unit.isAlive(u) or amount <= 0 then
        return
    end
    Unit.setHp(u, Unit.getHp(u) + amount)
end

---批量设置单位属性（基于 KKWE yd_jass_api japi.SetUnitState，确保最大生命/攻击/护甲真实生效）
---@param u unit
---@param opts { maxHp:number|nil, maxMana:number|nil, damage:number|nil, armor:number|nil, moveSpeed:number|nil, scale:number|nil }
function Unit.setStats(u, opts)
    if not isValidHandle(u) or type(opts) ~= "table" then
        return
    end
    if opts.maxHp ~= nil and opts.maxHp > 0 then
        Unit.setMaxHp(u, opts.maxHp, true)
    end
    if opts.maxMana ~= nil and opts.maxMana >= 0 then
        Unit.setMaxMana(u, opts.maxMana, true)
    end
    if opts.damage ~= nil then
        Unit.setBaseDamage(u, opts.damage)
    end
    if opts.armor ~= nil then
        Unit.setArmor(u, opts.armor)
    end
    if opts.moveSpeed ~= nil then
        pcall(jass.SetUnitMoveSpeed, u, opts.moveSpeed)
    end
    if opts.scale ~= nil then
        pcall(jass.SetUnitScale, u, opts.scale, opts.scale, opts.scale)
    end
end

---命令单位攻击移动到指定坐标
---@param u unit
---@param x number
---@param y number
function Unit.issueAttackMove(u, x, y)
    if Unit.isAlive(u) then
        jass.IssuePointOrder(u, "attack", x, y)
    end
end

---命令单位移动到指定坐标
---@param u unit
---@param x number
---@param y number
function Unit.issueMove(u, x, y)
    if Unit.isAlive(u) then
        jass.IssuePointOrder(u, "move", x, y)
    end
end

---命令单位攻击指定目标
---@param u unit
---@param target unit
function Unit.issueAttackTarget(u, target)
    if Unit.isAlive(u) and Unit.isAlive(target) then
        jass.IssueTargetOrder(u, "attack", target)
    end
end

---为单位添加技能并设置等级
---@param u unit
---@param abilId integer|string 技能ID
---@param level integer|nil 技能等级（默认1）
function Unit.addAbility(u, abilId, level)
    if not isValidHandle(u) then
        return
    end
    local id = Util.s2id(abilId)
    jass.UnitAddAbility(u, id)
    if level ~= nil and level > 1 then
        jass.SetUnitAbilityLevel(u, id, level)
    end
end

---在指定坐标复活英雄
---@param hero unit 英雄单位
---@param x number X坐标
---@param y number Y坐标
---@param showEffect boolean|nil 是否播放复活特效（默认 true）
---@return boolean 是否复活成功
function Unit.reviveHero(hero, x, y, showEffect)
    if not isValidHandle(hero) then
        return false
    end
    return jass.ReviveHero(hero, x, y, showEffect ~= false)
end

---选取圆形范围内的单位并立即销毁临时单位组（零句柄泄露）
---@param x number 中心X
---@param y number 中心Y
---@param radius number 半径
---@param filterFn (fun(u:unit):boolean)|nil 过滤回调
---@return unit[] 匹配的单位列表
function Unit.enumInRange(x, y, radius, filterFn)
    local group = jass.CreateGroup()
    jass.GroupEnumUnitsInRange(group, x, y, radius, nil)
    local list = {}
    while true do
        local u = jass.FirstOfGroup(group)
        if not isValidHandle(u) then
            break
        end
        jass.GroupRemoveUnit(group, u)
        if filterFn == nil or filterFn(u) then
            list[#list + 1] = u
        end
    end
    jass.DestroyGroup(group)
    return list
end

---对目标造成伤害（魔法技能改用 DAMAGE_TYPE_ENHANCED 穿透 War3 原生魔免，防止地狱火/魔免召唤物卡死法师）
---@param source unit 伤害来源
---@param target unit 受伤目标
---@param amount number 伤害值
---@param isMagic boolean|nil 是否为法术技能伤害（默认 false）
---@return boolean
function Unit.damage(source, target, amount, isMagic)
    if not isValidHandle(source) or not Unit.isAlive(target) or amount <= 0 then
        return false
    end
    local attackType = isMagic and jass.ATTACK_TYPE_MAGIC or jass.ATTACK_TYPE_HERO
    local damageType = isMagic and (jass.DAMAGE_TYPE_ENHANCED or jass.DAMAGE_TYPE_UNIVERSAL) or jass.DAMAGE_TYPE_NORMAL
    return jass.UnitDamageTarget(source, target, amount, true, false, attackType, damageType, jass.WEAPON_TYPE_WHOKNOWS)
end

---设置单位顶点染色与透明度（0~255；传 255,255,255,255 还原）
---@param u unit|nil
---@param r integer|nil
---@param g integer|nil
---@param b integer|nil
---@param a integer|nil
function Unit.setVertexColor(u, r, g, b, a)
    if isValidHandle(u) and type(jass.SetUnitVertexColor) == "function" then
        pcall(jass.SetUnitVertexColor, u, r or 255, g or 255, b or 255, a or 255)
    end
end

---只在战斗怪出生时清理原生野怪行为，战斗中不持续驱散睡眠或暂停。
function Unit.prepareCreep(u)
    if not isValidHandle(u) then return end
    jass.SetUnitCreepGuard(u, false)
    jass.UnitAddSleep(u, false)
    jass.UnitAddSleepPerm(u, false)
    if jass.UnitIsSleeping(u) then jass.UnitWakeUp(u) end
end

function Unit.isIdle(u)
    return isValidHandle(u) and jass.GetUnitCurrentOrder(u) == 0
end

---移除单位原生警戒点（防止 Player(12) 中立敌对野怪被风筝后脱战回跑）
---@param u unit|nil
function Unit.removeGuardPosition(u)
    if isValidHandle(u) and type(jass.RemoveGuardPosition) == "function" then
        pcall(jass.RemoveGuardPosition, u)
    end
end

local _stateAtkIntervalKey = nil
local _stateAtkSpeedKey = nil

local function atkIntervalStateKey()
    if _stateAtkIntervalKey == nil and type(jass.ConvertUnitState) == "function" then
        _stateAtkIntervalKey = jass.ConvertUnitState(0x25)
    end
    return _stateAtkIntervalKey
end

local function atkSpeedStateKey()
    if _stateAtkSpeedKey == nil and type(jass.ConvertUnitState) == "function" then
        _stateAtkSpeedKey = jass.ConvertUnitState(0x51)
    end
    return _stateAtkSpeedKey
end

---读取单位攻击间隔（ConvertUnitState(0x25)，yd_jass_api 扩展；不可用时返回 nil）
---@param u unit|nil
---@return number|nil
function Unit.getAttackInterval(u)
    if not isValidHandle(u) then
        return nil
    end
    local key = atkIntervalStateKey()
    if key == nil then
        return nil
    end
    local ok, val = pcall(Unit.getState, u, key)
    if ok and type(val) == "number" and val > 0 then
        return val
    end
    return nil
end

---实时修改单位攻击间隔（ConvertUnitState(0x25)，安全区间 [0.15, 5.0]）
---@param u unit|nil
---@param interval number
function Unit.setAttackInterval(u, interval)
    if not isValidHandle(u) or type(interval) ~= "number" then
        return
    end
    local key = atkIntervalStateKey()
    if key == nil then
        return
    end
    local clamped = Util.clamp(interval, 0.15, 5.0)
    pcall(Unit.setState, u, key, clamped)
end

---读取单位当前攻击速度倍率（ConvertUnitState(0x51)，1.0=+100%攻速；不可用时返回 nil）
---@param u unit|nil
---@return number|nil
function Unit.getAttackSpeed(u)
    if not isValidHandle(u) then
        return nil
    end
    local key = atkSpeedStateKey()
    if key == nil then
        return nil
    end
    local ok, val = pcall(Unit.getState, u, key)
    if ok and type(val) == "number" then
        return val
    end
    return nil
end

---实时修改单位攻击速度倍率（ConvertUnitState(0x51)，0=基础攻速，1.0=+100%攻速）
---@param u unit|nil
---@param speedFactor number
function Unit.setAttackSpeed(u, speedFactor)
    if not isValidHandle(u) or type(speedFactor) ~= "number" then
        return
    end
    local key = atkSpeedStateKey()
    if key == nil then
        return
    end
    pcall(Unit.setState, u, key, speedFactor)
end

---解除 War3 原生攻速上下限（允许高攻速/自定义攻速实时生效）
---@param minFactor number|nil 默认 0.20
---@param maxFactor number|nil 默认 8.00
function Unit.unlockAttackSpeedLimit(minFactor, maxFactor)
    if japi == nil then
        return
    end
    if type(japi.DzDisableAttackSpeedLimit) == "function" then
        pcall(japi.DzDisableAttackSpeedLimit)
    end
    if type(japi.DzSetMinMaxAttackSpeedFactor) == "function" then
        pcall(japi.DzSetMinMaxAttackSpeedFactor, minFactor or 0.20, maxFactor or 8.00)
    end
end

---设置单位原生鼠标指向 UI 与原版血条显隐（配合头顶自定义血条防重影）
---@param u unit|nil
---@param visible boolean
function Unit.setPreselectUIVisible(u, visible)
    if not isValidHandle(u) or japi == nil or type(japi.DzSetUnitPreselectUIVisible) ~= "function" then
        return
    end
    pcall(japi.DzSetUnitPreselectUIVisible, u, visible == true)
end

return Unit
