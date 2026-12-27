---[L2/UI] 自绘选中单位状态栏 + 独立 16 槽浮动 Buff/Debuff 图标带（通用 ui_core）
---根据布局配置铺满底部信息槽，隐藏原版 3D 头像、血蓝条与文字，
---消除透底与双重重影；本机英雄优先，其次展示选中的普通单位/建筑（攻击/护甲/血量/魔法/攻速/移速），
---弹窗开启期间自动隐藏并恢复原版面板。
---异步安全：选中事件与 IsUnitSelected 均为本地只读；刷新只读本机同步状态、只改本机 Frame。

local Bridge = require "bridge.engine_bridge"
local UiKit = require "ui_core.ui_kit"
local UiPool = require "ui_core.ui_pool"
local UiLayoutCfg = require "config.ui_layout_cfg"
local BuffManager = require "core.buff_manager"
local AttrManager = require "core.attr_manager"
local Entity = require "core.entity"

---@class PanelHeroStatus
local Panel = {}

local _providers = {
    getScore = nil,
    getMetaSummary = nil,
    getHero = nil,
    getExtraBadge = nil,
    getCombatReadout = nil,
}

---由模式按需注入自定义英雄查找、额外徽章、实时双抗攻速或局外/战绩摘要提供器
---@param opts { getScore:fun(pid:integer):string|nil, getMetaSummary:fun(pid:integer):string|nil, getHero:fun(player:any):any|nil, getExtraBadge:fun(pid:integer):string|nil, getCombatReadout:fun(unit:any, pid:integer|nil):table|nil }
function Panel.configure(opts)
    opts = opts or {}
    if opts.getScore ~= nil then
        _providers.getScore = opts.getScore
    end
    if opts.getMetaSummary ~= nil then
        _providers.getMetaSummary = opts.getMetaSummary
    end
    if opts.getHero ~= nil then
        _providers.getHero = opts.getHero
    end
    if opts.getExtraBadge ~= nil then
        _providers.getExtraBadge = opts.getExtraBadge
    end
    if opts.getCombatReadout ~= nil then
        _providers.getCombatReadout = opts.getCombatReadout
    end
end

local REFRESH_INTERVAL = 0.15
local DETAIL_NATIVE_NAME = "SimpleInfoPanelUnitDetail"

local ICON_VELA = {
    fire    = [[vela\icons\VelaElementFire.blp]],
    frost   = [[vela\icons\VelaElementFrost.blp]],
    thunder = [[vela\icons\VelaElementThunder.blp]],
}
local NAME_VELA = {
    fire    = "烈焰形态",
    frost   = "冰霜形态",
    thunder = "雷霆形态",
}
local ICON_HAWKE_IDLE  = [[ReplaceableTextures\PassiveButtons\PASBTNDevotion.blp]]
local ICON_HAWKE_RALLY = [[ReplaceableTextures\CommandButtons\BTNInnerFire.blp]]
local ICON_WARLORD_BLOOD  = [[warlord\icons\WarlordBloodHud.blp]]
local ICON_WARLORD_CHARGE = [[warlord\icons\WarlordChargeHud.blp]]
local ICON_DK_HUMAN       = [[dragonknight\icons\DragonKnightHumanHud.blp]]
local ICON_DK_DRAGON      = [[dragonknight\icons\DragonKnightDragonHud.blp]]
local ICON_PRISM       = [[ui\resource_gem.blp]]
local ICON_DEFAULT     = [[ReplaceableTextures\PassiveButtons\PASBTNEvasion.blp]]

local ICON_BY_TYPE = {
    Hmkg = [[ReplaceableTextures\CommandButtons\BTNHeroMountainKing.blp]],
    Hpal = [[ReplaceableTextures\CommandButtons\BTNHeroPaladin.blp]],
    Hamg = [[ReplaceableTextures\CommandButtons\BTNHeroArchMage.blp]],
    Udea = [[ReplaceableTextures\CommandButtons\BTNHeroDeathKnight.blp]],
    Ulic = [[ReplaceableTextures\CommandButtons\BTNHeroLich.blp]],
    U0FR = [[ReplaceableTextures\CommandButtons\BTNHeroLich.blp]],
    U0SW = [[ReplaceableTextures\CommandButtons\BTNHeroCryptLord.blp]],
    Udre = [[ReplaceableTextures\CommandButtons\BTNHeroDreadLord.blp]],
    Ucrl = [[ReplaceableTextures\CommandButtons\BTNHeroCryptLord.blp]],
    H001 = [[warlord\icons\BTNRiftMarshalHero.blp]],
    H004 = [[aegis\icons\BTNSunBastionHero.blp]],
    H005 = [[dragonknight\icons\BTNEmberHeirHero.blp]],
    H006 = [[dragonknight\icons\BTNWyrmAscendantHero.blp]],
    H007 = [[ranger\icons\BTNWindKestrelHero.blp]],
    H008 = [[swordimmortal\icons\BTNSwordImmortalHero.blp]],
    H009 = [[astral\icons\BTNAstralMaidenHero.blp]],
    H010 = [[dafeiyu\icons\BTNDeepSeekWhaleHero.blp]],
    H012 = [[shunguang\icons\BTNYeShunguang.blp]],
    H011 = [[jinhsi\icons\BTNJinhsiHero.blp]],
    H013 = [[common\icons\BTNH013Hero.blp]],
    H014 = [[common\icons\BTNH014Hero.blp]],
    H018 = [[common\icons\BTNH018Hero.blp]],
    H019 = [[common\icons\BTNH019Hero.blp]],
    H020 = [[common\icons\BTNH020Hero.blp]],
    H017 = [[common\icons\BTNH017Hero.blp]],
    H016 = [[common\icons\BTNH016Hero.blp]],
    H015 = [[common\icons\BTNH015Hero.blp]],
    nWeb = [[ReplaceableTextures\CommandButtons\BTNSpider.blp]],
    -- 本图常见普通单位（选中查看属性时使用原版指令按钮图标）
    ugho = [[ReplaceableTextures\CommandButtons\BTNGhoul.blp]],
    uske = [[ReplaceableTextures\CommandButtons\BTNSkeletonWarrior.blp]],
    ucry = [[ReplaceableTextures\CommandButtons\BTNCryptFiend.blp]],
    uabo = [[ReplaceableTextures\CommandButtons\BTNAbomination.blp]],
    unec = [[ReplaceableTextures\CommandButtons\BTNNecromancer.blp]],
    nfgb = [[ReplaceableTextures\CommandButtons\BTNFelStalker.blp]],
    nbal = [[ReplaceableTextures\CommandButtons\BTNNetherDragon.blp]],
}

local _inited = false
local _dockBox = nil
local _root = nil
local _portraitBox = nil
local _iconTex = nil
local _levelBox = nil
local _levelText = nil
local _classBox = nil
local _classText = nil
local _extraBadgeBox = nil
local _extraBadgeText = nil
local _nameText = nil
local _writeName
local _cells = {}
local _hoverStats = false
local _details = nil
local _tipRight = nil
local _tagText = nil
local _hpBar = nil
local _mpBar = nil
local _specBox = nil
local _specIcon = nil
local _specText = nil
local _specBar = nil
local _prismPips = {}
local _pipLimit = 0
local _coreBox = nil
local _statText = nil
local _statRow2Text = nil
local _statRow3Text = nil
local _extText = nil

---@type table[] 独立浮动 Buff 槽 { box, icon, cdText, stackText, btn, buff }
local _buffSlots = {}
local _tipBox = nil
local _tipTitle = nil
local _tipBody = nil

---@type unit|nil
local _selected = nil
---@type unit|nil 最近一次本机选中的单位（普通单位信息展示用，本机英雄优先）
local _lastPicked = nil
---@type table[]
local _hiddenFrames = {}
---@type table[]|nil
local _nativeHidden = nil
local _panelVisible = false
local _dockW = 0.314
local _activeBuffCount = 0
local _hoveredSlot = nil
local _layoutKey = nil
local _detectPortrait = nil
local _detectDone = false
local _detectedW = nil

---@return table
local function cfg()
    return require("config.ui_layout_cfg").hud.heroStatus
end

local function setShow(frame, show)
    if frame ~= nil and frame ~= 0 then
        Bridge.UI.setVisible(frame, show == true)
    end
end

local function utf8Head(str, maxChars)
    if type(str) ~= "string" or str == "" then
        return ""
    end
    if type(utf8) == "table" and type(utf8.offset) == "function" then
        local off = utf8.offset(str, (maxChars or 2) + 1)
        if off ~= nil then
            return string.sub(str, 1, off - 1)
        end
        return str
    end
    return string.sub(str, 1, (maxChars or 2) * 3)
end

