---[L2] 数据驱动的局外成长系统
---连接 core.archive / core.attr_manager / core.event_bus / core.match_state：
---读取玩家存档 -> 注入持久化属性源 -> 胜利通关自动记次存盘；
---提供只读 -meta 查询与严格限单人 DEBUG_MODE 的 -meta_win / -meta_reset 调试指令。

local Bridge = require "bridge.engine_bridge"
local Archive = require "core.archive"
local AttrManager = require "core.attr_manager"
local Events = require "core.event_bus"
local Match = require "core.match_state"

---@class MetaProgression
local Meta = {}

local _cfg = {
    mapKey = "default_map",
    version = 1,
    maxClears = 50,
    allStatsPerClear = 2,
    attrSourceKey = "meta_progression",
    winResult = "victory",
    schema = {
        clears = { type = "int", default = 0, min = 0, max = 50 },
    },
    milestones = {},
    archiveBossRewards = {},
    computeBonus = nil,
}

local _inited = false
local _eventsBound = false
local _matchBound = false
local _chatBound = false
local _grantedMatchOver = false

local function showToPlayer(player, msg)
    if player ~= nil and type(Bridge.Player.msg) == "function" then
        Bridge.Player.msg(player, msg, 6)
    elseif type(Bridge.Player.broadcast) == "function" then
        Bridge.Player.broadcast(msg, 6)
    end
end

---配置局外成长规则并同步到底层存档 Schema
---@param opts table|nil
function Meta.configure(opts)
    opts = opts or {}
    if opts.mapKey ~= nil then
        _cfg.mapKey = opts.mapKey
    end
    if opts.version ~= nil then
        _cfg.version = opts.version
    end
    if opts.maxClears ~= nil then
        _cfg.maxClears = opts.maxClears
    end
    if opts.allStatsPerClear ~= nil then
        _cfg.allStatsPerClear = opts.allStatsPerClear
    end
    if opts.attrSourceKey ~= nil then
        _cfg.attrSourceKey = opts.attrSourceKey
    end
    if opts.winResult ~= nil then
        _cfg.winResult = opts.winResult
    end
    if opts.computeBonus ~= nil then
        _cfg.computeBonus = opts.computeBonus
    end
    if type(opts.milestones) == "table" then
        _cfg.milestones = opts.milestones
    end
    if type(opts.archiveBossRewards) == "table" then
        _cfg.archiveBossRewards = opts.archiveBossRewards
    end
    if type(opts.schema) == "table" then
        _cfg.schema = opts.schema
    else
        _cfg.schema = {
            clears = { type = "int", default = 0, min = 0, max = _cfg.maxClears },
        }
    end
    Archive.configure({
        mapKey = _cfg.mapKey,
        version = _cfg.version,
        schema = _cfg.schema,
    })
end

---读取某玩家存档记录（包含 clears 等字段）
---@param pid integer
---@return table
function Meta.getRecord(pid)
    return Archive.getAll(pid)
end

---计算某玩家当前的局外属性加成表（主线通关加成 + 秘境首领额外加成）
---@param pid integer
---@return table
function Meta.getBonus(pid)
    local rec = Archive.getAll(pid)
    if type(_cfg.computeBonus) == "function" then
        return _cfg.computeBonus(rec, _cfg) or {}
    end
    local bonus = {}
    local clears = math.max(0, math.min(_cfg.maxClears, tonumber(rec.clears) or 0))
    local per = _cfg.allStatsPerClear or 0
    local stat = clears * per
    if stat > 0 then
        bonus.str = stat
        bonus.agi = stat
        bonus.int = stat
    end

    local bossRewards = _cfg.archiveBossRewards or {}
    local bossMask = math.max(0, math.floor(tonumber(rec.bossMask) or 0))
    for idx = 1, #bossRewards do
        local rw = bossRewards[idx]
        if rw ~= nil then
            local bClears = math.max(0, math.min(rw.maxClears or 20, tonumber(rec[rw.field]) or 0))
            if bClears > 0 and type(rw.perClear) == "table" then
                for k, v in pairs(rw.perClear) do
                    bonus[k] = (bonus[k] or 0) + v * bClears
                end
            end
            local bitVal = math.floor(2 ^ (idx - 1))
            local clearedFlag = (bClears > 0) or (math.floor(bossMask / bitVal) % 2 == 1)
            if clearedFlag and type(rw.firstClear) == "table" then
                for k, v in pairs(rw.firstClear) do
                    bonus[k] = (bonus[k] or 0) + v
                end
            end
        end
    end
    return bonus
