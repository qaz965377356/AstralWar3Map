---[L2/UI] 组件化 UI 积木（「星夜与古金」高可读组件库，通用 ui_core）
---核心积木：CreateBox / CreateButton / CreateDrawerTabs / CreatePanel / CreateCard /
---          CreateCooldownBtn / CreateProgressBar / Tooltip。
---铁律：
---  * 全部组件在各自面板初始化时预创建一次，运行期仅 Show/Hide + 刷文本贴图（禁止高频建帧）。
---  * 采用「纯色描边外框 + 内缩填充渐变」双层边框法，禁止拉伸原版方格贴图导致边缘糊化。
---  * Tooltip 全局唯一实例、鼠标穿透（TEXT 不拦截点击）、大数字格式化。

local Bridge = require "bridge.engine_bridge"
local Motion = require "ui_core.ui_motion"
local UiLayoutCfg = require "config.ui_layout_cfg"

---@class UiKit
local UiKit = {}

UiKit.cfg = UiLayoutCfg

-- 不将玩家名或未收录的动态标题交给子集字库。整行回退保留原有字号、颜色与对齐。
function UiKit.supportsHeading(text)
    local plain = (text or ""):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")
    for ch in plain:gmatch("[\128-\255][\128-\191]*") do
        if not UiLayoutCfg.displayGlyphs:find(ch, 1, true) then return false end
    end
    return true
end

function UiKit.bindHeading(frame, size, initial)
    local usingDisplay, previous
    local function update(text)
        text = text or ""
        if previous == text then return end
        local display = UiKit.supportsHeading(text)
        if display ~= usingDisplay and Bridge.UI.setFont then
            Bridge.UI.setFont(frame, display and UiLayoutCfg.displayFont or nil, size, 0)
        end
        Bridge.UI.setText(frame, text)
        previous, usingDisplay = text, display
    end
    update(initial)
    return update
end

------------------------------------------------------------------
-- 基础工具
------------------------------------------------------------------

---大数字格式化（>=1亿 / >=1万）
---@param n number
---@return string
function UiKit.FormatNumber(n)
    n = math.floor(n or 0)
    if n >= 100000000 then
        return string.format("%.2f亿", n / 100000000)
    elseif n >= 10000 then
        return string.format("%.2f万", n / 10000)
    end
    return tostring(n)
end

---按 Design Tokens 着色
---@param colorKey string colors 表键
---@param text string
---@return string
function UiKit.Color(colorKey, text)
    local hex = UiLayoutCfg.colors[colorKey]
    if hex == nil then
        return text
    end
    return Bridge.Util.colorText(string.lower(hex), text)
end

---品质色着色
---@param rarity integer 品阶 1~6
---@param text string
---@return string
function UiKit.RarityColor(rarity, text)
    local hex = UiLayoutCfg.rarityColors[rarity] or UiLayoutCfg.rarityColors[1]
    return Bridge.Util.colorText(string.lower(hex), text)
end

---元素色着色
---@param element string
---@param text string
---@return string
function UiKit.ElementColor(element, text)
    local hex = UiLayoutCfg.elementColors[element]
    if hex == nil then
        return text
    end
    return Bridge.Util.colorText(string.lower(hex), text)
end

