---[L1] 联机安全存档内核（64 字节自动分片 + 校验和 + 防异步同步）
---支持两种持久化后端：
---  1) 平台服务端存档（Bridge.Archive.saveServer / loadServer，按有序玩家列表全端一致读取）
---  2) 仅单人 DEBUG_MODE 下自动降级到本地文件（logs/meta_<mapKey>.dat），多人严格禁用防异步
---同时提供 UiSync("archiveSync") 通道供未来异步源经同步校验后安全提交。

local Bridge = require "bridge.engine_bridge"
local UiSync = require "core.ui_sync"
local EventBus = require "core.event_bus"

---@class CoreArchive
local Archive = {}

local function iterPairs(tbl)
    return (Bridge.Util ~= nil and type(Bridge.Util.safePairs) == "function" and Bridge.Util.safePairs or pairs)(tbl)
end

local _cfg = {
    mapKey = "default",
    version = 1,
    shardLimit = 56, -- 加上分片头 "sNN/MM:" 后严格 <= 64 字节
    allowLocalFallback = true,
    localPath = nil,
    schema = {},
}
local _records = {}
local _saveResults = {}
local _activeBank = {}
local _syncRegistered = false
local _loaded = false

local function escapeStr(s)
    s = tostring(s)
    s = string.gsub(s, "%%", "%%25")
    s = string.gsub(s, ";", "%%3B")
    s = string.gsub(s, "=", "%%3D")
    s = string.gsub(s, "|", "%%7C")
    s = string.gsub(s, "\n", "%%0A")
    s = string.gsub(s, "\r", "%%0D")
    return s
end

local function unescapeStr(s)
    s = string.gsub(s, "%%0D", "\r")
    s = string.gsub(s, "%%0A", "\n")
    s = string.gsub(s, "%%7C", "|")
    s = string.gsub(s, "%%3D", "=")
    s = string.gsub(s, "%%3B", ";")
    s = string.gsub(s, "%%25", "%%")
    return s
end

---纯整数滚动校验和（兼容 Lua 5.3 / 5.5，无需 bit32）
local function computeChecksum(payload)
    local h = 5381
    for i = 1, #payload do
        local b = string.byte(payload, i)
        h = (h * 33 + b + i) % 65536
    end
    return string.format("%04x", h)
end

local function clampValue(def, rawVal)
    local t = def.type or "int"
    if t == "int" then
        local n = tonumber(rawVal)
        if n == nil then
            n = def.default or 0
        else
            n = math.floor(n)
        end
        if def.min ~= nil and n < def.min then n = def.min end
        if def.max ~= nil and n > def.max then n = def.max end
        return n
    elseif t == "bool" then
        if rawVal == true or rawVal == "1" or rawVal == 1 then
            return true
        elseif rawVal == false or rawVal == "0" or rawVal == 0 then
            return false
        end
        return def.default == true
    elseif t == "str" then
        local s = rawVal ~= nil and tostring(rawVal) or tostring(def.default or "")
        if def.maxLen ~= nil and #s > def.maxLen then
            s = string.sub(s, 1, def.maxLen)
        end
        return s
    end
    return rawVal
end