end

---将玩家局外属性写入 AttrManager 独立来源并重算（存在英雄时同步到底层属性）
---@param pid integer
---@return table bonus
function Meta.applyToPlayer(pid)
    if pid == nil then
        return {}
    end
    local bonus = Meta.getBonus(pid)
    AttrManager.setSource(pid, _cfg.attrSourceKey, bonus)
    AttrManager.recalc(pid)
    return bonus
end

---将全量已加载玩家应用局外加成
function Meta.applyAll()
    local users = Bridge.Player.activeUsers()
    for i = 1, #users do
        Meta.applyToPlayer(Bridge.Player.idOf(users[i]))
    end
end

---读取局外成长只读配置快照
---@return { mapKey:string, maxClears:integer, allStatsPerClear:number, winResult:string }
function Meta.getConfig()
    return {
        mapKey = _cfg.mapKey,
        maxClears = _cfg.maxClears or 50,
        allStatsPerClear = _cfg.allStatsPerClear or 0,
        winResult = _cfg.winResult or "victory",
    }
end

---统计非负整数位掩码中 1 的个数（纯 Lua 5.3 算术，不依赖 bit32）
---@param mask integer
---@param maxBits integer|nil
---@return integer
function Meta.countBits(mask, maxBits)
    local n = math.max(0, math.floor(tonumber(mask) or 0))
    local limit = maxBits or 16
    local cnt = 0
    for _ = 1, limit do
        if n <= 0 then
            break
        end
        if n % 2 == 1 then
            cnt = cnt + 1
        end
        n = math.floor(n / 2)
    end
    return cnt
end

---为玩家某整型字段置入指定二进制位（幂等；0 基 bitIndex）并存盘
---@param pid integer
---@param field string
---@param bitIndex integer 0..15
---@return integer newMask
function Meta.recordFlagBit(pid, field, bitIndex)
    if pid == nil or type(field) ~= "string" then
        return 0
    end
    local idx = math.max(0, math.min(15, math.floor(tonumber(bitIndex) or 0)))
    local cur = math.max(0, math.floor(tonumber(Archive.get(pid, field)) or 0))
    local bitVal = math.floor(2 ^ idx)
    if math.floor(cur / bitVal) % 2 == 0 then
        cur = cur + bitVal
        Archive.set(pid, field, cur)
        Archive.save(pid)
    end
    return cur
end

---若新值大于历史档案值，则更新该最大值字段并存盘
---@param pid integer
---@param field string
---@param value number
---@return number
function Meta.recordMaxField(pid, field, value)
    if pid == nil or type(field) ~= "string" then
        return 0
    end
    local v = math.floor(tonumber(value) or 0)
    local cur = math.floor(tonumber(Archive.get(pid, field)) or 0)
    if v > cur then
        Archive.set(pid, field, v)
        Archive.save(pid)
        return v
    end
    return cur
end

