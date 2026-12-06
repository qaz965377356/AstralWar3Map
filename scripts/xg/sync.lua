---异步安全数据同步模块
---封装 KKWE DzSyncData / DzTriggerRegisterSyncData，实现客户端 UI 到全员同步逻辑的安全通信

local jass = require "jass.common"
local japi = require "jass.japi"
local Log = require "xg.log"
local Util = require "xg.util"

---@class CoreSync
local Sync = {}

local SYNC_PREFIX = "defcmd"

---@type table<string, table<integer, fun(player:player, payload:string)>>
local _handlers = {}
local _nextId = 0
local _trigInited = false

---检测当前运行环境是否支持 DzSyncData 同步接口
---@return boolean
function Sync.isAvailable()
    return japi ~= nil
        and type(japi.DzSyncData) == "function"
        and type(japi.DzTriggerRegisterSyncData) == "function"
end

---在同步上下文确保全局同步监听触发器只初始化一次
local function ensureSyncTrigger()
    if _trigInited then
        return
    end
    _trigInited = true

    if not Sync.isAvailable() then
        Log.warn("[Sync] 当前环境缺少 DzSyncData / DzTriggerRegisterSyncData，同步监听未启用")
        return
    end

    local trig = jass.CreateTrigger()
    japi.DzTriggerRegisterSyncData(trig, SYNC_PREFIX, false)
    jass.TriggerAddAction(trig, function()
        local raw = ""
        if type(japi.DzGetTriggerSyncData) == "function" then
            raw = tostring(japi.DzGetTriggerSyncData() or "")
        end
        local sender = nil
        if type(japi.DzGetTriggerSyncPlayer) == "function" then
            sender = japi.DzGetTriggerSyncPlayer()
        end

        local sep = string.find(raw, "|", 1, true)
        local action = sep and string.sub(raw, 1, sep - 1) or raw
        local payload = sep and string.sub(raw, sep + 1) or ""
        if action == "" then
            return
        end

        local bucket = _handlers[action]
        if bucket == nil then
            return
        end
        for _, fn in Util.safePairs(bucket) do
            xpcall(fn, Log.errorHandle, sender, payload)
        end
    end)
end

---注册同步动作处理器（必须在同步初始化阶段调用）
---@param action string 动作名
---@param handler fun(player:player, payload:string) 同步回调函数
---@return fun() 取消监听函数
function Sync.on(action, handler)
    ensureSyncTrigger()

    local bucket = _handlers[action]
    if bucket == nil then
        bucket = {}
        _handlers[action] = bucket
    end
    _nextId = _nextId + 1
    local id = _nextId
    bucket[id] = handler

    return function()
        if bucket[id] ~= nil then
            bucket[id] = nil
        end
    end
end

---从本地客户端发起一次同步消息（通常在 UI 异步回调中调用）
---@param action string 动作名
---@param payload any|nil 附加字符串数据（可选）
---@return boolean 是否成功发送
function Sync.send(action, payload)
    if not Sync.isAvailable() then
        Log.warn("[Sync] 无法发送同步消息，当前环境缺少 DzSyncData:", tostring(action))
        return false
    end

    local body = payload ~= nil and tostring(payload) or ""
    local packet = tostring(action) .. "|" .. body
    japi.DzSyncData(SYNC_PREFIX, packet)
    return true
end

return Sync
