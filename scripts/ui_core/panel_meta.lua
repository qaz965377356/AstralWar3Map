---[L2/UI] 通用局外成长可视化面板（曜金黑曜 Sunlit Obsidian · ui_core）
---展示玩家当前永久存档进度（通关次数 / 上限进度条）、已生效永久属性加成、
---下一次通关预览、当前存档媒介（平台服务端 / 单人调试本地文件 / 仅内存）与说明。
---异步安全：只读本机玩家存档快照，不直接写入任何游戏状态。

local Bridge = require "bridge.engine_bridge"
local UiKit = require "ui_core.ui_kit"
local UiPool = require "ui_core.ui_pool"
local UiLayoutCfg = require "config.ui_layout_cfg"
local EventBus = require "core.event_bus"
local MetaProgression = require "systems.meta_progression"

---@class PanelMeta
local PanelMeta = {}
local UiSync = require "core.ui_sync"
local _page = 1

local MODAL_NAME = "meta"
local DEFAULT_ICON = [[ReplaceableTextures\CommandButtons\BTNTome.blp]]

local _opts = {
    title = "局外成长与永久荣耀",
    ruleText = "每通关获胜 1 局，自动永久累计属性加成；开局出生与复活自动生效，战败不增加次数。",
    icon = DEFAULT_ICON,
    group = "drawer",
    formatBonus = nil,
}

local _inited = false
local _eventsBound = false
local _visible = false
local _lastSnapshot = nil

local _panel = nil
local _progressTitle = nil
local _storageText = nil
local _progressBar = nil
local _bonusHeader = nil
local _bonusText = nil
local _nextText = nil
local _ruleText = nil

local STAT_LABELS = {
    str = "力量",
    agi = "敏捷",
    int = "智力",
    hp = "生命",
    dmg = "攻击",
    armor = "护甲",
    spd = "移速",
    cdr = "减CD%",
    crit = "物暴%",
    spellCrit = "法暴%",
    critDmg = "物暴伤%",
    spellCritDmg = "法暴伤%",
    leech = "吸血%",
}

local STORAGE_LABELS = {
    server = "平台服务端存档（联机同步）",
    local_debug = "单人调试本地文件",
    memory = "仅本局内存（未接入平台存档）",
}

local function resolvePid(pid)
    if pid ~= nil then
        return pid
    end
    if Bridge.Player ~= nil and type(Bridge.Player.localPlayer) == "function" then
        local lp = Bridge.Player.localPlayer()
        if lp ~= nil and type(Bridge.Player.idOf) == "function" then
            return Bridge.Player.idOf(lp)
        end
    end
    return 0
end

local function isSinglePlayerDebug()
    if Bridge.DEBUG_MODE ~= true then
        return false
    end
    if Bridge.Player ~= nil and type(Bridge.Player.activeUsers) == "function" then
        return #Bridge.Player.activeUsers() <= 1
    end
    return true
end

