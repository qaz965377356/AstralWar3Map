---[L2/UI] 弹窗复用池、暗幕遮罩与互斥管理器（通用 ui_core）
---所有弹窗在注册时预创建一次，本模块维护：
---  * 全屏暗幕遮罩（ensureScrim：弹窗开启时压暗背景，杜绝底层透底）
---  * 动态互斥组（通过 registerGroup / addToGroup / register(..., {group=...}) 注册）
---  * L3 强压制 L2（打开 layer >= 3 弹窗时自动收起低层级抽屉，杜绝双层叠底）
---  * HUD 状态回调（onModalStateChanged：有弹窗打开时自动隐退左右/底部 HUD）

local Bridge = require "bridge.engine_bridge"
local Motion = require "ui_core.ui_motion"
local UiLayoutCfg = require "config.ui_layout_cfg"

---@class UiPool
local UiPool = {}

---@type table<string, { root:any, layer:integer, group:string|nil, visible:boolean }>
local _registry = {}
---@type string[] 弹窗栈（打开顺序，栈顶最后打开）
local _stack = {}
---@type any|nil 全屏暗幕遮罩
local _scrim = nil
---@type string|nil 被高层级弹窗暂隐的低层级抽屉名
local _suspendedDrawer = nil
---@type fun(isOpen:boolean, topName:string|nil, topLayer:integer)[] 状态变化监听
local _stateListeners = {}
local _lastAnyOpen = false
local _lastTopLayer = 0
local _escBound = false

---@type table<string, string[]> 动态互斥组：同组弹窗打开其一自动关闭其它
local _groups = {}

---确保 ESC 键（EVENT_PLAYER_END_CINEMATIC）绑定一次：本机按 ESC 关闭最顶层弹窗
local function ensureEscClose()
    if _escBound then
        return
    end
    _escBound = true
    if Bridge.Event ~= nil and type(Bridge.Event.onEsc) == "function" then
        Bridge.Event.onEsc(function(p)
            if p ~= nil and Bridge.Player.isLocal(p) then
                local topName = UiPool.topModal()
                if topName ~= nil then
                    local rec = _registry[topName]
                    if rec ~= nil and rec.closable ~= false then
                        UiPool.close(topName)
                    end
                end
            end
        end)
    end
end