------------------------------------------------------------------
-- CreateBox：双层无变形边框容器（纯色外框 + 内缩填充渐变）
---opts = { name, parent, w, h, borderTex, fillTex, inset, borderAlpha, fillAlpha, ignoreTrack }
------------------------------------------------------------------
function UiKit.CreateBox(opts)
    local parent = opts.parent or Bridge.UI.getGameUI()
    local w = opts.w or 0.10
    local h = opts.h or 0.04
    local inset = opts.inset or 0.0008
    local borderTex = opts.borderTex or UiLayoutCfg.tex.borderGold
    local fillTex = opts.fillTex or UiLayoutCfg.tex.fillObsidian

    local root = Bridge.UI.createBackdrop(opts.name or "kit_box", parent, borderTex, w, h)
    Bridge.UI.setAlpha(root, opts.borderAlpha or 255)
    if opts.ignoreTrack then
        Bridge.UI.setIgnoreTrackEvents(root, true)
    end

    local fw = math.max(0.002, w - inset * 2)
    local fh = math.max(0.002, h - inset * 2)
    local fill = Bridge.UI.createBackdrop((opts.name or "kit_box") .. "_fill", root, fillTex, fw, fh)
    Bridge.UI.setRelPos(fill, Bridge.UI.Anchor.CENTER, root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setAlpha(fill, opts.fillAlpha or 255)
    Bridge.UI.setIgnoreTrackEvents(fill, true)

    ---@class KitBox
    local box = {
        root = root,
        fill = fill,
        inset = inset,
        w = w,
        h = h,
        setBorderTex = function(tex)
            if tex ~= nil then
                Bridge.UI.setTexture(root, tex)
            end
        end,
        setFillTex = function(tex)
            if tex ~= nil then
                Bridge.UI.setTexture(fill, tex)
            end
        end,
        setSize = function(nw, nh)
            w, h = nw, nh
            Bridge.UI.setSize(root, nw, nh)
            Bridge.UI.setSize(fill, math.max(0.002, nw - inset * 2), math.max(0.002, nh - inset * 2))
        end,
        setVisible = function(show)
            Bridge.UI.setVisible(root, show)
        end,
        setAlpha = function(fillAlpha, borderAlpha)
            Bridge.UI.setAlpha(fill, fillAlpha or 255)
            if borderAlpha ~= nil then
                Bridge.UI.setAlpha(root, borderAlpha)
            end
        end,
    }
    return box
end

------------------------------------------------------------------
-- CreateButton：双层边框交互按钮（支持 slate / gold / green / red / tab）
---opts = { name, parent, w, h, text, fontSize, style, icon, iconSize, active, onClick, onEnter, onLeave }
------------------------------------------------------------------
local BTN_STYLES = {
    slate = {
        border = UiLayoutCfg.tex.borderSlate,
        fill = UiLayoutCfg.tex.fillSlate,
        hoverBorder = UiLayoutCfg.tex.borderGold,
        hoverFill = UiLayoutCfg.tex.fillSlateHover,
        activeBorder = UiLayoutCfg.tex.borderGoldBright,
        activeFill = UiLayoutCfg.tex.fillTabActive,
    },
    gold = {
        border = UiLayoutCfg.tex.borderGoldBright,
        fill = UiLayoutCfg.tex.fillBtnGold,
        hoverBorder = UiLayoutCfg.tex.borderGoldBright,
        hoverFill = UiLayoutCfg.tex.fillBtnGold,
        activeBorder = UiLayoutCfg.tex.borderGoldBright,
        activeFill = UiLayoutCfg.tex.fillBtnGold,
    },
    green = {
        border = UiLayoutCfg.tex.accentGreen,
        fill = UiLayoutCfg.tex.fillBtnGreen,
        hoverBorder = UiLayoutCfg.tex.borderGoldBright,
        hoverFill = UiLayoutCfg.tex.fillBtnGreen,
        activeBorder = UiLayoutCfg.tex.accentGreen,
        activeFill = UiLayoutCfg.tex.fillBtnGreen,
    },
    red = {
        border = UiLayoutCfg.tex.accentRed,
        fill = UiLayoutCfg.tex.fillBtnRed,
        hoverBorder = UiLayoutCfg.tex.borderGoldBright,
        hoverFill = UiLayoutCfg.tex.fillBtnRed,
        activeBorder = UiLayoutCfg.tex.accentRed,
        activeFill = UiLayoutCfg.tex.fillBtnRed,
    },
    tab = {
        border = UiLayoutCfg.tex.borderSlate,
        fill = UiLayoutCfg.tex.fillSlate,
        hoverBorder = UiLayoutCfg.tex.borderGold,
        hoverFill = UiLayoutCfg.tex.fillSlateHover,
        activeBorder = UiLayoutCfg.tex.borderGoldBright,
        activeFill = UiLayoutCfg.tex.fillTabActive,
    },
}

function UiKit.CreateButton(opts)
    local w = opts.w or 0.088
    local h = opts.h or 0.026
    local st = BTN_STYLES[opts.style or "slate"] or BTN_STYLES.slate
    local active = opts.active == true
    local enabled = true
    local hovered = false

    local box = UiKit.CreateBox({
        name = opts.name or "kit_btn",
        parent = opts.parent,
        w = w,
        h = h,
        borderTex = active and st.activeBorder or st.border,
        fillTex = active and st.activeFill or st.fill,
        inset = opts.inset or 0.0008,
    })

    local shine
    if opts.shine then
        shine = Motion.sweep(opts.name.."_shine",box.fill,UiLayoutCfg.tex.sunSweep,1.65,168,0.42)
    end
    local function showShine(show)
        if shine then
            if show and enabled then shine(w-box.inset*2,h-box.inset*2)
            else shine() end
        end
    end

    local iconFrame = nil
    local textOx = 0
    local textW = math.max(0.02, w - 0.006)
    local align = Bridge.UI.Align.CENTER
    if opts.icon ~= nil and opts.icon ~= "" then
        local icSize = opts.iconSize or math.min(0.018, h - 0.006)
        local icPad = opts.iconPad or 0.003
        iconFrame = Bridge.UI.createBackdrop((opts.name or "kit_btn") .. "_ico", box.root, opts.icon, icSize, icSize)
        if opts.stacked then
            Bridge.UI.setRelPos(iconFrame, Bridge.UI.Anchor.TOP, box.root, Bridge.UI.Anchor.TOP, 0, -icPad)
        else
            Bridge.UI.setRelPos(iconFrame, Bridge.UI.Anchor.LEFT, box.root, Bridge.UI.Anchor.LEFT, icPad, 0)
            textOx = (icSize + icPad) * 0.5
            textW = math.max(0.02, w - icSize - icPad - 0.003)
        end
        Bridge.UI.setIgnoreTrackEvents(iconFrame, true)
    end

    local label = Bridge.UI.createText(
        (opts.name or "kit_btn") .. "_txt",
        box.root,
        opts.text or "",
        opts.fontSize or UiLayoutCfg.fonts.sub,
        align,
        textW,
        opts.stacked and 0.021 or h - 0.004
    )
    local labelAnchor = opts.stacked and Bridge.UI.Anchor.BOTTOM or Bridge.UI.Anchor.CENTER
    Bridge.UI.setRelPos(label, labelAnchor, box.root, labelAnchor, textOx, opts.stacked and 0.003 or 0)
    local writeLabel = opts.heading and UiKit.bindHeading(label, opts.fontSize or UiLayoutCfg.fonts.sub, opts.text)
        or function(txt) Bridge.UI.setText(label, txt) end
    Bridge.UI.setIgnoreTrackEvents(label, true)

    local function syncVisual()
        if not enabled then
            box.setBorderTex(UiLayoutCfg.tex.borderDim)
            box.setFillTex(UiLayoutCfg.tex.fillInset)
        elseif active then
            box.setBorderTex(st.activeBorder)
            box.setFillTex(st.activeFill)
        elseif hovered and enabled then
            box.setBorderTex(st.hoverBorder)
            box.setFillTex(st.hoverFill)
        else
            box.setBorderTex(st.border)
            box.setFillTex(st.fill)
        end
        if enabled then
            box.setAlpha(255, 255)
        else
            box.setAlpha(235, 210)
        end
    end

    local btn = Bridge.japi.DzCreateFrameByTagName("BUTTON", (opts.name or "kit_btn") .. "_hit", box.root, "", 0)
    if btn ~= nil and btn ~= 0 then
        Bridge.japi.DzFrameSetSize(btn, w, h)
        if type(Bridge.japi.DzFrameSetAllPoints) == "function" then
            Bridge.japi.DzFrameSetAllPoints(btn, box.root)
        else
            Bridge.UI.setRelPos(btn, Bridge.UI.Anchor.CENTER, box.root, Bridge.UI.Anchor.CENTER, 0, 0)
        end
        Bridge.UI.onEvent(btn, Bridge.UI.Event.CLICK, function()
            if enabled then Motion.fadeIn(box.fill, 95, 0.17) end
            if type(opts.onClick) == "function" then
                opts.onClick()
            end
        end)
        Bridge.UI.onEvent(btn, Bridge.UI.Event.ENTER, function()
            hovered = true
            syncVisual()
            if enabled then Motion.fadeIn(box.fill, 155, 0.20) end
            if type(opts.onEnter) == "function" then
                opts.onEnter()
            end
        end)
        Bridge.UI.onEvent(btn, Bridge.UI.Event.LEAVE, function()
            hovered = false
            syncVisual()
            if type(opts.onLeave) == "function" then
                opts.onLeave()
            end
        end)
    end

    ---@class KitButton
    local out = {
        root = box.root,
        box = box,
        label = label,
        icon = iconFrame,
        btn = btn,
        setText = writeLabel,
        setShine = showShine,
        setIcon = function(tex)
            if iconFrame ~= nil and tex ~= nil then
                Bridge.UI.setTexture(iconFrame, tex)
            end
        end,
        setActive = function(flag)
            active = flag == true
            syncVisual()
        end,
        setEnabledStyle = function(flag)
            enabled = flag == true
            if not enabled then showShine(false) end
            Motion.stop(box.fill)
            syncVisual()
        end,
        setVisible = function(show)
            if opts.shine == true then showShine(show) end
            box.setVisible(show)
        end,
    }
    syncVisual()
    return out
end

------------------------------------------------------------------
-- CreateDrawerTabs：由模式注入页签列表与打开回调（零业务硬编码）
------------------------------------------------------------------
---@type { key:string, label:string, onClick:fun(key:string)|nil }[]
local _drawerTabs = {}

---注入抽屉顶部页签清单（由具体模式在 init 时配置）
---@param tabs { key:string, label:string, onClick:fun(key:string)|nil }[]
function UiKit.setDrawerTabs(tabs)
    _drawerTabs = {}
    if type(tabs) == "table" then
        for i = 1, #tabs do
            _drawerTabs[i] = tabs[i]
        end
    end
end

---@param panel table CreatePanel 返回的面板对象
---@param activeKey string 当前高亮页签名
---@param tabsOverride table[]|nil 可选覆写页签定义
---@return table[]
function UiKit.CreateDrawerTabs(panel, activeKey, tabsOverride)
    local defs = type(tabsOverride) == "table" and tabsOverride or _drawerTabs
    local tabs = {}
    if #defs == 0 then
        panel.drawerTabs = tabs
        return tabs
    end
    local tabW = 0.068
    local tabH = 0.022
    local gap = 0.004
    local host = panel.headerBar or panel.root
    for i = 1, #defs do
        local def = defs[i]
        local isSelf = def.key == activeKey
        local txt = isSelf and UiKit.Color("gold", def.label) or UiKit.Color("textSub", def.label)
        local tbtn = UiKit.CreateButton({
            name = (panel.name or "panel") .. "_dtab_" .. def.key,
            parent = panel.root,
            w = tabW,
            h = tabH,
            text = txt,
            fontSize = 0.0106,
            style = "tab",
            active = isSelf,
            onClick = function()
                if isSelf then
                    return
                end
                if type(def.onClick) == "function" then
                    def.onClick(def.key)
                elseif type(def.open) == "function" then
                    def.open(def.key)
                end
            end,
        })
        Bridge.UI.setRelPos(tbtn.root, Bridge.UI.Anchor.LEFT, host, Bridge.UI.Anchor.LEFT,
            0.006 + (i - 1) * (tabW + gap), 0)
        tabs[i] = tbtn
    end
    panel.drawerTabs = tabs
    return tabs
end

------------------------------------------------------------------
-- CreatePanel：黑曜石不透明底 + 曜金描边 + 顶栏 + 可选抽屉页签 + 关闭按钮
---opts = { name, w, h, pos={anchor,x,y}, parent, alpha, title, closable, drawerTab, drawerTabs }
------------------------------------------------------------------
function UiKit.CreatePanel(opts)
    local poolOk, UiPool = pcall(require, "ui_core.ui_pool")
    if poolOk and UiPool ~= nil and type(UiPool.ensureScrim) == "function" then
        UiPool.ensureScrim()
    end

    local parent = opts.parent or Bridge.UI.getGameUI()
    local panelName = opts.name or "kit_panel"
    local box = UiKit.CreateBox({
        name = panelName,
        parent = parent,
        w = opts.w,
        h = opts.h,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        inset = 0.0009,
        fillAlpha = opts.alpha or 255,
    })
    local root = box.root
    local pos = opts.pos or { anchor = Bridge.UI.Anchor.CENTER, x = 0.40, y = 0.355 }
    Bridge.UI.setAbsPos(root, pos.anchor, pos.x, pos.y)

    -- 顶栏背景 + 金色分隔线
    local titleH = opts.headerHeight or 0.032
    local headerBar = Bridge.UI.createBackdrop(panelName .. "_tbar", root, opts.headerTex or UiLayoutCfg.tex.fillHeader,
        opts.w - 0.002, titleH)
    Bridge.UI.setAlpha(headerBar, 255)
    Bridge.UI.setRelPos(headerBar, Bridge.UI.Anchor.TOP, root, Bridge.UI.Anchor.TOP, 0, -0.001)
    Bridge.UI.setIgnoreTrackEvents(headerBar, true)

    local goldBar = Bridge.UI.createBackdrop(panelName .. "_gbar", root, UiLayoutCfg.tex.borderGold,
        opts.w - 0.002, 0.0007)
    Bridge.UI.setAlpha(goldBar, 230)
    Bridge.UI.setRelPos(goldBar, Bridge.UI.Anchor.TOP, root, Bridge.UI.Anchor.TOP, 0, -(0.001 + titleH))
    Bridge.UI.setIgnoreTrackEvents(goldBar, true)

    local titleText = ""
    if opts.title ~= nil and opts.title ~= "" then
        titleText = string.find(opts.title, "|c", 1, true) ~= nil and opts.title or UiKit.Color("textMain", opts.title)
    end

    local title
    local titleSize = opts.drawerTab and UiLayoutCfg.fonts.body or UiLayoutCfg.fonts.title
    if opts.drawerTab ~= nil then
        -- 抽屉面板：页签占顶栏左侧，标题/警示移至分隔线下方（仅非空时显示）
        title = Bridge.UI.createText(panelName .. "_title", root,
            titleText,
            UiLayoutCfg.fonts.body, Bridge.UI.Align.CENTER, opts.w - 0.024, 0.018)
        Bridge.UI.setRelPos(title, Bridge.UI.Anchor.TOP, root, Bridge.UI.Anchor.TOP, 0, -0.038)
        Bridge.UI.setIgnoreTrackEvents(title, true)
    else
        title = Bridge.UI.createText(panelName .. "_title", headerBar,
            titleText,
            UiLayoutCfg.fonts.title, Bridge.UI.Align.CENTER, opts.w - 0.08, titleH - 0.004)
        Bridge.UI.setRelPos(title, Bridge.UI.Anchor.CENTER, headerBar, Bridge.UI.Anchor.CENTER, 0, 0)
        Bridge.UI.setIgnoreTrackEvents(title, true)
    end

    local writeTitle = UiKit.bindHeading(title, titleSize, titleText)
    local closeBtnObj = nil
    if opts.closable ~= false then
        closeBtnObj = UiKit.CreateButton({
            name = panelName .. "_close",
            parent = root,
            w = 0.026,
            h = 0.022,
            text = UiKit.Color("textSub", "X"),
            fontSize = 0.0112,
            style = "slate",
        })
        Bridge.UI.setRelPos(closeBtnObj.root, Bridge.UI.Anchor.TOP_RIGHT, root, Bridge.UI.Anchor.TOP_RIGHT, -0.006, -0.005)
    end

    ---@class KitPanel
    local panel = {
        name = panelName,
        root = root,
        dark = box.fill,
        titleBar = headerBar,
        headerBar = headerBar,
        goldBar = goldBar,
        title = title,
        closeBtn = closeBtnObj ~= nil and closeBtnObj.btn or nil,
        closeBtnObj = closeBtnObj,
        w = opts.w,
        h = opts.h,
        setTitle = writeTitle,
        setVisible = function(show)
            Bridge.UI.setVisible(root, show)
        end,
        onClose = function(fn)
            if closeBtnObj ~= nil and closeBtnObj.btn ~= nil and closeBtnObj.btn ~= 0 then
                Bridge.UI.onEvent(closeBtnObj.btn, Bridge.UI.Event.CLICK, fn)
            end
        end,
    }

    if opts.drawerTab ~= nil then
        UiKit.CreateDrawerTabs(panel, opts.drawerTab, opts.drawerTabs)
    end

    return panel
end

------------------------------------------------------------------
-- CreateCard：品质光带卡（双层边框 + 顶条 + 图标框 + 标题 + 描述 + 点击按钮）
---opts = { name, parent, w, h, onClick, onEnter, onLeave }
------------------------------------------------------------------
function UiKit.CreateCard(opts)
    local w = opts.w or 0.162
    local h = opts.h or 0.215
    local box = UiKit.CreateBox({
        name = opts.name or "kit_card",
        parent = opts.parent,
        w = w,
        h = h,
        borderTex = UiLayoutCfg.tex.borderSlate,
        fillTex = UiLayoutCfg.tex.oracle,
        inset = 0.0008,
    })
    local card = box.root

    -- 品质光带（顶条，随品质换色）
    local band = Bridge.UI.createBackdrop((opts.name or "kit_card") .. "_band", card,
        UiLayoutCfg.tex.accentWhite, w * 0.42, 0.0014)
    Bridge.UI.setRelPos(band, Bridge.UI.Anchor.TOP, card, Bridge.UI.Anchor.TOP, 0, -0.001)
    Bridge.UI.setIgnoreTrackEvents(band, true)

    local iconBox = UiKit.CreateBox({
        name = (opts.name or "kit_card") .. "_iconbox",
        parent = card,
        w = 0.052,
        h = 0.052,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillInset,
        inset = 0.0008,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(iconBox.root, Bridge.UI.Anchor.TOP, card, Bridge.UI.Anchor.TOP, 0, -0.019)

    local icon = Bridge.UI.createBackdrop((opts.name or "kit_card") .. "_icon", iconBox.root,
        UiLayoutCfg.tex.fillSlate, 0.046, 0.046)
    Bridge.UI.setRelPos(icon, Bridge.UI.Anchor.CENTER, iconBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(icon, true)

    local title = Bridge.UI.createText((opts.name or "kit_card") .. "_title", card, "",
        UiLayoutCfg.fonts.heading, Bridge.UI.Align.CENTER, w - 0.012, 0.021)
    Bridge.UI.setRelPos(title, Bridge.UI.Anchor.TOP, card, Bridge.UI.Anchor.TOP, 0, -0.080)
    Bridge.UI.setIgnoreTrackEvents(title, true)

    local writeTitle = UiKit.bindHeading(title, UiLayoutCfg.fonts.heading, "")
    local desc = Bridge.UI.createText((opts.name or "kit_card") .. "_desc", card, "",
        UiLayoutCfg.fonts.sub, Bridge.UI.Align.CENTER, w - 0.018, h - 0.129)
    Bridge.UI.setRelPos(desc, Bridge.UI.Anchor.TOP, card, Bridge.UI.Anchor.TOP, 0, -0.113)
    Bridge.UI.setIgnoreTrackEvents(desc, true)

    local bandRatio = 0.42
    local function stretch(target)
        local from = bandRatio
        Motion.play(band, 0.20, function(t)
            bandRatio = target + (from-target)*(1-t)^3
            Bridge.UI.setSize(band, w * bandRatio, 0.0014)
        end)
    end
    local normalBorder = UiLayoutCfg.tex.borderSlate
    local btn = Bridge.japi.DzCreateFrameByTagName("BUTTON", (opts.name or "kit_card") .. "_btn", card, "", 0)
    if btn ~= nil and btn ~= 0 then
        Bridge.japi.DzFrameSetSize(btn, w, h)
        if type(Bridge.japi.DzFrameSetAllPoints) == "function" then
            Bridge.japi.DzFrameSetAllPoints(btn, card)
        end
        if opts.onClick ~= nil then
            Bridge.UI.onEvent(btn, Bridge.UI.Event.CLICK, opts.onClick)
        end
        Bridge.UI.onEvent(btn, Bridge.UI.Event.ENTER, function()
            box.setBorderTex(UiLayoutCfg.tex.borderGoldBright)
            stretch(0.90)
            box.setFillTex(UiLayoutCfg.tex.oracleHover)
            if opts.onEnter ~= nil then
                opts.onEnter()
            end
        end)
        Bridge.UI.onEvent(btn, Bridge.UI.Event.LEAVE, function()
            box.setBorderTex(normalBorder)
            stretch(0.42)
            box.setFillTex(UiLayoutCfg.tex.oracle)
            if opts.onLeave ~= nil then
                opts.onLeave()
            end
        end)
    end

    ---@class KitCard
    local out = {
        root = card,
        box = box,
        band = band,
        iconBox = iconBox,
        icon = icon,
        title = title,
        desc = desc,
        btn = btn,
        reveal = function(index)
            local delay = (index-1)*0.075
            Motion.play(iconBox.root, 0.32+delay, function(t)
                local u = math.max(0,(t*(0.32+delay)-delay)/0.32)
                local bounce = 1-(1-u)^3 + 0.17*math.sin(math.pi*u)
                local size = 0.030+0.022*bounce
                Bridge.UI.setSize(iconBox.root,size,size)
                Bridge.UI.setSize(icon,size-0.006,size-0.006)
                Bridge.UI.setAlpha(iconBox.root,math.floor(115+140*u+0.5))
                Bridge.UI.setRelPos(iconBox.root,Bridge.UI.Anchor.TOP,card,Bridge.UI.Anchor.TOP,0,-0.019-0.016*(1-u)^2)
            end)
        end,
        setWidth = function(width)
            w = width
            box.setSize(width, h)
            Bridge.UI.setSize(band, width * bandRatio, 0.0014)
            Bridge.UI.setSize(title, width - 0.012, 0.021)
            Bridge.UI.setSize(desc, width - 0.018, h - 0.129)
            if btn and btn ~= 0 then Bridge.UI.setSize(btn, width, h) end
        end,
        setQuality = function(rarity)
            local tex = UiLayoutCfg.rarityTex[rarity] or UiLayoutCfg.rarityTex[1]
            Bridge.UI.setTexture(band, tex)
            Bridge.UI.setAlpha(band, 255)
            iconBox.setBorderTex(tex)
            box.setBorderTex(normalBorder)
        end,
        setIcon = function(tex)
            Bridge.UI.setTexture(icon, tex)
        end,
        setTexts = function(titleText, descText)
            writeTitle(titleText)
            Bridge.UI.setText(desc, descText)
        end,
        setVisible = function(show)
            Bridge.UI.setVisible(card, show)
        end,
    }
    return out
end

------------------------------------------------------------------
-- CreateCooldownBtn：冷却指令按钮（包装 Bridge.UI.createActionButton）
------------------------------------------------------------------
function UiKit.CreateCooldownBtn(opts)
    local action = Bridge.UI.createActionButton({
        name = opts.name,
        parent = opts.parent,
        w = opts.w or 0.104,
        h = opts.h or 0.032,
        icon = opts.icon,
        title = opts.title or "",
        subTitle = opts.subTitle or "",
        onClick = opts.onClick,
        onEnter = opts.onEnter,
        onLeave = opts.onLeave,
    })
    ---@class KitCooldownBtn
    local out = {
        root = action.root,
        handle = action,
        setTitle = action.setTitle,
        setSubText = action.setSubText,
        setVisible = action.setVisible,
        setCooldown = function(seconds)
            if seconds ~= nil and seconds > 0 then
                action.setSubText(UiKit.Color("danger", seconds .. "s"))
                action.setEnabledStyle(false)
            else
                action.setEnabledStyle(true)
            end
        end,
        setEnabledStyle = action.setEnabledStyle,
    }
    return out
end

------------------------------------------------------------------
-- CreateProgressBar：双层语义进度条（深槽 + 语义填充 + 可选居中文本 + resize）
---opts = { name, parent, w, h, fillTex, trackTex, borderTex, text, fontSize, relFrame, anchor, relAnchor, ox, oy }
------------------------------------------------------------------
function UiKit.CreateProgressBar(opts)
    local w = opts.w or 0.20
    local h = opts.h or 0.012
    local inset = opts.inset or 0.0010
    local box = UiKit.CreateBox({
        name = (opts.name or "kit_bar") .. "_bg",
        parent = opts.parent,
        w = w,
        h = h,
        borderTex = opts.borderTex or UiLayoutCfg.tex.borderDim,
        fillTex = opts.trackTex or UiLayoutCfg.tex.barTrack,
        inset = inset,
        ignoreTrack = true,
    })
    local bg = box.root
    if opts.relFrame ~= nil then
        Bridge.UI.setRelPos(bg, opts.anchor or Bridge.UI.Anchor.BOTTOM, opts.relFrame,
            opts.relAnchor or opts.anchor or Bridge.UI.Anchor.BOTTOM, opts.ox or 0, opts.oy or 0.006)
    end

    local innerW = math.max(0.002, w - inset * 2)
    local innerH = math.max(0.002, h - inset * 2)
    local trail, trailRatio
    if opts.damageTrail then
        trail = Bridge.UI.createBackdrop(opts.name.."_loss",bg,UiLayoutCfg.tex.barFlame,innerW,innerH)
        Bridge.UI.setIgnoreTrackEvents(trail,true)
        Bridge.UI.setRelPos(trail,Bridge.UI.Anchor.LEFT,bg,Bridge.UI.Anchor.LEFT,inset,0)
        Bridge.UI.setVisible(trail,false)
    end
    local fill = Bridge.UI.createBackdrop((opts.name or "kit_bar") .. "_fill", bg,
        opts.fillTex or UiLayoutCfg.tex.barGold, innerW, innerH)
    Bridge.UI.setAlpha(fill, 255)
    Bridge.UI.setRelPos(fill, Bridge.UI.Anchor.LEFT, bg, Bridge.UI.Anchor.LEFT, inset, 0)
    Bridge.UI.setIgnoreTrackEvents(fill, true)

    local sheen, lit
    if opts.sweep then
        sheen = Motion.sweep(opts.name.."_shine",fill,opts.sweep,opts.period or 2.2,136,0.27)
    end
    local label = nil
    if opts.text ~= nil then
        label = Bridge.UI.createText((opts.name or "kit_bar") .. "_txt", bg, opts.text,
            opts.fontSize or 0.0105, Bridge.UI.Align.CENTER, innerW, innerH)
        Bridge.UI.setRelPos(label, Bridge.UI.Anchor.CENTER, bg, Bridge.UI.Anchor.CENTER, 0, 0)
        Bridge.UI.setIgnoreTrackEvents(label, true)
    end

    local ratio, target = 1.0, nil
    local function applyRatio()
        local extent = math.max(0.001, innerW * ratio)
        Bridge.UI.setSize(fill,extent,innerH)
        if lit and sheen then sheen(extent,innerH) end
    end

    ---@class KitProgressBar
    local bar = {
        root = bg,
        box = box,
        fill = fill,
        label = label,
        w = w,
        h = h,
        setMotion = function(on)
            if lit == on then return end
            lit = on
            if not lit then
                if sheen then sheen() end
                if trail then
                    Motion.stop(trail)
                    Bridge.UI.setVisible(trail,false)
                    trailRatio = nil
                end
            end
            applyRatio()
        end,
        setRatio = function(r, reset)
            r = math.max(0, math.min(1, r or 0))
            if reset and trail then
                Motion.stop(trail)
                Bridge.UI.setVisible(trail,false)
                trailRatio = nil
            end
            if r == target then return end
            if trail and lit and target and not reset then
                Motion.stop(trail)
                local before = math.max(trailRatio or 0, target)
                trailRatio = nil
                Bridge.UI.setVisible(trail,r<target)
                if r < target then
                    Motion.play(trail,0.52,function(t)
                        local u = math.max(0,(t-0.23)/0.77)
                        trailRatio = r+(before-r)*(1-u)^2
                        Bridge.UI.setSize(trail,math.max(.001,innerW*trailRatio),innerH)
                        if t >= 1 then
                            Bridge.UI.setVisible(trail,false)
                            trailRatio = nil
                        end
                    end)
                end
            end
            local from = ratio
            local animate = opts.animate and target ~= nil and r >= target
            target = r
            if animate then
                Motion.play(fill, 0.24, function(t)
                    ratio = r + (from-r)*(1-t)^3
                    applyRatio()
                end)
            else
                Motion.stop(fill)
                ratio = r
                applyRatio()
            end
        end,
        setText = function(txt)
            if label ~= nil then
                Bridge.UI.setText(label, txt)
            end
        end,
        setFillTex = function(tex)
            if tex ~= nil then
                Bridge.UI.setTexture(fill, tex)
            end
        end,
        resize = function(newW, newH)
            w = newW or w
            h = newH or h
            innerW = math.max(0.002, w - inset * 2)
            innerH = math.max(0.002, h - inset * 2)
            box.setSize(w, h)
            applyRatio()
            if label ~= nil then
                Bridge.UI.setSize(label, innerW, innerH)
            end
        end,
        setVisible = function(show)
            Bridge.UI.setVisible(bg, show)
        end,
    }
    return bar
end

------------------------------------------------------------------
-- Tooltip：全局唯一不透明黑曜金悬浮提示
------------------------------------------------------------------
local _tip = nil

---初始化全局 Tooltip（重复调用安全）
---@param parent any|nil 挂载父帧（默认 GameUI）
function UiKit.InitTooltip(parent)
    if _tip ~= nil then
        return _tip
    end
    parent = parent or Bridge.UI.getGameUI()
    local box = UiKit.CreateBox({
        name = "kit_tooltip",
        parent = parent,
        w = 0.24,
        h = 0.090,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        inset = 0.0016,
        ignoreTrack = true,
    })
    local root = box.root
    local title = Bridge.UI.createText("kit_tooltip_title", root, "", UiLayoutCfg.fonts.body,
        Bridge.UI.Align.LEFT, 0.224, 0.018)
    Bridge.UI.setRelPos(title, Bridge.UI.Anchor.TOP_LEFT, root, Bridge.UI.Anchor.TOP_LEFT, 0.008, -0.006)
    Bridge.UI.setIgnoreTrackEvents(title, true)
    local body = Bridge.UI.createText("kit_tooltip_body", root, "", UiLayoutCfg.fonts.sub,
        Bridge.UI.Align.LEFT_TOP, 0.224, 0.058)
    Bridge.UI.setRelPos(body, Bridge.UI.Anchor.TOP_LEFT, root, Bridge.UI.Anchor.TOP_LEFT, 0.008, -0.026)
    Bridge.UI.setIgnoreTrackEvents(body, true)
    _tip = { root = root, box = box, title = title, body = body }
    Bridge.UI.setVisible(root, false)
    return _tip
end

---显示 Tooltip（固定锚点定位；TEXT 帧天然鼠标穿透）
---@param titleText string
---@param bodyText string
---@param x number
---@param y number
---@param w number|nil 宽度
---@param h number|nil 高度
function UiKit.ShowTooltip(titleText, bodyText, x, y, w, h)
    if _tip == nil then
        return
    end
    local tw = w or 0.24
    local th = h or 0.090
    _tip.box.setSize(tw, th)
    Bridge.UI.setSize(_tip.title, tw - 0.016, 0.018)
    Bridge.UI.setSize(_tip.body, tw - 0.016, th - 0.032)
    Bridge.UI.setText(_tip.title, titleText)
    Bridge.UI.setText(_tip.body, bodyText)
    Bridge.UI.setAbsPos(_tip.root, Bridge.UI.Anchor.TOP_LEFT, x, y)
    Bridge.UI.setVisible(_tip.root, true)
end

---隐藏 Tooltip
function UiKit.HideTooltip()
    if _tip ~= nil then
        Bridge.UI.setVisible(_tip.root, false)
    end
end

Bridge.Log.info("[UiKit] 通用曜金黑曜 UI 组件积木就绪")

return UiKit
