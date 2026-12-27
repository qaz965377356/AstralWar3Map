---[L1] 统一伤害管线（单一入口 + 防递归锁 + 事件钩子）
---所有玩法系统造成的伤害统一经 Damage.fire 走同一管线：
---  构造 DamageContext → ON_DAMAGE_PRE（护盾吸收/增减伤）→ 元素反应（融化x2 / 灵息+15%）
---  → 暴击加成 → 引擎结算 → 元素附着 → 漂浮伤害数字 → ON_DAMAGE_POST（暗金特效/统计）
---护甲减免由引擎按攻击/伤害类型执行（physical=英雄攻击/magic=魔法/true=无视护甲），
---本框架负责护甲之前的全部乘区，保证全图只有一套伤害计算逻辑。
---
---防递归铁律：管线深度上限 2 层（主伤害 → 派生伤害）。剧变反应、暗金特效等
---「伤害结算过程中派生的二次伤害」必须携带 isSecondary = true；超过深度上限直接丢弃，
---杜绝二次反应伤害引发死循环。
---英雄普攻为引擎自动攻击，无法被 Lua 拦截：其物理暴击/吸血/附魔/顺劈仍在
---落地伤害事件（equip_system.onUnitDamaged）结算，但复用本框架的同一套子计算与伤害出口。

local Bridge = require "bridge.engine_bridge"
local EventBus = require "core.event_bus"
local Match = require "core.match_state"
local CombatNative = require "core.combat_native"
local AttrManager = require "core.attr_manager"
local Entity = require "core.entity"

---@class GameDamage
local Damage = {}

---@type fun(on:boolean)|nil 可选的普攻落地守卫；只由实际安装了监听的系统注入
local _systemGuard
---@type table|nil 可选元素适配器（由 core.element_system 或 systems.element_plugin 注入）
local _elementHandler = nil
---@type fun(hero:unit, fx:number|nil, fy:number|nil):number|nil 可选外部法术暴击判定器
local _spellCritRoller = nil
local _baseCritDamage = 150
local LN10 = 2.302585092994046
local _floatCfg = {
    minSize = 0.0185,
    baseSize = 0.020,
    maxNormalSize = 0.030,
    critBonus = 0.0048,
    reactionBonus = 0.0015,
    secondaryPenalty = 0.0012,
    maxCritSize = 0.036,
    logLow = 1.7,       -- ~50 伤害起算基础字号
    logSpan = 2.7,      -- ~25,000 伤害达普通字号上限
    highDmgColorAt = 1500,
    megaCritAt = 5000,
}
local _skillScaling = {
    enabled = false,
    apBaseline = 120,
    apDivisor = 300,
    lvPivot = 6,
    lvPer = 0.08,
}
local _resistCfg = {
    enabled = false,
    minPhysicalDamage = 1,
    maxMagicResist = 75,
}

---伤害类型
Damage.TYPE_PHYSICAL = "physical" -- 物理伤害（启用自定义抗性时按物抗做加减法，否则走引擎护甲）
Damage.TYPE_MAGIC = "magic"       -- 法术伤害（启用自定义抗性时按魔抗百分比减免）
Damage.TYPE_TRUE = "true"         -- 真实伤害（DAMAGE_TYPE_UNIVERSAL，无视护甲与双抗）

---递归深度上限：主伤害(1) + 派生伤害(2)，第 3 层直接丢弃
local MAX_PIPELINE_DEPTH = 2

---@type fun(target:any):table|nil 属性聚合器
local _getStats = nil
---@type fun(hero:unit):integer|nil 英雄->玩家索引
local _getHeroPid = nil
---@type fun(hero:unit):number 攻击力估算
local _getAttackPower = nil

---配置伤害管线通用参数（如基础暴击伤害百分比、后期技能成长乘区、飘字缩放参数、双抗规则）
---@param opts { baseCritDamage:number|nil, skillScaling:table|nil, floatText:table|nil, resist:table|nil }
function Damage.configure(opts)
    if type(opts) ~= "table" then
        return
    end
    if type(opts.baseCritDamage) == "number" then
        _baseCritDamage = opts.baseCritDamage
    end
    if type(opts.skillScaling) == "table" then
        for k, v in pairs(opts.skillScaling) do
            _skillScaling[k] = v
        end
    end
    if type(opts.floatText) == "table" then
        for k, v in pairs(opts.floatText) do
            if type(v) == "number" and _floatCfg[k] ~= nil then
                _floatCfg[k] = v
            end
        end
    end
    if type(opts.resist) == "table" then
        if opts.resist.enabled ~= nil then
            _resistCfg.enabled = opts.resist.enabled == true
        end
        if type(opts.resist.minPhysicalDamage) == "number" then
            _resistCfg.minPhysicalDamage = opts.resist.minPhysicalDamage
        end
        if type(opts.resist.maxMagicResist) == "number" then
            _resistCfg.maxMagicResist = opts.resist.maxMagicResist
        end
    end
