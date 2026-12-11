-- 通用五层框架内核（FW2 / FW3 / FW5）与通用 UI 积木自测
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path

local function noop() end
local function eq(actual, expected, label)
    assert(actual == expected, (label or "value") .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual))
end

local function createWorld(users)
    users = users or { 0 }
    local nextHid = 100
    local nextFx = 500
    local w = {
        modules = {},
        forbidden = {},
        errors = {},
        alliances = {},
        deaths = {},
        removed = {},
        destroyedFx = {},
        timers = {},
        frames = {},
        nextFrameId = 1,
        damaged = {},
        units = {},
        nextUnitId = 1,
    }
    local env = setmetatable({}, { __index = _G })
    function w.load(name)
        if w.forbidden[name] then
            error("forbidden require: " .. name, 2)
        end
        if w.modules[name] == nil then
            local path = assert(package.searchpath(name, package.path), "missing module: " .. name)
            w.modules[name] = assert(loadfile(path, "t", env))(name) or true
        end
        return w.modules[name]
    end
    env.require = w.load

    local B = {
        DEBUG_MODE = true,
        Log = { info = noop, warn = noop, error = function(m) w.errors[#w.errors + 1] = m end },
        CONST = { UNIT_STATE_MANA = 2, UNIT_STATE_MAX_MANA = 3 },
        Util = {
            safePairs = pairs,
            s2id = function(x) return x end,
            id2s = function(x) return x end,
            colorText = function(_, s) return s end,
            angleBetween = function(x1, y1, x2, y2) return math.deg(math.atan(y2 - y1, x2 - x1)) end,
        },
        Player = {
            get = function(i) return i end,
            idOf = function(p) return p end,
            owner = function(u) return u.owner end,
            activeUsers = function() return users end,
            localPlayer = function() return users[1] end,
            isLocal = function(p) return p == users[1] end,
            setAlliance = function(a, b, allied)
                w.alliances[#w.alliances + 1] = { a = a, b = b, allied = allied }
            end,
            msg = noop,
            broadcast = noop,
        },
        Unit = {
            create = function(p, id, x, y, facing)
                nextHid = nextHid + 1
                w.nextUnitId = w.nextUnitId + 1
                local u = {
                    hid = nextHid,
                    owner = p,
                    id = id,
                    hp = 500,
                    maxHp = 500,
                    dmg = 25,
                    spd = 300,
                    atkInterval = 1.60,
                    atkSpeed = 0,
                    x = x or 0,
                    y = y or 0,
                    facing = facing or 270,
                    abilities = {},
                    str = 10,
                    agi = 10,
                    int = 10,
                }
                w.units[u] = true
                return u
            end,
            remove = function(u)
                w.removed[#w.removed + 1] = u
                u.hp = 0
                w.units[u] = nil
            end,
            kill = function(u)
                u.hp = 0
                for i = 1, #w.deaths do w.deaths[i](u, nil) end
            end,
            handleId = function(u) return u and u.hid or 0 end,
            isAlive = function(u) return u ~= nil and u.hp > 0 and w.units[u] ~= nil end,
            isHero = function(u) return type(u.id) == "string" and u.id:match("^%u") ~= nil end,
            isStructure = function(u) return u.structure == true end,
            isEnemy = function(u, p) return u.owner ~= p end,
            getXY = function(u) return u.x, u.y end,
            setXY = function(u, x, y) u.x, u.y = x, y end,
            getHp = function(u) return u.hp end,
            getMaxHp = function(u) return u.maxHp end,
            setHp = function(u, hp) u.hp = math.max(0, math.min(u.maxHp, hp)) end,
            setMaxHp = function(u, mh, fill)
                u.maxHp = mh
                if fill then u.hp = mh end
            end,
            heal = function(u, amt) u.hp = math.min(u.maxHp, u.hp + (amt or 0)) end,
            getState = function(u, st)
                if st == 0 then return u.dmg end
                return 0
            end,
            baseDamageState = function() return 0 end,
            setBaseDamage = function(u, d) u.dmg = d end,
            getMoveSpeed = function(u) return u.spd end,
            setMoveSpeed = function(u, s) u.spd = s end,
            getAttackInterval = function(u) return u.atkInterval end,
            setAttackInterval = function(u, iv) u.atkInterval = iv end,
            getAttackSpeed = function(u) return u.atkSpeed end,
            setAttackSpeed = function(u, sp) u.atkSpeed = sp end,
            damageTrue = function(src, dst, amt)
                if dst.hp <= 0 then return end
                if w.damaged[dst] then w.damaged[dst](amt, src, dst) end
                dst.hp = dst.hp - amt
                if dst.hp <= 0 then
                    dst.hp = 0
                    for i = 1, #w.deaths do w.deaths[i](dst, src) end
                end
            end,
            addAbility = function(u, id) u.abilities[id] = true end,
            removeAbility = function(u, id) u.abilities[id] = nil end,
            enumInRange = function(x, y, r, fn)
                local out = {}
                for u in pairs(w.units) do
                    local dx, dy = u.x - x, u.y - y
                    if dx * dx + dy * dy <= r * r and (fn == nil or fn(u)) then
                        out[#out + 1] = u
                    end
                end
                return out
            end,
            damage = function(src, dst, amt)
                if dst.hp <= 0 then return end
                if w.damaged[dst] then w.damaged[dst](amt, src, dst) end
                dst.hp = dst.hp - amt
                if dst.hp <= 0 then
                    dst.hp = 0
                    for i = 1, #w.deaths do w.deaths[i](dst, src) end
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
        Effect = {
            create = function(model, x, y, opts)
                nextFx = nextFx + 1
                return { id = nextFx, model = model, x = x, y = y, opts = opts }
            end,
            move = function(fx, x, y, z) fx.x, fx.y, fx.z = x, y, z end,
            destroy = function(fx) w.destroyedFx[#w.destroyedFx + 1] = fx end,
        },
        Event = {
            onUnitDeath = function(fn) w.deaths[#w.deaths + 1] = fn end,
            onChat = noop,
            onEsc = noop,
            emit = function(name)
                if w.bridgeEvents and w.bridgeEvents[name] then
                    for i = 1, #w.bridgeEvents[name] do w.bridgeEvents[name][i]() end
                end
            end,
        },
        onUnitDamaged = function(u, fn)
            w.damaged[u] = fn
            return function() w.damaged[u] = nil end
        end,
        Sync = { on = noop, send = noop },
        UI = {
            isAvailable = function() return w.uiAvailable == true end,
            Anchor = { CENTER = 4, LEFT = 3, TOP = 1, TOP_LEFT = 0, TOP_RIGHT = 2, BOTTOM = 7 },
            Align = { CENTER = 1, LEFT = 0, LEFT_TOP = 0 },
            Event = { CLICK = 1, ENTER = 2, LEAVE = 3 },
            getGameUI = function() return 1 end,
            createBackdrop = function()
                w.nextFrameId = w.nextFrameId + 1
                w.frames[w.nextFrameId] = { visible = true }
                return w.nextFrameId
            end,
            createText = function()
                w.nextFrameId = w.nextFrameId + 1
                w.frames[w.nextFrameId] = { visible = true }
                return w.nextFrameId
            end,
            setAbsPos = noop,
            setRelPos = noop,
            setAlpha = noop,
            setIgnoreTrackEvents = noop,
            setTexture = noop,
            setSize = noop,
            setText = noop,
            onEvent = noop,
            setVisible = function(id, v)
                if w.frames[id] then w.frames[id].visible = v end
            end,
        },
        japi = {
            DzCreateFrameByTagName = function()
                w.nextFrameId = w.nextFrameId + 1
                w.frames[w.nextFrameId] = { visible = true }
                return w.nextFrameId
            end,
            DzFrameSetSize = noop,
            DzFrameSetAllPoints = noop,
        },
        Timer = {
            every = function(interval, fn)
                local rec = { interval = interval, fn = fn, active = true }
                w.timers[#w.timers + 1] = rec
                return {
                    cancel = function() rec.active = false end,
                }
            end,
            after = function(delay, fn)
                local rec = { delay = delay, fn = fn, active = true }
                w.timers[#w.timers + 1] = rec
                return { cancel = function() rec.active = false end }
            end,
        },
    }
    function w.tickTimers(steps)
        steps = steps or 1
        for _ = 1, steps do
            for i = 1, #w.timers do
                if w.timers[i].active and w.timers[i].interval then
                    w.timers[i].fn()
                end
            end
        end
    end

    w.modules["bridge.engine_bridge"] = B
    w.B = B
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

spec("EventBus priority ordering and safe snapshot unsubscribe during emit", function()
    local w = createWorld()
    local bus = w.load("core.event_bus")
    local log = {}
    local unsubMid
    bus.on("evt", function() log[#log + 1] = "low" end, 1)
    unsubMid = bus.on("evt", function()
        log[#log + 1] = "mid1"
        unsubMid()
    end, 10)
    bus.on("evt", function() log[#log + 1] = "mid2" end, 10)
    bus.on("evt", function() log[#log + 1] = "high" end, 50)

    bus.emit("evt")
    eq(table.concat(log, ","), "high,mid1,mid2,low")
    log = {}
    bus.emit("evt")
    eq(table.concat(log, ","), "high,mid2,low")
end)

spec("Entity register, tags, clearScope keeps hero and removes scope enemies, bindHero works for pid=0", function()
    local w = createWorld()
    local Entity = w.load("core.entity")
    Entity.init()
    local hero = w.B.Unit.create(0, "H001", 0, 0)
    local enemy = w.B.Unit.create(12, "u001", 100, 0)
    Entity.bindHero(0, hero, { id = "gale", name = "疾风" })
    Entity.register(hero, { scope = "room_1", tags = { "hero" } })
    Entity.register(enemy, { scope = "room_1", tags = { "enemy" } })
    Entity.ensureHeroSpec(0, "gale", { charges = 3 })

    eq(Entity.getHero(0), hero)
    eq(Entity.getHeroPid(hero), 0)
    eq(Entity.getHeroSpec(0, "gale").charges, 3)

    local cleared = Entity.clearScope("room_1", { keepTags = { hero = true }, removeUnits = true })
    eq(cleared, 1)
    assert(w.B.Unit.isAlive(hero), "hero must survive room clear")
    assert(not w.B.Unit.isAlive(enemy), "enemy must be removed")
    eq(Entity.getHero(0), hero)
end)

spec("Team presets PvE, FFA, and TwoTeams configure relations, alliances, and spawns", function()
    local w = createWorld({ 0, 1, 2, 3 })
    local Team = w.load("core.team")
    Team.presetTwoTeams({ 0, 1 }, { 2, 3 }, {
        spawnsA = { { x = -1000, y = 0 }, { x = -900, y = 100 } },
        spawnsB = { { x = 1000, y = 0 } },
    })
    eq(Team.areAllies(0, 1), true)
    eq(Team.areEnemies(0, 2), true)
    local ax, ay = Team.getSpawnPoint(1)
    eq(ax, -900)
    eq(ay, 100)

    Team.presetFFA({ 0, 1, 2 })
    eq(Team.areEnemies(0, 1), true)
    eq(Team.areEnemies(1, 2), true)
    assert(#w.alliances > 0, "applyAlliances emits Player.setAlliance")
end)

spec("Procedure phase transitions queue re-entrant hops and stop cleanly on Match.finish", function()
    local w = createWorld()
    local Proc = w.load("core.procedure")
    local Match = w.load("core.match_state")
    local events = {}
    local p = Proc.create("tower")
    p:add("enter_room", {
        onEnter = function(ctx, payload)
            events[#events + 1] = "enter:" .. tostring(payload)
            ctx.procedure:transition("combat", "wave1")
        end,
        onExit = function(_, nextPhase)
            events[#events + 1] = "exit->" .. nextPhase
        end,
    }):add("combat", {
        onEnter = function(_, payload)
            events[#events + 1] = "combat:" .. tostring(payload)
        end,
        onEvent = function(ctx, evtName)
            if evtName == "cleared" then
                ctx.procedure:transition("reward")
            end
        end,
    }):add("reward", {
        onEnter = function() events[#events + 1] = "reward" end,
    })

    p:start("enter_room", { floor = 1 }, "f1")
    eq(p:current(), "combat")
    eq(table.concat(events, ","), "enter:f1,exit->combat,combat:wave1")
    p:dispatch("cleared")
    eq(p:current(), "reward")
    eq(Match.finish("victory"), true)
    eq(p:isRunning(), false)
    eq(p:transition("combat"), false)
end)

spec("Projectile shares single 0.05s timer, hits deterministically by handleId, and cleans up on clearScope", function()
    local w = createWorld()
    local Projectile = w.load("core.projectile")
    local src = w.B.Unit.create(0, "H001", 0, 0)
    local e1 = w.B.Unit.create(12, "e1", 100, 0)
    local e2 = w.B.Unit.create(12, "e2", 100, 0)
    local hits = {}
    local arrived = 0
    local h1 = Projectile.launch({
        source = src,
        x = 0, y = 0,
        targetX = 200, targetY = 0,
        speed = 2000, -- 100 per 0.05s tick
        radius = 60,
        pierce = true,
        model = "fake.mdx",
        scope = "room_a",
        onHit = function(_, target) hits[#hits + 1] = target.hid end,
        onArrive = function() arrived = arrived + 1 end,
    })
    assert(h1 ~= nil)
    local h2 = Projectile.launch({
        source = src,
        x = 0, y = 0,
        targetX = 400, targetY = 0,
        speed = 1000,
        model = "fake2.mdx",
        scope = "room_b",
    })
    assert(h2 ~= nil)
    -- 仅创建 1 个共享周期计时器
    eq(#w.timers, 1)
    eq(Projectile.countActive(), 2)
    w.tickTimers(2) -- x=200 arrives h1, hits e1 & e2 sorted by hid
    eq(arrived, 1)
    eq(#hits, 2)
    assert(hits[1] < hits[2], "handleId ascending hit order")
    eq(Projectile.countActive(), 1)
    Projectile.clearScope("room_b")
    eq(Projectile.countActive(), 0)
    eq(w.timers[1].active, false)
    eq(#w.destroyedFx, 2)
end)

spec("AttrManager supports pid=0 & unit-keyed sources, pct multiplier, caps, and StatApplier idempotent replay", function()
    local w = createWorld({ 0 })
    local AttrManager = w.load("core.attr_manager")
    local StatApplier = w.load("core.stat_applier")
    local hero = w.B.Unit.create(0, "H001", 0, 0)
    hero.str, hero.agi, hero.int = 20, 15, 10
    StatApplier.registerUnit(hero, { primary = "agi", primaryDmgMult = 2 })
    AttrManager.setCaps({ { key = "cdr", cap = 45 } })
    AttrManager.setApplier(function(pid, total)
        if pid == 0 then StatApplier.apply(hero, total) end
    end)

    AttrManager.setSource(0, "base_bonus", { str = 4, agi = 6, hp = 200, hpPct = 50, armor = 12, cdr = 70 })
    local total = AttrManager.recalc(0)
    eq(total.hp, 300)
    eq(total.cdr, 45)
    eq(hero.agi, 21)
    eq(hero.maxHp, 800)
    assert(hero.abilities["AId8"] and hero.abilities["AId4"], "12 armor decomposed cleanly")

    -- 多次重复应用幂等，复活（原生重置 maxHp 到基线后重放）不双倍累加三维/血量
    AttrManager.recalc(0)
    eq(hero.maxHp, 800)
    hero.maxHp = 500
    StatApplier.onRevived(hero, total)
    eq(hero.agi, 21)
    eq(hero.maxHp, 800)

    -- Unit-keyed source for non-player unit
    local creep = w.B.Unit.create(12, "n001", 50, 50)
    StatApplier.registerUnit(creep, { primary = "str", primaryDmgMult = 0 })
    AttrManager.setSource(creep, "buff", { dmg = 40, dmgPct = 25 })
    local cTotal = AttrManager.recalc(creep)
    eq(cTotal.dmg, 50)
    StatApplier.apply(creep, cTotal)
    eq(creep.dmg, 75)
end)

spec("CombatNative guard depth recovers across error and blocks lethal damage cleanly", function()
    local w = createWorld()
    local CombatNative = w.load("core.combat_native")
    eq(CombatNative.isSystemDamage(), false)
    local ok = pcall(function()
        CombatNative.markSystemDamage(true)
        eq(CombatNative.guardDepth(), 1)
        error("boom")
    end)
    eq(ok, false)
    -- 即使 pcall 外部失败不会自动出栈，显式 false 归零，验证多层计数对称性
    CombatNative.markSystemDamage(false)
    eq(CombatNative.guardDepth(), 0)
    CombatNative.markSystemDamage(true)
    CombatNative.markSystemDamage(true)
    eq(CombatNative.guardDepth(), 2)
    CombatNative.markSystemDamage(false)
    CombatNative.markSystemDamage(false)
    eq(CombatNative.isSystemDamage(), false)

    local u = w.B.Unit.create(0, "H001", 0, 0)
    u.hp = 50
    u.maxHp = 500
    CombatNative.applyDamageAbsorption(u, 200, 180, true)
    assert(u.maxHp >= 200, "temporary maxHp cushion protects from lethal hit")
    assert(u.hp > 50, "protected cushion allows post-hit survival")
end)

spec("HotReload, UiPool groups, and UiKit drawer tabs are configurable without defense modules", function()
    local w = createWorld()
    w.B.UI.isAvailable = function() return false end
    local HotReload = w.load("core.hot_reload")
    HotReload.registerList({ "config.mode_cfg", "config.meta_cfg", "config.mode_cfg" })
    eq(#HotReload.list(), 2)

    local UiPool = w.load("ui_core.ui_pool")
    UiPool.registerGroup("g1", { "a", "b" })
    UiPool.register("a", 101, { layer = 2, group = "g1" })
    UiPool.register("b", 102, { layer = 2, group = "g1" })
    UiPool.register("c", 103, { layer = 3 })
    eq(UiPool.open("a"), true)
    eq(UiPool.isVisible("a"), true)
    eq(UiPool.open("b"), true)
    eq(UiPool.isVisible("a"), false)
    eq(UiPool.open("c"), true)
    eq(UiPool.isVisible("b"), false)
    eq(UiPool.topModal(), "c")

    local UiKit = w.load("ui_core.ui_kit")
    local clicked
    UiKit.setDrawerTabs({ { key = "k1", label = "页签1", onClick = function(k) clicked = k end } })
    local panel = { name = "p", root = 1 }
    local tabs = UiKit.CreateDrawerTabs(panel, "other")
    eq(#tabs, 1)
    assert(clicked == nil)
end)

spec("Bugfix regressions: ElementPlugin.isEnabled, AttrManager map caps, Archive bool default=true, Draft canReroll, CombatNative lethal guard", function()
    local w = createWorld()
    local ElementPlugin = w.load("systems.element_plugin")
    ElementPlugin.enable()
    eq(ElementPlugin.isEnabled(), true)
    ElementPlugin.disable()
    eq(ElementPlugin.isEnabled(), false)

    local AttrManager = w.load("core.attr_manager")
    AttrManager.setCaps({ crit = 80, cdr = 50 })
    AttrManager.setSource(0, "test", { crit = 120, cdr = 75 })
    local tot = AttrManager.getTotal(0)
    eq(tot.crit, 80, "map-form cap enforces crit <= 80")
    eq(tot.cdr, 50, "map-form cap enforces cdr <= 50")
    eq(AttrManager.getSource(0, "test").crit, 120, "getSource returns mounted source")

    local Archive = w.load("core.archive")
    local sch = { flagOn = { type = "bool", default = true } }
    local raw = Archive.encode({ flagOn = false }, sch, 1)
    local dec = Archive.decode(raw, sch)
    eq(dec.flagOn, false, "bool with default=true must preserve false")

    local Draft = w.load("systems.draft_system")
    Draft.registerPool("p1", { { id = "a", title = "A" }, { id = "b", title = "B" } })
    Draft.roll(0, { poolId = "p1", count = 1, canReroll = false, showUI = false })
    eq(Draft.reroll(0), nil, "reroll blocked when canReroll == false")

    local CombatNative = w.load("core.combat_native")
    local u = w.B.Unit.create(0, "H001", 0, 0)
    u.hp = 100
    u.maxHp = 500
    -- 净伤害依然致死且 preventLethal=false 时不应强行锁 1 血变无敌
    CombatNative.applyDamageAbsorption(u, 500, 100, false)
    eq(u.hp, 100, "lethal net hit without preventLethal must not cushion unit")
end)

spec("Multiplayer sync RNG: Damage crits and Draft.roll route through Bridge.Random instead of Lua math.random", function()
    local w = createWorld()
    local intCalls, realCalls = 0, 0
    w.B.Random = {
        int = function(lo, hi)
            intCalls = intCalls + 1
            return lo
        end,
        real = function(lo, hi)
            realCalls = realCalls + 1
            return lo
        end,
    }
    local Damage = w.load("core.damage_pipeline")
    local triggered, mult = Damage.rollPhysicalCrit({ crit = 10, critDmg = 50 })
    eq(triggered, true, "synced Random.int returning lo=1 triggers crit")
    assert(mult > 1, "crit mult > 1")
    eq(intCalls, 1, "rollPhysicalCrit consumed Bridge.Random.int")

    local Draft = w.load("systems.draft_system")
    Draft.registerPool("sync_pool", {
        { id = "first", title = "First", weight = 10 },
        { id = "second", title = "Second", weight = 10 },
    })
    local picked = Draft.roll(0, { poolId = "sync_pool", count = 1, showUI = false })
    eq(picked[1].id, "first", "synced Random.real returning lo=0 picks first deterministically")
    eq(realCalls, 1, "Draft.roll consumed Bridge.Random.real")
end)

spec("XG Effect 3D matrix order (Reset->Scale->RotateY->RotateZ) and terrain Z aim beam tip accurately at all 360° angles", function()
    local opLog = {}
    local function matMul(A, B)
        local C = {}
        for r = 1, 3 do
            C[r] = {}
            for c = 1, 3 do
                C[r][c] = A[r][1] * B[1][c] + A[r][2] * B[2][c] + A[r][3] * B[3][c]
            end
        end
        return C
    end
    local function matVec(M, v)
        return {
            M[1][1] * v[1] + M[1][2] * v[2] + M[1][3] * v[3],
            M[2][1] * v[1] + M[2][2] * v[2] + M[2][3] * v[3],
            M[3][1] * v[1] + M[3][2] * v[2] + M[3][3] * v[3],
        }
    end
    local function matId()
        return { { 1, 0, 0 }, { 0, 1, 0 }, { 0, 0, 1 } }
    end

    local probeX, probeY = 0, 0
    local mockJass = {
        AddSpecialEffect = function(_, x, y)
            return { x = x, y = y, z = 0, size = 1.0, mat = matId() }
        end,
        DestroyEffect = function() end,
        Location = function(x, y) probeX, probeY = x, y; return { tag = "loc" } end,
        MoveLocation = function(_, x, y) probeX, probeY = x, y end,
        GetLocationZ = function() return (probeX < 0) and -32.0 or 16.0 end,
    }
    local mockJapi = {
        EXEffectMatReset = function(e)
            opLog[#opLog + 1] = "Reset"
            e.mat = matId()
        end,
        EXSetEffectSize = function(e, s)
            opLog[#opLog + 1] = "Size:" .. tostring(s)
            e.size = s
        end,
        EXEffectMatScale = function(e, sx, sy, sz)
            opLog[#opLog + 1] = "Scale"
            e.mat = matMul({ { sx, 0, 0 }, { 0, sy, 0 }, { 0, 0, sz } }, e.mat)
        end,
        EXEffectMatRotateY = function(e, deg)
            opLog[#opLog + 1] = "RotY"
            local r = math.rad(deg)
            local c, s = math.cos(r), math.sin(r)
            e.mat = matMul({ { c, 0, s }, { 0, 1, 0 }, { -s, 0, c } }, e.mat)
        end,
        EXEffectMatRotateZ = function(e, deg)
            opLog[#opLog + 1] = "RotZ"
            local r = math.rad(deg)
            local c, s = math.cos(r), math.sin(r)
            e.mat = matMul({ { c, -s, 0 }, { s, c, 0 }, { 0, 0, 1 } }, e.mat)
        end,
        EXSetEffectXY = function(e, x, y) e.x, e.y = x, y end,
        EXSetEffectZ = function(e, z) e.z = z end,
    }
    local env = setmetatable({}, { __index = _G })
    env.require = function(name)
        if name == "jass.common" then return mockJass end
        if name == "jass.japi" then return mockJapi end
        if name == "xg.timer" then return { after = function() end } end
        error("unexpected require in xg.effect test: " .. tostring(name))
    end
    local Effect = assert(loadfile(assert(package.searchpath("xg.effect", package.path)), "t", env))("xg.effect")

    -- 1) 验证 getTerrainZ 复用单句柄且准确读值
    eq(Effect.getTerrainZ(-100, 0), -32.0, "terrainZ on canal side")
    eq(Effect.getTerrainZ(100, 0), 16.0, "terrainZ on plaza side")

    -- 2) 验证 create(opts) 与 setTransform 对全部 7 个世界角度（含 90°/270°/135°/315°）光束尖端误差 < 0.05 码
    local baseLen = 760.0
    local testAngles = { 0, 45, 90, 135, 180, 270, 315 }
    for idx = 1, #testAngles do
        local yaw = testAngles[idx]
        local sx, sy, sz = -200, 100, -32 + 220 + 126
        local hDist = 340
        local hx = sx + math.cos(math.rad(yaw)) * hDist
        local hy = sy + math.sin(math.rad(yaw)) * hDist
        local hz = 16 + 10
        local dropZ = sz - hz
        local dist3D = math.sqrt(hDist * hDist + dropZ * dropZ)
        local pitch = math.deg(math.atan(dropZ, hDist))
        local scaleX = dist3D / baseLen

        opLog = {}
        local fx = Effect.create("beam.mdx", sx, sy, {
            z = sz, yawDeg = yaw, pitchDeg = pitch, scaleX = scaleX, scaleY = 1.18, scaleZ = 1.18,
        })
        eq(opLog[1], "Size:1.0", "create non-uniform scale resets uniform size to 1.0")
        eq(opLog[2], "Scale", "create applies Scale first")
        eq(opLog[3], "RotY", "create applies RotateY before RotateZ")
        eq(opLog[4], "RotZ", "create applies RotateZ last")
        local tip = matVec(fx.mat, { baseLen, 0, 0 })
        local wx, wy, wz = fx.x + tip[1] * fx.size, fx.y + tip[2] * fx.size, fx.z + tip[3] * fx.size
        assert(math.abs(wx - hx) < 0.05 and math.abs(wy - hy) < 0.05 and math.abs(wz - hz) < 0.05,
            string.format("create tip mismatch at yaw=%d: got (%.2f,%.2f,%.2f) vs (%.2f,%.2f,%.2f)", yaw, wx, wy, wz, hx, hy, hz))

        opLog = {}
        Effect.setTransform(fx, yaw, pitch, scaleX, 1.18, 1.18)
        eq(opLog[1], "Reset", "setTransform resets matrix first")
        eq(opLog[2], "Size:1.0", "setTransform keeps uniform size 1.0")
        eq(opLog[3], "Scale", "setTransform applies Scale before rotations")
        eq(opLog[4], "RotY", "setTransform applies RotateY before RotateZ")
        eq(opLog[5], "RotZ", "setTransform applies RotateZ last")
        local tip2 = matVec(fx.mat, { baseLen, 0, 0 })
        local wx2, wy2, wz2 = fx.x + tip2[1] * fx.size, fx.y + tip2[2] * fx.size, fx.z + tip2[3] * fx.size
        assert(math.abs(wx2 - hx) < 0.05 and math.abs(wy2 - hy) < 0.05 and math.abs(wz2 - hz) < 0.05,
            string.format("setTransform tip mismatch at yaw=%d", yaw))
    end
end)

spec("DamagePipeline scales floating text size with damage and highlights crits/reactions", function()
    local w = createWorld({ 0 })
    local floats = {}
    w.B.Effect.floatText = function(txt, x, y, opt)
        floats[#floats + 1] = { txt = txt, x = x, y = y, opt = opt }
    end
    local Damage = w.load("core.damage_pipeline")
    local sLow = Damage.computeFloatStyle(40, {})
    local sMid = Damage.computeFloatStyle(400, {})
    local sHigh = Damage.computeFloatStyle(2500, {})
    local sCrit = Damage.computeFloatStyle(2500, { physCrit = true })
    local sSpellCrit = Damage.computeFloatStyle(6500, { spellCritMult = 1.8, mult = 2.0 })
    local sMega = Damage.computeFloatStyle(999999, { physCrit = true })
    local sSec = Damage.computeFloatStyle(40, { isSecondary = true })

    assert(sLow.size < sMid.size and sMid.size < sHigh.size, "higher damage produces strictly larger float font")
    assert(sCrit.size > sHigh.size, "physical crit produces larger font than equal normal damage")
    eq(sCrit.r, 255); eq(sCrit.priority, true)
    assert(sCrit.text:sub(-1) == "!", "crit damage text ends with exclamation")
    assert(sSpellCrit.size > sCrit.size or sSpellCrit.text:sub(-2) == "!!", "mega spell crit scales further")
    eq(sSpellCrit.b, 255); eq(sSpellCrit.priority, true)
    assert(sMega.size <= 0.036 + 1e-6, "crit font size clamped to safe War3 ceiling")
    assert(sSec.size >= 0.0185 and sSec.size <= sLow.size, "secondary tick respects minSize floor")

    -- 集成验证 Damage.fire 调用动态飘字
    local hero = w.B.Unit.create(0, "H001", 0, 0)
    local mob = w.B.Unit.create(12, "m1", 100, 0)
    mob.hp = 50000; mob.maxHp = 50000
    Damage.fire({ source = hero, target = mob, amount = 60, type = "magic" })
    Damage.fire({ source = hero, target = mob, amount = 6000, type = "magic", spellCritMult = 1.75 })
    assert(#floats >= 2, "Damage.fire emitted floating damage texts")
    assert(floats[#floats].opt.size > floats[1].opt.size, "high-dmg spell crit floatText is larger than low normal hit")
    eq(floats[#floats].opt.priority, true, "high-dmg crit marks priority=true")
end)

spec("ArenaSpawner supports autoClear=false, onWaveEmpty, spawnWave, setAutoClear, and single-fire completeRoom", function()
    local w = createWorld({ 0 })
    local Arena = w.load("systems.arena_spawner")
    local clearedCount = 0
    local waveEmptyCount = 0

    local u1 = Arena.startRoom({
        scope = "test_arena",
        owner = 12,
        waves = { { unitType = "ugho", count = 2, x = 0, y = 0 } },
        autoClear = false,
        onWaveEmpty = function() waveEmptyCount = waveEmptyCount + 1 end,
        onClear = function() clearedCount = clearedCount + 1 end,
    })
    eq(#u1, 2)
    eq(Arena.aliveCount("test_arena"), 2)

    -- 击杀第 1 波：因为 autoClear=false，不得触发 onClear，但应触发 onWaveEmpty
    w.B.Unit.kill(u1[1])
    w.B.Unit.kill(u1[2])
    eq(Arena.aliveCount("test_arena"), 0)
    eq(clearedCount, 0, "autoClear=false prevents premature room clear")
    eq(waveEmptyCount, 1, "onWaveEmpty fires when wave becomes empty")

    -- 追加第 2 波并通过 completeRoom 提前结房（清除残敌且仅触发 1 次 onClear）
    local u2 = Arena.spawnWave("test_arena", { { unitType = "uske", count = 3, x = 50, y = 50 } })
    eq(#u2, 3)
    eq(Arena.aliveCount("test_arena"), 3)
    eq(Arena.completeRoom("test_arena", { removeRemaining = true, triggerOnClear = true }), true)
    eq(Arena.aliveCount("test_arena"), 0)
    eq(w.B.Unit.isAlive(u2[1]), false, "completeRoom removes surviving enemies")
    eq(clearedCount, 1, "completeRoom triggers onClear once")
    eq(Arena.completeRoom("test_arena"), false, "re-entrant completeRoom is a safe no-op")
end)

spec("XG Player.shakeCamera creates timers synchronously on all clients to prevent desync", function()
    local timerCount = 0
    local cancelledCount = 0
    local noiseCalls = {}
    local localPlayer = 0
    local mockJass = {
        GetLocalPlayer = function() return localPlayer end,
        GetPlayerId = function(p) return p end,
        CameraSetSourceNoise = function(mag, vel)
            noiseCalls[#noiseCalls + 1] = { lp = localPlayer, mag = mag, vel = vel }
        end,
    }
    local scheduled = {}
    local mockTimer = {
        after = function(_, fn)
            timerCount = timerCount + 1
            local h = {
                fn = fn,
                cancel = function() cancelledCount = cancelledCount + 1 end,
            }
            scheduled[#scheduled + 1] = h
            return h
        end,
    }
    local env = setmetatable({}, { __index = _G })
    env.require = function(name)
        if name == "jass.common" then return mockJass end
        if name == "xg.timer" then return mockTimer end
        error("unexpected require in xg.player test: " .. tostring(name))
    end
    local Player = assert(loadfile(assert(package.searchpath("xg.player", package.path)), "t", env))("xg.player")

    -- 客户端 A (localPlayer=0) 与客户端 B (localPlayer=1) 同时对玩家 0 震屏：两边必须创建相同数量 Timer 句柄，仅客户端 A 调镜头噪声
    localPlayer = 0
    Player.shakeCamera(0, 10, 14, 0.25)
    localPlayer = 1
    Player.shakeCamera(0, 10, 14, 0.25)
    eq(timerCount, 2, "both local and remote clients allocate deterministic Timer handle")
    eq(#noiseCalls, 1, "only matching localPlayer applies CameraSetSourceNoise")
    eq(noiseCalls[1].lp, 0)

    -- 同一客户端内再次对玩家 0 震屏（先重置计数），只取消玩家 0 的前一次 Timer，不干扰玩家 1 的震屏槽
    cancelledCount = 0
    localPlayer = 1
    Player.shakeCamera(1, 8, 12, 0.25)
    Player.shakeCamera(0, 12, 16, 0.25)
    eq(cancelledCount, 1, "re-shaking same player cancels only that player's previous timer")
    scheduled[#scheduled].fn()
end)

spec("UiPool.register with visible=true succeeds without nil removeFromStack error", function()
    local w = createWorld({ 0 })
    w.B.UI = {
        isAvailable = function() return true end,
        getGameUI = function() return 1 end,
        Anchor = { CENTER = 4 },
        createBackdrop = function() return 99 end,
        setAbsPos = noop,
        setAlpha = noop,
        setIgnoreTrackEvents = noop,
        setVisible = noop,
    }
    local UiPool = w.load("ui_core.ui_pool")
    UiPool.register("preopen_test", 123, { layer = 2, visible = true })
    eq(UiPool.isVisible("preopen_test"), true)
    eq(UiPool.topModal(), "preopen_test")
end)

spec("XG.Player.finishGame triggers RemovePlayer(DEFEAT) and EndGame(true) when requested", function()
    local removed, ended, msgs = {}, {}, {}
    local env = setmetatable({
        pcall = pcall,
        tostring = tostring,
        type = type,
        math = math,
        table = table,
    }, { __index = _G })
    env.require = function(name)
        if name == "jass.common" then
            return {
                PLAYER_GAME_RESULT_VICTORY = 0,
                PLAYER_GAME_RESULT_DEFEAT = 1,
                DisplayTimedTextToPlayer = function(p, x, y, dur, text)
                    msgs[#msgs + 1] = { p = p, text = text }
                end,
                RemovePlayer = function(p, res)
                    removed[#removed + 1] = { p = p, res = res }
                end,
                EndGame = function(flag)
                    ended[#ended + 1] = flag
                end,
            }
        end
        error("unexpected require in finishGame test: " .. tostring(name))
    end
    local Player = assert(loadfile(assert(package.searchpath("xg.player", package.path)), "t", env))("xg.player")
    local ok = Player.finishGame({ id = 0 }, false, "defeat", true)
    eq(ok, true)
    eq(#removed, 1)
    eq(removed[1].res, 1)
    eq(#ended, 1)
    eq(ended[1], true)
    eq(#msgs, 1)
    eq(msgs[1].text, "defeat")
end)

spec("DamagePipeline supports spell crit on skill true damage while keeping non-skill true damage uncrit", function()
    local w = createWorld({ 0 })
    w.B.Random = { int = function(lo) return lo end }
    w.B.Unit.damageTrue = function(src, tgt, amt)
        return w.B.Unit.damage(src, tgt, amt, false)
    end
    local Damage = w.load("core.damage_pipeline")
    local AttrManager = w.load("core.attr_manager")
    local Entity = w.load("core.entity")
    Damage.configure({ baseCritDamage = 165 })

    local hero = w.B.Unit.create(0, "H001", 0, 0)
    Entity.bindHero(0, hero)
    AttrManager.setSource(0, "test_crit", { spellCrit = 50, spellCritDmg = 30 })
    local mob = w.B.Unit.create(12, "m1", 100, 0)
    mob.hp = 50000; mob.maxHp = 50000

    local skillTrue = Damage.fire({ source = hero, target = mob, amount = 100, type = Damage.TYPE_TRUE, isSkill = true, skipPipelineSpellAmp = true })
    local rawTrue = Damage.fire({ source = hero, target = mob, amount = 100, type = Damage.TYPE_TRUE, isSkill = false, skipPipelineSpellAmp = true })
    local secTrue = Damage.fire({ source = hero, target = mob, amount = 100, type = Damage.TYPE_TRUE, isSkill = true, isSecondary = true, skipPipelineSpellAmp = true })

    eq(skillTrue, 195, "isSkill true damage rolls spell crit with spellCritDmg")
    eq(rawTrue, 100, "non-skill true damage does not roll spell crit")
    eq(secTrue, 100, "secondary true damage does not roll spell crit")
end)

spec("DamagePipeline physRes (flat subtraction), magRes (percentage), and StatApplier real-time attack interval/speed", function()
    local w = createWorld({ 0 })
    local AttrManager = w.load("core.attr_manager")
    local Damage = w.load("core.damage_pipeline")
    local StatApplier = w.load("core.stat_applier")

    -- 1) 纯计算正反例：物抗直接加减法 (120 - 100 = 20; 80 - 100 = 1 保底; 负抗增伤)
    eq(Damage.applyPhysicalResist(120, 100, 1), 20, "physRes 100 vs 120 atk -> 20 dmg")
    eq(Damage.applyPhysicalResist(80, 100, 1), 1, "physRes exceeding atk floors at 1")
    eq(Damage.applyPhysicalResist(100, -25, 1), 125, "negative physRes amplifies physical dmg")

    -- 2) 魔抗百分比减免 (magRes=10 -> 90%; 上限 75% 截断)
    eq(Damage.applyMagicResist(100, 10, 75), 90, "magRes 10 -> 90% magic dmg taken")
    eq(Damage.applyMagicResist(100, 90, 75), 25, "magRes clamped at 75% cap")
    eq(Damage.applyMagicResist(100, -20, 75), 120, "negative magRes amplifies magic dmg")

    -- 3) 管线集成：物理走物抗直减、魔法走魔抗百分比、真实伤害无视双抗
    Damage.configure({ resist = { enabled = true, minPhysicalDamage = 1, maxMagicResist = 75 } })
    local attacker = w.B.Unit.create(0, "H001", 0, 0)
    local target = w.B.Unit.create(12, "m1", 100, 0)
    target.hp = 2000; target.maxHp = 2000
    AttrManager.setSource(target, "resist_test", { physRes = 100, physResPct = 0, magRes = 10 })

    local hp0 = target.hp
    Damage.fire({ source = attacker, target = target, amount = 120, type = Damage.TYPE_PHYSICAL, silent = true })
    eq(hp0 - target.hp, 20, "Damage.fire physical applies flat physRes subtraction")

    local hp1 = target.hp
    Damage.fire({ source = attacker, target = target, amount = 100, type = Damage.TYPE_MAGIC, silent = true })
    eq(hp1 - target.hp, 90, "Damage.fire magic applies percentage magRes mitigation")

    local hp2 = target.hp
    Damage.fire({ source = attacker, target = target, amount = 100, type = Damage.TYPE_TRUE, silent = true })
    eq(hp2 - target.hp, 100, "Damage.fire true bypasses physRes and magRes")

    -- 4) StatApplier 实时攻击间隔 (0x25) 与攻速 (0x51) 同步 + 上限钳制
    local hero = w.B.Unit.create(0, "H008", 0, 0)
    hero.atkInterval = 1.60
    hero.atkSpeed = 0
    StatApplier.registerUnit(hero, { minAtkInterval = 0.25, maxAtkInterval = 3.00 })
    AttrManager.setApplier(function(t, total) StatApplier.apply(t, total) end)
    AttrManager.setSource(hero, "gear", { atkIntervalReduce = 0.35, aspd = 120 })
    AttrManager.recalc(hero)
    assert(math.abs(hero.atkInterval - 1.25) < 1e-4, "atkInterval reduced in real time to 1.25s")
    assert(math.abs(hero.atkSpeed - 1.20) < 1e-4, "atkSpeed updated in real time to +1.20")
end)

print(string.format("\nframework_core_spec: %d passed, %d failed", passed, failed))
if failed > 0 then
    os.exit(1)
end
