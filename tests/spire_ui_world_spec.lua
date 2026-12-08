-- 《碎渊高塔 / Astral Spire》实机世界交互与 UI 同步全链路回归测试
-- 覆盖：UiSync 大厅选人+AI/启程、原生命令卡施法接线、实体传送门步入自动切房、
--       Boss 红圈预警->AI闪避->到期扣血、局终特效与定时器零泄漏、UI 快照完整性。
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path

local function noop() end
local function eq(a, b, label)
    assert(a == b, (label or "value") .. ": expected " .. tostring(b) .. ", got " .. tostring(a))
end

local function makeWorld()
    local w = {
        modules = {},
        deaths = {},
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
                return {
                    hid = w.nextHid, owner = p, id = id,
                    hp = 800, maxHp = 800, dmg = 35, spd = 300,
                    x = x or 0, y = y or 0, str = 20, agi = 20, int = 20,
                    abilities = {},
                }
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
                assert(z == nil, "boomerang move must NOT pass hardcoded absolute z")
                e.x, e.y = x, y
                w.fxMoves[#w.fxMoves + 1] = { kind = "move", x = x, y = y, e = e }
            end,
            setYaw = noop,
            destroy = function() w.effectsDestroyed = w.effectsDestroyed + 1 end,
            attach = function() return {} end,
            burst = noop,
            timed = noop,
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

-- ============================================================================
-- 用例 1：UiSync 大厅选主角+AI 启程 -> 原生命令卡施法 -> 清房传送门步入自动切层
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
    local SpireWorld = w.load("modules.spire_world")
    local SpireUI = w.load("ui.spire_ui")

    -- 通过 UiSync 字符串协议配置大厅并启程（玩家 0 选破军 H001 + AI 霍克 H004 + N2）
    UiSync.request("spire_lobby_cfg", "hero=H001;ai=H004;diff=2")
    UiSync.request("spire_start", "1")
    eq(Mode.getState().floor, 1, "UiSync spire_start enters 1F")
    assert(w.camerasPanned >= 2, "camera panned on hub and 1F entry")
    local heroCheck = Entity.getHero(0)
    assert(w.lastCameraBounds ~= nil and heroCheck.x >= w.lastCameraBounds[1] and heroCheck.x <= w.lastCameraBounds[3],
        "camera bounds must enclose hero X coordinate")
    assert(heroCheck.y >= w.lastCameraBounds[2] and heroCheck.y <= w.lastCameraBounds[4],
        "camera bounds must enclose hero Y coordinate")
    eq(w.lastCameraXY[1], heroCheck.x, "camera pans directly to hero X")
    eq(w.lastCameraXY[2], heroCheck.y, "camera pans directly to hero Y")

    -- 模拟 War3 原生技能栏触发青莲剑仙 Q（A046）与破军 Q（A005）
    local hero = Entity.getHero(0)
    local mob = Mode.getState().roomEnemies[1]
    local hpBefore = mob.hp
    for i = 1, #w.spellHandlers do
        w.spellHandlers[i](hero, "A005", mob.x, mob.y, nil)
    end
    assert(mob.hp < hpBefore, "native spell effect A005 dealt damage via SpireSkills.cast")

    -- 验证霍克 AI 靠近怪物后能自动施放 Q 裂阵盾击并造成伤害
    local aiUnit = w.load("modules.spire_ai_partner").getUnit()
    aiUnit.x, aiUnit.y = mob.x + 80, mob.y
    local mobHpBeforeAI = mob.hp
    local aiRes = w.load("modules.spire_ai_partner").step(0.5, { leader = hero, enemies = Mode.getState().roomEnemies })
    eq(aiRes.action, "cast_q", "Hawke AI casts Q when within melee range")
    assert(mob.hp < mobHpBeforeAI, "Hawke AI Q dealt real damage to enemy")

    -- 清空 1F 后自动生成北侧实体传送门光柱，主角走入 1 号门范围自动切 2F
    for i = 1, #Mode.getState().roomEnemies do
        local e = Mode.getState().roomEnemies[i]
        e.hp = 0
        for d = 1, #w.deaths do w.deaths[d](e, hero) end
    end
    local portals = SpireWorld.getActivePortals()
    assert(#portals >= 2, "clearing 1F spawned north portal beams")

    -- 先验证三选一未选时不会误踩传送门，再通过 PanelDraft 的字符串同步 "draft_pick" 选中第 1 张流派遗物
    hero.x, hero.y = portals[1].x + 20, portals[1].y - 10
    SpireWorld.tick(0.5, Mode.getState())
    eq(Mode.getState().floor, 1, "portal waits until player finishes 3-choice draft")

    UiSync.request("draft_pick", "1")
    local relicList = w.load("systems.relic_system").list(0)
    assert(relicList ~= nil and #relicList >= 1, "draft_pick string payload granted selected relic")

    -- 选完流派后再次步入传送门，顺利进入 2F
    SpireWorld.tick(0.5, Mode.getState())
    eq(Mode.getState().floor, 2, "walking into portal after draft transitions to 2F")

    -- UI 快照校验（含阶段二新增的遗物/流派/难度/头像只读字段）
    local snap = SpireUI.getSnapshot(0)
    assert(snap ~= nil and snap.floor == 2 and snap.heroId == "H001", "UI snapshot accurate on 2F")
    assert(#snap.skillRows == 4 and snap.skillRows[1].unlocked == true, "UI snapshot exposes Q/W/E/R progression")
    assert(type(snap.relics) == "table" and #snap.relics >= 1 and snap.relics[1].icon ~= nil,
        "UI snapshot exposes owned relics with icon and rarity")
    assert(type(snap.synergyCounts) == "table" and type(snap.synergyTiers) == "table",
        "UI snapshot exposes synergy counts and tiers")
    assert(type(snap.difficultyName) == "string" and snap.difficultyName ~= "",
        "UI snapshot exposes difficulty display name")
    assert(type(snap.heroChoices) == "table" and snap.heroChoices[0] == "H001",
        "UI snapshot exposes heroChoices for battle card avatars")
end

-- ============================================================================
-- 用例 2：Boss 红圈预警 -> AI 霍克闪避成功 -> 站圈主角吃伤 -> 局终零特效泄漏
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
    local SpireWorld = w.load("modules.spire_world")
    local AIPartner = w.load("modules.spire_ai_partner")

    Mode.beginClimb()
    Mode.enterFloor(5, { kind = "boss", roomId = "boss_act1" })
    local hero = Entity.getHero(0)
    local ai = AIPartner.getUnit()
    local boss = Mode.getState().roomEnemies[1]

    -- AI 初始与主角站在红圈内，触发红圈预警后 AI 执行 step 自动闪出圈外，主角不动吃伤
    ai.x, ai.y = hero.x + 20, hero.y
    local heroHpBefore = hero.hp
    local aiHpBefore = ai.hp
    SpireWorld.triggerBossShock(boss, hero.x, hero.y, 180, { 0 })
    local dodgeRes = AIPartner.step(0.5, { leader = hero, enemies = Mode.getState().roomEnemies })
    eq(dodgeRes.action, "dodge_telegraph", "AI dodged Boss telegraph before detonation")

    -- 触发 1.8s 到期爆炸回调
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
    siHero.x, siHero.y = -4300, 3500
    wSi.fxMoves = {}
    local targetX, targetY = -3800, 4100
    for i = 1, #wSi.spellHandlers do
        wSi.spellHandlers[i](siHero, "A047", targetX, targetY, nil)
    end
    assert(#wSi.fxMoves >= 1 and wSi.fxMoves[1].kind == "create", "SwordImmortal W spawned boomerang effect")
    eq(wSi.fxMoves[1].x, -4300, "W boomerang starts at hero X")
    eq(wSi.fxMoves[1].y, 3500, "W boomerang starts at hero Y (not truncated to targetY)")
    local boomTimer = wSi.everyTimers[#wSi.everyTimers]
    assert(boomTimer ~= nil, "W boomerang 0.04s flight timer registered")
    -- 模拟飞出并到达目标点，英雄此时移动到 (-4100, 3650)，飞剑必须追踪折返回新英雄坐标并停止
    local reachedTarget = false
    for step = 1, 60 do
        if step == 20 then
            siHero.x, siHero.y = -4100, 3650
        end
        if not boomTimer.cancelled then
            local res = boomTimer.fn()
            if res == false then boomTimer.cancelled = true end
        end
        local last = wSi.fxMoves[#wSi.fxMoves]
        if last and math.abs(last.x - targetX) < 30 and math.abs(last.y - targetY) < 30 then
            reachedTarget = true
        end
    end
    assert(reachedTarget, "W boomerang reached target point before returning")
    assert(boomTimer.cancelled, "W boomerang returned to moved hero and cleanly ended")
    local finalPos = wSi.fxMoves[#wSi.fxMoves]
    assert(math.abs(finalPos.x - (-4100)) < 110 and math.abs(finalPos.y - 3650) < 110,
        "W boomerang tracked and returned to hero's live position")

    -- 校验怪物池绝不包含 ugrm（石像形态不可攻击）
    local RoomsCfg = wSi.load("config.spire_rooms_cfg")
    for act = 1, 3 do
        for _, uid in ipairs(RoomsCfg.mobPoolsByAct[act]) do
            assert(uid ~= "ugrm", "mob pool must never contain stone-form ugrm")
        end
    end

    -- 局终清理：所有常驻特效必须成对销毁（含新注册的 Match.onFinish UI 清理无报错）
    Mode.finishMatch("victory")
    eq(w.effectsCreated, w.effectsDestroyed, "all world effects destroyed cleanly on match finish")
    eq(#w.errors, 0, w.errors[1])
end

print("PASS  spire_ui_world_spec: UiSync, native cast, portals, boss shock & cleanup passed!")
