---[L1] 元素附着与反应系统（类原神式反应，五系完整矩阵）
---元素：火(fire) / 冰(frost) / 水(water) / 雷(thunder) / 光(light)
---技能/附魔武器为伤害附加元素；元素伤害命中敌人挂载常驻头顶/周身元素特效（6 秒，重复命中刷新），
---异属性伤害触发两两反应（融化/蒸发/超载/感电/冻结/超导/燎原/极光/圣泉/天罚），
---无属性伤害命中任意附着元素 → 灵息 +15%。
---同一单位 6 秒内只能承受一次反应（反应内部冷却）；反应消耗已附着元素，新元素随后附着。
---附着/冻结/反应冷却全部承载于 core.buff_manager（中心 tick 计时，死亡/消耗自动销毁特效，零泄露）。

local Bridge = require "bridge.engine_bridge"
local EventBus = require "core.event_bus"
local BuffManager = require "core.buff_manager"
local Match = require "core.match_state"

---@class GameElements
local Elements = {}

local BUFF_DURATION = 6.0
local REACTION_ICD = 6.0
local NEUTRAL_MULT = 1.15

local KEY_ATTACH = "element_attach"
local KEY_ICD    = "element_react_icd"
local KEY_FROZEN = "element_frozen"

---元素定义（显示名 / 颜色 / 定制 3D 头顶徽记与轻量化周身缠绕/武器附魔模型）
local ELEMENTS = {
    fire = {
        name = "火", color = "ff6a3d", tag = "[火]",
        overheadFx = [[elements\models\ElementMarkFire.mdx]],
        bodyFx     = [[elements\models\ElementEnchantFire.mdx]],
        enchantFx  = [[elements\models\ElementEnchantFire.mdx]],
    },
    frost = {
        name = "冰", color = "7ad8ff", tag = "[冰]",
        overheadFx = [[elements\models\ElementMarkFrost.mdx]],
        bodyFx     = [[elements\models\ElementEnchantFrost.mdx]],
        markScale = 0.65, bodyScale = 0.50,
        enchantFx  = [[elements\models\ElementEnchantFrost.mdx]],
    },
    water = {
        name = "水", color = "4fa8ff", tag = "[水]",
        overheadFx = [[elements\models\ElementMarkWater.mdx]],
        bodyFx     = [[elements\models\ElementEnchantWater.mdx]],
        enchantFx  = [[elements\models\ElementEnchantWater.mdx]],
    },
    thunder = {
        name = "雷", color = "ffe45c", tag = "[雷]",
        overheadFx = [[elements\models\ElementMarkThunder.mdx]],
        bodyFx     = [[elements\models\ElementEnchantThunder.mdx]],
        enchantFx  = [[elements\models\ElementEnchantThunder.mdx]],
    },
    light = {
        name = "光", color = "fff3b0", tag = "[光]",
        overheadFx = [[elements\models\ElementMarkLight.mdx]],
        bodyFx     = [[elements\models\ElementEnchantLight.mdx]],
        -- 群体光附着时留出脚下十字和首领预警的轮廓。
        markScale = 0.67, bodyScale = 0.48,
        enchantFx  = [[elements\models\ElementEnchantLight.mdx]],
    },
}

