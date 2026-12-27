--- War3 1.27a / KKWE Live-Lua Damage Sandbox
--- Executes real Astral Spire Lua modules inside an isolated Bridge mock,
--- drives deterministic virtual timers, injects read-only EventBus damage spies,
--- and serves JSON-line RPC over stdin/stdout (Lua 5.3.6 & 5.5 compatible).

local SCRIPT_DIR = (arg and arg[0] or "tools/damage_calc/lua_damage_sandbox.lua"):match("^(.*[/\\])") or ""
package.path = SCRIPT_DIR .. "?.lua;tools/ui_studio/?.lua;scripts/?.lua;scripts/?/init.lua;" .. package.path

local json = require "json_codec"

local function copyShallow(t)
    local out = {}
    if type(t) == "table" then
        for k, v in pairs(t) do
            out[k] = v
        end
    end
    return out
end

local function makeWorld(critMode)
    local w = {
        modules = {},
        deaths = {},
        leaves = {},
        chats = {},
        damagedWatchers = {},
        errors = {},
        sync = {},
        timers = {},
        afterTimers = {},
        nextHid = 100,
        now = 0.0,
        critMode = critMode or "no_crit",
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

    -- Stub UI layer so Mode.start() runs purely headless combat/damage logic
    local function noop() end
    w.modules["ui.spire_ui"] = {
        init = noop,
        refresh = noop,
        onBossSpawned = noop,
        onRoomStateChanged = noop,
        showToast = noop,
        setVisible = noop,
    }

    local users = { 0 }
    local serverStore = {}

    local function fireUnitDamaged(target, amount, source)
        local list = w.damagedWatchers[target]
        if not list then
            return
        end
        local snap = {}
        for i = 1, #list do
            snap[i] = list[i]
        end
        for i = 1, #snap do
            if type(snap[i]) == "function" then
                snap[i](amount, source, target)
            end
        end
    end

    w.modules["bridge.engine_bridge"] = {
        DEBUG_MODE = false,
        Log = {
            info = noop,
            warn = noop,
            error = function(m) w.errors[#w.errors + 1] = tostring(m) end,
        },
        Util = {
            safePairs = pairs,
            s2id = function(s) return s end,
            colorText = function(_, s) return s end,
        },
        Random = {
            int = function(lo, hi)
                if w.critMode == "crit" then
                    return lo
                end
                return hi
            end,
        },
        Player = {
            get = function(i) return i end,
            idOf = function(p) return p end,
            owner = function(u) return u and u.owner or 0 end,
            activeUsers = function() return users end,
            localPlayer = function() return 0 end,
            setAlliance = noop,
            msg = noop,
            broadcast = noop,
            finishGame = noop,
            setGold = noop,
            getGold = function() return 0 end,
        },
        onUnitDamaged = function(u, fn)
            local list = w.damagedWatchers[u]
            if not list then
                list = {}
                w.damagedWatchers[u] = list
            end
            list[#list + 1] = fn
            return function()
                for i = #list, 1, -1 do
                    if list[i] == fn then
                        table.remove(list, i)
                        break
                    end
                end
            end
        end,
        Unit = {
            create = function(p, id, x, y, facing)
                w.nextHid = w.nextHid + 1
                return {
                    hid = w.nextHid,
                    owner = p,
                    id = id,
                    hp = 500,
                    maxHp = 500,
                    mana = 300,
                    maxMana = 300,
                    dmg = 30,
                    armor = 0,
                    spd = 300,
                    x = x or 0,
                    y = y or 0,
                    facing = facing or 0,
                    str = 18,
                    agi = 18,
                    int = 18,
                    level = 1,
                    abilities = {},
                    paused = false,
                }
            end,
            remove = function(u)
                if u then
                    u.hp = 0
                    u.removed = true
                end
            end,
            handleId = function(u) return u and u.hid or 0 end,
            typeId = function(u) return (u and not u.removed and u.id) and 1 or 0 end,
            isPaused = function(u) return u ~= nil and u.paused == true end,
            setPaused = function(u, flag) if u then u.paused = (flag == true) end end,
            isHero = function(u) return u ~= nil and type(u.id) == "string" and u.id:match("^%u") ~= nil end,
            isAlive = function(u) return u ~= nil and not u.removed and (u.hp or 0) > 0 end,
            isEnemy = function(u, p) return u ~= nil and u.owner ~= p end,
            isStructure = function(u) return u ~= nil and u.isStructure == true end,
            getXY = function(u) return u and (u.x or 0) or 0, u and (u.y or 0) or 0 end,
            setXY = function(u, x, y) if u then u.x = x; u.y = y end end,
            setXYKeepOrder = function(u, x, y) if u then u.x = x; u.y = y end end,
            getHp = function(u) return u and u.hp or 0 end,
            getMaxHp = function(u) return u and u.maxHp or 0 end,
            setHp = function(u, hp) if u then u.hp = hp end end,
            setMaxHp = function(u, mh, fill)
                if u then
                    u.maxHp = mh
                    if fill then u.hp = mh end
                end
            end,
            getMana = function(u) return u and u.mana or 0 end,
            getMaxMana = function(u) return u and u.maxMana or 0 end,
            setMana = function(u, mp) if u then u.mana = mp end end,
            setMaxMana = function(u, mm, fill)
                if u then
                    u.maxMana = mm
                    if fill then u.mana = mm end
                end
            end,
            reviveHero = function(u, x, y)
                if u then
                    u.x = x or u.x
                    u.y = y or u.y
                    u.hp = math.max(1, math.floor((u.maxHp or 500) * 0.5))
                end
            end,
            getState = function(u) return u and u.dmg or 0 end,
            baseDamageState = function() return 0 end,
            setBaseDamage = function(u, d) if u then u.dmg = d end end,
            getArmor = function(u) return u and u.armor or 0 end,
            setArmor = function(u, a) if u then u.armor = a end end,
            getAttackInterval = function(u) return u and u.atkInterval or 1.50 end,
            setAttackInterval = function(u, iv) if u then u.atkInterval = iv end end,
            getAttackSpeed = function(u) return u and u.atkSpeed or 0 end,
            setAttackSpeed = function(u, sp) if u then u.atkSpeed = sp end end,
            unlockAttackSpeedLimit = noop,
            getMoveSpeed = function(u) return u and u.spd or 300 end,
            setMoveSpeed = function(u, s) if u then u.spd = s end end,
            addAbility = function(u, abil) if u then u.abilities[abil] = true end end,
            removeAbility = function(u, abil) if u then u.abilities[abil] = nil end end,
            resetAbilityCooldown = noop,
            removeGuardPosition = noop,
            issueAttackMove = noop,
            issueAttackTarget = noop,
            enableFly = noop,
            setFlyHeight = noop,
            getFacing = function(u) return u and u.facing or 0 end,
            setFacing = function(u, deg) if u then u.facing = deg end end,
            setAnimation = noop,
            setScale = noop,
            setVertexColor = noop,
            heal = function(u, amt)
                if u and (u.hp or 0) > 0 and (amt or 0) > 0 then
                    u.hp = math.min(u.maxHp or u.hp, u.hp + amt)
                end
            end,
            enumInRange = function(cx, cy, radius, filter)
                local out = {}
                if w.units ~= nil then
                    local r2 = radius * radius
                    for i = 1, #w.units do
                        local u = w.units[i]
                        local dx = (u.x or 0) - cx
                        local dy = (u.y or 0) - cy
                        if dx * dx + dy * dy <= r2 and (filter == nil or filter(u)) then
                            out[#out + 1] = u
                        end
                    end
                end
                return out
            end,
            damage = function(src, tgt, amt, isMagic)
                if not tgt or tgt.removed or (tgt.hp or 0) <= 0 or (amt or 0) <= 0 then
                    return false
                end
                fireUnitDamaged(tgt, amt, src)
                local Balance = w.modules["config.spire_balance_cfg"]
                local mit = Balance and Balance.armorMitigation(tgt.armor or 0) or 1.0
                local actual = amt * mit
                tgt.hp = math.max(0, tgt.hp - actual)
                if tgt.hp <= 0 then
                    for i = 1, #w.deaths do
                        w.deaths[i](tgt, src)
                    end
                end
                return true
            end,
            damageTrue = function(src, tgt, amt)
                if not tgt or tgt.removed or (tgt.hp or 0) <= 0 or (amt or 0) <= 0 then
                    return false
                end
                fireUnitDamaged(tgt, amt, src)
                tgt.hp = math.max(0, tgt.hp - amt)
                if tgt.hp <= 0 then
                    for i = 1, #w.deaths do
                        w.deaths[i](tgt, src)
                    end
                end
                return true
            end,
        },
        Hero = {
            getAttr = function(u, k) return u and u[k] or 10 end,
            setAttr = function(u, k, v) if u then u[k] = v end end,
            getStr = function(u) return u and u.str or 10 end,
            getAgi = function(u) return u and u.agi or 10 end,
            getInt = function(u) return u and u.int or 10 end,
            setStr = function(u, v) if u then u.str = v end end,
            setAgi = function(u, v) if u then u.agi = v end end,
            setInt = function(u, v) if u then u.int = v end end,
            getLevel = function(u) return u and u.level or 1 end,
            setLevel = function(u, lv) if u then u.level = lv end end,
        },
        Archive = {
            isServerAvailable = function() return false end,
            loadServer = function(p, k) return serverStore[tostring(p) .. ":" .. k] or "" end,
            saveServer = function(p, k, v) serverStore[tostring(p) .. ":" .. k] = v; return true end,
            reportStat = noop,
            isLocalFallbackAllowed = function() return true end,
            loadLocalFile = function() return nil end,
            saveLocalFile = function() return true end,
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
            getTerrainZ = function() return 0 end,
            create = function(path, x, y, opts)
                return { path = path, x = x, y = y, opts = opts, alive = true }
            end,
            move = noop,
            setTransform = noop,
            timed = noop,
            burst = noop,
            attach = function(path, target, pt)
                return { path = path, target = target, pt = pt, alive = true }
            end,
            destroy = function(fx) if fx then fx.alive = false end end,
            floatText = noop,
            addAt = function() return {} end,
        },
        Timer = {
            every = function(dt, fn)
                local h = { dt = dt, nextAt = w.now + dt, fn = fn, cancelled = false }
                h.cancel = function() h.cancelled = true end
                w.timers[#w.timers + 1] = h
                return h
            end,
            after = function(dt, fn)
                local h = { dt = dt, fireAt = w.now + dt, fn = fn, cancelled = false, fired = false }
                h.cancel = function() h.cancelled = true end
                w.afterTimers[#w.afterTimers + 1] = h
                return h
            end,
        },
    }

    local origCreate = w.modules["bridge.engine_bridge"].Unit.create
    w.units = {}
    w.modules["bridge.engine_bridge"].Unit.create = function(p, id, x, y, facing)
        local u = origCreate(p, id, x, y, facing)
        w.units[#w.units + 1] = u
        return u
    end

    w.B = w.modules["bridge.engine_bridge"]

    function w.advanceTime(totalSec, stepDt)
        local step = stepDt or 0.01
        local steps = math.max(0, math.floor(totalSec / step + 0.5))
        for _ = 1, steps do
            w.now = w.now + step
            -- Snapshot timers list because callbacks may schedule new timers
            local afterSnap = {}
            for i = 1, #w.afterTimers do
                afterSnap[i] = w.afterTimers[i]
            end
            for i = 1, #afterSnap do
                local h = afterSnap[i]
                if not h.cancelled and not h.fired and w.now + 1e-6 >= h.fireAt then
                    h.fired = true
                    local ok, err = pcall(h.fn)
                    if not ok then
                        w.errors[#w.errors + 1] = "afterTimer: " .. tostring(err)
                    end
                end
            end

            local everySnap = {}
            for i = 1, #w.timers do
                everySnap[i] = w.timers[i]
            end
            for i = 1, #everySnap do
                local h = everySnap[i]
                while not h.cancelled and w.now + 1e-6 >= h.nextAt do
                    h.nextAt = h.nextAt + h.dt
                    local ok, res = pcall(h.fn)
                    if not ok then
                        w.errors[#w.errors + 1] = "everyTimer: " .. tostring(res)
                        h.cancelled = true
                    elseif res == false then
                        h.cancelled = true
                    end
                end
            end
        end
    end

    return w
end

local function buildCatalog()
    local w = makeWorld("no_crit")
    local Balance = w.load("config.spire_balance_cfg")
    local Content = w.load("config.spire_content_cfg")
    local MetaCfg = w.load("config.meta_cfg")
    local Elements = w.load("core.element_system")

    local floors = {}
    for f = 1, 25 do
        local row1 = Balance.getFloorStats(f, 1, 1, true)
        floors[#floors + 1] = row1
    end

    local blessings = {}
    for i = 1, #Content.blessings do
        local b = Content.blessings[i]
        blessings[i] = {
            id = b.id,
            hero = b.hero,
            pool = b.pool,
            title = b.title,
            rarity = b.rarity,
            flag = b.flag,
            grantSkillPoint = b.grantSkillPoint,
            attrs = b.attrs or json.object({}),
            desc = b.desc,
        }
    end

    local relics = {}
    for i = 1, #Content.relics do
        local r = Content.relics[i]
        relics[i] = {
            id = r.id,
            name = r.name,
            tags = r.tags,
            rarity = r.rarity,
            attrs = r.attrs or json.object({}),
            desc = r.desc,
        }
    end

    local heroList, heroes = {}, {}
    for i = 1, #Balance.skillHeroOrder do
        local hid = Balance.skillHeroOrder[i]
        local h = Balance.heroes[hid]
        heroes[hid] = h
        heroList[#heroList + 1] = h
    end

    return {
        attrCaps = Balance.attrCaps,
        combat = Balance.combat,
        skillProgression = {
            maxHeroLevel = Balance.skillProgression.maxHeroLevel,
            unlockLevels = Balance.skillProgression.unlockLevels,
            maxSkillLevels = Balance.skillProgression.maxSkillLevels,
            basicMultipliers = Balance.skillProgression.basicMultipliers,
            ultMultipliers = Balance.skillProgression.ultMultipliers,
        },
        heroOrder = Balance.skillHeroOrder,
        heroes = heroes,
        heroList = heroList,
        equipTiers = Balance.equipTiers,
        equipSlotStats = Balance.equipSlotStats,
        equipTemplates = Content.equipTemplates,
        synergyOrder = Content.synergyOrder,
        synergies = Content.synergies,
        relics = relics,
        blessings = blessings,
        difficulties = Balance.difficulties,
        partyScales = {
            solo_no_ai = Balance.getPartyScale(1, false),
            solo_ai = Balance.getPartyScale(1, true),
            p2 = Balance.getPartyScale(2, false),
            p3 = Balance.getPartyScale(3, false),
            p4 = Balance.getPartyScale(4, false),
        },
        floors = floors,
        meta = {
            maxClears = MetaCfg.maxClears,
            allStatsPerClear = MetaCfg.allStatsPerClear,
            talentHpMax = 10,
            talentHpPerLv = 35,
        },
        elements = Elements.ELEMENTS,
        reactions = Elements.REACTIONS,
    }
end

local function simulateSingle(req, critMode)
    local w = makeWorld(critMode)
    local Balance = w.load("config.spire_balance_cfg")
    local Content = w.load("config.spire_content_cfg")
    local MetaCfg = w.load("config.meta_cfg")
    local Mode = w.load("modes.astral_spire")
    local Entity = w.load("core.entity")
    local EventBus = w.load("core.event_bus")
    local AttrManager = w.load("core.attr_manager")
    local BuffManager = w.load("core.buff_manager")
    local Damage = w.load("core.damage_pipeline")
    local Elements = w.load("core.element_system")
    local SpireSkills = w.load("modules.spire_skills")
    local SpireEquip = w.load("modules.spire_equip")
    local SpireSynergy = w.load("modules.spire_synergy")
    local AIPartner = w.load("modules.spire_ai_partner")
    local BossAI = w.load("modules.spire_boss_ai")

    Mode.start()
    local stMode = Mode.getState()

    local heroId = req.heroId or "H008"
    local hcfg = assert(Balance.heroes[heroId], "unknown heroId: " .. tostring(heroId))
    assert(not hcfg.reservedSkills, "reserved hero skills: " .. heroId)
    local isAI = (req.isAI == true)
    local level = math.max(1, math.min(15, math.floor(tonumber(req.level) or 1)))
    local slot = req.slot or "q"
    local pid = isAI and 1 or 0

    local targetCfg = req.target or {}
    local floorNum = math.max(1, math.floor(tonumber(targetCfg.floor) or 1))
    local diffLv = math.max(1, math.min(4, math.floor(tonumber(targetCfg.difficulty) or 1)))
    local humanCount = math.max(1, math.min(4, math.floor(tonumber(targetCfg.humanCount) or 1)))
    local hasAI = (targetCfg.hasAI ~= false)
    local fstats = Balance.getFloorStats(floorNum, diffLv, humanCount, hasAI)

    stMode.floor = floorNum
    stMode.difficulty = diffLv

    -- Create hero (human or AI partner)
    local hero
    local attrKey
    if isAI then
        local aiRec = AIPartner.spawn(0, heroId, 0, 0)
        if aiRec and aiRec.timer and aiRec.timer.cancel then
            aiRec.timer.cancel()
        end
        hero = aiRec.unit
        attrKey = hero
        -- Watch party defense like astral_spire.beginClimb
        local CombatNative = w.load("core.combat_native")
        CombatNative.watchUnit(hero, function(amount, source, target)
            local net = SpireSkills.absorbDamage(target, amount)
            local absorbed = math.max(0, amount - net)
            if absorbed > 0 then
                CombatNative.applyDamageAbsorption(target, amount, absorbed, false)
            end
        end)
    else
        local HeroRegistry = w.load("systems.hero_registry")
        hero = HeroRegistry.spawnHero(w.B.Player.get(pid), {
            id = heroId,
            x = 0,
            y = 0,
            useDefaultApplier = false,
        })
        SpireSkills.registerUnit(hero, { heroId = heroId, pid = pid, isAI = false, attrKey = pid })
        SpireEquip.initPlayer(pid, hcfg.primary)
        SpireSynergy.resetRoomState(pid)
        attrKey = pid
        local CombatNative = w.load("core.combat_native")
        CombatNative.watchUnit(hero, function(amount, source, target)
            local net = SpireSkills.absorbDamage(target, amount)
            local absorbed = math.max(0, amount - net)
            local curHp = w.B.Unit.getHp(target) or 0
            local preventLethal = false
            if (curHp - net) <= 0.5 and SpireSynergy.tryCheatDeath(pid, target) then
                preventLethal = true
            end
            if absorbed > 0 or preventLethal then
                CombatNative.applyDamageAbsorption(target, amount, absorbed, preventLethal)
            end
        end)
    end

    -- Apply Meta progression
    local metaCfg = req.meta or {}
    local clears = math.max(0, math.min(MetaCfg.maxClears or 50, math.floor(tonumber(metaCfg.clears) or 0)))
    local talentHpLv = math.max(0, math.min(10, math.floor(tonumber(metaCfg.talentHpLv) or 0)))
    if not isAI and (clears > 0 or talentHpLv > 0) then
        local bonus = MetaCfg.computeBonus({ clears = clears, talentHpLv = talentHpLv })
        AttrManager.setSource(attrKey, MetaCfg.attrSourceKey or "meta_progression", bonus)
    end

    -- Apply Equipment (legacy 4-slot tier model，与 formula_engine.py 的 equipSlotStats 同源)
    if not isAI then
        local equipCfg = req.equip or {}
        local defaultTier = tonumber(req.equipTier) or 0
        local slotStatsCfg = Balance.equipSlotStats or {}
        local equipSrc = {}
        local equipSlots = { "weapon", "armor", "trinket", "boots" }
        for i = 1, #equipSlots do
            local eqSlot = equipSlots[i]
            local tier = tonumber(equipCfg[eqSlot]) or defaultTier
            local tierMap = slotStatsCfg[eqSlot]
            local raw = tierMap and tierMap[tier]
            if tier and tier >= 1 and tier <= 5 and raw then
                for k, v in pairs(raw) do
                    local dst = (k == "primary") and hcfg.primary or k
                    equipSrc[dst] = (equipSrc[dst] or 0) + v
                end
            end
        end
        AttrManager.setSource(attrKey, "spire_equip", equipSrc)
    end

    -- Apply Relics (which also calculates 2/4/6 Synergy tiers)
    if not isAI and type(req.relics) == "table" then
        for i = 1, #req.relics do
            SpireSynergy.grantRelic(pid, req.relics[i])
        end
    end

    -- Apply Blessings
    local blessingById = {}
    for i = 1, #Content.blessings do
        blessingById[Content.blessings[i].id] = Content.blessings[i]
    end
    local mergedBlessAttrs = {}
    if type(req.blessings) == "table" then
        for i = 1, #req.blessings do
            local b = blessingById[req.blessings[i]]
            if b then
                if b.attrs then
                    for k, v in pairs(b.attrs) do
                        mergedBlessAttrs[k] = (mergedBlessAttrs[k] or 0) + v
                    end
                end
                if b.flag then
                    SpireSkills.setFlag(hero, b.flag)
                end
            end
        end
    end
    AttrManager.setSource(attrKey, "spire_blessings", mergedBlessAttrs)

    -- Sync hero level and skill levels
    SpireSkills.syncLevelTo(hero, level)
    local stHero = SpireSkills.getState(hero)
    local defaultSkillLv = 1
    if slot == "r" then
        defaultSkillLv = math.min(3, math.max(1, 1 + math.floor(math.max(0, level - 6) / 4)))
    else
        defaultSkillLv = math.min(5, math.max(1, 1 + math.floor((level - 1) / 3)))
    end
    local reqSkillLv = tonumber(req.skillLevel) or defaultSkillLv
    local maxSlotLv = (slot == "r") and 3 or 5
    local effSkillLv = math.max(1, math.min(maxSlotLv, math.floor(reqSkillLv)))
    if slot ~= "auto" and slot ~= "d" then
        stHero.skills[slot] = effSkillLv
    end
    if req.wLevel ~= nil then
        stHero.skills.w = math.max(0, math.min(5, math.floor(tonumber(req.wLevel))))
    end

    -- Apply hero state overrides (dragonForm, stacks, tokens, teamDmgAmp, heroHpPct)
    local hs = req.heroState or {}
    if heroId == "H007" and hs.windArrow == true then stHero.windArrows = 1 end
    if heroId == "H011" then
        stHero.lightSeal = (hs.seals or 0) >= 1
        stHero.dragonSeal = (hs.seals or 0) >= 2
    end
    if heroId == "H012" then
        stHero.swordForce = math.max(0, math.min(6, math.floor(tonumber(hs.swordForce) or 0)))
        stHero.mindRealm = hs.mindRealm == true
    end
    if heroId == "H005" and hs.dragonForm == true then
        stHero.dragonForm = true
    end
    if heroId == "H008" and hs.qiStacks ~= nil then
        stHero.qiStacks = math.max(0, math.floor(tonumber(hs.qiStacks) or 0))
    end
    if heroId == "H009" and hs.astralStacks ~= nil then
        local stk = math.max(0, math.min(4, math.floor(tonumber(hs.astralStacks) or 0)))
        stHero.astralStacks = stk
        if stk > 0 then
            AttrManager.setSource(attrKey, "spire_astral_passive", {
                spellAmp = stk * 6,
                spd = math.floor((Balance.heroes.H009.base.spd or 315) * 0.04 * stk),
            })
        end
    end
    if heroId == "H010" and hs.dafeiyuTokens ~= nil then
        local tok = math.max(0, math.min(4, math.floor(tonumber(hs.dafeiyuTokens) or 0)))
        stHero.dafeiyuTokens = tok
        if tok > 0 then
            AttrManager.setSource(attrKey, "spire_dafeiyu_passive", {
                spellAmp = tok * 5,
                cdr = tok * 3,
            })
        end
    end
    if hs.teamDmgAmp == true then
        stHero.teamDmgAmpRemain = 7.0
    end

    SpireSkills.syncHeroBaseStats(hero)
    local heroMaxHp = w.B.Unit.getMaxHp(hero) or 500
    local heroHpPct = tonumber(hs.heroHpPct)
    if heroHpPct ~= nil then
        heroHpPct = math.max(0.01, math.min(1.0, heroHpPct))
        w.B.Unit.setHp(hero, math.max(1, math.floor(heroMaxHp * heroHpPct)))
    end

    -- Snapshot pre-cast attributes & sources
    local preTotals = copyShallow(AttrManager.getTotal(attrKey) or {})
    local attrSources = {}
    local sourceNames = {
        "hero_level", "meta_progression", "spire_equip", "relics",
        "spire_synergy", "spire_blessings", "spire_astral_passive",
        "spire_dafeiyu_passive",
    }
    for i = 1, #sourceNames do
        local sk = sourceNames[i]
        local s = AttrManager.getSource(attrKey, sk)
        if s ~= nil then
            attrSources[sk] = copyShallow(s)
        end
    end

    -- Create target dummy & optional extra targets
    local targetKind = targetCfg.kind or "mob"
    local tx, ty = tonumber(targetCfg.x) or 260, tonumber(targetCfg.y) or 0
    local targetArmor = tonumber(targetCfg.armor)
    if targetArmor == nil then
        if targetKind == "boss" and fstats.boss then
            targetArmor = fstats.boss.armor
        else
            targetArmor = fstats.armor
        end
    end
    local realMaxHp = tonumber(targetCfg.hp)
    if realMaxHp == nil then
        if targetKind == "boss" and fstats.boss then
            realMaxHp = fstats.boss.hp
        elseif targetKind == "elite" then
            realMaxHp = math.floor(fstats.mobHp * fstats.eliteHpMult)
        else
            realMaxHp = fstats.mobHp
        end
    end
    local useRealHp = targetCfg.bossPhaseShield == true and targetKind == "boss"
        and fstats.boss and fstats.boss.phaseShieldPct ~= nil
    local simMaxHp = useRealHp and realMaxHp or 100000000
    local hpPct = math.max(0.01, math.min(1.0, tonumber(targetCfg.hpPct) or 1.0))

    local targetCount = math.max(1, math.min(10, math.floor(tonumber(targetCfg.targetCount) or 1)))
    local ePhys = tonumber(targetCfg.physRes)
    local eMag = tonumber(targetCfg.magRes)
    if ePhys == nil then
        if targetKind == "boss" and fstats.boss then
            ePhys = fstats.boss.physRes or 18
        elseif targetKind == "elite" then
            ePhys = math.floor((fstats.physRes or 4) * 1.25 + 3)
        else
            ePhys = fstats.physRes or 4
        end
    end
    if eMag == nil then
        if targetKind == "boss" and fstats.boss then
            eMag = fstats.boss.magRes or 15
        elseif targetKind == "elite" then
            eMag = math.min(50, (fstats.magRes or 3) + 5)
        else
            eMag = fstats.magRes or 3
        end
    end

    local enemiesList = {}
    for ti = 1, targetCount do
        local u = w.B.Unit.create(w.B.Player.get(12), "n001", tx + (ti - 1) * 18, ty, 270)
        u.armor = Balance.combat.useCustomResist and 0 or targetArmor
        w.B.Unit.setMaxHp(u, simMaxHp, true)
        w.B.Unit.setHp(u, math.max(1, math.floor(simMaxHp * hpPct)))
        local tags = { enemy = true }
        if targetKind == "boss" then
            tags.boss = true
        elseif targetKind == "elite" then
            tags.elite = true
        elseif targetKind == "pylon" then
            tags.pylon = true
        elseif targetKind == "boss_core" then
            tags.boss_core = true
        end
        Entity.register(u, { kind = targetKind, scope = "spire_f" .. tostring(floorNum), tags = tags })
        AttrManager.setSource(u, "enemy_base", { physRes = ePhys, magRes = eMag })
        enemiesList[#enemiesList + 1] = u
    end
    local primaryTarget = enemiesList[1]

    -- Attach native hit watcher matching astral_spire.lua watchEnemyNativeHit
    if slot == "auto" or targetCfg.bossPhaseShield == true then
        local CombatNative = w.load("core.combat_native")
        local Tactics = w.load("modules.spire_tactics")
        for ti = 1, #enemiesList do
            local eu = enemiesList[ti]
            CombatNative.watchUnit(eu, function(amount, source, target)
                if not amount or amount <= 0 then return end
                local finalDmg = amount * Tactics.mult(source, target) * SpireSkills.basicHitMultiplier(source)
                local isPhysCrit = false
                if source ~= nil and Entity.hasTag(source, "hero") then
                    local sSt = SpireSkills.getState(source)
                    local stats = sSt and AttrManager.getTotal(sSt.attrKey) or nil
                    if sSt and not sSt.isAI then
                        finalDmg = finalDmg * (targetKind == "elite" and Balance.combat.autoEliteMult or Balance.combat.autoMult)
                    end
                    if stats ~= nil then
                        local triggered, mult = Damage.rollPhysicalCrit(stats)
                        if triggered and mult > 1 then
                            isPhysCrit = true
                            finalDmg = finalDmg * mult
                        end
                    end
                end
                if Balance.combat.useCustomResist then
                    local enemyStats = Damage.getTargetStats(target)
                    if enemyStats ~= nil then
                        finalDmg = Damage.applyPhysicalResist(finalDmg, enemyStats.physRes)
                    end
                end
                if targetKind == "boss" then
                    finalDmg = Mode.applyBossDamageGuard(target, finalDmg)
                end
                local delta = finalDmg - amount
                if delta < -0.5 then
                    CombatNative.applyDamageAbsorption(target, amount, -delta, false)
                elseif delta >= 1 and w.B.Unit.isAlive(target) and source ~= nil then
                    Damage.fire({
                        source = source,
                        target = target,
                        amount = delta,
                        type = Damage.TYPE_TRUE,
                        fromNativeAttack = true,
                        silent = true,
                    })
                end
                w.autoAttackRecord = {
                    rawBeforeResist = amount,
                    finalAfterResist = finalDmg,
                    delta = delta,
                    isPhysCrit = isPhysCrit,
                }
            end)
        end
    end

    -- Apply target buffs / world states
    if targetCfg.attachedElement and targetCfg.attachedElement ~= "none" and targetCfg.attachedElement ~= "" then
        Elements.afterDamage(primaryTarget, targetCfg.attachedElement)
    end
    if targetCfg.hawkeVuln and tonumber(targetCfg.hawkeVuln) ~= 0 then
        local v = type(targetCfg.hawkeVuln) == "number" and targetCfg.hawkeVuln or 0.22
        BuffManager.apply(primaryTarget, { key = "hawke_vuln", duration = 20, data = { vulnPct = v } })
    end
    if targetCfg.warlordSunder and tonumber(targetCfg.warlordSunder) ~= 0 then
        local v = type(targetCfg.warlordSunder) == "number" and targetCfg.warlordSunder or 0.18
        BuffManager.apply(primaryTarget, { key = "warlord_sunder", duration = 20, data = { vulnPct = v } })
    end
    if targetCfg.dafeiyuMark and tonumber(targetCfg.dafeiyuMark) ~= 0 then
        local v = type(targetCfg.dafeiyuMark) == "number" and targetCfg.dafeiyuMark or 0.28
        BuffManager.apply(primaryTarget, { key = "dafeiyu_mark", duration = 20, data = { ampBonus = v } })
    end
    if targetCfg.dafeiyuVuln and tonumber(targetCfg.dafeiyuVuln) ~= 0 then
        local v = type(targetCfg.dafeiyuVuln) == "number" and targetCfg.dafeiyuVuln or 0.22
        BuffManager.apply(primaryTarget, { key = "dafeiyu_vuln", duration = 20, data = { vulnPct = v } })
    end
    if targetCfg.astralStarMark and tonumber(targetCfg.astralStarMark) ~= 0 then
        local v = type(targetCfg.astralStarMark) == "number" and targetCfg.astralStarMark or 0.28
        BuffManager.apply(primaryTarget, { key = "astral_star_mark", duration = 20, data = { beamBonus = v } })
    end
    if targetCfg.astralVuln and tonumber(targetCfg.astralVuln) ~= 0 then
        local v = type(targetCfg.astralVuln) == "number" and targetCfg.astralVuln or 0.20
        BuffManager.apply(primaryTarget, { key = "astral_vuln", duration = 20, data = { vulnPct = v } })
    end
    if targetCfg.eliteDemonCurse and tonumber(targetCfg.eliteDemonCurse) ~= 0 then
        local v = type(targetCfg.eliteDemonCurse) == "number" and targetCfg.eliteDemonCurse or 0.25
        BuffManager.apply(primaryTarget, { key = "elite_demon_curse", duration = 20, data = { vulnPct = v } })
    end
    if targetCfg.pylonAlive == true then
        local pylon = w.B.Unit.create(w.B.Player.get(12), "np01", 2500, 2500, 270)
        w.B.Unit.setMaxHp(pylon, 10000, true)
        Entity.register(pylon, { kind = "pylon", scope = "spire_f" .. tostring(floorNum), tags = { enemy = true, pylon = true } })
        stMode.mechanicState = { pylon = pylon }
    end
    if targetCfg.bossStagger == true then
        stMode.bossStaggerRemain = 5.0
    end
    if targetCfg.bossVuln == true then
        BossAI.start(primaryTarget, floorNum, { cx = 0, cy = 0, hx = 900, hy = 900 }, { 0 }, fstats)
        local bctx = BossAI.getActiveState()
        if bctx then
            bctx.staggerVulnRemain = 5.0
        end
    end
    if targetCfg.eliteShield and tonumber(targetCfg.eliteShield) > 0 then
        stMode.eliteRecords = {
            { unit = primaryTarget, shieldRemain = tonumber(targetCfg.eliteShield) },
        }
    end
    if useRealHp then
        -- Isolate the health lock and shield after the cores have been cleared.
        -- The guard requires the actual active boss, not merely the boss tag.
        stMode.activeBoss = primaryTarget
        stMode.activeBossCfg = fstats.boss
        stMode.bossCorePhase = true
        stMode.bossPhaseTriggered = false
        stMode.bossShieldRemain = 0
    end

    -- Aim the stationary sandbox at its primary dummy. Stage only the opener's
    -- state, so its mana use, damage, procs and cooldown do not pollute this cast.
    if heroId == "H007" or heroId == "H013" or heroId == "H014" or heroId == "H015" or heroId == "H016" or heroId == "H017" or heroId == "H018" or heroId == "H019" or heroId == "H020" then
        local bearing = math.atan(ty, tx)
        w.B.Unit.setFacing(hero, math.deg(bearing))
        if heroId == "H019" then
            local n = math.max(0, math.min(3, math.floor(tonumber(hs.starStacks) or 0)))
            if n > 0 then
                stHero.starMarks = { [primaryTarget] = { stacks = n, left = 6 } }
                stHero.starBest = n
            end
        end
        if hs.comboReady and slot == hcfg.combo.finisher then
            stHero.combo = { left = Balance.comboWindow, marks = { [primaryTarget] = true } }
            if heroId == "H020" then
                stHero.rainMirror = { x = -300*math.sin(bearing), y = 300*math.cos(bearing), left = 4 }
            elseif heroId == "H013" then
                local reach = hcfg.skills.w.castRange
                stHero.wing = { x = reach * math.cos(bearing), y = reach * math.sin(bearing) }
            elseif heroId == "H014" then
                stHero.lamp = { x = tx, y = ty }
            elseif heroId == "H017" then
                local d = math.min(hcfg.skills.q.castRange, math.sqrt(tx*tx + ty*ty))
                stHero.familiar = { x = d * math.cos(bearing), y = d * math.sin(bearing), left = Balance.comboWindow }
            end
        end
    end

    -- Inject read-only EventBus damage spies
    local hits = {}
    local activeCtxTrace = {}
    EventBus.on("ON_DAMAGE_PRE", function(ctx)
        if ctx and ctx.source == hero then
            activeCtxTrace[ctx] = {
                time = w.now,
                targetHid = w.B.Unit.handleId(ctx.target),
                isPrimaryTarget = (ctx.target == primaryTarget),
                preHookAmount = ctx.amount,
                damageType = ctx.damageType,
                element = ctx.element or "none",
                isSecondary = (ctx.isSecondary == true),
                isSkill = (ctx.isSkill == true),
                skipPipelineSpellAmp = (ctx.skipPipelineSpellAmp == true),
                fromNativeAttack = (ctx.fromNativeAttack == true),
            }
        end
    end, 999)

    EventBus.on("ON_DAMAGE_PRE", function(ctx)
        local tr = activeCtxTrace[ctx]
        if tr then
            tr.postPreHookAmount = ctx.amount
            tr.cancelled = (ctx.cancel == true)
        end
    end, -999)

    EventBus.on("ON_DAMAGE_POST", function(ctx)
        local tr = activeCtxTrace[ctx]
        if tr then
            tr.rawBeforeResist = ctx.rawBeforeResist or ctx.finalAmount or 0
            tr.physResApplied = ctx.physResApplied or 0
            tr.magResApplied = ctx.magResApplied or 0
            tr.finalAmount = ctx.finalAmount or 0
            tr.reactionMult = ctx.mult or 1.0
            tr.spellCritMult = ctx.spellCritMult
            tr.physCrit = (ctx.physCrit == true)
            local mit = (Balance.combat.useCustomResist or tr.damageType == "true") and 1.0 or Balance.armorMitigation(targetArmor)
            tr.postArmorModel = tr.finalAmount * mit
            hits[#hits + 1] = tr
            activeCtxTrace[ctx] = nil
        end
    end, -999)

    -- Execute cast or auto-attack
    local castOk, castRes, castCd = true, nil, nil
    if slot == "auto" then
        local dmg = tonumber(preTotals.dmg) or hcfg.base.dmg
        -- Note: AttrManager already applied dmgPct into totals.dmg!
        local rawAuto = math.max(1, math.floor(dmg + 0.5))
        w.B.Unit.damage(hero, primaryTarget, rawAuto, false)
        local rec = w.autoAttackRecord or { rawBeforeResist = rawAuto, finalAfterResist = rawAuto, delta = 0, isPhysCrit = false }
        local mit = Balance.combat.useCustomResist and 1.0 or Balance.armorMitigation(targetArmor)
        local extraFromFire = 0
        local hadDeltaHit = false
        for hi = 1, #hits do
            if hits[hi].fromNativeAttack then
                extraFromFire = extraFromFire + (hits[hi].finalAmount or 0)
                hadDeltaHit = true
            end
        end
        local basePortion = hadDeltaHit and rawAuto or rec.finalAfterResist
        local totalFinal = basePortion + extraFromFire
        local mergedHits = {}
        mergedHits[1] = {
            time = w.now,
            targetHid = w.B.Unit.handleId(primaryTarget),
            isPrimaryTarget = true,
            preHookAmount = rawAuto,
            postPreHookAmount = rawAuto,
            rawBeforeResist = rec.rawBeforeResist,
            physResApplied = ePhys,
            magResApplied = 0,
            finalAmount = totalFinal,
            damageType = "physical",
            element = "none",
            reactionMult = 1.0,
            spellCritMult = nil,
            physCrit = rec.isPhysCrit,
            isSecondary = false,
            isSkill = false,
            skipPipelineSpellAmp = true,
            fromNativeAttack = true,
            isNativeBase = true,
            postArmorModel = totalFinal * mit,
        }
        for hi = 1, #hits do
            if not hits[hi].fromNativeAttack then
                mergedHits[#mergedHits + 1] = hits[hi]
            end
        end
        hits = mergedHits
    else
        castOk, castRes = SpireSkills.cast(hero, slot, {
            tx = tx,
            ty = ty,
            enemies = enemiesList,
            allies = { hero },
        })
        if castOk then castCd = stHero.cooldowns[slot] end
        if castOk and heroId == "H020" then
            -- Isolate damage from the selected slot. Supply only the timed
            -- input, so the normal H020 clock and guard decide the outcome.
            if slot == "w" and hs.rainParry then
                w.B.Timer.after(.21, function() SpireSkills.absorbDamage(hero,100,"combat") end)
            elseif slot == "r" and hs.rainCatch then
                w.B.Timer.after(1.30, function()
                    stHero.skills.w = math.max(1, stHero.skills.w or 0)
                    assert(SpireSkills.cast(hero, "w", { enemies={}, allies={hero} }))
                end)
            end
        end
        local simDur = tonumber(req.simDuration) or 6.0
        if simDur > 0 then
            w.advanceTime(simDur, 0.01)
        end
    end

    -- Aggregate hits on primary target vs all targets
    local primaryTotal = 0
    local primaryMain = 0
    local primarySecondary = 0
    local primaryPostArmor = 0
    local allTotal = 0
    local primaryHits = {}
    for i = 1, #hits do
        local h = hits[i]
        allTotal = allTotal + (h.finalAmount or 0)
        if h.isPrimaryTarget then
            primaryHits[#primaryHits + 1] = h
            primaryTotal = primaryTotal + (h.finalAmount or 0)
            primaryPostArmor = primaryPostArmor + (h.postArmorModel or 0)
            if h.isSecondary then
                primarySecondary = primarySecondary + (h.finalAmount or 0)
            else
                primaryMain = primaryMain + (h.finalAmount or 0)
            end
        end
    end

    -- Hero derived metadata (CDR, effective CD, attack damage, defense EHP)
    local scfg = (slot ~= "auto") and hcfg.skills[slot] or nil
    local cdr = math.min(Balance.attrCaps.cdr or 50, math.max(0, preTotals.cdr or 0))
    local effCd = castCd or (scfg and math.max(0.8, (scfg.cd or 6.0) * (1.0 - cdr / 100.0)) or 0)
    local heroArmor = preTotals.armor or hcfg.base.armor
    local heroMit = Balance.armorMitigation(heroArmor)
    local dmgReduce = math.min(Balance.attrCaps.dmgReduce or 65, math.max(0, preTotals.dmgReduce or 0))
    local effectiveTakenMult = heroMit * (1.0 - dmgReduce / 100.0)
    local ehp = (preTotals.hp or heroMaxHp) / math.max(1e-6, effectiveTakenMult)
    local combatReadout = SpireSkills.getCombatReadout(hero) or {}

    local primaryAttrVal = preTotals[hcfg.primary] or 0
    local synCounts = isAI and { flame = 0, thunder = 0, frost = 0, blood = 0, arcane = 0 } or SpireSynergy.getCounts(pid)
    local synTiers = isAI and { flame = 0, thunder = 0, frost = 0, blood = 0, arcane = 0 } or SpireSynergy.getActiveTiers(pid)

    return {
        critMode = critMode,
        castOk = (castOk == true),
        castErr = (castOk ~= true) and tostring(castRes) or nil,
        attrSources = attrSources,
        totals = preTotals,
        synergyCounts = synCounts,
        synergyTiers = synTiers,
        heroDerived = {
            heroId = heroId,
            heroName = hcfg.name,
            isAI = isAI,
            level = level,
            primaryKey = hcfg.primary,
            primaryVal = primaryAttrVal,
            maxHp = heroMaxHp,
            armor = heroArmor,
            cdr = cdr,
            effectiveCd = effCd,
            skillLevel = effSkillLv,
            ehp = ehp,
            heroMit = heroMit,
            dmgReduce = dmgReduce,
            physRes = combatReadout.physRes or preTotals.physRes or 0,
            magRes = combatReadout.magRes or preTotals.magRes or 0,
            atkInterval = combatReadout.atkInterval or stHero.effectiveAtkInterval or hcfg.base.atkInterval or 1.50,
            aspd = combatReadout.aspd or 0,
            effectiveTakenMult = effectiveTakenMult,
            shieldAfterCast = stHero.shield or 0,
        },
        target = {
            kind = targetKind,
            floor = floorNum,
            difficulty = diffLv,
            armor = targetArmor,
            physRes = ePhys,
            magRes = eMag,
            armorMit = Balance.armorMitigation(targetArmor),
            realMaxHp = realMaxHp,
            hpAfter = primaryTarget.hp,
            bossPhaseTriggered = (stMode.bossPhaseTriggered == true),
            bossShieldRemain = stMode.bossShieldRemain or 0,
        },
        primaryMain = primaryMain,
        primarySecondary = primarySecondary,
        primaryTotal = primaryTotal,
        primaryPostArmor = primaryPostArmor,
        allTargetsTotal = allTotal,
        hitCount = #primaryHits,
        hits = primaryHits,
        allHitsCount = #hits,
        errors = w.errors,
    }
end

local function handleSimulate(req)
    local mode = req.critMode or "both"
    if mode == "no_crit" or mode == "crit" then
        local single = simulateSingle(req, mode)
        return {
            totals = single.totals,
            attrSources = single.attrSources,
            synergyCounts = single.synergyCounts,
            synergyTiers = single.synergyTiers,
            heroDerived = single.heroDerived,
            target = single.target,
            [mode == "no_crit" and "noCrit" or "crit"] = single,
            errors = single.errors,
        }
    end
    local noCrit = simulateSingle(req, "no_crit")
    local crit = simulateSingle(req, "crit")
    return {
        totals = noCrit.totals,
        attrSources = noCrit.attrSources,
        synergyCounts = noCrit.synergyCounts,
        synergyTiers = noCrit.synergyTiers,
        heroDerived = noCrit.heroDerived,
        target = noCrit.target,
        noCrit = noCrit,
        crit = crit,
        errors = (#noCrit.errors > 0) and noCrit.errors or crit.errors,
    }
end

local function dispatch(req)
    local action = req and req.action or ""
    if action == "ping" then
        return { ok = true, luaVersion = _VERSION }
    elseif action == "catalog" then
        return { ok = true, catalog = buildCatalog() }
    elseif action == "simulate" then
        return { ok = true, result = handleSimulate(req) }
    elseif action == "batch_simulate" then
        local items = req.items or {}
        local out = {}
        for i = 1, #items do
            out[i] = handleSimulate(items[i])
        end
        return { ok = true, results = out }
    end
    return { ok = false, error = "unknown action: " .. tostring(action) }
end

if arg and arg[1] == "--once" then
    local act = arg[2] or "catalog"
    local resp = dispatch({ action = act })
    io.write(json.encode(resp) .. "\n")
    io.flush()
    os.exit(0)
end

while true do
    local line = io.read("*l")
    if line == nil then
        break
    end
    if line:match("%S") then
        local okDec, req = pcall(json.decode, line)
        local resp
        if not okDec or type(req) ~= "table" then
            resp = { ok = false, error = "invalid json: " .. tostring(req) }
        else
            local okRun, res = pcall(dispatch, req)
            if okRun then
                resp = res
            else
                resp = { ok = false, error = tostring(res) }
            end
        end
        io.write(json.encode(resp) .. "\n")
        io.flush()
    end
end