end

---物理抗性直减计算（加减法直接减免，默认保底 1 点伤害）
---@param rawAmount number 原始物理伤害
---@param physRes number|nil 目标物理抗性（支持负抗增伤）
---@param minFloor number|nil 最低保底伤害（默认读取 _resistCfg.minPhysicalDamage 或 1）
---@return number
function Damage.applyPhysicalResist(rawAmount, physRes, minFloor)
    local raw = tonumber(rawAmount) or 0
    if raw <= 0 then
        return 0
    end
    local floorVal = (minFloor ~= nil) and minFloor or (_resistCfg.minPhysicalDamage or 1)
    local res = tonumber(physRes) or 0
    local after = raw - res
    if after < floorVal then
        return floorVal
    end
    return after
end

---魔法抗性百分比减免计算（如 magRes=10 则受到 90% 魔法伤害，封顶 maxMagicResist%）
---@param rawAmount number 原始魔法伤害
---@param magRes number|nil 目标魔法抗性（百分比数值，如 10 表示减伤 10%）
---@param maxCap number|nil 魔抗上限（默认读取 _resistCfg.maxMagicResist 或 75）
---@return number
function Damage.applyMagicResist(rawAmount, magRes, maxCap)
    local raw = tonumber(rawAmount) or 0
    if raw <= 0 then
        return 0
    end
    local cap = (maxCap ~= nil) and maxCap or (_resistCfg.maxMagicResist or 75)
    local mr = math.min(cap, tonumber(magRes) or 0)
    local mult = math.max(1.0 - cap / 100.0, 1.0 - mr / 100.0)
    return raw * mult
end

---注入或移除可选元素系统适配器（不注入时无元素反应，倍率恒为 1）
---@param handler table|nil
function Damage.setElementHandler(handler)
    _elementHandler = handler
end

---注入可选外部法术暴击判定器
---@param fn fun(hero:unit, fx:number|nil, fy:number|nil):number|nil
function Damage.setSpellCritRoller(fn)
    _spellCritRoller = fn
end

---注入属性查询通道（避免模块循环引用）
---@param getStats fun(pid:integer):table
---@param getHeroPid fun(hero:unit):integer|nil
---@param getAttackPower fun(hero:unit):number
---@param markSystemDamage fun(on:boolean)|nil 原生普攻落地守卫（未安装装备时可省略，默认走 CombatNative）
function Damage.bind(getStats, getHeroPid, getAttackPower, markSystemDamage)
    _getStats = getStats
    _getHeroPid = getHeroPid
    _getAttackPower = getAttackPower
    _systemGuard = markSystemDamage
end

-- 只包住引擎扣血：同步落地回调不应把系统伤害当成普攻；异常也必须释放同一层守卫。
local function guardedHit(hit, ...)
    local guard = _systemGuard or CombatNative.markSystemDamage
    guard(true)
    local ok, err = pcall(hit, ...)
    guard(false)
    if not ok then error(err, 0) end
end

local _driftStep = 0

local function syncRandInt(lo, hi)
    if Bridge.Random ~= nil and type(Bridge.Random.int) == "function" then
        return Bridge.Random.int(lo, hi)
    end
    return math.random(lo, hi)
end

---物理暴击 roll（普攻落地事件与框架路径共用同一判定）
---@param stats table 聚合属性
---@return boolean triggered 是否触发
---@return number bonus 加伤倍率（未触发为 0；调用方负责实际结算）
function Damage.rollPhysicalCrit(stats)
    if (stats.crit or 0) <= 0 or syncRandInt(1, 10000) > stats.crit * 100 then
        return false, 0
    end
    local mult = (_baseCritDamage + (stats.critDmg or 0)) / 100
    return true, mult
end

