---[L2/UI] 英雄头顶自定义血条池（基于 KKWE DzFrameBindWidget 世界坐标实时绑定）
---特性：
---  * 预创建最多 5 个英雄头顶血条（玩家 1-4 + AI 伙伴），运行期零建帧、零抖动。
---  * 直接以真实贴图 ui\bar_track.blp 细血条作为根容器（绝不用无贴图 BACKDROP 防 War3 绿框）。
---  * 标题文字（Lv.X 短名 · 血量）清晰悬浮在血条正上方，不被细条裁切；带 DzFrameBindAddHideRect 防压底栏。

local Bridge = require "bridge.engine_bridge"
local UiKit = require "ui_core.ui_kit"
local UiPool = require "ui_core.ui_pool"
local UiLayoutCfg = require "config.ui_layout_cfg"
local Entity = require "core.entity"
local AttrManager = require "core.attr_manager"

---@class PanelOverheadBars
local PanelOverheadBars = {}

local MAX_SLOTS = 5
local REFRESH_INTERVAL = 0.10

local _inited = false
local _userEnabled = true
local _slots = {}
local _providers = {
    getUnits = nil,
    getUnitInfo = nil,
}

---@return table
local function cfg()
    local hud = require("config.ui_layout_cfg").hud
    return hud and hud.overheadBar or {
        enabled = true,
        w = 0.056,
        h = 0.0084,
        hpH = 0.0084,
        mpH = 0.0036,
        zOffset = 148,
        screenOx = 0.000,
        screenOy = 0.002,
        showName = true,
        showMp = true,
        showShield = true,
        showResist = false,
        hideNativeBar = true,
    }
end

---配置数据提供器（由 L3 模式在 init 时注入，避免 L2 反向依赖）
---@param opts { getUnits:fun():any[], getUnitInfo:fun(unit:any):table|nil }
function PanelOverheadBars.configure(opts)
    opts = opts or {}
    if opts.getUnits ~= nil then
        _providers.getUnits = opts.getUnits
    end
    if opts.getUnitInfo ~= nil then
        _providers.getUnitInfo = opts.getUnitInfo
    end
end

local function isBarFeatureEnabled()
    local c = cfg()
    return c.enabled ~= false and _userEnabled == true
end

---本地开关头顶自定义血条
---@param flag boolean
function PanelOverheadBars.setEnabled(flag)
    _userEnabled = flag == true
    PanelOverheadBars.refreshNow()
end

---@return boolean
function PanelOverheadBars.isEnabled()
    return isBarFeatureEnabled()
end

local function hideAllSlots()
    for i = 1, #_slots do
        local sl = _slots[i]
        if sl.boundUnit ~= nil then
            if type(Bridge.UI.unbindFrame) == "function" then
                Bridge.UI.unbindFrame(sl.root)
            end
            if cfg().hideNativeBar ~= false and type(Bridge.Unit.setPreselectUIVisible) == "function" then
                Bridge.Unit.setPreselectUIVisible(sl.boundUnit, true)
            end
            sl.boundUnit = nil
        end
        Bridge.UI.setVisible(sl.root, false)
    end
end

local function shortHeroName(name)
    local s = tostring(name or "英雄")
    local _, sepEnd = string.find(s, "·", 1, true)
    if sepEnd ~= nil and sepEnd < #s then
        return string.sub(s, sepEnd + 1)
    end
    return s
end