local function makeDefaults(schema)
    local rec = {}
    local keys = {}
    for k in iterPairs(schema or {}) do
        keys[#keys + 1] = k
    end
    table.sort(keys)
    for i = 1, #keys do
        local k = keys[i]
        rec[k] = clampValue(schema[k], schema[k].default)
    end
    return rec
end

local function sortedSchemaKeys(schema)
    local keys = {}
    for k in iterPairs(schema or {}) do
        keys[#keys + 1] = k
    end
    table.sort(keys)
    return keys
end

---将玩家存档表编码为带版本和校验和的紧凑字符串
---@param record table
---@param schema table|nil
---@param version integer|nil
---@return string
function Archive.encode(record, schema, version)
    local sch = schema or _cfg.schema
    local ver = math.floor(tonumber(version) or _cfg.version or 1)
    local parts = { "v" .. tostring(ver) }
    local keys = sortedSchemaKeys(sch)
    for i = 1, #keys do
        local k = keys[i]
        local def = sch[k]
        local rawVal = def.default
        if record ~= nil and record[k] ~= nil then
            rawVal = record[k]
        end
        local val = clampValue(def, rawVal)
        local encodedVal
        if (def.type or "int") == "bool" then
            encodedVal = val and "1" or "0"
        elseif def.type == "str" then
            encodedVal = escapeStr(val)
        else
            encodedVal = tostring(val)
        end
        parts[#parts + 1] = k .. "=" .. encodedVal
    end
    local body = table.concat(parts, ";")
    local h = computeChecksum(body)
    return body .. ";h=" .. h
end

---解码并验签紧凑存档字符串（非法或篡改返回 nil, reason）
---@param raw string|nil
---@param schema table|nil
---@return table|nil record, string|nil err
function Archive.decode(raw, schema)
    if type(raw) ~= "string" or raw == "" then
        return nil, "empty"
    end
    local sch = schema or _cfg.schema
    local body, hex = string.match(raw, "^(.-);h=([0-9a-fA-F]+)$")
    if body == nil or hex == nil then
        return nil, "missing_checksum"
    end
    if computeChecksum(body) ~= string.lower(hex) then
        return nil, "bad_checksum"
    end
    local verStr = string.match(body, "^v(%d+)")
    if verStr == nil then
        return nil, "missing_version"
    end

    local parsed = {}
    for token in string.gmatch(body, "[^;]+") do
        local k, v = string.match(token, "^([^=]+)=(.*)$")
        if k ~= nil then
            parsed[k] = v
        end
    end

    local rec = makeDefaults(sch)
    for k, def in iterPairs(sch) do
        if parsed[k] ~= nil then
            local rawVal = def.type == "str" and unescapeStr(parsed[k]) or parsed[k]
            rec[k] = clampValue(def, rawVal)
        end
    end
    return rec, nil
end

---将编码串切分为严格 <= 64 字节的分片（未超 shardLimit 时返回单元素数组）
---@param encoded string
---@param shardLimit integer|nil
---@return string[] shards
function Archive.splitShards(encoded, shardLimit)
    local limit = math.min(64, math.max(24, math.floor(shardLimit or _cfg.shardLimit or 56)))
    if #encoded <= limit then
        return { encoded }
    end
    -- 预留最长分片头 "s99/99:" = 7 字节，确保每片总字节 <= 64
    local chunkCap = math.max(16, math.min(limit, 64 - 7))
    local total = math.ceil(#encoded / chunkCap)
    local shards = {}
    for i = 1, total do
        local s = (i - 1) * chunkCap + 1
        local e = math.min(#encoded, i * chunkCap)
        shards[i] = string.format("s%d/%d:%s", i, total, string.sub(encoded, s, e))
    end
    return shards
end

local function shardKey(baseKey, idx)
    return baseKey .. "_" .. tostring(idx)
end

local function parseLocalMap(content)
    local map = {}
    if type(content) ~= "string" then
        return map
    end
    for line in string.gmatch(content, "[^\r\n]+") do
        local pidStr, payload = string.match(line, "^(%d+)%s*=%s*(.+)$")
        if pidStr ~= nil and payload ~= nil then
            map[tonumber(pidStr)] = payload
        end
    end
    return map
end

local function serializeLocalMap(map)
    local pids = {}
    for pid in iterPairs(map) do
        pids[#pids + 1] = pid
    end
    table.sort(pids)
    local lines = {}
    for i = 1, #pids do
        local pid = pids[i]
        lines[#lines + 1] = tostring(pid) .. "=" .. tostring(map[pid])
    end
    return table.concat(lines, "\n")
end

local function resolveLocalPath()
    if type(_cfg.localPath) == "string" and _cfg.localPath ~= "" then
        return _cfg.localPath
    end
    return "logs/meta_" .. tostring(_cfg.mapKey or "default") .. ".dat"
end

local function hasArchiveBridge()
    return Bridge.Archive ~= nil
end

local function loadFromServer(player)
    if not hasArchiveBridge() or type(Bridge.Archive.isServerAvailable) ~= "function"
        or not Bridge.Archive.isServerAvailable() then
        return nil
    end
    local single, code = Bridge.Archive.loadServer(player, _cfg.mapKey)
    if code ~= 0 then
        return nil
    end
    local prefix = _cfg.mapKey
    if single == "@b" then
        prefix = prefix .. "_b"
        _activeBank[player] = "b"
    elseif type(single) == "string" and single ~= "" and not string.match(single, "^s%d+/%d+:") then
        return single
    end
    if single ~= "@b" and single ~= nil then _activeBank[player] = "a" end
    -- 检查分片存储 <mapKey>_1, <mapKey>_2, ...
    local first, code1 = Bridge.Archive.loadServer(player, shardKey(prefix, 1))
    if code1 ~= 0 or type(first) ~= "string" then
        return nil
    end
    local idxStr, totalStr, body1 = string.match(first, "^s(%d+)/(%d+):(.*)$")
    local idx1, total = tonumber(idxStr), tonumber(totalStr)
    if idx1 ~= 1 or total == nil or total < 1 or total > 64 then
        return nil
    end
    local chunks = { body1 }
    for i = 2, total do
        local part, codeI = Bridge.Archive.loadServer(player, shardKey(prefix, i))
        if codeI ~= 0 or type(part) ~= "string" then
            return nil
        end
        local piStr, ptStr, pBody = string.match(part, "^s(%d+)/(%d+):(.*)$")
        if tonumber(piStr) ~= i or tonumber(ptStr) ~= total then
            return nil
        end
        chunks[i] = pBody
    end
    return table.concat(chunks)
end

local function saveToServer(player, encoded)
    if not hasArchiveBridge() or type(Bridge.Archive.isServerAvailable) ~= "function"
        or not Bridge.Archive.isServerAvailable() then
        return false
    end
    local shards = Archive.splitShards(encoded, _cfg.shardLimit)
    if #shards == 1 then
        return Bridge.Archive.saveServer(player, _cfg.mapKey, shards[1])
    end
    -- 先写非活动分片，全部成功后再切换主键。空值沿用旧版 A 组。
    if #shards > 64 then return false end
    local nextBank = _activeBank[player] == "a" and "b" or "a"
    local prefix = _cfg.mapKey .. (nextBank == "b" and "_b" or "")
    for i = 1, #shards do
        if not Bridge.Archive.saveServer(player, shardKey(prefix, i), shards[i]) then return false end
    end
    if not Bridge.Archive.saveServer(player, _cfg.mapKey, nextBank == "b" and "@b" or "") then return false end
    _activeBank[player] = nextBank
    return true
end

local function canUseLocalFallback()
    return _cfg.allowLocalFallback ~= false
        and hasArchiveBridge()
        and type(Bridge.Archive.isLocalFallbackAllowed) == "function"
        and Bridge.Archive.isLocalFallbackAllowed()
end

local function ensureSyncRegistered()
    if _syncRegistered then
        return
    end
    _syncRegistered = true
    UiSync.register("archiveSync", function(p, payload)
        if p == nil then
            return
        end
        local pid = Bridge.Player.idOf(p)
        local rec = Archive.decode(payload, _cfg.schema)
        if rec ~= nil then
            _records[pid] = rec
            EventBus.emit("ON_META_SYNCED", { pid = pid, record = rec })
        end
    end)
end

---配置存档模式与数据结构
---@param opts { mapKey:string, schema:table, version:integer|nil, shardLimit:integer|nil, allowLocalFallback:boolean|nil, localPath:string|nil }
function Archive.configure(opts)
    assert(type(opts) == "table" and type(opts.mapKey) == "string" and opts.mapKey ~= "",
        "Archive.configure requires mapKey")
    _cfg = {
        mapKey = opts.mapKey,
        schema = opts.schema or {},
        version = opts.version or 1,
        shardLimit = opts.shardLimit or 56,
        allowLocalFallback = opts.allowLocalFallback ~= false,
        localPath = opts.localPath,
    }
    _records = {}
    _saveResults = {}
    _activeBank = {}
    _loaded = false
    ensureSyncRegistered()
end

---为全部在线人类玩家加载存档（服务端直读或严格单人 DEBUG 本地文件降级）
---@param onReady fun()|nil
function Archive.loadAll(onReady)
    ensureSyncRegistered()
    local users = Bridge.Player.activeUsers()
    local pids = {}
    local byPidPlayer = {}
    for i = 1, #users do
        local p = users[i]
        local pid = Bridge.Player.idOf(p)
        pids[#pids + 1] = pid
        byPidPlayer[pid] = p
    end
    table.sort(pids)

    local localMap = nil
    if canUseLocalFallback() and type(Bridge.Archive.loadLocalFile) == "function" then
        local content = Bridge.Archive.loadLocalFile(resolveLocalPath())
        if content ~= nil then
            localMap = parseLocalMap(content)
        end
    end

    for i = 1, #pids do
        local pid = pids[i]
        local p = byPidPlayer[pid]
        local raw = loadFromServer(p)
        if raw == nil and localMap ~= nil then
            raw = localMap[pid]
        end
        local rec = Archive.decode(raw, _cfg.schema)
        if rec == nil then
            rec = makeDefaults(_cfg.schema)
        end
        _records[pid] = rec
    end
    _loaded = true
    EventBus.emit("ON_META_LOADED", { mapKey = _cfg.mapKey, pids = pids })
    if type(onReady) == "function" then
        onReady()
    end
end

---通过同步网关安全提交本机已编码存档（供异步本地数据源场景使用）
---@param pid integer
---@param raw string
function Archive.syncLocal(pid, raw)
    ensureSyncRegistered()
    local p = Bridge.Player.get(pid)
    if p ~= nil and type(Bridge.Player.isLocal) == "function" and Bridge.Player.isLocal(p) then
        UiSync.request("archiveSync", tostring(raw or ""))
    end
end

---读取某玩家的某项存档字段（不存在则返回 schema 默认值）
---@param pid integer
---@param field string
---@return any
function Archive.get(pid, field)
    local rec = _records[pid]
    if rec == nil then
        rec = makeDefaults(_cfg.schema)
        _records[pid] = rec
    end
    return rec[field]
end

---读取某玩家完整存档表快照
---@param pid integer
---@return table
function Archive.getAll(pid)
    local rec = _records[pid]
    if rec == nil then
        rec = makeDefaults(_cfg.schema)
        _records[pid] = rec
    end
    local copy = {}
    for k, v in iterPairs(rec) do
        copy[k] = v
    end
    return copy
end

---设置玩家存档字段（按 schema 裁剪范围）
---@param pid integer
---@param field string
---@param value any
---@return any clampedValue
function Archive.set(pid, field, value)
    local rec = _records[pid]
    if rec == nil then
        rec = makeDefaults(_cfg.schema)
        _records[pid] = rec
    end
    local def = _cfg.schema[field]
    if def ~= nil then
        value = clampValue(def, value)
    end
    rec[field] = value
    return value
end

---原子递增整型字段（按 schema max 钳制）
---@param pid integer
---@param field string
---@param delta integer|nil
---@return integer
function Archive.increment(pid, field, delta)
    local cur = tonumber(Archive.get(pid, field)) or 0
    return Archive.set(pid, field, cur + (delta or 1))
end

---保存指定玩家存档到服务端（或单人 DEBUG 本地降级文件）
---@param pid integer
---@return boolean
function Archive.save(pid)
    local rec = _records[pid]
    if rec == nil then
        return false
    end
    local encoded = Archive.encode(rec, _cfg.schema, _cfg.version)
    local p = Bridge.Player.get(pid)
    local saved = false
    if p ~= nil then
        saved = saveToServer(p, encoded)
    end
    if canUseLocalFallback() and type(Bridge.Archive.saveLocalFile) == "function" then
        local path = resolveLocalPath()
        local existing = Bridge.Archive.loadLocalFile(path)
        local map = parseLocalMap(existing)
        map[pid] = encoded
        local localOk = Bridge.Archive.saveLocalFile(path, serializeLocalMap(map))
        saved = saved or localOk
    end
    _saveResults[pid] = saved == true
    return saved
end

---仅用于展示回执，禁止作为同步玩法分支。
function Archive.lastSaveSucceeded(pid)
    return _saveResults[pid] == true
end

---保存全部在线人类玩家存档
function Archive.saveAll()
    local users = Bridge.Player.activeUsers()
    local pids = {}
    for i = 1, #users do
        pids[#pids + 1] = Bridge.Player.idOf(users[i])
    end
    table.sort(pids)
    for i = 1, #pids do
        Archive.save(pids[i])
    end
end

---清空并重置指定玩家存档（调试用）
---@param pid integer
function Archive.resetPlayer(pid)
    _records[pid] = makeDefaults(_cfg.schema)
    return Archive.save(pid)
end

function Archive.isLoaded()
    return _loaded
end

---清空内存存档状态（测试用）
function Archive.resetState()
    _records = {}
    _saveResults = {}
    _activeBank = {}
    _loaded = false
end

return Archive