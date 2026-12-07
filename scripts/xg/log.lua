---日志与错误处理模块
---封装 jass.console、jass.log 与 jass.runtime.error_handle

local jass = require "jass.common"
local runtime = require "jass.runtime"
local console = require "jass.console"
local jlog = require "jass.log"

---@class CoreLog
local Log = {}

local _initialized = false
local _logPath = "logs"

---将可变参数拼接为单行字符串
---@param ... any 日志内容
---@return string
local function formatArgs(...)
    local count = select("#", ...)
    if count == 0 then
        return ""
    end
    local parts = {}
    for i = 1, count do
        parts[i] = tostring(select(i, ...))
    end
    return table.concat(parts, " ")
end

---输出一行到控制台
---@param line string 日志文本
local function writeConsole(line)
    pcall(function()
        if console and console.write then
            console.write(line)
        end
    end)
end

---输出日志到 jass.log
---@param level string 日志级别 (info/warn/error)
---@param line string 日志文本
local function writeFileLog(level, line)
    pcall(function()
        if jlog and type(jlog[level]) == "function" then
            jlog[level](line)
        end
    end)
end

---统一异常处理函数（可供 xpcall 和 runtime.error_handle 使用）
---@param msg any 错误信息
---@return string 带堆栈的错误文本
function Log.errorHandle(msg)
    local text = tostring(msg)
    local tb = debug.traceback(text, 2)
    Log.error("[LUA ERROR]", tb)
    pcall(function()
        local lp = type(jass.GetLocalPlayer) == "function" and jass.GetLocalPlayer() or nil
        if lp == nil or lp == 0 then
            lp = jass.Player(0)
        end
        if lp ~= nil and lp ~= 0 then
            jass.DisplayTimedTextToPlayer(lp, 0, 0, 15, "|cffff3333[LUA ERROR] " .. text .. "|r")
        end
    end)
    return tb
end

---初始化控制台、文件日志与全局错误处理器
---@param debugMode boolean|nil 是否开启控制台窗口（默认 false）
function Log.init(debugMode)
    if _initialized then
        return
    end
    _initialized = true

    pcall(function()
        if console then
            console.enable = (debugMode == true)
            if console.write then
                print = console.write
            end
        end
    end)

    pcall(function()
        if jlog then
            if jlog.path == nil or jlog.path == "" then
                jlog.path = _logPath
            else
                _logPath = jlog.path
            end
            jlog.level = "info"
        end
    end)

    runtime.error_handle = function(msg)
        Log.errorHandle(msg)
    end
    _G.__G__TRACKBACK__ = function(msg)
        return Log.errorHandle(msg)
    end
end

---输出信息级别日志
---@param ... any 日志内容
function Log.info(...)
    local line = "[INFO] " .. formatArgs(...)
    writeConsole(line)
    writeFileLog("info", line)
end

---输出警告级别日志
---@param ... any 日志内容
function Log.warn(...)
    local line = "[WARN] " .. formatArgs(...)
    writeConsole(line)
    writeFileLog("warn", line)
end

---输出错误级别日志
---@param ... any 日志内容
function Log.error(...)
    local line = "[ERR] " .. formatArgs(...)
    writeConsole(line)
    writeFileLog("error", line)
end

---获取当前日志目录或路径配置
---@return string
function Log.getLogPath()
    return tostring(_logPath)
end

return Log