local function resolveUnitStats(unit)
    if _getStats ~= nil then
        local pid = _getHeroPid ~= nil and _getHeroPid(unit) or Entity.getHeroPid(unit)
        if pid ~= nil then
            return _getStats(pid)
        end
    end
    if AttrManager.sourceCount(unit) > 0 then
        return AttrManager.getTotal(unit)
    end
    local pid = (_getHeroPid ~= nil and _getHeroPid(unit)) or Entity.getHeroPid(unit)
    if pid ~= nil then
        return AttrManager.getTotal(pid)
    end
    return nil
end

---只读查询任意单位（英雄或怪物）在伤害管线内的汇总属性
---@param unit unit|nil
---@return table|nil
function Damage.getTargetStats(unit)
    if unit == nil or unit == 0 then
        return nil
    end
    return resolveUnitStats(unit)
end

local function isCombatBlocked()
    if type(Match.isCombatBlocked) == "function" then
        return Match.isCombatBlocked()
    end
    return Match.isOver()
end

---法术暴击判定（每次施法判定一次，成功则放大整次技能伤害；零装备依赖）
---@param hero unit 施法英雄
---@param fx number|nil 提示文字位置 X
---@param fy number|nil 提示文字位置 Y
---@return number 暴击倍率（未触发返回 1）
function Damage.rollSpellCrit(hero, fx, fy)
    if hero == nil or isCombatBlocked() then
        return 1
    end
    if _spellCritRoller ~= nil then
        return _spellCritRoller(hero, fx, fy)
    end
    local s = resolveUnitStats(hero)
    if s == nil or (s.spellCrit or 0) <= 0 or syncRandInt(1, 10000) > s.spellCrit * 100 then
        return 1
    end
    local mult = (_baseCritDamage + (s.spellCritDmg or 0)) / 100
    if Bridge.Effect ~= nil and type(Bridge.Effect.floatText) == "function" then
        local x, y = fx, fy
        if x == nil then
            x, y = Bridge.Unit.getXY(hero)
        end
        Bridge.Effect.floatText("法术暴击!", x, y, { r = 80, g = 170, b = 255, size = 0.028, z = 58, lifespan = 1.2, priority = true })
    end
    return mult
end

---计算动态伤害飘字样式：伤害越高（对数缩放）字号越大，暴击与元素反应额外放大并高亮
---@param amount number 伤害数值
---@param opts { physCrit:boolean|nil, spellCritMult:number|nil, isCrit:boolean|nil, critKind:string|nil, mult:number|nil, isSecondary:boolean|nil }|nil
---@return table style
function Damage.computeFloatStyle(amount, opts)
    opts = opts or {}
    local amt = math.max(1, tonumber(amount) or 0)
    local isPhysCrit = (opts.physCrit == true) or (opts.isCrit == true and opts.critKind == "physical")
    local isSpellCrit = (opts.spellCritMult ~= nil and opts.spellCritMult > 1) or (opts.isCrit == true and opts.critKind ~= "physical")
    local isCrit = isPhysCrit or isSpellCrit

    local log10Val = math.log(amt) / LN10
    local span = math.max(0.1, _floatCfg.logSpan or 2.7)
    local t = (log10Val - (_floatCfg.logLow or 1.7)) / span
    if t < 0 then t = 0 elseif t > 1 then t = 1 end

    local size = _floatCfg.baseSize + t * (_floatCfg.maxNormalSize - _floatCfg.baseSize)
    if opts.isSecondary == true and not isCrit then
        size = math.max(_floatCfg.minSize, size - (_floatCfg.secondaryPenalty or 0.0012))
    end
    if (opts.mult or 1) > 1.1 then
        size = size + (_floatCfg.reactionBonus or 0.0015)
    end
    if isCrit then
        size = math.min(_floatCfg.maxCritSize, size + (_floatCfg.critBonus or 0.0048))
    else
        size = math.min(_floatCfg.maxNormalSize, size)
    end

    local text = tostring(math.floor(amt))
    local r, g, b = 255, 255, 255
    if isPhysCrit then
        r, g, b = 255, 72, 64
        text = text .. (amt >= (_floatCfg.megaCritAt or 5000) and "!!" or "!")
    elseif isSpellCrit then
        r, g, b = 85, 185, 255
        text = text .. (amt >= (_floatCfg.megaCritAt or 5000) and "!!" or "!")
    elseif amt >= (_floatCfg.highDmgColorAt or 1500) then
        r, g, b = 255, 236, 150
    end

    local highDmg = amt >= (_floatCfg.highDmgColorAt or 1500)
    local lifespan = isCrit and 1.80 or (highDmg and 1.65 or 1.45)
    local fadepoint = lifespan * 0.52
    local z = isCrit and 42 or (highDmg and 34 or 26)
    local speed = isCrit and 0.036 or 0.032

    return {
        text = text,
        r = r,
        g = g,
        b = b,
        size = size,
        lifespan = lifespan,
        fadepoint = fadepoint,
        z = z,
        speed = speed,
        isCrit = isCrit,
        priority = isCrit or highDmg,
    }
