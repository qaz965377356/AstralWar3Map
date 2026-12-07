-- 《碎渊高塔 / Astral Spire》全玩法回归测试（AS1–AS7 正例 + 反例）
package.path = "scripts/?.lua;scripts/?/init.lua;" .. package.path

local function noop() end
local function eq(a, b, label)
    assert(a == b, (label or "value") .. ": expected " .. tostring(b) .. ", got " .. tostring(a))
end

local function makeWorld(activeUsers)
    local w = {
        modules = {},
        deaths = {},
        leaves = {},
        chats = {},
        finishedGames = {},
        reportedStats = {},
        errors = {},
        sync = {},
        timers = {},
        afterTimers = {},
        events = {},
        nextHid = 100,
    }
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

    local users = activeUsers or { 0 }
    local serverStore = {}
    w.modules["bridge.engine_bridge"] = {
        DEBUG_MODE = false,
        Log = { info = noop, warn = noop, error = function(m) w.errors[#w.errors + 1] = m end },
        Util = { safePairs = pairs, s2id = function(s) return s end, colorText = function(_, s) return s end },
        Player = {
            get = function(i) return i end,
            idOf = function(p) return p end,
            owner = function(u) return u.owner end,
            activeUsers = function() return users end,
            localPlayer = function() return users[1] or 0 end,
            setAlliance = noop,
            msg = noop,
            broadcast = noop,
            finishGame = function(p, isVictory)
                w.finishedGames[#w.finishedGames + 1] = { pid = p, isVictory = isVictory == true }
                return true
            end,
        },
        Unit = {
            create = function(p, id, x, y)
                w.nextHid = w.nextHid + 1
                return {
                    hid = w.nextHid, owner = p, id = id,
                    hp = 500, maxHp = 500, dmg = 30, spd = 300,
                    x = x or 0, y = y or 0, str = 18, agi = 18, int = 18,
                    abilities = {},
                }
            end,
            remove = function(u) u.hp = 0; u.removed = true end,
            handleId = function(u) return u and u.hid or 0 end,
            typeId = function(u) return (u and not u.removed and u.id) and 1 or 0 end,
            isPaused = function(u) return u ~= nil and u.paused == true end,
            setPaused = function(u, flag) if u then u.paused = flag == true end end,
            isHero = function(u) return u and type(u.id) == "string" and u.id:match("^%u") ~= nil end,
            isAlive = function(u) return u ~= nil and (u.hp or 0) > 0 end,
            isEnemy = function(u, p) return u ~= nil and u.owner ~= p end,
            getXY = function(u) return u.x or 0, u.y or 0 end,
            setXY = function(u, x, y) u.x = x; u.y = y end,
            getHp = function(u) return u.hp end,
            getMaxHp = function(u) return u.maxHp end,
            setHp = function(u, hp) u.hp = hp end,
            setMaxHp = function(u, mh, fill)
                u.maxHp = mh
                if fill then u.hp = mh end
            end,
            reviveHero = function(u, x, y)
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
            onEsc = noop,
            emit = noop,
        },
        Sync = { on = function(k, fn) w.sync[k] = fn end, send = noop },
        UI = { isAvailable = function() return false end },
        Effect = {
            _created = 0,
            _destroyed = 0,
            _transforms = 0,
            _active = 0,
            _handles = {},
            _timed = {},
            getTerrainZ = function() return 0 end,
            create = function(path, x, y, opts)
                w.B.Effect._created = w.B.Effect._created + 1
                w.B.Effect._active = w.B.Effect._active + 1
                local o = opts or {}
                local fx = {
                    path = path, x = x, y = y, z = o.z or 0,
                    yaw = o.yawDeg or 0, pitch = o.pitchDeg or 0,
                    scale = o.scale or o.scaleX or 1.0,
                    scaleX = o.scaleX or o.scale or 1.0,
                    scaleY = o.scaleY or o.scale or 1.0,
                    scaleZ = o.scaleZ or o.scale or 1.0,
                    opts = opts, alive = true,
                }
                w.B.Effect._handles[#w.B.Effect._handles + 1] = fx
                return fx
            end,
            move = function(fx, x, y, z)
                if fx then fx.x = x; fx.y = y; fx.z = z end
            end,
            setTransform = function(fx, yaw, pitch, sx, sy, sz)
                w.B.Effect._transforms = w.B.Effect._transforms + 1
                if fx then
                    fx.yaw = yaw; fx.pitch = pitch
                    fx.scale = sx; fx.scaleX = sx
                    fx.scaleY = sy or sx; fx.scaleZ = sz or sy or sx
                end
            end,
            timed = function(path, x, y, dur, scaleOrOpts, opts)
                w.B.Effect._timed[#w.B.Effect._timed + 1] = {
                    path = path, x = x, y = y, dur = dur,
                    scaleOrOpts = scaleOrOpts,
                    core = type(opts) == "table" and opts.core or false,
                }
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
                local h = { dt = dt, fn = fn, cancelled = false }
                h.cancel = function() h.cancelled = true end
                w.timers[#w.timers + 1] = h
                return h
            end,
            after = function(dt, fn)
                local h = { dt = dt, fn = fn, cancelled = false }
                h.cancel = function() h.cancelled = true end
                w.afterTimers[#w.afterTimers + 1] = h
                return h
            end,
        },
    }
    w.B = w.modules["bridge.engine_bridge"]
    function w.killUnit(u, killer)
        u.hp = 0
        for i = 1, #w.deaths do
            w.deaths[i](u, killer)
        end
    end
    return w
end

-- ============================================================================
-- 用例 1：单人启程、AI 默认霍克部署、Lv.1 技能解锁拦截与升级突破（AS3/AS4）
-- ============================================================================
do
    local w = makeWorld({ 0 })
    eq(w.load("config.mode_cfg").active, "astral_spire", "mode_cfg active")
    w.load("modules.main").start()

    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local SpireSkills = w.load("modules.spire_skills")
    local AIPartner = w.load("modules.spire_ai_partner")

    Mode.configureLobby({ heroId = "H008", aiEnabled = true, aiHeroId = "H004", difficulty = 1 })
    local ok, phase = Mode.beginClimb()
    assert(ok and phase == "room_combat", "should enter 1F room_combat")

    local hero = Entity.getHero(0)
    local ai = AIPartner.getUnit()
    assert(hero ~= nil, "hero spawned for pid 0")
    assert(ai ~= nil, "AI partner H004 spawned in solo mode")
    eq(SpireSkills.getState(ai).heroId, "H004", "default AI partner is Hawke H004")

    -- 反例：Lv.1 严禁施放未解锁的 W / E / R
    assert(SpireSkills.isUnlocked(hero, "q") == true, "Lv.1 Q unlocked")
    assert(SpireSkills.isUnlocked(hero, "w") == false, "Lv.1 W must be locked")
    assert(SpireSkills.isUnlocked(hero, "e") == false, "Lv.1 E must be locked")
    assert(SpireSkills.isUnlocked(hero, "r") == false, "Lv.1 R must be locked")

    local castW, errW = SpireSkills.cast(hero, "w", { enemies = Mode.getState().roomEnemies })
    assert(not castW and errW == "locked", "Lv.1 casting W must fail with locked")
    local castR, errR = SpireSkills.cast(hero, "r", { enemies = Mode.getState().roomEnemies })
    assert(not castR and errR == "locked", "Lv.1 casting R must fail with locked")

    -- 正例：施放 Q 成功，升级至 Lv.6 依次解锁 W/E/R，可手动升级技能等级
    local castQ, resQ = SpireSkills.cast(hero, "q", { enemies = Mode.getState().roomEnemies })
    assert(castQ and resQ.slot == "q", "Lv.1 Q cast should succeed")

    SpireSkills.syncLevelTo(hero, 6)
    assert(SpireSkills.isUnlocked(hero, "w") and SpireSkills.isUnlocked(hero, "e") and SpireSkills.isUnlocked(hero, "r"), "Lv.6 unlocks W/E/R")
    local upOk, newLv = SpireSkills.upgradeSkill(hero, "q")
    assert(upOk and newLv == 2, "upgrade Q to Lv.2")
    assert(SpireSkills.getSkillMultiplier(hero, "q") > 1.2, "Lv.2 Q multiplier increased")

    -- 清房后冷却刷新验证
    SpireSkills.onRoomCleared(hero)
    eq(SpireSkills.getState(hero).cooldowns.q, 0, "room clear resets Q cooldown")
end

-- ============================================================================
-- 用例 2：霍克 AI 伙伴守护治疗/护盾、红圈闪避与主角倒地救援（AS3）
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local SpireSkills = w.load("modules.spire_skills")
    local AIPartner = w.load("modules.spire_ai_partner")

    Mode.configureLobby({ heroId = "H007", aiEnabled = true, aiHeroId = "H004" })
    Mode.beginClimb()
    local hero = Entity.getHero(0)
    local ai = AIPartner.getUnit()
    SpireSkills.syncLevelTo(ai, 6) -- 让 AI 霍克解锁 W/E/R

    -- 主角掉血至 40%，AI 霍克自动施放 R 或 W 保护主角
    hero.hp = math.floor(hero.maxHp * 0.40)
    local step1 = AIPartner.step(0.5, { leader = hero, enemies = Mode.getState().roomEnemies })
    assert(step1.action == "cast_r_support" or step1.action == "cast_w_support", "Hawke AI heals/shields low-HP leader")
    assert(hero.hp > math.floor(hero.maxHp * 0.40), "leader healed by Hawke AI")

    -- Boss 红圈躲避测试
    local ax, ay = ai.x, ai.y
    AIPartner.registerDangerZone(ax, ay, 240, 2.0)
    local stepDodge = AIPartner.step(0.5, { leader = hero, enemies = Mode.getState().roomEnemies })
    eq(stepDodge.action, "dodge_telegraph", "AI dodges boss telegraph ring")
    assert(math.abs(ai.x - ax) > 100 or math.abs(ai.y - ay) > 100, "AI moved outside danger zone")

    -- 主角倒地，AI 3 秒救援拉起（每房限 1 次）
    hero.hp = 0
    local rescued = false
    for _ = 1, 7 do
        local st = AIPartner.step(0.5, { leader = hero, enemies = Mode.getState().roomEnemies })
        if st.action == "rescued_leader" then
            rescued = true
            break
        end
    end
    assert(rescued and hero.hp > 0, "AI partner rescues fallen leader once per room")
end

-- ============================================================================
-- 用例 3：轻量 4 格装备智能替换/熔炼、5 大羁绊 2/4/6 激活、黑市与奇遇（AS5/AS6）
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local SpireEquip = w.load("modules.spire_equip")
    local SpireSynergy = w.load("modules.spire_synergy")

    Mode.beginClimb()
    local sword1 = SpireEquip.generateItem("weapon", 1, "agi")
    local sword3 = SpireEquip.generateItem("weapon", 3, "agi")
    local sword2 = SpireEquip.generateItem("weapon", 2, "agi")

    eq(SpireEquip.smartAcquire(0, sword1).action, "equipped", "empty slot equips T1")
    local upg = SpireEquip.smartAcquire(0, sword3)
    eq(upg.action, "upgraded", "higher tier replaces and salvages old")
    eq(upg.salvagedGold, 40, "T1 salvage returns 40 stardust")
    local sal = SpireEquip.smartAcquire(0, sword2)
    eq(sal.action, "salvaged", "lower tier auto-salvaged")
    eq(sal.salvagedGold, 80, "T2 salvage returns 80 stardust")

    -- 授予 6 件炽焰遗物，验证 2->4->6 级羁绊激活
    SpireSynergy.grantRelic(0, "r_flame_1")
    SpireSynergy.grantRelic(0, "r_flame_2")
    eq(SpireSynergy.getActiveTiers(0).flame, 2, "2 flame relics activate tier 2")
    SpireSynergy.grantRelic(0, "r_flame_3")
    SpireSynergy.grantRelic(0, "r_flame_4")
    eq(SpireSynergy.getActiveTiers(0).flame, 4, "4 flame relics activate tier 4")
    SpireSynergy.grantRelic(0, "r_flame_5")
    SpireSynergy.grantRelic(0, "r_flame_6")
    eq(SpireSynergy.getActiveTiers(0).flame, 6, "6 flame relics activate tier 6")

    -- 黑市商店购买与虚空奇遇验证
    Mode.enterFloor(4, { kind = "shop", roomId = "shop_camp" })
    Mode.getState().stardust[0] = 999
    local shopOk = Mode.shopPurchase(0, "skill_point")
    assert(shopOk, "shop skill point tome purchase works")
    Mode.enterFloor(3, { kind = "event", roomId = "event_sanctum" })
    local evOk = Mode.resolveEvent(0, 1)
    assert(evOk, "void sanctum event choice works")
end

-- ============================================================================
-- 用例 4：15F 深渊魔王 50% 锁血护盾防秒杀、凯旋结算/无尽 16F+ 与全队团灭判负（AS7）
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Match = w.load("core.match_state")
    local Archive = w.load("core.archive")

    Mode.beginClimb()
    Mode.enterFloor(15, { kind = "boss", roomId = "boss_act3" })
    local enemies = Mode.getState().roomEnemies
    local boss = enemies[1]
    local halfHp = math.floor(boss.maxHp * 0.50)

    -- 反例：超额 999999 秒杀伤害必须被锁血拦截在 50% 并开启护盾
    local guarded = Mode.applyBossDamageGuard(boss, 999999)
    boss.hp = boss.hp - guarded
    eq(boss.hp, halfHp, "15F boss locks HP at 50% on lethal burst")
    assert(Mode.getState().bossPhaseTriggered and Mode.getState().bossShieldRemain > 0, "boss phase shield active")

    -- 击破护盾并清空 15F -> 进入 post_victory 双分支
    local sh = Mode.getState().bossShieldRemain
    Mode.applyBossDamageGuard(boss, sh)
    eq(Mode.getState().bossShieldRemain, 0, "boss shield broken")
    for i = 1, #enemies do
        w.killUnit(enemies[i], nil)
    end
    eq(Mode.procedure:current(), "post_victory", "15F clear enters post_victory branch")

    local Draft = w.load("systems.draft_system")
    -- 反例：尚未选完 15F 三选一时，不可强行跳入无尽 16F
    local blockOk, blockErr = Mode.resolvePostVictory("endless")
    assert(not blockOk and blockErr == "draft_pending", "endless portal waits until 15F draft picked")
    assert(Draft.pick(0, 1), "pick 15F draft")

    -- 选择踏入无尽 16F，然后再结算胜利验证存档写入
    local endlessOk = Mode.resolvePostVictory("endless")
    assert(endlessOk and Mode.getState().floor == 16, "can enter 16F endless")
    Mode.finishMatch("victory")
    assert(Match.isOver() and Match.getResult() == "victory", "match finished with victory")
    eq(Archive.get(0, "maxFloor"), 16, "archive recorded endless maxFloor 16")
    eq(Archive.get(0, "clears"), 1, "archive must grant exactly 1 clear on victory (no double grant)")
    assert((Archive.get(0, "soulShards") or 0) > 0, "archive granted soulShards")
end

-- ============================================================================
-- 用例 6：消缺回归（祝福叠加、H007/H008 E 生效、战斗中禁跳门、羁绊伤害、圣泉持久血量）
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local SpireSkills = w.load("modules.spire_skills")
    local SpireSynergy = w.load("modules.spire_synergy")
    local AttrManager = w.load("core.attr_manager")

    Mode.configureLobby({ heroId = "H008", aiEnabled = true, aiHeroId = "H004" })
    Mode.beginClimb()
    local hero = Entity.getHero(0)

    -- 反例：战斗阶段严禁 choosePortal 跳层
    local skipOk, skipErr = Mode.choosePortal(1)
    assert(not skipOk and skipErr == "not_cleared", "cannot skip active combat room via choosePortal")

    -- 正例：H008 Lv.4 解锁 E（青莲剑心）并施加护盾与增益 Buff
    SpireSkills.syncLevelTo(hero, 4)
    local okE, resE = SpireSkills.cast(hero, "e", { enemies = Mode.getState().roomEnemies })
    assert(okE and (resE.shield or 0) > 0, "H008 E grants real shield and lotus heart buff")
    assert((AttrManager.getSource(0, "spire_skill_buff") or {}).spellAmp > 0, "H008 E mounts spire_skill_buff")

    -- 正例：炽焰 4 件羁绊施法触发实际二次范围伤害
    SpireSynergy.grantRelic(0, "r_flame_1")
    SpireSynergy.grantRelic(0, "r_flame_2")
    SpireSynergy.grantRelic(0, "r_flame_3")
    SpireSynergy.grantRelic(0, "r_flame_4")
    local mob = Mode.getState().roomEnemies[1]
    mob.hp = 5000
    mob.maxHp = 5000
    local procs = 0
    local procDealt = 0
    w.load("core.event_bus").on("ON_SYNERGY_PROC", function(e)
        if e.synergy == "flame" then procs = procs + 1; procDealt = procDealt + (e.dealt or 0) end
    end, 1)
    for _ = 1, 4 do
        SpireSkills.getState(hero).cooldowns.q = 0
        SpireSkills.getState(hero).mana = 300
        SpireSkills.cast(hero, "q", { tx = mob.x, ty = mob.y, enemies = Mode.getState().roomEnemies })
    end
    assert(procs >= 1 and procDealt > 0, "flame 4pc synergy deals real secondary damage")

    -- 正例：圣泉事件 +120 最大生命写入 AttrManager，经 syncHeroBaseStats 重算后仍保留
    Mode.enterFloor(3, { kind = "event", roomId = "event_sanctum" })
    local hpBefore = hero.maxHp
    -- 寻找 spring_sanctuary 所在项或直接构造
    local evs = Mode.getState().currentEvent.choices
    evs[1] = { id = "spring_sanctuary", reward = { kind = "full_heal_and_hp", maxHpBonus = 120 } }
    assert(Mode.resolveEvent(0, 1), "resolve spring_sanctuary event")
    SpireSkills.syncHeroBaseStats(hero)
    assert(hero.maxHp >= hpBefore + 120, "spring_sanctuary +120 maxHp must survive syncHeroBaseStats")
end

-- 用例 5：全队（主角 + AI 伙伴）同时阵亡立即判负且无错误
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local AIPartner = w.load("modules.spire_ai_partner")
    local Match = w.load("core.match_state")

    Mode.beginClimb()
    local hero = Entity.getHero(0)
    local ai = AIPartner.getUnit()
    w.killUnit(hero, nil)
    assert(not Match.isOver(), "not defeat while AI partner is still alive")
    w.killUnit(ai, nil)
    assert(Match.isOver() and Match.getResult() == "defeat", "full party wipe triggers defeat")
    eq(#w.errors, 0, w.errors[1])
end

-- ============================================================================
-- 用例 7：二次元新英雄 H009《星穹圣女·露米娜》全技能 + 升空头部单句柄 3D 光波持续 4s 扫射与安全落地
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local SpireSkills = w.load("modules.spire_skills")
    local AttrManager = w.load("core.attr_manager")

    Mode.configureLobby({ heroId = "H009", aiEnabled = true, aiHeroId = "H004" })
    Mode.beginClimb()
    local hero = Entity.getHero(0)
    eq(hero.id, "H009", "lobby selects H009 AstralMaiden")
    assert(SpireSkills.isUnlocked(hero, "q") and not SpireSkills.isUnlocked(hero, "r"), "H009 Lv.1 only unlocks Q")

    -- 升至 Lv.6 解锁 Q/W/E/R，构造环绕四周的 3 名高血目标验证持续 4 秒扫射
    SpireSkills.syncLevelTo(hero, 6)
    local st = SpireSkills.getState(hero)
    assert(SpireSkills.isUnlocked(hero, "w") and SpireSkills.isUnlocked(hero, "e") and SpireSkills.isUnlocked(hero, "r"), "H009 Lv.6 unlocks W/E/R")

    local hx, hy = hero.x, hero.y
    local eEast = w.B.Unit.create(12, "m1", hx + 280, hy)
    local eNorth = w.B.Unit.create(12, "m2", hx, hy + 280)
    local eWest = w.B.Unit.create(12, "m3", hx - 280, hy)
    for _, e in ipairs({ eEast, eNorth, eWest }) do
        e.hp = 12000; e.maxHp = 12000
    end
    local ringPool = { eEast, eNorth, eWest }

    -- Q 星芒折射（即使满 860 码施法，折射锚点也钳制在主矛内，且两道折射矛均标 core=true 不被同格去重吞掉）
    w.B.Effect._timed = {}
    local okQ, resQ = SpireSkills.cast(hero, "q", { tx = hx + 860, ty = hy, enemies = ringPool })
    assert(okQ and resQ.dealt > 0 and resQ.targetsHit >= 2, "H009 Q pierces and refracts to multiple targets")
    eq(st.astralStacks, 1, "H009 passive stacks to 1 after Q")
    local qLances = {}
    for _, t in ipairs(w.B.Effect._timed) do
        if t.path == [[astral\models\AstralPrismLance.mdx]] then qLances[#qLances + 1] = t end
    end
    eq(#qLances, 3, "H009 Q spawns 1 main lance + 2 refraction lances")
    assert(qLances[2].core == true and qLances[3].core == true, "both Q refraction lances marked core=true to bypass cell dedup")
    assert(math.abs(qLances[2].x - hx) <= 550, "Q refraction anchor clamped inside main lance reach")

    local distBeforeW = math.abs(eNorth.x - eEast.x) + math.abs(eNorth.y - eEast.y)
    local okW, resW = SpireSkills.cast(hero, "w", { tx = eEast.x, ty = eEast.y, enemies = ringPool })
    assert(okW and resW.dealt > 0, "H009 W deals AoE pull damage")
    assert(math.abs(eNorth.x - eEast.x) + math.abs(eNorth.y - eEast.y) <= distBeforeW, "H009 W pulls enemies inward")

    w.B.Effect._timed = {}
    local okE, resE = SpireSkills.cast(hero, "e", { tx = hx + 9000, ty = hy, enemies = ringPool })
    assert(okE and (resE.shield or 0) > 0, "H009 E grants star shield and blinks")
    assert(math.abs(hero.x - hx) <= 650, "H009 E blink distance clamped safely")
    local eHasStreak = false
    for _, t in ipairs(w.B.Effect._timed) do
        if t.path == [[astral\models\AstralPrismLance.mdx]] then eHasStreak = true end
    end
    assert(eHasStreak, "H009 E spawns directional blink starlight streak from departure point")

    -- 问题 1 & 2 回归：验证 E 技能冷却严格生效（连发被拦）且再次释放时护盾为刷新而非无限叠加，到期归零！
    local okE2, errE2 = SpireSkills.cast(hero, "e", { tx = hx + 200, ty = hy, fromNative = true, enemies = ringPool })
    eq(okE2, false, "E strictly enforces cooldown even on fromNative=true")
    eq(errE2, "cooldown", "E returns cooldown reason")
    local shield1 = st.shield
    st.cooldowns.e = 0
    assert(SpireSkills.cast(hero, "e", { tx = hx + 120, ty = hy, enemies = ringPool }))
    eq(st.shield, shield1, "E shield refreshes to max instead of stacking infinitely!")
    SpireSkills.tick(5.0)
    eq(st.shield, 0, "E shield expires cleanly after duration")
    hero.x, hero.y = hx, hy

    -- R《天穹极光·星冠扫射》：验证首帧即锁敌 + 额心高度 126→346 + 三维光束尖端精准落点 + 0.20s 动画保活 + 安全落地
    st.mana = st.maxMana
    w.B.Effect._created = 0
    w.B.Effect._destroyed = 0
    w.B.Effect._transforms = 0
    w.B.Effect._active = 0
    w.B.Effect._handles = {}
    hero.animLog = {}
    local timersBefore = #w.timers

    local okR, resR = SpireSkills.cast(hero, "r", { tx = eEast.x, ty = eEast.y, enemies = ringPool })
    assert(okR and resR.dealt > 0, "H009 R launches and deals immediate first-tick beam damage")
    assert(hero.flyEnabled == true and hero.flyHeight == 220, "H009 R lifts hero into the sky (height 220)")
    assert(SpireSkills.isBeaming(hero), "H009 R enters active beaming state")
    eq(w.B.Effect._created, 3, "H009 R allocates exactly 3 persistent handles (beam + impact + aura)")
    assert((AttrManager.getSource(0, "spire_astral_ult") or {}).dmgReduce == 40, "H009 R grants 40% airborne DR")

    local beamFx, impactFx = w.B.Effect._handles[1], w.B.Effect._handles[2]
    assert(math.abs(beamFx.z - 126) < 0.5, "frame-0 beam starts cleanly at V2 forehead tiara height (126)")
    assert(beamFx.pitch > 15 and beamFx.pitch < 60, "frame-0 beam pitches downward toward first enemy")
    assert(math.abs(beamFx.scaleY - 1.0) < 0.01 and math.abs(beamFx.scaleZ - 1.0) < 0.01, "beam keeps constant cross-section thickness")

    -- 找到新注册的 0.05s 扫射定时器并模拟推进 82 帧（4.10s > 4.0s），每帧验算三维光束尖端与地面爆点重合度
    local beamTimer = w.timers[#w.timers]
    assert(#w.timers > timersBefore and beamTimer.dt == 0.05, "H009 R registers single 0.05s beam sweep timer")
    local hpBeforeSweep = { eEast.hp, eNorth.hp, eWest.hp }
    local maxBeamZ, maxTipErr = 0, 0
    for _ = 1, 82 do
        if not beamTimer.cancelled then
            beamTimer.fn()
            if beamFx.alive then
                if beamFx.z > maxBeamZ then maxBeamZ = beamFx.z end
                assert(beamFx.pitch > 10 and beamFx.pitch < 78, "beam pitch stays strictly downward")
                local yr, pr = math.rad(beamFx.yaw), math.rad(beamFx.pitch)
                local L = beamFx.scaleX * 760.0
                local tipX = beamFx.x + L * math.cos(pr) * math.cos(yr)
                local tipY = beamFx.y + L * math.cos(pr) * math.sin(yr)
                local tipZ = beamFx.z - L * math.sin(pr)
                local err = math.sqrt((tipX - impactFx.x)^2 + (tipY - impactFx.y)^2 + (tipZ - impactFx.z)^2)
                if err > maxTipErr then maxTipErr = err end
            end
        end
    end
    assert(math.abs(maxBeamZ - 346) < 1.0, "beam origin ascends smoothly to 220 + 126 = 346")
    assert(maxTipErr < 2.0, "3D beam tip lands accurately inside ground impactFx across all 80 frames, err=" .. tostring(maxTipErr))
    local channelAnims = 0
    for _, a in ipairs(hero.animLog) do
        if a == "spell channel" then channelAnims = channelAnims + 1 end
    end
    assert(channelAnims >= 3, "spell channel animation re-asserted after ANcl follow-through to keep wings unfurled")
    eq(w.B.Effect._created, 3, "zero extra effect handles spawned across entire 4.0s sweep")
    assert(w.B.Effect._transforms >= 70, "beam updated 3D yaw/pitch smoothly every 0.05s")
    assert(eEast.hp < hpBeforeSweep[1] and eNorth.hp < hpBeforeSweep[2] and eWest.hp < hpBeforeSweep[3],
        "head beam swept around and damaged all 3 surrounding enemies (E/N/W)")
    local wakeCount = 0
    for _, t in ipairs(w.B.Effect._timed) do
        if t.path == [[astral\models\AstralBeamWake.mdx]] then wakeCount = wakeCount + 1 end
    end
    assert(wakeCount >= 20, "H009 R spawns sweeping ground plasma wave wakes every 0.15s, got=" .. tostring(wakeCount))
    assert(not SpireSkills.isBeaming(hero), "H009 R completes cleanly after 4.0s")
    eq(hero.flyHeight, 0, "H009 lands back to height 0 after sweep")
    eq(w.B.Effect._active, 0, "all 3 beam handles destroyed with zero leaks")
    eq(AttrManager.getSource(0, "spire_astral_ult"), nil, "airborne DR removed after landing")

    -- 反例：大招进行中切房/强制清理，必须立刻落地并销毁全部句柄
    st.cooldowns.r = 0
    st.mana = st.maxMana
    assert(SpireSkills.cast(hero, "r", { tx = eEast.x, ty = eEast.y, enemies = ringPool }))
    assert(SpireSkills.isBeaming(hero) and hero.flyHeight == 220 and w.B.Effect._active == 3)
    SpireSkills.clearActiveChannels()
    assert(not SpireSkills.isBeaming(hero) and hero.flyHeight == 0 and w.B.Effect._active == 0,
        "clearActiveChannels safely lands hero and cleans all handles mid-beam")
    eq(#w.errors, 0, w.errors[1])
end

-- ============================================================================
-- 用例 8：召唤物技能命中 + 无魔免池 + 战术机制三选一 + 房间交互机制 + 首领共振核心
-- ============================================================================
do
    local w = makeWorld({ 0 })
    local nativeSummon = nil
    w.B.Unit.enumInRange = function(x, y, rad, filter)
        local out = {}
        if nativeSummon and (filter == nil or filter(nativeSummon)) then
            local dx, dy = (nativeSummon.x or 0) - x, (nativeSummon.y or 0) - y
            if dx * dx + dy * dy <= rad * rad then
                out[#out + 1] = nativeSummon
            end
        end
        return out
    end
    w.B.Unit.isStructure = function() return false end
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local SpireSkills = w.load("modules.spire_skills")
    local Draft = w.load("systems.draft_system")
    local RoomsCfg = w.load("config.spire_rooms_cfg")

    -- 问题 5：第三幕怪池不含魔免地狱火 ninf；未登记进 Entity 的原生召唤物同样受技能命中！
    for act = 1, 3 do
        for _, uid in ipairs(RoomsCfg.mobPoolsByAct[act]) do
            assert(uid ~= "ninf", "mob pool must not spawn spell-immune Infernal ninf")
        end
    end
    Mode.configureLobby({ heroId = "H009", aiEnabled = true, aiHeroId = "H004" })
    Mode.beginClimb()
    local hero = Entity.getHero(0)
    -- 构造未注册进 Entity 的敌方召唤物（模拟亡灵巫师骷髅等引擎原生召唤物）
    nativeSummon = w.B.Unit.create(12, "uske", hero.x + 180, hero.y)
    nativeSummon.hp = 800; nativeSummon.maxHp = 800
    local okS, resS = SpireSkills.cast(hero, "q", { tx = nativeSummon.x, ty = nativeSummon.y })
    assert(okS and resS.dealt > 0 and nativeSummon.hp < 800, "skills damage unregistered native enemy summons via enumInRange")

    -- 问题 6：验证新增第 3 类三选一奖池 spire_tactical + 机制祝福生效 + 房间机制激活 + 首领 60% 双核心
    local rolledTac = Draft.roll(0, { poolId = "spire_tactical", count = 3, showUI = false })
    eq(#rolledTac, 3, "spire_tactical pool rolls 3 rich mechanism/cursed/awakening choices")
    assert(Mode.getState().roomMechanic ~= nil, "combat floor activates interactive room mechanic")

    -- 模拟开启【星穹斩杀】后对低血怪造成更高伤害
    SpireSkills.setFlag(hero, "mech_execute")
    SpireSkills.setFlag(hero, "mech_chain_bolt")
    SpireSkills.tick(10.0)
    nativeSummon.hp = 200 -- 25% HP < 32% 斩杀线
    assert(SpireSkills.cast(hero, "q", { tx = nativeSummon.x, ty = nativeSummon.y }))
    assert(nativeSummon.hp < 200, "mech_execute and mech_chain_bolt execute cleanly without error")

    -- 进入 5F Boss 房，将 Boss 压至 50% 血量并推进 0.5s 帧验证召唤 2 枚共振核心及击破眩晕
    Mode.enterFloor(5, { kind = "boss", roomId = "boss_act1" })
    local st5 = Mode.getState()
    local boss = st5.roomEnemies[1]
    boss.hp = math.floor(boss.maxHp * 0.50)
    -- 驱动全局 0.5s 定时器触发 Boss 二阶段核心召唤
    for _, tm in ipairs(w.timers) do
        if tm.dt == 0.5 and not tm.cancelled then tm.fn() end
    end
    eq(st5.bossCorePhase, true, "boss at <=60% HP enters Resonance Core phase")
    eq(#st5.bossCores, 2, "boss spawns 2 destructible Resonance Cores")
    -- 击破 2 枚核心 -> Boss 陷入 5s 易伤虚弱与 3.5s 眩晕
    for _, c in ipairs(st5.bossCores) do
        w.B.Unit.damage(hero, c.unit, c.unit.hp + 999)
    end
    assert(st5.bossStaggerRemain >= 4.5, "destroying both Boss cores triggers 5s +35% vulnerability stagger")
    eq(boss.paused, true, "destroying both Boss cores pauses/stuns boss via BuffManager")
    eq(#w.errors, 0, w.errors[1])
end

-- ============================================================================
-- 用例 9：KK 平台线上就绪（禁 DEBUG_MODE 刷档、2.5s 延迟原生结算、断线移交、防脱战、Draft 重随）
-- ============================================================================
do
    -- 9A) 接入 KK 服务器存档的单人局绝不可开启 DEBUG_MODE，-meta_win 必须被拒绝
    local w = makeWorld({ 0 })
    w.B.DEBUG_MODE = true -- 即使外部误设 true，Mode.start 在服务端存档可用时也必须强制关闭
    w.load("modules.main").start()
    eq(w.B.DEBUG_MODE, false, "KK server-available solo match forces DEBUG_MODE=false")
    local Mode = w.load("modes.astral_spire")
    local Archive = w.load("core.archive")
    local Draft = w.load("systems.draft_system")
    local EventBus = w.load("core.event_bus")

    for i = 1, #w.chats do
        if w.chats[i].prefix == "-meta_win" then
            w.chats[i].fn(0, "-meta_win")
        end
    end
    eq(Archive.get(0, "clears"), 0, "online solo -meta_win must not grant clear")

    -- 9B) 刷怪自动清除警戒点并主动向出生点攻击移动，防 Player(12) 脱战回位
    Mode.beginClimb()
    local enemies = Mode.getState().roomEnemies
    assert(#enemies > 0 and enemies[1].guardRemoved == true, "enemy guard position removed")
    assert(enemies[1].attackMoved ~= nil, "enemy issued attack-move toward hero spawn")

    -- 9C) Draft.reroll 严格遵守 maxRerolls 次数上限并派发 ON_DRAFT_REROLLED 刷新事件
    local rerollEvents = 0
    EventBus.on("ON_DRAFT_REROLLED", function() rerollEvents = rerollEvents + 1 end, 1)
    Draft.roll(0, { poolId = "spire_relics", title = "三选一", count = 3, showUI = false, canReroll = true, maxRerolls = 1 })
    local r1 = Draft.reroll(0)
    assert(r1 ~= nil and #r1 == 3, "first reroll succeeds")
    eq(rerollEvents, 1, "ON_DRAFT_REROLLED emitted")
    local r2 = Draft.reroll(0)
    assert(r2 == nil, "second reroll blocked by maxRerolls=1")

    -- 9D) 胜利结算先落盘、上报统计，并在 2.5s 延迟定时器后调用原生 finishGame
    Mode.finishMatch("victory")
    eq(#w.finishedGames, 0, "finishGame must wait for 2.5s archive buffer timer")
    assert(#w.reportedStats >= 2, "reported platform stats on finish")
    local settleTimer = nil
    for i = 1, #w.afterTimers do
        if w.afterTimers[i].dt >= 2.0 then settleTimer = w.afterTimers[i] end
    end
    assert(settleTimer ~= nil, "2.5s delayed finishGame timer scheduled")
    settleTimer.fn()
    eq(#w.finishedGames, 1, "finishGame called once for solo player")
    eq(w.finishedGames[1].pid, 0, "finishGame target pid=0")
    eq(w.finishedGames[1].isVictory, true, "finishGame marked victory")

    -- 9E) 多人局房主断线：移出离场玩家、清空其 Draft 防卡传送门、移交队长给 pid=1
    local wm = makeWorld({ 0, 1 })
    wm.load("modules.main").start()
    local ModeM = wm.load("modes.astral_spire")
    local DraftM = wm.load("systems.draft_system")
    ModeM.beginClimb()
    DraftM.roll(0, { poolId = "spire_relics", count = 3, showUI = false })
    assert(DraftM.getPending(0) ~= nil, "pid=0 has pending draft before leave")
    for i = 1, #wm.leaves do wm.leaves[i](0) end
    eq(ModeM.getState().leaderPid, 1, "leaderPid transferred to pid=1 when pid=0 leaves")
    eq(#ModeM.getState().humanPids, 1, "humanPids removes departed pid=0")
    assert(DraftM.getPending(0) == nil, "departed player's pending draft cleared")
    eq(#wm.errors, 0, wm.errors[1])
    eq(#w.errors, 0, w.errors[1])
end

print("PASS  astral_spire full gameplay & edge-case spec (9 suites)")
