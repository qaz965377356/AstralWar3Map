---[L1] 开发期配置热重载（仅本地单人调试开启，联机/发布环境严格关闭）
---由各模式/系统自行登记可热重载的纯数据配置模块；聊天输入 -reload 自动清除
---package.loaded 并重载，随后派发 config_reloaded 事件通知 UI 刷新。
---
---开关来源：Bridge.DEBUG_MODE（开发环境手动置 true；多人模式强制忽略）。

local Bridge = require "bridge.engine_bridge"

---@class HotReload
local HotReload = {}

---@type string[] 动态注册的可热重载模块名（有序去重）
local _reloadable = {}
local _registered = {}

---注册单个可热重载模块名
---@param modName string
function HotReload.register(modName)
    if type(modName) ~= "string" or modName == "" or _registered[modName] then
        return
    end
    _registered[modName] = true
    _reloadable[#_reloadable + 1] = modName
end

---批量注册可热重载模块名列表
---@param list string[]
function HotReload.registerList(list)
    if type(list) ~= "table" then
        return
    end
    for i = 1, #list do
        HotReload.register(list[i])
    end
end

---查询已注册模块名列表快照
---@return string[]
function HotReload.list()
    local out = {}
    for i = 1, #_reloadable do
        out[i] = _reloadable[i]
    end
    return out
end

---重载全部已注册配置表
---@return integer 成功重载数量
function HotReload.reloadConfig()
    local count = 0
    local loader = require
    for i = 1, #_reloadable do
        local name = _reloadable[i]
        package.loaded[name] = nil
        local ok, result = pcall(loader, name)
        if ok then
            count = count + 1
        else
            Bridge.Log.error("[HotReload] 重载 " .. name .. " 失败: " .. tostring(result))
        end
    end
    -- 通知 UI 层重读坐标/配色（订阅方按需刷新，无订阅方时静默）
    Bridge.Event.emit("config_reloaded")
    return count
end

---初始化（仅 DEBUG_MODE 且单人时生效）
function HotReload.init()
    if not Bridge.DEBUG_MODE then
        Bridge.Log.info("[HotReload] DEBUG_MODE 未开启，配置热重载不可用")
        return
    end
    local BridgePlayers = Bridge.Player
    Bridge.Event.onChat("-reload", true, function(p)
        -- 多人环境强制拒绝，防止各端重载时序不一致引发异步
        local users = BridgePlayers.activeUsers()
        if #users > 1 then
            BridgePlayers.msg(p, Bridge.Util.colorText("ff6666", "多人模式下 -reload 已禁用。"), 4)
            return
        end
        local count = HotReload.reloadConfig()
        BridgePlayers.msg(p, Bridge.Util.colorText("66ff66",
            string.format("已热重载 %d 张配置表（config/*）。", count)), 5)
    end)
    Bridge.Log.info("[HotReload] 配置热重载已开启（聊天输入 -reload；仅限单人调试）")
end

return HotReload