end

---在目标单位头顶展示动态字号伤害数字（技能与普攻共用）
---@param target unit
---@param amount number
---@param opts table|nil
---@return table|nil style
function Damage.showFloatText(target, amount, opts)
    if target == nil or target == 0 or (tonumber(amount) or 0) < 1 then
        return nil
    end
    if Bridge.Effect == nil or type(Bridge.Effect.floatText) ~= "function" then
        return nil
    end
    local style = Damage.computeFloatStyle(amount, opts)
    local tx, ty = Bridge.Unit.getXY(target)
    _driftStep = (_driftStep % 11) + 1
    local drift = math.rad(35 + _driftStep * 10) -- 确定性扇形错开，不消耗联机随机数
    Bridge.Effect.floatText(style.text, tx or 0, ty or 0, {
        r = style.r,
        g = style.g,
        b = style.b,
        size = style.size,
        z = style.z,
        lifespan = style.lifespan,
        fadepoint = style.fadepoint,
        vx = math.cos(drift) * style.speed,
        vy = math.sin(drift) * style.speed,
        priority = style.priority,
    })
    return style
end

---吸血结算（按实际伤害比例回复）
---@param source unit
---@param amount number 实际落地伤害
---@param stats table
function Damage.applyLifesteal(source, amount, stats)
    if (stats.leech or 0) <= 0 or amount <= 0 then
        return
    end
    local heal = amount * stats.leech / 100
    if heal >= 1 then
        Bridge.Unit.heal(source, heal)
        if heal >= 25 and Bridge.Effect ~= nil and type(Bridge.Effect.floatText) == "function" then
            local hx, hy = Bridge.Unit.getXY(source)
            Bridge.Effect.floatText(string.format("+%d 吸血", math.floor(heal)), hx, hy,
                { r = 100, g = 255, b = 120, size = 0.019 })
        end
    end
end

---确定性选取范围内最近的敌人（分裂箭/连锁闪电等多目标选取共用）
---按 (距离, 句柄ID) 排序保证所有客户端选取结果一致，避免不同步
---注意：真实环境中单位句柄是 userdata，不能直接比较大小，必须经 GetHandleId 取同步数值
---@param x number 中心X
---@param y number 中心Y
---@param radius number 搜索半径
---@param count number 最多返回数量
---@param owner player 伤害来源方（用于敌对过滤）
---@param excludeUnit unit|nil 排除的单位（如主目标）
---@return unit[] 距离升序的敌对存活单位列表
function Damage.pickNearestEnemies(x, y, radius, count, owner, excludeUnit)
    local candidates = Bridge.Unit.enumInRange(x, y, radius, function(u)
        return u ~= excludeUnit
            and Bridge.Unit.isAlive(u)
            and not Bridge.Unit.isStructure(u)
            and Bridge.Unit.isEnemy(u, owner)
    end)
    table.sort(candidates, function(a, b)
        local ax, ay = Bridge.Unit.getXY(a)
        local bx, by = Bridge.Unit.getXY(b)
        local da = (ax - x) * (ax - x) + (ay - y) * (ay - y)
        local db = (bx - x) * (bx - x) + (by - y) * (by - y)
        if da ~= db then
            return da < db
        end
        -- 句柄ID为全网同步数值，作并列距离的稳定排序键（句柄本体是 userdata 不可比较）
        return Bridge.Unit.handleId(a) < Bridge.Unit.handleId(b)
    end)
    if #candidates > count then
        for i = #candidates, count + 1, -1 do
            candidates[i] = nil
        end
    end
    return candidates
end

---@type integer 当前递归深度
local _depth = 0

---当前管线递归深度（测试/审计用）
---@return integer
function Damage.currentDepth()
    return _depth
end

