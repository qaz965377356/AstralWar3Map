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
            endGame = function() w.exited = true; return true end,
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
            setXYKeepOrder = function(u, x, y)
                u.x = x; u.y = y
                u.keptOrderMoves = (u.keptOrderMoves or 0) + 1
            end,
            getHp = function(u) return u.hp end,
            getMaxHp = function(u) return u.maxHp end,
            setHp = function(u, hp) u.hp = hp end,
            heal = function(unit, amount)
                if unit.hp > 0 and amount > 0 then unit.hp = math.min(unit.maxHp, unit.hp + amount) end
            end,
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
            getAttackInterval = function(u) return u.atkInterval or 1.50 end,
            setAttackInterval = function(u, iv) u.atkInterval = iv end,
            getAttackSpeed = function(u) return u.atkSpeed or 0 end,
            setAttackSpeed = function(u, sp) u.atkSpeed = sp end,
            unlockAttackSpeedLimit = noop,
            damageTrue = function(src, tgt, amt)
                if tgt and tgt.hp > 0 then
                    tgt.hp = math.max(0, tgt.hp - amt)
                    if tgt.hp == 0 then
                        for i = 1, #w.deaths do w.deaths[i](tgt, src) end
                    end
                end
            end,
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
    SpireSkills.getState(ai).mana = 300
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
    Mode.getState().reviveTokens[0] = 0
    w.killUnit(hero, Mode.getState().roomEnemies[1])
    assert(w.load("core.match_state").isOver(), "spent rescue cannot leave a dead player spectating the AI")
end

