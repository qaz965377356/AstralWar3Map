---[L1] 联机安全同步网关
---所有自定义 UI 交互（选人 / 购买 / 升属性 / 升友军 / 穿脱装备 / 战术指令 / 开启挑战等
---本机异步回调）必须经 UiSync.request 广播同步，再在同步回调（各端一致执行）中
---校验金币与条件并修改逻辑数据；UI 层绝不直接改任何游戏状态。
---
---用法：
---   -- 模块初始化时注册（同步上下文执行 handler）
---   UiSync.register("eqWear", function(p, payload) Equipment.wearFromBag(p, tonumber(payload)) end)
---   -- UI 点击回调（本机异步上下文）只发请求
---   UiSync.request("eqWear", tostring(bagIndex))
---
---底层为 xg.Sync 单通道多路复用（"defcmd" 前缀），payload 仅支持字符串。

local Bridge = require "bridge.engine_bridge"

---@class UiSync
local UiSync = {}

---注册同步动作处理器（同步回调中校验金币与条件并修改逻辑数据）
---@param action string 动作名（如 "eqWear" / "heroPick"）
---@param handler fun(p:player, payload:string)
function UiSync.register(action, handler)
    Bridge.Sync.on(action, function(p, payload)
        local ok, err = pcall(handler, p, payload)
        if not ok then
            Bridge.Log.error("[UiSync] 动作 " .. tostring(action) .. " 处理失败: " .. tostring(err))
        end
    end)
end

---UI/本地异步侧发起同步请求（唯一入口；payload 仅字符串）
---@param action string
---@param payload string|nil
function UiSync.request(action, payload)
    Bridge.Sync.send(action, payload)
end

---同步通道是否可用（纯本地/无 Dz 环境降级判断）
---@return boolean
function UiSync.isAvailable()
    return Bridge.Sync.isAvailable()
end

Bridge.Log.info("[UiSync] 联机安全同步网关就绪")

return UiSync