---管线主体（fire 的内部实现，pcall 保护确保深度计数必然回退）
---@param ctx table DamageContext
---@return number|nil 实际结算伤害（引擎护甲减免前）；nil 表示钩子已结束对局，本次未落地
local function runPipeline(ctx)
    -- 1) ON_DAMAGE_PRE：护盾吸收 / 增减伤 / 元素转化（订阅方可修改 ctx.amount / ctx.element / ctx.cancel）
    EventBus.emit("ON_DAMAGE_PRE", ctx)
    if isCombatBlocked() then return nil end
    if ctx.cancel then
        ctx.finalAmount = 0
        return nil
    end
    local amount = ctx.amount

    -- 1.5) 英雄技能后期成长乘区（攻击力联动 + 等级 + spellAmp 技能增伤，不作用于普攻与非技能派生）
    local srcStats = resolveUnitStats(ctx.source)
    if srcStats ~= nil and not ctx.fromNativeAttack and not ctx.skipPipelineSpellAmp and (not ctx.isSecondary or ctx.isSkill) then
        local ampMult = 1 + math.max(0, srcStats.spellAmp or 0) / 100
        local growthMult = 1
        if _skillScaling.enabled then
            local ap = _getAttackPower ~= nil and _getAttackPower(ctx.source) or 0
            local lv = (Bridge.Hero ~= nil and type(Bridge.Hero.getLevel) == "function")
                and (Bridge.Hero.getLevel(ctx.source) or 1) or 1
            local extraAp = math.max(0, ap - (_skillScaling.apBaseline or 120))
            growthMult = 1 + extraAp / (_skillScaling.apDivisor or 300)
                + math.max(0, lv - (_skillScaling.lvPivot or 6)) * (_skillScaling.lvPer or 0.08)
        end
        amount = amount * growthMult * ampMult
    end

    -- 2) 元素反应（可选插件；未装配时倍率为 1）
    local mult = 1
    if not ctx.skipElement and _elementHandler ~= nil and type(_elementHandler.beforeDamage) == "function" then
        mult = _elementHandler.beforeDamage(ctx.target, ctx.element, ctx.source) or 1
    end
    ctx.mult = mult
    amount = amount * mult

    -- 3) 暴击加成（法术主伤害未显式传 spellCritMult 时自动按 spellCrit 判定）
    local physCrit = false
    if ctx.spellCritMult ~= nil and ctx.spellCritMult ~= 1 then
        amount = amount * ctx.spellCritMult -- 法术暴击：调用方整次施法 roll 一次
    elseif (ctx.damageType == Damage.TYPE_MAGIC or (ctx.damageType == Damage.TYPE_TRUE and ctx.isSkill))
        and ctx.spellCritMult == nil
        and not ctx.isSecondary and not ctx.fromNativeAttack then
        local autoCrit = Damage.rollSpellCrit(ctx.source)
        if autoCrit > 1 then
            ctx.spellCritMult = autoCrit
            amount = amount * autoCrit
        end
    elseif ctx.damageType == Damage.TYPE_PHYSICAL and not ctx.isSecondary and not ctx.fromNativeAttack then
        if srcStats ~= nil then
            local triggered, critMult = Damage.rollPhysicalCrit(srcStats)
            if triggered then
                physCrit = true
                amount = amount * critMult
            end
        end
    end
    ctx.physCrit = physCrit
    ctx.rawBeforeResist = amount

    -- 3.5) 自定义双抗结算（开启 resist.enabled 后：物理做直减、魔法做百分比减免、真实伤害无视双抗）
    if _resistCfg.enabled == true and not ctx.ignoreResist then
        local tgtStats = resolveUnitStats(ctx.target)
        if tgtStats ~= nil then
            if ctx.damageType == Damage.TYPE_PHYSICAL then
                amount = Damage.applyPhysicalResist(amount, tgtStats.physRes)
                ctx.physResApplied = tgtStats.physRes or 0
            elseif ctx.damageType == Damage.TYPE_MAGIC then
                amount = Damage.applyMagicResist(amount, tgtStats.magRes)
                ctx.magResApplied = tgtStats.magRes or 0
            end
        end
    end
    -- 最终减免与锁血按暴击、反应、抗性结算后的数值处理。
    ctx.finalAmount = amount
    EventBus.emit("ON_DAMAGE_RESOLVED", ctx)
    amount = math.max(0, ctx.finalAmount)
    ctx.finalAmount = amount
    if amount == 0 or ctx.cancel then return nil end

    -- 4) 引擎结算（启用自定义双抗时走 damageTrue 绕过原版护甲避免二次减免；否则由引擎按攻击/伤害类型减免）
    -- 元素反应回调也可能结束对局；此时尚未扣血，不派发伤后钩子。
    if isCombatBlocked() then return nil end
    if ctx.damageType == Damage.TYPE_TRUE or (_resistCfg.enabled == true and type(Bridge.Unit.damageTrue) == "function") then
        guardedHit(Bridge.Unit.damageTrue, ctx.source, ctx.target, amount)
    else
        guardedHit(Bridge.Unit.damage, ctx.source, ctx.target, amount, ctx.damageType ~= Damage.TYPE_PHYSICAL)
    end

    -- 5) 元素附着（反应已消耗旧附着时，本次元素仍会附着）
    if not ctx.skipElement and _elementHandler ~= nil and type(_elementHandler.afterDamage) == "function" then
        _elementHandler.afterDamage(ctx.target, ctx.element)
    end

    return amount