---获取玩家已解锁的局外里程碑特权与下一档目标（GP2）
---@param pid integer
---@return table { unlocked:table[], next:table|nil, merged:table }
function Meta.getMilestones(pid)
    local rec = Archive.getAll(pid)
    local clears = math.max(0, tonumber(rec.clears) or 0)
    local list = _cfg.milestones or {}
    local unlocked = {}
    local nextItem = nil
    local merged = {
        startRerollStones = 0,
        startGold = 0,
        freeTalentRerolls = 0,
        autoLoot = false,
    }
    for i = 1, #list do
        local m = list[i]
        if clears >= (m.clears or 0) then
            unlocked[#unlocked + 1] = m
            merged.startRerollStones = merged.startRerollStones + (m.startRerollStones or 0)
            merged.startGold = merged.startGold + (m.startGold or 0)
            merged.freeTalentRerolls = merged.freeTalentRerolls + (m.freeTalentRerolls or 0)
            if m.autoLoot then
                merged.autoLoot = true
            end
        elseif nextItem == nil then
            nextItem = m
        end
    end
    return {
        unlocked = unlocked,
        next = nextItem,
        merged = merged,
    }
end

---获取当前存档存储模式（服务端 / 单人本地降级 / 内存）
---@return string "server"|"local_debug"|"memory"
function Meta.getStorageMode()
    if Bridge.Archive ~= nil then
        if type(Bridge.Archive.isServerAvailable) == "function" and Bridge.Archive.isServerAvailable() then
            return "server"
        end
        if type(Bridge.Archive.isLocalFallbackAllowed) == "function" and Bridge.Archive.isLocalFallbackAllowed() then
            return "local_debug"
        end
    end
    return "memory"
end

---授予指定秘境 BOSS（1..3）通关记录、置位首通徽记并立刻刷新玩家永久属性
---@param pid integer
---@param bossIndex integer
---@return boolean
function Meta.grantArchiveBossClear(pid, bossIndex)
    if pid == nil then
        return false
    end
    local idx = math.floor(tonumber(bossIndex) or 0)
    local rw = (_cfg.archiveBossRewards or {})[idx]
    if rw == nil or type(rw.field) ~= "string" then
        return false
    end
    Archive.increment(pid, rw.field, 1)
    Meta.recordFlagBit(pid, "bossMask", idx - 1)
    Meta.applyToPlayer(pid)
    Events.emit("ON_META_UPDATED", {
        pid = pid,
        record = Meta.getRecord(pid),
        bonus = Meta.getBonus(pid),
    })
    return true
end

---获取玩家秘境首领通关摘要（供档案商店与局外成长面板展示）
---@param pid integer
---@return table[]
function Meta.getArchiveBossSummary(pid)
    local rec = Meta.getRecord(pid)
    local bossRewards = _cfg.archiveBossRewards or {}
    local bossMask = math.max(0, math.floor(tonumber(rec.bossMask) or 0))
    local out = {}
    for idx = 1, #bossRewards do
        local rw = bossRewards[idx]
        if rw ~= nil then
            local cnt = math.max(0, math.floor(tonumber(rec[rw.field]) or 0))
            local bitVal = math.floor(2 ^ (idx - 1))
            local firstDone = (cnt > 0) or (math.floor(bossMask / bitVal) % 2 == 1)
            out[#out + 1] = {
                index = idx,
                id = rw.id,
                name = rw.name,
                clears = cnt,
                maxClears = rw.maxClears or 20,
                firstCleared = firstDone,
                perClear = rw.perClear,
                firstClear = rw.firstClear,
            }
        end
    end
    return out
end

---增加一次（或 delta 次）通关次数、立刻存盘并刷新属性
---@param pid integer
---@param delta integer|nil
---@return boolean
function Meta.grantClear(pid, delta)
    if pid == nil then
        return false
    end
    Archive.increment(pid, "clears", delta or 1)
    Archive.save(pid)
    Meta.applyToPlayer(pid)
    Events.emit("ON_META_UPDATED", {
        pid = pid,
        record = Meta.getRecord(pid),
        bonus = Meta.getBonus(pid),
    })
    return true
end

local function formatSummary(pid)
    local rec = Meta.getRecord(pid)
    local bonus = Meta.getBonus(pid)
    local clears = math.floor((tonumber(rec.clears) or 0) + 0.5)
    local per = math.floor((bonus.str or 0) + 0.5)
    return string.format("|cffffd700[局外成长]|r 通关次数：%d / %d，当前全属性 +%d",
        clears, math.floor((_cfg.maxClears or 50) + 0.5), per)
end

---获取玩家简短局外成长摘要文本（供面板展示）
---@param pid integer
---@return string
function Meta.getSummaryText(pid)
    local rec = Meta.getRecord(pid)
    local bonus = Meta.getBonus(pid)
    return string.format("通关%d/%d次 · 全属性+%d",
        math.floor((tonumber(rec.clears) or 0) + 0.5),
        math.floor((_cfg.maxClears or 50) + 0.5),
        math.floor((bonus.str or 0) + 0.5))
end

local function isSinglePlayerDebug()
    return Bridge.DEBUG_MODE == true and #Bridge.Player.activeUsers() <= 1
end

local function bindEvents()
    if not _eventsBound then
        _eventsBound = true

        Events.on("ON_HERO_CREATED", function(ev)
            if ev ~= nil and ev.pid ~= nil then
                Meta.applyToPlayer(ev.pid)
            end
        end, 10)

        Events.on("ON_HERO_REVIVED", function(ev)
            if ev ~= nil and ev.pid ~= nil then
                Meta.applyToPlayer(ev.pid)
            end
        end, 10)
    end

    if not _matchBound then
        _matchBound = true
        Match.onFinish(function(result)
            if _grantedMatchOver then
                return
            end
            if result ~= _cfg.winResult then
                return
            end
            _grantedMatchOver = true
            local users = Bridge.Player.activeUsers()
            for i = 1, #users do
                local p = users[i]
                local pid = Bridge.Player.idOf(p)
                Meta.grantClear(pid, 1)
                local status = Archive.lastSaveSucceeded(pid) and "永久加成已保存" or "未能保存本局进度"
                showToPlayer(p, "|cff4ade80[局外成长]|r 本局通关！" .. status .. "  " .. Meta.getSummaryText(pid))
            end
        end)
    end
end

local function bindChatCommands()
    if _chatBound then
        return
    end
    if Bridge.Event == nil or type(Bridge.Event.onChat) ~= "function" then
        return
    end
    _chatBound = true

    Bridge.Event.onChat("-meta", true, function(p)
        if p == nil then
            return
        end
        local pid = Bridge.Player.idOf(p)
        showToPlayer(p, formatSummary(pid))
    end)

    Bridge.Event.onChat("-meta_win", true, function(p)
        if p == nil then
            return
        end
        if not isSinglePlayerDebug() then
            showToPlayer(p, "|cfff87171[局外成长]|r -meta_win 仅限单人调试模式使用")
            return
        end
        local pid = Bridge.Player.idOf(p)
        Meta.grantClear(pid, 1)
        showToPlayer(p, "|cff4ade80[调试]|r 模拟通关+1 -> " .. Meta.getSummaryText(pid))
    end)

    Bridge.Event.onChat("-meta_reset", true, function(p)
        if p == nil then
            return
        end
        if not isSinglePlayerDebug() then
            showToPlayer(p, "|cfff87171[局外成长]|r -meta_reset 仅限单人调试模式使用")
            return
        end
        local pid = Bridge.Player.idOf(p)
        Archive.resetPlayer(pid)
        Meta.applyToPlayer(pid)
        Events.emit("ON_META_UPDATED", {
            pid = pid,
            record = Meta.getRecord(pid),
            bonus = Meta.getBonus(pid),
        })
        showToPlayer(p, "|cfffb923c[调试]|r 局外成长已清零 -> " .. Meta.getSummaryText(pid))
    end)
end

---初始化局外成长系统（加载存档 + 绑定出生/复活/结算与指令）
---@param opts table|nil
function Meta.init(opts)
    if opts ~= nil then
        Meta.configure(opts)
    else
        Meta.configure(_cfg)
    end
    _grantedMatchOver = false
    bindEvents()
    bindChatCommands()
    if not _inited then
        _inited = true
    end
    Archive.loadAll(function()
        Meta.applyAll()
    end)
end

function Meta.reset()
    _inited = false
    _grantedMatchOver = false
end

return Meta
