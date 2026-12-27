---[L3] 《碎渊高塔》属性商店：底部 6 格行囊可购买三维属性装备与杀敌成长装备
---固定三维装备（力量/敏捷/智力）可逐级强化；成长装备购入后每次团队击杀永久累加对应属性。
local AttrManager = require "core.attr_manager"
local EventBus = require "core.event_bus"
local Balance = require "config.spire_balance_cfg"

local SpireArmory = {}

SpireArmory.ITEM_ORDER = Balance.armoryOrder or {
    "giant_belt", "wind_feather", "sage_diadem", "soul_edge", "shadow_quiver", "arcane_orb",
}
SpireArmory.KILL_CAP = Balance.armoryKillCap or 60

local SOURCE_KEY = "spire_armory"
local _byPid = {} -- pid -> { levels = { [itemId] = 0..max }, kills = { [itemId] = 0..cap } }

local function ensure(pid)
    if not _byPid[pid] then
        local levels, kills = {}, {}
        for i = 1, #SpireArmory.ITEM_ORDER do
            local id = SpireArmory.ITEM_ORDER[i]
            levels[id] = 0
            kills[id] = 0
        end
        _byPid[pid] = { levels = levels, kills = kills }
    end
    return _byPid[pid]
end

local function maxLevelOf(def)
    if def.kind == "kill" then
        return 1
    end
    return def.maxLevel or 5
end

function SpireArmory.initPlayer(pid)
    _byPid[pid] = nil
    ensure(pid)
    AttrManager.removeSource(pid, SOURCE_KEY)
    return _byPid[pid]
end

function SpireArmory.clearPlayer(pid)
    _byPid[pid] = nil
    AttrManager.removeSource(pid, SOURCE_KEY)
end

function SpireArmory.getLevel(pid, itemId)
    local st = _byPid[pid]
    return st and st.levels[itemId] or 0
end

function SpireArmory.getKills(pid, itemId)
    local st = _byPid[pid]
    return st and st.kills[itemId] or 0
end

local function collectTotal(st)
    local total = {}
    for i = 1, #SpireArmory.ITEM_ORDER do
        local id = SpireArmory.ITEM_ORDER[i]
        local lv = st.levels[id] or 0
        if lv > 0 then
            local stats = Balance.getArmoryItemStats(id, lv, st.kills[id] or 0)
            for k, v in pairs(stats) do
                total[k] = (total[k] or 0) + v
            end
        end
    end
    return total
end

---重算并写入 AttrManager("spire_armory")
function SpireArmory.recalc(pid)
    local st = ensure(pid)
    local total = collectTotal(st)
    AttrManager.setSource(pid, SOURCE_KEY, total)
    EventBus.emit("ON_SPIRE_ARMORY_CHANGED", { pid = pid, total = total })
    return total
end

---购买或升级属性商店装备；杀敌成长装备仅可购入一次
---@param pid integer
---@param itemId string
---@param currentGold number
---@return boolean, table|string, number|nil
function SpireArmory.buyOrUpgrade(pid, itemId, currentGold)
    local def = Balance.armoryItems[itemId]
    if not def then
        return false, "invalid_item"
    end
    local st = ensure(pid)
    local curLv = st.levels[itemId] or 0
    local maxLv = maxLevelOf(def)
    if curLv >= maxLv then
        return false, "max_level"
    end
    local cost = Balance.getArmoryItemCost(itemId, curLv)
    if not cost then
        return false, "max_level"
    end
    if (tonumber(currentGold) or 0) < cost then
        return false, "insufficient_gold", cost
    end
    local nextLv = curLv + 1
    st.levels[itemId] = nextLv
    if def.kind == "kill" then
        st.kills[itemId] = 0
    end
    SpireArmory.recalc(pid)
    return true, {
        action = curLv == 0 and "bought" or "upgraded",
        itemId = itemId,
        name = def.name,
        kind = def.kind,
        level = nextLv,
        cost = cost,
        isMax = nextLv >= maxLv,
    }
end

---击杀回调：已拥有的杀敌成长装备按团队击杀累加，返回是否发生变化
---@param pid integer
---@return boolean
function SpireArmory.onKill(pid)
    local st = _byPid[pid]
    if not st then
        return false
    end
    local changed = false
    for i = 1, #SpireArmory.ITEM_ORDER do
        local id = SpireArmory.ITEM_ORDER[i]
        local def = Balance.armoryItems[id]
        if def and def.kind == "kill" and (st.levels[id] or 0) > 0 then
            local cap = def.cap or SpireArmory.KILL_CAP
            local cur = st.kills[id] or 0
            if cur < cap then
                st.kills[id] = cur + 1
                changed = true
            end
        end
    end
    if changed then
        SpireArmory.recalc(pid)
    end
    return changed
end

function SpireArmory.getTotalBonus(pid)
    local st = _byPid[pid]
    if not st then
        return {}
    end
    return collectTotal(st)
end

function SpireArmory.getSlotView(pid, itemId)
    local def = Balance.armoryItems[itemId]
    if not def then
        return nil
    end
    local st = ensure(pid)
    local lv = st.levels[itemId] or 0
    local kills = st.kills[itemId] or 0
    local maxLv = maxLevelOf(def)
    local isMax = lv >= maxLv
    local nextCost = Balance.getArmoryItemCost(itemId, lv)
    local stats = Balance.getArmoryItemStats(itemId, lv, kills)
    local nextStats = isMax and stats or Balance.getArmoryItemStats(itemId, lv + 1, kills)
    return {
        id = itemId,
        name = def.name,
        shortName = def.shortName or def.name,
        icon = def.icon,
        desc = def.desc or "",
        kind = def.kind or "level",
        stat = def.stat,
        level = lv,
        maxLevel = maxLv,
        owned = lv > 0,
        isMax = isMax,
        kills = kills,
        cap = def.cap or SpireArmory.KILL_CAP,
        cost = def.cost,
        nextCost = nextCost,
        stats = stats,
        nextStats = nextStats,
    }
end

function SpireArmory.getAllViews(pid)
    local out = {}
    for i = 1, #SpireArmory.ITEM_ORDER do
        out[i] = SpireArmory.getSlotView(pid, SpireArmory.ITEM_ORDER[i])
    end
    return out
end

return SpireArmory