end

---统一伤害出口（伤害计算唯一入口）
---opts: {
---   source unit, target unit, amount number,
---   type string|nil "physical"|"magic"|"true"（默认 magic）,
---   element string|nil 元素（fire/frost/water/thunder/light，参与元素反应）,
---   spellCritMult number|nil 法术暴击倍率（调用方整次施法已 roll 时传入）,
---   silent boolean|nil 不展示伤害文字（反应提示不受影响）,
---   isSecondary boolean|nil 派生伤害（反应/暗金特效等二次伤害，受深度上限保护）,
---   fromNativeAttack boolean|nil 普攻落地派生的伤害（暴击/顺劈/分裂等，不计入命中类被动）
--- }
---@return number 实际结算伤害（引擎护甲减免前；被守卫/校验/深度上限拦截时为 0）
function Damage.fire(opts)
    local source = opts.source
    local target = opts.target
    local amount = opts.amount or 0
    if amount <= 0 or source == nil or source == 0 or target == nil or target == 0 then
        return 0
    end
    if isCombatBlocked()
        or not Bridge.Unit.isAlive(source)
        or not Bridge.Unit.isAlive(target)
        or not Bridge.Unit.isEnemy(target, Bridge.Player.owner(source)) then
        return 0
    end

    -- 防递归锁：超过深度上限直接丢弃（主伤害 1 层 + 派生伤害 1 层）
    if _depth >= MAX_PIPELINE_DEPTH then
        return 0
    end

    ---@class DamageContext
    local ctx = {
        source = source,
        target = target,
        amount = amount,
        damageType = opts.type or Damage.TYPE_MAGIC,
        element = opts.element,
        spellCritMult = opts.spellCritMult,
        silent = opts.silent,
        isSecondary = opts.isSecondary == true,
        isSkill = opts.isSkill == true,
        skipElement = opts.skipElement == true, -- 无属性会消耗附着，纯延续伤害必须显式跳过元素插件
        isContinuation = opts.isContinuation == true, -- 同一主动技能的后续段，供单次触发型被动去重
        skipPipelineSpellAmp = opts.skipPipelineSpellAmp == true,
        fromNativeAttack = opts.fromNativeAttack == true,
        ignoreResist = opts.ignoreResist == true,
        cancel = false,
    }

    _depth = _depth + 1
    local ok, settled = pcall(runPipeline, ctx)
    if not ok then
        _depth = _depth - 1
        Bridge.Log.error("[Damage] 管线执行异常: " .. tostring(settled))
        return 0
    end
    if settled == nil or ctx.cancel then
        _depth = _depth - 1
        return 0
    end

    -- 6) 伤害数字：字号随伤害对数放大，暴击/元素反应进一步放大；白=普通 暖金=高伤 蓝=法暴 红=物暴
    if not ctx.silent and settled >= 1 then
        Damage.showFloatText(target, settled, {
            physCrit = ctx.physCrit,
            spellCritMult = ctx.spellCritMult,
            mult = ctx.mult,
            isSecondary = ctx.isSecondary,
        })
    end

    -- 7) ON_DAMAGE_POST：暗金特效 / 伤害统计 / 亡语钩子（保持 _depth 护栏防无限递归）
    local okPost, errPost = pcall(EventBus.emit, "ON_DAMAGE_POST", ctx)
    _depth = _depth - 1
    if not okPost then
        Bridge.Log.error("[Damage] ON_DAMAGE_POST 异常: " .. tostring(errPost))
    end

    return settled
end

return Damage
