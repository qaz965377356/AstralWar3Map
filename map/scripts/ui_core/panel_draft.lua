---[L2/UI] 通用 N 选 1 卡牌/强化弹窗模板（肉鸽三选一 / 词条抽取通用）
---无任何特定地图玩法耦合；点击仅通过 UiSync.request 发请求，状态由 systems/draft_system 等服务端处理器裁决。

local Bridge = require "bridge.engine_bridge"
local UiKit = require "ui_core.ui_kit"
local UiPool = require "ui_core.ui_pool"
local UiSync = require "core.ui_sync"

---@class PanelDraft
local PanelDraft = {}

local PANEL_NAME = "draft_modal"
local MAX_CARDS = 4
local CARD_GAP = 0.012
local PANEL_WIDTH = 0.696

local _built = false
local _syncBound = false
local _visible = false
local _panel = nil
local _cards = {}
local _rerollBtn = nil
local _skipBtn = nil
local _callbacks = {
    title = "选择一项强化",
    onPick = nil,
    onReroll = nil,
    onSkip = nil,
}

local function bindSync()
    if _syncBound then
        return
    end
    _syncBound = true
    UiSync.register("draft_pick", function(p, payload)
        local idx = type(payload) == "table" and tonumber(payload.index) or tonumber(payload)
        if idx ~= nil and type(_callbacks.onPick) == "function" then
            _callbacks.onPick(p, math.floor(idx), payload)
        end
    end)
    UiSync.register("draft_reroll", function(p, payload)
        if type(_callbacks.onReroll) == "function" then
            _callbacks.onReroll(p, payload)
        end
    end)
    UiSync.register("draft_skip", function(p, payload)
        if type(_callbacks.onSkip) == "function" then
            _callbacks.onSkip(p, payload)
        end
    end)
end

---注入弹窗标题与同步裁决回调
---@param opts { title:string|nil, onPick:fun(player:any, index:integer, payload:table)|nil, onReroll:fun(player:any, payload:table)|nil }
function PanelDraft.configure(opts)
    opts = opts or {}
    if opts.title ~= nil then
        _callbacks.title = opts.title
        if _panel ~= nil then
            _panel.setTitle(UiKit.Color("gold", _callbacks.title))
        end
    end
    if opts.onPick ~= nil then
        _callbacks.onPick = opts.onPick
    end
    if opts.onReroll ~= nil then
        _callbacks.onReroll = opts.onReroll
    end
    if opts.onSkip ~= nil then
        _callbacks.onSkip = opts.onSkip
    end
    bindSync()
end

---预创建 N 选 1 弹窗（不调用外部 UI 时也可在无头环境运行）
function PanelDraft.init(opts)
    if opts ~= nil then
        PanelDraft.configure(opts)
    else
        bindSync()
    end
    if _built then
        return
    end
    _built = true
    if not Bridge.UI.isAvailable() then
        return
    end

    local cardW = 0.193
    local cardH = 0.242
    local panelW = PANEL_WIDTH
    local panelH = 0.355

    local panel = UiKit.CreatePanel({
        name = PANEL_NAME,
        w = panelW,
        h = panelH,
        title = _callbacks.title,
        closable = true,
    })
    panel.onClose(function()
        PanelDraft.close()
    end)
    _panel = panel

    for i = 1, MAX_CARDS do
        local idx = i
        local card = UiKit.CreateCard({
            name = PANEL_NAME .. "_card_" .. idx,
            parent = panel.root,
            w = cardW,
            h = cardH,
            onClick = function()
                UiSync.request("draft_pick", tostring(idx))
            end,
        })
        card.setVisible(false)
        _cards[idx] = card
    end

    _rerollBtn = UiKit.CreateButton({
        name = PANEL_NAME .. "_reroll",
        parent = panel.root,
        w = 0.148,
        h = 0.030,
        text = UiKit.Color("gold", "重随选项"),
        fontSize = 0.0108,
        style = "gold",
        onClick = function()
            UiSync.request("draft_reroll", "1")
        end,
    })
    Bridge.UI.setRelPos(_rerollBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0, 0.014)
    _rerollBtn.setVisible(false)

    _skipBtn = UiKit.CreateButton({
        name = PANEL_NAME .. "_skip",
        parent = panel.root,
        w = 0.172,
        h = 0.030,
        text = UiKit.Color("ok", "保留形态·属性+28"),
        fontSize = UiKit.cfg.fonts.body,
        style = "gold",
        heading = true,
        onClick = function()
            UiSync.request("draft_skip", "1")
        end,
    })
    Bridge.UI.setRelPos(_skipBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0, 0.014)
    _skipBtn.setVisible(false)

    -- ESC 可能来自退出原生选点。保留卡片，仍可用右上角关闭并从 HUD 重开。
    UiPool.register(PANEL_NAME, panel.root, { layer = 3, closable = false })
    Bridge.UI.setVisible(panel.root, false)