local function layoutSlot(sl, c)
    local w = c.w or 0.056
    local hpH = c.hpH or c.h or 0.0084
    local mpH = c.mpH or 0.0036
    local pad = 0.0010
    local innerW = math.max(0.012, w - pad * 2)
    local innerHpH = math.max(0.003, hpH - pad * 2)
    local innerMpH = math.max(0.0016, mpH - 0.0010)
    local key = string.format("%.4f|%.4f|%.4f|%s|%s|%s",
        w, hpH, mpH, tostring(c.showName), tostring(c.showMp), tostring(c.showResist))
    if sl.layoutKey == key then
        return
    end
    sl.layoutKey = key

    Bridge.UI.setSize(sl.root, w, hpH)
    Bridge.UI.setSize(sl.hpFill, math.max(0.001, innerW * (sl.hpRatio or 1)), innerHpH)
    Bridge.UI.setRelPos(sl.hpFill, Bridge.UI.Anchor.LEFT, sl.root, Bridge.UI.Anchor.LEFT, pad, 0)

    Bridge.UI.setSize(sl.shieldFill, 0.001, innerHpH)
    Bridge.UI.setRelPos(sl.shieldFill, Bridge.UI.Anchor.RIGHT, sl.root, Bridge.UI.Anchor.RIGHT, -pad, 0)

    Bridge.UI.setSize(sl.mpBg, w, mpH)
    Bridge.UI.setRelPos(sl.mpBg, Bridge.UI.Anchor.TOP, sl.root, Bridge.UI.Anchor.BOTTOM, 0, -0.0005)
    Bridge.UI.setSize(sl.mpFill, math.max(0.001, innerW * (sl.mpRatio or 1)), innerMpH)
    Bridge.UI.setRelPos(sl.mpFill, Bridge.UI.Anchor.LEFT, sl.mpBg, Bridge.UI.Anchor.LEFT, pad, 0)

    Bridge.UI.setSize(sl.titleTxt, math.max(w + 0.024, 0.080), 0.012)
    Bridge.UI.setRelPos(sl.titleTxt, Bridge.UI.Anchor.BOTTOM, sl.root, Bridge.UI.Anchor.TOP, 0, 0.0012)

    local subAnchor = (c.showMp ~= false) and sl.mpBg or sl.root
    Bridge.UI.setSize(sl.subTxt, math.max(w + 0.016, 0.072), 0.010)
    Bridge.UI.setRelPos(sl.subTxt, Bridge.UI.Anchor.TOP, subAnchor, Bridge.UI.Anchor.BOTTOM, 0, -0.0005)
end

local function collectUnits()
    if type(_providers.getUnits) == "function" then
        local ok, list = pcall(_providers.getUnits)
        if ok and type(list) == "table" then
            return list
        end
    end
    local out = {}
    local lp = Bridge.Player.localPlayer()
    if lp ~= nil then
        local pid = Bridge.Player.idOf(lp)
        local h = Entity.getHero(pid)
        if h ~= nil and Bridge.Unit.isAlive(h) then
            out[1] = h
        end
    end
    return out
end

