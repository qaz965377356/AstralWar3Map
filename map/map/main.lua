---地图 Lua 主入口
---由 war3map.j 的 call Cheat("exec-lua:main") 触发

package.path = "scripts\\?.lua;scripts\\?\\init.lua;scripts/?.lua;scripts/?/init.lua;" .. (package.path or "?.lua")

local Core = require "xg.init"

local ok, err = xpcall(function()
    -- 延迟 0.1 秒启动游戏逻辑，避开 War3 0.00 秒无法显示 UI 的限制
    Core.Timer.after(0.1, function()
        local Game = require "modules.main"
        Game.start()
    end)
end, Core.Log.errorHandle)

if not ok then
    Core.Log.error("[Main] 启动失败:", tostring(err))
end
