---[L3] 《碎渊高塔》极简 6 格金币直升装备系统
---定位：无繁琐词条与合成树；未购为 Lv.0，点击花费金币买为 Lv.1，再点击同一格子升级至 Lv.10 MAX。
local AttrManager = require "core.attr_manager"
local EventBus = require "core.event_bus"
local Balance = require "config.spire_balance_cfg"

local SpireEquip = {}

SpireEquip.SLOTS = Balance.simpleEquipOrder or { "weapon", "aspd_glove", "armor", "vamp_mask", "arcane_staff", "boots" }
SpireEquip.MAX_LEVEL = Balance.simpleEquipMaxLevel or 10

local _byPid = {} -- pid -> { levels = { slot = 0..10 }, primary = "str"|"agi"|"int" }

local function ensure(pid)
    if not _byPid[pid] then
        local lv = {}
        for i = 1, #SpireEquip.SLOTS do
            lv[SpireEquip.SLOTS[i]] = 0
        end
        _byPid[pid] = {
            levels = lv,
            primary = "str",
        }
    end
    return _byPid[pid]
end

local function rarityForLevel(lv)
    if lv <= 0 then
        return 1
    elseif lv <= 2 then
        return 1
    elseif lv <= 4 then
        return 2
    elseif lv <= 6 then
        return 3
    elseif lv <= 8 then
        return 4
    elseif lv == 9 then
        return 5
    end
    return 6
end

local function colorForLevel(lv)
    if lv <= 2 then
        return "e2e8f0"
    elseif lv <= 4 then
        return "4ade80"
    elseif lv <= 6 then
        return "38bdf8"
    elseif lv <= 8 then
        return "c084fc"
    elseif lv == 9 then
        return "f59e0b"
    end
    return "ef4444"
end

function SpireEquip.initPlayer(pid, primaryAttr)
    local st = ensure(pid)
    for i = 1, #SpireEquip.SLOTS do
        st.levels[SpireEquip.SLOTS[i]] = 0
    end
    st.primary = primaryAttr or "str"
    AttrManager.removeSource(pid, "spire_equip")
    return st
end

function SpireEquip.setPrimaryAttr(pid, primaryAttr)
    if pid == nil or not primaryAttr then
        return
    end
    local st = ensure(pid)
    if st.primary ~= primaryAttr then
        st.primary = primaryAttr
        SpireEquip.recalc(pid)
    end
end

function SpireEquip.clearPlayer(pid)
    _byPid[pid] = nil
    AttrManager.removeSource(pid, "spire_equip")
end

function SpireEquip.getLevel(pid, slot)
    local st = ensure(pid)
    return st.levels[slot] or 0
end

function SpireEquip.isComplete(pid)
    local levels = ensure(pid).levels
    for _, slot in ipairs(SpireEquip.SLOTS) do
        if levels[slot] < SpireEquip.MAX_LEVEL then return false end
    end
    return true
end

---重算并写入 AttrManager("spire_equip")
function SpireEquip.recalc(pid)
    local st = ensure(pid)
    local total = {}
    for i = 1, #SpireEquip.SLOTS do
        local slot = SpireEquip.SLOTS[i]
        local lv = st.levels[slot] or 0
        if lv > 0 then
            local stats = Balance.getSimpleEquipStats(slot, lv, st.primary)
            for k, v in pairs(stats) do
                total[k] = (total[k] or 0) + v
            end
        end
    end
    AttrManager.setSource(pid, "spire_equip", total)
    EventBus.emit("ON_SPIRE_EQUIP_CHANGED", { pid = pid, levels = st.levels, total = total })
    return total
end

---购买或升级指定装备格（Lv.0 -> 1 购买，Lv.1..9 -> +1 升级，Lv.10 拦截）
---@param pid integer
---@param slot string
---@param currentGold number
---@return boolean, table|string, number|nil
function SpireEquip.buyOrUpgrade(pid, slot, currentGold)
    local def = Balance.simpleEquips[slot]
    if not def then
        return false, "invalid_slot"
    end
    local st = ensure(pid)
    local curLv = st.levels[slot] or 0
    if curLv >= SpireEquip.MAX_LEVEL then
        return false, "max_level"
    end
    local cost = Balance.getSimpleEquipCost(slot, curLv)
    if not cost then
        return false, "max_level"
    end
    if (tonumber(currentGold) or 0) < cost then
        return false, "insufficient_gold", cost
    end
    local nextLv = curLv + 1
    st.levels[slot] = nextLv
    SpireEquip.recalc(pid)
    return true, {
        action = curLv == 0 and "bought" or "upgraded",
        slot = slot,
        name = def.name,
        level = nextLv,
        cost = cost,
        isMax = nextLv >= SpireEquip.MAX_LEVEL,
    }
end

---测试或辅助场景直接设置装备等级
function SpireEquip.setLevel(pid, slot, level)
    if not Balance.simpleEquips[slot] then
        return false
    end
    local st = ensure(pid)
    st.levels[slot] = math.max(0, math.min(SpireEquip.MAX_LEVEL, math.floor(tonumber(level) or 0)))
    SpireEquip.recalc(pid)
    return true
end

function SpireEquip.getSlotView(pid, slot)
    local def = Balance.simpleEquips[slot]
    if not def then
        return nil
    end
    local st = ensure(pid)
    local lv = st.levels[slot] or 0
    local isMax = lv >= SpireEquip.MAX_LEVEL
    local nextCost = Balance.getSimpleEquipCost(slot, lv)
    local curStats = Balance.getSimpleEquipStats(slot, lv, st.primary)
    local nextStats = isMax and curStats or Balance.getSimpleEquipStats(slot, lv + 1, st.primary)
    return {
        slot = slot,
        name = def.name,
        shortName = def.shortName,
        icon = def.icon,
        desc = def.desc,
        maxDesc = def.maxDesc,
        level = lv,
        maxLevel = SpireEquip.MAX_LEVEL,
        owned = lv > 0,
        isMax = isMax,
        nextCost = nextCost,
        rarity = rarityForLevel(lv),
        color = colorForLevel(lv),
        stats = curStats,
        nextStats = nextStats,
    }
end

function SpireEquip.getAllViews(pid)
    local out = {}
    for i = 1, #SpireEquip.SLOTS do
        out[i] = SpireEquip.getSlotView(pid, SpireEquip.SLOTS[i])
    end
    return out
end

function SpireEquip.getSlots(pid)
    local st = ensure(pid)
    local out = {}
    for i = 1, #SpireEquip.SLOTS do
        local slot = SpireEquip.SLOTS[i]
        local lv = st.levels[slot] or 0
        if lv > 0 then
            out[slot] = SpireEquip.getSlotView(pid, slot)
        end
    end
    return out
end

function SpireEquip.getTotalBonus(pid)
    local st = ensure(pid)
    local total = {}
    for i = 1, #SpireEquip.SLOTS do
        local slot = SpireEquip.SLOTS[i]
        local lv = st.levels[slot] or 0
        if lv > 0 then
            local stats = Balance.getSimpleEquipStats(slot, lv, st.primary)
            for k, v in pairs(stats) do
                total[k] = (total[k] or 0) + v
            end
        end
    end
    return total
end

return SpireEquip