function PanelOverheadBars.refreshNow()
    if not _inited then
        return
    end
    if type(Bridge.UI.isWindowActive) == "function" and not Bridge.UI.isWindowActive() then
        return
    end
    local modalOpen = UiPool.topModal() ~= nil
    if modalOpen or not isBarFeatureEnabled() then
        hideAllSlots()
        return
    end

    local c = cfg()
    local units = collectUnits()
    local ct = Bridge.Util.colorText
    local fmt = UiKit.FormatNumber
    local w = c.w or 0.056
    local hpH = c.hpH or c.h or 0.0084
    local mpH = c.mpH or 0.0036
    local pad = 0.0010
    local innerW = math.max(0.012, w - pad * 2)
    local innerHpH = math.max(0.003, hpH - pad * 2)
    local innerMpH = math.max(0.0016, mpH - 0.0010)

    for i = 1, MAX_SLOTS do
        local sl = _slots[i]
        local u = units[i]
        if u ~= nil and Bridge.Unit.isAlive(u) then
            layoutSlot(sl, c)
            local info = type(_providers.getUnitInfo) == "function" and _providers.getUnitInfo(u) or nil
            local pid = info and info.pid or Entity.getHeroPid(u)
            local lp = Bridge.Player.localPlayer()
            local isLocal = (info and info.isLocal ~= nil) and info.isLocal
                or (lp ~= nil and pid ~= nil and pid == Bridge.Player.idOf(lp))

            if sl.boundUnit ~= u then
                if sl.boundUnit ~= nil and type(Bridge.UI.unbindFrame) == "function" then
                    Bridge.UI.unbindFrame(sl.root)
                end
                if type(Bridge.UI.bindToUnit) == "function" then
                    Bridge.UI.bindToUnit(
                        sl.root, u,
                        0, 0, c.zOffset or 148,
                        c.screenOx or 0, c.screenOy or 0.002,
                        false, true, false
                    )
                    if type(Bridge.UI.addBindHideRect) == "function" then
                        Bridge.UI.addBindHideRect(sl.root, 0.0, 0.0, 0.80, 0.16, w, hpH + mpH + 0.014)
                    end
                end
                if c.hideNativeBar ~= false and type(Bridge.Unit.setPreselectUIVisible) == "function" then
                    Bridge.Unit.setPreselectUIVisible(u, false)
                end
                sl.boundUnit = u
            end

            local hp = math.max(0, Bridge.Unit.getHp(u) or 0)
            local maxHp = math.max(1, Bridge.Unit.getMaxHp(u) or 1)
            local mpKey = Bridge.CONST and Bridge.CONST.UNIT_STATE_MANA or nil
            local maxMpKey = Bridge.CONST and Bridge.CONST.UNIT_STATE_MAX_MANA or nil
            local mp = mpKey ~= nil and math.max(0, Bridge.Unit.getState(u, mpKey) or 0) or 0
            local maxMp = maxMpKey ~= nil and math.max(1, Bridge.Unit.getState(u, maxMpKey) or 1) or 100
            local hpRatio = math.max(0, math.min(1, hp / maxHp))
            local mpRatio = math.max(0, math.min(1, mp / maxMp))
            sl.hpRatio = hpRatio
            sl.mpRatio = mpRatio

            local hpTex = hpRatio > 0.5 and UiLayoutCfg.tex.barHp
                or (hpRatio > 0.25 and UiLayoutCfg.tex.barGold or UiLayoutCfg.tex.accentRed)
            Bridge.UI.setTexture(sl.hpFill, hpTex)
            Bridge.UI.setSize(sl.hpFill, math.max(0.001, innerW * hpRatio), innerHpH)

            local shield = (info and info.shield) or 0
            if c.showShield ~= false and shield >= 1 then
                local shRatio = math.max(0.04, math.min(0.45, shield / maxHp))
                Bridge.UI.setSize(sl.shieldFill, math.max(0.002, innerW * shRatio), innerHpH)
                Bridge.UI.setVisible(sl.shieldFill, true)
            else
                Bridge.UI.setVisible(sl.shieldFill, false)
            end

            if c.showMp ~= false then
                Bridge.UI.setSize(sl.mpFill, math.max(0.001, innerW * mpRatio), innerMpH)
                Bridge.UI.setVisible(sl.mpBg, true)
            else
                Bridge.UI.setVisible(sl.mpBg, false)
            end

            local lv = (info and info.level) or (Bridge.Hero and Bridge.Hero.getLevel and Bridge.Hero.getLevel(u)) or 1
            local name = shortHeroName((info and info.name) or (Bridge.Unit.name and Bridge.Unit.name(u)) or "英雄")
            if c.showName ~= false then
                local col = isLocal and "ffd166" or "38bdf8"
                local shieldStr = (shield >= 1 and c.showShield ~= false) and ("+" .. fmt(shield)) or ""
                local titleStr = ct(col, string.format("Lv.%d %s", math.floor(lv), name))
                    .. " " .. ct("ffffff", fmt(hp) .. shieldStr)
                if info and info.downedPct ~= nil then
                    titleStr = ct("f87171", string.format("倒地%d%% %s", info.downedPct, name))
                end
                Bridge.UI.setText(sl.titleTxt, titleStr)
                Bridge.UI.setVisible(sl.titleTxt, true)
            else
                Bridge.UI.setVisible(sl.titleTxt, false)
            end

            if c.showResist == true then
                local totals = (pid ~= nil and AttrManager.getTotal(pid))
                    or (AttrManager.sourceCount(u) > 0 and AttrManager.getTotal(u))
                    or nil
                local pr = (info and info.physRes) or (totals and math.floor((totals.physRes or 0) + 0.5)) or 0
                local mr = (info and info.magRes) or (totals and math.floor((totals.magRes or 0) + 0.5)) or 0
                Bridge.UI.setText(sl.subTxt, ct("c5d0e0", string.format("物%d·魔%d%%", pr, mr)))
                Bridge.UI.setVisible(sl.subTxt, true)
            else
                Bridge.UI.setVisible(sl.subTxt, false)
            end

            Bridge.UI.setVisible(sl.root, true)
        else
            if sl.boundUnit ~= nil then
                if type(Bridge.UI.unbindFrame) == "function" then
                    Bridge.UI.unbindFrame(sl.root)
                end
                sl.boundUnit = nil
            end
            Bridge.UI.setVisible(sl.root, false)
        end
    end
