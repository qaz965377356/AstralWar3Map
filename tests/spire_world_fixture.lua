-- Shared deterministic engine boundary for survival scenarios.
local function noop() end
local function makeWorld(activeUsers, opts)
    opts = opts or {}
    local w = {
        modules = {},
        deaths = {},
        leaves = {},
        chats = {},
        keyHandlers = {},
        finishedGames = {},
        reportedStats = {},
        errors = {},
        sync = {},
        timers = {},
        afterTimers = {},
        shakes = {},
        broadcasts = {},
        msgs = {},
        nextHid = 100,
        rngState = 13579,
    }
    local function nextRand()
        w.rngState = (w.rngState * 1103515245 + 12345) % 2147483648
        return w.rngState / 2147483648
    end

    local env = setmetatable({}, { __index = _G })
    function w.load(name)
        if name == "modes.defense" or name == "modules.defense" then
            error("forbidden defense require: " .. name, 2)
        end
        if w.modules[name] == nil then
            local path = assert(package.searchpath(name, package.path), "missing module: " .. name)
            w.modules[name] = assert(loadfile(path, "t", env))(name) or true
        end
        return w.modules[name]
    end
    env.require = w.load

    local users = activeUsers or { 0, 1 }
    local serverStore = opts.serverStore or {}
    w.serverStore = serverStore

    local uiAvailable = opts.uiAvailable == true
    local uiFrames = {}
    local uiMock = {
        Anchor = { TOP_LEFT = 0, TOP = 1, TOP_RIGHT = 2, LEFT = 3, CENTER = 4, RIGHT = 5, BOTTOM_LEFT = 6, BOTTOM = 7, BOTTOM_RIGHT = 8 },
        Align = { LEFT_TOP = 0, TOP = 1, RIGHT_TOP = 2, LEFT = 3, CENTER = 4, RIGHT = 5 },
        Event = { CLICK = 1, ENTER = 2, LEAVE = 3 },
        isAvailable = function() return uiAvailable end,
        isWindowActive = function() return true end,
        getGameUI = function() return { name = "GAME_UI" } end,
        getPortrait = function() return nil end,
        getFrameParent = function(f) return type(f) == "table" and f.parent or nil end,
        getFrameRect = function() return nil end,
        findSimpleFrame = function() return nil end,
        findChildrenByPattern = function() return {} end,
        setPortraitVisible = noop,
        setSimpleFrameVisible = noop,
        onEvent = function(f, ev, fn)
            if type(f) == "table" then f.events = f.events or {}; f.events[ev] = fn end
        end,
        createActionButton = function(name, parent, tex, width, height, fn)
            local f = { name = name, parent = parent, tex = tex, w = width, h = height, onClickFn = fn, visible = true, kind = "ACTION_BTN" }
            uiFrames[#uiFrames + 1] = f
            return f
        end,
        createBackdrop = function(name, parent, tex, width, height)
            local f = { name = name, parent = parent, tex = tex, w = width, h = height, visible = true, kind = "BACKDROP" }
            uiFrames[#uiFrames + 1] = f
            return f
        end,
        createText = function(name, parent, txt, size, align, width, height)
            local f = { name = name, parent = parent, text = txt, font = size, align = align, w = width, h = height, visible = true, kind = "TEXT" }
            uiFrames[#uiFrames + 1] = f
            return f
        end,
        createButton = function(name, parent, width, height)
            local f = { name = name, parent = parent, w = width, h = height, visible = true, kind = "BUTTON" }
            uiFrames[#uiFrames + 1] = f
            return f
        end,
        setAbsPos = noop,
        setRelPos = noop,
        setSize = function(f, nw, nh)
            if type(f) == "table" then f.w = nw; f.h = nh end
        end,
        setText = function(f, txt)
            if type(f) == "table" then f.text = txt end
        end,
        setTexture = function(f, tex)
            if type(f) == "table" then f.tex = tex end
        end,
        setAlpha = noop,
        setVisible = function(f, v)
            if type(f) == "table" then f.visible = v == true end
        end,
        setIgnoreTrackEvents = noop,
        onClick = function(f, fn)
            if type(f) == "table" then f.onClickFn = fn end
        end,
        onHover = noop,
        setVertexColor = noop,
        show = function(f, v)
            if type(f) == "table" then f.visible = v == true end
        end,
    }
    w.uiFrames = uiFrames

    w.modules["bridge.engine_bridge"] = {
        DEBUG_MODE = false,
        japi = {
            DzCreateFrameByTagName = function(tag, name, parent)
                local f = { tag = tag, name = name, parent = parent, visible = true, kind = tag }
                uiFrames[#uiFrames + 1] = f
                return f
            end,
            DzFrameSetAllPoints = noop,
            DzFrameSetSize = noop,
            DzFrameSetText = noop,
            DzFrameSetTexture = noop,
            DzFrameSetAlpha = noop,
            DzFrameShow = noop,
        },
        Log = { info = noop, warn = noop, error = function(m) w.errors[#w.errors + 1] = m end },
        Util = { safePairs = pairs, s2id = function(s) return s end, colorText = function(_, s) return s end },
        Random = {
            int = function(lo, hi)
                if hi <= lo then return lo end
                return lo + math.floor(nextRand() * (hi - lo + 1)) % (hi - lo + 1)
            end,
            float = function(lo, hi)
                return lo + nextRand() * ((hi or 1) - (lo or 0))
            end,
        },
        Player = {
            endGame = function()
                w.exits = (w.exits or 0) + 1
                return true
            end,
            get = function(i) return i end,
            idOf = function(p) return p end,
            owner = function(u) return u and u.owner or 0 end,
            activeUsers = function() return users end,
            localPlayer = function() return users[1] or 0 end,
            localId = function() return users[1] or 0 end,
            isLocal = function(p) return p == (users[1] or 0) end,
            setAlliance = noop,
            msg = function(p, text) w.msgs[#w.msgs + 1] = { pid = p, text = text } end,
            broadcast = function(text) w.broadcasts[#w.broadcasts + 1] = text end,
            shakeCamera = function(p, mag, vel, dur)
                w.shakes[#w.shakes + 1] = { pid = p, mag = mag, vel = vel, dur = dur }
            end,
            shakeAll = function(mag, vel, dur)
                w.shakes[#w.shakes + 1] = { all = true, mag = mag, vel = vel, dur = dur }
            end,
            finishGame = function(p, isVictory, msg, callEndGame)
                w.finishedGames[#w.finishedGames + 1] = {
                    pid = p,
                    isVictory = isVictory == true,
                    msg = msg,
                    callEndGame = callEndGame == true,
                }
                return true
            end,
        },
        Unit = {
            create = function(p, id, x, y, facing)
                w.nextHid = w.nextHid + 1
                return {
                    hid = w.nextHid, owner = p, id = id, facing = facing or 0,
                    hp = 500, maxHp = 500, dmg = 30, spd = 300,
                    x = x or 0, y = y or 0, str = 18, agi = 18, int = 18,
                    abilities = {}, paused = false,
                }
            end,
            remove = function(u) if u then u.hp = 0; u.removed = true end end,
            handleId = function(u) return u and u.hid or 0 end,
            typeId = function(u) return (u and not u.removed and u.id) and 1 or 0 end,
            isPaused = function(u) return u ~= nil and u.paused == true end,
            setPaused = function(u, flag) if u then u.paused = flag == true end end,
            isHero = function(u) return u and type(u.id) == "string" and u.id:match("^%u") ~= nil end,
            isAlive = function(u) return u ~= nil and not u.removed and (u.hp or 0) > 0 end,
            isEnemy = function(u, p) return u ~= nil and u.owner ~= p end,
            getXY = function(u) return u.x or 0, u.y or 0 end,
            setXY = function(u, x, y) if u then u.x = x; u.y = y end end,
            setXYKeepOrder = function(u, x, y) if u then u.x = x; u.y = y end end,
            getHp = function(u) return u and u.hp or 0 end,
            getMaxHp = function(u) return u and u.maxHp or 500 end,
            setHp = function(u, hp) if u then u.hp = hp end end,
            setMaxHp = function(u, mh, fill)
                if not u then return end
                u.maxHp = mh
                if fill then u.hp = mh end
            end,
            reviveHero = function(u, x, y)
                if not u then return end
                u.x = x or u.x
                u.y = y or u.y
                u.hp = math.max(1, math.floor((u.maxHp or 500) * 0.5))
            end,
            getState = function(u) return u.dmg end,
            baseDamageState = function() return 0 end,
            setBaseDamage = function(u, d) u.dmg = d end,
            getMoveSpeed = function(u) return u.spd end,
            setMoveSpeed = function(u, s) u.spd = s end,
            addAbility = function(u, abil) u.abilities[abil] = true end,
            removeAbility = function(u, abil) u.abilities[abil] = nil end,
            removeGuardPosition = function(u) u.guardRemoved = true end,
            issueAttackMove = function(u, x, y) u.attackMoved = { x = x, y = y } end,
            enableFly = function(u) u.flyEnabled = true end,
            setFlyHeight = function(u, h, spd) u.flyHeight = h; u.flySpeed = spd end,
            getFacing = function(u) return u.facing or 0 end,
            setFacing = function(u, deg) u.facing = deg end,
            setScale = noop,
            setAnimation = function(u, a)
                u.anim = a
                u.animLog = u.animLog or {}
                u.animLog[#u.animLog + 1] = a
            end,
            damage = function(src, tgt, amt)
                if tgt and tgt.hp > 0 then
                    tgt.hp = math.max(0, tgt.hp - amt)
                    if tgt.hp == 0 then
                        for i = 1, #w.deaths do w.deaths[i](tgt, src) end
                    end
                end
            end,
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
        Archive = {
            isServerAvailable = function() return true end,
            loadServer = function(p, k) return serverStore[tostring(p) .. ":" .. k] or "", 0 end,
            saveServer = function(p, k, v) serverStore[tostring(p) .. ":" .. k] = v; return true end,
            reportStat = function(p, k, v) w.reportedStats[#w.reportedStats + 1] = { pid = p, key = k, val = v }; return true end,
            isLocalFallbackAllowed = function() return false end,
        },
        Event = {
            onUnitDeath = function(fn) w.deaths[#w.deaths + 1] = fn end,
            onPlayerLeave = function(fn) w.leaves[#w.leaves + 1] = fn end,
            onChat = function(prefix, exact, fn)
                w.chats[#w.chats + 1] = { prefix = prefix, exact = exact == true, fn = fn }
            end,
            onKeyDown = function(vk, fn)
                w.keyHandlers[vk] = w.keyHandlers[vk] or {}
                w.keyHandlers[vk][#w.keyHandlers[vk] + 1] = fn
                return noop
            end,
            onEsc = noop,
            emit = noop,
        },
        Sync = {
            on = function(k, fn) w.sync[k] = fn end,
            send = function(k, payload)
                local fn = w.sync[k]
                if fn then fn(users[1] or 0, payload or "") end
            end,
        },
        UI = uiMock,
        PlaySoundSafe = noop,
        PlaySoundAt = noop,
        startCastSound = noop,
        onUnitSelected = noop,
        onUnitDeselected = noop,
        Effect = {
            _created = 0,
            _destroyed = 0,
            _active = 0,
            _timed = {},
            _floats = {},
            _labels = {},
            getTerrainZ = function() return 0 end,
            create = function(path, x, y, opt)
                w.B.Effect._created = w.B.Effect._created + 1
                w.B.Effect._active = w.B.Effect._active + 1
                return { path = path, x = x, y = y, opts = opt, alive = true }
            end,
            move = function(fx, x, y)
                if fx then fx.x = x; fx.y = y end
            end,
            setTransform = noop,
            timed = function(path, x, y, dur, scale, opt)
                w.B.Effect._timed[#w.B.Effect._timed + 1] = { path = path, x = x, y = y, dur = dur, scale = scale, opts = opt }
            end,
            floatText = function(txt, x, y, opt)
                w.B.Effect._floats[#w.B.Effect._floats + 1] = { txt = txt, x = x, y = y, opt = opt }
            end,
            staticLabel = function(txt, x, y, opt)
                local lbl = { txt = txt, x = x, y = y, opt = opt, alive = true }
                w.B.Effect._labels[#w.B.Effect._labels + 1] = lbl
                return lbl
            end,
            destroyLabel = function(lbl)
                if lbl then lbl.alive = false end
            end,
            destroy = function(fx)
                if fx and fx.alive then
                    fx.alive = false
                    w.B.Effect._destroyed = w.B.Effect._destroyed + 1
                    w.B.Effect._active = math.max(0, w.B.Effect._active - 1)
                end
            end,
            addAt = function() return {} end,
        },
        Timer = {
            every = function(dt, fn)
                local h = { dt = dt, fn = fn, cancelled = false, acc = 0 }
                h.cancel = function() h.cancelled = true end
                w.timers[#w.timers + 1] = h
                return h
            end,
            after = function(dt, fn)
                local h = { dt = dt, remain = dt, fn = fn, cancelled = false, fired = false }
                h.cancel = function() h.cancelled = true end
                w.afterTimers[#w.afterTimers + 1] = h
                return h
            end,
        },
    }
    w.B = w.modules["bridge.engine_bridge"]
    w.B.Random.real = w.B.Random.float
    w.B.Unit.damageTrue = w.B.Unit.damage

    -- 按英雄 ID 指定首次进化卡抽取，不要求某位英雄永远排在名单末尾。
    -- 保留游戏实际的分池、洗牌与刷新过程，只控制首次抽取的随机数。
    function w.evolutionRoll(pid, heroId, fusion)
        local cfg = w.load("config.spire_balance_cfg")
        local state = w.load("modes.astral_spire").getState()
        local owned = {}
        for _, p in ipairs(state.inheritedPassives[pid]) do owned[p.heroId] = true end
        local style = cfg.heroes[heroId].combatStyle
        local roll = fusion and 1 or (style == "melee" and 2 or 3)
        local first, index, target = nil, 0, nil
        local clears = tonumber(w.load("core.archive").get(pid, "clears")) or 0
        for _, id in ipairs(cfg.skillHeroOrder) do
            local need = cfg.heroes[id].requiresClears
            local locked = need ~= nil and clears < need
            if id ~= state.heroChoices[pid] and not locked then
                if not owned[id] and not first then first = id end
                if (fusion and not owned[id]) or (not fusion and id ~= first and cfg.heroes[id].combatStyle == style) then
                    index = index + 1
                    if id == heroId then target = index end
                end
            end
        end
        assert(target, "missing evolution candidate " .. heroId)
        local calls = 0
        return function(lo, hi)
            calls = calls + 1
            if calls == roll then
                assert(target >= lo and target <= hi)
                return target
            end
            return calls == 1 and lo or hi
        end
    end

    function w.killUnit(u, killer)
        if not u or u.hp <= 0 then return end
        u.hp = 0
        for i = 1, #w.deaths do
            w.deaths[i](u, killer)
        end
    end

    function w.step(dt)
        local step = 0.25
        local elapsed = 0
        while elapsed + 1e-9 < dt do
            local d = math.min(step, dt - elapsed)
            elapsed = elapsed + d
            local nEvery = #w.timers
            for i = 1, nEvery do
                local t = w.timers[i]
                if t and not t.cancelled then
                    t.acc = t.acc + d
                    while t.acc + 1e-9 >= t.dt and not t.cancelled do
                        t.acc = t.acc - t.dt
                        t.fn()
                    end
                end
            end
            local nAfter = #w.afterTimers
            for i = 1, nAfter do
                local a = w.afterTimers[i]
                if a and not a.cancelled and not a.fired then
                    a.remain = a.remain - d
                    if a.remain <= 1e-9 then
                        a.fired = true
                        a.fn()
                    end
                end
            end
        end
    end

    return w
end
return makeWorld