local function defaultFormatBonus(bonus)
    if type(bonus) ~= "table" then
        return "暂无永久属性加成（首次通关获胜即可解锁）"
    end
    local parts = {}
    local seen = {}
    local ordered = { "str", "agi", "int", "hp", "dmg", "armor", "spd" }
    for i = 1, #ordered do
        local k = ordered[i]
        local v = tonumber(bonus[k]) or 0
        if v ~= 0 then
            seen[k] = true
            parts[#parts + 1] = string.format("%s +%d", STAT_LABELS[k] or k, math.floor(v + 0.5))
        end
    end
    local extra = {}
    for k, v in pairs(bonus) do
        if not seen[k] and type(v) == "number" and v ~= 0 then
            extra[#extra + 1] = k
        end
    end
    table.sort(extra)
    for i = 1, #extra do
        local k = extra[i]
        parts[#parts + 1] = string.format("%s +%d", STAT_LABELS[k] or k, math.floor((bonus[k] or 0) + 0.5))
    end
    if #parts == 0 then
        return "暂无永久属性加成（首次通关获胜即可解锁）"
    end
    return table.concat(parts, "   |   ")
end

---配置局外成长面板标题、说明文与自定义属性格式化器
---@param opts { title:string|nil, ruleText:string|nil, icon:string|nil, formatBonus:fun(bonus:table, cfg:table):string|nil }
function PanelMeta.configure(opts)
    opts = opts or {}
    if opts.title ~= nil then
        _opts.title = opts.title
        if _panel ~= nil then
            _panel.setTitle(UiKit.Color("gold", _opts.title))
        end
    end
    if opts.pages then _opts.pages = opts.pages end
    if opts.ruleText ~= nil then
        _opts.ruleText = opts.ruleText
    end
    if opts.icon ~= nil then
        _opts.icon = opts.icon
    end
    if opts.group ~= nil then
        _opts.group = opts.group
    end
    if opts.formatBonus ~= nil then
        _opts.formatBonus = opts.formatBonus
    end
end

---收集只读展示快照（支持无 UI 环境单测）
---@param pid integer|nil
---@return table snapshot
function PanelMeta.getSnapshot(pid)
    local targetPid = resolvePid(pid)
    local cfg = MetaProgression.getConfig()
    local rec = MetaProgression.getRecord(targetPid)
    local bonus = MetaProgression.getBonus(targetPid)
    local clears = tonumber(rec.clears) or 0
    local maxClears = math.max(1, tonumber(cfg.maxClears) or 50)
    local ratio = math.max(0, math.min(1, clears / maxClears))
    local isMaxed = clears >= maxClears
    local per = tonumber(cfg.allStatsPerClear) or 0

    local bonusText
    if type(_opts.formatBonus) == "function" then
        bonusText = _opts.formatBonus(bonus, cfg)
    else
        bonusText = defaultFormatBonus(bonus)
    end

    local nextText
    if isMaxed then
        nextText = "已达成满级永久荣耀加成"
    elseif per > 0 then
        local curAll = tonumber(bonus.str) or (clears * per)
        nextText = string.format("下次通关后，全属性提升至 +%d（每次 +%d）",
            math.floor(curAll + per + 0.5), math.floor(per + 0.5))
    else
        nextText = string.format("进度：%d / %d", math.floor(clears + 0.5), math.floor(maxClears + 0.5))
    end

    local storageMode = MetaProgression.getStorageMode()
    local debugHint = isSinglePlayerDebug()
        and "单人调试指令：-meta_win（模拟通关+1） / -meta_reset（清零存档）"
        or ""
    local ms = type(MetaProgression.getMilestones) == "function"
        and MetaProgression.getMilestones(targetPid)
        or { unlocked = {}, next = nil, merged = {} }
    local highestDiff = tonumber(rec.highestDiff) or 0
    local heroMask = tonumber(rec.heroMask) or 0
    local heroClearCount = type(MetaProgression.countBits) == "function"
        and MetaProgression.countBits(heroMask, 10) or 0
    local bestEndless = tonumber(rec.bestEndless) or 0
    local bossSummary = type(MetaProgression.getArchiveBossSummary) == "function"
        and MetaProgression.getArchiveBossSummary(targetPid) or {}

    return {
        pid = targetPid,
        record = rec,
        clears = clears,
        maxClears = maxClears,
        ratio = ratio,
        isMaxed = isMaxed,
        bonus = bonus,
        bonusText = bonusText,
        nextText = nextText,
        storageMode = storageMode,
        storageLabel = STORAGE_LABELS[storageMode] or storageMode,
        ruleText = _opts.ruleText,
        debugHint = debugHint,
        milestones = ms,
        highestDiff = highestDiff,
        heroClearCount = heroClearCount,
        bestEndless = bestEndless,
        bossSummary = bossSummary,
        summary = MetaProgression.getSummaryText(targetPid),
    }
end

local function build(gameUI)
    if _panel ~= nil then
        return
    end
    local panelW = 0.436
    local panelH = 0.340
    local panel = UiKit.CreatePanel({
        name = "ui_core_meta_modal",
        parent = gameUI,
        w = panelW,
        h = panelH,
        pos = { anchor = Bridge.UI.Anchor.CENTER, x = 0.40, y = 0.355 },
        title = _opts.title,
        closable = true,
    })
    panel.onClose(function()
        PanelMeta.close()
    end)
    _panel = panel

    local boxW = 0.408

    -- 1. 进度卡（图标 + 通关次数 + 存储媒介 + 进度条）
    local progBox = UiKit.CreateBox({
        name = "ui_core_meta_prog_box",
        parent = panel.root,
        w = boxW,
        h = 0.088,
        borderTex = UiLayoutCfg.tex.borderSlate,
        fillTex = UiLayoutCfg.tex.fillSlate,
        inset = 0.0014,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(progBox.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.044)

    local iconBox = UiKit.CreateBox({
        name = "ui_core_meta_icon_box",
        parent = progBox.root,
        w = 0.044,
        h = 0.044,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillInset,
        inset = 0.0014,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(iconBox.root, Bridge.UI.Anchor.TOP_LEFT, progBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.010, -0.010)

    local iconTex = Bridge.UI.createBackdrop("ui_core_meta_icon", iconBox.root,
        _opts.icon or DEFAULT_ICON, 0.038, 0.038)
    Bridge.UI.setRelPos(iconTex, Bridge.UI.Anchor.CENTER, iconBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(iconTex, true)

    _progressTitle = Bridge.UI.createText("ui_core_meta_prog_title", progBox.root, "",
        UiLayoutCfg.fonts.heading, Bridge.UI.Align.LEFT, boxW - 0.072, 0.020)
    Bridge.UI.setRelPos(_progressTitle, Bridge.UI.Anchor.TOP_LEFT, progBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.064, -0.012)
    Bridge.UI.setIgnoreTrackEvents(_progressTitle, true)

    _storageText = Bridge.UI.createText("ui_core_meta_storage", progBox.root, "",
        UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, boxW - 0.072, 0.018)
    Bridge.UI.setRelPos(_storageText, Bridge.UI.Anchor.TOP_LEFT, progBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.064, -0.034)
    Bridge.UI.setIgnoreTrackEvents(_storageText, true)

    _progressBar = UiKit.CreateProgressBar({
        name = "ui_core_meta_bar",
        parent = progBox.root,
        w = boxW - 0.020,
        h = 0.018,
        fillTex = UiLayoutCfg.tex.barGold,
        text = "",
        fontSize = 0.0102,
        relFrame = progBox.root,
        anchor = Bridge.UI.Anchor.BOTTOM,
        relAnchor = Bridge.UI.Anchor.BOTTOM,
        ox = 0,
        oy = 0.008,
    })

    -- 2. 属性加成卡
    local bonusBox = UiKit.CreateBox({
        name = "ui_core_meta_bonus_box",
        parent = panel.root,
        w = boxW,
        h = 0.082,
        borderTex = UiLayoutCfg.tex.borderSlate,
        fillTex = UiLayoutCfg.tex.fillInset,
        inset = 0.0014,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(bonusBox.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.140)

    _bonusHeader = Bridge.UI.createText("ui_core_meta_bonus_hd", bonusBox.root,
        UiKit.Color("gold", "永久加成   /   开局与复活时生效"),
        UiLayoutCfg.fonts.body, Bridge.UI.Align.LEFT, boxW - 0.020, 0.018)
    Bridge.UI.setRelPos(_bonusHeader, Bridge.UI.Anchor.TOP_LEFT, bonusBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.010, -0.010)
    Bridge.UI.setIgnoreTrackEvents(_bonusHeader, true)

    _bonusText = Bridge.UI.createText("ui_core_meta_bonus_val", bonusBox.root, "",
        UiLayoutCfg.fonts.heading, Bridge.UI.Align.LEFT, boxW - 0.020, 0.022)
    Bridge.UI.setRelPos(_bonusText, Bridge.UI.Anchor.TOP_LEFT, bonusBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.010, -0.032)
    Bridge.UI.setIgnoreTrackEvents(_bonusText, true)

    _nextText = Bridge.UI.createText("ui_core_meta_next_val", bonusBox.root, "",
        UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, boxW - 0.020, 0.018)
    Bridge.UI.setRelPos(_nextText, Bridge.UI.Anchor.TOP_LEFT, bonusBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.010, -0.056)
    Bridge.UI.setIgnoreTrackEvents(_nextText, true)

    -- 3. 规则与调试说明框
    local ruleBox = UiKit.CreateBox({
        name = "ui_core_meta_rule_box",
        parent = panel.root,
        w = boxW,
        h = 0.068,
        borderTex = UiLayoutCfg.tex.borderDim,
        fillTex = UiLayoutCfg.tex.fillInset,
        inset = 0.0012,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(ruleBox.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.230)

    _ruleText = Bridge.UI.createText("ui_core_meta_rule_val", ruleBox.root, "",
        UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT_TOP, boxW - 0.020, 0.054)
    Bridge.UI.setRelPos(_ruleText, Bridge.UI.Anchor.TOP_LEFT, ruleBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.010, -0.007)
    Bridge.UI.setIgnoreTrackEvents(_ruleText, true)

    local closeBtn = UiKit.CreateButton({
        name = "ui_core_meta_close_btn",
        parent = panel.root,
        w = 0.120,
        h = 0.026,
        text = UiKit.Color("gold", "关闭界面"),
        fontSize = UiLayoutCfg.fonts.body,
        style = "slate",
        onClick = function()
            PanelMeta.close()
        end,
    })
    Bridge.UI.setRelPos(closeBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0, 0.010)

    if _opts.pages then
        UiSync.register("meta_page", function(player, payload)
            if not Bridge.Player.isLocal(player) or not PanelMeta.isVisible() then return end
            local count = #_opts.pages(PanelMeta.getSnapshot().record)
            _page = (_page - 1 + (payload == "prev" and -1 or 1)) % count + 1
            PanelMeta.refresh()
        end)
        for _, key in ipairs({"prev", "next"}) do
            local btn = UiKit.CreateButton({
                name = "ui_core_meta_" .. key, parent = panel.root, w = 0.119, h = 0.026,
                text = key == "prev" and "上一页" or "挑战与图鉴  >", style = "slate",
                fontSize = UiLayoutCfg.fonts.body,
                onClick = function() UiSync.request("meta_page", key) end,
            })
            Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM,
                key == "prev" and -0.141 or 0.141, 0.010)
        end
    end
    UiPool.register(MODAL_NAME, panel.root, { layer = 2, group = _opts.group or "drawer", visible = false })
    Bridge.UI.setVisible(panel.root, false)
end

---刷新界面内容（纯本地呈现）
---@return table snapshot
function PanelMeta.refresh()
    local snap = PanelMeta.getSnapshot()
    _lastSnapshot = snap
    if _panel == nil then
        return snap
    end

    Bridge.UI.setText(_progressTitle,
        UiKit.Color("gold", string.format("累计通关：%d / %d 次",
            math.floor((snap.clears or 0) + 0.5), math.floor((snap.maxClears or 50) + 0.5))))
    Bridge.UI.setText(_storageText,
        UiKit.Color("cyan", "存档位置   /   " .. snap.storageLabel))
    _progressBar.setRatio(snap.ratio)
    _progressBar.setText(UiKit.Color("textMain", string.format("荣耀进度 %d / %d（%.0f%%）",
        math.floor((snap.clears or 0) + 0.5), math.floor((snap.maxClears or 50) + 0.5), (snap.ratio or 0) * 100)))

    local hasBonus = next(snap.bonus or {}) ~= nil
    Bridge.UI.setText(_bonusText,
        UiKit.Color(hasBonus and "ok" or "textSub", snap.bonusText))
    Bridge.UI.setText(_nextText,
        UiKit.Color(snap.isMaxed and "gold" or "textSub", snap.nextText))

    if _opts.pages then
        local pages = _opts.pages(snap.record)
        snap.page, snap.ruleText = _page, pages[_page]
        Bridge.UI.setText(_ruleText, snap.ruleText)
        Bridge.UI.setText(_storageText, UiKit.Color("cyan", string.format("存档位置   /   %s      档案 %d/%d",
            snap.storageLabel, _page, #pages)))
        return snap
    end
    local rules = snap.ruleText or ""
    if snap.milestones ~= nil then
        local ms = snap.milestones
        if #(ms.unlocked or {}) > 0 then
            local labels = {}
            for i = 1, #ms.unlocked do
                labels[#labels + 1] = ms.unlocked[i].label or ms.unlocked[i].key
            end
            rules = rules .. "|n|cff4ade80已解锁特权：|r" .. table.concat(labels, " · ")
        end
        if ms.next ~= nil then
            rules = rules .. string.format("|n|cffffd166下档里程碑(%d通)：|r%s",
                ms.next.clears or 0, ms.next.label or ms.next.key or "")
        end
        if snap.record ~= nil and snap.record.maxFloor ~= nil then
            rules = rules .. string.format("|n|cff38bdf8爬塔档案：|r最高抵达 %dF · 星魂 %d · 飞升 N%d",
                math.floor((tonumber(snap.record.maxFloor) or 0) + 0.5),
                math.floor((tonumber(snap.record.soulShards) or 0) + 0.5),
                math.max(1, math.floor((tonumber(snap.record.ascension) or 1) + 0.5)))
        else
            local diffStr = (snap.highestDiff or 0) > 0 and ("N" .. tostring(snap.highestDiff)) or "未通关"
            rules = rules .. string.format("|n|cff38bdf8图鉴：|r最高难度 %s · 英雄通关 %d/10 · 最高无尽 %d 波",
                diffStr, math.floor((snap.heroClearCount or 0) + 0.5), math.floor((snap.bestEndless or 0) + 0.5))
        end
        if type(snap.bossSummary) == "table" and #snap.bossSummary > 0 then
            local bParts = {}
            for i = 1, #snap.bossSummary do
                local b = snap.bossSummary[i]
                bParts[#bParts + 1] = string.format("B%d %d/%d", b.index, b.clears or 0, b.maxClears or 20)
            end
            rules = rules .. " · 秘境(" .. table.concat(bParts, " ") .. ")"
        end
    end
    if snap.debugHint ~= "" then
        rules = rules .. "|n" .. UiKit.Color("orange", snap.debugHint)
    end
    Bridge.UI.setText(_ruleText, UiKit.Color("textSub", rules))
    return snap
end

---预初始化局外成长面板并绑定存档事件刷新
function PanelMeta.init()
    if not _eventsBound then
        _eventsBound = true
        local function onMetaEvent()
            if PanelMeta.isVisible() then
                PanelMeta.refresh()
            else
                _lastSnapshot = PanelMeta.getSnapshot()
            end
        end
        EventBus.on("ON_META_LOADED", onMetaEvent, 5)
        EventBus.on("ON_META_SYNCED", onMetaEvent, 5)
        EventBus.on("ON_META_UPDATED", onMetaEvent, 5)
    end

    if _inited then
        return
    end
    _inited = true

    if Bridge.UI ~= nil and Bridge.UI.isAvailable() then
        local gameUI = Bridge.UI.getGameUI()
        if gameUI ~= nil and gameUI ~= 0 then
            build(gameUI)
        end
    end
    PanelMeta.refresh()
end

function PanelMeta.open()
    _page = 1
    PanelMeta.init()
    PanelMeta.refresh()
    _visible = true
    if _panel ~= nil then
        UiPool.open(MODAL_NAME)
    end
    return true
end

function PanelMeta.close()
    _visible = false
    if _panel ~= nil then
        UiPool.close(MODAL_NAME)
    end
    return true
end

function PanelMeta.toggle()
    if PanelMeta.isVisible() then
        PanelMeta.close()
        return false
    end
    PanelMeta.open()
    return true
end

function PanelMeta.isVisible()
    if _panel ~= nil then
        return UiPool.isVisible(MODAL_NAME)
    end
    return _visible
end

function PanelMeta.getLastSnapshot()
    return _lastSnapshot
end

return PanelMeta
