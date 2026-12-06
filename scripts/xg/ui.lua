---KKWE 原生 DzFrame UI 封装模块
---不依赖自定义 FDF，采用固定事件分发器防止 Lua 闭包被 GC 回收

local japi = require "jass.japi"
local Log = require "xg.log"
local Util = require "xg.util"

---@class CoreUI
local UI = {}

---界面锚点枚举（对应 DzFrameSetPoint / DzFrameSetAbsolutePoint）
---@enum CoreUIAnchor
UI.Anchor = {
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

---界面事件枚举（对应 DzFrameSetScriptByCode）
---@enum CoreUIEvent
UI.Event = {
    CLICK = 1,
    ENTER = 2,
    LEAVE = 3,
    UP = 4,
}

---文本对齐枚举（对应 DzFrameSetTextAlignment）
---@enum CoreUIAlign
UI.Align = {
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

---War3 1.27a 官方默认中文字体（UI\War3Skins.txt MasterFont，覆盖简体中文界面字符）
UI.DEFAULT_FONT = [[Fonts\dfst-m3u.ttf]]

---强引用回调表：[frame][eventId] = fn，避免被 GC 清理
---@type table<any, table<integer, fun(frame:any)>>
local _callbacks = {}
---禁止在 CLICK 时对原生 SimpleButton 调用 DzFrameSetEnable（防 F10 控制台异常）
---@type table<any, boolean>
local _skipEnableToggle = {}

---为指定事件生成固定不变的 C 分发函数
---@param eventId integer 事件枚举ID
---@return fun()
local function makeDispatcher(eventId)
    return function()
        if type(japi.DzGetTriggerUIEventFrame) ~= "function" then
            return
        end
        local frame = japi.DzGetTriggerUIEventFrame()
        if frame == nil or frame == 0 then
            return
        end
        -- 点击后通过启用开关重置焦点，避免吞掉 Q/W/E/R 快捷键，同时规避 DzFrameSetFocus 对 BUTTON 报 frame type invalid
        -- 原生物品栏等 SimpleButton 标记 skipEnableToggle 时跳过，防修改原生按钮状态
        if eventId == UI.Event.CLICK and not _skipEnableToggle[frame] and type(japi.DzFrameSetEnable) == "function" then
            pcall(japi.DzFrameSetEnable, frame, false)
            pcall(japi.DzFrameSetEnable, frame, true)
        end
        local bucket = _callbacks[frame]
        local fn = bucket and bucket[eventId] or nil
        if type(fn) == "function" then
            xpcall(fn, Log.errorHandle, frame)
        end
    end
end

---固定分发函数表，保证传入 DzFrameSetScriptByCode 的 Lua 函数引用常驻内存
local _dispatch = {
    [UI.Event.CLICK] = makeDispatcher(UI.Event.CLICK),
    [UI.Event.ENTER] = makeDispatcher(UI.Event.ENTER),
    [UI.Event.LEAVE] = makeDispatcher(UI.Event.LEAVE),
    [UI.Event.UP] = makeDispatcher(UI.Event.UP),
}

---检测当前运行环境是否支持 DzFrame UI 接口
---@return boolean
function UI.isAvailable()
    return japi ~= nil
        and type(japi.DzGetGameUI) == "function"
        and type(japi.DzCreateFrameByTagName) == "function"
end

---获取原生游戏根 UI 句柄
---@return any|nil
function UI.getGameUI()
    if type(japi.DzGetGameUI) ~= "function" then
        return nil
    end
    return japi.DzGetGameUI()
end

---设置绝对屏幕位置（宽 0..0.8，高 0..0.6，左下角为原点）
---@param frame any 界面句柄
---@param anchor integer 自身锚点
---@param x number 屏幕X坐标
---@param y number 屏幕Y坐标
function UI.setAbsPos(frame, anchor, x, y)
    if frame == nil or frame == 0 then
        return
    end
    pcall(japi.DzFrameClearAllPoints, frame)
    pcall(japi.DzFrameSetAbsolutePoint, frame, anchor, x, y)
end

---设置相对父/锚定控件的位置
---@param frame any 目标界面
---@param anchor integer 目标自身锚点
---@param relFrame any 参考界面
---@param relAnchor integer 参考界面锚点
---@param ox number|nil X偏移（默认0）
---@param oy number|nil Y偏移（默认0）
function UI.setRelPos(frame, anchor, relFrame, relAnchor, ox, oy)
    if frame == nil or frame == 0 or relFrame == nil or relFrame == 0 then
        return
    end
    pcall(japi.DzFrameClearAllPoints, frame)
    pcall(japi.DzFrameSetPoint, frame, anchor, relFrame, relAnchor, ox or 0, oy or 0)
end

---控制界面显隐
---@param frame any 界面句柄
---@param show boolean 是否显示
function UI.setVisible(frame, show)
    if frame ~= nil and frame ~= 0 and type(japi.DzFrameShow) == "function" then
        pcall(japi.DzFrameShow, frame, show == true)
    end
end

---设置界面透明度 (0..255)
---@param frame any 界面句柄
---@param alpha integer 透明度
function UI.setAlpha(frame, alpha)
    if frame ~= nil and frame ~= 0 and type(japi.DzFrameSetAlpha) == "function" then
        pcall(japi.DzFrameSetAlpha, frame, math.floor(Util.clamp(alpha, 0, 255)))
    end
end

---设置背景贴图
---@param frame any 界面句柄
---@param texture string 贴图路径
---@param tile integer|nil 是否平铺（0拉伸 1平铺，默认0）
function UI.setTexture(frame, texture, tile)
    if frame ~= nil and frame ~= 0 and texture ~= nil and type(japi.DzFrameSetTexture) == "function" then
        pcall(japi.DzFrameSetTexture, frame, texture, tile or 0)
    end
end

---安全注册界面事件回调（异步触发，回调内禁改游戏状态，需通过 Sync.send 同步）
---@param frame any 界面句柄
---@param eventId integer 事件枚举 (UI.Event)
---@param fn (fun(frame:any))|nil 回调函数（传 nil 可解除绑定）
---@param opts { skipEnableToggle:boolean|nil }|nil
function UI.onEvent(frame, eventId, fn, opts)
    if frame == nil or frame == 0 or type(japi.DzFrameSetScriptByCode) ~= "function" then
        return
    end

    if type(opts) == "table" and opts.skipEnableToggle == true then
        _skipEnableToggle[frame] = true
    end

    local bucket = _callbacks[frame]
    if bucket == nil then
        bucket = {}
        _callbacks[frame] = bucket
    end
    bucket[eventId] = fn

    local dispatcher = _dispatch[eventId]
    if dispatcher == nil then
        dispatcher = makeDispatcher(eventId)
        _dispatch[eventId] = dispatcher
    end

    if fn ~= nil then
        pcall(japi.DzFrameSetScriptByCode, frame, eventId, dispatcher, false)
    else
        pcall(japi.DzFrameSetScriptByCode, frame, eventId, nil, false)
    end
end

---销毁界面句柄并释放其关联回调
---@param frame any 界面句柄
function UI.destroy(frame)
    if frame == nil or frame == 0 then
        return
    end
    _skipEnableToggle[frame] = nil
    local bucket = _callbacks[frame]
    if bucket ~= nil then
        for eventId in Util.safePairs(bucket) do
            if type(japi.DzFrameSetScriptByCode) == "function" then
                pcall(japi.DzFrameSetScriptByCode, frame, eventId, nil, false)
            end
        end
        _callbacks[frame] = nil
    end
    if type(japi.DzDestroyFrame) == "function" then
        pcall(japi.DzDestroyFrame, frame)
    end
end

---创建贴图背景框 (BACKDROP)
---@param name string 唯一名称
---@param parent any|nil 父界面（默认 GameUI）
---@param texture string|nil 贴图路径
---@param w number|nil 宽度
---@param h number|nil 高度
---@return any frame 句柄
function UI.createBackdrop(name, parent, texture, w, h)
    local root = parent or UI.getGameUI()
    local f = japi.DzCreateFrameByTagName("BACKDROP", name, root, "", 0)
    if f ~= nil and f ~= 0 then
        if w ~= nil and h ~= nil then
            japi.DzFrameSetSize(f, w, h)
        end
        if texture ~= nil and texture ~= "" then
            japi.DzFrameSetTexture(f, texture, 0)
        end
    end
    return f
end

local _shadowColor = nil

---探测 DzGetColor 的通道顺序并返回半透黑描影色
---@return integer
local function resolveShadowColor()
    if _shadowColor ~= nil then
        return _shadowColor
    end
    if type(japi.DzGetColor) == "function" then
        local ok1, c1 = pcall(japi.DzGetColor, 255, 0, 0, 0)
        if ok1 and type(c1) == "number" and (c1 < 0 or c1 >= 0xFF000000) then
            local ok2, c2 = pcall(japi.DzGetColor, 225, 0, 0, 0)
            if ok2 and type(c2) == "number" then
                _shadowColor = c2
                return _shadowColor
            end
        end
        local ok3, c3 = pcall(japi.DzGetColor, 0, 0, 0, 225)
        if ok3 and type(c3) == "number" then
            _shadowColor = c3
            return _shadowColor
        end
    end
    _shadowColor = -520093696
    return _shadowColor
end

---为 TEXT 控件添加默认黑影提升半屏可读性
---@param frame any
---@param ox number|nil
---@param oy number|nil
function UI.addTextShadow(frame, ox, oy)
    if frame ~= nil and frame ~= 0 and type(japi.DzFrameAddTextShadow) == "function" then
        pcall(japi.DzFrameAddTextShadow, frame, ox or 0.0008, oy or -0.0008, resolveShadowColor())
    end
end

---创建文本框 (TEXT)
---@param name string 唯一名称
---@param parent any|nil 父界面（默认 GameUI）
---@param text string|nil 文本内容
---@param fontSize number|nil 字号高度（默认 0.0115）
---@param align integer|nil 对齐方式（默认 UI.Align.LEFT）
---@param w number|nil 宽度
---@param h number|nil 高度
---@return any frame 句柄
function UI.createText(name, parent, text, fontSize, align, w, h)
    local root = parent or UI.getGameUI()
    local f = japi.DzCreateFrameByTagName("TEXT", name, root, "", 0)
    if f ~= nil and f ~= 0 then
        if w ~= nil and h ~= nil then
            japi.DzFrameSetSize(f, w, h)
        end
        if type(japi.DzFrameSetFont) == "function" then
            pcall(japi.DzFrameSetFont, f, UI.DEFAULT_FONT, fontSize or 0.0115, 0)
        end
        if type(japi.DzFrameSetTextColor) == "function" and type(japi.DzGetColor) == "function" then
            pcall(japi.DzFrameSetTextColor, f, japi.DzGetColor(255, 255, 255, 255))
        end
        if type(japi.DzFrameSetTextAlignment) == "function" then
            pcall(japi.DzFrameSetTextAlignment, f, align or UI.Align.LEFT)
        end
        UI.addTextShadow(f)
        if text ~= nil then
            japi.DzFrameSetText(f, tostring(text))
        end
    end
    return f
end

---将子控件设为不拦截鼠标追踪事件（确保顶层 BUTTON 稳定响应悬停与点击）
---@param frame any 界面句柄
---@param ignore boolean|nil 默认 true（穿透鼠标）
function UI.setIgnoreTrackEvents(frame, ignore)
    if frame ~= nil and frame ~= 0 and type(japi.DzFrameSetIgnoreTrackEvents) == "function" then
        pcall(japi.DzFrameSetIgnoreTrackEvents, frame, ignore ~= false)
    end
end

local function ignoreTrackEvents(frame)
    UI.setIgnoreTrackEvents(frame, true)
end

---@class CoreActionButton
---@field root any 外框背景句柄
---@field fill any 内填背景句柄
---@field btn any 交互按钮句柄
---@field icon any 图标句柄
---@field titleText any 标题文本句柄
---@field subText any 副标题文本句柄
---@field highlight any 兼容字段
---@field setTitle fun(text:string)
---@field setSubText fun(text:string)
---@field setEnabledStyle fun(enabled:boolean)
---@field setVisible fun(show:boolean)

---创建组合式指令按钮（双层无变形边框 + 左侧图标 + 双行高对比文字 + 透明交互按钮）
---@param opts { name:string, parent:any, w:number|nil, h:number|nil, icon:string, title:string, subTitle:string|nil, onClick:fun()|nil, onEnter:fun()|nil, onLeave:fun()|nil }
---@return CoreActionButton
function UI.createActionButton(opts)
    local w = opts.w or 0.116
    local h = opts.h or 0.032
    local borderNorm = [[ui\border_slate.blp]]
    local borderHover = [[ui\border_gold.blp]]
    local fillNorm = [[ui\fill_slate.blp]]
    local fillHover = [[ui\fill_slate_hover.blp]]
    local inset = 0.0012

    local root = UI.createBackdrop(opts.name, opts.parent, borderNorm, w, h)
    UI.setAlpha(root, 255)

    local fill = UI.createBackdrop(opts.name .. "_fill", root, fillNorm,
        math.max(0.01, w - inset * 2), math.max(0.01, h - inset * 2))
    UI.setRelPos(fill, UI.Anchor.CENTER, root, UI.Anchor.CENTER, 0, 0)
    UI.setAlpha(fill, 255)
    ignoreTrackEvents(fill)

    local iconSize = math.min(0.023, h - 0.007)
    local icon = UI.createBackdrop(opts.name .. "_icon", root, opts.icon, iconSize, iconSize)
    UI.setRelPos(icon, UI.Anchor.LEFT, root, UI.Anchor.LEFT, 0.004, 0)
    ignoreTrackEvents(icon)

    local textW = math.max(0.04, w - iconSize - 0.011)
    local titleText = UI.createText(
        opts.name .. "_title",
        root,
        opts.title or "",
        0.0116,
        UI.Align.LEFT,
        textW,
        h * 0.50
    )
    UI.setRelPos(titleText, UI.Anchor.TOP_LEFT, root, UI.Anchor.TOP_LEFT, iconSize + 0.007, -0.0025)
    ignoreTrackEvents(titleText)

    local subText = UI.createText(
        opts.name .. "_sub",
        root,
        opts.subTitle or "",
        0.0104,
        UI.Align.LEFT,
        textW,
        h * 0.45
    )
    UI.setRelPos(subText, UI.Anchor.BOTTOM_LEFT, root, UI.Anchor.BOTTOM_LEFT, iconSize + 0.007, 0.0025)
    ignoreTrackEvents(subText)

    local btn = japi.DzCreateFrameByTagName("BUTTON", opts.name .. "_btn", root, "", 0)
    if btn ~= nil and btn ~= 0 then
        japi.DzFrameSetSize(btn, w, h)
        if type(japi.DzFrameSetAllPoints) == "function" then
            japi.DzFrameSetAllPoints(btn, root)
        else
            UI.setRelPos(btn, UI.Anchor.CENTER, root, UI.Anchor.CENTER, 0, 0)
        end

        UI.onEvent(btn, UI.Event.CLICK, function()
            if type(opts.onClick) == "function" then
                opts.onClick()
            end
        end)
        UI.onEvent(btn, UI.Event.ENTER, function()
            UI.setTexture(root, borderHover)
            UI.setTexture(fill, fillHover)
            if type(opts.onEnter) == "function" then
                opts.onEnter()
            end
        end)
        UI.onEvent(btn, UI.Event.LEAVE, function()
            UI.setTexture(root, borderNorm)
            UI.setTexture(fill, fillNorm)
            if type(opts.onLeave) == "function" then
                opts.onLeave()
            end
        end)
    end

    local buttonObj = {
        root = root,
        fill = fill,
        btn = btn,
        icon = icon,
        titleText = titleText,
        subText = subText,
        highlight = fill,
    }

    function buttonObj.setTitle(text)
        if titleText ~= nil and titleText ~= 0 then
            japi.DzFrameSetText(titleText, tostring(text or ""))
        end
    end

    function buttonObj.setSubText(text)
        if subText ~= nil and subText ~= 0 then
            japi.DzFrameSetText(subText, tostring(text or ""))
        end
    end

    function buttonObj.setEnabledStyle(enabled)
        UI.setAlpha(root, enabled and 255 or 165)
        UI.setAlpha(fill, enabled and 255 or 175)
        UI.setAlpha(icon, enabled and 255 or 145)
    end

    function buttonObj.setVisible(show)
        UI.setVisible(root, show)
    end

    return buttonObj
end

return UI
