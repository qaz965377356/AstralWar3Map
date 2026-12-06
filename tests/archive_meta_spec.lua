-- 存档系统与防守图通关局外成长验证（FW4）
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path

local function noop() end
local function eq(actual, expected, label)
    assert(actual == expected, (label or "value") .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual))
end

local function createWorld(opts)
    opts = opts or {}
    local users = opts.users or { 0 }
    local serverStore = opts.serverStore or {}
    local localFiles = opts.localFiles or {}
    local w = {
        modules = {},
        errors = {},
        chats = {},
        messages = {},
        sync = {},
        frames = {},
        frameByName = {},
        nextFrameId = 10,
    }
    local env = setmetatable({}, { __index = _G })
    function w.load(name)
        if w.modules[name] == nil then
            local path = assert(package.searchpath(name, package.path), "missing module: " .. name)
            w.modules[name] = assert(loadfile(path, "t", env))(name) or true
        end
        return w.modules[name]
    end
    env.require = w.load

    local B
    B = {
        DEBUG_MODE = opts.debugMode ~= false,
        Log = { info = noop, warn = noop, error = function(m) w.errors[#w.errors + 1] = m end },
        Util = { safePairs = pairs, s2id = function(x) return x end, colorText = function(_, s) return s end },
        Player = {
            get = function(i) return i end,
            idOf = function(p) return p end,
            owner = function(u) return u.owner end,
            activeUsers = function() return users end,
            localPlayer = function() return users[1] end,
            isLocal = function(p) return p == users[1] end,
            msg = function(p, text) w.messages[#w.messages + 1] = { p = p, text = text } end,
            broadcast = function(text) w.messages[#w.messages + 1] = { text = text } end,
        },
        Unit = {
            create = function(p, id, x, y)
                return { owner = p, id = id, hp = 500, maxHp = 500, dmg = 20, spd = 300,
                    x = x or 0, y = y or 0, str = 10, agi = 10, int = 10, abilities = {} }
            end,
            isHero = function(u) return u.id:match("^%u") ~= nil end,
            isAlive = function(u) return u ~= nil and u.hp > 0 end,
            getXY = function(u) return u.x, u.y end,
            getHp = function(u) return u.hp end,
            getMaxHp = function(u) return u.maxHp end,
            setHp = function(u, hp) u.hp = hp end,
            setMaxHp = function(u, mh) u.maxHp = mh end,
            getState = function(u) return u.dmg end,
            baseDamageState = function() return 0 end,
            setBaseDamage = function(u, d) u.dmg = d end,
            getMoveSpeed = function(u) return u.spd end,
            setMoveSpeed = function(u, s) u.spd = s end,
            addAbility = noop,
            removeAbility = noop,
            reviveHero = function(u, x, y) u.hp = u.maxHp; u.x, u.y = x, y end,
        },
        Hero = {
            getAttr = function(u, k) return u[k] or 10 end,
            setAttr = function(u, k, v) u[k] = v end,
            getStr = function(u) return u.str end,
            getAgi = function(u) return u.agi end,
            getInt = function(u) return u.int end,
            setStr = function(u, v) u.str = v end,
            setAgi = function(u, v) u.agi = v end,
            setInt = function(u, v) u.int = v end,
        },
        Sync = {
            on = function(k, fn) w.sync[k] = fn end,
            send = function(k, payload)
                if w.sync[k] then w.sync[k](users[1], payload) end
            end,
        },
        Event = {
            onChat = function(cmd, exact, fn)
                assert(type(exact) == "boolean", "Event.onChat 2nd arg must be boolean exact")
                assert(type(fn) == "function", "Event.onChat 3rd arg must be callback fn")
                w.chats[cmd] = fn
            end,
            onUnitDeath = noop,
        },
        Archive = {
            isServerAvailable = function() return opts.serverAvailable == true end,
            loadServer = function(p, key)
                local pStore = serverStore[p]
                if pStore ~= nil and pStore[key] ~= nil then
                    return pStore[key], 0
                end
                return nil, -1
            end,
            saveServer = function(p, key, val)
                serverStore[p] = serverStore[p] or {}
                serverStore[p][key] = val
                return true
            end,
            isLocalFallbackAllowed = function()
                return B.DEBUG_MODE == true and #users <= 1
            end,
            loadLocalFile = function(path) return localFiles[path] end,
            saveLocalFile = function(path, content) localFiles[path] = content; return true end,
        },
        UI = {
            isAvailable = function() return opts.uiAvailable == true end,
            Anchor = { CENTER = 4, LEFT = 3, TOP = 1, TOP_LEFT = 0, TOP_RIGHT = 2, BOTTOM = 7 },
            Align = { CENTER = 1, LEFT = 0, LEFT_TOP = 0 },
            Event = { CLICK = 1, ENTER = 2, LEAVE = 3 },
            getGameUI = function() return 1 end,
            createBackdrop = function(name)
                w.nextFrameId = w.nextFrameId + 1
                local f = { id = w.nextFrameId, name = name, visible = true, text = "" }
                w.frames[f.id] = f
                if name then w.frameByName[name] = f end
                return f.id
            end,
            createText = function(name, _, text)
                w.nextFrameId = w.nextFrameId + 1
                local f = { id = w.nextFrameId, name = name, visible = true, text = text or "" }
                w.frames[f.id] = f
                if name then w.frameByName[name] = f end
                return f.id
            end,
            setAbsPos = noop,
            setRelPos = noop,
            setAlpha = noop,
            setIgnoreTrackEvents = noop,
            setTexture = noop,
            setSize = function(id, width)
                if w.frames[id] then w.frames[id].w = width end
            end,
            setText = function(id, text)
                if w.frames[id] then w.frames[id].text = text end
            end,
            onEvent = noop,
            setVisible = function(id, v)
                if w.frames[id] then w.frames[id].visible = v end
            end,
        },
        japi = {
            DzCreateFrameByTagName = function(_, name)
                w.nextFrameId = w.nextFrameId + 1
                local f = { id = w.nextFrameId, name = name, visible = true, text = "" }
                w.frames[f.id] = f
                if name then w.frameByName[name] = f end
                return f.id
            end,
            DzFrameSetSize = noop,
            DzFrameSetAllPoints = noop,
        },
    }
    w.modules["bridge.engine_bridge"] = B
    w.B = B
    w.serverStore = serverStore
    w.localFiles = localFiles
    return w
end

local passed, failed = 0, 0
local function spec(name, fn)
    local ok, err = pcall(fn)
    if ok then
        passed = passed + 1
        print("PASS  " .. name)
    else
        failed = failed + 1
        print("FAIL  " .. name .. "\n      " .. tostring(err))
    end
end

spec("Archive encode/decode validates checksum and clamps out-of-range fields", function()
    local w = createWorld()
    local Archive = w.load("core.archive")
    local schema = {
        clears = { type = "int", default = 0, min = 0, max = 50 },
        flag = { type = "bool", default = false },
    }
    local raw = Archive.encode({ clears = 999, flag = true }, schema, 1)
    local rec, err = Archive.decode(raw, schema)
    assert(rec ~= nil and err == nil)
    eq(rec.clears, 50, "clamped max clears")
    eq(rec.flag, true)

    local tampered = raw:gsub("clears=50", "clears=49")
    local bad, badErr = Archive.decode(tampered, schema)
    eq(bad, nil)
    eq(badErr, "bad_checksum")
end)

spec("Archive 64-byte auto-sharding persists multi-shard payload and reassembles cleanly", function()
    local serverStore = {}
    local w = createWorld({ users = { 0 }, serverAvailable = true, serverStore = serverStore })
    local Archive = w.load("core.archive")
    local schema = {
        note = { type = "str", default = "" },
        clears = { type = "int", default = 0, min = 0, max = 50 },
    }
    Archive.configure({ mapKey = "long_save", schema = schema, shardLimit = 48 })
    Archive.loadAll()
    Archive.set(0, "note", string.rep("abcdefghij", 10))
    Archive.set(0, "clears", 12)
    eq(Archive.save(0), true)

    local pStore = serverStore[0]
    assert(pStore["long_save_1"] ~= nil and pStore["long_save_2"] ~= nil, "must shard over multiple keys")
    for k, v in pairs(pStore) do
        if type(v) == "string" and v ~= "" then
            assert(#v <= 64, "shard " .. k .. " exceeds 64 bytes: " .. #v)
        end
    end

    local w2 = createWorld({ users = { 0 }, serverAvailable = true, serverStore = serverStore })
    local Archive2 = w2.load("core.archive")
    Archive2.configure({ mapKey = "long_save", schema = schema, shardLimit = 48 })
    Archive2.loadAll()
    eq(Archive2.get(0, "clears"), 12)
    eq(Archive2.get(0, "note"), string.rep("abcdefghij", 10))
end)

spec("Local file fallback works only in single-player DEBUG_MODE and is blocked in multiplayer", function()
    local localFiles = {}
    local w1 = createWorld({ users = { 0 }, debugMode = true, serverAvailable = false, localFiles = localFiles })
    local A1 = w1.load("core.archive")
    A1.configure({ mapKey = "sp_test", schema = { clears = { type = "int", default = 0, min = 0, max = 50 } } })
    A1.loadAll()
    A1.set(0, "clears", 3)
    eq(A1.save(0), true)

    local w2 = createWorld({ users = { 0, 1 }, debugMode = true, serverAvailable = false, localFiles = localFiles })
    local A2 = w2.load("core.archive")
    A2.configure({ mapKey = "sp_test", schema = { clears = { type = "int", default = 0, min = 0, max = 50 } } })
    A2.loadAll()
    eq(A2.get(0, "clears"), 0, "multiplayer must ignore local fallback file")
    eq(A2.save(0), false, "multiplayer must refuse saving without server archive")
end)

spec("Defense MetaProgression: +2 all stats per victory, persists on spawn/revive, ignores defeat, caps at +100", function()
    local serverStore = {}
    -- 第1局：通关胜利 -> 存档 clears = 1 (+2 全属性)
    local w1 = createWorld({ users = { 0 }, serverAvailable = true, serverStore = serverStore })
    local MetaCfg = w1.load("config.meta_cfg")
    local Meta1 = w1.load("systems.meta_progression")
    local HeroReg1 = w1.load("systems.hero_registry")
    local Match1 = w1.load("core.match_state")

    Meta1.init(MetaCfg)
    HeroReg1.register({ id = "H001", unitType = "H001", name = "战士", primary = "str" })
    local h1 = HeroReg1.spawnHero(0, { id = "H001" })
    eq(h1.str, 10, "0 clears starts with +0 bonus")
    eq(Match1.finish("victory"), true)
    eq(Meta1.getRecord(0).clears, 1)
    eq(h1.str, 12)
    eq(h1.agi, 12)
    eq(h1.int, 12)

    -- 复活后仍保留局外加成
    h1.hp = 0
    HeroReg1.reviveHero(h1, 0, 0)
    eq(h1.str, 12)

    -- 第2局：读档开局自带 +2，战败不加次数
    local w2 = createWorld({ users = { 0 }, serverAvailable = true, serverStore = serverStore })
    local Meta2 = w2.load("systems.meta_progression")
    local HeroReg2 = w2.load("systems.hero_registry")
    local Match2 = w2.load("core.match_state")
    Meta2.init(w2.load("config.meta_cfg"))
    HeroReg2.register({ id = "H001", unitType = "H001", name = "战士", primary = "str" })
    local h2 = HeroReg2.spawnHero(0, { id = "H001" })
    eq(h2.str, 12, "persisted +2 from first victory")
    eq(Match2.finish("defeat"), true)
    eq(Meta2.getRecord(0).clears, 1, "defeat must not grant clear")

    -- 封顶校验（maxClears=50 -> 全属性 +100）
    local w3 = createWorld({ users = { 0 }, serverAvailable = true, serverStore = serverStore })
    local Archive3 = w3.load("core.archive")
    local Meta3 = w3.load("systems.meta_progression")
    Meta3.init(w3.load("config.meta_cfg"))
    Archive3.set(0, "clears", 50)
    Meta3.grantClear(0, 5)
    eq(Meta3.getRecord(0).clears, 50)
    eq(Meta3.getBonus(0).str, 100)
end)

spec("Chat -meta works everywhere; -meta_win / -meta_reset blocked outside single-player DEBUG_MODE", function()
    local serverStore = {}
    local wm = createWorld({ users = { 0, 1 }, debugMode = true, serverAvailable = true, serverStore = serverStore })
    local MetaM = wm.load("systems.meta_progression")
    MetaM.init(wm.load("config.meta_cfg"))
    wm.chats["-meta_win"](0)
    eq(MetaM.getRecord(0).clears, 0, "multiplayer must block -meta_win")
    wm.chats["-meta"](0)
    assert(#wm.messages >= 2)

    local ws = createWorld({ users = { 0 }, debugMode = true, serverAvailable = true, serverStore = serverStore })
    local MetaS = ws.load("systems.meta_progression")
    MetaS.init(ws.load("config.meta_cfg"))
    ws.chats["-meta_win"](0)
    eq(MetaS.getRecord(0).clears, 1)
    ws.chats["-meta_reset"](0)
    eq(MetaS.getRecord(0).clears, 0)
end)

spec("PanelMeta UI displays clears/progress/stats, updates on ON_META_UPDATED, and respects UiPool drawer mutex", function()
    local store = {}
    local w = createWorld({ users = { 0 }, debugMode = true, serverAvailable = true, serverStore = store, uiAvailable = true })
    local Meta = w.load("systems.meta_progression")
    local UiPool = w.load("ui_core.ui_pool")
    local PanelMeta = w.load("ui_core.panel_meta")
    local Match = w.load("core.match_state")

    Meta.init(w.load("config.meta_cfg"))
    PanelMeta.configure({
        title = "烈阳守望 · 局外成长",
        ruleText = "通关即成长",
    })
    UiPool.register("help", 999, { layer = 2, group = "drawer", visible = false })
    PanelMeta.init()

    local snap0 = PanelMeta.getSnapshot(0)
    eq(snap0.clears, 0)
    eq(snap0.storageMode, "server")
    assert(snap0.debugHint ~= "", "single-player debug shows debug hint")

    eq(UiPool.open("help"), true)
    eq(PanelMeta.toggle(), true)
    eq(PanelMeta.isVisible(), true)
    eq(UiPool.isVisible("help"), false, "opening meta closes other drawer modal")

    assert(w.frameByName["ui_core_meta_prog_title"].text:find("0 / 50", 1, true))
    assert(w.frameByName["ui_core_meta_bonus_val"].text:find("暂无", 1, true))

    eq(Match.finish("victory"), true)
    local snap1 = PanelMeta.getLastSnapshot()
    eq(snap1.clears, 1)
    assert(w.frameByName["ui_core_meta_prog_title"].text:find("1 / 50", 1, true), "UI updates live after victory")
    assert(w.frameByName["ui_core_meta_bonus_val"].text:find("力量 +2", 1, true))

    eq(PanelMeta.toggle(), false)
    eq(PanelMeta.isVisible(), false)

    -- 多人房快照不展示单人调试命令提示，且 storageMode 对内存降级标识正确
    local wm = createWorld({ users = { 0, 1 }, debugMode = true, serverAvailable = false, uiAvailable = false })
    wm.load("systems.meta_progression").init(wm.load("config.meta_cfg"))
    local PanelM = wm.load("ui_core.panel_meta")
    local snapM = PanelM.getSnapshot(0)
    eq(snapM.debugHint, "")
    eq(snapM.storageMode, "memory")
end)

print(string.format("\narchive_meta_spec: %d passed, %d failed", passed, failed))
if failed > 0 then
    os.exit(1)
end
