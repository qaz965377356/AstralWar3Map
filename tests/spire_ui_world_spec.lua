-- 《碎渊高塔 / Astral Spire》实机世界交互与 UI 同步全链路回归测试
-- 覆盖：UiSync 大厅选人+AI/启程、原生命令卡施法接线、6格装备金币直点升级、
--       杀敌3选1进化转职、Boss 红圈预警->AI闪避->到期扣血、局终特效与定时器零泄漏。
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path

local function noop() end
local function eq(a, b, label)
    assert(a == b, (label or "value") .. ": expected " .. tostring(b) .. ", got " .. tostring(a))
end

local function makeWorld()
    local w = {
        modules = {},
        deaths = {},
        fountains = {},
        visitors = {},
        bursts = {},
        spellHandlers = {},
        chatHandlers = {},
        syncHandlers = {},
        everyTimers = {},
        afterTimers = {},
        fxMoves = {},
        effectsCreated = 0,
        effectsDestroyed = 0,
        camerasPanned = 0,
        lastCameraXY = nil,
        lastCameraBounds = nil,
        masterVolume = 1.0,
        goldByPid = { [0] = 0 },
        errors = {},
        nextHid = 200,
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

    w.modules["bridge.engine_bridge"] = {
        DEBUG_MODE = true,
        setMasterVolume = function(s) w.masterVolume = s; return s end,
        Log = { info = noop, warn = noop, error = function(m) w.errors[#w.errors + 1] = m end },
        Util = { safePairs = pairs, s2id = function(s) return s end, colorText = function(_, s) return s end },
        Player = {
            get = function(i) return i end,
            idOf = function(p) return p end,
            owner = function(u) return u.owner end,
            activeUsers = function() return { 0 } end,
            localPlayer = function() return 0 end,
            localId = function() return 0 end,
            setAlliance = noop,
            msg = noop,
            broadcast = noop,
            revealMapFor = noop,
            setCameraBounds = function(_, x1, y1, x2, y2) w.lastCameraBounds = { x1, y1, x2, y2 } end,
            panCamera = function(_, x, y) w.camerasPanned = w.camerasPanned + 1; w.lastCameraXY = { x, y } end,
            setCameraDistance = noop,
            selectUnit = noop,
            setState = noop,
            getGold = function(p) return w.goldByPid[p] or 0 end,
            addGold = function(p, d) w.goldByPid[p] = (w.goldByPid[p] or 0) + d end,
        },
        Unit = {
            create = function(p, id, x, y)
                w.nextHid = w.nextHid + 1
                local unit = {
                    hid = w.nextHid, owner = p, id = id,
                    hp = 800, maxHp = 800, dmg = 35, spd = 300,
                    x = x or 0, y = y or 0, str = 20, agi = 20, int = 20,
                    abilities = {},
                }
                if id == "nFtn" then w.fountains[#w.fountains + 1] = unit end
                if id == "nDoe" or id == "nFox" then w.visitors[#w.visitors + 1] = unit end
                return unit
            end,
            remove = function(u) u.hp = 0 end,
            handleId = function(u) return u and u.hid or 0 end,
            isHero = function(u) return u and type(u.id) == "string" and u.id:match("^%u") ~= nil end,
            isStructure = function() return false end,
            isAlive = function(u) return u ~= nil and (u.hp or 0) > 0 end,
            isEnemy = function(u, p) return u ~= nil and u.owner ~= p end,
            getXY = function(u) return u.x or 0, u.y or 0 end,
            setXY = function(u, x, y) u.x = x; u.y = y end,
            getHp = function(u) return u.hp end,
            getMaxHp = function(u) return u.maxHp end,
            setHp = function(u, hp) u.hp = hp end,
            setMaxHp = function(u, mh, fill) u.maxHp = mh; if fill then u.hp = mh end end,
            reviveHero = function(u, x, y) u.x = x; u.y = y; u.hp = math.floor(u.maxHp * 0.5) end,
            getState = function(u) return u.dmg end,
            baseDamageState = function() return 0 end,
            setBaseDamage = function(u, d) u.dmg = d end,
            getMoveSpeed = function(u) return u.spd end,
            setMoveSpeed = function(u, s) u.spd = s end,
            addAbility = function(u, a) u.abilities[a] = true end,
            removeAbility = function(u, a) u.abilities[a] = nil end,
            issueMove = function(u, x, y) u.x = x; u.y = y end,
            issueAttackTarget = noop,
            isPaused = function(u) return u.paused == true end,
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
            isServerAvailable = function() return false end,
            isLocalFallbackAllowed = function() return true end,
            loadLocalFile = function() return nil end,
            saveLocalFile = function() return true end,
        },
        Event = {
            onTargetOrder = function(fn) w.onOrder = fn end,
            onUnitDeath = function(fn) w.deaths[#w.deaths + 1] = fn end,
            onSpellEffect = function(_, fn) w.spellHandlers[#w.spellHandlers + 1] = fn end,
            onChat = function(prefix, exact, fn)
                w.chatHandlers[#w.chatHandlers + 1] = { prefix = prefix, exact = exact == true, fn = fn }
            end,
            onEsc = noop,
            emit = noop,
        },
        Sync = {
            on = function(tag, fn) w.syncHandlers[tag] = fn end,
            send = function(tag, payload)
                local fn = w.syncHandlers[tag]
                if fn then fn(0, payload) end
            end,
        },
        UI = { isAvailable = function() return false end },
        Effect = {
            create = function(model, x, y, opts)
                w.effectsCreated = w.effectsCreated + 1
                local e = { id = w.effectsCreated, model = model, x = x, y = y, opts = opts }
                w.fxMoves[#w.fxMoves + 1] = { kind = "create", x = x, y = y, e = e }
                return e
            end,
            move = function(e, x, y, z)
                e.z = z
                e.x, e.y = x, y
                w.fxMoves[#w.fxMoves + 1] = { kind = "move", x = x, y = y, e = e }
            end,
            setYaw = noop,
            getTerrainZ = function(x, y) return x*.2 - y*.3 end,
            setTransform = function(e,yaw,pitch) e.yaw,e.pitch = yaw,pitch end,
            destroy = function() w.effectsDestroyed = w.effectsDestroyed + 1 end,
            attach = function(path) w.effectsCreated = w.effectsCreated + 1; return { path = path } end,
            burst = noop,
            timed = function(path) w.bursts[#w.bursts + 1] = path end,
            floatText = noop,
            staticLabel = function() return { label = true } end,
            destroyLabel = noop,
        },
        Timer = {
            every = function(dt, fn)
                local h = { dt = dt, fn = fn, cancelled = false }
                h.cancel = function() h.cancelled = true end
                w.everyTimers[#w.everyTimers + 1] = h
                return h
            end,
            after = function(dt, fn)
                local h = { dt = dt, fn = fn, cancelled = false, fired = false }
                h.cancel = function() h.cancelled = true end
                w.afterTimers[#w.afterTimers + 1] = h
                return h
            end,
        },
    }
    return w
end

-- 固定标题走地图内字体。未收录字符整行回退，再切回同一控件时恢复标题字体。
do
    local w = makeWorld()
    local kit = w.load("ui_core.ui_kit")
    local ui = w.load("bridge.engine_bridge").UI
    local cfg = w.load("config.ui_layout_cfg")
    local calls = {}
    ui.setFont = function(frame, font, size)
        calls[#calls + 1] = font or "default"
        eq(size, cfg.fonts.title, "font fallback retains size")
    end
    ui.setText = function(frame, txt) frame.text = txt end
    local f = {}
    local set = kit.bindHeading(f, cfg.fonts.title, "|cffedcd91碎渊高塔|r")
    eq(calls[1], cfg.displayFont, "bundled heading font")
    set("甲乙丙")
    eq(calls[2], "default", "unsupported text uses original game font")
    eq(f.text, "甲乙丙", "fallback retains text")
    set("局外档案")
    set("试炼难度")
    eq(calls[3], cfg.displayFont, "reused title returns to display font")
    eq(#calls, 3, "no redundant setFont")
    local balance = w.load("config.spire_balance_cfg")
    for _, hid in ipairs(balance.heroOrder) do
        local hero = balance.heroes[hid]
        eq(kit.supportsHeading(hero.name), true, hid .. " full title")
        if not hero.reservedSkills then
            eq(kit.supportsHeading("融合·" .. hero.evoPassive.shortName), true, hid .. " fusion")
            eq(kit.supportsHeading(balance.survival.awakenings[hid].text), true, hid .. " awakening")
        end
    end
end

-- HUD 英雄格、左侧装备和原生安全区互不覆盖。
do
    local w = makeWorld()
    local cfg = w.load("config.ui_layout_cfg")
    local hud = cfg.hud
    local gear, actions, status = hud.relicBar, hud.actionDock, hud.heroStatus
    assert(gear.left + gear.w <= actions.left and actions.left + actions.w <= 0.520)
    assert(status.dock.bottom + status.dock.h <= gear.bottom)
    assert(status.buffBottom >= math.max(gear.bottom + gear.h, actions.bottom + actions.h))
    assert(status.dock.left + status.dock.w <= hud.consoleInventory.left)
    local kit = w.load("ui_core.ui_kit")
    eq(kit.supportsHeading("青莲剑仙·清玄"), true, "hero heading")
    eq(kit.supportsHeading("骷髅战士"), false, "enemy uses full font")
end

-- ============================================================================
-- 用例 1：UiSync 大厅选主角+AI 启程 -> 原生施法 -> 6格装备直点升级 -> 进化3选1 -> UI 快照
-- ============================================================================
do
    local w = makeWorld()
    w.load("modules.main").start()
    eq(w.masterVolume, 0.5, "startup lowers master volume to 50% by default")
    for i = 1, #w.chatHandlers do
        local h = w.chatHandlers[i]
        if h.fn and (h.exact and "-vol 30" == h.prefix or (not h.exact and string.sub("-vol 30", 1, #h.prefix) == h.prefix)) then
            h.fn(0, "-vol 30")
        end
    end
    eq(w.masterVolume, 0.3, "chat -vol 30 sets local master volume to 30%")
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local UiSync = w.load("core.ui_sync")
    local SpireEquip = w.load("modules.spire_equip")
    local SpireUI = w.load("ui.spire_ui")

    -- 通过 UiSync 字符串协议配置大厅并启程（玩家 0 选破军 H001 + AI 霍克 H004 + N2）
    UiSync.request("spire_lobby_cfg", "hero=H001;ai=H004;diff=2")
    UiSync.request("spire_start", "1")
    eq(Mode.getState().floor, 1, "UiSync spire_start starts survival match")
    assert(w.camerasPanned >= 2, "camera panned on hub and arena entry")
    local heroCheck = Entity.getHero(0)
    assert(w.lastCameraBounds ~= nil and heroCheck.x >= w.lastCameraBounds[1] and heroCheck.x <= w.lastCameraBounds[3],
        "camera bounds must enclose hero X coordinate")
    assert(heroCheck.y >= w.lastCameraBounds[2] and heroCheck.y <= w.lastCameraBounds[4],
        "camera bounds must enclose hero Y coordinate")
    eq(w.lastCameraXY[1], heroCheck.x, "camera pans directly to hero X")
    eq(w.lastCameraXY[2], heroCheck.y, "camera pans directly to hero Y")
    eq(#w.fountains, 4, "four selectable springs")

    -- 模拟 War3 原生技能栏触发破军 Q（A005）
    local hero = Entity.getHero(0)
    local mob = Mode.getState().roomEnemies[1]
    local hpBefore = mob.hp
    for i = 1, #w.spellHandlers do
        w.spellHandlers[i](hero, "A005", mob.x, mob.y, nil)
    end
    assert(mob.hp < hpBefore, "native spell effect A005 dealt damage via SpireSkills.cast")

    -- 验证霍克 AI 靠近怪物后能自动施放 Q 裂阵盾击并造成伤害
    local aiUnit = w.load("modules.spire_ai_partner").getUnit()
    mob = Mode.spawnHordeWave(1)[1]
    aiUnit.x, aiUnit.y = mob.x + 80, mob.y
    local mobHpBeforeAI = mob.hp
    local aiRes = w.load("modules.spire_ai_partner").step(0.5, { leader = hero, enemies = Mode.getState().roomEnemies })
    eq(aiRes.action, "cast_q", "Hawke AI casts Q when within melee range")
    assert(mob.hp < mobHpBeforeAI, "Hawke AI Q dealt real damage to enemy")

    -- 通过 UiSync 点击底栏装备购买与升级
    Mode.getState().stardust[0] = 500
    UiSync.request("spire_equip_click", "weapon")
    eq(SpireEquip.getLevel(0, "weapon"), 1, "spire_equip_click buys weapon Lv.1")
    UiSync.request("spire_equip_click", "weapon")
    eq(SpireEquip.getLevel(0, "weapon"), 2, "spire_equip_click upgrades weapon to Lv.2")

    -- 触发进化 3 选 1 并通过 draft_pick 字符串同步选择第 1 张进化英雄
    local choices = Mode.triggerEvolutionDraft(0, false)
    local beforeHeroId = Mode.getState().heroChoices[0]
    UiSync.request("draft_pick", choices[1].fusion and "2" or "1")
    local afterHeroId = Mode.getState().heroChoices[0]
    assert(afterHeroId ~= beforeHeroId, "draft_pick evolves hero to selected candidate")
    assert(#(Mode.getState().inheritedPassives[0] or {}) >= 2, "inheritedPassives records old and new passives")

    -- UI 快照校验（20m 计时、下位首领倒计时、进化进度、6 件装备视图、难度）
    local snap = SpireUI.getSnapshot(0)
    assert(snap ~= nil and snap.durationSec == 1200, "UI snapshot exposes 20m duration")
    eq(snap.reviveTokens, 3, "UI shows available revive tokens")
    assert(snap.nextBossSec ~= nil and snap.nextBossSec <= 300, "UI snapshot exposes next boss countdown")
    assert(#snap.skillRows == 4 and snap.skillRows[1].unlocked == true, "UI snapshot exposes Q/W/E/R progression")
    assert(type(snap.equipViews) == "table" and #snap.equipViews == 6, "UI snapshot exposes 6 simple equip views")
    assert(type(snap.inheritedPassives) == "table" and #snap.inheritedPassives >= 2, "UI snapshot exposes inherited passives")
    assert(type(snap.difficultyName) == "string" and snap.difficultyName ~= "", "UI snapshot exposes difficulty display name")
end

-- ============================================================================
-- 用例 2：Boss 红圈预警 -> AI 霍克闪避 -> 剑仙 W 折返 -> 局终零特效泄漏
-- ============================================================================
do
    local w = makeWorld()
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local SpireWorld = w.load("modules.spire_world")
    local AIPartner = w.load("modules.spire_ai_partner")

    Mode.beginClimb()
    local boss = Mode.spawnScheduledBoss(1)
    assert(boss ~= nil, "scheduled Boss 1 spawned")
    local hero = Entity.getHero(0)
    local ai = AIPartner.getUnit()

    ai.x, ai.y = hero.x + 20, hero.y
    local heroHpBefore = hero.hp
    local aiHpBefore = ai.hp
    SpireWorld.triggerBossShock(boss, hero.x, hero.y, 180, { 0 })
    local dodgeRes = AIPartner.step(0.5, { leader = hero, enemies = Mode.getState().roomEnemies })
    eq(dodgeRes.action, "dodge_telegraph", "AI dodged Boss telegraph before detonation")

    local lastTimer = w.afterTimers[#w.afterTimers]
    assert(lastTimer ~= nil, "boss shock timer scheduled")
    lastTimer.fn()
    assert(hero.hp < heroHpBefore, "hero standing in red ring took shock damage")
    eq(ai.hp, aiHpBefore, "AI outside red ring took zero shock damage")

    -- 顺带验证青莲剑仙 H008 真实物编技能 ID (A046) 施放有效且未解锁的 A047..A049 已被卸载
    local wSi = makeWorld()
    wSi.load("modules.main").start()
    local ModeSi = wSi.load("modes.astral_spire")
    ModeSi.configureLobby({ heroId = "H008", aiEnabled = true, aiHeroId = "H004" })
    ModeSi.beginClimb()
    local siHero = wSi.load("core.entity").getHero(0)
    assert(siHero.abilities["A046"] == true, "Lv.1 SwordImmortal has Q (A046)")
    assert(siHero.abilities["A047"] == nil and siHero.abilities["A048"] == nil and siHero.abilities["A049"] == nil,
        "Lv.1 SwordImmortal removes locked W/E/R from command card")
    local siMob = ModeSi.getState().roomEnemies[1]
    local siMobHp0 = siMob.hp
    for i = 1, #wSi.spellHandlers do
        wSi.spellHandlers[i](siHero, "A046", siMob.x, siMob.y, nil)
    end
    assert(siMob.hp < siMobHp0, "SwordImmortal native Q (A046) deals real damage")

    -- 校验剑仙 W (A047) 飞剑从英雄真实 (X,Y) 出发 -> 飞往目标点 -> 追踪折返回移动后的英雄位置
    wSi.load("modules.spire_skills").syncLevelTo(siHero, 2)
    siHero.x, siHero.y = -300, -200
    wSi.fxMoves = {}
    local targetX, targetY = 200, 300
    for i = 1, #wSi.spellHandlers do
        wSi.spellHandlers[i](siHero, "A047", targetX, targetY, nil)
    end
    local st = wSi.load("modules.spire_skills").getState(siHero)
    local pair = st.lotus
    assert(pair[1].away and pair[2].away, "native Q then W launches exactly two blades")
    local gold = pair[2]
    assert(gold.fx.model:find("DawnJian.mdx",1,true))
    eq(gold.x,-348,"W leaves from behind the caster")
    eq(gold.y,-249,"W leaves from the second shoulder")
    eq(gold.recall.dt,3,"independent 3s recall")
    for i=1,8 do pair.timer.fn() end
    gold.strike.fn()
    assert(math.abs(gold.fx.x-gold.tx)<1 and math.abs(gold.fx.y-gold.ty)<1)
    siHero.x,siHero.y = -100,-50
    for i=9,100 do pair.timer.fn() end
    gold.recall.fn()
    eq(gold.fx.x,-148,"new shoulder X")
    assert(math.abs(gold.fx.y+99)<3 and not gold.away and pair[1].away)
    assert(math.abs(gold.fx.z-(gold.fx.x*.2-gold.fx.y*.3)-113)<6,"terrain-relative bob")
    assert(gold.fx.pitch < -50,"tip up at rest")
    ModeSi.finishMatch("victory")
    eq(wSi.effectsCreated, wSi.effectsDestroyed, "swords retired at match end")

    -- 校验怪物池绝不包含 ugrm（石像形态不可攻击）
    local RoomsCfg = wSi.load("config.spire_rooms_cfg")
    for act = 1, 3 do
        for _, uid in ipairs(RoomsCfg.mobPoolsByAct[act]) do
            assert(uid ~= "ugrm", "mob pool must never contain stone-form ugrm")
        end
    end

    -- 局终清理：所有常驻特效必须成对销毁
    Mode.finishMatch("victory")
    eq(w.effectsCreated, w.effectsDestroyed, "all world effects destroyed cleanly on match finish")
    eq(#w.errors, 0, w.errors[1])
end

do
    local w = makeWorld()
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    local world = w.load("modules.spire_world")
    local skills = w.load("modules.spire_skills")
    mode.configureLobby({ heroId = "H001", aiHeroId = "H004", aiEnabled = true })
    assert(mode.beginClimb())
    local state = mode.getState()
    local hero = w.load("core.entity").getHero(0)
    local ai = w.load("modules.spire_ai_partner").getUnit()
    local north, south = w.fountains[1], w.fountains[2]
    eq(north.owner, 15, "passive neutral building")
    eq(#world.getActivePortals(), 0, "springs never trigger travel gates")
    local before = w.effectsCreated
    world.tick(.5, state)
    world.tick(.5, state)
    eq(w.effectsCreated, before, "skinned hero capes need no duplicate effect handles")
    local timers = #w.afterTimers
    w.onOrder(ai, 851971, north)
    w.onOrder(hero, 851971, state.roomEnemies[1])
    w.onOrder(hero, 851983, north)
    eq(#w.afterTimers, timers, "only smart on a spring by a player hero")
    w.onOrder(hero, 851971, north)
    hero.hp = 0
    w.afterTimers[#w.afterTimers].fn()
    assert(hero.y < 0, "death during order cancels travel")
    hero.hp = 120
    w.onOrder(hero, 851971, north)
    w.afterTimers[#w.afterTimers].fn()
    local r2 = (hero.x - north.x)^2 + (hero.y - north.y)^2
    assert(r2 > 128^2 and r2 < 260^2, "safe arrival in healing range")
    eq(w.lastCameraXY[2], hero.y, "pid zero camera follows")
    timers = #w.afterTimers
    w.onOrder(hero, 851971, south)
    eq(#w.afterTimers, timers, "cooldown shared across four springs")
    world.tick(20, state)
    w.onOrder(hero, 851971, south)
    local pending = w.afterTimers[#w.afterTimers]
    eq(#w.afterTimers, timers + 1, "travel unlocked")
    mode.finishMatch("victory")
    assert(pending.cancelled)
    eq(#w.visitors, 2, "one pair of visitors")
    for _, u in ipairs(w.visitors) do eq(u.hp, 0, "visitor removed on finish") end
    for _, u in ipairs(w.fountains) do eq(u.hp, 0, "building removed") end
    eq(w.effectsCreated, w.effectsDestroyed, "no spring or hero effect leaks")
end

-- 游客错峰出发。灵鹿正常抵达，天狐模拟被地形卡住。
do
    local w = makeWorld()
    local world = w.load("modules.spire_world")
    local room = w.load("config.spire_rooms_cfg").byId.arena_main
    local unit = w.load("bridge.engine_bridge").Unit
    unit.issueMove = function(u, x, y)
        u.orders = (u.orders or 0) + 1
        u.destX, u.destY = x, y
        if u.id == "nDoe" then u.x, u.y = x, y end
    end
    world.spawnArenaFountains(room)
    local deer, fox = w.visitors[1], w.visitors[2]
    for i, u in ipairs(w.visitors) do
        eq(u.owner, 15, "passive visitor")
        assert(not unit.isHero(u))
        for _, pt in ipairs(room.visitors[i].route) do
            assert(math.abs(pt[1]) <= room.hx and math.abs(pt[2]) <= room.hy)
            for _, f in ipairs(room.fountains) do
                assert((pt[1]-f.x)^2 + (pt[2]-f.y)^2 > 300^2)
            end
        end
    end
    local function step(n)
        for _ = 1, n do world.tick(0.5, {}) end
    end
    step(4)
    eq(deer.orders, 1, "deer leaves first")
    eq(fox.orders, nil, "fox still resting")
    step(4)
    eq(deer.orders, 1, "no move spam during rest")
    eq(fox.orders, 1, "fox departs")
    step(10)
    eq(fox.orders, 2, "skip blocked waypoint")
    eq(fox.destX, room.visitors[2].route[3][1], "next stop")
    step(21)
    eq(deer.orders, 8, "one full circuit")
    eq(deer.x, room.visitors[1].route[1][1], "back at start")
    world.spawnArenaFountains(room)
    eq(deer.hp + fox.hp, 0, "old visitors removed on reentry")
    world.clearRoomVisuals()
    step(10)
    eq(w.visitors[3].orders, nil, "no orders after cleanup")
end

do
    local w = makeWorld()
    local director = w.load("modules.spire_vfx_director")
    -- 斗神的连招标记随回血者移动，未恢复生命时只显示连招文字。
    local caster = {x=0, y=0}
    local returns = 0
    w.load("bridge.engine_bridge").Effect.onUnit = function(path, u, socket)
        if path:find("BloodReturn.mdx", 1, true) then
            assert(u == caster and socket == "origin")
            returns = returns + 1
        end
    end
    local hit = {caster=caster, combo={name="浴血",x=150,y=10,count=3}, healed=0}
    director.playHeroSkill("H001", "q", 180, 0, hit)
    eq(returns, 0, "no heal at full health")
    hit.healed = 30
    director.playHeroSkill("H001", "q", 180, 0, hit)
    eq(returns, 1, "one return for the whole pack")
    director.playHeroSkill("H001", "w", 180, 0, {caster=caster})
    local forgePaths = table.concat(w.bursts,",")
    assert(forgePaths:find("Rupture.mdx",1,true) and not forgePaths:find("TelegraphCircle",1,true))
    for _, test in ipairs({
        {"H004","q","Aegis"}, {"H005","e","Ember"}, {"H007","w","Gale"},
        {"H008","q","Lotus"}, {"H009","w","Prism"}, {"H010","e","Tide"},
    }) do
        w.bursts = {}
        director.playHeroSkill(test[1],test[2],180,0,{ caster = { x = 0, y = 0 } })
        if test[1] == "H009" then w.afterTimers[#w.afterTimers].fn() end
        local paths = table.concat(w.bursts,",")
        assert(paths:find(test[3].."Seal.mdx",1,true), test[1])
        assert(not paths:find("TelegraphCircle",1,true), "no hostile marker for ally casts")
        w.bursts = {}
        director.playHeroSkill(test[1], "q", 180, 0, { caster = {x=0,y=0},
            combo = {name="连招",x=150,y=10,count=3} })
        local _, count = table.concat(w.bursts,","):gsub(test[3].."Coda%.mdx", "")
        eq(count, 1, "one signature per combo, independent of target count")
    end
    -- R 的升空阵由持续句柄负责，只有连招另播一次 PrismCoda。
    w.bursts = {}
    local cast = {caster = {x=0,y=0}}
    director.playHeroSkill("H009","r",180,0,cast)
    eq(#w.bursts, 0, "no duplicate seal or combo on normal R")
    cast.combo = {name="连招",x=150,y=10,count=3}
    director.playHeroSkill("H009","r",180,0,cast)
    eq(#w.bursts, 1, "one H009 R combo")
    assert(w.bursts[1]:find("PrismCoda.mdx",1,true))
    director.clearAll()
end

-- 上坡、下坡、贴身和反向龙息从同一龙口落到目标平面。
do
    local w=makeWorld()
    local director=w.load("modules.spire_vfx_director")
    local fx=w.load("bridge.engine_bridge").Effect
    local models={}
    fx.getTerrainZ=function(x,y) return x*.24-y*.45 end
    fx.timed=function(path,x,y,d,opts) models[#models+1]={path=path,x=x,y=y,o=opts} end
    for _,p in ipairs({{600,20},{-200,480},{200,-700},{0,0}}) do
        models={}
        director.playHeroSkill("H011","e",p[1],p[2],{fromX=0,fromY=0,sealCount=2,
            castYaw=math.deg(math.atan(p[2],p[1]))})
        eq(#models,3)
        local a,b,c = table.unpack(models)
        assert(a.path:find("JadeHerald") and b.path:find("SunThread") and c.path:find("SunBloom"))
        eq(a.x,b.x); eq(a.y,b.y); eq(a.o.z,b.o.z)
        local yaw,pitch,len=math.rad(b.o.yawDeg),math.rad(b.o.pitchDeg),600*b.o.scaleX
        assert(math.abs(b.x+len*math.cos(pitch)*math.cos(yaw)-p[1])<.001)
        assert(math.abs(b.y+len*math.cos(pitch)*math.sin(yaw)-p[2])<.001)
        assert(math.abs(b.o.z-len*math.sin(pitch)-c.o.z-8)<.001)
    end
end

print("PASS  spire_ui_world_spec: UiSync, native cast, 6-equip click, evolution, boss shock & cleanup passed!")
