-- 《碎渊高塔 / Astral Spire》P0~P2 联机协同、爽感机制与三幕 Boss AI 回归测试
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path

local function noop() end
local function eq(a, b, label)
    assert(a == b, (label or "value") .. ": expected " .. tostring(b) .. ", got " .. tostring(a))
end

local function approx(a, b, tol, label)
    assert(math.abs((a or 0) - (b or 0)) <= (tol or 1e-4),
        (label or "approx") .. ": expected ~" .. tostring(b) .. ", got " .. tostring(a))
end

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
            loadServer = function(p, k) return serverStore[tostring(p) .. ":" .. k] or "" end,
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

-- ============================================================================
-- 用例 1 (P0)：复活徽记自动重燃 + 2.5s 墓碑救援 + 双人加速 + 单房次数上限 + 团灭判定
-- ============================================================================
do
    local w = makeWorld({ 0, 1, 2 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local EventBus = w.load("core.event_bus")
    local Match = w.load("core.match_state")
    local Coop = w.load("modules.spire_coop")

    local rescueEvents = 0
    EventBus.on("ON_COOP_RESCUE", function() rescueEvents = rescueEvents + 1 end, 1)

    Mode.configureLobby({ pid = 0, heroId = "H008", aiEnabled = false, difficulty = 1 })
    Mode.configureLobby({ pid = 1, heroId = "H004" })
    Mode.configureLobby({ pid = 2, heroId = "H007" })
    assert(Mode.beginClimb())

    local h0 = Entity.getHero(0)
    local h1 = Entity.getHero(1)
    local h2 = Entity.getHero(2)
    h0.x, h0.y = 0, 0
    h1.x, h1.y = 80, 0
    h2.x, h2.y = 500, 500

    -- 先发 1 枚复活徽记给 P0：P0 倒地应直接消耗徽记原地复活且不产墓碑
    local st = Mode.getState()
    st.reviveTokens[0] = 1
    w.killUnit(h0, st.roomEnemies[1])
    assert(w.B.Unit.isAlive(h0), "P0 must auto-revive using revive token")
    eq(st.reviveTokens[0], 0, "revive token decremented to 0")
    eq(Coop.hasDowned(0), false, "no tombstone when auto-revived")
    assert(not Match.isOver(), "match stays active after revive token")

    -- P0 再次倒地（0 徽记），产生墓碑
    w.killUnit(h0, st.roomEnemies[1])
    eq(Coop.hasDowned(0), true, "P0 spawns tombstone when P1 & P2 alive")
    assert(not Match.isOver(), "match continues while teammates live")

    -- P1(在240内) + P2(也靠近240内) 应触发 1.5x 救援加速，1.8s 内完成拉起 (2.5 / 1.5 ≈ 1.67s)
    h2.x, h2.y = -60, 0
    w.step(2.0)
    eq(Coop.hasDowned(0), false, "2 helpers rescue within 2.0s at 1.5x speed")
    assert(w.B.Unit.isAlive(h0), "P0 revived by teammates")
    eq(rescueEvents, 1, "ON_COOP_RESCUE emitted once")
    eq(Coop.getRescuesInRoom(), 1, "rescuesInRoom incremented to 1")
    local stats1 = Coop.getStats(1)
    local stats2 = Coop.getStats(2)
    assert((stats1.rescues + stats2.rescues) == 1, "rescuer stat recorded")

    -- 单房第 2 次救援允许，第 3 次达到上限 (maxRescuesPerRoom=2) 后无法再生成墓碑
    w.killUnit(h0, st.roomEnemies[1])
    eq(Coop.hasDowned(0), true, "2nd rescue tombstone allowed")
    w.step(2.0)
    eq(Coop.getRescuesInRoom(), 2, "rescuesInRoom incremented to 2")
    w.killUnit(h0, st.roomEnemies[1])
    eq(Coop.hasDowned(0), false, "3rd down in same room cannot spawn tombstone (max=2)")

    -- P1、P2 也全部阵亡 -> 判定团灭结束
    w.killUnit(h1, st.roomEnemies[1])
    w.killUnit(h2, st.roomEnemies[1])
    assert(Match.isOver(), "all heroes down triggers match defeat")
    eq(#w.errors, 0, "coop rescue suite has zero errors")
end

-- ============================================================================
-- 用例 2 (P0)：每人独立黑市货架/刷新/复活币 + 奇遇独立表决 + 实时战报与 MVP
-- ============================================================================
do
    local w = makeWorld({ 0, 1 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local EventBus = w.load("core.event_bus")
    local Balance = w.load("config.spire_balance_cfg")
    local Coop = w.load("modules.spire_coop")

    Mode.configureLobby({ pid = 0, heroId = "H001", aiEnabled = false, difficulty = 1 }) -- 主属 str
    Mode.configureLobby({ pid = 1, heroId = "H008" }) -- 主属 agi
    assert(Mode.beginClimb())

    -- 模拟战斗统计（P0 高伤害，P1 承伤与治疗）
    local h0 = Entity.getHero(0)
    local h1 = Entity.getHero(1)
    local enemy = Mode.getState().roomEnemies[1]
    EventBus.emit("ON_DAMAGE_POST", { source = h0, target = enemy, finalDamage = 2400, isCrit = true })
    Coop.recordTaken(1, 950)
    Coop.recordHeal(1, 420)
    local lb = Coop.getLeaderboard({ 0, 1 })
    eq(#lb, 2, "leaderboard has 2 entries")
    eq(lb[1].pid, 0, "P0 leads damage leaderboard")
    assert(Coop.computeMvpSummary({ 0, 1 }):find("输出MVP") ~= nil, "MVP summary contains damage MVP")

    -- 进入 2F 商店测试独立货架与复活币/刷新
    assert(Mode.enterFloor(2, { kind = "shop", label = "黑市营地" }))
    local st = Mode.getState()
    st.stardust[0] = 2000
    st.stardust[1] = 2000

    local tokOk, tokCnt = Mode.shopPurchase(0, "revive_token", 1)
    assert(tokOk and tokCnt == 1, "buy 1st revive token")
    local tokOk2, tokCnt2 = Mode.shopPurchase(0, "revive_token", 1)
    assert(tokOk2 and tokCnt2 == 2, "buy 2nd revive token")
    local tokFail, tokReason = Mode.shopPurchase(0, "revive_token", 1)
    assert(not tokFail and tokReason == "max_tokens", "3rd revive token blocked at max=2")

    local buyOk0 = Mode.shopPurchase(0, "relic", 1)
    assert(buyOk0, "P0 buys relic 1")
    eq(st.shopInventories[0].relics[1].sold, true, "P0 relic 1 marked sold")
    eq(st.shopInventories[1].relics[1].sold, false, "P1 relic 1 must remain unsold")

    local eqItem0 = st.shopInventories[0].equips[1].item
    local eqItem1 = st.shopInventories[1].equips[1].item
    if Balance.heroes.H001.primary == "str" and eqItem0.stats and eqItem0.stats.str then
        assert(eqItem0.stats.str > 0, "P0 equip matches str")
    end
    local oldRelicP0 = st.shopInventories[0].relics[2].id
    local refOk = Mode.shopPurchase(0, "refresh", 1)
    assert(refOk, "P0 refresh shop succeeds")
    assert(st.shopInventories[0].relics[1].sold == false, "refreshed P0 shelf resets sold state")
    eq(st.shopInventories[1].relics[1].sold, false, "P1 shelf unaffected by P0 refresh")
    assert(oldRelicP0 ~= nil, "prior relic id recorded")

    -- 进入 3F 奇遇测试多玩家独立抉择（全员完成后才开放传送门）
    assert(Mode.enterFloor(3, { kind = "event", label = "虚空奇遇" }))
    local okEv0 = Mode.resolveEvent(0, 1)
    assert(okEv0, "P0 resolves event choice 1")
    eq(st.currentEvent.resolved, false, "event waits for P1 before global resolve")
    eq(Mode.resolveEvent(0, 1), false, "P0 cannot resolve twice")
    local okEv1 = Mode.resolveEvent(1, 2)
    assert(okEv1, "P1 resolves event choice 2")
    eq(st.currentEvent.resolved, true, "all human players resolved event")
    eq(#w.errors, 0, "shop/event isolation suite has zero errors")
end

-- ============================================================================
-- 用例 3 (P1)：塔魂天赋升级与开局注入 + 起手流派遗物 + 闪步位移/护盾/CD + 击杀计数 + 4人倍率
-- ============================================================================
do
    local sharedStore = {}
    local w = makeWorld({ 0 }, { serverStore = sharedStore })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Meta = w.load("systems.meta_progression")
    local Entity = w.load("core.entity")
    local EventBus = w.load("core.event_bus")
    local Balance = w.load("config.spire_balance_cfg")
    local SpireSkills = w.load("modules.spire_skills")
    local SpireSynergy = w.load("modules.spire_synergy")
    local Draft = w.load("systems.draft_system")
    local Coop = w.load("modules.spire_coop")

    local Archive = w.load("core.archive")
    -- 反例：0 塔魂无法升级
    local noOk, noReason = Mode.upgradeMetaTalent(0, "talentHpLv")
    assert(not noOk and noReason == "no_shards", "0 shards blocks talent upgrade")

    -- 注入 600 塔魂，分别升级生命/星尘/重随各 1 次
    Archive.set(0, "soulShards", 600)
    Archive.save(0)
    local u1, r1 = Mode.upgradeMetaTalent(0, "talentHpLv")
    local u2, r2 = Mode.upgradeMetaTalent(0, "talentGoldLv")
    local u3, r3 = Mode.upgradeMetaTalent(0, "talentRerollLv")
    assert(u1 and r1.level == 1, "talentHpLv upgraded to 1")
    assert(u2 and r2.level == 1, "talentGoldLv upgraded to 1")
    assert(u3 and r3.level == 1, "talentRerollLv upgraded to 1")
    local rec = Meta.getRecord(0)
    eq(rec.soulShards, 600 - 60 - 80 - 120, "soulShards deducted accurately")

    -- 大厅选择起手流派 frost，开局应自带 1 件极寒遗物 + 40 初始星尘 + 额外重随
    Mode.configureLobby({ pid = 0, heroId = "H008", aiEnabled = false, difficulty = 1, starterSynergy = "frost" })
    assert(Mode.beginClimb())
    local st = Mode.getState()
    assert(st.stardust[0] >= 40, "talentGoldLv grants >= 40 starting stardust")
    local counts = SpireSynergy.getCounts(0)
    assert((counts.frost or 0) >= 1, "starterSynergy frost grants tier-1 frost relic at 1F")

    -- 测试房间内闪步位移、护盾与 5s CD（基于英雄当前所在房间坐标向前冲刺）
    local hero = Entity.getHero(0)
    local startX = w.B.Unit.getXY(hero)
    w.B.Unit.setFacing(hero, 0)
    local dashEvents = 0
    EventBus.on("ON_HERO_DASH", function() dashEvents = dashEvents + 1 end, 1)

    local dOk, dInfo = SpireSkills.castDash(hero)
    assert(dOk and (dInfo.x - startX) > 250, "castDash moves hero forward ~340 range")
    eq(dashEvents, 1, "ON_HERO_DASH emitted")
    local dFail, dErr = SpireSkills.castDash(hero)
    assert(not dFail and dErr == "cooldown", "castDash immediately blocked by cooldown")

    -- 边缘钳位测试：向墙外冲刺不得越出房间
    hero.x = 50000
    w.step(6.0)
    local dClampOk = SpireSkills.castDash(hero)
    assert(dClampOk, "dash recovers after 6s")
    local cx = w.B.Unit.getXY(hero)
    assert(cx < 50000, "castDash clamps hero position inside room")

    -- 击杀统计正常记录，且已移除连杀奖励增益
    for _ = 1, 5 do Coop.onEnemyKilled(0) end
    eq(Coop.getStats(0).kills, 5, "onEnemyKilled still records player kills")
    eq(Balance.coop.streakTiers, nil, "killstreak rewards removed from config")
    eq(Coop.getStreak, nil, "Coop.getStreak removed")
    eq(Coop.tickStreak, nil, "Coop.tickStreak removed")
    local AttrManager = w.load("core.attr_manager")
    eq(AttrManager.getSource(0, "spire_streak_fever"), nil, "no spire_streak_fever buff granted")

    -- 4 人队伍倍率与 Draft talentRerollLv 注入检查
    local s4 = Balance.getPartyScale(4, false)
    eq(s4.hp, 1.72, "4-player hp rebalanced to 1.72")
    eq(s4.count, 1.65, "4-player count rebalanced to 1.65")
    assert(Draft ~= nil, "Draft module loaded cleanly")
    eq(#w.errors, 0, "P1 features suite has zero errors")
end

-- ============================================================================
-- 用例 4 (P2)：三幕 Boss 差异化机制（5F 冲锋失衡 / 10F 分摊与冰牢 / 15F 炽链与圣域陨星）与零泄漏清理
-- ============================================================================
do
    -- 4A: 单人 vs 双人 Act 1/2/3 验证
    local w = makeWorld({ 0, 1 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local BossAI = w.load("modules.spire_boss_ai")
    local SpireSkills = w.load("modules.spire_skills")
    local SpireRooms = w.load("config.spire_rooms_cfg")
    local Coop = w.load("modules.spire_coop")

    Mode.configureLobby({ pid = 0, heroId = "H008", aiEnabled = false, difficulty = 1 })
    Mode.configureLobby({ pid = 1, heroId = "H004" })
    assert(Mode.beginClimb())
    local h0 = Entity.getHero(0)
    local h1 = Entity.getHero(1)
    SpireSkills.syncLevelTo(h0, 6)
    SpireSkills.syncLevelTo(h1, 6)

    -- 5F Act 1：8.5s 震荡 + 13.5s 冲锋 -> 撞击后触发 2.2s +20% 易伤
    assert(Mode.enterFloor(5, { kind = "boss", label = "地穴暴君" }))
    eq(BossAI.getBossVulnerabilityMult(), 1.0, "5F starts at 1.0x vulnerability")
    local boss5 = Mode.getState().roomEnemies[1]
    assert(boss5 ~= nil, "5F Boss spawned")
    h0.x, h0.y = boss5.x + 200, boss5.y
    h1.x, h1.y = boss5.x - 200, boss5.y
    -- 跑到 15.8s：13.5s 触发冲锋预警 + 1.5s 后冲锋落地并进入 2.2s 失衡
    w.step(15.6)
    approx(BossAI.getBossVulnerabilityMult(), 1.20, 1e-4, "5F Boss stagger vulnerability = 1.20")
    -- 2.6s 后失衡恢复
    w.step(2.6)
    approx(BossAI.getBossVulnerabilityMult(), 1.00, 1e-4, "5F Boss vulnerability returns to 1.00")

    -- 10F Act 2：极寒分摊与寒冰囚笼
    assert(Mode.enterFloor(10, { kind = "boss", label = "霜骸大巫妖" }))
    local boss10 = Mode.getState().roomEnemies[1]
    assert(boss10 ~= nil, "10F Boss spawned")
    -- 双人站近同一位置，9.5s 分摊圈出现，+2.4s 落地触发多人分摊成功播报
    h0.x, h0.y = boss10.x + 120, boss10.y
    h1.x, h1.y = boss10.x + 150, boss10.y
    local preBcast = #w.broadcasts
    w.step(12.2)
    local foundShareMsg = false
    for i = preBcast + 1, #w.broadcasts do
        if w.broadcasts[i]:find("极寒分摊成功") then
            foundShareMsg = true
            break
        end
    end
    assert(foundShareMsg, "10F frost share boon triggers when 2 players stand together")

    -- 继续推进至 15.5s，触发寒冰囚笼并击碎返还全队 CD
    local okQ = SpireSkills.cast(h1, "q", { enemies = { boss10 } })
    assert(okQ, "h1 casts Q before ice prison")
    w.step(3.5)
    local prisonUnit = nil
    local enemies10 = Entity.listByTag("boss_prison")
    for i = 1, #enemies10 do
        local rec = Entity.get(enemies10[i])
        if rec and rec.kind == "boss_prison" and w.B.Unit.isAlive(enemies10[i]) then
            prisonUnit = enemies10[i]
            break
        end
    end
    assert(prisonUnit ~= nil, "10F ice prison unit spawned at 15s")
    w.killUnit(prisonUnit, h1)
    assert(not w.B.Unit.isPaused(h0) and not w.B.Unit.isPaused(h1), "destroying ice prison unpauses heroes")

    -- 15F Act 3：深渊炽链扯断反噬 + 末日陨星净土庇护
    assert(Mode.enterFloor(15, { kind = "boss", label = "深渊魔王" }))
    local AttrManager = w.load("core.attr_manager")
    SpireSkills.syncLevelTo(h0, 15)
    SpireSkills.syncLevelTo(h1, 15)
    AttrManager.setSource(0, "test_15f_gear", { hp = 30000, armor = 15 })
    AttrManager.setSource(1, "test_15f_gear", { hp = 30000, armor = 15 })
    SpireSkills.syncHeroBaseStats(h0)
    SpireSkills.syncHeroBaseStats(h1)
    w.B.Unit.setHp(h0, w.B.Unit.getMaxHp(h0))
    w.B.Unit.setHp(h1, w.B.Unit.getMaxHp(h1))
    local boss15 = Mode.getState().roomEnemies[1]
    assert(boss15 ~= nil, "15F Boss spawned")
    boss15.hp = boss15.maxHp
    -- 14s 触发炽链，将两名英雄拉开 >=520 码测试扯断反噬 3.5% Boss 生命
    h0.x, h0.y = boss15.x - 100, boss15.y
    h1.x, h1.y = boss15.x + 100, boss15.y
    w.step(14.3)
    h0.x, h0.y = boss15.x - 360, boss15.y
    h1.x, h1.y = boss15.x + 360, boss15.y
    local hpBeforeBreak = boss15.hp
    w.step(0.6)
    assert(boss15.hp < hpBeforeBreak, "15F abyss chain break deals 3.5% backlash to Boss")

    -- 19s 末日陨星预警：P0 站入星穹庇护光柱内免疫伤害并获反攻 Buff，P1 站在圈外受 35% 伤害
    w.step(4.5)
    local bstate = BossAI.getActiveState()
    assert(bstate ~= nil and bstate.sanctuary ~= nil, "15F doom meteor sanctuary spawned at 19s")
    h0.x, h0.y = bstate.sanctuary.x, bstate.sanctuary.y
    h1.x, h1.y = bstate.sanctuary.x + 600, bstate.sanctuary.y
    local h0PreHp, h1PreHp = h0.hp, h1.hp
    w.step(3.0)
    assert(h0.hp == h0PreHp, "hero inside sanctuary takes 0 doom meteor damage")
    assert(h1.hp < h1PreHp, "hero outside sanctuary suffers doom meteor damage")
    assert((AttrManager.getTotal(0).dmgPct or 0) >= 25, "sanctuary grants +25% counter damage buff")

    -- 清理验证：finishMatch 后 BossAI/Coop 特效创建与销毁严格配对，零泄漏
    Mode.finishMatch("victory")
    Coop.clearAll()
    eq(w.B.Effect._created, w.B.Effect._destroyed, "all persistent VFX destroyed without leaks")
    assert(SpireRooms ~= nil, "Rooms cfg loaded")
    eq(#w.errors, 0, "P2 Boss AI suite has zero errors")
end

-- ============================================================================
-- 用例 5：实机 UI 组装 + 全员三选一拦截切层 + F 键闪步与冷却验证（uiAvailable = true）
-- ============================================================================
do
    local w = makeWorld({ 0, 1 }, { uiAvailable = true })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local SpireUI = w.load("ui.spire_ui")
    local Entity = w.load("core.entity")
    local Draft = w.load("systems.draft_system")
    local SpireSkills = w.load("modules.spire_skills")

    Mode.configureLobby({ pid = 0, heroId = "H008", aiEnabled = true, aiHeroId = "H004" })
    SpireUI.refresh()
    assert(#w.uiFrames > 25, "UI mock created HUD + Lobby + BattleCard + Talents + Shop frames")

    -- 开局并触发 F (0x46) 热键 -> 应通过 UiSync 调用 spire_dash、进入冷却并拒绝立即连按；确认不再绑定空格(0x20)
    assert(Mode.beginClimb())
    SpireUI.onPhaseChanged("room_combat")
    local h0 = Entity.getHero(0)
    local startX, startY = h0.x, h0.y
    eq(w.keyHandlers[0x20], nil, "Spacebar (0x20) must NOT be bound to dash")
    local fHandlers = w.keyHandlers[0x46]
    assert(fHandlers and #fHandlers >= 1, "VK_F (0x46) hotkey registered in SpireUI.init")
    fHandlers[1]()
    assert(h0.x ~= startX or h0.y ~= startY, "VK_F triggers UiSync spire_dash and moves hero")
    local sk = SpireSkills.getState(h0)
    assert(sk and (sk.dashCd or 0) >= 2.5, "dash enters >= 2.5s cooldown after VK_F")

    -- 冷却期间连按 F 不可再次位移
    local cdX, cdY = h0.x, h0.y
    fHandlers[1]()
    eq(h0.x, cdX, "dash blocked while on cooldown (X unchanged)")
    eq(h0.y, cdY, "dash blocked while on cooldown (Y unchanged)")

    -- 等待 5.5s 冷却转好后转身向北再按 F 应可位移并重新进入 CD
    w.step(5.5)
    assert((sk.dashCd or 0) <= 0.05, "dash cooldown recovered after 5.5s")
    w.B.Unit.setFacing(h0, 90)
    fHandlers[1]()
    assert(h0.y > cdY and (sk.dashCd or 0) >= 2.5, "dash usable again after 5.5s cooldown")
    SpireUI.refresh()

    -- 清空 1F 触发双人三选一：任意一名队友未选完时，无论直接调用还是同步点击选门都必须拦截
    local enemies1 = Mode.getState().roomEnemies
    for i = 1, #enemies1 do
        w.killUnit(enemies1[i], h0)
    end
    eq(Mode.procedure:current(), "room_reward", "clearing 1F enters room_reward")
    local gOk1, gErr1 = Mode.choosePortal(1)
    assert(not gOk1 and gErr1 == "draft_pending", "blocked when P0 & P1 still have pending drafts")

    assert(Draft.pick(0, 1), "P0 finishes 1F draft first")
    local gOk2, gErr2 = Mode.choosePortal(1)
    assert(not gOk2 and gErr2 == "draft_pending", "still blocked while P1 has not picked draft")
    w.sync.spire_portal(0, "1")
    eq(Mode.getState().floor, 1, "UI spire_portal sync also cannot bypass pending teammate draft")

    assert(Draft.pick(1, 1), "P1 finishes 1F draft")
    local gOk3 = Mode.choosePortal(1)
    assert(gOk3 and Mode.getState().floor == 2, "advances to 2F once ALL players finished draft")

    -- 2F 战斗房间清场后：若 P0 选完而 P1 掉线/退出，自动解除阻塞可立即进门
    if Mode.getState().currentRoomKind ~= "combat" then
        assert(Mode.enterFloor(2, { kind = "combat", label = "幻境试炼" }))
    end
    local enemies2 = Mode.getState().roomEnemies
    for i = 1, #enemies2 do
        w.killUnit(enemies2[i], h0)
    end
    assert(Draft.pick(0, 1), "P0 picks 2F draft")
    local bOk, bErr = Mode.choosePortal(1)
    assert(not bOk and bErr == "draft_pending", "still waits for P1 on 2F")
    w.leaves[1](1) -- P1 离开游戏
    local afterLeaveOk = Mode.choosePortal(1)
    assert(afterLeaveOk and Mode.getState().floor == 3, "leaving teammate unblocks choosePortal immediately")

    Mode.finishMatch("victory")
    eq(w.B.Effect._created, w.B.Effect._destroyed, "UI+match finish cleans all persistent effects")
    eq(#w.errors, 0, "UI mock smoke suite has zero errors")
end

-- ============================================================================
-- 用例 6：UI 防死锁与联机安全回归（大厅恢复 / 三选一重开 / 奇遇掉线解锁 / 选门防双击跳层 / 满血防扣费）
-- ============================================================================
do
    local w = makeWorld({ 0, 1 }, { uiAvailable = true })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local SpireUI = w.load("ui.spire_ui")
    local UiPool = w.load("ui_core.ui_pool")
    local PanelMeta = w.load("ui_core.panel_meta")
    local PanelDraft = w.load("ui_core.panel_draft")
    local Draft = w.load("systems.draft_system")
    local Coop = w.load("modules.spire_coop")
    local SpireSkills = w.load("modules.spire_skills")
    local Entity = w.load("core.entity")

    -- 1) 大厅打开「塔魂天赋」再关闭 -> 必须自动恢复大厅，不卡死开局
    eq(UiPool.isVisible("spire_lobby"), true, "lobby opens initially in hub")
    UiPool.open("spire_talents")
    eq(UiPool.isVisible("spire_lobby"), false, "talents modal closes lobby via spire_modals mutex")
    UiPool.close("spire_talents")
    eq(UiPool.isVisible("spire_lobby"), true, "closing talents in hub restores spire_lobby automatically")

    -- 2) PanelMeta 纳入 spire_modals 互斥组且快照暴露 record（避免渲染旧图文案）
    UiPool.open("spire_talents")
    PanelMeta.open()
    eq(UiPool.isVisible("spire_talents"), false, "opening PanelMeta closes spire_talents via spire_modals")
    eq(UiPool.isVisible("meta"), true)
    local metaSnap = PanelMeta.getSnapshot(0)
    assert(metaSnap.record ~= nil and metaSnap.record.maxFloor ~= nil, "PanelMeta snapshot includes record.maxFloor")
    PanelMeta.close()
    eq(UiPool.isVisible("spire_lobby"), true, "closing PanelMeta in hub also restores spire_lobby")

    -- 3) 进塔后：开着弹窗时按 F 不可后台闪步；误关三选一可通过 Draft.reopen 恢复
    assert(Mode.beginClimb())
    SpireUI.onPhaseChanged("room_combat")
    local h0 = Entity.getHero(0)
    UiPool.open("spire_skills")
    local sx0, sy0 = h0.x, h0.y
    w.keyHandlers[0x46][1]()
    eq(h0.x, sx0, "VK_F ignored while modal is open (X)")
    eq(h0.y, sy0, "VK_F ignored while modal is open (Y)")
    UiPool.close("spire_skills")

    -- 4) 3F -> 4F 商店：验证 floor:index 防双击跳层与满血回血防扣费
    assert(Mode.enterFloor(3, { kind = "combat", roomId = "act1_courtyard" }))
    local enemies3 = Mode.getState().roomEnemies
    for i = 1, #enemies3 do
        w.killUnit(enemies3[i], h0)
    end
    -- 误关三选一后可通过 Draft.reopen 重新打开
    PanelDraft.close()
    eq(PanelDraft.isVisible(), false, "PanelDraft closed")
    eq(Draft.reopen(0), true, "Draft.reopen restores pending draft modal")
    eq(PanelDraft.isVisible(), true, "PanelDraft visible again after reopen")
    assert(Draft.pick(0, 1))
    assert(Draft.pick(1, 1))

    -- 3F 选 1 号门 (shop_camp) 进入 4F 商店；重复发同一包 "3:1" 必须被楼层守卫拦截，不能直接跳过 4F 商店冲进 5F Boss
    w.sync.spire_portal(0, "3:1")
    eq(Mode.getState().floor, 4, "3:1 advances to 4F shop")
    eq(Mode.getState().currentRoomKind, "shop", "4F is shop")
    w.sync.spire_portal(0, "3:1")
    eq(Mode.getState().floor, 4, "duplicate 3:1 packet does NOT skip 4F shop into 5F Boss")

    -- 满血购买回血被拒且不扣星尘
    h0.hp = h0.maxHp
    local goldBefore = Mode.getState().stardust[0]
    local okHeal, healErr = Mode.shopPurchase(0, "heal", 1)
    eq(okHeal, false)
    eq(healErr, "full_hp")
    eq(Mode.getState().stardust[0], goldBefore, "full HP heal attempt spends zero stardust")

    -- 5) 虚空奇遇房：P0 选完后 P1 掉线 -> 自动判定奇遇完成并刷出传送门
    assert(Mode.enterFloor(3, { kind = "event", roomId = "event_sanctum" }))
    w.sync.spire_event_pick(0, "1")
    eq(Mode.getState().currentEvent.resolved, false, "event still waits for P1")
    w.leaves[1](1) -- P1 掉线
    eq(Mode.getState().currentEvent.resolved, true, "leaving teammate resolves void event")
    eq(Mode.procedure:current(), "room_reward", "resolved void event transitions to room_reward")

    -- 6) Coop.onPlayerLeft 清理墓碑特效不泄漏
    Coop.reset({ 0, 1 })
    local dummyHero = w.B.Unit.create(1, "H001", 0, 0)
    local dummyMate = w.B.Unit.create(0, "H004", 50, 0)
    Entity.bindHero(1, dummyHero)
    Entity.bindHero(0, dummyMate)
    dummyHero.hp = 0
    eq(Coop.onHeroDowned(1, dummyHero, {}, { 0, 1 }), "downed")
    Coop.onPlayerLeft(1)
    eq(Coop.hasDowned(1), false, "Coop.onPlayerLeft clears downed record")

    Mode.finishMatch("victory")
    eq(w.B.Effect._created, w.B.Effect._destroyed, "all persistent effects cleaned after coop leave/UI suite")
    eq(#w.errors, 0, "UI deadlock & sync regression suite has zero errors")
end

-- ============================================================================
-- 用例 7：F 键朝鼠标方向闪步 + 战败结算弹窗 (spire_result) + EndGame(true) 幂等回归
-- ============================================================================
do
    local w = makeWorld({ 0 }, { uiAvailable = true })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local SpireUI = w.load("ui.spire_ui")
    local UiPool = w.load("ui_core.ui_pool")
    local SpireSkills = w.load("modules.spire_skills")
    local Entity = w.load("core.entity")
    local Match = w.load("core.match_state")

    Mode.configureLobby({ pid = 0, aiEnabled = false, difficulty = 1 })
    assert(Mode.beginClimb())
    SpireUI.onPhaseChanged("room_combat")
    local heroD = Entity.getHero(0)
    local skD = SpireSkills.getState(heroD)
    skD.dashCd = 0
    heroD.facing = 0 -- 面向正东
    local dx0, dy0 = heroD.x, heroD.y
    w.B.UI.getMouseTerrainXY = function() return heroD.x, heroD.y + 600 end -- 鼠标指向正北（开阔区域）
    w.keyHandlers[0x46][1]()
    assert(heroD.y > dy0 + 250 and math.abs(heroD.x - dx0) < 20, "VK_F dashes north toward mouse terrain coordinates")
    assert(math.abs((heroD.facing or 0) - 90) < 1.0, "dash updates hero facing toward mouse direction (+90)")
    -- 回退测试：清空鼠标坐标后直接发送空载荷，按当前面向 (+90°) 继续向北位移
    w.B.UI.getMouseTerrainXY = nil
    skD.dashCd = 0
    local dy1 = heroD.y
    w.sync.spire_dash(0, "")
    assert(heroD.y > dy1 + 250, "empty spire_dash payload falls back to current facing")

    local stDef = Mode.getState()
    stDef.reviveTokens[0] = 0
    heroD.hp = 100
    w.killUnit(heroD, nil)

    eq(Match.isOver(), true, "solo hero death triggers Match.finish defeat")
    eq(Mode.getState().matchOutcome, "defeat", "matchOutcome set to defeat")
    eq(UiPool.isVisible("spire_result"), true, "spire_result modal opens on defeat")

    w.sync.spire_end_game(0, "1")
    eq(#w.finishedGames, 0, "early end-game waits for 2.5s archive buffer flush")
    w.step(2.6)
    eq(#w.finishedGames, 1, "finishGame fires after 2.5s flush when early end was clicked")
    eq(w.finishedGames[1].isVictory, false, "finishGame marks defeat (isVictory=false)")
    eq(w.finishedGames[1].callEndGame, true, "finishGame passes callEndGame=true for score screen exit")

    w.step(5.0)
    w.sync.spire_end_game(0, "1")
    eq(#w.finishedGames, 1, "triggerNativeEndGame stays idempotent after 6.0s timer and duplicate clicks")
    eq(w.B.Effect._created, w.B.Effect._destroyed, "all persistent effects cleaned on defeat settlement")
    eq(#w.errors, 0, "mouse F-dash & defeat settlement suite has zero errors")
end

print("PASS  spire_coop_boss_spec: P0 coop rescue/shop/MVP, P1 talents/dash/4p, P2 3-act Boss AI & UI smoke passed!")