---两两反应表（主反应特效 + 次级冲击特效）
local REACTIONS = {
    ["fire+frost"] = {
        name = "融化", mult = 2.0, color = "ff88cc",
        fx  = [[Abilities\Spells\Undead\FrostNova\FrostNovaTarget.mdx]],
        fx2 = [[Abilities\Spells\Other\Incinerate\FireLordDeathExplode.mdx]],
    },
    ["fire+water"] = {
        name = "蒸发", mult = 1.8, color = "ffd9a0",
        fx  = [[Abilities\Spells\Other\Incinerate\FireLordDeathExplode.mdx]],
        fx2 = [[Abilities\Spells\Human\Thunderclap\ThunderClapCaster.mdx]],
    },
    ["fire+thunder"] = {
        name = "超载", mult = 1.7, color = "ffab4a",
        fx  = [[Abilities\Spells\Human\FlameStrike\FlameStrike1.mdx]],
        fx2 = [[Abilities\Spells\Other\Monsoon\MonsoonBoltTarget.mdx]],
    },
    ["frost+water"] = {
        name = "冻结", mult = 1.5, color = "a8dcff", freeze = 0.7,
        fx  = [[Abilities\Spells\Undead\FrostNova\FrostNovaTarget.mdx]],
        fx2 = [[Abilities\Spells\Human\Blizzard\BlizzardTarget.mdx]],
    },
    ["frost+thunder"] = {
        name = "超导", mult = 1.6, color = "9adfff",
        fx  = [[Abilities\Spells\Other\FrostDamage\FrostDamage.mdx]],
        fx2 = [[Abilities\Spells\Other\Monsoon\MonsoonBoltTarget.mdx]],
    },
    ["light+frost"] = {
        name = "极光", mult = 1.5, color = "c9f2ff",
        fx  = [[Abilities\Spells\Undead\FrostNova\FrostNovaTarget.mdx]],
        fx2 = [[Abilities\Spells\Human\HolyBolt\HolyBoltSpecialArt.mdx]],
    },
    ["light+fire"] = {
        name = "燎原", mult = 1.6, color = "ffe08a",
        fx  = [[Abilities\Spells\Human\FlameStrike\FlameStrikeTarget.mdx]],
        fx2 = [[Abilities\Spells\Human\Resurrect\ResurrectCaster.mdx]],
    },
    ["light+thunder"] = {
        name = "天罚", mult = 1.8, color = "fff6c9",
        fx  = [[Abilities\Spells\NightElf\Starfall\StarfallTarget.mdx]],
        fx2 = [[Abilities\Spells\Other\Monsoon\MonsoonBoltTarget.mdx]],
    },
    ["light+water"] = {
        name = "圣泉", mult = 1.5, color = "dff4ff",
        fx  = [[Abilities\Spells\Human\HolyBolt\HolyBoltSpecialArt.mdx]],
        fx2 = [[Abilities\Spells\Human\Resurrect\ResurrectCaster.mdx]],
    },
    ["thunder+water"] = {
        name = "感电", mult = 1.7, color = "cfe6ff",
        fx  = [[Abilities\Spells\Other\Monsoon\MonsoonBoltTarget.mdx]],
        fx2 = [[Abilities\Spells\Orc\WarStomp\WarStompCaster.mdx]],
    },
}

local REACTION_NEUTRAL_FX = [[Abilities\Spells\Human\HolyBolt\HolyBoltSpecialArt.mdx]]
local REACTION_BURST_FX = [[elements\models\ElementReactBurst.mdx]]

Elements.ELEMENTS = ELEMENTS
Elements.REACTIONS = REACTIONS

---查询指定元素对应的武器/周身附魔特效路径
---@param element string|nil
---@return string|nil
function Elements.getEnchantFx(element)
    local def = element ~= nil and ELEMENTS[element] or nil
    return def ~= nil and def.enchantFx or nil
end

local function hexToRgb(hex)
    return tonumber(string.sub(hex, 1, 2), 16) or 255,
        tonumber(string.sub(hex, 3, 4), 16) or 200,
        tonumber(string.sub(hex, 5, 6), 16) or 80
end

local function destroyAttachHandles(handles)
    if handles == nil then
        return
    end
    for i = 1, #handles do
        Bridge.Effect.destroy(handles[i])
        handles[i] = nil
    end
end

local function safeAttach(path, target, pt)
    if Bridge.Effect ~= nil and type(Bridge.Effect.attach) == "function" then
        return Bridge.Effect.attach(path, target, pt)
    end
    return nil
end

local function safeTimed(path, x, y, dur, scale, opts)
    if Bridge.Effect ~= nil and type(Bridge.Effect.timed) == "function" then
        Bridge.Effect.timed(path, x, y, dur, scale, opts)
    end
end

local function safeFloatText(text, x, y, opts)
    if Bridge.Effect ~= nil and type(Bridge.Effect.floatText) == "function" then
        Bridge.Effect.floatText(text, x, y, opts)
    end
end

