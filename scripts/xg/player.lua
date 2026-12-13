---玩家与视野模块
---封装在线玩家遍历、资源操作、消息播报、异步安全镜头选区及迷雾控制

local jass = require "jass.common"

---@class CorePlayer
local Player = {}

---获取玩家句柄（0 为玩家 1）
---@param idx integer 玩家索引 0..15
---@return player
function Player.get(idx)
    return jass.Player(idx)
end

---获取当前正在游戏的人类玩家列表
---@return player[]
function Player.activeUsers()
    local list = {}
    for i = 0, 11 do
        local p = jass.Player(i)
        if jass.GetPlayerSlotState(p) == jass.PLAYER_SLOT_STATE_PLAYING
            and jass.GetPlayerController(p) == jass.MAP_CONTROL_USER then
            list[#list + 1] = p
        end
    end
    return list
end

---遍历所有在线人类玩家
---@param fn fun(p:player, idx:integer)
function Player.forEachUser(fn)
    local users = Player.activeUsers()
    for i = 1, #users do
        local p = users[i]
        fn(p, jass.GetPlayerId(p))
    end
end

---获取玩家金币
---@param p player
---@return integer
function Player.getGold(p)
    return jass.GetPlayerState(p, jass.PLAYER_STATE_RESOURCE_GOLD)
end

---增减玩家金币（可传负数）
---@param p player
---@param delta integer 变化量
function Player.addGold(p, delta)
    local cur = Player.getGold(p)
    local nextVal = math.max(0, cur + math.floor(delta))
    jass.SetPlayerState(p, jass.PLAYER_STATE_RESOURCE_GOLD, nextVal)
end

---尝试扣除玩家金币，不足时返回 false
---@param p player
---@param cost integer 花费
---@return boolean
function Player.spendGold(p, cost)
    local need = math.floor(cost)
    if need <= 0 then
        return true
    end
    local cur = Player.getGold(p)
    if cur < need then
        return false
    end
    jass.SetPlayerState(p, jass.PLAYER_STATE_RESOURCE_GOLD, cur - need)
    return true
end

---获取玩家木材
---@param p player
---@return integer
function Player.getLumber(p)
    return jass.GetPlayerState(p, jass.PLAYER_STATE_RESOURCE_LUMBER)
end

---增减玩家木材
---@param p player
---@param delta integer 变化量
function Player.addLumber(p, delta)
    local cur = Player.getLumber(p)
    local nextVal = math.max(0, cur + math.floor(delta))
    jass.SetPlayerState(p, jass.PLAYER_STATE_RESOURCE_LUMBER, nextVal)
end

---向指定玩家发送屏幕文本消息
---@param p player 目标玩家
---@param text string 文本内容
---@param duration number|nil 持续秒数（默认 6）
function Player.msg(p, text, duration)
    if p == nil then
        return
    end
    jass.DisplayTimedTextToPlayer(p, 0, 0, duration or 6, tostring(text))
end

---向所有在线人类玩家广播屏幕消息
---@param text string 文本内容
---@param duration number|nil 持续秒数（默认 6）
function Player.broadcast(text, duration)
    local msg = tostring(text)
    local dur = duration or 6
    Player.forEachUser(function(p)
        jass.DisplayTimedTextToPlayer(p, 0, 0, dur, msg)
    end)
end

---平移指定玩家的镜头（仅在本地玩家分支执行，保持异步安全）
---@param p player 目标玩家
---@param x number X坐标
---@param y number Y坐标
---@param duration number|nil 过渡时间（默认 0.3）
function Player.panCamera(p, x, y, duration)
    if jass.GetLocalPlayer() == p then
        jass.PanCameraToTimed(x, y, duration or 0.3)
    end
end

---动态设置指定玩家的镜头活动边界（仅在本地玩家分支执行，保持异步安全）
---@param p player
---@param minX number
---@param minY number
---@param maxX number
---@param maxY number
function Player.setCameraBounds(p, minX, minY, maxX, maxY)
    if jass.GetLocalPlayer() == p and type(jass.SetCameraBounds) == "function" then
        -- 与地图初始化相同的对角顺序：西南、东北、西北、东南。
        jass.SetCameraBounds(minX, minY, maxX, maxY, minX, maxY, maxX, minY)
    end
end

---设置指定玩家的镜头视距（仅在本地玩家分支执行，保持异步安全；钳制到 1200..3000）
---@param p player 目标玩家
---@param distance number 目标视距（1200..3000）
---@param duration number|nil 过渡时间（默认 0.25）
function Player.setCameraDistance(p, distance, duration)
    local dist = math.max(1200, math.min(3000, tonumber(distance) or 1650))
    if jass.GetLocalPlayer() == p then
        local field = jass.CAMERA_FIELD_TARGET_DISTANCE
        if field == nil and type(jass.ConvertCameraField) == "function" then
            field = jass.ConvertCameraField(0)
        end
        if type(jass.SetCameraField) == "function" and field ~= nil then
            pcall(jass.SetCameraField, field, dist, duration or 0.25)
        end
    end
end

---退出本地命令卡选点。不能用 stop 指令代替，否则会打断已开始的施法。
function Player.cancelTargeting(p)
    if p ~= nil and jass.GetLocalPlayer() == p and type(jass.ForceUICancel) == "function" then
        jass.ForceUICancel()
    end
end

---中立敌对玩家的夜间自然睡眠开关，与昼夜光照、单位控制效果分开处理。
function Player.setCreepSleepEnabled(p, enabled)
    if p ~= nil and jass.PLAYER_STATE_NO_CREEP_SLEEP ~= nil then
        jass.SetPlayerState(p, jass.PLAYER_STATE_NO_CREEP_SLEEP, enabled and 0 or 1)
    end
end

---让指定玩家单独选中目标单位（仅在本地玩家分支执行，保持异步安全）
---@param p player 目标玩家
---@param u unit|nil 目标单位
function Player.selectUnit(p, u)
    if u == nil then
        return
    end
    if jass.GetLocalPlayer() == p then
        jass.ClearSelection()
        jass.SelectUnit(u, true)
    end
end

---在小地图指定位置闪烁信号
---@param x number X坐标
---@param y number Y坐标
---@param duration number|nil 持续秒数（默认 3）
---@param r integer|nil 红 0..255
---@param g integer|nil 绿 0..255
---@param b integer|nil 蓝 0..255
function Player.pingMinimap(x, y, duration, r, g, b)
    jass.PingMinimapEx(x, y, duration or 3, r or 255, g or 60, b or 60, false)
end

---为指定玩家开启全图视野
---@param p player 目标玩家
---@return fogmodifier 可见度修正器句柄
function Player.revealMapFor(p)
    local bounds = jass.GetWorldBounds()
    local mod = jass.CreateFogModifierRect(p, jass.FOG_OF_WAR_VISIBLE, bounds, true, false)
    if bounds ~= nil and type(jass.RemoveRect) == "function" then
        jass.RemoveRect(bounds)
    end
    jass.FogModifierStart(mod)
    return mod
end

---双向设置两位玩家的结盟状态（含共享视野与经验）
---@param p1 player 玩家1
---@param p2 player 玩家2
---@param allied boolean true 为同盟，false 为敌对
function Player.setAlliance(p1, p2, allied)
    if p1 == nil or p2 == nil or p1 == p2 then
        return
    end
    local v = allied == true
    local function apply(a, b)
        jass.SetPlayerAlliance(a, b, jass.ALLIANCE_PASSIVE, v)
        jass.SetPlayerAlliance(a, b, jass.ALLIANCE_HELP_REQUEST, v)
        jass.SetPlayerAlliance(a, b, jass.ALLIANCE_HELP_RESPONSE, v)
        jass.SetPlayerAlliance(a, b, jass.ALLIANCE_SHARED_XP, v)
        jass.SetPlayerAlliance(a, b, jass.ALLIANCE_SHARED_SPELLS, v)
        jass.SetPlayerAlliance(a, b, jass.ALLIANCE_SHARED_VISION, v)
    end
    apply(p1, p2)
    apply(p2, p1)
end

---退出与玩家胜负登记分开，最后一个玩家已掉线时仍能进入战绩页。
function Player.endGame()
    if type(jass.EndGame) ~= "function" then return false end
    local ok, result = pcall(jass.EndGame, true)
    return ok and result ~= false
end

---仅在自动结算后游戏仍在运行时使用。原生退出按钮无需再经 Dz 同步。
function Player.showScoreDialog(pids)
    if type(jass.DialogAddQuitButton) ~= "function" then return end
    local dlg = jass.DialogCreate()
    jass.DialogSetMessage(dlg, "本局已结束")
    jass.DialogAddQuitButton(dlg, true, "查看战绩并退出", 0)
    for i = 1, #pids do
        jass.DialogDisplay(jass.Player(pids[i]), dlg, true)
    end
end

---为玩家登记 War3 原生胜利/失败结果。
---@param p player|nil
---@param isVictory boolean
---@param msg string|nil
---@param callEndGame boolean|nil
---@return boolean
function Player.finishGame(p, isVictory, msg, callEndGame)
    if p == nil or type(jass.RemovePlayer) ~= "function" then
        return false
    end
    if msg ~= nil and msg ~= "" and type(jass.DisplayTimedTextToPlayer) == "function" then
        pcall(jass.DisplayTimedTextToPlayer, p, 0, 0, 10, tostring(msg))
    end
    local result
    if isVictory then
        result = jass.PLAYER_GAME_RESULT_VICTORY
        if result == nil and type(jass.ConvertPlayerGameResult) == "function" then
            result = jass.ConvertPlayerGameResult(0)
        end
    else
        result = jass.PLAYER_GAME_RESULT_DEFEAT
        if result == nil and type(jass.ConvertPlayerGameResult) == "function" then
            result = jass.ConvertPlayerGameResult(1)
        end
    end
    if result == nil then
        return false
    end
    local ok, value = pcall(jass.RemovePlayer, p, result)
    if not ok or value == false then return false end
    return not callEndGame or Player.endGame()
end

local _shakeResetTimers = {}

---为指定玩家触发短暂镜头震动（Timer 句柄全端同步创建/回收，仅 CameraSetSourceNoise 走本地分支，彻底杜绝联机异步）
---@param p player|nil
---@param mag number|nil 震动幅度（默认 8）
---@param vel number|nil 震动频率（默认 12）
---@param duration number|nil 持续秒数（默认 0.25）
function Player.shakeCamera(p, mag, vel, duration)
    if p == nil or type(jass.CameraSetSourceNoise) ~= "function" then
        return
    end
    local key = (type(jass.GetPlayerId) == "function" and jass.GetPlayerId(p)) or p
    local prev = _shakeResetTimers[key]
    if prev ~= nil and prev.cancel then
        prev.cancel()
        _shakeResetTimers[key] = nil
    end
    if jass.GetLocalPlayer() == p then
        pcall(jass.CameraSetSourceNoise, mag or 8, vel or 12)
    end
    local Timer = require "xg.timer"
    local handle
    handle = Timer.after(duration or 0.25, function()
        if _shakeResetTimers[key] == handle then
            _shakeResetTimers[key] = nil
        end
        if jass.GetLocalPlayer() == p then
            pcall(jass.CameraSetSourceNoise, 0, 0)
        end
    end)
    _shakeResetTimers[key] = handle
end

return Player