-- ============================================================================
-- 用例 3：极简 6 格装备购买与点击金币升级至 Lv.10 MAX + 反例拦截
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local SpireEquip = w.load("modules.spire_equip")
    local AttrManager = w.load("core.attr_manager")

    Mode.configureLobby({ heroId = "H008", aiEnabled = false })
    Mode.beginClimb()
    local hero = Entity.getHero(0)
    local st = Mode.getState()

    -- 反例：金币不足拦截且不升阶不扣钱
    st.stardust[0] = 20
    local okLow, errLow, needLow = Mode.buyOrUpgradeEquip(0, "weapon")
    assert(not okLow and errLow == "insufficient_gold" and needLow == 80, "insufficient gold rejected")
    eq(st.stardust[0], 20, "gold untouched on failed buy")
    eq(SpireEquip.getLevel(0, "weapon"), 0, "weapon stays Lv.0")

    -- 正例：购买 Lv.1 并连升至 Lv.10 MAX，验证属性写入与 MAX 突破
    st.stardust[0] = 50000
    local dmgBefore = hero.dmg
    local okBuy, resBuy = Mode.buyOrUpgradeEquip(0, "weapon")
    assert(okBuy and resBuy.action == "bought" and resBuy.level == 1, "buy weapon Lv.1")
    assert(hero.dmg > dmgBefore, "weapon Lv.1 boosts hero attack")

    for lv = 2, 10 do
        local okU, resU = Mode.buyOrUpgradeEquip(0, "weapon")
        assert(okU and resU.action == "upgraded" and resU.level == lv, "upgrade weapon to Lv." .. lv)
    end
    assert((AttrManager.getTotal(0).dmgPct or 0) >= 18, "Lv.10 MAX weapon unlocks +18% dmgPct")

    -- 反例：满级后再次点击返回 max_level
    local goldAfterMax = st.stardust[0]
    local okMax, errMax = Mode.buyOrUpgradeEquip(0, "weapon")
    assert(not okMax and errMax == "max_level", "Lv.10 MAX equip rejects further upgrade")
    eq(st.stardust[0], goldAfterMax, "gold untouched at max level")
    eq(#w.errors, 0, w.errors[1])
end

-- ============================================================================
-- 用例 4：杀敌 3 选 1 进化转职（含近战/远程保底 + 原被动继承 + 保留形态跳过）与 20m 终焉魔王决胜
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local Draft = w.load("systems.draft_system")
    local SpireEquip = w.load("modules.spire_equip")
    local SpireSkills = w.load("modules.spire_skills")
    local AttrManager = w.load("core.attr_manager")
    local Match = w.load("core.match_state")
    local Archive = w.load("core.archive")

    Mode.configureLobby({ heroId = "H008", aiEnabled = false })
    Mode.beginClimb()
    local st = Mode.getState()
    st.stardust[0] = 2000
    assert(Mode.buyOrUpgradeEquip(0, "armor")) -- 购入泰坦重甲 Lv.1，验证进化换英雄不丢装备！
    local eqHpBonus = (AttrManager.getSource(0, "spire_equip") or {}).hp or 0
    assert(eqHpBonus >= 160, "armor Lv.1 equip bonus active before evolution")

    local hero0 = Entity.getHero(0)
    SpireSkills.syncLevelTo(hero0, 6)

    -- 击杀 30 只怪自动触发 1 阶进化 3 选 1（候选必排除当前 H008 且至少 1 近战 + 1 远程）
    st.evoKills[0] = 30
    Mode.stepSimulation(0.5)
    local choices = Draft.getPending(0)
    assert(choices ~= nil and #choices == 3, "30 kills triggers 3-choice evolution draft")
    local hasMelee, hasRanged = false, false
    for i = 1, #choices do
        assert(choices[i].heroId ~= "H008", "evolution choices exclude current hero")
        if choices[i].combatStyle == "melee" then hasMelee = true end
        if choices[i].combatStyle == "ranged" then hasRanged = true end
    end
    assert(hasMelee and hasRanged, "evolution 3-choice guarantees at least 1 melee and 1 ranged option")

    local transfer = choices[1].fusion and 2 or 1
    local pickedHeroId = choices[transfer].heroId
    assert(Draft.pick(0, transfer), "pick a change of class")
    local hero1 = Entity.getHero(0)
    assert(hero1 ~= nil and hero1 ~= hero0 and hero1.id == pickedHeroId, "hero seamlessly replaced by evolved hero")
    eq(SpireSkills.getState(hero1).level, 6, "evolved hero preserves level 6")
    eq((AttrManager.getSource(0, "spire_equip") or {}).hp, eqHpBonus, "evolved hero keeps spire_equip attributes")
    assert(#(st.inheritedPassives[0] or {}) >= 2, "evolved hero inherits previous passive + activates new passive")

    st.evoKills[0] = 120
    Mode.stepSimulation(0.5)
    assert(Draft.getPending(0) ~= nil, "120 kills triggers 2nd evolution draft")
    assert(Draft.skip(0), "skip 2nd evolution preserves current form")
    eq(Entity.getHero(0).id, pickedHeroId, "skip keeps current hero morphology")
    eq(AttrManager.getSource(0, "evo_skip_bonus").str, 10, "awakening grants ten all stats")
    eq(hero1.maxHp, AttrManager.getTotal(0).hp, "HP percent applied once")
    eq(hero1.dmg, AttrManager.getTotal(0).dmg, "attack percent applied once")

    -- 推进并生成第 4 位最终首领（20m 终焉魔王）：验证 50% 锁血护盾防秒杀 -> 60% 双核心 -> 击杀即胜
    st.elapsedSec = 1199.6
    st.bossesSpawned, st.bossesKilled = 3, 3
    Mode.stepSimulation(0.5)
    local boss = st.activeBoss
    assert(boss ~= nil and st.activeBossCfg and st.activeBossCfg.isFinal, "20m final boss spawns on schedule")
    local halfHp = math.floor(boss.maxHp * 0.50)
    local guarded = Mode.applyBossDamageGuard(boss, 9999999)
    boss.hp = boss.hp - guarded
    eq(boss.hp, halfHp, "20m final boss locks HP at 50% on lethal burst")
    assert(st.bossPhaseTriggered and st.bossShieldRemain > 0, "final boss phase shield active")

    -- 60% 血量内触发双共振核心并击破眩晕
    Mode.stepSimulation(0.5)
    eq(st.bossCorePhase, true, "final boss spawns 2 Resonance Cores below 60% HP")
    eq(#st.bossCores, 2, "2 Resonance Cores spawned")
    for _, c in ipairs(st.bossCores) do
        w.B.Unit.damage(hero1, c.unit, c.unit.hp + 999)
    end
    assert(st.bossStaggerRemain >= 4.5, "breaking 2 cores triggers 5s +35% vulnerability stagger")

    -- 击破护盾并击杀最终 Boss -> 立即胜利结算写入存档
    Mode.applyBossDamageGuard(boss, st.bossShieldRemain)
    w.killUnit(boss, hero1)
    assert(Match.isOver() and Match.getResult() == "victory", "killing 20m final boss finishes match with victory")
    eq(Archive.get(0, "clears"), 1, "archive grants exactly 1 clear on victory")
    assert((Archive.get(0, "soulShards") or 0) > 0, "archive grants soulShards")
    eq(#w.errors, 0, w.errors[1])
end

-- ============================================================================
-- 用例 6：四座圣泉回血回蓝与全队共享击杀金币经验验证
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local SpireSkills = w.load("modules.spire_skills")
    local RoomsCfg = w.load("config.spire_rooms_cfg")

    Mode.configureLobby({ heroId = "H008", aiEnabled = false })
    Mode.beginClimb()
    local hero = Entity.getHero(0)
    local fountain = RoomsCfg.byId.arena_main.fountains[1]
    hero.x, hero.y = fountain.x + 40, fountain.y
    hero.hp = math.floor(hero.maxHp * 0.40)
    SpireSkills.getState(hero).mana = 50
    local hpBefore = hero.hp
    local mpBefore = SpireSkills.getState(hero).mana
    Mode.stepSimulation(1.0)
    assert(hero.hp > hpBefore, "arena fountain heals low-HP hero")
    assert(SpireSkills.getState(hero).mana > mpBefore, "arena fountain restores hero mana")
    eq(#w.errors, 0, w.errors[1])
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
    -- 模拟 0 复活币并全部阵亡
    Mode.getState().reviveTokens[0] = 0
    w.killUnit(hero, nil)
    assert(not Match.isOver(), "not defeat while AI partner is still alive")
    w.killUnit(ai, nil)
    assert(Match.isOver() and Match.getResult() == "defeat", "full party wipe with 0 tokens triggers defeat")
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

    -- 找到新注册的 0.03s 高刷扫射定时器并模拟推进 138 帧（4.14s > 4.0s），每帧验算三维光束尖端与地面爆点重合度
    local beamTimer = w.timers[#w.timers]
    assert(#w.timers > timersBefore and math.abs(beamTimer.dt - 0.03) < 1e-6, "H009 R registers single 0.03s beam sweep timer")
    local hpBeforeSweep = { eEast.hp, eNorth.hp, eWest.hp }
    local maxBeamZ, maxTipErr = 0, 0
    for _ = 1, 138 do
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
    assert(maxTipErr < 2.0, "3D beam tip lands accurately inside ground impactFx across all 133 frames, err=" .. tostring(maxTipErr))
    local channelAnims = 0
    for _, a in ipairs(hero.animLog) do
        if a == "spell channel" then channelAnims = channelAnims + 1 end
    end
    assert(channelAnims >= 3, "spell channel animation re-asserted after ANcl follow-through to keep wings unfurled")
    eq(w.B.Effect._created, 3, "zero extra effect handles spawned across entire 4.0s sweep")
    assert(w.B.Effect._transforms >= 120, "beam updated 3D yaw/pitch smoothly every 0.03s")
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
-- 用例 8：召唤物技能命中 + 无魔免池 + 定时 4 Boss 进度 + 终焉魔王双共振核心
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
    local RoomsCfg = w.load("config.spire_rooms_cfg")

    -- 第三幕怪池不含魔免地狱火 ninf；未登记进 Entity 的原生召唤物同样受技能命中！
    for act = 1, 3 do
        for _, uid in ipairs(RoomsCfg.mobPoolsByAct[act]) do
            assert(uid ~= "ninf", "mob pool must not spawn spell-immune Infernal ninf")
        end
    end
    Mode.configureLobby({ heroId = "H009", aiEnabled = true, aiHeroId = "H004" })
    Mode.beginClimb()
    local hero = Entity.getHero(0)
    nativeSummon = w.B.Unit.create(12, "uske", hero.x + 180, hero.y)
    nativeSummon.hp = 800; nativeSummon.maxHp = 800
    local okS, resS = SpireSkills.cast(hero, "q", { tx = nativeSummon.x, ty = nativeSummon.y })
    assert(okS and resS.dealt > 0 and nativeSummon.hp < 800, "skills damage unregistered native enemy summons via enumInRange")

    -- 20 分钟最终 Boss 压至 50% 血量并推进 0.5s 验证召唤 2 枚共振核心及击破眩晕
    local boss4 = Mode.spawnScheduledBoss(4)
    local st = Mode.getState()
    boss4.hp = math.floor(boss4.maxHp * 0.50)
    Mode.stepSimulation(0.5)
    eq(st.bossCorePhase, true, "20m final boss at <=60% HP enters Resonance Core phase")
    eq(#st.bossCores, 2, "final boss spawns 2 destructible Resonance Cores")
    for _, c in ipairs(st.bossCores) do
        w.B.Unit.damage(hero, c.unit, c.unit.hp + 999)
    end
    assert(st.bossStaggerRemain >= 4.5, "destroying both Boss cores triggers 5s +35% vulnerability stagger")
    eq(boss4.paused, true, "destroying both Boss cores pauses/stuns boss via BuffManager")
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
    Draft.registerPool("test_reroll_pool", {
        { id = "c1", title = "1" }, { id = "c2", title = "2" }, { id = "c3", title = "3" }, { id = "c4", title = "4" },
    })
    Draft.roll(0, { poolId = "test_reroll_pool", title = "三选一", count = 3, showUI = false, canReroll = true, maxRerolls = 1 })
    local r1 = Draft.reroll(0)
    assert(r1 ~= nil and #r1 == 3, "first reroll succeeds")
    eq(rerollEvents, 1, "ON_DRAFT_REROLLED emitted")
    local r2 = Draft.reroll(0)
    assert(r2 == nil, "second reroll blocked by maxRerolls=1")

    -- 9D) 未点击时等满 6 秒，存档缓冲完成本身不触发退出。
    Mode.finishMatch("victory")
    eq(#w.finishedGames, 0, "finishGame must wait for 2.5s archive buffer timer")
    assert(#w.reportedStats >= 2, "reported platform stats on finish")
    local settleTimer = nil
    for i = 1, #w.afterTimers do
        if w.afterTimers[i].dt == 2.5 then w.afterTimers[i].fn() end
        if w.afterTimers[i].dt == 6 then settleTimer = w.afterTimers[i] end
    end
    assert(settleTimer and not w.exited and #w.finishedGames == 0)
    settleTimer.fn()
    assert(w.exited)
    eq(#w.finishedGames, 1, "finishGame called once for solo player")
    eq(w.finishedGames[1].pid, 0, "finishGame target pid=0")
    eq(w.finishedGames[1].isVictory, true, "finishGame marked victory")

    -- 9E) 多人局房主断线：移出离场玩家、清空其 Draft、移交队长给 pid=1
    local wm = makeWorld({ 0, 1 })
    wm.load("modules.main").start()
    local ModeM = wm.load("modes.astral_spire")
    local DraftM = wm.load("systems.draft_system")
    ModeM.beginClimb()
    ModeM.triggerEvolutionDraft(0, false)
    assert(DraftM.getPending(0) ~= nil, "pid=0 has pending draft before leave")
    for i = 1, #wm.leaves do wm.leaves[i](0) end
    eq(ModeM.getState().leaderPid, 1, "leaderPid transferred to pid=1 when pid=0 leaves")
    eq(#ModeM.getState().humanPids, 1, "humanPids removes departed pid=0")
    assert(DraftM.getPending(0) == nil, "departed player's pending draft cleared")
    eq(#wm.errors, 0, wm.errors[1])
    eq(#w.errors, 0, w.errors[1])
end

-- ============================================================================
-- 用例 10：20 分钟无限刷潮周期增援 + 定时 Boss 降临 + 普攻/技能暴击动态飘字
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.floats = {}
    w.damaged = {}
    w.B.Effect.floatText = function(txt, x, y, opt)
        w.floats[#w.floats + 1] = { txt = txt, x = x, y = y, opt = opt }
    end
    w.B.onUnitDamaged = function(u, fn)
        w.damaged[u] = fn
        return function() w.damaged[u] = nil end
    end
    w.B.Random = {
        int = function(lo, _) return lo end,
        real = function(lo, _) return lo end,
    }
    w.load("modules.main").start()

    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local Arena = w.load("systems.arena_spawner")
    local AttrManager = w.load("core.attr_manager")
    local SpireSkills = w.load("modules.spire_skills")
    local SpireUI = w.load("ui.spire_ui")

    Mode.configureLobby({ heroId = "H008", aiEnabled = true, aiHeroId = "H004", difficulty = 1 })
    assert(Mode.beginClimb())
    local hero = Entity.getHero(0)
    local st = Mode.getState()

    -- 10A) 普攻物理暴击 + 技能高伤动态放大飘字
    AttrManager.setSource(0, "test_crit_float", { crit = 100, spellCrit = 100, critDmg = 50, spellCritDmg = 50 })
    SpireSkills.syncHeroBaseStats(hero)
    local mob1 = st.roomEnemies[1]
    mob1.hp = 50000; mob1.maxHp = 50000
    w.floats = {}
    assert(w.damaged[mob1] ~= nil, "enemy registered native damage watcher for auto-attack floatText")
    w.damaged[mob1](150, hero, mob1)
    local foundPhysCrit = false
    for i = 1, #w.floats do
        local f = w.floats[i]
        if f.opt and f.opt.r == 255 and f.opt.g == 72 and f.txt:find("!") then
            foundPhysCrit = true
            assert(f.opt.size > 0.023 and f.opt.priority == true, "native auto-attack crit enlarges floatText")
        end
    end
    assert(foundPhysCrit, "native auto-attack triggers red enlarged physical crit floatText")

    w.floats = {}
    local okQ = SpireSkills.cast(hero, "q", { tx = mob1.x, ty = mob1.y, enemies = { mob1 } })
    assert(okQ, "cast Q with 100% spellCrit")
    local foundSpellCrit = false
    for i = 1, #w.floats do
        local f = w.floats[i]
        if f.opt and f.opt.b == 255 and f.txt:find("!") then
            foundSpellCrit = true
            assert(f.opt.size > 0.024 and f.opt.priority == true, "spell crit enlarges damage number")
        end
    end
    assert(foundSpellCrit, "skill cast triggers enlarged blue spell crit floatText")

    -- 10B) 清空初始小怪后持续推进 3s -> 无限刷潮自动生成下一批且不超过上限
    for i = #st.roomEnemies, 1, -1 do
        local e = st.roomEnemies[i]
        if w.B.Unit.isAlive(e) then w.killUnit(e, hero) end
    end
    eq(Arena.aliveCount("arena_main"), 0, "all initial horde mobs cleared")
    for _ = 1, 6 do Mode.stepSimulation(0.5) end
    local aliveAfter = Arena.aliveCount("arena_main")
    assert(aliveAfter > 0 and aliveAfter <= 72, "infinite horde spawns reinforcement waves continuously")

    -- 10C) 5分钟时间点自动触发 Boss 1 降临并更新 UI 快照
    st.elapsedSec = 299.6
    Mode.stepSimulation(0.5)
    eq(st.bossesSpawned, 1, "Boss 1 spawns at 5:00 (300s)")
    assert(st.activeBoss ~= nil, "activeBoss populated")
    local snap = SpireUI.getSnapshot(0)
    assert(snap.activeBossName ~= nil and snap.bossHpPct == 100, "UI snapshot exposes live Boss name and HP%")

    Mode.finishMatch("victory")
    eq(w.B.Effect._created, w.B.Effect._destroyed, "all persistent effects cleaned up with zero leaks")
    eq(#w.errors, 0, w.errors[1])
end

-- ============================================================================
-- 用例 11：三大特色精英怪机制（食尸鬼跃袭 / 蜘蛛投网 3s 控 / 憎恶 1.5s 举刀+5s 流血）与投放加密
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.units = {}
    w.floats = {}
    local origCreate = w.B.Unit.create
    w.B.Unit.create = function(p, id, x, y, facing)
        local u = origCreate(p, id, x, y, facing)
        w.units[u] = true
        return u
    end
    w.B.Unit.remove = function(u)
        if u then u.hp = 0; u.removed = true; w.units[u] = nil end
    end
    w.B.Unit.isAlive = function(u)
        return u ~= nil and not u.removed and (u.hp or 0) > 0
    end
    w.B.Unit.isStructure = function() return false end
    w.B.Unit.setXYKeepOrder = function(u, x, y) if u then u.x = x; u.y = y end end
    w.B.Unit.setTimeScale = function(u, s) if u then u.timeScale = s end end
    w.B.Unit.setScale = function(u, sx) if u then u.scale = sx end end
    w.B.Unit.setVertexColor = function(u, r, g, b, a) if u then u.tint = { r, g, b, a } end end
    w.B.Unit.enumInRange = function(x, y, rad, filter)
        local out = {}
        local r2 = rad * rad
        for u in pairs(w.units) do
            if w.B.Unit.isAlive(u) then
                local dx, dy = (u.x or 0) - x, (u.y or 0) - y
                if dx * dx + dy * dy <= r2 and (filter == nil or filter(u)) then
                    out[#out + 1] = u
                end
            end
        end
        return out
    end
    w.B.Effect.attach = function(path, u, pt)
        w.B.Effect._created = w.B.Effect._created + 1
        w.B.Effect._active = w.B.Effect._active + 1
        local fx = { path = path, unit = u, point = pt, alive = true }
        w.B.Effect._handles[#w.B.Effect._handles + 1] = fx
        return fx
    end
    w.B.Effect.floatText = function(txt, x, y, opt)
        w.floats[#w.floats + 1] = { txt = txt, x = x, y = y, opt = opt }
    end
    w.B.Timer.every = function(dt, fn)
        local h = { dt = dt, fn = fn, cancelled = false, acc = 0 }
        h.cancel = function() h.cancelled = true end
        w.timers[#w.timers + 1] = h
        return h
    end
    w.B.Timer.after = function(dt, fn)
        local h = { dt = dt, remain = dt, fn = fn, cancelled = false, fired = false }
        h.cancel = function() h.cancelled = true end
        w.afterTimers[#w.afterTimers + 1] = h
        return h
    end
    local function stepTime(sec)
        local step = 0.05
        local elapsed = 0
        while elapsed + 1e-9 < sec do
            local d = math.min(step, sec - elapsed)
            elapsed = elapsed + d
            local nEvery = #w.timers
            for i = 1, nEvery do
                local t = w.timers[i]
                if t and not t.cancelled then
                    t.acc = t.acc + d
                    while t.acc + 1e-9 >= t.dt and not t.cancelled do
                        t.acc = t.acc - t.dt
                        if t.fn() == false then
                            t.cancelled = true
                        end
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

    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local BuffManager = w.load("core.buff_manager")
    local AttrManager = w.load("core.attr_manager")
    local SpireSkills = w.load("modules.spire_skills")
    local EliteAI = w.load("modules.spire_elite_ai")

    Mode.configureLobby({ heroId = "H008", aiEnabled = false, difficulty = 1 })
    assert(Mode.beginClimb())
    local hero = Entity.getHero(0)
    -- 独立测精英控制与伤害，排除第 8 秒落地的外部治疗/护盾。
    w.load("modules.spire_astra").destroy()
    AttrManager.setSource(0, "test_elite_tank", { hp = 6000 })
    SpireSkills.syncHeroBaseStats(hero)
    hero.hp = hero.maxHp

    -- 11A) 狂噬食尸鬼 (ghoul_leaper) 跃袭扫尾命中眩晕与伤害 + 闪避反例
    local RoomsCfg = w.load("config.spire_rooms_cfg")
    local arenaRoom = RoomsCfg.byId.arena_main
    local ghoul = w.B.Unit.create(12, "ugho", hero.x + 350, hero.y)
    ghoul.hp, ghoul.maxHp = 2000, 2000
    Entity.register(ghoul, { scope = "arena_main", tags = { "enemy", "elite" } })
    Mode.getState().enemyMeta[ghoul] = { kind = "elite" }
    local ghoulRec = EliteAI.register(ghoul, { archetypeId = "ghoul_leaper", room = arenaRoom, scope = "arena_main", humanPids = { 0 }, atk = 80 })
    assert(ghoulRec ~= nil, "ghoul_leaper registered")
    local targetX, targetY = hero.x, hero.y
    local hpBeforeLeap = hero.hp
    w.B.Effect._timed = {}
    assert(EliteAI.triggerGhoulLeap(ghoulRec, hero), "trigger ghoul leap")
    -- 推进 0.65s：处于空中抛物线飞行期，应升高并播放扫尾刀光
    stepTime(0.65)
    assert((ghoul.flyHeight or 0) > 20, "ghoul leaps into the air mid-flight")
    local hasTailSlash = false
    for i = 1, #w.B.Effect._timed do
        if w.B.Effect._timed[i].path == [[common\models\VfxSlashHorizontal.mdx]] then
            hasTailSlash = true
        end
    end
    assert(hasTailSlash, "ghoul spawns sweeping slash trail mid-leap")

    -- 推进至落地完成（累计 0.95s）：回到地面、英雄受伤且被眩晕 1.2s
    stepTime(0.30)
    eq(ghoul.flyHeight, 0, "ghoul returns to ground height 0 on landing")
    assert(hero.hp < hpBeforeLeap, "ghoul leap damages hero at landing spot")
    assert(BuffManager.get(hero, "elite_ghoul_stun") ~= nil and hero.paused == true, "ghoul leap stuns hero for 1.2s")
    stepTime(1.30)
    eq(BuffManager.get(hero, "elite_ghoul_stun"), nil, "ghoul stun expires after 1.2s")
    eq(hero.paused, false, "hero unpaused after ghoul stun")

    -- 反例：提前走离落点 > 200 码则不受伤不眩晕
    ghoul.x, ghoul.y = targetX + 320, targetY
    hero.x, hero.y = targetX, targetY
    local hpBeforeDodge = hero.hp
    assert(EliteAI.triggerGhoulLeap(ghoulRec, hero))
    stepTime(0.20)
    hero.x = targetX - 300 -- 横向躲出落点范围
    stepTime(0.80)
    eq(hero.hp, hpBeforeDodge, "dodging ghoul leap landing avoids damage")
    eq(BuffManager.get(hero, "elite_ghoul_stun"), nil, "dodging ghoul leap avoids stun")
    w.killUnit(ghoul, hero)
    stepTime(0.50)
    local rewardShield = SpireSkills.getState(hero).shield
    assert(rewardShield > 0 and w.load("systems.draft_system").getPending(0))

    -- 11B) 冥网魔蛛 (spider_webber) + 投掷蛛网控制 3.0s + 躲避反例
    local spider = w.B.Unit.create(12, "ucry", hero.x + 360, hero.y)
    spider.hp, spider.maxHp = 2000, 2000
    Entity.register(spider, { scope = "arena_main", tags = { "enemy", "elite" } })
    Mode.getState().enemyMeta[spider] = { kind = "elite" }
    local spiderRec = EliteAI.register(spider, { archetypeId = "spider_webber", room = arenaRoom, scope = "arena_main", humanPids = { 0 }, atk = 80 })
    local hpBeforeWeb = hero.hp
    assert(EliteAI.triggerSpiderWeb(spiderRec, hero), "trigger spider web throw")
    stepTime(1.0) -- 0.40s 前摇 + ~0.47s 飞行命中
    eq(hero.hp, hpBeforeWeb, "reward shield protects player while reading")
    assert(SpireSkills.getState(hero).shield < rewardShield, "spider web missile damages shield")
    assert(BuffManager.get(hero, "elite_spider_web") ~= nil and hero.paused == true, "spider web roots/stuns hero for 3s")
    stepTime(2.5)
    assert(BuffManager.get(hero, "elite_spider_web") ~= nil and hero.paused == true, "spider web still active at 2.5s")
    stepTime(0.7)
    eq(BuffManager.get(hero, "elite_spider_web"), nil, "spider web expires after 3.0s")
    eq(hero.paused, false, "hero freed after 3.0s spider web")
    eq(SpireSkills.getState(hero).shield, 0, "unpicked reward does not prolong the shield")

    -- 反例：躲出蛛网弹道外则不命中不被控
    spider.x, spider.y = hero.x + 360, hero.y
    local hpBeforeWebDodge = hero.hp
    assert(EliteAI.triggerSpiderWeb(spiderRec, hero))
    hero.y = hero.y + 300
    stepTime(1.2)
    eq(hero.hp, hpBeforeWebDodge, "dodging spider web projectile takes no damage")
    eq(BuffManager.get(hero, "elite_spider_web"), nil, "dodging spider web avoids 3s control")
    w.killUnit(spider, hero)

    -- 11C) 屠戮憎恶 (abom_cleaver) 1.5s 举刀预警重斩 + 5.0s 流血 + 提前击杀取消
    local abom = w.B.Unit.create(12, "uabo", hero.x + 120, hero.y)
    abom.hp, abom.maxHp = 3500, 3500
    Entity.register(abom, { scope = "arena_main", tags = { "enemy", "elite" } })
    Mode.getState().enemyMeta[abom] = { kind = "elite" }
    local abomRec = EliteAI.register(abom, { archetypeId = "abom_cleaver", room = arenaRoom, scope = "arena_main", humanPids = { 0 }, atk = 90 })
    local hpBeforeAbom = hero.hp
    local fxBeforeAbom = w.B.Effect._created
    assert(EliteAI.triggerAbomCleave(abomRec, hero), "trigger abomination windup cleave")
    -- 1.0s 时：仍处于 1.5s 举刀蓄力期，可见预警框且憎恶放慢定身，尚未落地扣血
    stepTime(1.0)
    assert(w.B.Effect._created > fxBeforeAbom, "abomination spawns telegraph circle during 1.5s windup")
    assert((abom.timeScale or 1) < 0.2, "abomination slows animation at raised-cleaver apex")
    eq(hero.hp, hpBeforeAbom, "abomination has not struck before 1.5s windup finishes")

    -- 推进至 1.6s：重斩落地造成大量伤害并附加 5.0s 流血
    stepTime(0.6)
    abomRec.timer = -99 -- 暂停自动二连，专注验证单次 5s 流血完整跳完与消散
    local hpAfterHit = hero.hp
    assert(hpAfterHit < hpBeforeAbom, "abomination cleave deals heavy AoE damage at 1.5s")
    assert(BuffManager.get(hero, "elite_abom_bleed") ~= nil, "abomination cleave applies 5s bleed debuff")

    -- 再推进 5.2s：验证流血至少持续跳伤并最终自动结束
    stepTime(5.2)
    assert(hero.hp < hpAfterHit, "5s bleed ticks periodic damage over duration")
    eq(BuffManager.get(hero, "elite_abom_bleed"), nil, "bleed expires cleanly after 5s")

    -- 反例：举刀 1.5s 蓄力期间提前击杀憎恶，预警框立即销毁且到期不发生重斩
    local hpBeforeInterrupt = hero.hp
    abom.x, abom.y = hero.x + 120, hero.y
    assert(EliteAI.triggerAbomCleave(abomRec, hero))
    stepTime(0.5)
    local activeBeforeKill = w.B.Effect._active
    w.killUnit(abom, hero)
    assert(w.B.Effect._active < activeBeforeKill, "killing abomination mid-windup destroys telegraph immediately")
    stepTime(1.2)
    eq(hero.hp, hpBeforeInterrupt, "dead abomination does not execute delayed cleave")

    Mode.finishMatch("victory")
    eq(BuffManager.countActive(), 0, "all elite buffs/debuffs cleaned up on finish")
    eq(w.B.Effect._created, w.B.Effect._destroyed, "zero effect leaks across all elite mechanics")
    eq(#w.errors, 0, w.errors[1])
end

-- ============================================================================
-- 用例 12：死灵大法师与双恶魔精英 + 20m 终焉魔王庇护结界免疫
-- ============================================================================
do
    local w = makeWorld({ 0, 1, 2, 3 })
    w.units = {}
    w.floats = {}
    w.removedAbilities = {}
    local origCreate = w.B.Unit.create
    w.B.Unit.create = function(p, id, x, y, facing)
        local u = origCreate(p, id, x, y, facing)
        w.units[u] = true
        return u
    end
    w.B.Unit.remove = function(u)
        if u then u.hp = 0; u.removed = true; w.units[u] = nil end
    end
    w.B.Unit.isAlive = function(u)
        return u ~= nil and not u.removed and (u.hp or 0) > 0
    end
    w.B.Unit.isStructure = function() return false end
    w.B.Unit.setXYKeepOrder = function(u, x, y) if u then u.x = x; u.y = y end end
    w.B.Unit.setTimeScale = function(u, s) if u then u.timeScale = s end end
    w.B.Unit.setScale = function(u, sx) if u then u.scale = sx end end
    w.B.Unit.setVertexColor = function(u, r, g, b, a) if u then u.tint = { r, g, b, a } end end
    w.B.Unit.removeAbility = function(u, aid)
        if u and aid then
            u._removedAbilities = u._removedAbilities or {}
            u._removedAbilities[aid] = true
        end
    end
    w.B.Unit.enumInRange = function(x, y, rad, filter)
        local out = {}
        local r2 = rad * rad
        for u in pairs(w.units) do
            if w.B.Unit.isAlive(u) then
                local dx, dy = (u.x or 0) - x, (u.y or 0) - y
                if dx * dx + dy * dy <= r2 and (filter == nil or filter(u)) then
                    out[#out + 1] = u
                end
            end
        end
        return out
    end
    w.B.Effect.attach = function(path, u, pt)
        w.B.Effect._created = w.B.Effect._created + 1
        w.B.Effect._active = w.B.Effect._active + 1
        local fx = { path = path, unit = u, point = pt, alive = true }
        w.B.Effect._handles[#w.B.Effect._handles + 1] = fx
        return fx
    end
    w.B.Effect.floatText = function(txt, x, y, opt)
        w.floats[#w.floats + 1] = { txt = txt, x = x, y = y, opt = opt }
    end
    w.B.Timer.every = function(dt, fn)
        local h = { dt = dt, fn = fn, cancelled = false, acc = 0 }
        h.cancel = function() h.cancelled = true end
        w.timers[#w.timers + 1] = h
        return h
    end
    w.B.Timer.after = function(dt, fn)
        local h = { dt = dt, remain = dt, fn = fn, cancelled = false, fired = false }
        h.cancel = function() h.cancelled = true end
        w.afterTimers[#w.afterTimers + 1] = h
        return h
    end
    local function stepTime(sec)
        local step = 0.05
        local elapsed = 0
        while elapsed + 1e-9 < sec do
            local d = math.min(step, sec - elapsed)
            elapsed = elapsed + d
            local nEvery = #w.timers
            for i = 1, nEvery do
                local t = w.timers[i]
                if t and not t.cancelled then
                    t.acc = t.acc + d
                    while t.acc + 1e-9 >= t.dt and not t.cancelled do
                        t.acc = t.acc - t.dt
                        if t.fn() == false then
                            t.cancelled = true
                        end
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

    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local BuffManager = w.load("core.buff_manager")
    local AttrManager = w.load("core.attr_manager")
    local Damage = w.load("core.damage_pipeline")
    local SpireSkills = w.load("modules.spire_skills")
    local EliteAI = w.load("modules.spire_elite_ai")
    local BossAI = w.load("modules.spire_boss_ai")
    local RoomsCfg = w.load("config.spire_rooms_cfg")
    local arenaRoom = RoomsCfg.byId.arena_main

    for p = 0, 3 do
        Mode.configureLobby({ pid = p, heroId = "H008", aiEnabled = false, difficulty = 1 })
    end
    assert(Mode.beginClimb())

    local hero0 = Entity.getHero(0)
    local hero1 = Entity.getHero(1)
    local hero2 = Entity.getHero(2)
    local hero3 = Entity.getHero(3)
    AttrManager.setSource(0, "test_elite_tank0", { hp = 9000 })
    AttrManager.setSource(1, "test_elite_tank1", { hp = 9000 })
    AttrManager.setSource(2, "test_elite_tank2", { hp = 9000 })
    AttrManager.setSource(3, "test_elite_tank3", { hp = 9000 })
    SpireSkills.syncHeroBaseStats(hero0)
    SpireSkills.syncHeroBaseStats(hero1)
    SpireSkills.syncHeroBaseStats(hero2)
    SpireSkills.syncHeroBaseStats(hero3)
    hero0.hp, hero1.hp, hero2.hp, hero3.hp = hero0.maxHp, hero1.maxHp, hero2.maxHp, hero3.maxHp
    hero2.x, hero2.y = hero0.x - 1500, hero0.y - 1500
    hero3.x, hero3.y = hero0.x - 1500, hero0.y + 1500

    -- 12B) 死灵大法师 (unec)：剥离原生技能 + 召 2 只 uske 骷髅 + 凋零减速法阵
    local necro = w.B.Unit.create(12, "unec", hero0.x + 280, hero0.y)
    necro.hp, necro.maxHp = 4000, 4000
    Entity.register(necro, { scope = "arena_main", tags = { "enemy", "elite" } })
    Mode.getState().enemyMeta[necro] = { kind = "elite" }
    local necroRec = EliteAI.register(necro, { archetypeId = "necro_archmage", room = arenaRoom, scope = "arena_main", humanPids = { 0, 1, 2, 3 }, atk = 90 })
    assert(necro._removedAbilities and necro._removedAbilities["Arai"], "unec stripped native Raise Dead")

    hero1.x, hero1.y = hero0.x + 1500, hero0.y
    local hpBeforeNecro = hero0.hp
    local spdBeforeNecro = hero0.spd
    necroRec.timer = -99
    assert(EliteAI.triggerNecroRitual(necroRec, hero0), "trigger necro archmage ritual")
    stepTime(1.1)
    local summonCnt = 0
    for _, eu in ipairs(Entity.listByTag("enemy")) do
        if Entity.hasTag(eu, "summon") and w.B.Unit.isAlive(eu) then
            summonCnt = summonCnt + 1
            eq(eu.id, "uske", "necro summons uske skeletons")
        end
    end
    eq(summonCnt, 2, "necro spawns 2 skeleton summons")
    local hpAfterPulse1 = hero0.hp
    assert(hpAfterPulse1 < hpBeforeNecro, "necro wither zone deals pulse damage")
    assert(BuffManager.get(hero0, "elite_necro_slow") ~= nil, "necro wither zone applies slow buff")
    assert((hero0.spd or 0) < spdBeforeNecro, "necro slow reduces hero movement speed")
    stepTime(2.3)
    assert(hero0.hp < hpAfterPulse1, "necro wither zone keeps pulsing damage over remaining ticks")
    stepTime(2.7)
    eq(BuffManager.get(hero0, "elite_necro_slow"), nil, "necro slow expires cleanly")
    assert((hero0.spd or 0) >= spdBeforeNecro - 1, "hero movement speed restored after necro slow")
    w.killUnit(necro, hero0)
    stepTime(w.load("config.spire_balance_cfg").survival.draftShieldDuration + 0.5)
    eq(SpireSkills.getState(hero0).shield, 0, "start slam test after draft shield expires")

    -- 12C & 12D) 炼狱魔卫 (nfgb) 三连砸击/死前取消 + 末日灾厄 (nbal) 扇形三弹/+18% 易伤
    local hell = w.B.Unit.create(12, "nfgb", hero0.x + 240, hero0.y)
    local doom = w.B.Unit.create(12, "nbal", hero0.x + 320, hero0.y)
    hell.hp, hell.maxHp = 4000, 4000
    doom.hp, doom.maxHp = 4000, 4000
    Entity.register(hell, { scope = "arena_main", tags = { "enemy", "elite" } })
    Entity.register(doom, { scope = "arena_main", tags = { "enemy", "elite" } })
    Mode.getState().enemyMeta[hell] = { kind = "elite" }
    Mode.getState().enemyMeta[doom] = { kind = "elite" }
    local hellRec = EliteAI.register(hell, { archetypeId = "demon_hellguard", room = arenaRoom, scope = "arena_main", humanPids = { 0, 1, 2, 3 }, atk = 100 })
    local doomRec = EliteAI.register(doom, { archetypeId = "demon_doomcaller", room = arenaRoom, scope = "arena_main", humanPids = { 0, 1, 2, 3 }, atk = 100 })
    assert(doom._removedAbilities and doom._removedAbilities["ANrc"], "nbal stripped native Rain of Chaos")
    hellRec.timer, doomRec.timer = -99, -99

    -- 12C-1) 三连狱爆命中与灼烧减速
    local hpBeforeSlams = hero0.hp
    assert(EliteAI.triggerDemonSlam(hellRec, hero0), "trigger demon hellguard triple slam")
    stepTime(2.0)
    assert(hero0.hp < hpBeforeSlams - 100, "demon hellguard triple slam hits multiple times")
    assert(BuffManager.get(hero0, "elite_demon_burn_slow") ~= nil, "demon slam applies burn slow")
    stepTime(2.2)
    eq(BuffManager.get(hero0, "elite_demon_burn_slow"), nil, "demon burn slow expires")

    -- 12C-2) 反例：三连蓄力中途击杀炼狱魔卫，预警立刻清除且后续砸击全部取消
    local hpBeforeCancel = hero0.hp
    hellRec.timer = -99
    assert(EliteAI.triggerDemonSlam(hellRec, hero0))
    stepTime(0.3)
    local activeFxBeforeKill = w.B.Effect._active
    w.killUnit(hell, hero0)
    assert(w.B.Effect._active < activeFxBeforeKill, "killing hellguard destroys pending slam telegraphs")
    stepTime(2.0)
    eq(hero0.hp, hpBeforeCancel, "cancelled hellguard slams deal 0 damage after early death")

    -- 12D) 末日灾厄：扇形 3 厄弹命中 + 3.0s 18% 易伤验证
    local preBaseHp = hero0.hp
    Damage.fire({ source = doom, target = hero0, amount = 500, type = Damage.TYPE_MAGIC, isSecondary = true, ignoreResist = true })
    local baseTaken = preBaseHp - hero0.hp
    eq(baseTaken, 500, "baseline 500 magic damage without curse")

    doomRec.timer = -99
    assert(EliteAI.triggerDemonVolley(doomRec, hero0), "trigger demon doomcaller volley")
    stepTime(1.5)
    assert(BuffManager.get(hero0, "elite_demon_curse") ~= nil, "doomcaller volley applies 3s vulnerability curse")
    local preCurseHp = hero0.hp
    Damage.fire({ source = doom, target = hero0, amount = 500, type = Damage.TYPE_MAGIC, isSecondary = true, ignoreResist = true })
    local cursedTaken = preCurseHp - hero0.hp
    eq(cursedTaken, 590, "cursed hero suffers +18% amplified damage (500 -> 590)")
    doomRec.timer = -99
    stepTime(3.2)
    eq(BuffManager.get(hero0, "elite_demon_curse"), nil, "demon curse expires after 3s")

    -- 12E) 20m 终焉魔王庇护结界对护卫精英伤害免疫
    assert(Mode.spawnScheduledBoss(4) ~= nil, "20m final boss spawned")
    AttrManager.setSource(0, "test_elite_tank0", { hp = 30000, armor = 20 })
    AttrManager.setSource(1, "test_elite_tank1", { hp = 30000, armor = 20 })
    SpireSkills.syncHeroBaseStats(hero0)
    SpireSkills.syncHeroBaseStats(hero1)
    hero0.hp, hero1.hp = hero0.maxHp, hero1.maxHp
    stepTime(19.8)
    local bstate = BossAI.getActiveState()
    assert(bstate ~= nil and bstate.sanctuary ~= nil, "final boss sanctuary active after 19.8s")
    hero0.x, hero0.y = bstate.sanctuary.x, bstate.sanctuary.y
    hero1.x, hero1.y = bstate.sanctuary.x + 800, bstate.sanctuary.y
    doom.x, doom.y = hero0.x + 120, hero0.y
    local safeBeforeHp = hero0.hp
    Damage.fire({ source = doom, target = hero0, amount = 450, type = Damage.TYPE_MAGIC, isSecondary = true })
    eq(hero0.hp, safeBeforeHp, "hero inside sanctuary takes 0 damage from guard elites")
    local outBeforeHp = hero1.hp
    Damage.fire({ source = doom, target = hero1, amount = 450, type = Damage.TYPE_MAGIC, isSecondary = true })
    assert(hero1.hp < outBeforeHp, "hero outside sanctuary still takes elite damage")

    Mode.finishMatch("victory")
    eq(BuffManager.countActive(), 0, "all elite buffs/debuffs cleaned up on finish in Suite 12")
    eq(w.B.Effect._created, w.B.Effect._destroyed, "zero effect leaks across Suite 12")
    eq(#w.errors, 0, w.errors[1])
end

-- ============================================================================
-- 用例 13：H010 深海蓝鲸·大肥鱼回归（7英雄名单 / 觉醒祝福 / 思维链Token / QWER机制 / 零泄漏）
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local SpireSkills = w.load("modules.spire_skills")
    local Balance = w.load("config.spire_balance_cfg")
    local Content = w.load("config.spire_content_cfg")

    -- 1) 8 英雄序列与 3 枚 H010 专属觉醒祝福齐全
    eq(#Balance.heroOrder, 9, "Balance.heroOrder contains all 9 heroes")
    local hasH010 = false
    for i = 1, #Balance.heroOrder do
        if Balance.heroOrder[i] == "H010" then hasH010 = true end
    end
    assert(hasH010, "H010 is present in Balance.heroOrder")
    local h10Bless = 0
    for i = 1, #Content.blessings do
        if Content.blessings[i].hero == "H010" then h10Bless = h10Bless + 1 end
    end
    eq(h10Bless, 3, "H010 has 3 exclusive awakening blessings in Content.blessings")

    -- 2) 选大肥鱼开局 + 升至 10 级解锁全技能 + 被动 Token 叠层与 R1 回响验证
    Mode.configureLobby({ pid = 0, heroId = "H010", aiEnabled = false, difficulty = 1 })
    assert(Mode.beginClimb())
    local hero = Entity.getHero(0)
    assert(hero ~= nil and hero.id == "H010", "beginClimb spawns H010 DeepSeek Whale hero")
    SpireSkills.syncLevelTo(hero, 10)
    SpireSkills.grantSkillPoints(hero, 12)
    SpireSkills.upgradeSkill(hero, "w")
    SpireSkills.upgradeSkill(hero, "e")
    SpireSkills.upgradeSkill(hero, "r")

    local st = SpireSkills.getState(hero)
    local hx, hy = hero.x, hero.y
    local mob1 = w.B.Unit.create(12, "m1", hx + 320, hy)
    local mob2 = w.B.Unit.create(12, "m2", hx + 260, hy + 40)
    local mobOut = w.B.Unit.create(12, "m3", hx - 900, hy)
    mob1.hp, mob1.maxHp = 20000, 20000
    mob2.hp, mob2.maxHp = 20000, 20000
    mobOut.hp, mobOut.maxHp = 20000, 20000
    local pool = { mob1, mob2, mobOut }

    -- Q《涌泉激流》命中直线敌人，叠加 1 层 Token
    local okQ, resQ = SpireSkills.cast(hero, "q", { tx = mob1.x, ty = mob1.y, enemies = pool })
    assert(okQ and resQ.targetsHit == 2 and mob1.hp < 20000 and mob2.hp < 20000 and mobOut.hp == 20000, "H010 Q hits line targets and spares behind-enemy")
    eq(st.dafeiyuTokens, 1, "H010 Q adds 1 Inspiration Token")

    -- E《鲸尾潜跃》使用 setXYKeepOrder 瞬步且叠加 Token
    local keepBefore = hero.keptOrderMoves or 0
    local okE = SpireSkills.cast(hero, "e", { tx = hx + 220, ty = hy, enemies = pool })
    assert(okE and (hero.keptOrderMoves or 0) == keepBefore + 1, "H010 E blinks via setXYKeepOrder")
    eq(st.dafeiyuTokens, 2, "H010 E adds 2nd Inspiration Token")

    -- W《思维漩涡》聚怪并叠第 3 层
    local okW = SpireSkills.cast(hero, "w", { tx = mob1.x, ty = mob1.y, enemies = pool })
    assert(okW, "H010 W casts cleanly")
    eq(st.dafeiyuTokens, 3, "H010 W adds 3rd Inspiration Token")

    -- 再施放 1 次 W 满 4 层 -> 下次 Q 消耗 4 层触发 R1 思维链回响与回蓝
    st.cooldowns.w = 0; st.cooldowns.q = 0; st.mana = 200
    assert(SpireSkills.cast(hero, "w", { tx = mob1.x, ty = mob1.y, enemies = pool }))
    eq(st.dafeiyuTokens, 4, "H010 reaches 4 Inspiration Tokens cap")
    assert(SpireSkills.cast(hero, "q", { tx = mob1.x, ty = mob1.y, enemies = pool }))
    eq(st.dafeiyuTokens, 0, "4th-stack Q consumes all Tokens for R1 Chain-of-Thought echo")

    -- R《巨鲸吞海·深度共振》浮空引导多波命中，clearActiveChannels 零泄漏清理
    local activeBefore = w.B.Effect._active
    local okR, resR = SpireSkills.cast(hero, "r", { tx = mob1.x, ty = mob1.y, enemies = pool })
    assert(okR and resR.dealt > 0 and SpireSkills.isBeaming(hero), "H010 R enters active multi-wave channel")
    SpireSkills.clearActiveChannels()
    assert(not SpireSkills.isBeaming(hero) and w.B.Effect._active == activeBefore, "clearActiveChannels cleans H010 ult cleanly")

    Mode.finishMatch("defeat")
    eq(w.B.Effect._created, w.B.Effect._destroyed, "zero effect leaks across H010 suite")
    eq(#w.errors, 0, w.errors[1])
end

-- ============================================================================
-- 用例 14：H011 岁华令尹·今汐回归（8英雄名单 / 3觉醒祝福 / 队友协同叠韶光 / W浮空 / 一次性E龙息核爆 / R时停）
-- ============================================================================
do
    local w = makeWorld({ 0 })
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local EventBus = w.load("core.event_bus")
    local BuffManager = w.load("core.buff_manager")
    local SpireSkills = w.load("modules.spire_skills")
    local Balance = w.load("config.spire_balance_cfg")
    local Content = w.load("config.spire_content_cfg")

    -- 1) 8 英雄序列含 H011，且有 3 枚专属觉醒祝福
    eq(#Balance.heroOrder, 9, "Balance.heroOrder contains all 9 heroes")
    local hasH011 = false
    for i = 1, #Balance.heroOrder do
        if Balance.heroOrder[i] == "H011" then hasH011 = true end
    end
    assert(hasH011, "H011 is present in Balance.heroOrder")
    local h11Bless = 0
    for i = 1, #Content.blessings do
        if Content.blessings[i].hero == "H011" then h11Bless = h11Bless + 1 end
    end
    eq(h11Bless, 3, "H011 has 3 exclusive awakening blessings in Content.blessings")

    -- 2) 选今汐开局（带霍克 AI），升级全技能
    Mode.configureLobby({ pid = 0, heroId = "H011", aiEnabled = true, aiHeroId = "H004", difficulty = 1 })
    assert(Mode.beginClimb())
    local hero = Entity.getHero(0)
    assert(hero ~= nil and hero.id == "H011", "beginClimb spawns H011 Jinhsi hero")
    SpireSkills.syncLevelTo(hero, 10)
    SpireSkills.grantSkillPoints(hero, 15)
    SpireSkills.upgradeSkill(hero, "q")
    SpireSkills.upgradeSkill(hero, "w")
    SpireSkills.upgradeSkill(hero, "e")
    SpireSkills.upgradeSkill(hero, "r")

    local st = SpireSkills.getState(hero)
    local hx, hy = hero.x, hero.y
    local mob1 = w.B.Unit.create(12, "m1", hx + 320, hy)
    local mob2 = w.B.Unit.create(12, "m2", hx + 560, hy + 20)
    local mobOut = w.B.Unit.create(12, "m3", hx - 900, hy)
    mob1.hp, mob1.maxHp = 50000, 50000
    mob2.hp, mob2.maxHp = 50000, 50000
    mobOut.hp, mobOut.maxHp = 50000, 50000
    local pool = { mob1, mob2, mobOut }

    -- 3) 队友/AI 施法联动叠「韶光」
    local ally = w.B.Unit.create(1, "H004", hx - 120, hy)
    EventBus.emit("ON_SPELL_CAST", { unit = ally, heroId = "H004", slot = "q" })
    eq(st.incandescence, 4, "ally cast adds 4 Incandescence to H011")
    SpireSkills.setFlag(hero, "jinhsi_co_incandescence")
    EventBus.emit("ON_SPELL_CAST", { unit = ally, heroId = "H004", slot = "w" })
    eq(st.incandescence, 10, "awakened co-incandescence adds 6 Incandescence")

    -- 4) Q 流光剑舞命中前方并叠韶光
    local okQ, resQ = SpireSkills.cast(hero, "q", { tx = mob1.x, ty = mob1.y, enemies = pool })
    assert(okQ and resQ.targetsHit >= 1 and mob1.hp < 50000 and mobOut.hp == 50000, "H011 Q hits forward enemies")
    assert(st.incandescence >= 20, "H011 Q accumulates Incandescence")

    -- 5) W 岁华凌空：进入浮空态 + tick(dt) 稳步回复韶光并自动安全落地
    local okW = SpireSkills.cast(hero, "w", { tx = hx, ty = hy, enemies = pool })
    assert(okW and (st.incarnationRemain or 0) > 5.0, "H011 W enters Incarnation floating state")
    local incBeforeTick = st.incandescence
    SpireSkills.tick(1.0)
    assert(st.incandescence >= incBeforeTick + 3, "H011 W tick grants +3 Incandescence/sec")
    SpireSkills.tick(5.0)
    eq(st.incarnationRemain, 0, "H011 W Incarnation ends cleanly after duration")

    -- 6) 一次性 E 惊龙破空：消耗全部韶光打出大幅放大伤害
    st.incandescence = 40
    local hpBeforeE = mob1.hp
    local okE, resE = SpireSkills.cast(hero, "e", { tx = mob2.x, ty = mob2.y, enemies = pool })
    assert(okE and resE.targetsHit >= 2 and mob1.hp < hpBeforeE and mob2.hp < 50000, "H011 E hits corridor + endpoint targets")
    eq(st.incandescence, 0, "H011 E consumes all Incandescence stacks for one-shot burst")

    -- 7) R 移岁诛邪·岁主降临：回 50% 韶光 + 时停凝滞 + clearActiveChannels 零泄漏
    local activeBefore = w.B.Effect._active
    local okR, resR = SpireSkills.cast(hero, "r", { tx = mob1.x, ty = mob1.y, enemies = pool })
    assert(okR and resR.dealt > 0, "H011 R deals multi-wave damage")
    assert(st.incandescence >= 30, "H011 R restores 50% max Incandescence (30/60 awakened)")
    assert(BuffManager.get(mob1, "jinhsi_time_stasis") ~= nil, "H011 R applies time stasis debuff")
    SpireSkills.clearActiveChannels()
    assert(not SpireSkills.isBeaming(hero) and w.B.Effect._active == activeBefore, "clearActiveChannels cleans H011 ult cleanly")

    Mode.finishMatch("defeat")
    eq(w.B.Effect._created, w.B.Effect._destroyed, "zero effect leaks across H011 suite")
    eq(#w.errors, 0, w.errors[1])
end

-- 用例 15：伤害体系修复回归（永恒极光叠层 / astral_vuln 生效 / 必爆吃额外暴伤 / H001 Q5 真伤暴击）
do
    local w = makeWorld({ 0 })
    w.B.Random = { int = function(lo) return lo end }
    local Mode = w.load("modes.astral_spire")
    local SpireSkills = w.load("modules.spire_skills")
    local BuffManager = w.load("core.buff_manager")
    local AttrManager = w.load("core.attr_manager")
    local Entity = w.load("core.entity")

    Mode.start()
    Mode.configureLobby({ pid = 0, heroId = "H009", aiEnabled = false, difficulty = 1 })
    Mode.beginClimb()
    local hero = Entity.getHero(0)
    SpireSkills.syncLevelTo(hero, 15)
    local st = SpireSkills.getState(hero)
    st.skills.q = 5; st.skills.w = 5; st.skills.r = 3
    SpireSkills.setFlag(hero, "astral_r_eternal")
    local hx, hy = w.B.Unit.getXY(hero)
    local mob = w.B.Unit.create(12, "nska", hx + 160, hy)
    mob.hp, mob.maxHp = 500000, 500000

    -- 1) H009 R 觉醒【永恒极光】每段叠层应突破 1 层叠到 5 层 (+30%)
    SpireSkills.cast(hero, "r", { tx = mob.x, ty = mob.y, enemies = { mob } })
    local beamTimer = w.timers[#w.timers]
    for _ = 1, 100 do
        if beamTimer.cancelled then break end
        beamTimer.fn()
    end
    local shred = BuffManager.get(mob, "astral_beam_shred")
    assert(shred ~= nil and shred.stacks == 5, "H009 R astral_beam_shred stacks to 5, got=" .. tostring(shred and shred.stacks))
    SpireSkills.clearActiveChannels()

    -- 2) astral_vuln (+20%) 对后续非 R 通用技能生效
    BuffManager.remove(mob, "astral_beam_shred")
    st.astralStacks = 0
    st.cooldowns.q = 0
    local _, qNoVuln = SpireSkills.cast(hero, "q", { tx = mob.x, ty = mob.y, enemies = { mob } })
    BuffManager.apply(mob, { key = "astral_vuln", duration = 5.0, data = { vulnPct = 0.20 } })
    st.astralStacks = 0
    st.cooldowns.q = 0
    local _, qWithVuln = SpireSkills.cast(hero, "q", { tx = mob.x, ty = mob.y, enemies = { mob } })
    assert(qWithVuln.dealt > qNoVuln.dealt, "astral_vuln increases subsequent skill damage")
    Mode.finishMatch("defeat")

    -- 3) H011 E Lv.5 必爆应吃满 spellCritDmg (+28% -> 1.93x) & H001 Q Lv.5 真伤可暴击
    local w2 = makeWorld({ 0 })
    w2.B.Random = { int = function(lo) return lo end }
    local Mode2 = w2.load("modes.astral_spire")
    local Skills2 = w2.load("modules.spire_skills")
    local Attr2 = w2.load("core.attr_manager")
    local Entity2 = w2.load("core.entity")
    Mode2.start()
    Mode2.configureLobby({ pid = 0, heroId = "H011", aiEnabled = false, difficulty = 1 })
    Mode2.beginClimb()
    local jinhsi = Entity2.getHero(0)
    Skills2.syncLevelTo(jinhsi, 14)
    local jst = Skills2.getState(jinhsi)
    jst.skills.e = 5
    jst.incandescence = 40
    Attr2.setSource(0, "spire_blessings", { spellCritDmg = 28 })
    Skills2.syncHeroBaseStats(jinhsi)
    local jx, jy = w2.B.Unit.getXY(jinhsi)
    local mobJ = w2.B.Unit.create(12, "nska", jx + 150, jy)
    mobJ.hp, mobJ.maxHp = 500000, 500000
    local _, eBase = Skills2.cast(jinhsi, "e", { tx = mobJ.x, ty = mobJ.y, enemies = { mobJ } })
    local expectedNoBonus = math.floor(Skills2.computeSkillDamage(jinhsi, "e", 118, 1.0 + 40 * 0.045) * 1.65)
    assert(eBase.dealt > expectedNoBonus, "H011 E forced crit scales with spellCritDmg bonus")
    Mode2.finishMatch("defeat")

    local w3 = makeWorld({ 0 })
    w3.B.Random = { int = function(lo) return lo end }
    local Mode3 = w3.load("modes.astral_spire")
    local Skills3 = w3.load("modules.spire_skills")
    local Attr3 = w3.load("core.attr_manager")
    local Entity3 = w3.load("core.entity")
    Mode3.start()
    Mode3.configureLobby({ pid = 0, heroId = "H001", aiEnabled = false, difficulty = 1 })
    Mode3.beginClimb()
    local warlord = Entity3.getHero(0)
    Skills3.syncLevelTo(warlord, 13)
    Skills3.getState(warlord).skills.q = 5
    Attr3.setSource(0, "spire_blessings", { crit = 50 })
    Skills3.syncHeroBaseStats(warlord)
    local wx, wy = w3.B.Unit.getXY(warlord)
    local mobW = w3.B.Unit.create(12, "nska", wx + 120, wy)
    mobW.hp, mobW.maxHp = 500000, 500000
    local _, wRes = Skills3.cast(warlord, "q", { tx = mobW.x, ty = mobW.y, enemies = { mobW } })
    local rawQ = Skills3.computeSkillDamage(warlord, "q", 92, 1.18 * 1.15)
    assert(wRes.dealt >= math.floor(rawQ * 1.60), "H001 Q Lv.5 true damage triggers crit multiplier")
    Mode3.finishMatch("defeat")
end

-- ============================================================================
-- 用例 16：物抗加减法、魔抗百分比与实时攻击间隔/攻速联调验证
-- ============================================================================
do
    local w = makeWorld({ 0 })
    local damagedHooks = {}
    w.B.onUnitDamaged = function(u, fn)
        damagedHooks[u] = fn
        return function() damagedHooks[u] = nil end
    end
    local healedAmt = 0
    w.B.Unit.heal = function(u, amt)
        healedAmt = healedAmt + (amt or 0)
        u.hp = math.min(u.maxHp, u.hp + (amt or 0))
    end
    w.load("modules.main").start()
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local AttrManager = w.load("core.attr_manager")
    local Damage = w.load("core.damage_pipeline")
    local SpireSkills = w.load("modules.spire_skills")

    Mode.configureLobby({ pid = 0, heroId = "H008", aiEnabled = false, difficulty = 1 })
    assert(Mode.beginClimb())
    local hero = Entity.getHero(0)
    local mob = Mode.getState().roomEnemies[1]

    -- 1) H008 Lv.1 基础物抗=14、魔抗=12；额外叠加 +86 物抗 (总100) 与 -2 魔抗 (总10%)，验证敌方普攻 120 经 CombatNative 回补 100 仅扣 20；敌方法术 200 -> 180
    AttrManager.setSource(0, "test_resist", { hp = 4500, physRes = 86, magRes = -2 })
    SpireSkills.syncHeroBaseStats(hero)
    hero.hp = 4000; hero.maxHp = 5000
    healedAmt = 0
    assert(damagedHooks[hero] ~= nil, "hero has watchPartyDefense damage hook")
    -- 模拟 War3 EVENT_UNIT_DAMAGED 先触发、随后扣血 120：watchPartyDefense 调 CombatNative 回补 100
    damagedHooks[hero](120, mob, hero)
    eq(healedAmt, 100, "enemy 120 physical auto-attack vs 100 physRes heals back 100 (net 20 dmg)")

    local hpBeforeMagic = hero.hp
    Damage.fire({ source = mob, target = hero, amount = 200, type = Damage.TYPE_MAGIC, silent = true })
    eq(hpBeforeMagic - hero.hp, 180, "enemy 200 magic dmg vs 10% magRes reduced to 180 (90%)")

    -- 2) 实时修改攻速与攻击间隔（考虑开局自带静电护腕 +12%攻速 / -0.04s攻间），验证同步写入引擎状态与 getCombatReadout 面板读数
    local beforeIv = SpireSkills.getCombatReadout(hero).atkInterval
    local beforeAspd = SpireSkills.getCombatReadout(hero).aspd
    AttrManager.setSource(0, "test_speed", { atkIntervalReduce = 0.25, aspd = 85 })
    SpireSkills.syncHeroBaseStats(hero)
    local readout = SpireSkills.getCombatReadout(hero)
    assert(readout ~= nil and math.abs(readout.atkInterval - (beforeIv - 0.25)) < 1e-4, "atkInterval reduced in real time by 0.25s")
    eq(readout.aspd, beforeAspd + 85, "real-time aspd readout increases by +85%")
    assert(math.abs((hero.atkInterval or 0) - readout.atkInterval) < 1e-4, "bridge Unit.setAttackInterval synced")
    assert(math.abs((hero.atkSpeed or 0) - (readout.aspd / 100.0)) < 1e-4, "bridge Unit.setAttackSpeed synced")

    Mode.finishMatch("defeat")
    eq(#w.errors, 0, w.errors[1])
end

do
    local world = makeWorld({ 0 })
    world.load("modules.main").start()
    local mode = world.load("modes.astral_spire")
    local skills = world.load("modules.spire_skills")
    local entity = world.load("core.entity")
    local draft = world.load("systems.draft_system")
    local balance = world.load("config.spire_balance_cfg")
    assert(mode.beginClimb())
    local state = mode.getState()
    local hero = entity.getHero(0)
    assert(skills.hasFlag(hero, "evo_sword_qi"))
    local skill = skills.getState(hero)
    local originalMana = skill.maxMana
    assert(mode.buyOrUpgradeEquip(0, "arcane_staff"))
    eq(skill.maxMana, originalMana + 35, "staff mana included")
    local pack = state.roomEnemies
    assert(skills.cast(hero, "q", { tx = pack[2].x, ty = pack[2].y }))
    eq(state.playerKills[0], 8, "opening sword rain clears the first group")
    eq(skill.maxMana, originalMana + 35 + balance.heroes.H008.perLevel.mp, "staff persists across level")
    local nextPack = mode.spawnHordeWave(22)
    for _, enemy in ipairs(nextPack) do world.killUnit(enemy, hero) end
    eq(skill.level, 6, "ultimate available at first evolution")
    local beforeCooldown = skill.cooldowns.q
    mode.stepSimulation(0.5)
    eq(skill.cooldowns.q, math.max(0, beforeCooldown - 3.5), "three milestone refunds")
    eq(state.resonance[0].best, 30, "best streak recorded")
    local choices = draft.getPending(0)
    local fusion
    for index, card in ipairs(choices) do if card.fusion then fusion = index end end
    assert(fusion and not draft.reroll(0), "fusion available without dice")
    local acquired = balance.heroes[choices[fusion].heroId].evoPassive.procKey
    assert(draft.pick(0, fusion))
    eq(entity.getHero(0), hero, "fusion retains hero")
    assert(skills.hasFlag(hero, acquired) and skills.hasFlag(hero, "evo_sword_qi"))
    assert(not mode.fusePassive(0, choices[fusion].heroId), "no duplicate fusion")
    mode.stepSimulation(5)
    eq(state.resonance[0].kills, 0, "streak expires")
    eq(state.resonance[0].best, 30, "record persists")
    eq(#world.errors, 0, world.errors[1])
end

do
    local world = makeWorld({ 0, 1 })
    world.load("modules.main").start()
    local mode = world.load("modes.astral_spire")
    local draft = world.load("systems.draft_system")
    local relics = world.load("systems.relic_system")
    local entity = world.load("core.entity")
    local equipment = world.load("modules.spire_equip")
    local skills = world.load("modules.spire_skills")
    assert(mode.beginClimb())
    local state = mode.getState()
    local hero = entity.getHero(0)
    mode.spawnHordeWave(200)
    state.eliteTimer, state.spawnTimer = 42, 3
    mode.stepSimulation(0.5)
    assert(#state.eliteRecords == 0 and state.eliteTimer >= 42, "full arena keeps elite pending")
    world.killUnit(state.roomEnemies[1], hero)
    state.spawnTimer = 3
    mode.stepSimulation(0.5)
    assert(#state.eliteRecords == 1 and state.eliteTimer == 0, "one opening reserved for elite")
    state.evoKills[0] = 29
    world.killUnit(state.eliteRecords[1].unit, hero)
    mode.stepSimulation(0.5)
    assert(draft.getPending(0)[1].heroId and #state.relicQueue[0] == 1, "evolution first, treasure queued")
    assert(not draft.getPending(1)[1].heroId and not draft.skip(1), "partner receives independent treasure")
    assert(draft.skip(0))
    mode.stepSimulation(0.5)
    assert(draft.pick(0, 1))
    eq(relics.count(0), 1, "elite reward delivered")
    eq(relics.count(1), 0, "independent choices")
    state.stardust[0] = 12000
    assert(not mode.buyOrUpgradeEquip(0, "forge"), "forge locked before max equipment")
    for _, slot in ipairs(equipment.SLOTS) do equipment.setLevel(0, slot, 10) end
    assert(mode.buyOrUpgradeEquip(0, "forge"))
    assert(not mode.buyOrUpgradeEquip(0, "forge"), "no double purchase")
    eq(state.stardust[0], 7000, "one forge payment")
    assert(draft.pick(0, 1))
    skills.syncLevelTo(hero, 15)
    skills.getState(hero).exp = 4999
    world.killUnit(state.roomEnemies[1], hero)
    eq(state.mastery[0], 1, "overflow XP converted")
    state.elapsedSec = 299.5
    mode.stepSimulation(0.5)
    local firstBoss = state.activeBoss
    state.elapsedSec = 599.5
    mode.stepSimulation(0.5)
    eq(state.activeBoss, firstBoss, "live boss cannot be overwritten")
    local waiting = draft.getPending(0)
    assert(waiting and waiting[1].flag, "pending tactical choice before boss kill")
    world.killUnit(firstBoss, hero)
    eq(draft.getPending(0), waiting, "boss reward must wait for existing draft")
    assert(draft.pick(0, 1))
    mode.stepSimulation(0.5)
    assert(state.activeBoss ~= firstBoss and state.bossesSpawned == 2)
    for _, card in ipairs(draft.getPending(0)) do assert(card.id:match("^r_dual_")) end
    assert(draft.pick(0, 1))
    eq(relics.count(0), 3, "boss awards dual relic")
    eq(#world.errors, 0, world.errors[1])
end

do
    local world = makeWorld({ 0 })
    local watched = {}
    world.B.onUnitDamaged = function(unit, handler)
        watched[unit] = handler
        return function() watched[unit] = nil end
    end
    world.load("modules.main").start()
    local mode = world.load("modes.astral_spire")
    local skills = world.load("modules.spire_skills")
    local entity = world.load("core.entity")
    local balance = world.load("config.spire_balance_cfg")
    local resonance = world.load("modules.spire_resonance")
    mode.configureLobby({ heroId = "H007", aiEnabled = false })
    assert(mode.beginClimb())
    local state = mode.getState()
    local hero = entity.getHero(0)
    local record = state.resonance[0]
    for _, heroId in ipairs(balance.heroOrder) do
        if heroId ~= "H007" then assert(mode.fusePassive(0, heroId)) end
        assert(skills.hasFlag(hero, balance.heroes[heroId].evoPassive.procKey))
    end
    for _, enemy in ipairs(state.roomEnemies) do enemy.hp, enemy.maxHp = 100000, 100000 end
    local target = state.roomEnemies[1]
    hero.hp = 100
    world.B.Random = { int = function(_, upper) return upper end }
    for index = 1, 2 do
        watched[target](100, hero, target)
        target.hp = target.hp - 100
    end
    assert(hero.hp > 100 and #record.pending == 0, "native leech before third hit")
    local stats = world.load("modules.spire_coop").getStats(0)
    eq(stats.crits, 0, "normal hits only")
    world.B.Random.int = function(lower) return lower end
    watched[target](100, hero, target)
    eq(stats.crits, 1, "native critical bonus counted once")
    eq(#record.pending, 3, "third hit queues cleave, arrows and sword rain")
    eq(record.pending[1].amount, 165, "cleave uses raw attack without squaring critical bonus")
    local nextEnemy = state.roomEnemies[2]
    world.killUnit(target, hero)
    assert(not watched[target], "enemy watcher released")
    eq(#record.pending, 4, "kill queues explosion")
    for index = 1, 3 do
        resonance.cast(record, {unit = hero, slot = "q", tx = target.x, ty = target.y})
    end
    eq(#record.pending, 14, "sword, refraction, tide on cast and seal every third cast")
    mode.stepSimulation(0.5)
    assert(nextEnemy.hp < nextEnemy.maxHp and #record.pending == 0, "effects hit surviving neighbours")
    assert(world.load("core.buff_manager").get(nextEnemy, "resonance_tide"))
    skills.tick(8)
    assert(skills.getState(hero).shield > 0, "inherited automatic shield")
    eq(#world.errors, 0, world.errors[1])
end

for _, heroId in ipairs({ "H001", "H004", "H005", "H007", "H008", "H009", "H010", "H011", "H012" }) do
    local world = makeWorld({ 0 })
    world.load("modules.main").start()
    local mode = world.load("modes.astral_spire")
    local skills = world.load("modules.spire_skills")
    local entity = world.load("core.entity")
    local state = mode.getState()
    mode.configureLobby({ heroId = heroId })
    assert(mode.beginClimb())
    local hero = entity.getHero(0)
    world.load("modules.spire_ai_partner").step = noop
    assert(skills.cast(hero, "q", { tx = hero.x, ty = hero.y + 400 }))
    mode.stepSimulation(0.5)
    eq(state.playerKills[0], 8, heroId .. " opening with no purchases")
    assert(skills.isUnlocked(hero, "w"))
    mode.stepSimulation(2)
    local left = state.roomEnemies[1]
    assert(left.x < hero.x and left.x > hero.x - 700 and left.hp < 200, "first flank in reach")
    world.killUnit(left, hero)
    mode.stepSimulation(2.5)
    local right = state.roomEnemies[#state.roomEnemies]
    assert(right.x > hero.x and right.x < hero.x + 700, "second flank on the right")
    world.killUnit(right, hero)
    eq(state.resonance[0].kills, 10, "opening can chain into both flanks")
    eq(#world.errors, 0, world.errors[1])
end

-- 正常潮、精英与首领都避开圣泉、英雄、场景阻挡，并均匀覆盖内外场。
local function distributionSample()
    local w = makeWorld({ 0, 1 })
    w.load("modules.main").start()
    local mode = w.load("modes.astral_spire")
    assert(mode.beginClimb())
    local room = w.load("config.spire_rooms_cfg").byId.arena_main
    local hero = w.load("core.entity").getHero(1)
    hero.x, hero.y = 1500, -1550
    local mobs, elite = mode.spawnHordeWave(36, true)
    assert(elite and #mobs == 37)
    mobs[#mobs+1] = assert(mode.spawnScheduledBoss(1))
    local quadrants, cells, seq = {0,0,0,0}, {}, {}
    local inner, outer = 0, 0
    for i, u in ipairs(mobs) do
        local x, y = u.x, u.y
        local q = 1 + (x < 0 and 1 or 0) + (y < 0 and 2 or 0)
        quadrants[q] = quadrants[q] + 1
        local key = math.floor(x/600) .. "/" .. math.floor(y/600)
        assert(not cells[key], "new cells before returning to old cells")
        cells[key] = true
        local d = math.max(math.abs(x),math.abs(y))
        assert(d <= 2280 and (x-hero.x)^2 + (y-hero.y)^2 >= 480^2)
        if d < 1200 then inner = inner+1 elseif d > 1800 then outer = outer+1 end
        for _, f in ipairs(room.fountains) do assert((x-f.x)^2 + (y-f.y)^2 >= 440^2) end
        for _, p in ipairs(room.diagonalProps) do
            assert((math.abs(x)-p)^2 + (math.abs(y)-p)^2 >= 192^2)
        end
        seq[i] = x .. "," .. y
    end
    assert(inner >= 6 and outer >= 12)
    for _, n in ipairs(quadrants) do assert(n >= 8 and n <= 11) end
    return table.concat(seq, "|")
end
eq(distributionSample(), distributionSample(), "deterministic multiplayer spawn positions")

print("PASS  astral_spire full gameplay & edge-case spec (20 suites)")
