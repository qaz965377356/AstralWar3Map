--- War3 1.27a / KKWE Live-Lua UI Studio Sandbox
--- Executes real Astral Spire Lua UI modules inside an isolated Bridge.UI / japi mock,
--- resolves 0.80x0.60 War3 frame geometry, drives 13 scene presets, dispatches real
--- CLICK/ENTER/LEAVE events, and serves JSON-line RPC over stdin/stdout.
---
--- CLI quick usage:
---   lua tools/ui_studio/lua_sandbox.lua --once combat
---   lua tools/ui_studio/lua_sandbox.lua          (persistent JSON-line RPC server)

local SCRIPT_DIR = (arg and arg[0] or "tools/ui_studio/lua_sandbox.lua"):match("^(.*[/\\])") or ""
package.path = SCRIPT_DIR .. "?.lua;scripts/?.lua;scripts/?/init.lua;" .. package.path

local json = require "json_codec"

local ANCHOR = {
    TOP_LEFT = 0,
    TOP = 1,
    TOP_RIGHT = 2,
    LEFT = 3,
    CENTER = 4,
    RIGHT = 5,
    BOTTOM_LEFT = 6,
    BOTTOM = 7,
    BOTTOM_RIGHT = 8,
}

local ANCHOR_FACTORS = {
    [0] = { 0.0, 1.0 },
    [1] = { 0.5, 1.0 },
    [2] = { 1.0, 1.0 },
    [3] = { 0.0, 0.5 },
    [4] = { 0.5, 0.5 },
    [5] = { 1.0, 0.5 },
    [6] = { 0.0, 0.0 },
    [7] = { 0.5, 0.0 },
    [8] = { 1.0, 0.0 },
}

local EVENT = {
    CLICK = 1,
    ENTER = 2,
    LEAVE = 3,
    UP = 4,
}

local ALIGN = {
    LEFT_TOP = 0,
    TOP = 16,
    RIGHT_TOP = 32,
    LEFT = 2,
    CENTER = 18,
    RIGHT = 34,
    LEFT_BOTTOM = 4,
    BOTTOM = 20,
    RIGHT_BOTTOM = 36,
}

local SCENE_LIST = {
    { id = "lobby",        label = "塔底大厅",        desc = "8 名英雄 / AI 伙伴 / N1~N4 难度" },
    { id = "combat",       label = "单人战斗 HUD",    desc = "1F 常规战斗 + 底部英雄状态栏 + 活跃 Buff + 右上战报" },
    { id = "combat_coop4", label = "4 人联机战报",    desc = "4 名玩家实时 DPS / 1 名倒地进度 / 精英悬赏 / 8 Buff 换行" },
    { id = "unit_target",  label = "选中普通单位",    desc = "点击敌方小怪展示攻击/护甲/血量/魔法/攻间/移速" },
    { id = "tactics", label = "战术刻印", desc = "第一轮互斥刻印" },
    { id = "field_event", label = "战场事件", desc = "中央封印进度" },
    { id = "final_boss", label = "终焉决战", desc = "施法回响阶段" },
    { id = "remi_boss", label = "红月之主·蕾咪", desc = "可选首领专属血条" },
    { id = "draft",        label = "三选一构筑",      desc = "PanelDraft 三选一卡牌 + 重随按钮" },
    { id = "portals",      label = "路线选门",        desc = "3 扇下层能量门卡片抉择" },
    { id = "equip",        label = "神兵装备",    desc = "六槽购买与升级" },
    { id = "bonds",        label = "遗物羁绊",    desc = "五系遗物、当前档与下一档效果" },
    { id = "skills",       label = "技能加点",        desc = "Lv.6 含可升级 / 等级不足 / 未解锁技能状态" },
    { id = "shop",         label = "星铸遗物",        desc = "六件满级后的星铸入口" },
    { id = "event",        label = "首领遗珍",        desc = "三选一双系传说遗物" },
    { id = "talents",      label = "塔魂天赋",        desc = "局外魂尘永久升级面板" },
    { id = "meta",         label = "局外档案",        desc = "PanelMeta 通关进度条与永久加成" },
    { id = "victory",      label = "15F 凯旋抉择",    desc = "通关 15F 凯旋落幕 / 无尽深渊二选一" },
}

local function noop() end

local function clamp(v, lo, hi)
    if v < lo then return lo end
    if v > hi then return hi end
    return v
end

--- Locate the most useful caller inside scripts/ (preferring ui/ or panel_* over ui_kit.lua)
local function captureSourceTag()
    if type(debug) ~= "table" or type(debug.getinfo) ~= "function" then
        return ""
    end
    local fallback = ""
    for depth = 3, 14 do
        local info = debug.getinfo(depth, "Sl")
        if not info then
            break
        end
        local src = tostring(info.short_src or info.source or "")
        src = src:gsub("^@", ""):gsub("\\", "/")
        local rel = src:match("(scripts/.+)$")
        if rel then
            local tag = rel .. ":" .. tostring(info.currentline or 0)
            if fallback == "" then
                fallback = tag
            end
            if not rel:find("ui_kit%.lua", 1, false) then
                return tag
            end
        end
    end
    return fallback
end

-- ============================================================================
-- Isolated World Builder (fresh Lua module env per scene)
-- ============================================================================

