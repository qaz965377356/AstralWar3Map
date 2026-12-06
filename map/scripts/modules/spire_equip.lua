---[L3] 《碎渊高塔》轻量 4 格基础装备系统 + 一键熔炼星尘（AS6）
---定位：占总战力 ~20%~32%，只提供稳健基础数值面板，不设繁琐合成树与喧宾夺主全屏暗金。
local AttrManager = require "core.attr_manager"
local EventBus = require "core.event_bus"
local Balance = require "config.spire_balance_cfg"
local Content = require "config.spire_content_cfg"

local SpireEquip = {}

SpireEquip.SLOTS = { "weapon", "armor", "trinket", "boots" }

local _byPid = {} -- pid -> { slots = { weapon=item, ... }, stash = {} }
local _itemSeq = 0

local function ensure(pid)
    if not _byPid[pid] then
        _byPid[pid] = {
            slots = {},
            stash = {},
            primary = "str",
        }
    end
    return _byPid[pid]
end

function SpireEquip.initPlayer(pid, primaryAttr)
    local st = ensure(pid)
    st.slots = {}
    st.stash = {}
    st.primary = primaryAttr or "str"
    AttrManager.removeSource(pid, "spire_equip")
    return st
end

function SpireEquip.clearPlayer(pid)
    _byPid[pid] = nil
    AttrManager.removeSource(pid, "spire_equip")
end

---按楼层确定装备品阶（1..5）
function SpireEquip.tierForFloor(floor, bonusTier)
    local f = math.max(1, math.floor(tonumber(floor) or 1))
    local tier = 1
    if f >= 12 then
        tier = 5
    elseif f >= 8 then
        tier = 4
    elseif f >= 5 then
        tier = 3
    elseif f >= 2 then
        tier = 2
    end
    return math.min(5, math.max(1, tier + (bonusTier or 0)))
end

---生成一件基础装备（确定性数值，无超模词条）
function SpireEquip.generateItem(slot, tier, primaryAttr)
    local t = math.min(5, math.max(1, math.floor(tier or 1)))
    local tpl = assert(Content.equipTemplates[slot], "invalid equip slot: " .. tostring(slot))
    local statsDef = assert(Balance.equipSlotStats[slot][t], "missing slot stats")
    local tierInfo = Balance.equipTiers[t]

    _itemSeq = _itemSeq + 1
    local stats = {}
    for k, v in pairs(statsDef) do
        if k == "primary" then
            local pk = primaryAttr or "str"
            stats[pk] = (stats[pk] or 0) + v
        else
            stats[k] = v
        end
    end

    return {
        uid = _itemSeq,
        slot = slot,
        slotName = tpl.slotName,
        tier = t,
        tierName = tierInfo.name,
        color = tierInfo.color,
        name = tpl.names[t] or tpl.names[1],
        icon = tpl.icons[t] or tpl.icons[1],
        model = tpl.model,
        stats = stats,
        salvageValue = tierInfo.salvage,
    }
end

---重算并写入 AttrManager("spire_equip")
function SpireEquip.recalc(pid)
    local st = ensure(pid)
    local total = {}
    for i = 1, #SpireEquip.SLOTS do
        local slot = SpireEquip.SLOTS[i]
        local item = st.slots[slot]
        if item and item.stats then
            for k, v in pairs(item.stats) do
                total[k] = (total[k] or 0) + v
            end
        end
    end
    AttrManager.setSource(pid, "spire_equip", total)
    EventBus.emit("ON_SPIRE_EQUIP_CHANGED", { pid = pid, slots = st.slots, total = total })
    return total
end

---穿戴装备（返回被替换下来的旧装备，若无则返回 nil）
function SpireEquip.equip(pid, item)
    if not item or not item.slot then
        return nil
    end
    local st = ensure(pid)
    local prev = st.slots[item.slot]
    st.slots[item.slot] = item
    SpireEquip.recalc(pid)
    return prev
end

---智能拾取：若新装阶数高于当前槽位则自动穿戴并熔炼旧装，否则直接熔炼新装返星尘
function SpireEquip.smartAcquire(pid, item)
    local st = ensure(pid)
    local cur = st.slots[item.slot]
    if cur == nil then
        SpireEquip.equip(pid, item)
        return { action = "equipped", equipped = item, salvagedGold = 0 }
    end
    if item.tier > cur.tier then
        local old = SpireEquip.equip(pid, item)
        return { action = "upgraded", equipped = item, salvaged = old, salvagedGold = old.salvageValue or 0 }
    end
    return { action = "salvaged", salvaged = item, salvagedGold = item.salvageValue or 0 }
end

---一键熔炼指定物品
function SpireEquip.salvageItem(item)
    if not item then
        return 0
    end
    return math.max(0, math.floor(item.salvageValue or 0))
end

function SpireEquip.getSlots(pid)
    return ensure(pid).slots
end

function SpireEquip.getTotalBonus(pid)
    local st = ensure(pid)
    local total = {}
    for i = 1, #SpireEquip.SLOTS do
        local item = st.slots[SpireEquip.SLOTS[i]]
        if item and item.stats then
            for k, v in pairs(item.stats) do
                total[k] = (total[k] or 0) + v
            end
        end
    end
    return total
end

return SpireEquip