---提取短职业徽章文本（优先取选人 tag，如 "力量 · 统帅"；使用字面量查找避免 Lua [^·] 误截含 0xB7 字节的中文如 "深"）
local function classLabelFor(d)
    if not d.isHero then
        local kind = d.structure and "建筑" or "单位"
        if d.own then
            return "我方·" .. kind
        elseif d.neutral then
            return "中立·" .. kind
        end
        return (d.friendly and "友军·" or "敌军·") .. kind
    end
    if not d.own then
        return d.friendly and "友军·英雄" or "敌方·领主"
    end
    if d.tag ~= nil and d.tag ~= "" then
        local sepStart, sepEnd = string.find(d.tag, "·", 1, true)
        if sepStart ~= nil then
            local a = string.sub(d.tag, 1, sepStart - 1)
            local rest = string.gsub(string.sub(d.tag, sepEnd + 1), "^%s+", "")
            local nextSep = string.find(rest, "·", 1, true)
            local b = nextSep ~= nil and string.sub(rest, 1, nextSep - 1) or rest
            b = string.gsub(b, "%s+$", "")
            local bShort = utf8Head(b, 2)
            return string.gsub(a, "%s+", "") .. "·" .. bShort
        end
        return d.tag
    end
    if d.primary == "int" then
        return "智力·法系"
    elseif d.primary == "agi" then
        return "敏捷·物理"
    end
    return "力量·战士"
end

local function iconFor(unit, option)
    if option ~= nil and option.icon ~= nil then
        return option.icon
    end
    local typeId = Bridge.Util.id2s(Bridge.Unit.typeId(unit) or 0)
    return ICON_BY_TYPE[typeId] or ICON_DEFAULT
end

