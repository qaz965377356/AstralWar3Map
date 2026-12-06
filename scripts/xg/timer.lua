---计时器与倒计时窗口模块
---统一封装原生 timer 和 timerdialog，自动回收句柄并用 xpcall 保护回调

local jass = require "jass.common"
local Log = require "xg.log"

---@class CoreTimer
local Timer = {}

---@class CoreTimerHandle
---@field cancel fun() 停止并销毁计时器

---@class CoreCountdownHandle
---@field cancel fun() 取消倒计时并关闭窗口
---@field finishNow fun() 立即结束倒计时并触发回调

---创建一次性延时计时器（执行后自动暂停并销毁）
---@param delay number 延迟秒数
---@param fn fun() 回调函数
---@return CoreTimerHandle 计时器句柄
function Timer.after(delay, fn)
    local t = jass.CreateTimer()
    local destroyed = false
    local handle = {}

    function handle.cancel()
        if destroyed then
            return
        end
        destroyed = true
        jass.PauseTimer(t)
        jass.DestroyTimer(t)
    end

    local sec = delay
    if sec == nil or sec < 0 then
        sec = 0
    end

    jass.TimerStart(t, sec, false, function()
        if destroyed then
            return
        end
        handle.cancel()
        if type(fn) == "function" then
            xpcall(fn, Log.errorHandle)
        end
    end)

    return handle
end

---创建循环计时器（回调显式返回 false 时自动停止并销毁）
---@param interval number 间隔秒数（必须 > 0）
---@param fn fun():boolean|nil 回调函数
---@return CoreTimerHandle 计时器句柄
function Timer.every(interval, fn)
    local sec = interval
    if sec == nil or sec <= 0 then
        sec = 0.01
    end

    local t = jass.CreateTimer()
    local destroyed = false
    local handle = {}

    function handle.cancel()
        if destroyed then
            return
        end
        destroyed = true
        jass.PauseTimer(t)
        jass.DestroyTimer(t)
    end

    jass.TimerStart(t, sec, true, function()
        if destroyed then
            return
        end
        if type(fn) ~= "function" then
            handle.cancel()
            return
        end
        local ok, result = xpcall(fn, Log.errorHandle)
        if ok and result == false then
            handle.cancel()
        end
    end)

    return handle
end

---创建带原生倒计时面板的倒计时器
---@param seconds number 倒计时秒数
---@param title string 窗口标题
---@param onFinish fun()|nil 倒计时结束回调
---@return CoreCountdownHandle 倒计时句柄
function Timer.countdown(seconds, title, onFinish)
    local sec = seconds
    if sec == nil or sec <= 0 then
        sec = 0.01
    end

    local t = jass.CreateTimer()
    local dlg = jass.CreateTimerDialog(t)
    jass.TimerDialogSetTitle(dlg, title or "倒计时")
    jass.TimerDialogDisplay(dlg, true)

    local finished = false
    local handle = {}

    local function cleanup()
        jass.TimerDialogDisplay(dlg, false)
        jass.DestroyTimerDialog(dlg)
        jass.PauseTimer(t)
        jass.DestroyTimer(t)
    end

    function handle.cancel()
        if finished then
            return
        end
        finished = true
        cleanup()
    end

    function handle.finishNow()
        if finished then
            return
        end
        finished = true
        cleanup()
        if type(onFinish) == "function" then
            xpcall(onFinish, Log.errorHandle)
        end
    end

    jass.TimerStart(t, sec, false, function()
        handle.finishNow()
    end)

    return handle
end

return Timer