local function createWorld(opts)
    opts = opts or {}
    math.randomseed(tonumber(opts.seed) or 20260401)

    local humanPids = opts.humanPids or { 0 }
    local w = {
        scene = opts.scene or "lobby",
        heroId = opts.heroId or "H001",
        humanPids = humanPids,
        simTime = 0,
        nextHid = 200,
        nextFrameId = 1,
        modules = {},
        errors = {},
        chatLog = {},
        goldByPid = {},
        playerNames = {
            [0] = "星穹旅者",
            [1] = "青莲剑修",
            [2] = "铁壁守望",
            [3] = "绯红女巫",
        },
        selectedUnit = nil,
        selectHandlers = {},
        deselectHandlers = {},
        deaths = {},
        damageHandlers = {},
        spellHandlers = {},
        orderHandlers = {},
        chatHandlers = {},
        escHandlers = {},
        keyHandlers = {},
        syncHandlers = {},
        everyTimers = {},
        afterTimers = {},
        hoveredId = nil,
        nativeInterfaceHidden = false,
        overrides = {},
        -- Frame graph
        framesById = {},
        framesByName = {},
        nativeFrames = {},
        simpleFramesByName = {},
        childrenByParent = {},
        rootFrame = nil,
    }

    for i = 1, #humanPids do
        w.goldByPid[humanPids[i]] = 0
    end

    -- Root LowerLevelUI frame (id = -1, renders BELOW ConsoleUI) and GameUI frame (id = 0, renders ABOVE ConsoleUI)
    local lowerLevelUI = {
        id = -1,
        name = "LowerLevelFrame",
        parentId = nil,
        tag = "ROOT",
        visible = true,
        alpha = 255,
        ignoreTrack = true,
        level = 0,
        w = 0.80,
        h = 0.60,
        point = { kind = "abs", anchor = ANCHOR.BOTTOM_LEFT, x = 0.0, y = 0.0 },
        events = {},
        isNative = true,
        creationOrder = -1,
    }
    local gameUI = {
        id = 0,
        name = "GameUI",
        parentId = nil,
        tag = "ROOT",
        visible = true,
        alpha = 255,
        ignoreTrack = true,
        level = 0,
        w = 0.80,
        h = 0.60,
        point = { kind = "abs", anchor = ANCHOR.BOTTOM_LEFT, x = 0.0, y = 0.0 },
        events = {},
        isNative = true,
        creationOrder = 0,
    }
    w.rootFrame = gameUI
    w.framesById[-1] = lowerLevelUI
    w.framesById[0] = gameUI
    w.childrenByParent[-1] = {}
    w.childrenByParent[0] = {}

    local function registerChild(parentId, frame)
        local list = w.childrenByParent[parentId]
        if not list then
            list = {}
            w.childrenByParent[parentId] = list
        end
        list[#list + 1] = frame
    end

    local function newFrame(tag, name, parent, wVal, hVal, isNative)
        local pid = (type(parent) == "table" and parent.id ~= nil) and parent.id or 0
        local id = w.nextFrameId
        w.nextFrameId = id + 1
        local f = {
            id = id,
            name = tostring(name or ("frame_" .. id)),
            parentId = pid,
            tag = tag,
            visible = true,
            alpha = 255,
            ignoreTrack = (tag == "TEXT"),
            level = 0,
            w = tonumber(wVal) or 0.04,
            h = tonumber(hVal) or 0.04,
            origW = tonumber(wVal) or 0.04,
            origH = tonumber(hVal) or 0.04,
            point = { kind = "abs", anchor = ANCHOR.BOTTOM_LEFT, x = 0.0, y = 0.0 },
            texture = nil,
            text = nil,
            fontSize = nil,
            align = nil,
            events = {},
            isNative = isNative == true,
            creationOrder = id,
            sourceTag = isNative and "native:war3" or captureSourceTag(),
        }
        w.framesById[id] = f
        if not isNative then
            w.framesByName[f.name] = f
        end
        registerChild(pid, f)
        return f
    end

    -- Build War3 1.27a authentic native OriginFrame hierarchy (for reference overlay + PanelHeroStatus probing)
    local function buildNativeFrames()
        local function mkNative(key, displayName, x, y, fw, fh, parent)
            local f = newFrame("SIMPLE", displayName, parent or gameUI, fw, fh, true)
            f.nativeKey = key
            f.point = { kind = "abs", anchor = ANCHOR.BOTTOM_LEFT, x = x, y = y }
            w.nativeFrames[key] = f
            w.simpleFramesByName[displayName] = f
            return f
        end

        mkNative("top_bar", "ResourceBarFrame", 0.000, 0.576, 0.800, 0.024)
        mkNative("minimap", "Minimap", 0.010, 0.006, 0.140, 0.140)
        local detail = mkNative("unit_detail", "SimpleInfoPanelUnitDetail", 0.196, 0.000, 0.314, 0.145)
        mkNative("portrait", "Portrait", 0.200, 0.018, 0.060, 0.088, detail)
        mkNative("inventory", "InventoryCoverFrame", 0.514, 0.000, 0.086, 0.146)
        mkNative("command_bar", "CommandBarFrame", 0.604, 0.000, 0.192, 0.154)

        -- Native 6-slot inventory buttons under unit_detail so PanelHeroStatus.detectDockWidth() works authentically
        w.inventoryButtons = {}
        for slot = 0, 5 do
            local col = slot % 2
            local row = math.floor(slot / 2)
            local bx = 0.514 + col * 0.043
            local by = 0.100 - row * 0.044
            local btn = newFrame("SIMPLE", "InventoryButton_" .. slot, detail, 0.038, 0.038, true)
            btn.point = { kind = "abs", anchor = ANCHOR.BOTTOM_LEFT, x = bx, y = by }
            w.inventoryButtons[slot] = btn
        end

        -- Native 4x3 command bar buttons (for future Stage 2 HUD hooks)
        w.commandButtons = {}
        for row = 0, 2 do
            w.commandButtons[row] = {}
            for col = 0, 3 do
                local bx = 0.608 + col * 0.046
                local by = 0.106 - row * 0.048
                local btn = newFrame("SIMPLE", "CommandButton_" .. row .. "_" .. col, gameUI, 0.040, 0.040, true)
                btn.point = { kind = "abs", anchor = ANCHOR.BOTTOM_LEFT, x = bx, y = by }
                w.commandButtons[row][col] = btn
            end
        end

        -- SimpleFrame names that PanelHeroStatus hides/restores
        local simpleHideNames = {
            "SimpleNameValue", "SimpleClassValue",
            "SimpleHeroLevelBar", "SimpleHpBarConsole", "SimpleManaBarConsole",
            "SimpleInfoPanelIconDamage", "SimpleInfoPanelIconArmor",
            "SimpleInfoPanelIconHero", "SimpleInfoPanelIconRank", "SimpleInfoPanelIconAlly",
            "SimpleInfoPanelIconFood", "SimpleInfoPanelIconGold",
        }
        for i = 1, #simpleHideNames do
            local sf = newFrame("SIMPLE", simpleHideNames[i], detail, 0.06, 0.015, true)
            sf.point = { kind = "abs", anchor = ANCHOR.BOTTOM_LEFT, x = 0.270, y = 0.060 }
            w.simpleFramesByName[simpleHideNames[i]] = sf
        end
    end

    buildNativeFrames()

    -- Geometry Resolver (with override propagation + UiKit _fill auto-inset sync)
    local function resolveFrameRects()
        local rects = {}
        local resolving = {}

        local function getOverride(f)
            if f.isNative then return nil end
            return w.overrides[f.name]
        end

        local function compute(f)
            if not f then
                return { x = 0, y = 0, w = 0.80, h = 0.60 }
            end
            if rects[f.id] then
                return rects[f.id]
            end
            if resolving[f.id] then
                return { x = 0, y = 0, w = f.w or 0, h = f.h or 0 }
            end
            resolving[f.id] = true

            if f.id == 0 or f.id == -1 then
                local r = { x = 0.0, y = 0.0, w = 0.80, h = 0.60 }
                rects[f.id] = r
                resolving[f.id] = nil
                return r
            end

            local ov = getOverride(f)
            local fw = (ov and ov.w ~= nil) and tonumber(ov.w) or (f.w or 0)
            local fh = (ov and ov.h ~= nil) and tonumber(ov.h) or (f.h or 0)

            -- Auto-sync UiKit CreateBox inner _fill backdrop when parent box is resized via override
            if (not ov or (ov.w == nil and ov.h == nil)) and f.parentId and f.parentId > 0 then
                local pf = w.framesById[f.parentId]
                if pf and f.name == (pf.name .. "_fill") then
                    local pov = getOverride(pf)
                    if pov and (pov.w ~= nil or pov.h ~= nil) then
                        local insetW = math.max(0, (pf.w or 0) - (f.w or 0))
                        local insetH = math.max(0, (pf.h or 0) - (f.h or 0))
                        local pr = compute(pf)
                        fw = math.max(0.002, pr.w - insetW)
                        fh = math.max(0.002, pr.h - insetH)
                    end
                end
            end

            local left, bottom
            if ov and ov.x ~= nil and ov.y ~= nil then
                left = tonumber(ov.x)
                bottom = tonumber(ov.y)
            elseif f.boundUnit ~= nil then
                -- 沙箱模拟头顶血条实时挂接位置（槽位 1 居中主英雄，其余槽位分散在竞技场周边）
                local idx = tonumber(tostring(f.name):match("(%d+)$")) or 1
                local anchors = {
                    [1] = { x = 0.400, y = 0.340 },
                    [2] = { x = 0.280, y = 0.360 },
                    [3] = { x = 0.520, y = 0.360 },
                    [4] = { x = 0.280, y = 0.255 },
                    [5] = { x = 0.520, y = 0.255 },
                }
                local a = anchors[idx] or { x = 0.400, y = 0.340 }
                local ox = f.bindOffset and f.bindOffset.sx or 0
                local oy = f.bindOffset and f.bindOffset.sy or 0
                left = (a.x + ox) - fw * 0.5
                bottom = (a.y + oy)
            else
                local pt = f.point or { kind = "abs", anchor = ANCHOR.BOTTOM_LEFT, x = 0, y = 0 }
                if pt.kind == "all" then
                    local rf = w.framesById[pt.relId or f.parentId or 0]
                    local rr = compute(rf)
                    left, bottom, fw, fh = rr.x, rr.y, rr.w, rr.h
                elseif pt.kind == "rel" then
                    local rf = w.framesById[pt.relId or f.parentId or 0]
                    local rr = compute(rf)
                    local af = ANCHOR_FACTORS[pt.anchor or ANCHOR.CENTER] or { 0.5, 0.5 }
                    local raf = ANCHOR_FACTORS[pt.relAnchor or ANCHOR.CENTER] or { 0.5, 0.5 }
                    local rx = rr.x + raf[1] * rr.w + (pt.ox or 0)
                    local ry = rr.y + raf[2] * rr.h + (pt.oy or 0)
                    left = rx - af[1] * fw
                    bottom = ry - af[2] * fh
                else
                    local af = ANCHOR_FACTORS[pt.anchor or ANCHOR.BOTTOM_LEFT] or { 0.0, 0.0 }
                    left = (pt.x or 0) - af[1] * fw
                    bottom = (pt.y or 0) - af[2] * fh
                end
            end

            local r = { x = left, y = bottom, w = fw, h = fh }
            rects[f.id] = r
            resolving[f.id] = nil
            return r
        end

        for id, f in pairs(w.framesById) do
            compute(f)
        end
        return rects
    end

    -- ========================================================================
    -- Mock japi + Bridge.UI
    -- ========================================================================

    local japi = {}

    function japi.DzGetGameUI()
        return gameUI
    end

    function japi.DzCreateFrameByTagName(tag, name, parent, template, id)
        return newFrame(tostring(tag or "BACKDROP"), name, parent, 0.04, 0.04, false)
    end

    function japi.DzFrameSetSize(frame, fw, fh)
        if type(frame) == "table" then
            frame.w = tonumber(fw) or frame.w
            frame.h = tonumber(fh) or frame.h
        end
    end

    function japi.DzFrameSetAllPoints(frame, relFrame)
        if type(frame) == "table" and type(relFrame) == "table" then
            frame.point = { kind = "all", relId = relFrame.id }
        end
    end

    function japi.DzFrameClearAllPoints(frame)
        -- kept as no-op before next point assignment
    end

    function japi.DzFrameSetAbsolutePoint(frame, anchor, x, y)
        if type(frame) == "table" then
            frame.point = { kind = "abs", anchor = anchor, x = tonumber(x) or 0, y = tonumber(y) or 0 }
        end
    end

    function japi.DzFrameSetPoint(frame, anchor, relFrame, relAnchor, ox, oy)
        if type(frame) == "table" and type(relFrame) == "table" then
            frame.point = {
                kind = "rel",
                anchor = anchor,
                relId = relFrame.id,
                relAnchor = relAnchor,
                ox = tonumber(ox) or 0,
                oy = tonumber(oy) or 0,
            }
        end
    end

    function japi.DzFrameShow(frame, show)
        if type(frame) == "table" then
            frame.visible = (show == true)
        end
    end

    function japi.DzFrameSetAlpha(frame, alpha)
        if type(frame) == "table" then
            frame.alpha = math.floor(clamp(tonumber(alpha) or 255, 0, 255))
        end
    end

    function japi.DzFrameSetTexture(frame, tex, tile)
        if type(frame) == "table" then
            frame.texture = tex
            frame.tile = tile or 0
        end
    end

    function japi.DzFrameSetText(frame, text)
        if type(frame) == "table" then
            frame.text = tostring(text or "")
        end
    end

    function japi.DzFrameSetFont(frame, font, size, flags)
        if type(frame) == "table" then
            frame.font = font
            frame.fontSize = tonumber(size) or frame.fontSize
        end
    end

    function japi.DzFrameSetTextAlignment(frame, align)
        if type(frame) == "table" then
            frame.align = align
        end
    end

    function japi.DzFrameSetIgnoreTrackEvents(frame, ignore)
        if type(frame) == "table" then
            frame.ignoreTrack = (ignore ~= false)
        end
    end

    function japi.DzFrameSetLevel(frame, level)
        if type(frame) == "table" then
            frame.level = tonumber(level) or 0
        end
    end

    function japi.DzFrameSetVertexColor(frame, color)
        if type(frame) == "table" then
            frame.vertexColor = color
        end
    end

    function japi.DzFrameGetCommandBarButton(row, col)
        return w.commandButtons[row] and w.commandButtons[row][col] or nil
    end

    function japi.DzFrameGetItemBarButton(slot)
        return w.inventoryButtons[slot]
    end

    function japi.DzFrameGetMinimap()
        return w.nativeFrames.minimap
    end

    function japi.DzFrameGetPortrait()
        return w.nativeFrames.portrait
    end

    function japi.DzFrameHideInterface()
        w.nativeInterfaceHidden = true
        if w.nativeFrames.top_bar then w.nativeFrames.top_bar.visible = false end
        if w.nativeFrames.unit_detail then w.nativeFrames.unit_detail.visible = false end
        if w.nativeFrames.portrait then w.nativeFrames.portrait.visible = false end
        if w.nativeFrames.inventory then w.nativeFrames.inventory.visible = false end
        if w.nativeFrames.command_bar then w.nativeFrames.command_bar.visible = false end
        return true
    end

    function japi.DzFrameEditBlackBorders(top, bot)
        return true
    end

    function japi.DzFrameGetHeroBarButton(idx)
        return nil
    end

    function japi.DzFrameGetTooltip()
        return nil
    end

    function japi.DzFrameGetUnitMessage()
        return nil
    end

    function japi.DzFrameGetChatMessage()
        return nil
    end

    function japi.DzFrameGetLowerLevelFrame()
        return lowerLevelUI
    end

    function japi.DzFrameBindWidget(frame, unit, wx, wy, wz, sx, sy, fogVis, unitVis, deadVis)
        if type(frame) == "table" then
            frame.boundUnit = unit
            frame.bindOffset = { wx = wx or 0, wy = wy or 0, wz = wz or 0, sx = sx or 0, sy = sy or 0 }
        end
        return true
    end

    function japi.DzFrameUnBind(frame)
        if type(frame) == "table" then
            frame.boundUnit = nil
            frame.bindOffset = nil
        end
    end

    function japi.DzFrameBindAddHideRect(frame, l, b, r, t, rw, rh)
        if type(frame) == "table" then
            frame.hideRect = { l, b, r, t, rw, rh }
        end
    end

    function japi.DzSetUnitPreselectUIVisible(u, vis)
        if type(u) == "table" then
            u.preselectVisible = (vis == true)
        end
    end

    local UI = {
        Anchor = ANCHOR,
        Event = EVENT,
        Align = ALIGN,
        DEFAULT_FONT = [[Fonts\dfst-m3u.ttf]],
    }

    function UI.isAvailable() return true end
    function UI.isWindowActive() return true end
    function UI.getGameUI() return gameUI end
    function UI.getMouseTerrainXY() return 0, 0 end

    function UI.setAbsPos(frame, anchor, x, y)
        japi.DzFrameSetAbsolutePoint(frame, anchor, x, y)
    end

    function UI.setRelPos(frame, anchor, relFrame, relAnchor, ox, oy)
        japi.DzFrameSetPoint(frame, anchor, relFrame, relAnchor, ox, oy)
    end

    function UI.setVisible(frame, show)
        japi.DzFrameShow(frame, show)
    end

    function UI.setAlpha(frame, alpha)
        japi.DzFrameSetAlpha(frame, alpha)
    end

    function UI.setTexture(frame, tex, tile)
        japi.DzFrameSetTexture(frame, tex, tile)
    end

    function UI.setText(frame, text)
        japi.DzFrameSetText(frame, text)
    end

    function UI.setSize(frame, fw, fh)
        japi.DzFrameSetSize(frame, fw, fh)
    end

    function UI.setIgnoreTrackEvents(frame, ignore)
        japi.DzFrameSetIgnoreTrackEvents(frame, ignore)
    end

    function UI.addTextShadow(frame, ox, oy)
        if type(frame) == "table" then
            frame.textShadow = true
        end
    end

    function UI.onEvent(frame, eventId, fn)
        if type(frame) == "table" then
            frame.events[eventId] = fn
        end
    end

    function UI.destroy(frame)
        if type(frame) == "table" and frame.id then
            frame.visible = false
            frame.destroyed = true
        end
    end

    function UI.createBackdrop(name, parent, texture, fw, fh)
        local f = newFrame("BACKDROP", name, parent or gameUI, fw, fh, false)
        if texture ~= nil and texture ~= "" then
            f.texture = texture
        end
        return f
    end

    function UI.createText(name, parent, text, fontSize, align, fw, fh)
        local f = newFrame("TEXT", name, parent or gameUI, fw, fh, false)
        f.text = tostring(text or "")
        f.fontSize = tonumber(fontSize) or 0.0115
        f.align = align or ALIGN.LEFT
        f.ignoreTrack = true
        f.textShadow = true
        return f
    end

    function UI.createActionButton(opts)
        local bw = opts.w or 0.116
        local bh = opts.h or 0.032
        local borderNorm = [[ui\border_slate.blp]]
        local borderHover = [[ui\border_gold.blp]]
        local fillNorm = [[ui\fill_slate.blp]]
        local fillHover = [[ui\fill_slate_hover.blp]]
        local inset = 0.0012

        local root = UI.createBackdrop(opts.name, opts.parent, borderNorm, bw, bh)
        UI.setAlpha(root, 255)

        local fill = UI.createBackdrop(opts.name .. "_fill", root, fillNorm,
            math.max(0.01, bw - inset * 2), math.max(0.01, bh - inset * 2))
        UI.setRelPos(fill, ANCHOR.CENTER, root, ANCHOR.CENTER, 0, 0)
        UI.setIgnoreTrackEvents(fill, true)

        local iconSize = math.min(0.023, bh - 0.007)
        local icon = UI.createBackdrop(opts.name .. "_icon", root, opts.icon, iconSize, iconSize)
        UI.setRelPos(icon, ANCHOR.LEFT, root, ANCHOR.LEFT, 0.004, 0)
        UI.setIgnoreTrackEvents(icon, true)

        local textW = math.max(0.04, bw - iconSize - 0.011)
        local titleText = UI.createText(opts.name .. "_title", root, opts.title or "",
            0.0116, ALIGN.LEFT, textW, bh * 0.50)
        UI.setRelPos(titleText, ANCHOR.TOP_LEFT, root, ANCHOR.TOP_LEFT, iconSize + 0.007, -0.0025)

        local subText = UI.createText(opts.name .. "_sub", root, opts.subTitle or "",
            0.0104, ALIGN.LEFT, textW, bh * 0.45)
        UI.setRelPos(subText, ANCHOR.BOTTOM_LEFT, root, ANCHOR.BOTTOM_LEFT, iconSize + 0.007, 0.0025)

        local btn = japi.DzCreateFrameByTagName("BUTTON", opts.name .. "_btn", root, "", 0)
        japi.DzFrameSetSize(btn, bw, bh)
        japi.DzFrameSetAllPoints(btn, root)
        UI.onEvent(btn, EVENT.CLICK, function()
            if type(opts.onClick) == "function" then opts.onClick() end
        end)
        UI.onEvent(btn, EVENT.ENTER, function()
            UI.setTexture(root, borderHover)
            UI.setTexture(fill, fillHover)
            if type(opts.onEnter) == "function" then opts.onEnter() end
        end)
        UI.onEvent(btn, EVENT.LEAVE, function()
            UI.setTexture(root, borderNorm)
            UI.setTexture(fill, fillNorm)
            if type(opts.onLeave) == "function" then opts.onLeave() end
        end)

        return {
            root = root,
            fill = fill,
            btn = btn,
            icon = icon,
            titleText = titleText,
            subText = subText,
            highlight = fill,
            setTitle = function(t) UI.setText(titleText, t) end,
            setSubText = function(t) UI.setText(subText, t) end,
            setEnabledStyle = function(enabled)
                UI.setAlpha(root, enabled and 255 or 165)
                UI.setAlpha(fill, enabled and 255 or 175)
                UI.setAlpha(icon, enabled and 255 or 145)
            end,
            setVisible = function(show) UI.setVisible(root, show) end,
        }
    end

    function UI.findSimpleFrame(name, id)
        return w.simpleFramesByName[name]
    end

    function UI.findFrame(name, id)
        return w.framesByName[name] or w.simpleFramesByName[name]
    end

    function UI.setSimpleFrameVisible(frame, show)
        if type(frame) == "table" then
            frame.visible = (show == true)
        end
    end

    function UI.getInventoryBarButton(slot)
        return w.inventoryButtons[slot]
    end

    function UI.getMouseFocusFrame()
        return w.hoveredId and w.framesById[w.hoveredId] or nil
    end

    function UI.getPortrait()
        return w.nativeFrames.portrait
    end

    function UI.setPortraitVisible(show)
        if w.nativeFrames.portrait then
            w.nativeFrames.portrait.visible = (show == true)
        end
    end

    function UI.hideNativeInterface()
        return japi.DzFrameHideInterface()
    end

    function UI.isNativeInterfaceHidden()
        return w.nativeInterfaceHidden == true
    end

    function UI.getMinimap()
        return japi.DzFrameGetMinimap()
    end

    function UI.getCommandBarButton(row, col)
        return japi.DzFrameGetCommandBarButton(row, col)
    end

    function UI.getItemBarButton(slot)
        return japi.DzFrameGetItemBarButton(slot)
    end

    function UI.getHeroBarButton(idx)
        return japi.DzFrameGetHeroBarButton(idx)
    end

    function UI.getTooltip()
        return nil
    end

    function UI.getUnitMessage()
        return nil
    end

    function UI.getChatMessage()
        return nil
    end

    function UI.hasLowerLevelFrame()
        return true
    end

    function UI.getLowerLevelFrame()
        return lowerLevelUI
    end

    function UI.setFrameLevel(frame, level)
        japi.DzFrameSetLevel(frame, level)
    end

    function UI.repositionNativeFrame(frame, anchor, x, y, fw, fh)
        if type(frame) ~= "table" then return false end
        japi.DzFrameClearAllPoints(frame)
        japi.DzFrameSetAbsolutePoint(frame, anchor, x, y)
        if fw ~= nil and fh ~= nil then
            japi.DzFrameSetSize(frame, fw, fh)
        end
        japi.DzFrameShow(frame, true)
        return true
    end

    function UI.bindToUnit(frame, unit, wx, wy, wz, sx, sy, fogVis, unitVis, deadVis)
        return japi.DzFrameBindWidget(frame, unit, wx, wy, wz, sx, sy, fogVis, unitVis, deadVis)
    end

    function UI.unbindFrame(frame)
        japi.DzFrameUnBind(frame)
    end

    function UI.addBindHideRect(frame, l, b, r, t, rw, rh)
        japi.DzFrameBindAddHideRect(frame, l, b, r, t, rw, rh)
    end

    function UI.setTextAlignment(frame, align)
        japi.DzFrameSetTextAlignment(frame, align)
    end

    function UI.setFont(frame, fontPath, size, flags)
        japi.DzFrameSetFont(frame, fontPath or UI.DEFAULT_FONT, size, flags or 0)
    end

    function UI.getFrameParent(frame)
        if type(frame) == "table" and frame.parentId ~= nil then
            return w.framesById[frame.parentId]
        end
        return nil
    end

    function UI.getFrameName(frame)
        return type(frame) == "table" and frame.name or nil
    end

    function UI.getFrameChildCount(frame)
        if type(frame) ~= "table" then return 0 end
        local list = w.childrenByParent[frame.id]
        return list and #list or 0
    end

    function UI.getFrameChild(frame, idx)
        if type(frame) ~= "table" then return nil end
        local list = w.childrenByParent[frame.id]
        return list and list[idx + 1] or nil
    end

    function UI.getFrameRect(frame)
        if type(frame) ~= "table" then return nil end
        local rects = resolveFrameRects()
        local r = rects[frame.id]
        if not r then return nil end
        return {
            left = r.x,
            right = r.x + r.w,
            bottom = r.y,
            top = r.y + r.h,
            cx = r.x + r.w * 0.5,
            cy = r.y + r.h * 0.5,
            w = r.w,
            h = r.h,
        }
    end

    function UI.findChildrenByPattern(parent, pattern)
        local out = {}
        if type(parent) ~= "table" then return out end
        local list = w.childrenByParent[parent.id] or {}
        for i = 1, #list do
            local ch = list[i]
            if ch.name and string.find(ch.name, pattern, 1, true) then
                out[#out + 1] = ch
            end
        end
        return out
    end

    -- ========================================================================
    -- Full Mock bridge.engine_bridge
    -- ========================================================================

    local CONST = {
        UNIT_STATE_LIFE = 0,
        UNIT_STATE_MAX_LIFE = 1,
        UNIT_STATE_MANA = 2,
        UNIT_STATE_MAX_MANA = 3,
    }

    local Bridge = {
        DEBUG_MODE = true,
        DEBUG_RESOURCE_AUDIT = false,
        CONST = CONST,
        japi = japi,
        UI = UI,
        now = function() return w.simTime end,
        setMasterVolume = function(s) return s end,
        getMasterVolume = function() return 0.5 end,
        PreloadSound = noop,
        PlaySoundAt = noop,
        setAbilityCooldown = noop,
        setAbilityArt = noop,
        setAbilityTip = noop,
        setAbilityUberTip = noop,
        onUnitDamaged = function(u, fn)
            w.damageHandlers[#w.damageHandlers + 1] = { u = u, fn = fn }
        end,
        onUnitSelected = function(fn)
            w.selectHandlers[#w.selectHandlers + 1] = fn
        end,
        onUnitDeselected = function(fn)
            w.deselectHandlers[#w.deselectHandlers + 1] = fn
        end,
        Log = {
            info = noop,
            warn = noop,
            error = function(m) w.errors[#w.errors + 1] = tostring(m) end,
            errorHandle = function(err)
                w.errors[#w.errors + 1] = tostring(err)
                return err
            end,
        },
        Util = {
            safePairs = pairs,
            s2id = function(s) return s end,
            id2s = function(id) return tostring(id or "") end,
            clamp = clamp,
            colorText = function(hex, text)
                if hex == nil or hex == "" then
                    return tostring(text or "")
                end
                return "|cff" .. string.lower(tostring(hex)) .. tostring(text or "") .. "|r"
            end,
        },
        Random = {
            int = function(lo, hi) return math.random(lo, hi) end,
            real = function(lo, hi) return lo + math.random() * (hi - lo) end,
        },
        Player = {
            get = function(i) return i end,
            idOf = function(p) return p end,
            owner = function(u) return u and u.owner or 12 end,
            activeUsers = function()
                local copy = {}
                for i = 1, #w.humanPids do copy[i] = w.humanPids[i] end
                return copy
            end,
            forEachUser = function(fn)
                for i = 1, #w.humanPids do fn(w.humanPids[i], w.humanPids[i]) end
            end,
            localPlayer = function() return 0 end,
            localId = function() return 0 end,
            isLocal = function(p) return p == 0 end,
            isUser = function(p)
                for i = 1, #w.humanPids do
                    if w.humanPids[i] == p then return true end
                end
                return false
            end,
            isComputer = function(p) return p >= 10 end,
            name = function(p) return w.playerNames[p] or ("玩家 " .. tostring((p or 0) + 1)) end,
            setName = function(p, n) w.playerNames[p] = n end,
            setAlliance = noop,
            msg = function(p, txt) w.chatLog[#w.chatLog + 1] = { p = p, text = tostring(txt or "") } end,
            broadcast = function(txt) w.chatLog[#w.chatLog + 1] = { p = -1, text = tostring(txt or "") } end,
            revealMapFor = noop,
            setCameraBounds = noop,
            panCamera = noop,
            setCameraDistance = noop,
            selectUnit = function(p, u)
                if p == 0 then
                    w.selectedUnit = u
                    for i = 1, #w.selectHandlers do
                        pcall(w.selectHandlers[i], u, 0)
                    end
                end
            end,
            setState = noop,
            shakeAll = noop,
            getGold = function(p) return w.goldByPid[p] or 0 end,
            addGold = function(p, d) w.goldByPid[p] = (w.goldByPid[p] or 0) + (d or 0) end,
        },
        Unit = {
            create = function(p, id, x, y)
                w.nextHid = w.nextHid + 1
                local isHero = type(id) == "string" and id:match("^%u") ~= nil
                return {
                    hid = w.nextHid,
                    owner = p,
                    id = id,
                    name = tostring(id),
                    hp = isHero and 1200 or 800,
                    maxHp = isHero and 1200 or 800,
                    mp = isHero and 420 or 100,
                    maxMp = isHero and 500 or 100,
                    dmg = isHero and 85 or 35,
                    armor = isHero and 12 or 4,
                    spd = 320,
                    atkInterval = 1.40,
                    atkSpeed = 0,
                    level = 1,
                    x = x or 0,
                    y = y or 0,
                    str = 28,
                    agi = 24,
                    int = 22,
                    abilities = {},
                }
            end,
            remove = function(u) if u then u.hp = 0 end end,
            handleId = function(u) return u and u.hid or 0 end,
            typeId = function(u) return u and u.id or "" end,
            name = function(u) return u and (u.name or tostring(u.id)) or "" end,
            isHero = function(u) return u ~= nil and type(u.id) == "string" and u.id:match("^%u") ~= nil end,
            isStructure = function() return false end,
            isAlive = function(u) return u ~= nil and (u.hp or 0) > 0 end,
            isEnemy = function(u, p) return u ~= nil and u.owner ~= p and (u.owner >= 10 or p >= 10) end,
            isSelected = function(u, p) return u ~= nil and p == 0 and w.selectedUnit == u end,
            getXY = function(u) return u and u.x or 0, u and u.y or 0 end,
            setXY = function(u, x, y) if u then u.x = x; u.y = y end end,
            setXYKeepOrder = function(u, x, y) if u then u.x = x; u.y = y end end,
            getFacing = function() return 0 end,
            setFacing = noop,
            getHp = function(u) return u and u.hp or 0 end,
            getMaxHp = function(u) return u and u.maxHp or 1 end,
            setHp = function(u, hp) if u then u.hp = clamp(hp or 0, 0, u.maxHp or 1) end end,
            setMaxHp = function(u, mh, fill)
                if not u then return end
                u.maxHp = math.max(1, mh or 1)
                if fill then u.hp = u.maxHp else u.hp = math.min(u.hp or u.maxHp, u.maxHp) end
            end,
            reviveHero = function(u, x, y)
                if not u then return end
                u.x, u.y = x or u.x, y or u.y
                u.hp = math.floor((u.maxHp or 100) * 0.65)
            end,
            getState = function(u, st)
                if not u then return 0 end
                if st == CONST.UNIT_STATE_MANA then return u.mp or 0 end
                if st == CONST.UNIT_STATE_MAX_MANA then return u.maxMp or 0 end
                if st == CONST.UNIT_STATE_LIFE then return u.hp or 0 end
                if st == CONST.UNIT_STATE_MAX_LIFE then return u.maxHp or 0 end
                return u.dmg or 0
            end,
            setState = function(u, st, v)
                if not u then return end
                if st == CONST.UNIT_STATE_MANA then u.mp = v
                elseif st == CONST.UNIT_STATE_MAX_MANA then u.maxMp = v
                elseif st == CONST.UNIT_STATE_LIFE then u.hp = v
                elseif st == CONST.UNIT_STATE_MAX_LIFE then u.maxHp = v
                end
            end,
            baseDamageState = function() return 99 end,
            getBaseDamage = function(u) return u and u.dmg or 0 end,
            setBaseDamage = function(u, d) if u then u.dmg = d or 0 end end,
            getArmor = function(u) return u and u.armor or 0 end,
            setArmor = function(u, a) if u then u.armor = a or 0 end end,
            getAttackInterval = function(u) return u and u.atkInterval or 1.40 end,
            setAttackInterval = function(u, iv) if u then u.atkInterval = iv end end,
            getAttackSpeed = function(u) return u and u.atkSpeed or 0 end,
            setAttackSpeed = function(u, sp) if u then u.atkSpeed = sp end end,
            unlockAttackSpeedLimit = noop,
            setPreselectUIVisible = function(u, v) if u then u.preselectVisible = (v == true) end end,
            setEventDamage = function() return false end,
            damageTrue = function(src, tgt, amt)
                if tgt and (tgt.hp or 0) > 0 then
                    tgt.hp = math.max(0, tgt.hp - (amt or 0))
                    if tgt.hp == 0 then
                        for i = 1, #w.deaths do
                            pcall(w.deaths[i], tgt, src)
                        end
                    end
                end
            end,
            getMoveSpeed = function(u) return u and u.spd or 300 end,
            setMoveSpeed = function(u, s) if u then u.spd = s or 300 end end,
            getLevel = function(u) return u and (u.level or 1) or 1 end,
            addAbility = function(u, a) if u then u.abilities[a] = true end end,
            removeAbility = function(u, a) if u then u.abilities[a] = nil end end,
            resetAbilityCooldown = noop,
            issueMove = function(u, x, y) if u then u.x, u.y = x, y end end,
            issueAttackTarget = noop,
            isPaused = function(u) return u and u.paused == true end,
            setPaused = function(u, flag) if u then u.paused = flag end end,
            setInvulnerable = noop,
            setVertexColor = noop,
            setScale = noop,
            setAnimation = noop,
            damage = function(src, tgt, amt)
                if tgt and (tgt.hp or 0) > 0 then
                    tgt.hp = math.max(0, tgt.hp - (amt or 0))
                    if tgt.hp == 0 then
                        for i = 1, #w.deaths do
                            pcall(w.deaths[i], tgt, src)
                        end
                    end
                end
            end,
        },
        Hero = {
            getAttr = function(u, k) return u and (u[k] or 10) or 10 end,
            setAttr = function(u, k, v) if u then u[k] = v end end,
            getStr = function(u) return u and u.str or 10 end,
            getAgi = function(u) return u and u.agi or 10 end,
            getInt = function(u) return u and u.int or 10 end,
            setStr = function(u, v) if u then u.str = v end end,
            setAgi = function(u, v) if u then u.agi = v end end,
            setInt = function(u, v) if u then u.int = v end end,
            getLevel = function(u) return u and (u.level or 1) or 1 end,
            setLevel = function(u, lv) if u then u.level = math.max(1, math.floor(lv or 1)) end end,
            learnSkill = noop,
        },
        Archive = {
            isServerAvailable = function() return false end,
            isLocalFallbackAllowed = function() return true end,
            loadServer = function() return nil end,
            saveServer = function() return false end,
            loadLocalFile = function() return nil end,
            saveLocalFile = function() return true end,
        },
        Event = {
            onUnitDeath = function(fn) w.deaths[#w.deaths + 1] = fn end,
            onSpellEffect = function(_, fn) w.spellHandlers[#w.spellHandlers + 1] = fn end,
            onTargetOrder = function(fn) w.orderHandlers[#w.orderHandlers + 1] = fn end,
            onChat = function(prefix, exact, fn)
                w.chatHandlers[#w.chatHandlers + 1] = { prefix = prefix, exact = exact == true, fn = fn }
            end,
            onEsc = function(fn) w.escHandlers[#w.escHandlers + 1] = fn end,
            onKeyDown = function(vk, fn) w.keyHandlers[vk] = fn end,
            emit = noop,
        },
        Sync = {
            on = function(tag, fn) w.syncHandlers[tag] = fn end,
            send = function(tag, payload)
                local fn = w.syncHandlers[tag]
                if fn then
                    local ok, err = xpcall(function() fn(0, payload) end, debug.traceback)
                    if not ok then
                        w.errors[#w.errors + 1] = "Sync[" .. tostring(tag) .. "]: " .. tostring(err)
                    end
                end
            end,
        },
        Effect = {
            create = function(model, x, y, opts2) return { model = model, x = x, y = y, opts = opts2 } end,
            move = noop,
            setYaw = noop,
            setScale = noop,
            getTerrainZ = function() return 0 end,
            destroy = noop,
            attach = function() return {} end,
            burst = noop,
            timed = noop,
            floatText = noop,
            staticLabel = function() return { label = true } end,
            destroyLabel = noop,
        },
        Timer = {
            every = function(dt, fn)
                local h = { dt = dt or 0.1, acc = 0, fn = fn, cancelled = false }
                h.cancel = function() h.cancelled = true end
                w.everyTimers[#w.everyTimers + 1] = h
                return h
            end,
            after = function(dt, fn)
                local h = { rem = dt or 0.1, fn = fn, cancelled = false, fired = false }
                h.cancel = function() h.cancelled = true end
                w.afterTimers[#w.afterTimers + 1] = h
                return h
            end,
        },
        Item = {
            addById = noop,
            inventorySize = function() return 6 end,
            inSlot = function() return nil end,
            typeId = function() return "" end,
            createAt = function() return {} end,
            removeFromSlot = noop,
            destroy = noop,
            handleId = function() return 0 end,
            getXY = function() return 0, 0 end,
            isOwned = function() return false end,
            isAlive = function() return false end,
            enumInRange = function() return {} end,
        },
        Stock = { add = noop },
        Building = { setResourceAmount = noop },
        Board = {
            create = function() return {} end,
            setTitle = noop,
            setRowCount = noop,
            setColCount = noop,
            setItem = noop,
            show = noop,
        },
    }

    local env = setmetatable({}, { __index = _G })
    function w.load(name)
        if w.modules[name] == nil then
            local path = assert(package.searchpath(name, "scripts/?.lua;scripts/?/init.lua"), "missing module: " .. name)
            w.modules[name] = assert(loadfile(path, "t", env))(name) or true
        end
        return w.modules[name]
    end
    env.require = w.load
    w.modules["bridge.engine_bridge"] = Bridge
    w.Bridge = Bridge

    function w.stepTimers(dt)
        dt = tonumber(dt) or 0.2
        w.simTime = w.simTime + dt
        for i = 1, #w.afterTimers do
            local t = w.afterTimers[i]
            if not t.cancelled and not t.fired then
                t.rem = t.rem - dt
                if t.rem <= 0 then
                    t.fired = true
                    local ok, err = xpcall(t.fn, debug.traceback)
                    if not ok then w.errors[#w.errors + 1] = tostring(err) end
                end
            end
        end
        for i = 1, #w.everyTimers do
            local t = w.everyTimers[i]
            if not t.cancelled then
                t.acc = t.acc + dt
                if t.acc >= t.dt then
                    t.acc = 0
                    local ok, err = xpcall(t.fn, debug.traceback)
                    if not ok then w.errors[#w.errors + 1] = tostring(err) end
                end
            end
        end
    end

    function w.snapshot()
        local rects = resolveFrameRects()

        local nativeOrder = { "top_bar", "minimap", "unit_detail", "portrait", "inventory", "command_bar" }
        local nativeOut = {}
        for i = 1, #nativeOrder do
            local key = nativeOrder[i]
            local nf = w.nativeFrames[key]
            if nf then
                local r = rects[nf.id] or { x = 0, y = 0, w = 0, h = 0 }
                nativeOut[#nativeOut + 1] = {
                    id = key,
                    name = nf.name,
                    kind = key,
                    rect = { x = r.x, y = r.y, w = r.w, h = r.h },
                    visible = nf.visible == true,
                }
            end
        end

        local Mode = w.modules["modes.astral_spire"]
        local Balance = w.modules["config.spire_balance_cfg"]
        local st = Mode and Mode.getState and Mode.getState() or {}
        local phase = Mode and Mode.procedure and Mode.procedure:current() or "hub"
        local inCombatHud = (st.floor or 0) > 0 and phase ~= "hub"
        local activeHid = (st.heroChoices and st.heroChoices[0]) or w.heroId or "H001"
        local hcfgActive = Balance and Balance.heroes and Balance.heroes[activeHid] or nil

        -- Export repositioned 6 inventory slots & 12 command bar slots (with real hero Q/W/E/R skill icons!)
        local invKeys = { "7", "8", "4", "5", "1", "2" }
        for slot = 0, 5 do
            local ib = w.inventoryButtons[slot]
            if ib then
                local r = rects[ib.id] or { x = 0, y = 0, w = ib.w or 0.036, h = ib.h or 0.036 }
                nativeOut[#nativeOut + 1] = {
                    id = "inv_btn_" .. slot,
                    name = ib.name,
                    kind = "inventory_slot",
                    hotkey = invKeys[slot + 1] or "",
                    rect = { x = r.x, y = r.y, w = r.w, h = r.h },
                    visible = (ib.visible == true) and inCombatHud,
                }
            end
        end

        local cmdHotkeys = {
            [0] = { "A", "S", "H", "M" },
            [1] = { "Z", "X", "C", "V" },
            [2] = { "Q", "W", "E", "R" },
        }
        local cmdDefaultIcons = {
            [0] = {
                [[common\icons\BTNCommonLongsword.blp]],
                [[common\icons\BTNCommonTowerShield.blp]],
                [[common\icons\BTNCommonIronHelm.blp]],
                [[common\icons\BTNCommonLeatherBoots.blp]],
            },
            [1] = {
                [[common\icons\BTNCommonShadowCloak.blp]],
                [[common\icons\BTNCommonHealthPotion.blp]],
                nil,
                nil,
            },
            [2] = {
                hcfgActive and hcfgActive.skills and hcfgActive.skills.q and hcfgActive.skills.q.icon or nil,
                hcfgActive and hcfgActive.skills and hcfgActive.skills.w and hcfgActive.skills.w.icon or nil,
                hcfgActive and hcfgActive.skills and hcfgActive.skills.e and hcfgActive.skills.e.icon or nil,
                hcfgActive and hcfgActive.skills and hcfgActive.skills.r and hcfgActive.skills.r.icon or nil,
            },
        }
        for row = 0, 2 do
            for col = 0, 3 do
                local cb = w.commandButtons[row] and w.commandButtons[row][col]
                if cb then
                    local r = rects[cb.id] or { x = 0, y = 0, w = cb.w or 0.036, h = cb.h or 0.036 }
                    nativeOut[#nativeOut + 1] = {
                        id = string.format("cmd_btn_%d_%d", row, col),
                        name = cb.name,
                        kind = "command_slot",
                        hotkey = cmdHotkeys[row][col + 1] or "",
                        icon = cmdDefaultIcons[row][col + 1],
                        rect = { x = r.x, y = r.y, w = r.w, h = r.h },
                        visible = (cb.visible == true) and inCombatHud,
                    }
                end
            end
        end

        -- Simulated native skill/item Tooltip safe corridor above inventory & command bar
        nativeOut[#nativeOut + 1] = {
            id = "tooltip_zone",
            name = "NativeSkillTooltip",
            kind = "tooltip_zone",
            rect = { x = 0.522, y = 0.156, w = 0.270, h = 0.122 },
            visible = inCombatHud,
        }

        local framesOut = {}
        local function walk(parentId, parentVis, parentAlpha, layerName)
            local list = w.childrenByParent[parentId]
            if not list then return end
            local sorted = {}
            for i = 1, #list do
                sorted[i] = list[i]
            end
            table.sort(sorted, function(a, b)
                if (a.level or 0) ~= (b.level or 0) then
                    return (a.level or 0) < (b.level or 0)
                end
                return (a.creationOrder or 0) < (b.creationOrder or 0)
            end)

            for i = 1, #sorted do
                local f = sorted[i]
                if not f.destroyed and not f.isNative then
                    local ov = w.overrides[f.name]
                    local localVis = (ov and ov.visible ~= nil) and (ov.visible == true) or (f.visible == true)
                    local effVis = parentVis and localVis
                    local localAlpha = (ov and ov.alpha ~= nil) and clamp(math.floor(ov.alpha), 0, 255) or (f.alpha or 255)
                    local effAlpha = math.floor(localAlpha * parentAlpha / 255 + 0.5)
                    local r = rects[f.id] or { x = 0, y = 0, w = f.w or 0, h = f.h or 0 }
                    local fSize = (ov and ov.fontSize ~= nil) and tonumber(ov.fontSize) or f.fontSize
                    local texVal = (ov and ov.texture ~= nil) and tostring(ov.texture) or f.texture
                    local txtVal = (ov and ov.text ~= nil) and tostring(ov.text) or f.text
                    local alignVal = (ov and ov.align ~= nil) and tonumber(ov.align) or f.align

                    framesOut[#framesOut + 1] = {
                        id = f.id,
                        name = f.name,
                        parentId = f.parentId,
                        layer = layerName,
                        tag = f.tag,
                        visible = localVis,
                        effectiveVisible = effVis,
                        alpha = localAlpha,
                        effectiveAlpha = effAlpha,
                        ignoreTrack = f.ignoreTrack == true,
                        level = f.level or 0,
                        rect = { x = r.x, y = r.y, w = r.w, h = r.h },
                        point = f.point,
                        texture = texVal,
                        text = txtVal,
                        fontSize = fSize,
                        font = f.font,
                        align = alignVal,
                        boundToUnit = (f.boundUnit ~= nil),
                        hasClick = f.events[EVENT.CLICK] ~= nil,
                        hasHover = (f.events[EVENT.ENTER] ~= nil or f.events[EVENT.LEAVE] ~= nil),
                        sourceTag = f.sourceTag or "",
                        overridden = ov ~= nil,
                    }
                    walk(f.id, effVis, effAlpha, layerName)
                end
            end
        end

        walk(-1, true, 255, "lower")
        walk(0, true, 255, "game")
        local heroList = {}
        if Balance and Balance.heroOrder and Balance.heroes then
            for i = 1, #Balance.heroOrder do
                local hid = Balance.heroOrder[i]
                local hc = Balance.heroes[hid]
                if hc then
                    heroList[#heroList + 1] = { id = hid, name = hc.name or hid }
                end
            end
        end

        return {
            ok = true,
            meta = {
                scene = w.scene,
                scenes = SCENE_LIST,
                heroes = heroList,
                floor = st.floor or 0,
                phase = phase,
                heroId = w.heroId,
                hoveredId = w.hoveredId,
                simTime = w.simTime,
                luaErrors = w.errors,
                chatCount = #w.chatLog,
                nativeInterfaceHidden = w.nativeInterfaceHidden == true,
            },
            nativeFrames = nativeOut,
            frames = framesOut,
        }
    end

    function w.dispatchClick(frameId)
        local f = w.framesById[tonumber(frameId) or -1]
        if not f or not f.events[EVENT.CLICK] then
            return false, "no click handler on frame " .. tostring(frameId)
        end
        local ok, err = xpcall(function() f.events[EVENT.CLICK](f) end, debug.traceback)
        if not ok then
            w.errors[#w.errors + 1] = "CLICK[" .. tostring(f.name) .. "]: " .. tostring(err)
        end
        local SpireUI = w.modules["ui.spire_ui"]
        if SpireUI and type(SpireUI.refresh) == "function" then
            pcall(SpireUI.refresh)
        end
        local PanelHeroStatus = w.modules["ui_core.panel_hero_status"]
        if PanelHeroStatus and type(PanelHeroStatus.refreshNow) == "function" then
            pcall(PanelHeroStatus.refreshNow)
        end
        local PanelOverheadBars = w.modules["ui_core.panel_overhead_bars"]
        if PanelOverheadBars and type(PanelOverheadBars.refreshNow) == "function" then
            pcall(PanelOverheadBars.refreshNow)
        end
        return true
    end

    function w.dispatchHover(frameId)
        local targetId = frameId ~= nil and tonumber(frameId) or nil
        if w.hoveredId == targetId then
            return true
        end
        if w.hoveredId ~= nil then
            local oldF = w.framesById[w.hoveredId]
            if oldF and oldF.events[EVENT.LEAVE] then
                local ok, err = xpcall(function() oldF.events[EVENT.LEAVE](oldF) end, debug.traceback)
                if not ok then w.errors[#w.errors + 1] = "LEAVE: " .. tostring(err) end
            end
        end
        w.hoveredId = targetId
        if targetId ~= nil then
            local newF = w.framesById[targetId]
            if newF and newF.events[EVENT.ENTER] then
                local ok, err = xpcall(function() newF.events[EVENT.ENTER](newF) end, debug.traceback)
                if not ok then w.errors[#w.errors + 1] = "ENTER: " .. tostring(err) end
            end
        end
        local PanelHeroStatus = w.modules["ui_core.panel_hero_status"]
        if PanelHeroStatus and type(PanelHeroStatus.refreshNow) == "function" then
            pcall(PanelHeroStatus.refreshNow)
        end
        return true
    end

    return w
end

-- ============================================================================
-- 12 Scene Seeders (driven through authentic game APIs)
-- ============================================================================

local function seedSampleBuffs(w, hero, count)
    local BuffManager = w.load("core.buff_manager")
    local defs = {
        { key = "studio_b1", name = "星穹剑意", kind = "buff", duration = 18, stacks = 3,
          icon = [[swordimmortal\icons\BTNSwordImmortalQ.blp]], tip = "剑气伤害 +24%" },
        { key = "studio_b2", name = "炎阳狂怒", kind = "buff", duration = 12, stacks = 2,
          icon = [[common\icons\BTNCommonSunAmulet.blp]], tip = "攻速 +30% / 暴击 +12%" },
        { key = "studio_b3", name = "星辉护盾", kind = "buff", duration = 9, stacks = 1,
          icon = [[astral\icons\BTNAstralE.blp]], tip = "吸收 640 点伤害" },
        { key = "studio_b4", name = "寒霜迟缓", kind = "debuff", duration = 5, stacks = 1,
          icon = [[common\icons\BTNCommonTowerShield.blp]], tip = "移动速度 -20%" },
        { key = "studio_b5", name = "雷霆印记", kind = "buff", duration = 14, stacks = 4,
          icon = [[common\icons\BTNCommonLongsword.blp]], tip = "连锁闪电触发率 +25%" },
        { key = "studio_b6", name = "鲜血沸腾", kind = "buff", duration = 11, stacks = 2,
          icon = [[common\icons\BTNCommonBattleAxe.blp]], tip = "生命偷取 +10%" },
        { key = "studio_b7", name = "奥术共鸣", kind = "buff", duration = 20, stacks = 5,
          icon = [[common\icons\BTNCommonArcaneStaff.blp]], tip = "技能增伤 +35%" },
        { key = "studio_b8", name = "虚空灼烧", kind = "debuff", duration = 7, stacks = 2,
          icon = [[common\icons\BTNCommonShadowCloak.blp]], tip = "每秒承受 35 点法术伤害" },
        { key = "studio_b9", name = "疾风步", kind = "buff", duration = 6, stacks = 1,
          icon = [[common\icons\BTNCommonLeatherBoots.blp]], tip = "移速 +40 / 闪避 +15%" },
        { key = "studio_b10", name = "龙血觉醒", kind = "buff", duration = 15, stacks = 1,
          icon = [[dragonknight\icons\DragonKnightDragonHud.blp]], tip = "护甲 +18 / 全属性 +12%" },
        { key = "studio_b11", name = "星冕辉光", kind = "buff", duration = 8, stacks = 3,
          icon = [[astral\icons\BTNAstralR.blp]], tip = "极光聚焦充能中" },
    }
    local visuals = {}
    for i = 1, #defs do
        local d = defs[i]
        visuals[d.key] = { name = d.name, kind = d.kind, icon = d.icon, tip = d.tip, managed = true }
    end
    BuffManager.setVfxProvider(function()
        return { visuals = visuals, caps = { total = 120, perKey = 40 } }
    end)
    local n = math.min(count or 4, #defs)
    for i = 1, n do
        local d = defs[i]
        for s = 1, (d.stacks or 1) do
            pcall(BuffManager.apply, hero, {
                key = d.key,
                duration = d.duration,
                maxStacks = 10,
            })
        end
    end
end

local function seedSampleEquip(w, pid)
    local SpireEquip = w.load("modules.spire_equip")
    SpireEquip.setLevel(pid, "weapon", 5)
    SpireEquip.setLevel(pid, "aspd_glove", 3)
    SpireEquip.setLevel(pid, "armor", 4)
    SpireEquip.setLevel(pid, "vamp_mask", 2)
    SpireEquip.setLevel(pid, "arcane_staff", 10)
    -- boots 保留 Lv.0（演示未购买态，且可供测试点击购买）
end

local function seedSamplePassives(w, pid, mode)
    local st = mode.getState()
    local Balance = w.load("config.spire_balance_cfg")
    st.evoStage[pid] = 2
    st.evoKills[pid] = 168
    st.resonance[pid].kills = 28
    st.resonance[pid].best = 52
    st.resonance[pid].expires = st.elapsedSec + 3
    st.nextEvoKills[pid] = Balance.getNextEvolutionKills(2)
    st.inheritedPassives[pid] = {
        { id = "evo_h008", heroId = "H008", name = Balance.heroes.H008.evoPassive.name, shortName = Balance.heroes.H008.evoPassive.shortName, icon = Balance.heroes.H008.icon, desc = Balance.heroes.H008.evoPassive.desc },
        { id = "evo_h007", heroId = "H007", name = Balance.heroes.H007.evoPassive.name, shortName = Balance.heroes.H007.evoPassive.shortName, icon = Balance.heroes.H007.icon, desc = Balance.heroes.H007.evoPassive.desc },
    }
end

local function startCombatBase(w, opts)
    opts = opts or {}
    local UiSync = w.load("core.ui_sync")
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local SpireSkills = w.load("modules.spire_skills")
    local SpireUI = w.load("ui.spire_ui")
    local PanelHeroStatus = w.load("ui_core.panel_hero_status")

    local heroId = opts.heroId or w.heroId or "H001"
    w.heroId = heroId
    -- Explicit post-clear combat preview. The lobby still exercises the real gate.
    if heroId == "H018" then w.load("core.archive").set(0, "clears", 1) end
    UiSync.request("spire_lobby_cfg", "hero=" .. heroId .. ";ai=H004;diff=" .. tostring(opts.diff or 2))
    UiSync.request("spire_start", "1")

    local st = Mode.getState()
    st.stardust[0] = opts.stardust or 460
    st.reviveTokens[0] = opts.reviveTokens or 2
    st.elapsedSec = opts.elapsedSec or 145

    if opts.seedPassives ~= false then
        seedSamplePassives(w, 0, Mode)
    end

    local hero = Entity.getHero(0)
    if hero then
        w.Bridge.Hero.setLevel(hero, opts.level or 6)
        pcall(SpireSkills.syncLevelTo, hero, opts.level or 6)
        pcall(SpireSkills.grantSkillPoints, hero, opts.skillPoints or 2)
        hero.hp = math.floor((hero.maxHp or 1200) * 0.82)
        hero.mp = math.floor((hero.maxMp or 500) * 0.74)
        w.Bridge.Player.selectUnit(0, hero)
    end

    if opts.seedEquip ~= false then
        seedSampleEquip(w, 0)
    end
    if opts.buffCount and opts.buffCount > 0 and hero then
        seedSampleBuffs(w, hero, opts.buffCount)
    end

    if opts.floor and opts.floor > 1 then
        st.floor = opts.floor
    end
    if opts.roomKind then
        st.currentRoomKind = opts.roomKind
        st.roomElapsed = 14
        st.eliteBountyLimit = 35
    end

    SpireUI.refresh()
    PanelHeroStatus.refreshNow()
    return Mode, SpireUI, PanelHeroStatus, hero
end

local function buildScene(sceneId, opts)
    opts = opts or {}
    local isCoop4 = (sceneId == "combat_coop4") or (sceneId == "lobby" and opts.coop4)
    local w = createWorld({
        scene = sceneId,
        heroId = opts.heroId or "H008",
        humanPids = isCoop4 and { 0, 1, 2, 3 } or { 0 },
        seed = opts.seed or 20260401,
    })

    -- Boot real game entry
    local okStart, errStart = xpcall(function()
        w.load("modules.main").start()
    end, debug.traceback)
    if not okStart then
        w.errors[#w.errors + 1] = "main.start: " .. tostring(errStart)
        return w
    end

    local SpireUI = w.load("ui.spire_ui")
    local UiPool = w.load("ui_core.ui_pool")
    local PanelHeroStatus = w.load("ui_core.panel_hero_status")

    if sceneId == "lobby" then
        if opts.heroId then
            w.load("core.ui_sync").request("spire_lobby_cfg", "hero=" .. opts.heroId .. ";ai=H004;diff=2")
        end
        SpireUI.refresh()

    elseif sceneId == "combat" then
        startCombatBase(w, {
            heroId = opts.heroId or "H001",
            level = 8,
            skillPoints = 2,
            buffCount = 4,
            stardust = 680,
            elapsedSec = 215,
        })

    elseif sceneId == "combat_coop4" then
        local Mode, _, _, hero = startCombatBase(w, {
            heroId = opts.heroId or "H001",
            level = 11,
            skillPoints = 1,
            buffCount = 11,
            stardust = 1240,
            elapsedSec = 612,
        })
        local Coop = w.load("modules.spire_coop")
        local Entity = w.load("core.entity")
        Coop.setRoomElapsed(18)
        local dmgTable = { [0] = 48250, [1] = 35900, [2] = 27400, [3] = 14800 }
        local killTable = { [0] = 24, [1] = 19, [2] = 15, [3] = 7 }
        local rescueTable = { [0] = 2, [1] = 1, [2] = 0, [3] = 0 }
        for pid = 0, 3 do
            Coop.recordDamage(pid, dmgTable[pid], true)
            for _ = 1, killTable[pid] do Coop.recordKill(pid) end
            for _ = 1, rescueTable[pid] do Coop.recordRescue(pid) end
        end
        -- Simulate player 4 downed at 60% rescue progress (P2 standing next to tombstone)
        local p2Hero = Entity.getHero(1)
        local p4Hero = Entity.getHero(3)
        if p4Hero then
            local st = Mode.getState()
            st.reviveTokens[3] = 0
            p4Hero.hp = 0
            pcall(Coop.onHeroDowned, 3, p4Hero, st.reviveTokens, st.humanPids)
            if p2Hero then
                p2Hero.x, p2Hero.y = p4Hero.x + 60, p4Hero.y
            end
            pcall(Coop.tickDowned, 1.5, st.humanPids)
        end
        if hero then
            w.Bridge.Player.selectUnit(0, hero)
        end
        SpireUI.refresh()
        PanelHeroStatus.refreshNow()

    elseif sceneId == "unit_target" then
        startCombatBase(w, { heroId = opts.heroId or "H001", level = 8, buffCount = 2, elapsedSec = 240 })
        local u = w.Bridge.Unit.create(10, "ugho", 1200, 400)
        u.name = "骷髅战士"
        u.level = 10
        u.hp = 620
        u.maxHp = 800
        u.mp = 0
        u.maxMp = 0
        u.dmg = 48
        u.armor = 6
        u.spd = 270
        u.atkInterval = 1.25
        w.Bridge.Player.selectUnit(0, u)
        SpireUI.refresh()
        PanelHeroStatus.refreshNow()

    elseif sceneId == "tactics" or sceneId == "field_event" or sceneId == "final_boss" then
        local sec = ({tactics=60, field_event=240, final_boss=1200})[sceneId]
        local mode = startCombatBase(w, {heroId=opts.heroId or "H001", level=15, elapsedSec=sec-0.5})
        local state = mode.getState()
        state.tacticsPicked[0] = sceneId == "tactics" and 0 or 4
        if sceneId == "final_boss" then
            state.bossesSpawned, state.bossesKilled = 4, 3
            local boss = mode.spawnScheduledBoss(4)
            state.bossCorePhase, state.bossPhaseTriggered = true, true
            boss.hp = boss.maxHp*0.36
        end
        mode.stepSimulation(0.5)
        SpireUI.refresh()
    elseif sceneId == "remi_boss" then
        local mode = startCombatBase(w, { heroId = opts.heroId or "H001", level = 10, elapsedSec = 320 })
        local boss = mode.spawnScheduledBoss("remi")
        if boss then boss.hp = math.floor(boss.maxHp * 0.66) end
        SpireUI.refresh()
    elseif sceneId == "draft" then
        local Mode = startCombatBase(w, { heroId = opts.heroId or "H001", level = 6, buffCount = 2, seedPassives = false })
        local st = Mode.getState()
        st.evoKills[0] = st.nextEvoKills[0]
        Mode.triggerEvolutionDraft(0, true)
        SpireUI.refresh()

    elseif sceneId == "portals" then
        startCombatBase(w, { heroId = opts.heroId or "H001", level = 5, buffCount = 2 })
        UiPool.open("spire_equip")
        SpireUI.refresh()

    elseif sceneId == "equip" then
        startCombatBase(w, { heroId = opts.heroId or "H001", level = 9, stardust = 820, seedEquip = true })
        UiPool.open("spire_equip")
        SpireUI.refresh()

    elseif sceneId == "bonds" then
        startCombatBase(w, { heroId = opts.heroId or "H001", level = 10 })
        local synergy = w.load("modules.spire_synergy")
        for _, id in ipairs({"r_frost_1","r_frost_2","r_frost_3","r_dual_2","r_dual_4",
                             "r_thunder_1","r_dual_1","r_dual_3","r_blood_2"}) do
            synergy.grantRelic(0, id)
        end
        UiPool.open("spire_bonds")
        SpireUI.refresh()
        -- 以 UI 动画的真实步长走完面板淡入。
        for _ = 1, 8 do w.stepTimers(1/30) end

    elseif sceneId == "skills" then
        startCombatBase(w, { heroId = opts.heroId or "H001", level = 6, skillPoints = 2 })
        local hero = w.load("core.entity").getHero(0)
        for _, flag in ipairs({"mech_chain_bolt","mech_cast_nova","mech_crit_cdr","mech_mana_surge"}) do
            w.load("modules.spire_skills").setFlag(hero, flag)
        end
        UiPool.open("spire_skills")
        SpireUI.refresh()

    elseif sceneId == "shop" then
        startCombatBase(w, { heroId = opts.heroId or "H001", level = 15, stardust = 5820 })
        local equipment = w.load("modules.spire_equip")
        for _, slot in ipairs(equipment.SLOTS) do equipment.setLevel(0, slot, 10) end
        local synergy = w.load("modules.spire_synergy")
        for _, tag in ipairs(w.load("config.spire_content_cfg").synergyOrder) do
            synergy.grantRelic(0, "r_" .. tag .. "_1")
            synergy.grantRelic(0, "r_" .. tag .. "_2")
        end
        UiPool.open("spire_equip")
        SpireUI.refresh()

    elseif sceneId == "event" then
        startCombatBase(w, { heroId = opts.heroId or "H001", level = 7, stardust = 650 })
        w.load("modules.spire_rewards").offer(0, "boss")
        SpireUI.refresh()

    elseif sceneId == "talents" then
        local Archive = w.load("core.archive")
        pcall(Archive.set, 0, "soulShards", 180)
        pcall(Archive.set, 0, "talentHp", 3)
        pcall(Archive.set, 0, "talentGold", 2)
        pcall(Archive.set, 0, "talentReroll", 1)
        UiPool.open("spire_talents")
        SpireUI.refresh()

    elseif sceneId == "meta" then
        local Archive = w.load("core.archive")
        local PanelMeta = w.load("ui_core.panel_meta")
        pcall(Archive.set, 0, "clears", 12)
        pcall(Archive.set, 0, "maxFloor", 20)
        pcall(Archive.set, 0, "soulShards", 150)
        PanelMeta.open()
        SpireUI.refresh()

    elseif sceneId == "victory" then
        local Mode = startCombatBase(w, { heroId = opts.heroId or "H001", level = 15, elapsedSec = 1200 })
        local st = Mode.getState()
        st.bossesKilled = 4
        Mode.finishMatch("victory")
        SpireUI.refresh()

    else
        w.errors[#w.errors + 1] = "Unknown scene: " .. tostring(sceneId)
    end

    return w
end

-- ============================================================================
-- CLI / Persistent JSON-Line RPC Entry Point
-- ============================================================================

if arg and arg[1] == "--once" then
    local scene = arg[2] or "lobby"
    local heroId = arg[3]
    local w = buildScene(scene, { heroId = heroId })
    io.write(json.encode(w.snapshot()) .. "\n")
    io.flush()
    os.exit(0)
end

local activeWorld = buildScene("lobby", {})

local function handleRequest(req)
    local cmd = req.cmd
    if cmd == "ping" then
        return { ok = true, pong = true, scenes = SCENE_LIST }
    elseif cmd == "set_scene" then
        local prevOverrides = req.keepOverrides and activeWorld and activeWorld.overrides or {}
        activeWorld = buildScene(req.scene or "lobby", { heroId = req.heroId, seed = req.seed, coop4 = req.coop4 })
        if req.keepOverrides then
            activeWorld.overrides = prevOverrides
        end
        return activeWorld.snapshot()
    elseif cmd == "get_snapshot" then
        return activeWorld.snapshot()
    elseif cmd == "click" then
        local ok, msg = activeWorld.dispatchClick(req.frameId)
        local snap = activeWorld.snapshot()
        if not ok then snap.warning = msg end
        return snap
    elseif cmd == "hover" then
        activeWorld.dispatchHover(req.frameId)
        return activeWorld.snapshot()
    elseif cmd == "set_override" then
        local name = tostring(req.name or "")
        if name ~= "" then
            local cur = activeWorld.overrides[name] or {}
            if req.x ~= nil then cur.x = tonumber(req.x) end
            if req.y ~= nil then cur.y = tonumber(req.y) end
            if req.w ~= nil then cur.w = tonumber(req.w) end
            if req.h ~= nil then cur.h = tonumber(req.h) end
            if req.alpha ~= nil then cur.alpha = tonumber(req.alpha) end
            if req.fontSize ~= nil then cur.fontSize = tonumber(req.fontSize) end
            if req.texture ~= nil then cur.texture = tostring(req.texture) end
            if req.visible ~= nil then cur.visible = (req.visible == true) end
            if req.text ~= nil then cur.text = tostring(req.text) end
            if req.align ~= nil then cur.align = tonumber(req.align) end
            activeWorld.overrides[name] = cur
        end
        return activeWorld.snapshot()
    elseif cmd == "clear_override" then
        local name = tostring(req.name or "")
        if name ~= "" then
            activeWorld.overrides[name] = nil
        end
        return activeWorld.snapshot()
    elseif cmd == "clear_overrides" then
        activeWorld.overrides = {}
        return activeWorld.snapshot()
    elseif cmd == "tick" then
        activeWorld.stepTimers(req.dt or 0.25)
        local SpireUI = activeWorld.modules["ui.spire_ui"]
        if SpireUI and type(SpireUI.refresh) == "function" then
            pcall(SpireUI.refresh)
        end
        return activeWorld.snapshot()
    else
        return { ok = false, error = "unknown cmd: " .. tostring(cmd) }
    end
end

while true do
    local line = io.read("*l")
    if not line then
        break
    end
    if line ~= "" then
        local ok, res = xpcall(function()
            local req = json.decode(line)
            return handleRequest(req)
        end, debug.traceback)
        if ok then
            io.write(json.encode(res) .. "\n")
        else
            io.write(json.encode({ ok = false, error = tostring(res) }) .. "\n")
        end
        io.flush()
    end
end
