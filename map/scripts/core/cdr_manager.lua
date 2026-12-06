---[L1] 冷却缩减管理（CDR 单一实现点）
---监听施法事件（ON_SPELL_CAST 派发点），按英雄属性池汇总的 cdr 缩放 Q/W/E/R 冷却。
---KKWE 实测 japi 写技能实例冷却不可靠，采用兜底方案：施法成功后按缩减比例
---提前「移除+重挂」技能清除冷却（数值确定生效）。
---例：8s 技能 + 25% CDR → 6s 时重挂，实际冷却 6s；重复施法取消旧计划、按最后一次施法计时。

local Bridge = require "bridge.engine_bridge"
local EventBus = require "core.event_bus"
local Match = require "core.match_state"
local AttrManager = require "core.attr_manager"
local Entity = require "core.entity"

---@class CdrManager
local CdrManager = {}

---@type fun(pid:integer):table|nil 属性聚合器
local _getStats = nil
---@type fun(hero:unit):integer|nil 英雄->玩家索引
local _getHeroPid = nil
---@type table<string, number>|nil 基础冷却表
local _skillCooldowns = nil
local _maxCdr = 40
local _cdrDriftStep = 0

---配置冷却表与 CDR 上限（由模式或技能包注入）
---@param opts { skillCooldowns:table<string, number>|nil, maxCdr:number|nil }
function CdrManager.configure(opts)
    if type(opts) ~= "table" then
        return
    end
    if type(opts.skillCooldowns) == "table" then
        _skillCooldowns = opts.skillCooldowns
    end
    if type(opts.maxCdr) == "number" then
        _maxCdr = opts.maxCdr
    end
end

---动态注册单个技能的基础冷却
---@param idStr string
---@param cooldown number
function CdrManager.registerCooldown(idStr, cooldown)
    if type(idStr) ~= "string" or type(cooldown) ~= "number" then
        return
    end
    if _skillCooldowns == nil then
        _skillCooldowns = {}
    end
    _skillCooldowns[idStr] = cooldown
end

local function lookupCooldown(idStr)
    if _skillCooldowns ~= nil and _skillCooldowns[idStr] ~= nil then
        return _skillCooldowns[idStr]
    end
    return nil
end

---注入属性查询通道
---@param getStats fun(pid:integer):table
---@param getHeroPid fun(hero:unit):integer|nil
function CdrManager.bind(getStats, getHeroPid)
    _getStats = getStats
    _getHeroPid = getHeroPid
end

---@type table<unit, table<string, thread-handle>> 施法者 -> 技能ID -> 重挂计划
local _plans = {}

---读取英雄当前 CDR 百分比（含上限截断）
---@param target any pid 或 unit
---@return number cdr 0~maxCdr
function CdrManager.getHeroCdr(target)
    if target == nil then
        return 0
    end
    if _getStats ~= nil then
        local s = _getStats(target)
        return math.min((s and s.cdr) or 0, _maxCdr)
    end
    local s = AttrManager.getTotal(target)
    return math.min((s and s.cdr) or 0, _maxCdr)
end

---取消指定单位已排期的 CDR 重挂计划（变形或死亡时防跨形态误挂回）
---@param unit unit
---@param idStr string|nil 传入四字符技能 ID 时仅取消该技能；nil 时取消该单位全部计划
function CdrManager.cancelUnitPlans(unit, idStr)
    if unit == nil or unit == 0 then
        return
    end
    local plans = _plans[unit]
    if plans == nil then
        return
    end
    if idStr ~= nil then
        local handle = plans[idStr]
        plans[idStr] = nil
        if handle ~= nil and handle.cancel ~= nil then
            handle.cancel()
        end
        return
    end
    _plans[unit] = nil
    for _, handle in Bridge.Util.safePairs(plans) do
        if handle ~= nil and handle.cancel ~= nil then
            handle.cancel()
        end
    end
end

local function isCombatBlocked()
    if type(Match.isCombatBlocked) == "function" then
        return Match.isCombatBlocked()
    end
    return Match.isOver()
end

local _inited = false

---初始化：施法监听 + CDR 重挂计划 + 施法事件派发
function CdrManager.init()
    if _inited then
        return
    end
    _inited = true
    Bridge.Event.onSpellEffect(nil, function(caster, abilId)
        if isCombatBlocked() then return end
        local idStr = Bridge.Util.id2s(abilId)
        local baseCd = lookupCooldown(idStr)
        local pid = (_getHeroPid ~= nil and _getHeroPid(caster)) or Entity.getHeroPid(caster)

        -- 派发 ON_SPELL_CAST（施法联动天赋 / 遗物 / 白板技能派发 / 统计的统一挂点）
        EventBus.emit("ON_SPELL_CAST", {
            caster = caster,
            abilityId = abilId,
            abilityIdStr = idStr,
            pid = pid,
            baseCd = baseCd,
        })

        -- CDR 兜底：仅对已知基础冷却的自定义技能生效
        if baseCd == nil or isCombatBlocked() then
            return
        end
        local cdr = 0
        if pid ~= nil and _getStats ~= nil then
            cdr = CdrManager.getHeroCdr(pid)
        elseif AttrManager.sourceCount(caster) > 0 then
            cdr = CdrManager.getHeroCdr(caster)
        elseif pid ~= nil then
            cdr = CdrManager.getHeroCdr(pid)
        end
        if cdr <= 0 then
            return
        end
        -- 减少的 CD 量：浅蓝色在施法英雄身上飘过（例：8s + 25% = CD -2.0s）
        if baseCd > 0 then
            local hx, hy = Bridge.Unit.getXY(caster)
            _cdrDriftStep = ((_cdrDriftStep or 0) % 7) + 1
            local drift = math.rad(55 + _cdrDriftStep * 9)
            Bridge.Effect.floatText(string.format("CD -%.1fs", baseCd * cdr / 100), hx, hy, {
                r = 135, g = 206, b = 250, size = 0.019,
                lifespan = 1.5, fadepoint = 0.75,
                vx = math.cos(drift) * 0.026, vy = math.sin(drift) * 0.026,
            })
        end
        local plans = _plans[caster]
        if plans == nil then
            plans = {}
            _plans[caster] = plans
        end
        local prev = plans[idStr]
        if prev ~= nil and prev.cancel ~= nil then
            prev.cancel()
        end
        plans[idStr] = Bridge.Timer.after(baseCd * (1 - cdr / 100), function()
            if _plans[caster] == plans then
                plans[idStr] = nil
            end
            if isCombatBlocked() or not Bridge.Unit.isAlive(caster) then
                return
            end
            local prevLv = type(Bridge.Unit.getAbilityLevel) == "function" and Bridge.Unit.getAbilityLevel(caster, abilId) or 1
            if prevLv <= 0 then
                return
            end
            Bridge.Unit.removeAbility(caster, abilId)
            Bridge.Unit.addAbility(caster, abilId, prevLv)
            if type(Bridge.Unit.makeAbilityPermanent) == "function" then
                Bridge.Unit.makeAbilityPermanent(caster, abilId)
            end
        end)
    end)

    -- 施法者死亡时取消并清理重挂计划，防句柄悬挂与复活后误触发
    Bridge.Event.onUnitDeath(function(dyingUnit)
        CdrManager.cancelUnitPlans(dyingUnit)
    end)

    Bridge.Log.info("[CdrManager] 冷却缩减管理初始化完成")
end

return CdrManager