local function mountAttachVisual(target, def)
    local list = {}
    local function mount(path, point, scale)
        if path == nil then return end
        local fx = safeAttach(path, target, point)
        if not fx then return end
        list[#list + 1] = fx
        if scale and Bridge.Effect.setScale then Bridge.Effect.setScale(fx, scale) end
    end
    mount(def.overheadFx, "overhead", def.markScale)
    mount(def.bodyFx, "chest", def.bodyScale)
    return list
end

local function showAttachTag(target, def)
    local x, y = Bridge.Unit.getXY(target)
    local r, g, b = hexToRgb(def.color)
    safeFloatText(def.tag, x, y, {
        r = r, g = g, b = b, size = 0.022, z = 55, lifespan = 1.4, fadepoint = 0.7, vy = 0.025,
    })
end

---查询两元素的反应定义（无反应返回 nil）
---@param a string 元素A
---@param b string 元素B
---@return table|nil
function Elements.getReaction(a, b)
    if a == nil or b == nil or a == b or a == "none" or b == "none" then
        return nil
    end
    local lo, hi = a, b
    if lo > hi then
        lo, hi = hi, lo
    end
    return REACTIONS[lo .. "+" .. hi]
end

local function canReact(target)
    local blocked = type(Match.isCombatBlocked) == "function" and Match.isCombatBlocked() or Match.isOver()
    local isStruct = type(Bridge.Unit.isStructure) == "function" and Bridge.Unit.isStructure(target)
    return not blocked
        and Bridge.Unit.isAlive(target)
        and not isStruct
end

local function getAttached(target)
    local handle = BuffManager.get(target, KEY_ATTACH)
    if handle ~= nil then
        return handle.data.element
    end
    return nil
end

local function consumeBuff(target)
    BuffManager.remove(target, KEY_ATTACH)
    BuffManager.apply(target, { key = KEY_ICD, duration = REACTION_ICD })
end

---短暂冻结（水+冰反应：暂停目标 + 冰蓝顶点染色 + 常驻冰甲特效；到期自动解冻还原）
local function applyFreeze(target, seconds)
    if BuffManager.get(target, KEY_FROZEN) ~= nil then
        return
    end
    BuffManager.apply(target, {
        key = KEY_FROZEN,
        duration = seconds,
        pausesUnit = true,
        data = {},
        onAttach = function(handle)
            if type(Bridge.Unit.setVertexColor) == "function" then
                Bridge.Unit.setVertexColor(handle.target, 110, 190, 255, 255)
            end
            handle.data.iceFx = safeAttach([[Abilities\Spells\Undead\FrostArmor\FrostArmorTarget.mdl]],
                handle.target, "origin")
        end,
        onDetach = function(handle)
            if handle.data.iceFx ~= nil then
                if Bridge.Effect ~= nil and type(Bridge.Effect.destroy) == "function" then
                    Bridge.Effect.destroy(handle.data.iceFx)
                end
                handle.data.iceFx = nil
            end
            if type(Bridge.Unit.typeId) == "function" and Bridge.Unit.typeId(handle.target) ~= 0
                and type(Bridge.Unit.setVertexColor) == "function" then
                Bridge.Unit.setVertexColor(handle.target, 255, 255, 255, 255)
            end
        end,
    })
end

---伤害入口：结算元素反应，返回该次伤害倍率（1 = 无反应）
function Elements.beforeDamage(target, element, source)
    if not canReact(target) then
        return 1
    end
    local el = element or "none"
    local attached = getAttached(target)
    if attached == nil then
        return 1
    end

    if BuffManager.get(target, KEY_ICD) ~= nil then
        return 1
    end

    local x, y = Bridge.Unit.getXY(target)
    local attachDef = ELEMENTS[attached]
    local attachName = attachDef ~= nil and attachDef.name or attached

    if el == "none" then
        consumeBuff(target)
        -- 碎霜常同时引爆多只怪，缩小单体爆点，避免盖住飞矢或红圈。
        local frost = attached == "frost"
        safeTimed(REACTION_BURST_FX, x, y, 0.85, frost and 0.43 or 1.15, { core = true })
        safeTimed(REACTION_NEUTRAL_FX, x, y, 1.0, frost and 0.64 or 1.5, { core = true })
        safeFloatText(string.format("【灵息 x%.2f】%s!", NEUTRAL_MULT, attachName), x, y,
            { r = 255, g = 240, b = 150, size = 0.028, z = 66, lifespan = 2.1, vy = 0.04 })
        EventBus.emit("ON_ELEMENT_REACT", {
            target = target, sourceUnit = source, triggerElement = "none", attachElement = attached,
            reaction = "灵息", mult = NEUTRAL_MULT, x = x, y = y,
        })
        return NEUTRAL_MULT
    end

    local reaction = Elements.getReaction(attached, el)
    if reaction == nil then
        return 1
    end
    consumeBuff(target)
    safeTimed(REACTION_BURST_FX, x, y, 0.85, 1.35, { core = true })
    safeTimed(reaction.fx, x, y, 1.2, 1.9, { core = true })
    if reaction.fx2 ~= nil then
        safeTimed(reaction.fx2, x, y, 1.0, 1.4, { core = true })
    end
    local elDef = ELEMENTS[el]
    local elName = elDef ~= nil and elDef.name or el
    local cr, cg, cb = hexToRgb(reaction.color)
    safeFloatText(
        string.format("【%s x%.1f】%s+%s!", reaction.name, reaction.mult, attachName, elName),
        x, y, { r = cr, g = cg, b = cb, size = 0.034, z = 72, lifespan = 2.4, vy = 0.045 })
    if reaction.freeze ~= nil and reaction.freeze > 0 then
        applyFreeze(target, reaction.freeze)
    end
    EventBus.emit("ON_ELEMENT_REACT", {
        target = target, sourceUnit = source, triggerElement = el, attachElement = attached,
        reaction = reaction.name, mult = reaction.mult, freeze = reaction.freeze,
        x = x, y = y,
    })
    return reaction.mult
end

---伤害出口：附着/刷新元素（头顶+周身常驻特效 + 清晰文字标示）
function Elements.afterDamage(target, element)
    if element == nil or element == "none" or ELEMENTS[element] == nil or not canReact(target) then
        return
    end
    local def = ELEMENTS[element]
    BuffManager.apply(target, {
        key = KEY_ATTACH,
        duration = BUFF_DURATION,
        data = { element = element, fxHandles = nil },
        onAttach = function(handle)
            destroyAttachHandles(handle.data.fxHandles)
            handle.data.fxHandles = mountAttachVisual(handle.target, def)
            showAttachTag(handle.target, def)
        end,
        onRefresh = function(handle)
            if handle.data.element ~= element then
                destroyAttachHandles(handle.data.fxHandles)
                handle.data.element = element
                handle.data.fxHandles = mountAttachVisual(handle.target, def)
                showAttachTag(handle.target, def)
            end
        end,
        onDetach = function(handle)
            destroyAttachHandles(handle.data.fxHandles)
            handle.data.fxHandles = nil
        end,
    })
end

---读取单位当前附着元素（调试/展示用）
function Elements.getBuff(target)
    return getAttached(target)
end

local _enabled = false

---查询元素系统是否已启用
function Elements.isEnabled()
    return _enabled
end

---启用元素系统并挂接到伤害管线
function Elements.enable()
    _enabled = true
    local ok, Damage = pcall(require, "core.damage_pipeline")
    if ok and type(Damage) == "table" and type(Damage.setElementHandler) == "function" then
        Damage.setElementHandler(Elements)
    end
end

---从伤害管线卸载元素系统
function Elements.disable()
    _enabled = false
    local ok, Damage = pcall(require, "core.damage_pipeline")
    if ok and type(Damage) == "table" and type(Damage.setElementHandler) == "function" then
        Damage.setElementHandler(nil)
    end
end

function Elements.init()
    BuffManager.init()
    Elements.enable()
    Bridge.Log.info("[Elements] 元素反应已启用：火/冰/水/雷/光 常驻头顶/周身附着 + 双层反应爆发")
end

-- 加载即自动向伤害管线挂接适配器（不加载本模块时，伤害管线默认无元素系统）
Elements.enable()

return Elements
