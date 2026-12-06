---地图组合根：先选模式，支持模式自主流程（mode.start）或经典选人入口（init + createHero + onReady）。
local Game = {}
local started = false

function Game.start()
    if started then return end
    local mode = require("modes." .. require("config.mode_cfg").active)
    started = true
    if type(mode.start) == "function" then
        mode.start()
        return
    end
    local HeroSelect = require "modules.hero_select"
    mode.init()
    HeroSelect.start(mode.onReady, mode.createHero)
end

return Game