end

---向本地玩家展示抽取结果
---@param targetPid integer|nil 若传入，仅该 pid 为本地玩家时打开界面
---@param payload { title:string|nil, choices:table[], canReroll:boolean|nil, rerollText:string|nil }
function PanelDraft.show(targetPid, payload)
    if not _built then
        PanelDraft.init()
    end
    payload = payload or {}
    local lp = type(Bridge.Player.localPlayer) == "function" and Bridge.Player.localPlayer() or nil
    if targetPid ~= nil then
        if lp == nil or Bridge.Player.idOf(lp) ~= targetPid then
            return false
        end
    end
    local choices = payload.choices or {}
    _visible = #choices > 0
    if not _visible then
        PanelDraft.close()
        return false
    end

    if _panel ~= nil then
        if lp ~= nil and Bridge.Player.cancelTargeting and not UiPool.isVisible(PANEL_NAME) then
            Bridge.Player.cancelTargeting(lp)
        end
        if payload.title ~= nil then
            _panel.setTitle(UiKit.Color("textMain", payload.title))
        end
        local count = math.min(#choices, MAX_CARDS)
        local gap = CARD_GAP
        local cardW = math.min(0.193, (PANEL_WIDTH - (count + 1) * gap) / count)
        local totalW = count * cardW + math.max(0, count - 1) * gap
        local startX = -totalW * 0.5 + cardW * 0.5

        for i = 1, MAX_CARDS do
            local card = _cards[i]
            if i <= count then
                local ch = choices[i]
                card.setWidth(cardW)
                card.setQuality(ch.rarity or 1)
                if ch.icon ~= nil and ch.icon ~= "" then
                    card.setIcon(ch.icon)
                else
                    card.setIcon([[ReplaceableTextures\CommandButtons\BTNSelectHeroOn.blp]])
                end
                card.setTexts(ch.title or ch.name or ("选项 " .. i), ch.desc or "")
                Bridge.UI.setRelPos(card.root, Bridge.UI.Anchor.TOP, _panel.root, Bridge.UI.Anchor.TOP,
                    startX + (i - 1) * (cardW + gap), -0.044)
                card.setVisible(true)
                card.reveal(i)
            else
                card.setVisible(false)
            end
        end
        local hasReroll = payload.canReroll == true
        local hasSkip = type(payload.skipText) == "string" and payload.skipText ~= ""
        if _rerollBtn ~= nil then
            if hasReroll then
                _rerollBtn.setText(payload.rerollText or UiKit.Color("gold", "重随选项"))
                Bridge.UI.setRelPos(_rerollBtn.root, Bridge.UI.Anchor.BOTTOM, _panel.root, Bridge.UI.Anchor.BOTTOM,
                    hasSkip and -0.102 or 0, 0.014)
                _rerollBtn.setVisible(true)
            else
                _rerollBtn.setVisible(false)
            end
        end
        if _skipBtn ~= nil then
            if hasSkip then
                _skipBtn.setText(payload.skipText)
                Bridge.UI.setRelPos(_skipBtn.root, Bridge.UI.Anchor.BOTTOM, _panel.root, Bridge.UI.Anchor.BOTTOM,
                    hasReroll and 0.102 or 0, 0.014)
                _skipBtn.setVisible(true)
            else
                _skipBtn.setVisible(false)
            end
        end
        UiPool.open(PANEL_NAME)
    end
    return true
end

function PanelDraft.close()
    _visible = false
    if _panel ~= nil then
        UiPool.close(PANEL_NAME)
    end
end

function PanelDraft.isVisible()
    if _panel ~= nil then
        return UiPool.isVisible(PANEL_NAME)
    end
    return _visible
end

return PanelDraft
