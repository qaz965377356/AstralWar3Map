---[L1] 引擎单位属性单向写入器（从 equip_system 抽离，跨模式共用）
---按 unit 句柄记录基线与差量，幂等写入三维永久差量、最大生命增量、主属性联动攻击、
---AId1..AId8 护甲技能组合及移速上限；支持死亡复活后安全重放。

local Bridge = require "bridge.engine_bridge"

---@class CoreStatApplier
local StatApplier = {}

local ARMOR_ABILITY_SET = {
    { 8, "AId8" },
    { 7, "AId7" },
    { 5, "AId5" },
    { 4, "AId4" },
    { 3, "AId3" },
    { 2, "AId2" },
    { 1, "AId1" },
}

local _unitCfg = {}
local _baseline = {}
local _appliedHp = {}
local _appliedAttrs = {}
local _appliedArmor = {}

local function decomposeArmor(total, maxArmor)
    local cap = maxArmor or 30
    local remaining = math.max(0, math.min(math.floor(total or 0), cap))
    local list = {}
    for i = 1, #ARMOR_ABILITY_SET do
        local value = ARMOR_ABILITY_SET[i][1]
        if remaining >= value then
            remaining = remaining - value
            list[#list + 1] = ARMOR_ABILITY_SET[i][2]
        end
    end
    return list
end

---单独同步 AId1..AId8 护甲技能组合（差量增删，防重复叠加）
---@param unit unit
---@param armorTotal number|nil
---@param maxArmor integer|nil
function StatApplier.applyArmor(unit, armorTotal, maxArmor)
    if unit == nil or unit == 0 then
        return
    end
    if type(Bridge.Unit.removeAbility) ~= "function" or type(Bridge.Unit.addAbility) ~= "function" then
        return
    end
    local cfg = _unitCfg[unit]
    local cap = maxArmor or (cfg ~= nil and cfg.maxArmorBonus) or 30
    local needed = decomposeArmor(armorTotal or 0, cap)
    local current = _appliedArmor[unit]
    if current == nil then
        current = {}
        _appliedArmor[unit] = current
    end

    for i = #current, 1, -1 do
        local keep = false
        for j = 1, #needed do
            if needed[j] == current[i] then
                keep = true
                break
            end
        end
        if not keep then
            Bridge.Unit.removeAbility(unit, Bridge.Util.s2id(current[i]))
            table.remove(current, i)
        end
    end

    for j = 1, #needed do
        local exists = false
        for i = 1, #current do
            if current[i] == needed[j] then
                exists = true
                break
            end
        end
        local id = Bridge.Util.s2id(needed[j])
        if not exists then
            Bridge.Unit.addAbility(unit, id)
            if type(Bridge.Unit.makeAbilityPermanent) == "function" then
                Bridge.Unit.makeAbilityPermanent(unit, id)
            end
            current[#current + 1] = needed[j]
        elseif type(Bridge.Unit.getAbilityLevel) == "function" and Bridge.Unit.getAbilityLevel(unit, id) <= 0 then
            Bridge.Unit.addAbility(unit, id)
            if type(Bridge.Unit.makeAbilityPermanent) == "function" then
                Bridge.Unit.makeAbilityPermanent(unit, id)
            end
        end
    end
end

---登记单位到属性写入器并捕获初始移速与基础攻击基线
---@param unit unit
---@param opts { primary:string|nil, primaryDmgMult:number|nil, maxMoveSpeed:number|nil, maxArmorBonus:integer|nil, resetBaseline:boolean|nil }|nil
function StatApplier.registerUnit(unit, opts)
    if unit == nil or unit == 0 then
        return
    end
    opts = opts or {}
    local prev = _unitCfg[unit] or {}
    _unitCfg[unit] = {
        primary = opts.primary or prev.primary or "str",
        primaryDmgMult = opts.primaryDmgMult ~= nil and opts.primaryDmgMult or (prev.primaryDmgMult or 2),
        maxMoveSpeed = opts.maxMoveSpeed or prev.maxMoveSpeed or 522,
        maxArmorBonus = opts.maxArmorBonus or prev.maxArmorBonus or 30,
        minAtkInterval = opts.minAtkInterval or prev.minAtkInterval or 0.25,
        maxAtkInterval = opts.maxAtkInterval or prev.maxAtkInterval or 3.00,
    }
    if _baseline[unit] == nil or opts.resetBaseline then
        local spd = type(Bridge.Unit.getMoveSpeed) == "function" and Bridge.Unit.getMoveSpeed(unit) or 280
        local dmg = 0
        if type(Bridge.Unit.getState) == "function" and type(Bridge.Unit.baseDamageState) == "function" then
            dmg = Bridge.Unit.getState(unit, Bridge.Unit.baseDamageState()) or 0
        end
        local maxHp = type(Bridge.Unit.getMaxHp) == "function" and Bridge.Unit.getMaxHp(unit) or 0
        local atkIv = type(Bridge.Unit.getAttackInterval) == "function" and Bridge.Unit.getAttackInterval(unit) or nil
        if atkIv == nil then
            atkIv = opts.baseAtkInterval
        end
        local atkSpd = type(Bridge.Unit.getAttackSpeed) == "function" and Bridge.Unit.getAttackSpeed(unit) or nil
        _baseline[unit] = {
            spd = spd or 280,
            dmg = dmg or 0,
            maxHp = maxHp or 0,
            atkInterval = atkIv,
            atkSpeed = atkSpd,
        }
        _appliedHp[unit] = nil
        _appliedAttrs[unit] = nil
    end
end

---更新单位属性写入配置（如形态切换后更改主属性或移速上限）
---@param unit unit
---@param opts table
function StatApplier.setUnitConfig(unit, opts)
    if unit == nil or unit == 0 or type(opts) ~= "table" then
        return
    end
    if _unitCfg[unit] == nil then
        StatApplier.registerUnit(unit, opts)
        return
    end
    for k, v in Bridge.Util.safePairs(opts) do
        _unitCfg[unit][k] = v
    end
end

---幂等把汇总属性表写入单位（英雄写三维/攻击/生命/护甲/移速；普通单位跳过三维）
---@param unit unit
---@param s table 汇总属性表
function StatApplier.apply(unit, s)
    if unit == nil or unit == 0 or type(s) ~= "table" then
        return
    end
    if _unitCfg[unit] == nil then
        StatApplier.registerUnit(unit)
    end
    local cfg = _unitCfg[unit]
    local isHero = type(Bridge.Unit.isHero) == "function" and Bridge.Unit.isHero(unit)

    -- 1. 三维属性（永久基础值 + 差量跟踪）
    if isHero and Bridge.Hero ~= nil then
        local applied = _appliedAttrs[unit] or { str = 0, agi = 0, int = 0 }
        local targetStr = math.floor(s.str or 0)
        local targetAgi = math.floor(s.agi or 0)
        local targetInt = math.floor(s.int or 0)
        if targetStr ~= applied.str then
            Bridge.Hero.setStr(unit, (Bridge.Hero.getStr(unit, false) or 0) + targetStr - applied.str, true)
        end
        if targetAgi ~= applied.agi then
            Bridge.Hero.setAgi(unit, (Bridge.Hero.getAgi(unit, false) or 0) + targetAgi - applied.agi, true)
        end
        if targetInt ~= applied.int then
            Bridge.Hero.setInt(unit, (Bridge.Hero.getInt(unit, false) or 0) + targetInt - applied.int, true)
        end
        _appliedAttrs[unit] = { str = targetStr, agi = targetAgi, int = targetInt }
    end

    -- 2. 最大生命（增量法）
    local prevHp = _appliedHp[unit] or 0
    local targetHp = s.hp or 0
    if targetHp ~= prevHp and type(Bridge.Unit.setMaxHp) == "function" then
        local curMax = Bridge.Unit.getMaxHp(unit)
        local newMax = math.max(1, curMax - prevHp + targetHp)
        Bridge.Unit.setMaxHp(unit, newMax, false)
        if type(Bridge.Unit.getHp) == "function" and type(Bridge.Unit.setHp) == "function" then
            if Bridge.Unit.getHp(unit) > newMax then
                Bridge.Unit.setHp(unit, newMax)
            end
        end
        _appliedHp[unit] = targetHp
    end

    -- 3. 基础攻击（基线 + dmg 加值 + 主属性×倍率）
    local baseline = _baseline[unit]
    if baseline ~= nil and type(Bridge.Unit.setBaseDamage) == "function" then
        local primaryBonus = 0
        if isHero and Bridge.Hero ~= nil and (cfg.primaryDmgMult or 0) ~= 0 then
            local primary = cfg.primary or "str"
            local primaryVal
            if primary == "int" then
                primaryVal = Bridge.Hero.getInt(unit, false) or 0
            elseif primary == "agi" then
                primaryVal = Bridge.Hero.getAgi(unit, false) or 0
            else
                primaryVal = Bridge.Hero.getStr(unit, false) or 0
            end
            primaryBonus = primaryVal * cfg.primaryDmgMult
        end
        Bridge.Unit.setBaseDamage(unit, baseline.dmg + (s.dmg or 0) + primaryBonus)
    end

    -- 4. 护甲技能组合
    StatApplier.applyArmor(unit, s.armor or 0, cfg.maxArmorBonus)

    -- 5. 移速（基线 + 移速加值，封顶 maxMoveSpeed）
    if baseline ~= nil and type(Bridge.Unit.setMoveSpeed) == "function" then
        local maxSpd = cfg.maxMoveSpeed or 522
        Bridge.Unit.setMoveSpeed(unit, math.min(maxSpd, baseline.spd + (s.spd or 0)))
    end

    -- 6. 实时攻击间隔（ConvertUnitState(0x25)，支持 atkIntervalReduce 缩减并钳制在 [minAtkInterval, maxAtkInterval]）
    if baseline ~= nil and baseline.atkInterval ~= nil and type(Bridge.Unit.setAttackInterval) == "function" then
        local targetIv = math.max(cfg.minAtkInterval or 0.25,
            math.min(cfg.maxAtkInterval or 3.00, baseline.atkInterval - (s.atkIntervalReduce or 0)))
        Bridge.Unit.setAttackInterval(unit, targetIv)
    end

    -- 7. 实时攻击速度（ConvertUnitState(0x51)，仅当读到引擎基线且存在增量时写入，防空值覆盖成慢动作）
    if baseline ~= nil and baseline.atkSpeed ~= nil and type(Bridge.Unit.setAttackSpeed) == "function" then
        local aspdVal = s.aspd or 0
        if aspdVal ~= 0 then
            local targetAs = baseline.atkSpeed + aspdVal / 100.0
            if baseline.atkSpeed >= 0.5 then
                targetAs = math.max(0.25, targetAs)
            else
                targetAs = math.max(-0.60, targetAs)
            end
            Bridge.Unit.setAttackSpeed(unit, targetAs)
        end
    end
end

---英雄复活后重放属性（仅当引擎重置最大生命时才回补增量，避免 War3 1.27a 复活后反复叠加生命上限）
---@param unit unit
---@param totalStats table
function StatApplier.onRevived(unit, totalStats)
    if unit == nil or unit == 0 then
        return
    end
    local prevHp = _appliedHp[unit] or 0
    local baseline = _baseline[unit]
    if prevHp > 0 and baseline ~= nil and type(Bridge.Unit.getMaxHp) == "function" then
        local curMax = Bridge.Unit.getMaxHp(unit) or 0
        if curMax < (baseline.maxHp or 0) + prevHp - 1 then
            _appliedHp[unit] = nil
        end
    else
        _appliedHp[unit] = nil
    end
    StatApplier.apply(unit, totalStats)
end

---清理单位缓存（销毁/清场用）
---@param unit unit|nil
function StatApplier.unregisterUnit(unit)
    if unit == nil or unit == 0 then
        return
    end
    _unitCfg[unit] = nil
    _baseline[unit] = nil
    _appliedHp[unit] = nil
    _appliedAttrs[unit] = nil
    _appliedArmor[unit] = nil
end

---重置全部缓存（测试用）
function StatApplier.reset()
    _unitCfg = {}
    _baseline = {}
    _appliedHp = {}
    _appliedAttrs = {}
    _appliedArmor = {}
end

return StatApplier