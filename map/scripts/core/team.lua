---[L1] 通用阵营与队伍服务
---支撑 PvE 合作防守 / 肉鸽爬塔 / 多人混战生存（FFA）/ 双阵营或多元对抗（PvP）。
---全部玩家索引与同盟应用按升序有序遍历（防异步铁律）。

local Bridge = require "bridge.engine_bridge"

---@class CoreTeam
local Team = {}

local _teams = {}
local _teamOrder = {}
local _playerTeam = {}
local _relations = {}

local function relationKey(a, b)
    if a <= b then
        return a .. "|" .. b
    end
    return b .. "|" .. a
end

---定义一个阵营
---@param teamId string
---@param opts { name:string|nil, color:string|nil, spawns:table[]|nil, reviveDelay:number|nil }|nil
---@return table
function Team.define(teamId, opts)
    assert(type(teamId) == "string" and teamId ~= "", "Team.define requires teamId")
    opts = opts or {}
    local def = _teams[teamId]
    if def == nil then
        def = {
            id = teamId,
            name = opts.name or teamId,
            color = opts.color or "ffffff",
            spawns = opts.spawns or {},
            reviveDelay = opts.reviveDelay,
            players = {},
        }
        _teams[teamId] = def
        _teamOrder[#_teamOrder + 1] = teamId
    else
        if opts.name ~= nil then def.name = opts.name end
        if opts.color ~= nil then def.color = opts.color end
        if opts.spawns ~= nil then def.spawns = opts.spawns end
        if opts.reviveDelay ~= nil then def.reviveDelay = opts.reviveDelay end
    end
    return def
end

---将玩家分配到阵营（同玩家重复分配会先从原阵营摘除）
---@param pid integer
---@param teamId string
function Team.assignPlayer(pid, teamId)
    assert(type(pid) == "number", "Team.assignPlayer requires numeric pid")
    if _teams[teamId] == nil then
        Team.define(teamId)
    end
    local prev = _playerTeam[pid]
    if prev ~= nil and _teams[prev] ~= nil then
        local plist = _teams[prev].players
        for i = #plist, 1, -1 do
            if plist[i] == pid then
                table.remove(plist, i)
            end
        end
    end
    _playerTeam[pid] = teamId
    local list = _teams[teamId].players
    for i = 1, #list do
        if list[i] == pid then
            return
        end
    end
    list[#list + 1] = pid
    table.sort(list)
end

---读取玩家所在阵营 ID
---@param pid integer|nil
---@return string|nil
function Team.getPlayerTeam(pid)
    return pid ~= nil and _playerTeam[pid] or nil
end

---获取阵营内有序玩家 ID 列表
---@param teamId string
---@return integer[]
function Team.getTeamPlayers(teamId)
    local def = _teams[teamId]
    if def == nil then
        return {}
    end
    local out = {}
    for i = 1, #def.players do
        out[i] = def.players[i]
    end
    return out
end

---设置两个阵营之间的关系（"ally" | "enemy" | "neutral"）
---@param teamA string
---@param teamB string
---@param relation string
function Team.setRelation(teamA, teamB, relation)
    if teamA == nil or teamB == nil then
        return
    end
    _relations[relationKey(teamA, teamB)] = relation
end

---查询两个阵营的关系（同阵营默认 "ally"，未设置默认 "enemy"）
---@param teamA string|nil
---@param teamB string|nil
---@return string
function Team.getRelation(teamA, teamB)
    if teamA == nil or teamB == nil then
        return "neutral"
    end
    if teamA == teamB then
        return "ally"
    end
    return _relations[relationKey(teamA, teamB)] or "enemy"
end

---判断两个玩家或阵营是否互为同盟
---@param a integer|string
---@param b integer|string
---@return boolean
function Team.areAllies(a, b)
    local ta = type(a) == "number" and _playerTeam[a] or a
    local tb = type(b) == "number" and _playerTeam[b] or b
    return Team.getRelation(ta, tb) == "ally"
end

---判断两个玩家或阵营是否互为敌对
---@param a integer|string
---@param b integer|string
---@return boolean
function Team.areEnemies(a, b)
    local ta = type(a) == "number" and _playerTeam[a] or a
    local tb = type(b) == "number" and _playerTeam[b] or b
    return Team.getRelation(ta, tb) == "enemy"
end

---把当前阵营关系同步应用到底层引擎玩家同盟状态（有序遍历，防异步）
function Team.applyAlliances()
    if Bridge.Player == nil or type(Bridge.Player.setAlliance) ~= "function" then
        return
    end
    local pids = {}
    for pid in Bridge.Util.safePairs(_playerTeam) do
        pids[#pids + 1] = pid
    end
    table.sort(pids)
    for i = 1, #pids do
        local pidA = pids[i]
        local pA = Bridge.Player.get(pidA)
        for j = i + 1, #pids do
            local pidB = pids[j]
            local pB = Bridge.Player.get(pidB)
            if pA ~= nil and pB ~= nil then
                local allied = Team.areAllies(pidA, pidB)
                Bridge.Player.setAlliance(pA, pB, allied)
            end
        end
    end
end

---读取玩家或阵营的出生/复活点坐标（无配置返回 0, 0）
---@param pidOrTeam integer|string
---@param slotIdx integer|nil
---@return number x, number y
function Team.getSpawnPoint(pidOrTeam, slotIdx)
    local teamId = type(pidOrTeam) == "number" and _playerTeam[pidOrTeam] or pidOrTeam
    local def = teamId ~= nil and _teams[teamId] or nil
    if def == nil or #def.spawns == 0 then
        return 0, 0
    end
    local idx = slotIdx
    if idx == nil and type(pidOrTeam) == "number" then
        idx = 1
        for i = 1, #def.players do
            if def.players[i] == pidOrTeam then
                idx = i
                break
            end
        end
    end
    idx = idx or 1
    local pt = def.spawns[((idx - 1) % #def.spawns) + 1]
    return pt.x or pt[1] or 0, pt.y or pt[2] or 0
end

---预设：PvE 合作模式（人类同盟 vs 电脑敌人）
function Team.presetPvE(humanPids, enemyPids, opts)
    Team.reset()
    opts = opts or {}
    Team.define("allies", { name = "守望阵营", spawns = opts.allySpawns or {} })
    Team.define("enemies", { name = "敌对势力", spawns = opts.enemySpawns or {} })
    Team.setRelation("allies", "enemies", "enemy")
    for i = 1, #(humanPids or {}) do
        Team.assignPlayer(humanPids[i], "allies")
    end
    for i = 1, #(enemyPids or {}) do
        Team.assignPlayer(enemyPids[i], "enemies")
    end
    Team.applyAlliances()
end

---预设：生存乱斗模式（每人独立阵营，彼此敌对或可指定同盟）
function Team.presetFFA(pids, opts)
    Team.reset()
    opts = opts or {}
    local spawns = opts.spawns or {}
    for i = 1, #(pids or {}) do
        local pid = pids[i]
        local tid = "solo_" .. tostring(pid)
        local pt = spawns[((i - 1) % math.max(1, #spawns)) + 1]
        Team.define(tid, { name = "玩家" .. tostring(pid + 1), spawns = pt and { pt } or {} })
        Team.assignPlayer(pid, tid)
    end
    Team.applyAlliances()
end

---预设：双阵营对抗模式（A 队 vs B 队，可选第三方中立野怪）
function Team.presetTwoTeams(teamAPids, teamBPids, opts)
    Team.reset()
    opts = opts or {}
    Team.define("team_a", { name = opts.nameA or "红方", spawns = opts.spawnsA or {} })
    Team.define("team_b", { name = opts.nameB or "蓝方", spawns = opts.spawnsB or {} })
    Team.setRelation("team_a", "team_b", "enemy")
    for i = 1, #(teamAPids or {}) do
        Team.assignPlayer(teamAPids[i], "team_a")
    end
    for i = 1, #(teamBPids or {}) do
        Team.assignPlayer(teamBPids[i], "team_b")
    end
    if opts.neutralPids ~= nil then
        Team.define("neutral_creep", { name = "野怪" })
        for i = 1, #opts.neutralPids do
            Team.assignPlayer(opts.neutralPids[i], "neutral_creep")
        end
    end
    Team.applyAlliances()
end

---重置阵营配置（测试/新开局用）
function Team.reset()
    _teams = {}
    _teamOrder = {}
    _playerTeam = {}
    _relations = {}
end

return Team