---向指定互斥组添加一个成员（保持注册顺序，不重复）
---@param groupName string
---@param name string
function UiPool.addToGroup(groupName, name)
    if type(groupName) ~= "string" or groupName == "" or type(name) ~= "string" or name == "" then
        return
    end
    local members = _groups[groupName]
    if members == nil then
        members = {}
        _groups[groupName] = members
    end
    for i = 1, #members do
        if members[i] == name then
            return
        end
    end
    members[#members + 1] = name
end

---批量注册/替换互斥组成员列表（由模式在初始化时注入）
---@param groupName string
---@param members string[]
function UiPool.registerGroup(groupName, members)
    if type(groupName) ~= "string" or groupName == "" then
        return
    end
    local list = {}
    _groups[groupName] = list
    if type(members) == "table" then
        for i = 1, #members do
            UiPool.addToGroup(groupName, members[i])
        end
    end
end

---确保全屏暗幕遮罩在首个弹窗创建前生成（保证渲染层级位于所有弹窗之下）
function UiPool.ensureScrim()
    if _scrim ~= nil and _scrim ~= 0 then
        return _scrim
    end
    if not Bridge.UI.isAvailable() then
        return nil
    end
    local gameUI = Bridge.UI.getGameUI()
    if gameUI == nil or gameUI == 0 then
        return nil
    end
    local scrim = Bridge.UI.createBackdrop("ui_pool_scrim", gameUI, UiLayoutCfg.tex.fillScrim, 0.80, 0.60)
    if scrim ~= nil and scrim ~= 0 then
        Bridge.UI.setAbsPos(scrim, Bridge.UI.Anchor.CENTER, 0.40, 0.30)
        Bridge.UI.setAlpha(scrim, 255)
        Bridge.UI.setIgnoreTrackEvents(scrim, true)
        Bridge.UI.setVisible(scrim, false)
        _scrim = scrim
    end
    return _scrim
end

---同步暗幕遮罩与 HUD 显隐监听
local function syncOverlayAndNotify()
    local top = UiPool.topModal()
    local isOpen = top ~= nil
    local topLayer = UiPool.topLayer()
    if _scrim ~= nil and _scrim ~= 0 then
        Bridge.UI.setVisible(_scrim, isOpen)
    end
    if isOpen ~= _lastAnyOpen or topLayer ~= _lastTopLayer then
        _lastAnyOpen = isOpen
        _lastTopLayer = topLayer
        for i = 1, #_stateListeners do
            pcall(_stateListeners[i], isOpen, top, topLayer)
        end
    end
end

---注册弹窗状态变化回调（供 HUD 面板监听；参数 isOpen, topName, topLayer）
---@param fn fun(isOpen:boolean, topName:string|nil, topLayer:integer)
function UiPool.onModalStateChanged(fn)
    if type(fn) == "function" then
        _stateListeners[#_stateListeners + 1] = fn
        if _lastAnyOpen then
            pcall(fn, true, UiPool.topModal(), UiPool.topLayer())
        end
    end
end

---移除栈中指定名称
local function removeFromStack(name)
    for i = #_stack, 1, -1 do
        if _stack[i] == name then
            table.remove(_stack, i)
            break
        end
    end
end

---注册弹窗（面板 init 时调用一次；root 为已预创建的帧句柄）
---@param name string
---@param root any
---@param opts { layer:integer|nil, group:string|nil, visible:boolean|nil } layer: 2=抽屉 3=顶层弹窗
function UiPool.register(name, root, opts)
    opts = opts or {}
    UiPool.ensureScrim()
    ensureEscClose()
    _registry[name] = {
        root = root,
        layer = opts.layer or 3,
        group = opts.group,
        visible = opts.visible == true,
        closable = opts.closable ~= false,
    }
    if opts.group ~= nil then
        UiPool.addToGroup(opts.group, name)
    end
    if opts.visible == true then
        removeFromStack(name)
        _stack[#_stack + 1] = name
    end
end

---关闭同组其它弹窗（原子切换期间静默收起，避免瞬时触发 onModalStateChanged 导致闪烁或回弹）
local function closeGroupMembers(group, except)
    if group == nil then
        return
    end
    local members = _groups[group]
    if members == nil then
        return
    end
    for i = 1, #members do
        local other = members[i]
        local rec = other ~= except and _registry[other] or nil
        if rec ~= nil and rec.visible then
            Bridge.UI.setVisible(rec.root, false)
            rec.visible = false
            removeFromStack(other)
        end
    end
end

---打开 L3 弹窗时自动收起低层可见弹窗，杜绝双层叠底
local function suppressLowerLayers(newLayer, except)
    if newLayer < 3 then
        return
    end
    local names = {}
    for name in pairs(_registry) do
        names[#names + 1] = name
    end
    table.sort(names)
    for i = 1, #names do
        local name = names[i]
        local rec = _registry[name]
        if name ~= except and rec ~= nil and rec.visible and rec.layer < newLayer then
            Bridge.UI.setVisible(rec.root, false)
            rec.visible = false
            removeFromStack(name)
            _suspendedDrawer = name
        end
    end
end

---打开弹窗（处理互斥 + L3 压制 + 入栈 + 暗幕）
---@param name string
---@return boolean
function UiPool.open(name)
    local rec = _registry[name]
    if rec == nil or rec.root == nil or rec.root == 0 then
        return false
    end
    -- L3 顶层弹窗打开期间，阻止 L2 低层抽屉覆盖在其上方
    if rec.layer < 3 and UiPool.topLayer() >= 3 then
        return false
    end
    UiPool.ensureScrim()
    if rec.layer < 3 then
        _suspendedDrawer = nil
    end
    if not rec.visible then Motion.fadeIn(rec.root, 86, 0.20) end
    Bridge.UI.setVisible(rec.root, true)
    rec.visible = true
    removeFromStack(name)
    _stack[#_stack + 1] = name

    closeGroupMembers(rec.group, name)
    suppressLowerLayers(rec.layer, name)
    syncOverlayAndNotify()
    return true
end

---关闭弹窗
---@param name string
---@return boolean
function UiPool.close(name)
    local rec = _registry[name]
    if rec == nil or not rec.visible then
        return false
    end
    Bridge.UI.setVisible(rec.root, false)
    rec.visible = false
    removeFromStack(name)
    if rec.layer >= 3 then
        _suspendedDrawer = nil
    end
    syncOverlayAndNotify()
    return true
end

---切换弹窗开合
---@param name string
---@return boolean 当前可见性
function UiPool.toggle(name)
    local rec = _registry[name]
    if rec == nil then
        return false
    end
    if rec.visible then
        UiPool.close(name)
    else
        UiPool.open(name)
    end
    return rec.visible
end

---查询弹窗可见性
---@param name string
---@return boolean
function UiPool.isVisible(name)
    local rec = _registry[name]
    return rec ~= nil and rec.visible or false
end

---关闭栈顶弹窗（L3 优先于 L2）
---@return string|nil 关闭的弹窗名
function UiPool.closeTop()
    local bestName = nil
    local bestLayer = -1
    for i = #_stack, 1, -1 do
        local name = _stack[i]
        local rec = _registry[name]
        if rec ~= nil and rec.visible and rec.layer > bestLayer then
            bestLayer = rec.layer
            bestName = name
        end
    end
    if bestName ~= nil then
        UiPool.close(bestName)
        return bestName
    end
    return nil
end

---读取当前栈顶弹窗名
---@return string|nil
function UiPool.topModal()
    for i = #_stack, 1, -1 do
        local rec = _registry[_stack[i]]
        if rec ~= nil and rec.visible then
            return _stack[i]
        end
    end
    return nil
end

---读取当前栈顶弹窗层级（无弹窗返回 0）
---@return integer
function UiPool.topLayer()
    local top = UiPool.topModal()
    if top == nil or _registry[top] == nil then
        return 0
    end
    return _registry[top].layer or 0
end

---读取曾被 L3 暂隐的抽屉名（审计/测试用）
---@return string|nil
function UiPool.getSuspendedDrawer()
    return _suspendedDrawer
end

Bridge.Log.info("[UiPool] 通用弹窗复用池、暗幕遮罩与互斥管理器就绪")

return UiPool
