-- 属性商店：三维装备升级、杀敌 +1 属性成长、金币校验与 UI 快照
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path
local world = dofile("tests/spire_world_fixture.lua")
local Balance = require "config.spire_balance_cfg"

local w = world({ 0 }, {})
w.load("modules.main").start()
local Mode = w.load("modes.astral_spire")
local Entity = w.load("core.entity")
local Attr = w.load("core.attr_manager")
local Armory = w.load("modules.spire_armory")
local UI = w.load("ui.spire_ui")

assert(Balance.armoryItems and #Balance.armoryOrder == 6, "six armory items configured")
assert(Mode.beginClimb())
local hero = Entity.getHero(0)
local st = Mode.getState()

-- 初始无金币购买拦截
st.stardust[0] = 20
local ok, why, need = Mode.buyArmoryItem(0, "giant_belt")
assert(not ok and why == "insufficient_gold" and need == 90, "insufficient gold rejected")
assert(st.stardust[0] == 20 and Armory.getLevel(0, "giant_belt") == 0, "reject leaves gold and level untouched")

-- 正例：购入力量腰带 +10 力量并同步到英雄三维
st.stardust[0] = 10000
local baseStr = Attr.getTotal(0).str or 0
local heroStrBefore = hero.str or 0
assert(Mode.buyArmoryItem(0, "giant_belt"))
assert(st.stardust[0] == 10000 - 90, "strength belt deducts 90 gold")
assert(Armory.getLevel(0, "giant_belt") == 1, "strength belt Lv.1")
assert((Attr.getTotal(0).str or 0) == baseStr + 10, "strength belt grants +10 str")
assert((hero.str or 0) == heroStrBefore + 10, "hero strength synced after armory purchase")

-- 连续升级至 Lv.5 满级，再点返回 max_level 且不扣钱
local goldBefore = st.stardust[0]
local expectCost = 0
for lv = 2, 5 do
    local c = Balance.getArmoryItemCost("giant_belt", lv - 1)
    expectCost = expectCost + c
    local okUp, resUp = Mode.buyArmoryItem(0, "giant_belt")
    assert(okUp and resUp.level == lv, "belt upgrades to Lv." .. lv)
end
assert(st.stardust[0] == goldBefore - expectCost, "upgrade costs match balance table")
assert((Attr.getTotal(0).str or 0) == baseStr + 50, "max belt grants +50 str")
goldBefore = st.stardust[0]
local okMax, errMax = Mode.buyArmoryItem(0, "giant_belt")
assert(not okMax and errMax == "max_level" and st.stardust[0] == goldBefore, "max level rejects without charging")

-- 杀敌成长装备：购入后每击杀 +1 对应属性，上限 60
local beforeKillTotal = Attr.getTotal(0).str or 0
assert(Mode.buyArmoryItem(0, "soul_edge"), "buy soul edge")
assert(Armory.getKills(0, "soul_edge") == 0 and (Attr.getTotal(0).str or 0) == beforeKillTotal,
    "kill item grants no stats before any kill")
local mob = st.roomEnemies[1]
w.killUnit(mob, hero)
assert(Armory.getKills(0, "soul_edge") == 1, "one enemy kill adds one stack")
assert((Attr.getTotal(0).str or 0) == beforeKillTotal + 1, "one stack grants +1 str")
assert((hero.str or 0) == heroStrBefore + 51, "kill growth synced to hero strength")

-- 已拥有的成长装备不可重复购买
goldBefore = st.stardust[0]
local okAgain, errAgain = Mode.buyArmoryItem(0, "soul_edge")
assert(not okAgain and errAgain == "max_level" and st.stardust[0] == goldBefore, "owned kill item rejects rebuy")

-- 再购入敏捷/智力成长装备，一次击杀同时累加三件
assert(Mode.buyArmoryItem(0, "shadow_quiver"))
assert(Mode.buyArmoryItem(0, "arcane_orb"))
local agiBefore = Attr.getTotal(0).agi or 0
local intBefore = Attr.getTotal(0).int or 0
local mob2 = Mode.spawnHordeWave(1)[1]
assert(mob2 ~= nil, "spawn a target for kill credit")
w.killUnit(mob2, hero)
assert(Armory.getKills(0, "shadow_quiver") == 1 and (Attr.getTotal(0).agi or 0) == agiBefore + 1,
    "agility kill item gains one agi per kill")
assert(Armory.getKills(0, "arcane_orb") == 1 and (Attr.getTotal(0).int or 0) == intBefore + 1,
    "intellect kill item gains one int per kill")
assert(Armory.getKills(0, "soul_edge") == 2, "strength kill item keeps stacking")

-- 上限 60 层：继续击杀不再增加属性
for _ = 1, 80 do Armory.onKill(0) end
assert(Armory.getKills(0, "soul_edge") == 60, "kill growth capped at 60")
assert((Attr.getTotal(0).str or 0) == beforeKillTotal + 60, "str kill growth stops at +60")
assert(Armory.onKill(0) == false, "capped kill returns false")

-- UiSync 上行购买入口与只读快照
local goldForUi = st.stardust[0]
w.sync.spire_armory_buy(0, "wind_feather")
assert(Armory.getLevel(0, "wind_feather") == 1, "UiSync spire_armory_buy purchases item")
assert(st.stardust[0] == goldForUi - 90, "UiSync purchase deducts gold")
local snap = UI.getSnapshot(0)
assert(type(snap.armoryViews) == "table" and #snap.armoryViews == 6, "snapshot exposes six armory views")
assert(snap.armoryTotal.str >= 60 and snap.armoryTotal.agi >= 1 and snap.armoryTotal.int >= 1,
    "snapshot exposes armory stat totals")

assert(#w.errors == 0, w.errors[1])

-- 反例：无效商品与未开局拦截
ok, why = Mode.buyArmoryItem(0, "not_an_item")
assert(not ok and why == "invalid_item", "unknown armory item rejected")

print("PASS spire_armory_spec: attribute shop + kill-growth equipment passed!")