local function resolveNativeHidden()
    if _nativeHidden ~= nil then
        return _nativeHidden
    end
    local list = cfg().hideNames or {}
    local found, missing = {}, false
    for i = 1, #list do
        local f = Bridge.UI.findSimpleFrame(list[i], 0)
        if f ~= nil then
            found[#found + 1] = f
        else
            missing = true
        end
    end
    if not missing then
        _nativeHidden = found
    end
    return found
end

---探测原版 6 格物品栏左缘，确保底部状态栏在任何分辨率下都不遮挡原生背包
local function detectDockWidth(c)
    if require("config.ui_layout_cfg").fullCustomHud == true then
        return c.dock.w
    end
    local portrait = Bridge.UI.getPortrait()
    if portrait == nil then
        return c.dock.w
    end
    if _detectDone and _detectPortrait == portrait and _detectedW ~= nil then
        return _detectedW
    end
    local detail = Bridge.UI.getFrameParent(portrait)
        or Bridge.UI.findSimpleFrame(DETAIL_NATIVE_NAME, 0)
    local minLeft = nil
    if detail ~= nil then
        local patterns = c.keepPatterns or {}
        for i = 1, #patterns do
            local found = Bridge.UI.findChildrenByPattern(detail, patterns[i])
            for j = 1, #found do
                local r = Bridge.UI.getFrameRect(found[j])
                if r ~= nil and r.left > c.dock.left + 0.16 and (minLeft == nil or r.left < minLeft) then
                    minLeft = r.left
                end
            end
        end
    end
    local w = c.dock.w
    if minLeft ~= nil then
        w = math.max(c.dockMinW or 0.220, math.min(c.dock.w, minLeft - c.dock.left - (c.dockGap or 0.003)))
    end
    _detectPortrait = portrait
    _detectDone = true
    _detectedW = w
    return w
end

---重新布局 Dock 内部各元素（支持宽/窄自适应）
local function layout()
    local c = cfg()
    local d = c.dock
    local w = detectDockWidth(c)
    local key = string.format("%.4f|%.4f|%.4f|%.4f", d.left, d.bottom, w, d.h)
    if key == _layoutKey then
        return
    end
    _layoutKey = key
    _dockW = w

    _dockBox.setSize(w, d.h)
    Bridge.UI.setAbsPos(_root, Bridge.UI.Anchor.BOTTOM_LEFT, d.left, d.bottom)

    local rx, rw = 0.062, w - 0.068
    local tl, tr = Bridge.UI.Anchor.TOP_LEFT, Bridge.UI.Anchor.TOP_RIGHT
    local narrow = w < 0.265
    local tagW = 0.061
    Bridge.UI.setSize(_nameText, rw - tagW - 0.033, 0.019)
    Bridge.UI.setRelPos(_nameText, tl, _root, tl, rx + 0.033, -0.002)
    Bridge.UI.setSize(_tagText, tagW, 0.018)
    Bridge.UI.setRelPos(_tagText, tr, _root, tr, -0.006, -0.003)
    _hpBar.resize(rw, 0.016)
    Bridge.UI.setRelPos(_hpBar.root, tl, _root, tl, rx, -0.022)
    _mpBar.resize(rw, 0.014)
    Bridge.UI.setRelPos(_mpBar.root, tl, _root, tl, rx, -0.039)

    -- 专属资源在独立的细轨上显示，计数标记与进度条不再互相覆盖。
    _specBox.setSize(rw, 0.022)
    Bridge.UI.setRelPos(_specBox.root, tl, _root, tl, rx, -0.054)
    Bridge.UI.setSize(_specText, rw - (_pipLimit > 0 and 0.051 or 0.026), 0.015)
    _specBar.resize(rw - 0.025, 0.004)
    Bridge.UI.setRelPos(_specBar.root, Bridge.UI.Anchor.BOTTOM_RIGHT, _specBox.root, Bridge.UI.Anchor.BOTTOM_RIGHT, -0.002, 0.001)
    local gridW = w - 0.010
    local column = gridW / 3
    _coreBox.setSize(gridW, 0.048)
    Bridge.UI.setRelPos(_coreBox.root, tl, _root, tl, 0.005, -0.077)
    for i, cell in ipairs(_cells) do
        local col, row = (i - 1) % 3, math.floor((i - 1) / 3)
        local keyW = narrow and 0.020 or 0.023
        Bridge.UI.setSize(cell.key, keyW, 0.015)
        Bridge.UI.setRelPos(cell.key, tl, _coreBox.root, tl, col * column + 0.005, -row * 0.016 - 0.0005)
        Bridge.UI.setSize(cell.value, column - keyW - 0.010, 0.015)
        Bridge.UI.setRelPos(cell.value, tr, _coreBox.root, tr, (col - 2) * column - 0.005, -row * 0.016 - 0.0005)
    end
    for i, line in ipairs({_statText, _statRow2Text, _statRow3Text}) do
        Bridge.UI.setSize(line, gridW - 0.012, 0.015)
        Bridge.UI.setRelPos(line, tl, _coreBox.root, tl, 0.006, -(i - 1) * 0.016 - 0.0005)
    end
    Bridge.UI.setSize(_extText, w - 0.058, 0.016)
    Bridge.UI.setRelPos(_extText, Bridge.UI.Anchor.BOTTOM_LEFT, _root, Bridge.UI.Anchor.BOTTOM_LEFT, 0.008, 0.002)
end

local _portraitHidden = false

---显示/隐藏自绘面板，并同步隐藏/恢复原生控件与 3D 头像
local function setPanelVisible(show)
    show = show == true
    local c = cfg()
    if not show then
        if _panelVisible then
            _hpBar.setMotion(false)
            _mpBar.setMotion(false)
            setShow(_root, false)
            setShow(_tipBox ~= nil and _tipBox.root or nil, false)
            for i = 1, #_buffSlots do
                _buffSlots[i].box.setVisible(false)
            end
            _panelVisible = false
        end
        for i = 1, #_hiddenFrames do
            Bridge.UI.setSimpleFrameVisible(_hiddenFrames[i], true)
        end
        _hiddenFrames = {}
        if _portraitHidden and c.hidePortrait ~= false then
            _portraitHidden = false
            Bridge.UI.setPortraitVisible(true)
        end
        _hoveredSlot = nil
        _hoverStats = false
        return
    end

    local wasVisible = _panelVisible
    if not wasVisible then
        _hpBar.setMotion(true)
        _mpBar.setMotion(true)
        setShow(_root, true)
        _panelVisible = true
        if c.hidePortrait ~= false then
            _portraitHidden = true
        end
    end
    local frames = resolveNativeHidden()
    if not wasVisible or #frames ~= #_hiddenFrames then
        for i = 1, #frames do
            Bridge.UI.setSimpleFrameVisible(frames[i], false)
            _hiddenFrames[i] = frames[i]
        end
        if c.hidePortrait ~= false then
            Bridge.UI.setPortraitVisible(false)
        end
    end
end

---收集选中单位的展示数据（纯读；本机英雄与普通单位/建筑通用）
local function collect(unit)
    local isHeroUnit = Bridge.Unit.isHero(unit) == true
    local pid = isHeroUnit and Entity.getHeroPid(unit) or nil
    local owner = Bridge.Player.owner(unit)
    local lp = Bridge.Player.localPlayer()
    local isEnemyUnit = lp ~= nil and Bridge.Unit.isEnemy(unit, lp)
    local neutral = not isEnemyUnit and owner ~= nil
        and not Bridge.Player.isUser(owner) and not Bridge.Player.isComputer(owner)
    local friendly = owner ~= nil and not neutral and not isEnemyUnit
    local option = pid ~= nil and Entity.getHeroOption(pid) or nil
    local maxHp = Bridge.Unit.getMaxHp(unit) or 0
    local readout = nil
    if type(_providers.getCombatReadout) == "function" then
        local okR, r = pcall(_providers.getCombatReadout, unit, pid)
        if okR and type(r) == "table" then
            readout = r
        end
    end
    local total = pid ~= nil and AttrManager.getTotal(pid) or (AttrManager.sourceCount(unit) > 0 and AttrManager.getTotal(unit) or nil)
    local level = 1
    if isHeroUnit then
        level = Bridge.Hero.getLevel(unit) or 1
    elseif type(Bridge.Unit.getLevel) == "function" then
        level = Bridge.Unit.getLevel(unit) or 1
    end
    local atkInterval = (readout and (readout.finalInterval or readout.atkInterval))
        or (type(Bridge.Unit.getAttackInterval) == "function" and Bridge.Unit.getAttackInterval(unit))
        or 1.50
    return {
        unit     = unit,
        pid      = pid,
        own      = pid ~= nil,
        isHero   = isHeroUnit,
        structure = Bridge.Unit.isStructure(unit) == true,
        neutral  = neutral,
        friendly = friendly,
        name     = option ~= nil and option.name or Bridge.Unit.name(unit),
        tag      = option ~= nil and option.tag or nil,
        primary  = option ~= nil and option.primary or nil,
        icon     = iconFor(unit, option),
        level    = math.max(1, level),
        hp       = math.max(0, Bridge.Unit.getHp(unit) or 0),
        maxHp    = maxHp,
        mp       = math.max(0, Bridge.Unit.getState(unit, Bridge.CONST.UNIT_STATE_MANA) or 0),
        maxMp    = Bridge.Unit.getState(unit, Bridge.CONST.UNIT_STATE_MAX_MANA) or 0,
        str      = isHeroUnit and (Bridge.Hero.getStr(unit, true) or 0) or 0,
        agi      = isHeroUnit and (Bridge.Hero.getAgi(unit, true) or 0) or 0,
        int      = isHeroUnit and (Bridge.Hero.getInt(unit, true) or 0) or 0,
        dmg      = math.floor((Bridge.Unit.getBaseDamage(unit) or 0) + 0.5),
        armor    = math.floor((Bridge.Unit.getArmor(unit) or 0) + 0.5),
        physRes  = (readout and readout.physRes) or (total and math.floor((total.physRes or 0) + 0.5)) or 0,
        magRes   = (readout and readout.magRes) or (total and math.floor((total.magRes or 0) + 0.5)) or 0,
        atkInterval = atkInterval,
        aspd     = (readout and readout.aspd) or (total and math.floor((total.aspd or 0) + 0.5)) or 0,
        shield   = (readout and readout.shield) or 0,
        spd      = math.floor((Bridge.Unit.getMoveSpeed(unit) or 0) + 0.5),
        total    = total,
        buffs    = BuffManager.listVisual(unit),
    }
end

---渲染内嵌英雄专属机制条
local function renderSpec(d)
    local ct = Bridge.Util.colorText
    local fmt = UiKit.FormatNumber
    local function setPips(show, count, capacity)
        local limit = show and math.min(capacity or 2, #_prismPips) or 0
        if limit ~= _pipLimit then
            _pipLimit = limit
            local step = 0.026 / math.max(2, limit)
            local size = math.min(0.010, step)
            for i, pip in ipairs(_prismPips) do
                setShow(pip, i <= limit)
                if i <= limit then
                    Bridge.UI.setSize(pip, size, size)
                    Bridge.UI.setRelPos(pip, Bridge.UI.Anchor.RIGHT, _specBox.root, Bridge.UI.Anchor.RIGHT,
                        -0.002 - (limit - i) * step, 0.002)
                end
            end
            Bridge.UI.setSize(_specText, _dockW - 0.068 - (limit > 0 and 0.051 or 0.026), 0.015)
        end
        for i = 1, limit do
            Bridge.UI.setAlpha(_prismPips[i], count >= i and 255 or 70)
        end
    end

    if not d.own then
        local kind = d.isHero and "英雄" or (d.structure and "建筑" or "单位")
        local relation = d.neutral and "中立" or (d.friendly and "友军" or "敌军")
        local relHex = d.neutral and "c5d0e0" or (d.friendly and "94cbe4" or "f18c7b")
        Bridge.UI.setTexture(_specIcon, d.icon)
        _specBar.setFillTex(d.neutral and UiLayoutCfg.tex.barGold
            or (d.friendly and UiLayoutCfg.tex.barMp or UiLayoutCfg.tex.accentRed))
        _specBar.setRatio(d.maxHp > 0 and d.hp / d.maxHp or 0)
        setShow(_specBar.root, true)
        setPips(false, 0)
        Bridge.UI.setText(_tagText, ct(relHex, relation .. kind))
        local bCnt = #d.buffs
        Bridge.UI.setText(_specText,
            ct(relHex, relation .. kind)
            .. "  " .. ct("c5d0e0", bCnt > 0 and ("状态 " .. bCnt .. " 项") or "无附加状态"))
        return
    end

    local widgetType = Entity.getHeroSpecWidget(d.pid)
    local passiveSpec = Entity.getHeroSpec(d.pid, "passive")
    Bridge.UI.setTexture(_specIcon, d.icon)

    if widgetType == "vela" then
        local st = Entity.getHeroSpec(d.pid, "vela") or {}
        local element = st.element or "fire"
        local elemHex = string.lower(UiLayoutCfg.elementColors[element] or "ffffff")
        local res = st.resonance or 0
        local prism = math.max(0, math.min(2, st.prism or 0))
        Bridge.UI.setTexture(_specIcon, ICON_VELA[element] or ICON_VELA.fire)
        _specBar.setFillTex(UiLayoutCfg.tex.barFlame)
        _specBar.setRatio(res / 10)
        setShow(_specBar.root, true)
        setPips(true, prism)
        Bridge.UI.setText(_tagText, ct(elemHex, NAME_VELA[element] or element))
        Bridge.UI.setText(_specText,
            ct("f0d39b", "共鸣 " .. res .. "/10")
            .. "  " .. ct("94cbe4", string.format("减CD+%.0f%% 法爆+%.0f%%", res * 1.2, res * 1.8)))
    elseif widgetType == "hawke" then
        local st = Entity.getHeroSpec(d.pid, "hawke") or {}
        local remain = st.shieldRemain or 0
        local maxV = st.shieldMax or 0
        local rally = st.rallyRemain or 0
        Bridge.UI.setTexture(_specIcon, rally > 0 and ICON_HAWKE_RALLY or ICON_HAWKE_IDLE)
        _specBar.setFillTex(UiLayoutCfg.tex.barGold)
        _specBar.setRatio(maxV > 0 and (remain / maxV) or 0)
        setShow(_specBar.root, true)
        setPips(false, 0)
        Bridge.UI.setText(_tagText, rally > 0
            and ct("f18c7b", "总攻 " .. rally .. "s")
            or ct("f0d39b", string.format("阵线 %d人", st.allyCount or 0)))
        Bridge.UI.setText(_specText,
            ct("f0d39b", "圣盾 " .. fmt(remain) .. "/" .. fmt(maxV))
            .. "  " .. ct("94cbe4", string.format("+%d甲/+%d攻",
                math.floor((st.armorBonus or 0) + 0.5), math.floor((st.dmgBonus or 0) + 0.5))))
    elseif widgetType == "warlord" then
        local st = Entity.getHeroSpec(d.pid, "warlord") or {}
        if st.charging then
            local ratio = math.max(0, math.min(1, st.chargeRatio or 0))
            local tier = st.chargeTier or 1
            local tierTag = tier >= 3 and "满蓄断岳!" or (tier == 2 and "二档重劈" or "蓄力起手")
            Bridge.UI.setTexture(_specIcon, ICON_WARLORD_CHARGE)
            _specBar.setFillTex(UiLayoutCfg.tex.barFlame)
            _specBar.setRatio(ratio)
            setShow(_specBar.root, true)
            setPips(false, 0)
            Bridge.UI.setText(_tagText, ct(tier >= 3 and "f0d39b" or "f2b58d", tierTag))
            Bridge.UI.setText(_specText,
                ct("f0d39b", string.format("断岳蓄力 %.0f%%", ratio * 100))
                .. "  " .. ct("c5d0e0", "移动或施法提前斩出"))
        else
            local tiers = st.tiers or 0
            local shieldRemain = st.shieldRemain or 0
            Bridge.UI.setTexture(_specIcon, ICON_WARLORD_BLOOD)
            _specBar.setFillTex(st.stanceActive and UiLayoutCfg.tex.barFlame or UiLayoutCfg.tex.barGold)
            _specBar.setRatio(tiers / 8)
            setShow(_specBar.root, true)
            setPips(false, 0)
            Bridge.UI.setText(_tagText, st.stanceActive
                and ct("f18c7b", string.format("燃血 %d/8", tiers))
                or ct("f0d39b", string.format("血铠 %d/8", tiers)))
            local shPart = shieldRemain > 0 and ("  " .. ct("94cbe4", "血盾 " .. fmt(shieldRemain))) or ""
            Bridge.UI.setText(_specText,
                ct("f0d39b", string.format("减伤%d%% 增伤+%d%%",
                    math.floor((st.drPct or 0) + 0.5), math.floor((st.ampPct or 0) + 0.5)))
                .. shPart)
        end
    elseif widgetType == "dragonknight" then
        local st = Entity.getHeroSpec(d.pid, "dragonknight") or {}
        local manaPct = math.max(0, math.min(100, st.manaPct or 0))
        local stacks = st.furnaceStacks or 0
        local shieldRemain = st.shieldRemain or 0
        local shPart = shieldRemain > 0 and ("  " .. ct("94cbe4", "龙盾 " .. fmt(shieldRemain))) or ""
        if st.isDragon then
            Bridge.UI.setTexture(_specIcon, ICON_DK_DRAGON)
            _specBar.setFillTex(UiLayoutCfg.tex.barFlame)
            _specBar.setRatio(manaPct / 100)
            setShow(_specBar.root, true)
            setPips(false, 0)
            Bridge.UI.setText(_tagText, ct("f18c7b", string.format("红龙 %.1fs", st.remainSec or 0)))
            Bridge.UI.setText(_specText,
                ct("f2b58d", string.format("龙形态耗蓝 %d/s  法力 %d%%",
                    math.floor((st.drainPerSec or 0) + 0.5), math.floor(manaPct + 0.5)))
                .. shPart)
        else
            local ready = st.canTransform == true
            Bridge.UI.setTexture(_specIcon, ICON_DK_HUMAN)
            _specBar.setFillTex(ready and UiLayoutCfg.tex.barGold or UiLayoutCfg.tex.barMp)
            _specBar.setRatio(math.min(1, manaPct / 50))
            setShow(_specBar.root, true)
            setPips(false, 0)
            Bridge.UI.setText(_tagText, ready
                and ct("f0d39b", "D 化龙就绪")
                or ct("a6b9ca", string.format("法力 %d%%", math.floor(manaPct + 0.5))))
            Bridge.UI.setText(_specText,
                ct(ready and "f0d39b" or "c5d0e0", ready and "按 D 化龙轰炸" or "化龙需 50% 法力")
                .. (stacks > 0 and (" " .. ct("f2b58d", string.format("熔炉%d/5", stacks))) or "")
                .. shPart)
        end
    elseif widgetType == "ranger" then
        local st = Entity.getHeroSpec(d.pid, "ranger") or {}
        local stacks = st.stacks or 0
        local maxStacks = st.maxStacks or 6
        local hasteRemain = st.hasteRemain or 0
        Bridge.UI.setTexture(_specIcon, [[common\icons\BTNH007E.blp]])
        _specBar.setFillTex(stacks > 0 and UiLayoutCfg.tex.barGold or UiLayoutCfg.tex.barMp)
        _specBar.setRatio(stacks / maxStacks)
        setShow(_specBar.root, true)
        setPips(false, 0)
        Bridge.UI.setText(_tagText, ct("8cd5bc", string.format("贯穿 %d/%d", stacks, maxStacks)))
        Bridge.UI.setText(_specText, hasteRemain > 0
            and ct("f0d39b", string.format("逐风 %.1fs", hasteRemain))
            or ct("c5d0e0", stacks > 0 and "普攻直线贯穿" or "逐风步强化普攻"))
    elseif widgetType == "swordimmortal" then
        local st = Entity.getHeroSpec(d.pid, "swordimmortal") or {}
        local ready = st.ready or 0
        local function blade(label, sec, color)
            return ct(color, label .. ((sec or 0) > 0 and string.format("%.1fs", math.max(.1,sec)) or "就绪"))
        end
        Bridge.UI.setTexture(_specIcon, [[swordimmortal\icons\PASBTNSwordImmortalPassive.blp]])
        _specBar.setFillTex(ready == 2 and UiLayoutCfg.tex.barGold or UiLayoutCfg.tex.barMp)
        _specBar.setRatio(ready / 2)
        setShow(_specBar.root, true)
        setPips(true, ready, 2)
        Bridge.UI.setText(_tagText, ct("8cd5bc", string.format("飞剑 %d/2", ready)))
        local nextSkill = st.giantReady and ct("f0d39b"," 巨剑") or st.nextElement == "twin" and ct("ffdb8e"," 雷火")
            or st.nextElement == "fire" and ct("f2b58d"," 离火") or ct("93c5fd"," 天雷")
        Bridge.UI.setText(_specText, blade("青",st.azure,"87ebdb") .. " " .. blade("金",st.dawn,"ffdb8e") .. nextSkill)
    elseif widgetType == "astral" then
        local st = Entity.getHeroSpec(d.pid, "astral") or {}
        local stacks = st.stacks or 0
        local maxStacks = st.maxStacks or 4
        local beaming = st.beaming == true
        local beamRemain = st.beamRemain or 0
        local shieldRemain = st.shieldRemain or 0
        local ready = stacks >= maxStacks
        Bridge.UI.setTexture(_specIcon, beaming
            and [[astral\icons\BTNAstralR.blp]]
            or (ready and [[astral\icons\BTNAstralQ.blp]] or [[astral\icons\PASBTNAstralPassive.blp]]))
        _specBar.setFillTex(beaming and UiLayoutCfg.tex.barGold or UiLayoutCfg.tex.barMp)
        _specBar.setRatio(beaming and math.max(.05, math.min(1,st.beamPower or 0)) or (stacks / maxStacks))
        setShow(_specBar.root, true)
        setPips(true, stacks, maxStacks)
        if beaming then
            Bridge.UI.setText(_tagText, ct((st.beamPower or 0)>.73 and "ffbb65" or "9eebff", string.format("扫射 %.1fs", beamRemain)))
        elseif ready then
            Bridge.UI.setText(_tagText, ct("94cbe4", "星辉过载就绪"))
        else
            Bridge.UI.setText(_tagText, ct("93c5fd", string.format("星辉 %d/%d", stacks, maxStacks)))
        end
        local shieldPart = shieldRemain > 0 and ct("8cd5bc", " 盾" .. fmt(shieldRemain)) or ""
        if beaming then
            Bridge.UI.setText(_specText,ct("ffd586",string.format("威力 %d%%",st.beamPercent or 0)) .. shieldPart)
        else
            Bridge.UI.setText(_specText,
                ct("94cbe4", string.format("法强+%d%% 速+%d%%", stacks * 6, stacks * 4))
                .. (ready and (" " .. ct("f0d39b", "光爆")) or "") .. shieldPart)
        end
    elseif widgetType == "dafeiyu" then
        local st = Entity.getHeroSpec(d.pid, "dafeiyu") or {}
        local tokens = st.tokens or 0
        local maxTokens = st.maxTokens or 4
        local channeling = st.channeling == true
        local remain = st.remain or 0
        local shieldRemain = st.shieldRemain or 0
        local ready = tokens >= maxTokens
        Bridge.UI.setTexture(_specIcon, channeling
            and [[dafeiyu\icons\BTNDeepSeekR.blp]]
            or (ready and [[dafeiyu\icons\BTNDeepSeekQ.blp]] or [[dafeiyu\icons\PASBTNDeepSeekPassive.blp]]))
        _specBar.setFillTex(channeling and UiLayoutCfg.tex.barGold or UiLayoutCfg.tex.barMp)
        _specBar.setRatio(channeling and math.max(0.05, math.min(1, remain / 2.4)) or (tokens / maxTokens))
        setShow(_specBar.root, true)
        setPips(true, tokens, maxTokens)
        if channeling then
            Bridge.UI.setText(_tagText, ct("f0d39b", string.format("吞海 %.1fs", remain)))
        elseif ready then
            Bridge.UI.setText(_tagText, ct("94cbe4", "思维链就绪"))
        else
            Bridge.UI.setText(_tagText, ct("93c5fd", string.format("灵感 %d/%d", tokens, maxTokens)))
        end
        local shieldPart = shieldRemain > 0 and ct("8cd5bc", " 盾" .. fmt(shieldRemain)) or ""
        Bridge.UI.setText(_specText,
            ct("94cbe4", string.format("技伤+%d%% 冷却+%d%%", tokens * 5, tokens * 3))
            .. (ready and (" " .. ct("f0d39b", "回响")) or "")
            .. shieldPart)
    elseif widgetType == "wave" then
        local st = Entity.getHeroSpec(d.pid, "wave") or {}
        local ratio, tag, detail = 0, "专属被动", ""
        if st.heroId == "H013" then
            ratio = (st.roost or 0) / 3
            tag = ratio >= 1 and "栖羽就绪" or ("栖羽 " .. (st.roost or 0) .. "/3")
            detail = (st.wingRemain or 0) > 0 and string.format("翼影 %.1fs · Q 回切", st.wingRemain)
                or "W 留翎 · Q 回切"
        elseif st.heroId == "H014" then
            ratio = (st.wick or 0) / 3
            tag = "灯芯 " .. (st.wick or 0) .. "/3"
            detail = (st.lampRemain or 0) > 0 and string.format("灯偶 %.1fs · E 移灯", st.lampRemain)
                or "Q 落子 · W 照局"
        elseif st.heroId == "H018" then
            ratio = (st.feast or 0) / 3
            tag = "夜宴 " .. (st.feast or 0) .. "/3"
            detail = ratio >= 2/3 and "下次命中回血 6%" or "Q 留血印 · E 穿心"
        elseif st.heroId == "H020" then
            local dew = st.rainDew or 0
            local beat = st.rainBeat or 0
            ratio, tag = dew/3, "集露 " .. dew .. "/3"
            if st.rainGold then
                ratio, tag = 1, "金鲤跃门"
                detail = st.rainGuard and "已接雨 · 即将伞反" or "接雨成功 · 落瀑强化"
            elseif st.rainWindow then
                ratio, tag = 1, "现在按 W"
                detail = string.format("接雨 · 剩余 %.1f 秒",beat)
            elseif beat > 0 then
                ratio, tag = 1-(beat-.55)/1.05, "天河开阙"
                detail = string.format("%.1f 秒后按 W",beat-.55)
            elseif st.rainGuard then
                detail = "伞势 · 首击减伤 85%"
            elseif (st.rainMirror or 0) > 0 then
                detail = string.format("倒影 %.1fs · Q +%d%%",st.rainMirror,st.rainTwin or 65)
            else
                detail = dew==2 and "下次命中获盾 · E -1s" or "E 接 Q · W 接雨"
            end
        elseif st.heroId == "H019" then
            local stacks = st.starMarks or 0
            ratio = stacks / 3
            tag = "星痕 " .. stacks .. "/3"
            detail = stacks > 0 and string.format("E +%d%% · R +%d%%", stacks * (st.starE or 25), stacks * (st.starR or 10))
                or "Q 回枪 · W 裁断"
        elseif st.heroId == "H017" then
            ratio = (st.chimes or 0) / 3
            tag = "三响铃 " .. (st.chimes or 0) .. "/3"
            detail = (st.foxRemain or 0) > 0 and string.format("式神 %.1fs · E 收网", st.foxRemain)
                or "Q 寄灵 · W 跨步"
        elseif st.heroId == "H016" then
            ratio = (st.embers or 0) / 3
            tag = "不灭之焰 " .. (st.embers or 0) .. "/3"
            detail = (st.ignition or 0) > 0 and string.format("Q 引爆火种 · %.1fs", st.ignition)
                or (st.shieldRemain or 0) > 0 and ("护盾 " .. fmt(st.shieldRemain))
                or (ratio >= 2/3 and "下次命中回血并获盾" or "W 接 Q · 引爆火种")
        elseif st.heroId == "H015" then
            ratio = 1 - (st.guardCd or 0) / 25
            tag = (st.guardRemain or 0) > 0 and string.format("减伤 %.1fs", st.guardRemain)
                or (ratio >= 1 and "大妖之躯" or string.format("冷却 %.1fs", st.guardCd))
            detail = "W 接 Q 毒痕 · E 风之伤"
        end
        if st.heroId then Bridge.UI.setTexture(_specIcon, "common\\icons\\PASBTN" .. st.heroId .. ".blp") end
        _specBar.setFillTex(ratio >= 1 and UiLayoutCfg.tex.barGold or UiLayoutCfg.tex.barMp)
        _specBar.setRatio(math.max(0, math.min(1, ratio)))
        setShow(_specBar.root, true)
        setPips(false, 0)
        Bridge.UI.setText(_tagText, ct("f0d39b", tag))
        Bridge.UI.setText(_specText, ct("c5d0e0", detail))
    elseif widgetType == "jinhsi" then
        local spec = Entity.getHeroSpec(d.pid, "jinhsi") or {}
        local count = (spec.light and 1 or 0) + (spec.dragon and 1 or 0)
        Bridge.UI.setTexture(_specIcon, count == 2 and [[jinhsi\icons\BTNJinhsiE.blp]] or [[jinhsi\icons\PASBTNJinhsiPassive.blp]])
        _specBar.setFillTex(count == 2 and UiLayoutCfg.tex.barGold or UiLayoutCfg.tex.barMp)
        _specBar.setRatio(count / 2)
        setShow(_specBar.root, true)
        setPips(false, 0)
        Bridge.UI.setText(_tagText, ct(spec.light and "ffda84" or "8895ac", "光印") .. "  "
            .. ct(spec.dragon and "74ecfa" or "8895ac", "龙印"))
        Bridge.UI.setText(_specText, ct("f0d39b", "龙息 +" .. count * (spec.bonus or 25) .. "%")
            .. ct("c5d0e0", count == 2 and "  E 释放" or (spec.light and "  W 补印" or "  Q 补印")))
    elseif widgetType == "shunguang" then
        local spec = Entity.getHeroSpec(d.pid, "shunguang") or {}
        local stacks = spec.stacks or 0
        local full = stacks >= 6
        Bridge.UI.setTexture(_specIcon, full and [[shunguang\icons\BTNH012E.blp]] or [[shunguang\icons\PASBTNH012.blp]])
        _specBar.setFillTex(full and UiLayoutCfg.tex.barGold or UiLayoutCfg.tex.barMp)
        _specBar.setRatio(stacks / 6)
        setShow(_specBar.root, true)
        setPips(false, 0)
        Bridge.UI.setText(_tagText, spec.mindRealm and ct("f0d39b", "明心境")
            or (full and ct("f0d39b", "Q 入境") or ct("94cbe4", "剑势 " .. stacks .. "/6")))
        Bridge.UI.setText(_specText, ct("f0d39b", spec.mindRealm and "R 斩妄开天" or "R 逐云惊霆")
            .. ct("c5d0e0", "  E +" .. (spec.bonus or 0) .. "%"))
    elseif widgetType == "pending" then
        setShow(_specBar.root, false)
        setPips(false, 0)
        Bridge.UI.setText(_tagText, ct("94cbe4", "技能待改造"))
        Bridge.UI.setText(_specText, ct("c5d0e0", "当前仅普攻"))
    else
        _specBar.setFillTex(UiLayoutCfg.tex.barGold)
        _specBar.setRatio(passiveSpec ~= nil and passiveSpec.ratio or 1.0)
        setShow(_specBar.root, true)
        setPips(false, 0)
        if passiveSpec ~= nil and passiveSpec.icon ~= nil then
            Bridge.UI.setTexture(_specIcon, passiveSpec.icon)
        end
        Bridge.UI.setText(_tagText, ct("f0d39b", "被动激活"))
        local pName = passiveSpec ~= nil and passiveSpec.title or "专属被动"
        local pDesc = passiveSpec ~= nil and passiveSpec.text or ""
        Bridge.UI.setText(_specText, ct("f0d39b", pName) .. "  " .. ct("c5d0e0", pDesc))
    end
end

---渲染独立 16 槽浮动 Buff/Debuff 带 + 底部扩展战斗属性行
local function renderBuffsAndExt(d)
    local c = cfg()
    local ct = Bridge.Util.colorText
    -- 减益居左优先，其余保持挂载顺序
    local ordered = {}
    for i = 1, #d.buffs do
        if d.buffs[i].kind == "debuff" then
            ordered[#ordered + 1] = d.buffs[i]
        end
    end
    for i = 1, #d.buffs do
        if d.buffs[i].kind ~= "debuff" then
            ordered[#ordered + 1] = d.buffs[i]
        end
    end

    local shown = 0
    for i = 1, #_buffSlots do
        local slot = _buffSlots[i]
        local b = i <= #ordered and ordered[i] or nil
        slot.buff = b
        if b ~= nil then
            shown = shown + 1
            local borderTex
            if b.kind == "debuff" then
                borderTex = UiLayoutCfg.tex.accentRed
            elseif b.hideRemain then
                borderTex = UiLayoutCfg.tex.borderGoldBright
            else
                borderTex = UiLayoutCfg.tex.accentGreen
            end
            slot.box.setBorderTex(borderTex)
            Bridge.UI.setTexture(slot.icon, b.icon or ICON_DEFAULT)

            if not b.hideRemain and (b.remain or 0) > 0 then
                Bridge.UI.setText(slot.cdText, ct("f5f2eb", math.ceil(b.remain) .. "s"))
            else
                Bridge.UI.setText(slot.cdText, "")
            end
            if (b.stacks or 1) > 1 then
                Bridge.UI.setText(slot.stackText, ct("f0d39b", "x" .. b.stacks))
            else
                Bridge.UI.setText(slot.stackText, "")
            end
            slot.box.setVisible(true)
        else
            slot.box.setVisible(false)
        end
    end
    _activeBuffCount = shown

    -- 常驻区只放摘要，鼠标悬停时按两列展开全量属性。
    local t = d.own and d.total or nil
    _details = nil
    if t == nil then
        if #ordered > 0 then
            local names = {}
            for i = 1, math.min(3, #ordered) do
                local b = ordered[i]
                names[#names + 1] = ct(b.kind == "debuff" and "f18c7b" or "f0d39b", b.name)
            end
            Bridge.UI.setText(_extText, ct("c5d0e0", "状态: ") .. table.concat(names, "  "))
        else
            Bridge.UI.setText(_extText, ct("a6b9ca", "当前无附加状态"))
        end
        return
    end

    local parts = {}
    local function addChip(label, v, hex, isPct)
        if v ~= nil and v > 0 then
            local val = string.format("%.1f", v):gsub("%.0$", "")
            parts[#parts + 1] = ct("c5d0e0", label .. " ")
                .. ct(hex, isPct and (val .. "%") or tostring(val))
        end
    end
    addChip("物暴", t.crit, "f2b58d", true)
    addChip("暴伤", t.critDmg, "f2b58d", true)
    addChip("法暴", t.spellCrit, "94cbe4", true)
    addChip("法暴伤", t.spellCritDmg, "94cbe4", true)
    addChip("技伤", t.spellAmp, "94cbe4", true)
    addChip("吸血", t.leech, "8cd5bc", true)
    addChip("冷却", t.cdr, "94cbe4", true)
    addChip("减伤", t.dmgReduce, "94cbe4", true)
    addChip("反伤", t.thorn, "cbb2e5", false)
    addChip("回复", t.regen, "8cd5bc", false)
    addChip("顺劈", t.cleave, "f0d39b", true)
    addChip("分裂", t.split, "f0d39b", false)

    local count = math.min(#parts, _dockW < 0.265 and 2 or 3)
    local summary = count > 0 and table.concat(parts, "   ", 1, count) or "暂无额外加成"
    Bridge.UI.setText(_extText, summary .. ct("f0d39b", "    详情 +"))
    if _hoverStats then
        local left, right = {}, {}
        for i, part in ipairs(parts) do
            local column = i % 2 == 1 and left or right
            column[#column + 1] = part
        end
        if #right < #left then right[#right + 1] = "" end
        left[#left + 1] = ct("c5d0e0", "攻击加成  ") .. ct("f0d39b", string.format("%+.0f%%", t.dmgPct or 0))
        right[#right + 1] = ct("c5d0e0", "护盾  ") .. ct("94cbe4", UiKit.FormatNumber(d.shield))
        _details = { left = table.concat(left, "\n"), right = table.concat(right, "\n"), rows = #left }
    end
end

---渲染主体
local function render(d, changedUnit)
    local ct = Bridge.Util.colorText
    local fmt = UiKit.FormatNumber
    local t = d.own and d.total or nil
    local hpRatio = d.maxHp > 0 and d.hp / d.maxHp or 0
    local mpRatio = d.maxMp > 0 and d.mp / d.maxMp or 0

    Bridge.UI.setTexture(_iconTex, d.icon)
    Bridge.UI.setText(_levelText, ct("f0d39b", "Lv." .. d.level))
    Bridge.UI.setText(_classText, ct("f0d39b", classLabelFor(d)))

    local extraBadge = nil
    if d.own and type(_providers.getExtraBadge) == "function" then
        local okB, txt = pcall(_providers.getExtraBadge, d.pid)
        if okB and type(txt) == "string" and txt ~= "" then
            extraBadge = txt
        end
    end
    if _extraBadgeBox ~= nil then
        if extraBadge ~= nil then
            Bridge.UI.setText(_extraBadgeText, extraBadge)
            _extraBadgeBox.setVisible(true)
        else
            _extraBadgeBox.setVisible(false)
        end
    end

    local hpTex = hpRatio > 0.5 and UiLayoutCfg.tex.barHp
        or (hpRatio > 0.25 and UiLayoutCfg.tex.barGold or UiLayoutCfg.tex.accentRed)
    _hpBar.setFillTex(hpTex)
    _hpBar.setRatio(hpRatio, changedUnit)
    local regenVal = t and math.floor((t.regen or 0) + 0.5) or 0
    local hpStr = ct("ffffff", fmt(d.hp) .. " / " .. fmt(d.maxHp))
    if regenVal > 0 then
        hpStr = hpStr .. "  " .. ct("8cd5bc", "+" .. regenVal .. "/s")
    end
    _hpBar.setText(hpStr)

    _mpBar.setRatio(mpRatio)
    if d.maxMp > 0 then
        _mpBar.setText(ct("ffffff", fmt(d.mp) .. " / " .. fmt(d.maxMp)))
    else
        _mpBar.setText("")
    end

    if d.own then
        local name = _dockW < 0.265 and d.name:match("·(.+)$") or d.name
        _writeName(ct("f5f2eb", name))
    elseif d.neutral then
        _writeName(ct("c5d0e0", d.name))
    elseif d.friendly then
        _writeName(ct("94cbe4", d.name))
    else
        _writeName(ct("f18c7b", d.name))
    end

    local sep = "     "
    local ivStr = string.format("%.2fs", d.atkInterval or 1.50)
    local row1, row2, row3
    for _, cell in ipairs(_cells) do
        setShow(cell.key, d.isHero)
        setShow(cell.value, d.isHero)
    end
    setShow(_statText, not d.isHero)
    setShow(_statRow2Text, not d.isHero)
    setShow(_statRow3Text, not d.isHero)
    _coreBox.setFillTex(d.isHero and UiLayoutCfg.tex.statPanel or UiLayoutCfg.tex.fillInset)
    if d.isHero then
        local function stat(index, label, value, accent, suffix)
            local cell = _cells[index]
            Bridge.UI.setText(cell.key, ct(accent or "aec3d0", label))
            Bridge.UI.setText(cell.value, ct("f9f1dd", tostring(value)) .. (suffix or ""))
        end
        local bonus = t and math.floor((t.dmgPct or 0) + 0.5) or 0
        local dmg = fmt(d.dmg)
        local suffix = bonus > 0 and _dockW >= 0.265 and #dmg + #tostring(bonus) <= 7
            and ct("8cd5bc", " +" .. bonus .. "%") or nil
        stat(1, "攻击", dmg, nil, suffix)
        stat(2, "物抗", d.physRes)
        stat(3, "魔抗", d.magRes .. "%")
        stat(4, "攻间", ivStr)
        stat(5, "攻速", string.format("%+.0f%%", d.aspd))
        stat(6, "移速", fmt(d.spd))
        stat(7, "力量", fmt(d.str), d.primary == "str" and "f0d39b")
        stat(8, "敏捷", fmt(d.agi), d.primary == "agi" and "f0d39b")
        stat(9, "智力", fmt(d.int), d.primary == "int" and "f0d39b")
    else
        local ivChip = ct("c5d0e0", "攻间 ") .. ct("f0d39b", ivStr)
        local spdChip = ct("c5d0e0", "移速 ") .. ct("8cd5bc", tostring(d.spd))
        -- 普通单位/建筑：攻击 / 护甲（含减伤）/ 攻间 / 移速 / 血量 / 魔法 / 等级
        local armorMit = 0
        if d.armor > 0 then
            local k = 0.06
            armorMit = math.floor((d.armor * k / (1 + d.armor * k)) * 100 + 0.5)
        end
        local armorChip = ct("c5d0e0", "护甲 ") .. ct("f2b58d", tostring(d.armor))
        if armorMit > 0 then
            armorChip = armorChip .. ct("a6b9ca", "(-" .. armorMit .. "%)")
        end
        row1 = table.concat({
            ct("c5d0e0", "攻 ") .. ct("f0d39b", fmt(d.dmg)),
            armorChip,
        }, sep)
        row2 = table.concat({
            ivChip,
            spdChip,
            ct("c5d0e0", "等级 ") .. ct("f0d39b", tostring(d.level)),
        }, sep)
        local hpChip = ct("c5d0e0", "生命 ") .. ct("8cd5bc", fmt(d.hp) .. "/" .. fmt(d.maxHp))
        if d.maxMp > 0 then
            local mpChip = ct("c5d0e0", "魔法 ") .. ct("94cbe4", fmt(d.mp) .. "/" .. fmt(d.maxMp))
            row3 = table.concat({ hpChip, mpChip }, sep)
        else
            row3 = hpChip
        end
        Bridge.UI.setText(_statText, row1)
        Bridge.UI.setText(_statRow2Text, row2)
        Bridge.UI.setText(_statRow3Text, row3)
    end

    renderSpec(d)
    renderBuffsAndExt(d)
end

---刷新（0.15s 节流；纯本地视觉）
local function refresh()
    if not _inited then
        return
    end
    if type(Bridge.UI.isWindowActive) == "function" and not Bridge.UI.isWindowActive() then
        return
    end
    local lp = Bridge.Player.localPlayer()
    if lp == nil then
        _selected = nil
        setPanelVisible(false)
        return
    end
    local lpId = Bridge.Player.idOf(lp)
    local ownHero = type(_providers.getHero) == "function" and _providers.getHero(lp) or Entity.getHero(lpId)

    -- 失效句柄清理（被移除的单位句柄可能被引擎复用）
    if _lastPicked ~= nil then
        local okAlive, alive = pcall(Bridge.Unit.isAlive, _lastPicked)
        if not okAlive or alive ~= true then
            _lastPicked = nil
        end
    end

    local previous = _selected
    -- 本机英雄优先；否则展示最近一次选中的普通单位/建筑/敌方英雄
    _selected = nil
    local okSel, isSel = pcall(Bridge.Unit.isSelected, ownHero, lp)
    if okSel and isSel == true then
        _selected = ownHero
    elseif _lastPicked ~= nil then
        local okPick, picked = pcall(Bridge.Unit.isSelected, _lastPicked, lp)
        if okPick and picked == true then
            _selected = _lastPicked
        end
    end

    local modalOpen = UiPool.topModal() ~= nil
    if _selected == nil or modalOpen then
        setPanelVisible(false)
        return
    end
    local okCollect, d = pcall(collect, _selected)
    if not okCollect or d == nil then
        setPanelVisible(false)
        return
    end

    layout()
    render(d, previous ~= _selected or not _panelVisible)
    setPanelVisible(true)

    -- 悬停 Buff 提示随倒计时实时更新，并自动避开第 2 行
    local slot = _hoveredSlot
    if slot ~= nil and slot.buff ~= nil and _tipBox ~= nil then
        setShow(_tipRight, false)
        _tipBox.setSize(0.250, 0.068)
        Bridge.UI.setSize(_tipTitle, 0.236, 0.018)
        Bridge.UI.setSize(_tipBody, 0.236, 0.042)
        local b = slot.buff
        local parts = {}
        if b.tip ~= nil then
            parts[#parts + 1] = b.tip
        end
        if (b.stacks or 1) > 1 then
            parts[#parts + 1] = "层数 " .. b.stacks
        end
        if not b.hideRemain then
            parts[#parts + 1] = string.format("剩余 %.0f 秒", b.remain or 0)
        end
        local c = cfg()
        local rows = _activeBuffCount > (c.buffCols or 10) and 2 or 1
        local tipY = c.buffBottom + rows * (c.buffSize + c.buffGap) + 0.004
        Bridge.UI.setAbsPos(_tipBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, c.buffLeft or c.dock.left, tipY)
        Bridge.UI.setText(_tipTitle, Bridge.Util.colorText(b.kind == "debuff" and "f18c7b" or "f0d39b", b.name))
        Bridge.UI.setText(_tipBody, Bridge.Util.colorText("f5f2eb", table.concat(parts, "  /  ")))
        _tipBox.setVisible(true)
    elseif _hoverStats and _details then
        local c = cfg()
        local height = 0.038 + _details.rows * 0.016
        _tipBox.setSize(0.222, height)
        Bridge.UI.setSize(_tipTitle, 0.208, 0.018)
        Bridge.UI.setSize(_tipBody, 0.103, height - 0.030)
        Bridge.UI.setSize(_tipRight, 0.103, height - 0.030)
        setShow(_tipRight, true)
        local y = c.buffBottom + math.ceil(_activeBuffCount / c.buffCols) * (c.buffSize + c.buffGap) + 0.004
        Bridge.UI.setAbsPos(_tipBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, c.dock.left, y)
        Bridge.UI.setText(_tipTitle, UiKit.Color("gold", d.name .. "   /   战斗加成"))
        Bridge.UI.setText(_tipBody, _details.left)
        Bridge.UI.setText(_tipRight, _details.right)
        _tipBox.setVisible(true)
    elseif _tipBox ~= nil then
        _tipBox.setVisible(false)
    end
end

---构建（幂等）：全部 Frame 预创建
local function build()
    if _inited or not Bridge.UI.isAvailable() then
        return
    end
    local gameUI = Bridge.UI.getGameUI()
    if gameUI == nil or gameUI == 0 then
        return
    end
    _inited = true

    local c = cfg()
    local d = c.dock

    -- ===== 主状态栏 Dock（100% 不透明铺满原版信息槽）=====
    _dockBox = UiKit.CreateBox({
        name = "hero_status_root",
        parent = gameUI,
        w = d.w,
        h = d.h,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        inset = 0.0008,
        borderAlpha = 255,
        fillAlpha = 255,
        ignoreTrack = true,
    })
    _root = _dockBox.root
    Bridge.UI.setAbsPos(_root, Bridge.UI.Anchor.BOTTOM_LEFT, d.left, d.bottom)

    -- 左侧头像框
    _portraitBox = UiKit.CreateBox({
        name = "hero_status_portrait",
        parent = _root,
        w = 0.052,
        h = 0.052,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.portraitMount,
        inset = 0.0008,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(_portraitBox.root, Bridge.UI.Anchor.TOP_LEFT, _root, Bridge.UI.Anchor.TOP_LEFT, 0.005, -0.003)

    _iconTex = Bridge.UI.createBackdrop("hero_status_icon", _portraitBox.root, ICON_DEFAULT, 0.046, 0.046)
    Bridge.UI.setRelPos(_iconTex, Bridge.UI.Anchor.CENTER, _portraitBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(_iconTex, true)

    _levelBox = UiKit.CreateBox({
        name = "hero_status_lv_box",
        parent = _root,
        w = 0.030,
        h = 0.017,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        inset = 0.0007,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(_levelBox.root, Bridge.UI.Anchor.TOP_LEFT, _root, Bridge.UI.Anchor.TOP_LEFT, 0.062, -0.003)

    _levelText = Bridge.UI.createText("hero_status_level", _levelBox.root, "Lv.1", 0.0094,
        Bridge.UI.Align.CENTER, 0.030, 0.015)
    Bridge.UI.setRelPos(_levelText, Bridge.UI.Anchor.CENTER, _levelBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(_levelText, true)

    _classBox = UiKit.CreateBox({
        name = "hero_status_class_box",
        parent = _root,
        w = 0.052,
        h = 0.020,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillSlate,
        inset = 0.0012,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(_classBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, _root, Bridge.UI.Anchor.BOTTOM_LEFT, 0.005, 0.068)

    _classText = Bridge.UI.createText("hero_status_class_txt", _classBox.root, "", 0.0094,
        Bridge.UI.Align.CENTER, 0.050, 0.017)
    Bridge.UI.setRelPos(_classText, Bridge.UI.Anchor.CENTER, _classBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(_classText, true)

    _extraBadgeBox = UiKit.CreateBox({
        name = "hero_status_extra_badge",
        parent = _root,
        w = 0.040,
        h = 0.016,
        borderTex = UiLayoutCfg.tex.borderSlate,
        fillTex = UiLayoutCfg.tex.fillInset,
        inset = 0.0007,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(_extraBadgeBox.root, Bridge.UI.Anchor.BOTTOM_RIGHT, _root, Bridge.UI.Anchor.BOTTOM_RIGHT, -0.005, 0.002)
    _extraBadgeText = Bridge.UI.createText("hero_status_extra_txt", _extraBadgeBox.root, "", 0.0088,
        Bridge.UI.Align.CENTER, 0.038, 0.015)
    Bridge.UI.setRelPos(_extraBadgeText, Bridge.UI.Anchor.CENTER, _extraBadgeBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(_extraBadgeText, true)
    _extraBadgeBox.setVisible(false)

    -- 右侧信息区
    local rx = 0.062
    local rw = d.w - rx - 0.005

    _nameText = Bridge.UI.createText("hero_status_name", _root, "", UiLayoutCfg.fonts.heading, Bridge.UI.Align.LEFT, rw * 0.58, 0.018)
    _writeName = UiKit.bindHeading(_nameText, UiLayoutCfg.fonts.heading, "")
    Bridge.UI.setIgnoreTrackEvents(_nameText, true)

    _tagText = Bridge.UI.createText("hero_status_tag", _root, "", UiLayoutCfg.fonts.badge, Bridge.UI.Align.RIGHT, rw * 0.42, 0.018)
    Bridge.UI.setIgnoreTrackEvents(_tagText, true)

    _hpBar = UiKit.CreateProgressBar({
        damageTrail = true, sweep = UiLayoutCfg.tex.tideSweep, period = 2.5,
        name = "hero_status_hp", parent = _root, w = rw, h = 0.018,
        fillTex = UiLayoutCfg.tex.barHp, text = "", fontSize = 0.0104,
    })
    _mpBar = UiKit.CreateProgressBar({
        sweep = UiLayoutCfg.tex.tideSweep, period = 3.2,
        name = "hero_status_mp", parent = _root, w = rw, h = 0.013,
        fillTex = UiLayoutCfg.tex.barMp, text = "", fontSize = 0.0092,
    })

    _specBox = UiKit.CreateBox({
        name = "hero_status_spec_box",
        parent = _root,
        w = rw,
        h = 0.022,
        borderTex = UiLayoutCfg.tex.borderDim,
        fillTex = UiLayoutCfg.tex.fillInset,
        inset = 0.0007,
        ignoreTrack = true,
    })
    _specIcon = Bridge.UI.createBackdrop("hero_status_spec_icon", _specBox.root, ICON_DEFAULT, 0.016, 0.016)
    Bridge.UI.setRelPos(_specIcon, Bridge.UI.Anchor.LEFT, _specBox.root, Bridge.UI.Anchor.LEFT, 0.003, 0)
    Bridge.UI.setIgnoreTrackEvents(_specIcon, true)

    _specText = Bridge.UI.createText("hero_status_spec_txt", _specBox.root, "", 0.0098,
        Bridge.UI.Align.LEFT, rw - 0.088, 0.016)
    Bridge.UI.setRelPos(_specText, Bridge.UI.Anchor.TOP_LEFT, _specBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.022, -0.001)
    Bridge.UI.setIgnoreTrackEvents(_specText, true)

    _specBar = UiKit.CreateProgressBar({
        name = "hero_status_spec_bar", parent = _specBox.root, w = 0.056, h = 0.004, inset = 0.0004,
        fillTex = UiLayoutCfg.tex.barGold,
    })
    for i = 1, 5 do
        local pip = Bridge.UI.createBackdrop("hero_status_prism_" .. i, _specBox.root, ICON_PRISM, 0.011, 0.011)
        Bridge.UI.setIgnoreTrackEvents(pip, true)
        Bridge.UI.setVisible(pip, false)
        _prismPips[i] = pip
    end

    _coreBox = UiKit.CreateBox({
        name = "hero_status_core_box",
        parent = _root,
        w = rw,
        h = 0.047,
        borderTex = UiLayoutCfg.tex.borderDim,
        fillTex = UiLayoutCfg.tex.fillInset,
        inset = 0.0007,
        ignoreTrack = true,
    })
    _statText = Bridge.UI.createText("hero_status_stats", _coreBox.root, "", 0.0092,
        Bridge.UI.Align.LEFT, rw - 0.006, 0.014)
    Bridge.UI.setIgnoreTrackEvents(_statText, true)
    _statRow2Text = Bridge.UI.createText("hero_status_stats_r2", _coreBox.root, "", 0.0092,
        Bridge.UI.Align.LEFT, rw - 0.006, 0.014)
    Bridge.UI.setIgnoreTrackEvents(_statRow2Text, true)
    _statRow3Text = Bridge.UI.createText("hero_status_stats_r3", _coreBox.root, "", 0.0092,
        Bridge.UI.Align.LEFT, rw - 0.006, 0.014)
    Bridge.UI.setIgnoreTrackEvents(_statRow3Text, true)

    for i = 1, 9 do
        local key = Bridge.UI.createText("hero_stat_key_" .. i, _coreBox.root, "", 0.0094,
            Bridge.UI.Align.LEFT, 0.023, 0.015)
        local value = Bridge.UI.createText("hero_stat_value_" .. i, _coreBox.root, "", 0.0100,
            Bridge.UI.Align.RIGHT, 0.056, 0.015)
        Bridge.UI.setIgnoreTrackEvents(key, true)
        Bridge.UI.setIgnoreTrackEvents(value, true)
        _cells[i] = { key = key, value = value }
    end
    _extText = Bridge.UI.createText("hero_status_ext", _root, "", 0.0092,
        Bridge.UI.Align.LEFT, rw, 0.020)
    Bridge.UI.setIgnoreTrackEvents(_extText, true)

    local inspect = Bridge.japi.DzCreateFrameByTagName("BUTTON", "hero_status_inspect", _root, "", 0)
    if inspect and inspect ~= 0 then
        Bridge.japi.DzFrameSetSize(inspect, d.w - 0.010, 0.066)
        Bridge.UI.setRelPos(inspect, Bridge.UI.Anchor.BOTTOM, _root, Bridge.UI.Anchor.BOTTOM, 0, 0.002)
        Bridge.UI.onEvent(inspect, Bridge.UI.Event.ENTER, function()
            _hoverStats = true
            refresh()
        end)
        Bridge.UI.onEvent(inspect, Bridge.UI.Event.LEAVE, function()
            _hoverStats = false
            if _tipBox then _tipBox.setVisible(false) end
        end)
    end

    -- ===== 独立 16 槽浮动 Buff/Debuff 图标带（位于快捷功能横条正上方）=====
    local buffMax  = c.buffMax or 16
    local buffCols = c.buffCols or 10
    local buffSize = c.buffSize or 0.025
    local buffGap  = c.buffGap or 0.005
    local buffLeft = c.buffLeft or d.left
    local buffBottom = c.buffBottom or 0.178

    for i = 1, buffMax do
        local col = (i - 1) % buffCols
        local row = math.floor((i - 1) / buffCols)
        local bx = buffLeft + col * (buffSize + buffGap)
        local by = buffBottom + row * (buffSize + buffGap)

        local box = UiKit.CreateBox({
            name = "hero_buff_slot_" .. i,
            parent = gameUI,
            w = buffSize,
            h = buffSize,
            borderTex = UiLayoutCfg.tex.accentGreen,
            fillTex = UiLayoutCfg.tex.fillObsidian,
            inset = 0.0015,
        })
        Bridge.UI.setAbsPos(box.root, Bridge.UI.Anchor.BOTTOM_LEFT, bx, by)

        local icon = Bridge.UI.createBackdrop("hero_buff_icon_" .. i, box.root, ICON_DEFAULT,
            buffSize - 0.004, buffSize - 0.004)
        Bridge.UI.setRelPos(icon, Bridge.UI.Anchor.CENTER, box.root, Bridge.UI.Anchor.CENTER, 0, 0)
        Bridge.UI.setIgnoreTrackEvents(icon, true)

        local cdText = Bridge.UI.createText("hero_buff_cd_" .. i, box.root, "", 0.0094,
            Bridge.UI.Align.RIGHT, buffSize - 0.003, 0.012)
        Bridge.UI.setRelPos(cdText, Bridge.UI.Anchor.BOTTOM_RIGHT, box.root, Bridge.UI.Anchor.BOTTOM_RIGHT, -0.0015, 0.001)
        Bridge.UI.setIgnoreTrackEvents(cdText, true)

        local stackText = Bridge.UI.createText("hero_buff_stk_" .. i, box.root, "", 0.0092,
            Bridge.UI.Align.RIGHT, buffSize - 0.003, 0.011)
        Bridge.UI.setRelPos(stackText, Bridge.UI.Anchor.TOP_RIGHT, box.root, Bridge.UI.Anchor.TOP_RIGHT, -0.0015, -0.001)
        Bridge.UI.setIgnoreTrackEvents(stackText, true)

        local slot = { box = box, icon = icon, cdText = cdText, stackText = stackText, btn = nil, buff = nil }
        local btn = Bridge.japi.DzCreateFrameByTagName("BUTTON", "hero_buff_btn_" .. i, box.root, "", 0)
        if btn ~= nil and btn ~= 0 then
            Bridge.japi.DzFrameSetSize(btn, buffSize, buffSize)
            if type(Bridge.japi.DzFrameSetAllPoints) == "function" then
                Bridge.japi.DzFrameSetAllPoints(btn, box.root)
            end
            slot.btn = btn
            Bridge.UI.onEvent(btn, Bridge.UI.Event.ENTER, function()
                _hoveredSlot = slot
            end)
            Bridge.UI.onEvent(btn, Bridge.UI.Event.LEAVE, function()
                if _hoveredSlot == slot then
                    _hoveredSlot = nil
                end
                if _tipBox ~= nil then
                    _tipBox.setVisible(false)
                end
            end)
        end
        box.setVisible(false)
        _buffSlots[i] = slot
    end

    -- 悬停提示框（不透明黑曜金）
    _tipBox = UiKit.CreateBox({
        name = "hero_status_tip",
        parent = gameUI,
        w = 0.250,
        h = 0.068,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        inset = 0.0016,
        ignoreTrack = true,
    })
    _tipTitle = Bridge.UI.createText("hero_status_tip_title", _tipBox.root, "", 0.0120,
        Bridge.UI.Align.LEFT, 0.236, 0.018)
    Bridge.UI.setRelPos(_tipTitle, Bridge.UI.Anchor.TOP_LEFT, _tipBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.007, -0.006)
    Bridge.UI.setIgnoreTrackEvents(_tipTitle, true)
    _tipBody = Bridge.UI.createText("hero_status_tip_body", _tipBox.root, "", 0.0108,
        Bridge.UI.Align.LEFT_TOP, 0.236, 0.042)
    Bridge.UI.setRelPos(_tipBody, Bridge.UI.Anchor.TOP_LEFT, _tipBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.007, -0.025)
    Bridge.UI.setIgnoreTrackEvents(_tipBody, true)
    _tipRight = Bridge.UI.createText("hero_status_tip_right", _tipBox.root, "", UiLayoutCfg.fonts.sub,
        Bridge.UI.Align.LEFT_TOP, 0.103, 0.042)
    Bridge.UI.setRelPos(_tipRight, Bridge.UI.Anchor.TOP_LEFT, _tipBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.113, -0.025)
    Bridge.UI.setIgnoreTrackEvents(_tipRight, true)
    _tipBox.setVisible(false)

    setShow(_root, false)
    layout()

    UiPool.onModalStateChanged(function(isOpen)
        if isOpen then
            setPanelVisible(false)
        else
            refresh()
        end
    end)

    Bridge.onUnitSelected(function(u, p)
        if p ~= nil and not Bridge.Player.isLocal(p) then
            return
        end
        if u ~= nil and u ~= 0 then
            _lastPicked = u
        end
    end)
    Bridge.onUnitDeselected(function(u, p)
        if p ~= nil and not Bridge.Player.isLocal(p) then
            return
        end
        if _lastPicked == u then
            _lastPicked = nil
        end
    end)

    Bridge.Timer.every(REFRESH_INTERVAL, refresh)
    Bridge.Log.info("[HeroStatus] 曜金黑曜底栏与 16 槽浮动 Buff 带就绪")
end

---初始化（选人结束后调用）
function Panel.init()
    build()
end

---@return boolean
function Panel.isVisible()
    return _panelVisible
end

function Panel.refreshNow()
    refresh()
end

---@return unit|nil
function Panel.getSelected()
    return _selected
end

return Panel