end

---构建头顶血条池（幂等；以真实 bar_track.blp 为根，杜绝 War3 空贴图绿块）
function PanelOverheadBars.init()
    if _inited or not Bridge.UI.isAvailable() then
        return
    end
    local parent = (type(Bridge.UI.getLowerLevelFrame) == "function" and Bridge.UI.getLowerLevelFrame())
        or Bridge.UI.getGameUI()
    if parent == nil or parent == 0 then
        return
    end
    _inited = true

    local c = cfg()
    local w = c.w or 0.056
    local hpH = c.hpH or c.h or 0.0084
    local mpH = c.mpH or 0.0036
    local pad = 0.0010
    local innerW = math.max(0.012, w - pad * 2)
    local innerHpH = math.max(0.003, hpH - pad * 2)
    local innerMpH = math.max(0.0016, mpH - 0.0010)

    for i = 1, MAX_SLOTS do
        local root = Bridge.UI.createBackdrop("overhead_bar_" .. i, parent, UiLayoutCfg.tex.barTrack, w, hpH)
        Bridge.UI.setAlpha(root, 235)
        Bridge.UI.setIgnoreTrackEvents(root, true)
        if type(Bridge.UI.setFrameLevel) == "function" then
            Bridge.UI.setFrameLevel(root, 0)
        end

        local hpFill = Bridge.UI.createBackdrop("overhead_bar_hp_" .. i .. "_fill", root, UiLayoutCfg.tex.barHp, innerW, innerHpH)
        Bridge.UI.setAlpha(hpFill, 255)
        Bridge.UI.setIgnoreTrackEvents(hpFill, true)

        local shieldFill = Bridge.UI.createBackdrop("overhead_bar_sh_" .. i, root, UiLayoutCfg.tex.barGold, 0.001, innerHpH)
        Bridge.UI.setAlpha(shieldFill, 235)
        Bridge.UI.setIgnoreTrackEvents(shieldFill, true)
        Bridge.UI.setVisible(shieldFill, false)

        local mpBg = Bridge.UI.createBackdrop("overhead_bar_mp_" .. i .. "_bg", root, UiLayoutCfg.tex.barTrack, w, mpH)
        Bridge.UI.setAlpha(mpBg, 225)
        Bridge.UI.setIgnoreTrackEvents(mpBg, true)

        local mpFill = Bridge.UI.createBackdrop("overhead_bar_mp_" .. i .. "_fill", mpBg, UiLayoutCfg.tex.barMp, innerW, innerMpH)
        Bridge.UI.setAlpha(mpFill, 255)
        Bridge.UI.setIgnoreTrackEvents(mpFill, true)

        local titleTxt = Bridge.UI.createText("overhead_bar_title_" .. i, root, "", 0.0092,
            Bridge.UI.Align.CENTER, math.max(w + 0.024, 0.080), 0.012)
        Bridge.UI.setIgnoreTrackEvents(titleTxt, true)

        local subTxt = Bridge.UI.createText("overhead_bar_sub_" .. i, root, "", 0.0076,
            Bridge.UI.Align.CENTER, math.max(w + 0.016, 0.072), 0.010)
        Bridge.UI.setIgnoreTrackEvents(subTxt, true)

        Bridge.UI.setVisible(root, false)
        local sl = {
            root = root,
            hpFill = hpFill,
            shieldFill = shieldFill,
            mpBg = mpBg,
            mpFill = mpFill,
            titleTxt = titleTxt,
            subTxt = subTxt,
            boundUnit = nil,
            layoutKey = nil,
            hpRatio = 1,
            mpRatio = 1,
        }
        layoutSlot(sl, c)
        _slots[i] = sl
    end

    UiPool.onModalStateChanged(function(isOpen)
        if isOpen then
            hideAllSlots()
        else
            PanelOverheadBars.refreshNow()
        end
    end)

    Bridge.Timer.every(REFRESH_INTERVAL, PanelOverheadBars.refreshNow)
    Bridge.Log.info("[OverheadBars] 英雄头顶自定义血条池就绪")
end

return PanelOverheadBars
