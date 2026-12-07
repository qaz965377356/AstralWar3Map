---[L3] 《碎渊高塔 / Astral Spire》肉鸽爬塔模式总装入口（AS1–AS8）
---自主模式入口 Mode.start()，基于 L1 core.procedure / core.entity / core.team / core.archive
---与 L2 systems.arena_spawner / draft_system / relic_system / meta_progression / element_plugin 组装。
local Bridge = require "bridge.engine_bridge"
local Entity = require "core.entity"
local Team = require "core.team"
local Procedure = require "core.procedure"
local Match = require "core.match_state"
local EventBus = require "core.event_bus"
local AttrManager = require "core.attr_manager"
local BuffManager = require "core.buff_manager"
local CombatNative = require "core.combat_native"
local Damage = require "core.damage_pipeline"
local UiSync = require "core.ui_sync"

local HeroRegistry = require "systems.hero_registry"
local Arena = require "systems.arena_spawner"
local Draft = require "systems.draft_system"
local Meta = require "systems.meta_progression"
local ElementPlugin = require "systems.element_plugin"

local Balance = require "config.spire_balance_cfg"
local RoomsCfg = require "config.spire_rooms_cfg"
local ContentCfg = require "config.spire_content_cfg"
local MetaCfg = require "config.meta_cfg"

local SpireSkills = require "modules.spire_skills"
local SpireEquip = require "modules.spire_equip"
local SpireSynergy = require "modules.spire_synergy"
local AIPartner = require "modules.spire_ai_partner"
local SpireWorld = require "modules.spire_world"
local Coop = require "modules.spire_coop"
local BossAI = require "modules.spire_boss_ai"
local SpireUI = require "ui.spire_ui"

local Mode = {}

local _state = nil
local _tickTimer = nil
local _rngSeed = 1337

local function detRand(maxVal)
    _rngSeed = (_rngSeed * 1103515245 + 12345) % 2147483648
    if maxVal and maxVal > 0 then
        return (_rngSeed % maxVal) + 1
    end
    return _rngSeed
end

local STARTER_RELIC_BY_SYNERGY = {
    flame   = "r_flame_1",
    thunder = "r_thunder_1",
    frost   = "r_frost_1",
    blood   = "r_blood_1",
    arcane  = "r_arcane_1",
}

local DEFAULT_SYNERGY_BY_HERO = {
    H001 = "blood",
    H004 = "frost",
    H005 = "flame",
    H007 = "thunder",
    H008 = "thunder",
    H009 = "arcane",
}

local function pickPreferredSynergy(pid)
    local counts = SpireSynergy.getCounts(pid)
    local bestSid = (_state and _state.starterSynergy and _state.starterSynergy[pid]) or "flame"
    local bestN = -1
    for i = 1, #ContentCfg.synergyOrder do
        local sid = ContentCfg.synergyOrder[i]
        local n = counts[sid] or 0
        if n > bestN then
            bestN = n
            bestSid = sid
        end
    end
    return bestSid
end

local function pickBiasedRelic(pid, usedMap, minRarity)
    local pref = pickPreferredSynergy(pid)
    local preferred = {}
    local fallback = {}
    for i = 1, #ContentCfg.relics do
        local r = ContentCfg.relics[i]
        if (not usedMap or not usedMap[r.id]) and (not minRarity or (r.rarity or 1) >= minRarity) then
            fallback[#fallback + 1] = r
            if r.tags then
                for ti = 1, #r.tags do
                    if r.tags[ti] == pref then
                        preferred[#preferred + 1] = r
                        break
                    end
                end
            end
        end
    end
    if #preferred > 0 and detRand(100) <= 65 then
        local pick = preferred[detRand(#preferred)]
        if usedMap then usedMap[pick.id] = true end
        return pick
    end
    if #fallback > 0 then
        local pick = fallback[detRand(#fallback)]
        if usedMap then usedMap[pick.id] = true end
        return pick
    end
    return ContentCfg.relics[detRand(#ContentCfg.relics)]
end

local function buildPlayerShopInventory(pid, floorNum)
    local inv = { relics = {}, equips = {} }
    local usedRelic = {}
    for i = 1, 3 do
        local r = (i <= 2) and pickBiasedRelic(pid, usedRelic, nil) or nil
        if r == nil then
            for _ = 1, 12 do
                local cand = ContentCfg.relics[detRand(#ContentCfg.relics)]
                if not usedRelic[cand.id] then
                    r = cand
                    usedRelic[cand.id] = true
                    break
                end
            end
        end
        r = r or ContentCfg.relics[((i - 1) % #ContentCfg.relics) + 1]
        inv.relics[i] = {
            id = r.id, name = r.name, desc = r.desc, rarity = r.rarity,
            icon = r.icon,
            price = Balance.shop.relicPriceByRarity[r.rarity] or 200,
            sold = false,
        }
    end
    local eqTier = SpireEquip.tierForFloor(floorNum, 1)
    local slot = SpireEquip.SLOTS[detRand(#SpireEquip.SLOTS)]
    local hcfg = Balance.heroes[(_state and _state.heroChoices[pid]) or Balance.defaultHeroId]
    local item = SpireEquip.generateItem(slot, eqTier, hcfg.primary)
    inv.equips[1] = { item = item, price = Balance.shop.equipPriceByTier[eqTier] or 180, sold = false }
    return inv
end

local function resetState(humanPids)
    _state = {
        humanPids = humanPids,
        leaderPid = humanPids[1] or 0,
        heroChoices = {},         -- pid -> heroId
        starterSynergy = {},      -- pid -> synergyId
        aiEnabled = (#humanPids == 1),
        aiHeroId = Balance.defaultAIPartnerId, -- 默认铁幕统帅·霍克 H004
        difficulty = 1,           -- N1..N4
        floor = 0,
        maxReachedFloor = 0,
        currentRoomId = "hub_hall",
        currentRoomKind = "hub",
        stardust = {},            -- pid -> gold
        reviveTokens = {},        -- pid -> count
        nextPortals = {},         -- { { kind, roomId, label }, ... }
        activePact = nil,         -- { floorsLeft, enemyAtkBonus, bonusGold, minRarity }
        bossPhaseTriggered = false,
        bossShieldRemain = 0,
        bossCorePhase = false,
        bossCores = {},
        bossStaggerRemain = 0,
        roomElapsed = 0,
        eliteBountyLimit = 35.0,
        elementalTarget = 6,
        elementalCount = 0,
        victoryCleared = false,
        shopInventory = nil,
        shopInventories = {},     -- pid -> 独立商店货架
        currentEvent = nil,
        roomEnemies = {},
        eliteRecords = {},
        roomMechanic = nil,
        mechanicState = {},
        critCdrLast = {},
        thornsLast = {},
        castCountByUnit = {},
    }
    for i = 1, #humanPids do
        local pid = humanPids[i]
        local defHero = Balance.defaultHeroId
        _state.heroChoices[pid] = defHero
        _state.starterSynergy[pid] = DEFAULT_SYNERGY_BY_HERO[defHero] or "flame"
        _state.stardust[pid] = 100
        _state.reviveTokens[pid] = 0
    end
end

---为指定楼层生成 2~3 条分支传送门（确定性，含清晰奖励方向与卡片图标）
function Mode.generatePortalsForNextFloor(nextFloor)
    local f = nextFloor
    local act = f <= 5 and 1 or (f <= 10 and 2 or 3)
    if f % 5 == 0 then
        local bossRoom = RoomsCfg.bossByAct[act] or "boss_act3"
        return {
            {
                kind = "boss", roomId = bossRoom,
                label = RoomsCfg.byId[bossRoom].label,
                rewardHint = "奖: 2.1x星尘 + 传说遗物三选一 + 高阶基础装",
                icon = [[common\icons\BTNCommonBattleAxe.blp]],
                rarity = 4,
            },
        }
    end
    local combatRooms = RoomsCfg.combatByAct[act] or RoomsCfg.combatByAct[3]
    local rA = combatRooms[(f % #combatRooms) + 1]
    local rB = combatRooms[((f + 1) % #combatRooms) + 1]

    if f % 5 == 4 then
        return {
            {
                kind = "shop", roomId = "shop_camp",
                label = "黑市营地（Boss前补给）",
                rewardHint = "无战斗 · 买遗物/高阶装备/满血/技能点书",
                icon = [[common\icons\BTNCommonHealthPotion.blp]],
                rarity = 2,
            },
            {
                kind = "elite", roomId = rA,
                label = "精英悬赏 · " .. RoomsCfg.byId[rA].label,
                rewardHint = "奖: 1.55x星尘 + 稀有遗物 + 高阶基础装",
                icon = [[common\icons\BTNCommonLongsword.blp]],
                rarity = 3,
            },
            {
                kind = "event", roomId = "event_sanctum",
                label = "虚空秘室（奇遇抉择）",
                rewardHint = "无战斗 · 高风险高回报事件/虚空契约",
                icon = [[common\icons\BTNCommonTreasureChest.blp]],
                rarity = 4,
            },
        }
    end
    local diff = _state and Balance.difficulties[_state.difficulty] or Balance.difficulties[1]
    local allowEliteOn2 = diff and diff.earlyElite == true
    local secondIsElite = (f >= 3) or (f == 2 and allowEliteOn2)
    local portals = {
        {
            kind = "combat", roomId = rA,
            label = "常规试炼 · " .. RoomsCfg.byId[rA].label,
            rewardHint = (f % 2 == 1) and "奖: 常规星尘 + 流派遗物三选一 + 基础装" or "奖: 常规星尘 + 技能祝福三选一 + 基础装",
            icon = [[common\icons\BTNCommonScrollTome.blp]],
            rarity = 2,
        },
        {
            kind = secondIsElite and "elite" or "elemental", roomId = rB,
            label = secondIsElite and ("精英悬赏 · " .. RoomsCfg.byId[rB].label) or ("元素试炼 · " .. RoomsCfg.byId[rB].label),
            rewardHint = secondIsElite and "奖: 1.55x星尘 + 限时高阶装备 + 稀有遗物" or "奖: 触发元素反应额外获元素遗物",
            icon = secondIsElite and [[common\icons\BTNCommonLongsword.blp]] or [[common\icons\BTNCommonSunAmulet.blp]],
            rarity = 3,
        },
    }
    if f >= 3 then
        if f % 2 == 1 then
            portals[#portals + 1] = {
                kind = "event", roomId = "event_sanctum",
                label = "虚空秘室（随机奇遇）",
                rewardHint = "无战斗 · 鲜血祭坛/锻炉技能点/秘匣/圣泉",
                icon = [[common\icons\BTNCommonTreasureChest.blp]],
                rarity = 4,
            }
        else
            portals[#portals + 1] = {
                kind = "elemental", roomId = rA,
                label = "元素试炼 · " .. RoomsCfg.byId[rA].label,
                rewardHint = "奖: 达成元素反应额外赠元素遗物",
                icon = [[common\icons\BTNCommonSunAmulet.blp]],
                rarity = 3,
            }
        end
    end
    return portals
end

---注册全部祝福 + 遗物三选一抽卡池
local function registerDraftPools()
    local relicItems = {}
    for i = 1, #ContentCfg.relics do
        local r = ContentCfg.relics[i]
        relicItems[#relicItems + 1] = {
            id = r.id,
            title = r.name,
            desc = r.desc,
            rarity = r.rarity,
            icon = r.icon,
            tags = r.tags,
            apply = function(pid)
                SpireSynergy.grantRelic(pid, r.id)
                local h = Entity.getHero(pid)
                if h then SpireSkills.syncHeroBaseStats(h) end
            end,
        }
    end
    Draft.registerPool("spire_relics", relicItems)

    local blessingItems = {}
    local tacticalItems = {}
    for i = 1, #ContentCfg.blessings do
        local b = ContentCfg.blessings[i]
        local entry = {
            id = b.id,
            title = b.title,
            desc = b.desc,
            rarity = b.rarity,
            icon = b.icon,
            heroFilter = b.hero,
            apply = function(pid)
                local h = Entity.getHero(pid)
                if b.attrs then
                    local cur = AttrManager.getSource and AttrManager.getSource(pid, "spire_blessings") or {}
                    local merged = {}
                    for k, v in pairs(cur) do merged[k] = v end
                    for k, v in pairs(b.attrs) do merged[k] = (merged[k] or 0) + v end
                    AttrManager.setSource(pid, "spire_blessings", merged)
                end
                if h then
                    if b.flag then SpireSkills.setFlag(h, b.flag) end
                    if b.grantSkillPoint then SpireSkills.grantSkillPoints(h, b.grantSkillPoint) end
                    SpireSkills.syncHeroBaseStats(h)
                end
            end,
        }
        blessingItems[#blessingItems + 1] = entry
        if b.pool == "tactical" or b.hero ~= nil then
            tacticalItems[#tacticalItems + 1] = entry
        end
    end
    Draft.registerPool("spire_blessings", blessingItems)
    Draft.registerPool("spire_tactical", tacticalItems)
end

---大厅配置：选择主角、开局流派、AI 伙伴（或孤狼模式）、难度 N1~N4 与准备状态
function Mode.configureLobby(opts)
    if not _state or _state.floor > 0 then
        return false, "already_started"
    end
    opts = opts or {}
    local pid = opts.pid ~= nil and opts.pid or _state.leaderPid
    if opts.heroId and Balance.heroes[opts.heroId] then
        _state.heroChoices[pid] = opts.heroId
        if opts.starterSynergy == nil then
            _state.starterSynergy[pid] = DEFAULT_SYNERGY_BY_HERO[opts.heroId] or _state.starterSynergy[pid] or "flame"
        end
    end
    if opts.starterSynergy and STARTER_RELIC_BY_SYNERGY[opts.starterSynergy] then
        _state.starterSynergy[pid] = opts.starterSynergy
    end
    if opts.ready ~= nil then
        Coop.setReady(pid, opts.ready == true)
    end
    if opts.aiEnabled ~= nil then
        _state.aiEnabled = (#_state.humanPids == 1) and (opts.aiEnabled == true)
    end
    if opts.aiHeroId and Balance.heroes[opts.aiHeroId] then
        _state.aiHeroId = opts.aiHeroId
    end
    if opts.difficulty and Balance.difficulties[opts.difficulty] then
        _state.difficulty = opts.difficulty
    end
    return true
end

---消费局外塔魂升级永久天赋（talentHpLv / talentGoldLv / talentRerollLv）
function Mode.upgradeMetaTalent(pid, talentKey)
    if pid == nil or type(talentKey) ~= "string" then
        return false, "invalid_args"
    end
    local Archive = require "core.archive"
    local rec = Archive.getAll(pid)
    local curLv = tonumber(rec[talentKey]) or 0
    local cost = MetaCfg.getTalentCost and MetaCfg:getTalentCost(talentKey, curLv) or nil
    if cost == nil then
        return false, "max_level"
    end
    local shards = tonumber(rec.soulShards) or 0
    if shards < cost then
        return false, "no_shards"
    end
    Archive.set(pid, "soulShards", shards - cost)
    Archive.set(pid, talentKey, curLv + 1)
    Archive.save(pid)
    Meta.applyToPlayer(pid)
    local h = Entity.getHero(pid)
    if h and Bridge.Unit.isAlive(h) then
        SpireSkills.syncHeroBaseStats(h)
    end
    EventBus.emit("ON_META_UPDATED", {
        pid = pid,
        record = Meta.getRecord(pid),
        bonus = Meta.getBonus(pid),
    })
    return true, { key = talentKey, level = curLv + 1, cost = cost }
end

local function watchPartyDefense(unit, pid)
    CombatNative.watchUnit(unit, function(amount, source, target)
        if not amount or amount <= 0 then
            return
        end
        local net = SpireSkills.absorbDamage(target, amount)
        local absorbed = math.max(0, amount - net)
        if pid ~= nil then
            Coop.recordTaken(pid, net)
        end
        local curHp = Bridge.Unit.getHp(target) or 0
        local preventLethal = false
        if pid ~= nil and (curHp - net) <= 0.5 then
            if SpireSynergy.tryCheatDeath(pid, target) then
                preventLethal = true
            end
        end
        if absorbed > 0 or preventLethal then
            CombatNative.applyDamageAbsorption(target, amount, absorbed, preventLethal)
        end
        -- 【机制】星甲反震：受击时向周身 260 码反震星光冲击波（1.5s 内置冷却防递归）
        if _state and SpireSkills.hasFlag(target, "mech_thorns_burst") and Bridge.Unit.isAlive(target) then
            local now = _state.roomElapsed or 0
            local last = _state.thornsLast[target] or -99
            if now - last >= 1.5 then
                _state.thornsLast[target] = now
                local tx, ty = Bridge.Unit.getXY(target)
                local owner = Bridge.Player.owner(target)
                local near = SpireSkills.sortedEnemiesInRange(owner, tx or 0, ty or 0, 260)
                local blastDmg = math.max(35, math.floor((Bridge.Unit.getMaxHp(target) or 600) * 0.08 + amount * 0.5))
                if #near > 0 then
                    if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                        Bridge.Effect.timed([[common\models\VfxShockwaveRing.mdx]], tx or 0, ty or 0, 0.55, 0.95, { core = false })
                    end
                    for i = 1, #near do
                        Damage.fire({ source = target, target = near[i], amount = blastDmg, type = "magic", element = "light", isSecondary = true })
                    end
                end
            end
        end
    end)
end

---从塔底大厅正式启程进入第 1 层
function Mode.beginClimb()
    if not _state or _state.floor > 0 then
        return false, "already_started"
    end
    local hub = RoomsCfg.byId.hub_hall
    -- 生成全部人类主角（禁用 L2 默认 StatApplier，由 SpireSkills 统一单向写入避免双倍叠加）
    for i = 1, #_state.humanPids do
        local pid = _state.humanPids[i]
        local hid = _state.heroChoices[pid] or Balance.defaultHeroId
        local hcfg = Balance.heroes[hid]
        local player = Bridge.Player.get(pid)
        local hero = HeroRegistry.spawnHero(player, {
            id = hid,
            x = hub.heroSpawn.x + (i - 1) * 90,
            y = hub.heroSpawn.y,
            useDefaultApplier = false,
        })
        SpireSkills.registerUnit(hero, { heroId = hid, pid = pid, isAI = false, attrKey = pid })
        SpireEquip.initPlayer(pid, hcfg.primary)
        SpireSynergy.resetRoomState(pid)
        watchPartyDefense(hero, pid)

        -- 开局发放所选流派初始遗物（立刻确立构筑方向并加快 4/6 羁绊成型）
        local synId = _state.starterSynergy[pid] or DEFAULT_SYNERGY_BY_HERO[hid] or "flame"
        local starterRelic = STARTER_RELIC_BY_SYNERGY[synId]
        if starterRelic then
            SpireSynergy.grantRelic(pid, starterRelic)
            SpireSkills.syncHeroBaseStats(hero)
        end

        -- 局外天赋赠送初始星尘
        local rec = Meta.getRecord(pid) or {}
        _state.stardust[pid] = 100 + (tonumber(rec.talentGoldLv) or 0) * 40
    end
    Coop.reset(_state.humanPids)

    -- 单人且启用 AI：部署 1 名 AI 伙伴（默认专职守护辅助霍克 H004）
    if #_state.humanPids == 1 and _state.aiEnabled then
        local aiHid = _state.aiHeroId
        -- 避免与主角重复同一位英雄（若玩家选了霍克，AI 自动换破军）
        if aiHid == _state.heroChoices[_state.leaderPid] then
            aiHid = (aiHid == "H004") and "H001" or "H004"
        end
        local aiRec = AIPartner.spawn(_state.leaderPid, aiHid, hub.aiSpawn.x, hub.aiSpawn.y)
        if aiRec and aiRec.unit then
            watchPartyDefense(aiRec.unit, nil)
        end
    end

    return Mode.enterFloor(1, { kind = "combat", roomId = "act1_courtyard" })
end

---为 Boss 15F 护盾锁血拦截（AS7 / 反例保护：绝不被超额单发伤害跳过二阶段）
function Mode.applyBossDamageGuard(target, incomingDmg)
    if not _state or not Entity.hasTag or not Entity.hasTag(target, "boss") then
        return incomingDmg
    end
    local fstats = Balance.getFloorStats(_state.floor, _state.difficulty, #_state.humanPids, AIPartner.getUnit() ~= nil)
    local bcfg = fstats.boss
    if not bcfg or not bcfg.phaseShieldPct then
        return incomingDmg
    end
    local maxHp = Bridge.Unit.getMaxHp(target) or bcfg.hp
    local curHp = Bridge.Unit.getHp(target) or maxHp
    local threshold = math.floor(maxHp * bcfg.phaseShieldPct)

    if not _state.bossPhaseTriggered and (curHp - incomingDmg) <= threshold then
        _state.bossPhaseTriggered = true
        _state.bossShieldRemain = math.floor(maxHp * (bcfg.shieldHpPct or 0.22))
        EventBus.emit("ON_BOSS_PHASE_SHIELD", {
            floor = _state.floor, boss = target, shield = _state.bossShieldRemain,
        })
        return math.max(0, curHp - threshold)
    end

    if _state.bossPhaseTriggered and _state.bossShieldRemain > 0 then
        local absorb = math.min(_state.bossShieldRemain, incomingDmg)
        _state.bossShieldRemain = _state.bossShieldRemain - absorb
        if _state.bossShieldRemain <= 0 then
            EventBus.emit("ON_BOSS_SHIELD_BROKEN", { floor = _state.floor, boss = target })
        end
        return incomingDmg - absorb
    end
    return incomingDmg
end

---进入指定层与目标房间
function Mode.enterFloor(floorNum, portalChoice)
    if not _state or Match.isOver() then
        return false, "match_over"
    end
    local prevScope = "spire_f" .. tostring(_state.floor)
    BossAI.clear()
    Coop.resetRoom()
    if _state.floor > 0 then
        Arena.cleanupRoom(prevScope)
        Entity.clearScope(prevScope, { keepTags = { hero = true }, removeUnits = true })
    end

    _state.floor = floorNum
    _state.maxReachedFloor = math.max(_state.maxReachedFloor, floorNum)
    _state.roomElapsed = 0
    _state.elementalCount = 0
    _state.bossPhaseTriggered = false
    _state.bossShieldRemain = 0
    _state.bossCorePhase = false
    _state.bossCores = {}
    _state.bossStaggerRemain = 0
    _state.roomEnemies = {}
    _state.eliteRecords = {}
    _state.roomMechanic = nil
    _state.mechanicState = {}
    _state.nextPortals = {}

    local kind = portalChoice and portalChoice.kind or ((floorNum % 5 == 0) and "boss" or "combat")
    local roomId = portalChoice and portalChoice.roomId or "act1_courtyard"
    local room = RoomsCfg.byId[roomId] or RoomsCfg.byId.act1_courtyard
    _state.currentRoomId = room.id
    _state.currentRoomKind = kind
    if SpireSkills.clearActiveChannels then SpireSkills.clearActiveChannels() end
    if SpireSkills.setRoomBounds then SpireSkills.setRoomBounds(room.cameraBounds) end

    -- 传送全部主角与 AI 伙伴到新房间南侧出生点
    local leader = Entity.getHero(_state.leaderPid)
    local leaderLv = leader and SpireSkills.getState(leader) and SpireSkills.getState(leader).level or 1
    for i = 1, #_state.humanPids do
        local pid = _state.humanPids[i]
        local h = Entity.getHero(pid)
        if h then
            if not Bridge.Unit.isAlive(h) and Bridge.Unit.reviveHero then
                Bridge.Unit.reviveHero(h, room.heroSpawn.x, room.heroSpawn.y, true)
                SpireSkills.syncHeroBaseStats(h)
                local mh = Bridge.Unit.getMaxHp(h) or 600
                Bridge.Unit.setHp(h, math.max(1, math.floor(mh * 0.45)))
            end
            if Bridge.Unit.setXY then
                Bridge.Unit.setXY(h, room.heroSpawn.x + (i - 1) * 80, room.heroSpawn.y)
            end
            SpireSynergy.resetRoomState(pid)
        end
    end
    AIPartner.teleportToRoom(room.aiSpawn.x, room.aiSpawn.y, leaderLv, room.cameraBounds)

    -- 商店房（每人独立货架 + 60% 流派偏向遗物 + 匹配各自英雄主属性装备）
    if kind == "shop" then
        _state.shopInventories = {}
        for i = 1, #_state.humanPids do
            local pid = _state.humanPids[i]
            _state.shopInventories[pid] = buildPlayerShopInventory(pid, floorNum)
        end
        _state.shopInventory = _state.shopInventories[_state.leaderPid]
        _state.nextPortals = Mode.generatePortalsForNextFloor(floorNum + 1)
        SpireWorld.clearRoomVisuals()
        SpireWorld.spawnRoomProps(room.id, "shop")
        SpireWorld.spawnPortals(room.id, _state.nextPortals)
        SpireWorld.focusCameraOnRoom(_state.humanPids, room.id)
        Mode.procedure:transition("room_shop", { floor = floorNum, room = room })
        SpireUI.onPhaseChanged("room_shop")
        return true, "room_shop"
    end

    -- 虚空奇遇房（全队每位玩家均可独立做出 1 次抉择，全员选完后开启传送门）
    if kind == "event" then
        local choices = {}
        for i = 1, 3 do
            choices[i] = RoomsCfg.events[((floorNum + i - 1) % #RoomsCfg.events) + 1]
        end
        _state.currentEvent = { choices = choices, resolvedByPid = {}, resolved = false }
        _state.nextPortals = Mode.generatePortalsForNextFloor(floorNum + 1)
        SpireWorld.clearRoomVisuals()
        SpireWorld.spawnRoomProps(room.id, "event")
        SpireWorld.focusCameraOnRoom(_state.humanPids, room.id)
        Mode.procedure:transition("room_event", { floor = floorNum, room = room })
        SpireUI.onPhaseChanged("room_event")
        return true, "room_event"
    end

    -- 战斗类房间（combat / elite / elemental / boss）
    local scope = "spire_f" .. tostring(floorNum)
    local hasAI = AIPartner.getUnit() ~= nil
    local fstats = Balance.getFloorStats(floorNum, _state.difficulty, #_state.humanPids, hasAI)
    local atkBoost = (_state.activePact and _state.activePact.floorsLeft > 0) and (1.0 + _state.activePact.enemyAtkBonus) or 1.0
    local mobPool = RoomsCfg.mobPoolsByAct[fstats.act] or RoomsCfg.mobPoolsByAct[1]

    local waves = {}
    local spawns = room.enemySpawns
    local hasBoss = (kind == "boss" and fstats.boss ~= nil)
    if hasBoss then
        waves[#waves + 1] = {
            unitType = fstats.boss.id,
            count = 1,
            x = room.cx,
            y = room.cy + 260,
            hp = fstats.boss.hp,
            dmg = math.floor(fstats.boss.atk * atkBoost),
            armor = fstats.boss.armor,
            tags = { enemy = true, boss = true },
        }
    end

    local eliteCount = (kind == "elite") and 2 or ((floorNum >= 6 and kind ~= "boss") and 1 or 0)
    local normalCount = math.max(1, fstats.count - eliteCount)
    for i = 1, normalCount do
        local sp = spawns[((i - 1) % #spawns) + 1]
        waves[#waves + 1] = {
            unitType = mobPool[((i - 1) % #mobPool) + 1],
            count = 1,
            x = sp.x + ((i % 3) - 1) * 45,
            y = sp.y,
            hp = fstats.mobHp,
            dmg = math.floor(fstats.mobAtk * atkBoost),
            armor = fstats.armor,
            tags = { enemy = true },
        }
    end
    local eliteSpecs = {}
    for i = 1, eliteCount do
        local sp = spawns[((i + 1) % #spawns) + 1]
        -- 正确按 affix.key 匹配 6 大精英词缀（修复旧版误读 affix.id 导致词缀全部失效的 BUG）
        local affixes = RoomsCfg.eliteAffixes or {}
        local affix = #affixes > 0 and affixes[((floorNum + i - 1) % #affixes) + 1] or nil
        local affHpMult = (affix and affix.hpMult) or 1.0
        local affAtkMult = (affix and affix.atkMult) or 1.0
        local affArmor = fstats.armor + ((affix and affix.armorBonus) or 0)
        eliteSpecs[i] = affix
        waves[#waves + 1] = {
            unitType = mobPool[#mobPool],
            count = 1,
            x = sp.x,
            y = sp.y + 80,
            hp = math.floor(fstats.mobHp * fstats.eliteHpMult * affHpMult),
            dmg = math.floor(fstats.mobAtk * fstats.eliteAtkMult * atkBoost * affAtkMult),
            armor = affArmor,
            tags = { enemy = true, elite = true },
        }
    end

    Arena.startRoom({
        scope = scope,
        owner = Bridge.Player.get(12),
        waves = waves,
        onClear = function()
            Mode.onCombatRoomCleared()
        end,
    })

    -- 给已生成的房间怪物补齐 tags，激活真实精英词缀，并为守层 Boss 挂载原生普攻锁血护盾监听
    local spawned = Entity.listByScope(scope) or {}
    _state.roomEnemies = spawned
    local eliteStartIdx = (hasBoss and 1 or 0) + normalCount
    for i = 1, #spawned do
        local u = spawned[i]
        Entity.addTag(u, "enemy")
        if hasBoss and i == 1 then
            Entity.addTag(u, "boss")
            CombatNative.watchUnit(u, function(amount, _, target)
                if not amount or amount <= 0 then return end
                local guarded = Mode.applyBossDamageGuard(target, amount)
                local absorbed = math.max(0, amount - guarded)
                if absorbed > 0 then
                    CombatNative.applyDamageAbsorption(target, amount, absorbed, false)
                end
            end)
        elseif eliteCount > 0 and i > eliteStartIdx then
            Entity.addTag(u, "elite")
            local affix = eliteSpecs[i - eliteStartIdx]
            if affix then
                if affix.spdBonus and Bridge.Unit.setMoveSpeed and Bridge.Unit.getMoveSpeed then
                    pcall(Bridge.Unit.setMoveSpeed, u, math.min(522, (Bridge.Unit.getMoveSpeed(u) or 280) + affix.spdBonus))
                end
                _state.eliteRecords[#_state.eliteRecords + 1] = {
                    unit = u,
                    affix = affix,
                    timer = 0,
                    shieldRemain = 0,
                }
                local ux, uy = Bridge.Unit.getXY(u)
                if Bridge.Effect and type(Bridge.Effect.floatText) == "function" then
                    Bridge.Effect.floatText("|cff" .. (affix.color or "ff6666") .. "【精英·" .. affix.name .. "】|r", ux or room.cx, uy or room.cy, { r = 255, g = 180, b = 80, size = 0.025, lifespan = 2.6 })
                end
            end
        end
        if type(Bridge.Unit.issueAttackMove) == "function" then
            Bridge.Unit.issueAttackMove(u, room.heroSpawn.x, room.heroSpawn.y)
        end
    end

    SpireWorld.clearRoomVisuals()
    SpireWorld.focusCameraOnRoom(_state.humanPids, room.id)

    -- 激活当前战斗房专属可交互场地机制（非 Boss 战斗房 4 种轮换，Boss 房则启用 60% 双共振核心阶段！）
    if kind ~= "boss" and RoomsCfg.roomMechanics and #RoomsCfg.roomMechanics > 0 then
        local mech = RoomsCfg.roomMechanics[((floorNum - 1) % #RoomsCfg.roomMechanics) + 1]
        _state.roomMechanic = mech
        _state.mechanicState = { timer = 0, room = room, zoneX = room.cx, zoneY = room.cy - 80 }
        if mech.id == "mana_fountain" and type(SpireWorld.spawnPersistentZone) == "function" then
            _state.mechanicState.zoneFx = SpireWorld.spawnPersistentZone([[astral\models\AstralGravityRing.mdx]], room.cx, room.cy - 80, 1.35)
        elseif mech.id == "shield_pylon" then
            -- 刷新可被普攻与技能击破的敌方护佑水晶（不阻塞清房，击破立刻触发全屏星爆！）
            local px, py = room.cx, room.cy + 150
            local pylon = Bridge.Unit.create(Bridge.Player.get(12), Bridge.Util.s2id("uske"), px, py, 270)
            if pylon and pylon ~= 0 then
                local php = math.max(220, math.floor(fstats.mobHp * 1.15))
                if Bridge.Unit.setMaxHp then Bridge.Unit.setMaxHp(pylon, php, true) end
                if Bridge.Unit.setBaseDamage then Bridge.Unit.setBaseDamage(pylon, 1) end
                if Bridge.Unit.setMoveSpeed then pcall(Bridge.Unit.setMoveSpeed, pylon, 0) end
                if Bridge.Unit.setScale then pcall(Bridge.Unit.setScale, pylon, 1.45, 1.45, 1.45) end
                Entity.register(pylon, { kind = "pylon", scope = scope, tags = { enemy = true, pylon = true } })
                _state.mechanicState.pylon = pylon
                if type(SpireWorld.spawnPersistentZone) == "function" then
                    _state.mechanicState.pylonFx = SpireWorld.spawnPersistentZone([[common\models\VfxSpellArcaneOrb.mdx]], px, py, 1.45)
                end
            end
        end
        if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
            Bridge.Player.broadcast("|cff" .. (mech.color or "ffd24a") .. "【战场机制 · " .. mech.name .. "】|r" .. mech.desc, 6.0)
        end
    elseif kind == "boss" then
        if #spawned > 0 and spawned[1] ~= nil then
            BossAI.start(spawned[1], floorNum, room, _state.humanPids, fstats)
        end
        if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
            local actTip = (fstats.act == 1) and "领主将多点名地刺并狂袭冲锋（冲锋后失衡易伤 +20%）"
                or ((fstats.act == 2) and "大巫妖将释放「极寒分摊圈」与「寒冰囚笼」（队友靠拢分摊并击碎冰牢！）"
                or "深渊魔王将施放「深渊炽链」（拉开扯断反噬）与「末日陨石」（躲进金色庇护光柱！）")
            Bridge.Player.broadcast("|cffff5555【首领战机制】|r" .. actTip .. "；60% 血量召唤双共振核心！", 6.5)
        end
    end
    for i = 1, #_state.humanPids do
        local pid = _state.humanPids[i]
        SpireWorld.syncGoldDisplay(pid, _state.stardust[pid] or 0)
    end
    Mode.procedure:transition("room_combat", { floor = floorNum, kind = kind, room = room })
    SpireUI.onPhaseChanged("room_combat")
    return true, "room_combat"
end

---战斗房清空结算：经验升级、星尘、基础装备掉落、三选一、生成下层传送门
function Mode.onCombatRoomCleared()
    if not _state or Match.isOver() then
        return
    end
    local f = _state.floor
    local kind = _state.currentRoomKind
    local hasAI = AIPartner.getUnit() ~= nil
    local fstats = Balance.getFloorStats(f, _state.difficulty, #_state.humanPids, hasAI)
    local expGain = Balance.skillProgression.roomExpBase(f, kind)
    local goldGain = fstats.stardustReward
    if kind == "elite" then goldGain = math.floor(goldGain * 1.55) end
    if kind == "boss" then goldGain = math.floor(goldGain * 2.10) end

    -- 处理虚空契约额外赏金
    local pactMinRarity = nil
    if _state.activePact and _state.activePact.floorsLeft > 0 then
        goldGain = goldGain + (_state.activePact.bonusGold or 0)
        pactMinRarity = _state.activePact.minRarity
        _state.activePact.floorsLeft = _state.activePact.floorsLeft - 1
    end

    -- 精英限时悬赏判定
    local eliteBonus = (kind == "elite" and _state.roomElapsed <= _state.eliteBountyLimit)
    local elemBonus = (kind == "elemental" and _state.elementalCount >= _state.elementalTarget)

    for i = 1, #_state.humanPids do
        local pid = _state.humanPids[i]
        local hero = Entity.getHero(pid)
        _state.stardust[pid] = (_state.stardust[pid] or 0) + goldGain
        if hero then
            SpireSkills.grantExp(hero, expGain)
            SpireSkills.onRoomCleared(hero)
        end

        -- 掉落 1 件低权重基础装备（智能替换高阶或自动熔炼成星尘）
        local bonusTier = (kind == "boss" or eliteBonus) and 1 or 0
        local eqTier = SpireEquip.tierForFloor(f, bonusTier)
        local slot = SpireEquip.SLOTS[((f + i - 1) % #SpireEquip.SLOTS) + 1]
        local hcfg = Balance.heroes[_state.heroChoices[pid] or Balance.defaultHeroId]
        local dropped = SpireEquip.generateItem(slot, eqTier, hcfg.primary)
        local acq = SpireEquip.smartAcquire(pid, dropped)
        if acq.salvagedGold and acq.salvagedGold > 0 then
            _state.stardust[pid] = _state.stardust[pid] + acq.salvagedGold
        end
        if hero then
            SpireSkills.syncHeroBaseStats(hero)
        end

        -- 弹出三选一：3 大主题池轮换（流派遗物 / 机制改造与禁忌契约 / 技能祝福与英雄觉醒），大幅提升构筑丰富度！
        local poolId, poolTitle
        if kind == "boss" or kind == "elemental" or (f % 3 == 1) then
            poolId = "spire_relics"
            poolTitle = kind == "boss" and "三选一 · 首领传说遗物" or "三选一 · 流派遗物"
        elseif kind == "elite" or (f % 3 == 2) then
            poolId = "spire_tactical"
            poolTitle = "三选一 · 机制改造 / 禁忌契约"
        else
            poolId = "spire_blessings"
            poolTitle = "三选一 · 技能祝福 / 英雄觉醒"
        end
        local minRar = pactMinRarity or ((kind == "boss" or eliteBonus) and 3 or 1)
        local heroId = _state.heroChoices[pid] or Balance.defaultHeroId
        local recMeta = Meta.getRecord(pid) or {}
        local rerollLv = math.max(0, math.floor(tonumber(recMeta.talentRerollLv) or 0))
        local canReroll = rerollLv > 0
        local rolled = Draft.roll(pid, {
            poolId = poolId,
            title = poolTitle,
            count = 3,
            showUI = false,
            canReroll = canReroll,
            maxRerolls = rerollLv,
            filter = function(item)
                if item.heroFilter ~= nil and item.heroFilter ~= heroId then
                    return false
                end
                if minRar > 1 and (item.rarity or 1) < minRar then
                    return false
                end
                return true
            end,
        })
        if type(rolled) ~= "table" or #rolled == 0 then
            rolled = Draft.roll(pid, {
                poolId = poolId,
                title = poolTitle,
                count = 3,
                showUI = false,
                canReroll = canReroll,
                maxRerolls = rerollLv,
                filter = function(item)
                    return item.heroFilter == nil or item.heroFilter == heroId
                end,
            })
        end
        if elemBonus then
            -- 元素试炼达成额外赠送 1 件随机元素遗物，并立即刷新面板
            local elemRelic = ContentCfg.relics[((f * 3) % 18) + 1]
            SpireSynergy.grantRelic(pid, elemRelic.id)
            if hero then SpireSkills.syncHeroBaseStats(hero) end
        end
        if kind == "boss" or eliteBonus then
            -- 击败守层 Boss 或完成精英限时悬赏：额外奖励 1 件偏向当前流派的遗物，加快 4/6 羁绊爽局成型
            local bonusRelic = pickBiasedRelic(pid, nil, (kind == "boss") and 3 or 2)
            if bonusRelic then
                SpireSynergy.grantRelic(pid, bonusRelic.id)
                if hero then SpireSkills.syncHeroBaseStats(hero) end
                if Bridge.Player and Bridge.Player.msg then
                    Bridge.Player.msg(Bridge.Player.get(pid), "|cffffd24a[额外掉宝]|r 获得流派遗物：" .. bonusRelic.name, 4.0)
                end
            end
        end
        SpireWorld.syncGoldDisplay(pid, _state.stardust[pid] or 0)
        if type(rolled) == "table" and #rolled > 0 then
            SpireUI.showDraft(pid, poolTitle, rolled, canReroll)
        end
    end

    BossAI.clear()
    Coop.resetRoom()
    if kind == "boss" and Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        local mvp = Coop.computeMvpSummary(_state.humanPids)
        if mvp ~= "" then
            Bridge.Player.broadcast("|cffffd24a【本幕战报】|r" .. mvp, 6.0)
        end
        local room = RoomsCfg.byId[_state.currentRoomId]
        if room and Bridge.Effect and type(Bridge.Effect.timed) == "function" then
            Bridge.Effect.timed([[common\models\CommonLootBeam.mdx]], room.cx, room.cy, 1.8, 1.6, { core = true })
        end
        if Bridge.PlaySoundAt and room then
            pcall(Bridge.PlaySoundAt, [[Abilities\Spells\Human\HolyBolt\HolyBolt.wav]], room.cx, room.cy, 70, 0.2)
        end
        if Bridge.Player.shakeAll then
            Bridge.Player.shakeAll(8, 12, 0.28)
        end
    end

    local leader = Entity.getHero(_state.leaderPid)
    AIPartner.syncWithLeader(leader)

    -- 15F 终极 Boss 击败：进入凯旋 / 无尽双分支抉择
    if f == 15 and not _state.victoryCleared then
        _state.victoryCleared = true
        _state.nextPortals = Mode.generatePortalsForNextFloor(16)
        SpireWorld.spawnPortals(_state.currentRoomId, _state.nextPortals)
        Mode.procedure:transition("post_victory", { floor = 15 })
        SpireUI.onPhaseChanged("post_victory")
        EventBus.emit("ON_SPIRE_VICTORY_READY", { floor = 15 })
        return
    end

    _state.nextPortals = Mode.generatePortalsForNextFloor(f + 1)
    SpireWorld.spawnPortals(_state.currentRoomId, _state.nextPortals)
    Mode.procedure:transition("room_reward", { floor = f, portals = _state.nextPortals })
    SpireUI.onPhaseChanged("room_reward")
end

local function getPendingDraftPids()
    local pending = {}
    if not _state or type(Draft.getPending) ~= "function" then
        return pending
    end
    local pids = _state.humanPids or { _state.leaderPid or 0 }
    for i = 1, #pids do
        if Draft.getPending(pids[i]) ~= nil then
            pending[#pending + 1] = pids[i]
        end
    end
    return pending
end

local function formatPidNames(pids)
    local names = {}
    for i = 1, #(pids or {}) do
        names[#names + 1] = "玩家" .. tostring(pids[i] + 1)
    end
    return table.concat(names, "、")
end

---选择传送门前往下一层（下标 1..#nextPortals；必须清房、奇遇结算且全员完成三选一后方可切层）
function Mode.choosePortal(portalIndex)
    if not _state or Match.isOver() then
        return false, "match_over"
    end
    local curPhase = Mode.procedure and Mode.procedure:current() or nil
    if curPhase == "hub" or curPhase == "room_combat" then
        return false, "not_cleared"
    end
    if curPhase == "room_event" and _state.currentEvent and not _state.currentEvent.resolved then
        return false, "event_unresolved"
    end
    local pending = getPendingDraftPids()
    if #pending > 0 then
        return false, "draft_pending", pending
    end
    local portal = _state.nextPortals and _state.nextPortals[portalIndex]
    if not portal then
        return false, "invalid_portal"
    end
    return Mode.enterFloor(_state.floor + 1, portal)
end

---15F 通关后抉择：结算凯旋（"finish"）或踏入 16F+ 无尽深渊（"endless"）
function Mode.resolvePostVictory(choice)
    if not _state or not _state.victoryCleared or Match.isOver() then
        return false, "not_ready"
    end
    if choice == "endless" then
        return Mode.choosePortal(1)
    end
    Mode.finishMatch("victory")
    return true, "victory"
end

---黑市营地购买操作（独立商店货架：kind = "relic" | "equip" | "heal" | "skill_point" | "revive_token" | "refresh"）
function Mode.shopPurchase(pid, kind, index)
    local inv = _state and ((_state.shopInventories and _state.shopInventories[pid]) or _state.shopInventory) or nil
    if not _state or _state.currentRoomKind ~= "shop" or not inv then
        return false, "not_in_shop"
    end
    local gold = _state.stardust[pid] or 0
    if kind == "heal" then
        local cost = Balance.shop.healFullCost
        if gold < cost then return false, "no_gold" end
        _state.stardust[pid] = gold - cost
        local h = Entity.getHero(pid)
        if h and Bridge.Unit.isAlive(h) then
            Bridge.Unit.setHp(h, Bridge.Unit.getMaxHp(h) or 600)
        end
        return true, cost
    elseif kind == "revive_token" then
        local curTok = _state.reviveTokens[pid] or 0
        if curTok >= 2 then return false, "max_tokens" end
        local cost = Balance.shop.reviveTokenCost or 220
        if gold < cost then return false, "no_gold" end
        _state.stardust[pid] = gold - cost
        _state.reviveTokens[pid] = curTok + 1
        return true, _state.reviveTokens[pid]
    elseif kind == "refresh" then
        local cost = Balance.shop.rerollShopCost or 75
        if gold < cost then return false, "no_gold" end
        _state.stardust[pid] = gold - cost
        local newInv = buildPlayerShopInventory(pid, _state.floor)
        _state.shopInventories[pid] = newInv
        if pid == _state.leaderPid then
            _state.shopInventory = newInv
        end
        return true, newInv
    elseif kind == "skill_point" then
        local cost = Balance.shop.skillPointTomeCost
        if gold < cost then return false, "no_gold" end
        _state.stardust[pid] = gold - cost
        local h = Entity.getHero(pid)
        if h then SpireSkills.grantSkillPoints(h, 1) end
        return true, cost
    elseif kind == "relic" then
        local entry = inv.relics[index or 1]
        if not entry or entry.sold then return false, "unavailable" end
        if gold < entry.price then return false, "no_gold" end
        _state.stardust[pid] = gold - entry.price
        entry.sold = true
        SpireSynergy.grantRelic(pid, entry.id)
        local h = Entity.getHero(pid)
        if h then SpireSkills.syncHeroBaseStats(h) end
        return true, entry
    elseif kind == "equip" then
        local entry = inv.equips[index or 1]
        if not entry or entry.sold then return false, "unavailable" end
        if gold < entry.price then return false, "no_gold" end
        _state.stardust[pid] = gold - entry.price
        entry.sold = true
        local acq = SpireEquip.smartAcquire(pid, entry.item)
        if acq and acq.salvagedGold and acq.salvagedGold > 0 then
            _state.stardust[pid] = _state.stardust[pid] + acq.salvagedGold
        end
        local h = Entity.getHero(pid)
        if h then SpireSkills.syncHeroBaseStats(h) end
        return true, entry.item
    end
    return false, "invalid_kind"
end

---虚空奇遇房抉择（index = 1..3；联机时每人独立选 1 项，全员选完开启传送门）
function Mode.resolveEvent(pid, index)
    if not _state or _state.currentRoomKind ~= "event" or not _state.currentEvent or _state.currentEvent.resolved then
        return false, "no_event"
    end
    _state.currentEvent.resolvedByPid = _state.currentEvent.resolvedByPid or {}
    if _state.currentEvent.resolvedByPid[pid] then
        return false, "already_resolved"
    end
    local ev = _state.currentEvent.choices[index or 1]
    if not ev then
        return false, "invalid_choice"
    end
    local hero = Entity.getHero(pid)
    if ev.costGold and (_state.stardust[pid] or 0) < ev.costGold then
        return false, "no_gold"
    end
    if ev.costGold then
        _state.stardust[pid] = _state.stardust[pid] - ev.costGold
    end
    if ev.costHpPct and hero and Bridge.Unit.isAlive(hero) then
        local cur = Bridge.Unit.getHp(hero) or 600
        Bridge.Unit.setHp(hero, math.max(1, math.floor(cur * (1.0 - ev.costHpPct))))
    end
    if ev.pact then
        _state.activePact = {
            floorsLeft = ev.pact.floors,
            enemyAtkBonus = ev.pact.enemyAtkBonus,
            bonusGold = ev.pact.bonusGold,
            minRarity = ev.pact.minRarity,
        }
    end
    if ev.reward then
        local rw = ev.reward
        if rw.kind == "relic" then
            local pick = pickBiasedRelic(pid, nil, rw.minRarity)
            SpireSynergy.grantRelic(pid, pick.id)
            if hero then SpireSkills.syncHeroBaseStats(hero) end
        elseif rw.kind == "skill_point" and hero then
            SpireSkills.grantSkillPoints(hero, rw.amount or 1)
            local mh = Bridge.Unit.getMaxHp(hero) or 600
            Bridge.Unit.setHp(hero, math.min(mh, (Bridge.Unit.getHp(hero) or 1) + math.floor(mh * (rw.healPct or 0.3))))
        elseif rw.kind == "gold_and_equip" then
            _state.stardust[pid] = (_state.stardust[pid] or 0) + (rw.gold or 150)
            local hcfg = Balance.heroes[_state.heroChoices[pid] or Balance.defaultHeroId]
            local item = SpireEquip.generateItem("weapon", SpireEquip.tierForFloor(_state.floor, 1), hcfg.primary)
            local acq = SpireEquip.smartAcquire(pid, item)
            if acq and acq.salvagedGold and acq.salvagedGold > 0 then
                _state.stardust[pid] = _state.stardust[pid] + acq.salvagedGold
            end
            if hero then SpireSkills.syncHeroBaseStats(hero) end
        elseif rw.kind == "full_heal_and_hp" then
            -- 圣泉：全队（含 AI）回复满血满蓝，并通过 AttrManager 永久增加 +120 最大生命（不被重算覆盖）
            local bonusHp = rw.maxHpBonus or 120
            for i = 1, #_state.humanPids do
                local hpPid = _state.humanPids[i]
                local curSrc = AttrManager.getSource(hpPid, "spire_event_hp") or {}
                AttrManager.setSource(hpPid, "spire_event_hp", { hp = (curSrc.hp or 0) + bonusHp })
                local h = Entity.getHero(hpPid)
                if h and Bridge.Unit.isAlive(h) then
                    SpireSkills.syncHeroBaseStats(h)
                    local mh = Bridge.Unit.getMaxHp(h) or 600
                    Bridge.Unit.setHp(h, mh)
                    local hst = SpireSkills.getState(h)
                    if hst then hst.mana = hst.maxMana end
                end
            end
            local aiU = AIPartner.getUnit()
            if aiU and Bridge.Unit.isAlive(aiU) then
                local amh = Bridge.Unit.getMaxHp(aiU) or 600
                Bridge.Unit.setHp(aiU, amh)
                local ast = SpireSkills.getState(aiU)
                if ast then ast.mana = ast.maxMana end
            end
        end
    end
    _state.currentEvent.resolvedByPid[pid] = true
    local allDone = true
    for i = 1, #_state.humanPids do
        if not _state.currentEvent.resolvedByPid[_state.humanPids[i]] then
            allDone = false
            break
        end
    end
    _state.currentEvent.resolved = allDone
    return true, ev.id
end

---检查全队是否团灭（主角与 AI 伙伴全部阵亡时立即判败）
function Mode.checkPartyDefeat()
    if not _state or Match.isOver() or _state.floor <= 0 then
        return false
    end
    for i = 1, #_state.humanPids do
        local h = Entity.getHero(_state.humanPids[i])
        if h and Bridge.Unit.isAlive(h) then
            return false
        end
    end
    local aiUnit = AIPartner.getUnit()
    if aiUnit and Bridge.Unit.isAlive(aiUnit) then
        return false
    end
    Mode.finishMatch("defeat")
    return true
end

---统一结算并写入局外存档（clears / maxFloor / soulShards；避免与 Meta.onFinish 双重加通关次数，并保护无尽层战败不丢 15F 首通）
function Mode.finishMatch(outcome)
    if Match.isOver() then
        return
    end
    local effectiveCleared = (outcome == "victory") or (_state.victoryCleared == true)
    local diff = Balance.difficulties[_state.difficulty] or Balance.difficulties[1]
    local partyScale = Balance.getPartyScale(#_state.humanPids, AIPartner.getUnit() ~= nil)
    local shards = math.floor((_state.maxReachedFloor * 18 + (effectiveCleared and 180 or 0)) * diff.shardMult * (1 + partyScale.shardBonus))

    local Archive = require "core.archive"
    local settlePids = {}
    for i = 1, #_state.humanPids do
        local pid = _state.humanPids[i]
        settlePids[#settlePids + 1] = pid
        local prevMax = tonumber(Archive.get(pid, "maxFloor")) or 0
        if _state.maxReachedFloor > prevMax then
            Archive.set(pid, "maxFloor", _state.maxReachedFloor)
        end
        if effectiveCleared then
            local prevAsc = tonumber(Archive.get(pid, "ascension")) or 1
            if _state.difficulty >= prevAsc then
                Archive.set(pid, "ascension", math.min(4, _state.difficulty + 1))
            end
        end
        Archive.increment(pid, "soulShards", shards)
        -- 若通关 15F 后进入无尽层最终战败，此处补记 1 次通关并存盘；若 outcome == "victory"，交由 Meta.onFinish 统一 +1 并单次落盘，严禁双加或双发存档！
        if outcome ~= "victory" then
            if _state.victoryCleared then
                Meta.grantClear(pid, 1)
            else
                Archive.save(pid)
            end
        end
        if Bridge.Archive ~= nil and type(Bridge.Archive.reportStat) == "function" then
            local p = Bridge.Player.get(pid)
            Bridge.Archive.reportStat(p, "max_floor", _state.maxReachedFloor)
            Bridge.Archive.reportStat(p, "outcome", outcome)
        end
    end
    table.sort(settlePids)

    if _tickTimer and _tickTimer.cancel then
        _tickTimer.cancel()
        _tickTimer = nil
    end
    BossAI.clear()
    Coop.clearAll(_state.humanPids)
    if _state.floor > 0 then
        local scope = "spire_f" .. tostring(_state.floor)
        Arena.cleanupRoom(scope)
        Entity.clearScope(scope, { keepTags = { hero = true }, removeUnits = true })
    end
    AIPartner.destroy()

    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        local tag = (outcome == "victory") and "|cffffd24a【凯旋通关！】|r" or "|cffff5555【高塔陨落】|r"
        local mvp = Coop.computeMvpSummary(_state.humanPids)
        local mvpLine = (mvp ~= "") and ("\n" .. mvp) or ""
        Bridge.Player.broadcast(string.format("%s 最高抵达 %dF · 获得塔魂 +%d（存档已同步，2.5 秒后弹出战局结算）%s",
            tag, _state.maxReachedFloor or 0, shards, mvpLine), 6.0)
    end

    Match.finish(outcome)

    -- 延迟 2.5 秒再触发原生胜负弹窗（给 KK 平台服务器存档异步发包留足缓冲时间，避免同帧 RemovePlayer 截断写入）
    if Bridge.Timer and type(Bridge.Timer.after) == "function" and Bridge.Player and type(Bridge.Player.finishGame) == "function" then
        local isVictory = (outcome == "victory")
        Bridge.Timer.after(2.5, function()
            for i = 1, #settlePids do
                local p = Bridge.Player.get(settlePids[i])
                if p ~= nil then
                    Bridge.Player.finishGame(p, isVictory)
                end
            end
        end)
    end
end

function Mode.getState()
    return _state
end

function Mode.start()
    local users = Bridge.Player.activeUsers()
    -- 多人局或已接入 KK 平台服务端存档时严格关闭 DEBUG_MODE（防线上单人房输入 -meta_win 刷云存档）
    if #users > 1 or (Bridge.Archive ~= nil and type(Bridge.Archive.isServerAvailable) == "function" and Bridge.Archive.isServerAvailable()) then
        Bridge.DEBUG_MODE = false
    end
    Entity.init()
    BuffManager.init()
    ElementPlugin.enable()
    Damage.configure({ baseCritDamage = math.floor(Balance.combat.baseCritMult * 100 + 0.5) })
    SpireSynergy.init()
    AttrManager.setCaps(Balance.attrCaps)

    local humanPids = {}
    for i = 1, #users do
        humanPids[i] = Bridge.Player.idOf(users[i])
    end
    if #humanPids == 0 then
        humanPids[1] = 0
    end
    resetState(humanPids)

    local hub = RoomsCfg.byId.hub_hall
    -- 单人局将 AI 伙伴槽位纳入友军阵营，避免单人玩家位于 pid=1 时与 AI 槽位冲突
    local allyPids = {}
    for i = 1, #humanPids do
        allyPids[#allyPids + 1] = humanPids[i]
    end
    local soloAiPid = (humanPids[1] == 1) and 0 or 1
    if #humanPids == 1 then
        allyPids[#allyPids + 1] = soloAiPid
    end
    Team.presetPvE(allyPids, { 12 }, {
        allySpawns = { { x = hub.heroSpawn.x, y = hub.heroSpawn.y } },
    })
    if #humanPids == 1 and Bridge.Player.setAlliance then
        Bridge.Player.setAlliance(Bridge.Player.get(humanPids[1]), Bridge.Player.get(soloAiPid), true)
        Bridge.Player.setAlliance(Bridge.Player.get(soloAiPid), Bridge.Player.get(12), false)
    end
    Meta.init(MetaCfg)

    -- 注册 5 位首发英雄（完整注入 icon / tag / specWidget 驱动原版底部专属 PanelHeroStatus）
    for i = 1, #Balance.heroOrder do
        local hid = Balance.heroOrder[i]
        local hcfg = Balance.heroes[hid]
        HeroRegistry.register({
            id = hid,
            unitType = hid,
            name = hcfg.name,
            tag = hcfg.tag,
            icon = hcfg.icon,
            specWidget = hcfg.specWidget,
            primary = hcfg.primary,
        })
    end
    registerDraftPools()

    -- 伤害前拦截：机制祝福增伤（斩杀/弑神）+ 战场护佑水晶减伤 + 首领虚弱易伤 + 15F Boss 锁血护盾
    EventBus.on("ON_DAMAGE_PRE", function(ctx)
        if not ctx or not ctx.target or not ctx.amount then
            return
        end
        if ctx.source ~= nil then
            local srcPid = Entity.getHeroPid(ctx.source)
            if srcPid ~= nil then
                local bloodMult = SpireSynergy.getBloodLowHpMult(srcPid, ctx.source)
                if bloodMult > 1.0 then
                    ctx.amount = math.floor(ctx.amount * bloodMult + 0.5)
                end
            end
            -- 【机制】星穹斩杀（目标血量 <= 32%）
            if SpireSkills.hasFlag(ctx.source, "mech_execute") then
                local tmh = Bridge.Unit.getMaxHp(ctx.target) or 1
                local tch = Bridge.Unit.getHp(ctx.target) or tmh
                if tmh > 0 and (tch / tmh) <= 0.32 then
                    local exMult = (Entity.hasTag and Entity.hasTag(ctx.target, "boss")) and 1.20 or 1.42
                    ctx.amount = math.floor(ctx.amount * exMult + 0.5)
                end
            end
            -- 【机制】破阵弑神（对精英/首领/水晶/核心 +26%）
            if SpireSkills.hasFlag(ctx.source, "mech_boss_slayer") and Entity.hasTag
                and (Entity.hasTag(ctx.target, "boss") or Entity.hasTag(ctx.target, "elite")
                     or Entity.hasTag(ctx.target, "pylon") or Entity.hasTag(ctx.target, "boss_core")) then
                ctx.amount = math.floor(ctx.amount * 1.26 + 0.5)
            end
        end
        -- 战场【深渊护佑水晶】存活时为非水晶敌方提供 18% 减伤（迫使玩家优先击破水晶！）
        if _state and _state.mechanicState and _state.mechanicState.pylon
            and Bridge.Unit.isAlive(_state.mechanicState.pylon)
            and Entity.hasTag and Entity.hasTag(ctx.target, "enemy")
            and not Entity.hasTag(ctx.target, "pylon") then
            ctx.amount = math.max(1, math.floor(ctx.amount * 0.82 + 0.5))
        end
        -- 首领共振核心全部击破或 5F 冲锋失衡后的易伤
        if Entity.hasTag and Entity.hasTag(ctx.target, "boss") then
            if _state and (_state.bossStaggerRemain or 0) > 0 then
                ctx.amount = math.floor(ctx.amount * 1.35 + 0.5)
            end
            local vuln = BossAI.getBossVulnerabilityMult()
            if vuln > 1.0 then
                ctx.amount = math.floor(ctx.amount * vuln + 0.5)
            end
        end
        -- 精英【元素盾】吸收并判定破盾眩晕
        if _state and _state.eliteRecords then
            for i = 1, #_state.eliteRecords do
                local rec = _state.eliteRecords[i]
                if rec.unit == ctx.target and (rec.shieldRemain or 0) > 0 then
                    local abs = math.min(rec.shieldRemain, ctx.amount)
                    rec.shieldRemain = rec.shieldRemain - abs
                    ctx.amount = math.max(0, ctx.amount - abs)
                    if rec.shieldRemain <= 0 and Bridge.Unit.isAlive(ctx.target) then
                        BuffManager.apply(ctx.target, { key = "elite_shield_break", duration = 1.5, pausesUnit = true })
                        local ex, ey = Bridge.Unit.getXY(ctx.target)
                        if Bridge.Effect and type(Bridge.Effect.floatText) == "function" then
                            Bridge.Effect.floatText("|cff5ce1e6【破盾眩晕！】|r", ex or 0, ey or 0, { r = 92, g = 225, b = 230, size = 0.025, lifespan = 1.8 })
                        end
                    end
                    break
                end
            end
        end
        ctx.amount = Mode.applyBossDamageGuard(ctx.target, ctx.amount)
    end, 50)

    -- 伤害后全能吸血（leech）+ 【机制】星核超频（暴击减 CD 0.45s）+ 联机实时战报计数
    EventBus.on("ON_DAMAGE_POST", function(ctx)
        if not ctx or not ctx.source or not ctx.finalAmount or ctx.finalAmount <= 0 then
            return
        end
        local srcPid = Entity.getHeroPid(ctx.source)
        local isCrit = (ctx.physCrit == true) or (ctx.spellCritMult ~= nil and ctx.spellCritMult > 1)
        if srcPid ~= nil then
            Coop.recordDamage(srcPid, ctx.finalAmount, isCrit)
        end
        if not Bridge.Unit.isAlive(ctx.source) then
            return
        end
        local st = SpireSkills.getState(ctx.source)
        if not st then
            return
        end
        local totals = AttrManager.getTotal(st.attrKey) or {}
        local leech = math.min(Balance.attrCaps.leech or 25, math.max(0, totals.leech or 0))
        if leech > 0 then
            local healAmt = math.floor(ctx.finalAmount * leech / 100.0)
            if healAmt > 0 then
                local maxHp = Bridge.Unit.getMaxHp(ctx.source) or 600
                local curHp = Bridge.Unit.getHp(ctx.source) or maxHp
                Bridge.Unit.setHp(ctx.source, math.min(maxHp, curHp + healAmt))
                if st.pid ~= nil then
                    Coop.recordHeal(st.pid, healAmt)
                end
            end
        end
        if _state and st.flags and st.flags.mech_crit_cdr and isCrit then
            local now = _state.roomElapsed or 0
            local last = _state.critCdrLast[ctx.source] or -99
            if now - last >= 0.5 then
                _state.critCdrLast[ctx.source] = now
                SpireSkills.reduceCooldowns(ctx.source, 0.45)
            end
        end
    end, 10)

    -- 施法联动机制祝福：【雷链传导】+【寒霜施法环】
    EventBus.on("ON_SPELL_CAST", function(evt)
        if not _state or not evt or not evt.unit or evt.slot == "d" or not Bridge.Unit.isAlive(evt.unit) then
            return
        end
        local u = evt.unit
        local owner = Bridge.Player.owner(u)
        -- 1) 雷链传导：技能命中后向目标周围 320 码弹射 2 道连锁雷弧
        if SpireSkills.hasFlag(u, "mech_chain_bolt") and (evt.dealt or 0) > 0 then
            local tx, ty = evt.tx or 0, evt.ty or 0
            local near = SpireSkills.sortedEnemiesInRange(owner, tx, ty, 320)
            local arcDmg = math.max(25, math.floor((evt.dealt or 60) * 0.45))
            local limit = math.min(2, #near)
            for i = 1, limit do
                Damage.fire({ source = u, target = near[i], amount = arcDmg, type = "magic", element = "thunder", isSecondary = true })
            end
            if limit > 0 and Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                Bridge.Effect.timed([[common\models\VfxSlashCross.mdx]], tx, ty, 0.45, 0.90, { core = false })
            end
        end
        -- 2) 寒霜施法环：每 3 次施法以自身为中心引爆 360 码霜星新星
        if SpireSkills.hasFlag(u, "mech_cast_nova") then
            local cnt = (_state.castCountByUnit[u] or 0) + 1
            if cnt >= 3 then
                _state.castCountByUnit[u] = 0
                local hx, hy = Bridge.Unit.getXY(u)
                local near = SpireSkills.sortedEnemiesInRange(owner, hx or 0, hy or 0, 360)
                local novaDmg = SpireSkills.computeSkillDamage(u, "q", 72, 1.0)
                if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                    Bridge.Effect.timed([[common\models\VfxSpellFrostNova.mdx]], hx or 0, hy or 0, 0.65, 1.20, { core = false })
                end
                for i = 1, #near do
                    Damage.fire({ source = u, target = near[i], amount = novaDmg, type = "magic", element = "frost", isSecondary = true })
                end
            else
                _state.castCountByUnit[u] = cnt
            end
        end
    end, 20)

    -- 元素反应计数（元素试炼房）
    EventBus.on("ON_ELEMENT_REACT", function()
        if _state and _state.currentRoomKind == "elemental" then
            _state.elementalCount = _state.elementalCount + 1
        end
    end, 10)

    -- 单位死亡监听：水晶/共振核心机制结算 + 击杀派发 ON_UNIT_KILL + 【灵能虹吸】 + 团灭检测
    Bridge.Event.onUnitDeath(function(victim, killer)
        if not _state or Match.isOver() then
            return
        end
        -- 0) Boss 专属机制单位死亡（如 10F 寒冰囚笼被队友击碎）
        if BossAI.onUnitDeath(victim) then
            return
        end
        -- 1) 战场护佑水晶击破 -> 全屏星爆重创残敌 + 全队回血 15%
        if _state.mechanicState and _state.mechanicState.pylon == victim then
            _state.mechanicState.pylon = nil
            if _state.mechanicState.pylonFx and SpireWorld.destroyZoneFx then
                SpireWorld.destroyZoneFx(_state.mechanicState.pylonFx)
                _state.mechanicState.pylonFx = nil
            end
            local px, py = Bridge.Unit.getXY(victim)
            if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                Bridge.Effect.timed([[common\models\VfxShockwaveRing.mdx]], px or 0, py or 0, 0.85, 2.2, { core = true })
            end
            local leader = Entity.getHero(_state.leaderPid)
            if leader and Bridge.Unit.isAlive(leader) then
                local mobs = SpireSkills.sortedEnemiesInRange(Bridge.Player.owner(leader), px or 0, py or 0, 1400)
                for i = 1, #mobs do
                    local m = mobs[i]
                    local mmh = Bridge.Unit.getMaxHp(m) or 400
                    Damage.fire({ source = leader, target = m, amount = math.max(40, math.floor(mmh * 0.16)), type = "magic", element = "light", isSecondary = true })
                end
            end
            for i = 1, #_state.humanPids do
                local h = Entity.getHero(_state.humanPids[i])
                if h and Bridge.Unit.isAlive(h) then
                    local mh = Bridge.Unit.getMaxHp(h) or 600
                    Bridge.Unit.setHp(h, math.min(mh, (Bridge.Unit.getHp(h) or mh) + math.floor(mh * 0.15)))
                end
            end
            if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
                Bridge.Player.broadcast("|cff5ce1e6【水晶崩解！】|r全房敌军减伤失效并遭受 16% 震爆重创，全队回复 15% 生命！", 4.5)
            end
            return
        end
        -- 2) 首领双共振核心击破 -> 首领眩晕 3.5s + 易伤 +35%（5s）+ 全队回血蓝 18%
        if _state.bossCores and #_state.bossCores > 0 then
            local wasCore = false
            local aliveCores = 0
            for i = 1, #_state.bossCores do
                local c = _state.bossCores[i]
                if c.unit == victim then
                    wasCore = true
                    if c.fx and SpireWorld.destroyZoneFx then
                        SpireWorld.destroyZoneFx(c.fx)
                        c.fx = nil
                    end
                elseif c.unit and Bridge.Unit.isAlive(c.unit) then
                    aliveCores = aliveCores + 1
                end
            end
            if wasCore then
                if aliveCores == 0 then
                    _state.bossCores = {}
                    _state.bossStaggerRemain = 5.0
                    local boss = _state.roomEnemies and _state.roomEnemies[1]
                    if boss and Bridge.Unit.isAlive(boss) then
                        BuffManager.apply(boss, { key = "boss_core_stagger", duration = 3.5, pausesUnit = true })
                        local bx, by = Bridge.Unit.getXY(boss)
                        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                            Bridge.Effect.timed([[common\models\VfxShockwaveRing.mdx]], bx or 0, by or 0, 0.9, 2.0, { core = true })
                        end
                    end
                    for i = 1, #_state.humanPids do
                        local h = Entity.getHero(_state.humanPids[i])
                        if h and Bridge.Unit.isAlive(h) then
                            local mh = Bridge.Unit.getMaxHp(h) or 600
                            Bridge.Unit.setHp(h, math.min(mh, (Bridge.Unit.getHp(h) or mh) + math.floor(mh * 0.18)))
                            local hst = SpireSkills.getState(h)
                            if hst then hst.mana = math.min(hst.maxMana, hst.mana + math.floor(hst.maxMana * 0.18)) end
                        end
                    end
                    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
                        Bridge.Player.broadcast("|cffffd24a【共振击破！】|r守层首领陷入 3.5 秒眩晕与 5 秒 +35% 易伤，全力输出！", 5.0)
                    end
                end
                return
            end
        end
        if Entity.hasTag and Entity.hasTag(victim, "enemy") then
            local killerPid = killer and Entity.getHeroPid(killer) or nil
            Coop.onEnemyKilled(killerPid)
            if killer and Bridge.Unit.isAlive(killer) and SpireSkills.hasFlag(killer, "mech_kill_siphon") then
                local kmh = Bridge.Unit.getMaxHp(killer) or 600
                Bridge.Unit.setHp(killer, math.min(kmh, (Bridge.Unit.getHp(killer) or kmh) + math.floor(kmh * 0.07)))
                local kst = SpireSkills.getState(killer)
                if kst then
                    kst.mana = math.min(kst.maxMana, kst.mana + math.floor(kst.maxMana * 0.14))
                end
            end
            EventBus.emitUnitKill({
                killer = killer,
                victim = victim,
                kind = Entity.hasTag(victim, "boss") and "boss" or (Entity.hasTag(victim, "elite") and "elite" or "normal"),
                wave = _state.floor,
            })
            return
        end
        local pid = Entity.getHeroPid(victim)
        if pid ~= nil and SpireSynergy.tryCheatDeath(pid, victim) then
            return
        end
        if pid ~= nil then
            local status = Coop.onHeroDowned(pid, victim, _state.reviveTokens, _state.humanPids)
            if status == "token_revived" then
                return
            end
        end
        Mode.checkPartyDefeat()
    end)

    -- 玩家断线/离开监听：移除离场玩家并清理其待选 Draft（防多人卡死传送门），必要时顺位交接队长
    if Bridge.Event and type(Bridge.Event.onPlayerLeave) == "function" then
        Bridge.Event.onPlayerLeave(function(leftPlayer)
            if not _state or Match.isOver() or leftPlayer == nil then
                return
            end
            local leftPid = Bridge.Player.idOf(leftPlayer)
            local foundIdx = nil
            for i = 1, #_state.humanPids do
                if _state.humanPids[i] == leftPid then
                    foundIdx = i
                    break
                end
            end
            if foundIdx == nil then
                return
            end
            table.remove(_state.humanPids, foundIdx)
            Draft.clear(leftPid)
            local leftHero = Entity.getHero(leftPid)
            if leftHero ~= nil then
                SpireSkills.unregisterUnit(leftHero)
                Entity.unregister(leftHero)
                if Bridge.Unit.remove then
                    Bridge.Unit.remove(leftHero)
                end
            end
            if #_state.humanPids == 0 then
                Mode.finishMatch("defeat")
                return
            end
            if _state.leaderPid == leftPid then
                _state.leaderPid = _state.humanPids[1]
                if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
                    Bridge.Player.broadcast("|cffffd24a[队伍]|r 原队长离开游戏，已自动移交队长给玩家 " .. tostring(_state.leaderPid + 1), 4.5)
                end
            end
            Mode.checkPartyDefeat()
            SpireUI.refresh()
        end)
    end

    -- 同步请求入口（底层 xg.Sync 负载均为纯字符串，首参为 player 对象）
    UiSync.register("spire_lobby_cfg", function(player, raw)
        if type(raw) ~= "string" then return end
        local pid = Bridge.Player.idOf(player)
        local opts = { pid = pid }
        for k, v in raw:gmatch("([%w_]+)=([%w_]+)") do
            if k == "hero" then
                opts.heroId = v
            elseif k == "starter" then
                opts.starterSynergy = v
            elseif k == "ready" then
                opts.ready = (v == "1")
            elseif pid == _state.leaderPid then
                if k == "ai" then
                    opts.aiEnabled = true
                    opts.aiHeroId = v
                elseif k == "solo" then
                    opts.aiEnabled = false
                elseif k == "diff" then
                    opts.difficulty = tonumber(v)
                end
            end
        end
        Mode.configureLobby(opts)
        SpireUI.refresh()
    end)
    UiSync.register("spire_dash", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        local hero = Entity.getHero(pid)
        if not hero then return end
        local ok, reason = SpireSkills.castDash(hero)
        if not ok and reason == "cooldown" and Bridge.Player.msg then
            local st = SpireSkills.getState(hero)
            Bridge.Player.msg(player, string.format("|cffffaa44[闪步 F] 冷却中（剩余 %.1f 秒）|r", st and st.dashCd or 0), 1.4)
        end
        SpireUI.refresh()
    end)
    UiSync.register("spire_meta_upgrade", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        if type(raw) ~= "string" or raw == "" then return end
        local ok, res = Mode.upgradeMetaTalent(pid, raw)
        if Bridge.Player.msg then
            if ok then
                Bridge.Player.msg(player, string.format("|cff4ade80[塔魂天赋]|r 升级成功 -> Lv.%d（消耗 %d 塔魂）", res.level, res.cost), 3.0)
            elseif res == "no_shards" then
                Bridge.Player.msg(player, "|cffff6666[塔魂天赋]|r 塔魂点数不足！", 2.5)
            elseif res == "max_level" then
                Bridge.Player.msg(player, "|cffffd24a[塔魂天赋]|r 该天赋已达最高等级！", 2.5)
            end
        end
        SpireUI.refresh()
    end)
    UiSync.register("spire_start", function(player)
        local pid = Bridge.Player.idOf(player)
        if pid == _state.leaderPid and _state.floor == 0 then
            Mode.beginClimb()
        end
    end)
    UiSync.register("spire_portal", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        local idx = tonumber(raw)
        if pid == _state.leaderPid and idx then
            local ok, reason, extra = Mode.choosePortal(idx)
            if not ok and reason == "draft_pending" and Bridge.Player and Bridge.Player.msg then
                Bridge.Player.msg(player,
                    string.format("|cffffaa44[选门暂缓]|r 仍有队友未完成三选一构筑（%s），请等待全员选完后再进入下一层！",
                        formatPidNames(extra)), 3.8)
            end
        end
    end)
    UiSync.register("spire_upgrade_skill", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        local hero = Entity.getHero(pid)
        if hero and type(raw) == "string" and raw ~= "" then
            local ok, reason = SpireSkills.upgradeSkill(hero, raw)
            if not ok and Bridge.Player.msg then
                if reason == "hero_level_low" then
                    Bridge.Player.msg(player, "|cffff9933英雄等级不足，暂无法继续升级该技能！|r", 2.2)
                elseif reason == "max_level" then
                    Bridge.Player.msg(player, "|cffffd24a该技能已达最高等级！|r", 2.0)
                end
            end
            SpireUI.refresh()
        end
    end)
    UiSync.register("spire_ai_tactic", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        if pid == _state.leaderPid and type(raw) == "string" then
            AIPartner.setTactic(raw)
            SpireUI.refresh()
        end
    end)
    UiSync.register("spire_draft_pick", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        local idx = tonumber(raw)
        if idx then
            Draft.pick(pid, idx)
            SpireUI.refresh()
        end
    end)
    UiSync.register("spire_shop_buy", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        if type(raw) ~= "string" then return end
        local kind, idxStr = raw:match("^([%w_]+):?(%d*)$")
        if kind then
            Mode.shopPurchase(pid, kind, tonumber(idxStr) or 1)
            SpireWorld.syncGoldDisplay(pid, _state.stardust[pid] or 0)
            SpireUI.refresh()
        end
    end)
    UiSync.register("spire_event_pick", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        local idx = tonumber(raw)
        if idx then
            local ok = Mode.resolveEvent(pid, idx)
            if ok then
                SpireWorld.syncGoldDisplay(pid, _state.stardust[pid] or 0)
                if _state.currentEvent and _state.currentEvent.resolved then
                    SpireWorld.spawnPortals(_state.currentRoomId, _state.nextPortals)
                    Mode.procedure:transition("room_reward", { floor = _state.floor, portals = _state.nextPortals })
                    SpireUI.onPhaseChanged("room_reward")
                else
                    if Bridge.Player and Bridge.Player.msg then
                        Bridge.Player.msg(player, "|cff4ade80[虚空秘室]|r 你已完成抉择，等待其他队友做出选择后开启传送门。", 3.5)
                    end
                    SpireUI.refresh()
                end
            end
        end
    end)
    UiSync.register("spire_post_victory", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        if pid == _state.leaderPid and type(raw) == "string" then
            local ok, reason, extra = Mode.resolvePostVictory(raw)
            if not ok and reason == "draft_pending" and Bridge.Player and Bridge.Player.msg then
                Bridge.Player.msg(player,
                    string.format("|cffffaa44[无尽入口暂缓]|r 仍有队友未完成三选一构筑（%s），请等待全员选完！",
                        formatPidNames(extra)), 3.8)
            end
        end
    end)

    -- 聊天指令兜底（Event.onChat(prefix, exact, fn)，支持 -start / -up / -portal / -ai / -vol）
    if Bridge.Event and type(Bridge.Event.onChat) == "function" then
        Bridge.Event.onChat("-", false, function(player, text)
            if Match.isOver() or type(text) ~= "string" then return end
            local pid = Bridge.Player.idOf(player)
            local cmd, arg1 = text:match("^%-(%w+)%s*(%S*)")
            if cmd == "start" and pid == _state.leaderPid and _state.floor == 0 then
                Mode.beginClimb()
            elseif cmd == "up" and arg1 ~= "" then
                local h = Entity.getHero(pid)
                if h then SpireSkills.upgradeSkill(h, arg1:lower()) end
                SpireUI.refresh()
            elseif cmd == "portal" and pid == _state.leaderPid then
                local ok, reason, extra = Mode.choosePortal(tonumber(arg1) or 1)
                if not ok and reason == "draft_pending" and Bridge.Player and Bridge.Player.msg then
                    Bridge.Player.msg(player,
                        string.format("|cffffaa44[选门暂缓]|r 仍有队友未完成三选一构筑（%s），请等待全员选完后再进入下一层！",
                            formatPidNames(extra)), 3.8)
                end
            elseif cmd == "ai" and pid == _state.leaderPid then
                AIPartner.setTactic(arg1:lower())
                SpireUI.refresh()
            elseif cmd == "dash" then
                local h = Entity.getHero(pid)
                if h then SpireSkills.castDash(h) end
                SpireUI.refresh()
            elseif cmd == "meta_up" and arg1 ~= "" then
                local alias = { hp = "talentHpLv", gold = "talentGoldLv", reroll = "talentRerollLv" }
                Mode.upgradeMetaTalent(pid, alias[arg1:lower()] or arg1)
                SpireUI.refresh()
            elseif cmd == "vol" and type(Bridge.setMasterVolume) == "function" then
                local pct = tonumber(arg1)
                if pct ~= nil then
                    pct = math.max(0, math.min(100, math.floor(pct)))
                    Bridge.setMasterVolume(pct / 100.0, player)
                    Bridge.Player.msg(player, "|cffffd24a[音量]|r 本机游戏音量已调整为 " .. tostring(pct) .. "%", 3.0)
                end
            end
        end)
    end

    -- 开局默认将游戏总音量减半（50%），并在 0.2s 补设一次防 War3 首帧重置 BGM
    if type(Bridge.setMasterVolume) == "function" then
        Bridge.setMasterVolume(0.5)
        if Bridge.Timer and type(Bridge.Timer.after) == "function" then
            Bridge.Timer.after(0.2, function()
                if not Match.isOver() then
                    Bridge.setMasterVolume(0.5)
                end
            end)
        end
    end

    -- 实机世界交互与 UI 面板初始化
    SpireWorld.init({
        onPortalEntered = function(portalIndex)
            Mode.choosePortal(portalIndex)
        end,
    })
    SpireWorld.spawnRoomProps("hub_hall", "hub")
    SpireWorld.focusCameraOnRoom(humanPids, "hub_hall")

    -- 全局 0.5s 确定性推进冷却、房间耗时、实体传送门碰撞、Boss 红圈与战场/精英/祝福机制
    _tickTimer = Bridge.Timer.every(0.5, function()
        if Match.isOver() then
            if _tickTimer and _tickTimer.cancel then _tickTimer.cancel() end
            return
        end
        local dt = 0.5
        SpireSkills.tick(dt)
        if _state and _state.currentRoomKind ~= "hub" then
            _state.roomElapsed = _state.roomElapsed + dt
            Coop.setRoomElapsed(_state.roomElapsed)
        end
        if _state and (_state.bossStaggerRemain or 0) > 0 then
            _state.bossStaggerRemain = math.max(0, _state.bossStaggerRemain - dt)
        end
        local inCombat = _state and Mode.procedure and Mode.procedure:current() == "room_combat"
        if inCombat then
            Coop.tickRescue(dt, _state.humanPids)
            if _state.currentRoomKind == "boss" then
                BossAI.tick(dt, _state)
            end
            -- A) 驱动精英实时词缀（再生/元素盾/雷棘红圈）
            for i = 1, #(_state.eliteRecords or {}) do
                local rec = _state.eliteRecords[i]
                if rec.unit and Bridge.Unit.isAlive(rec.unit) and rec.affix then
                    rec.timer = (rec.timer or 0) + dt
                    local k = rec.affix.key
                    if k == "regenaura" then
                        local emh = Bridge.Unit.getMaxHp(rec.unit) or 800
                        local ech = Bridge.Unit.getHp(rec.unit) or emh
                        if ech < emh then
                            Bridge.Unit.setHp(rec.unit, math.min(emh, ech + math.floor(emh * 0.015 * dt)))
                        end
                    elseif k == "elementshield" and rec.timer >= 10.0 then
                        rec.timer = 0
                        local emh = Bridge.Unit.getMaxHp(rec.unit) or 800
                        rec.shieldRemain = math.floor(emh * (rec.affix.shieldPct or 0.18))
                        local ex, ey = Bridge.Unit.getXY(rec.unit)
                        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                            Bridge.Effect.timed([[common\models\VfxSpellFrostNova.mdx]], ex or 0, ey or 0, 0.75, 1.0, { core = false })
                        end
                    elseif k == "thorns" and rec.timer >= 7.5 and type(SpireWorld.triggerHazardRing) == "function" then
                        rec.timer = 0
                        local ex, ey = Bridge.Unit.getXY(rec.unit)
                        local eUnit = rec.unit
                        SpireWorld.triggerHazardRing(ex or 0, ey or 0, 210, 1.5, "|cffff8a5c雷棘爆环！|r", function(rx, ry, r)
                            if not Bridge.Unit.isAlive(eUnit) then return end
                            local r2 = r * r
                            for hi = 1, #_state.humanPids do
                                local h = Entity.getHero(_state.humanPids[hi])
                                if h and Bridge.Unit.isAlive(h) then
                                    local hx, hy = Bridge.Unit.getXY(h)
                                    local dx, dy = (hx or 0) - rx, (hy or 0) - ry
                                    if dx * dx + dy * dy <= r2 then
                                        local dmg = math.max(35, math.floor((Bridge.Unit.getMaxHp(h) or 600) * 0.12))
                                        local after = SpireSkills.absorbDamage(h, dmg)
                                        if after > 0 then
                                            Damage.fire({ source = eUnit, target = h, amount = after, type = "magic", isSecondary = true })
                                        end
                                    end
                                end
                            end
                        end)
                    end
                end
            end

            -- B) 驱动 4 种可交互战斗房间机制
            local mech = _state.roomMechanic
            local ms = _state.mechanicState
            if mech and ms then
                ms.timer = (ms.timer or 0) + dt
                if mech.id == "mana_fountain" then
                    local zx, zy = ms.zoneX or 0, ms.zoneY or 0
                    for hi = 1, #_state.humanPids do
                        local h = Entity.getHero(_state.humanPids[hi])
                        if h and Bridge.Unit.isAlive(h) then
                            local hx, hy = Bridge.Unit.getXY(h)
                            local dx, dy = (hx or 0) - zx, (hy or 0) - zy
                            if dx * dx + dy * dy <= 240 * 240 then
                                local hst = SpireSkills.getState(h)
                                if hst then
                                    hst.mana = math.min(hst.maxMana, hst.mana + hst.maxMana * 0.08 * dt)
                                end
                                SpireSkills.reduceCooldowns(h, 0.35 * dt)
                            end
                        end
                    end
                elseif mech.id == "power_orb" then
                    if ms.orbX == nil and ms.timer >= 6.0 and ms.room then
                        ms.timer = 0
                        local ang = detRand(360)
                        local rad = math.rad(ang)
                        ms.orbX = ms.room.cx + math.cos(rad) * 280
                        ms.orbY = ms.room.cy + math.sin(rad) * 220
                        if type(SpireWorld.spawnPersistentZone) == "function" then
                            ms.orbFx = SpireWorld.spawnPersistentZone([[common\models\CommonLootBeam.mdx]], ms.orbX, ms.orbY, 1.15)
                        end
                    elseif ms.orbX ~= nil then
                        for hi = 1, #_state.humanPids do
                            local pid = _state.humanPids[hi]
                            local h = Entity.getHero(pid)
                            if h and Bridge.Unit.isAlive(h) then
                                local hx, hy = Bridge.Unit.getXY(h)
                                local dx, dy = (hx or 0) - ms.orbX, (hy or 0) - ms.orbY
                                if dx * dx + dy * dy <= 145 * 145 then
                                    if ms.orbFx and SpireWorld.destroyZoneFx then SpireWorld.destroyZoneFx(ms.orbFx) end
                                    ms.orbFx, ms.orbX, ms.orbY, ms.timer = nil, nil, nil, 0
                                    BuffManager.apply(h, {
                                        key = "spire_power_orb",
                                        duration = 6.0,
                                        onAttach = function()
                                            AttrManager.setSource(pid, "spire_room_orb", { dmgPct = 28, spellAmp = 28, spd = 45 })
                                            SpireSkills.syncHeroBaseStats(h)
                                        end,
                                        onDetach = function()
                                            AttrManager.removeSource(pid, "spire_room_orb")
                                            if Bridge.Unit.isAlive(h) then SpireSkills.syncHeroBaseStats(h) end
                                        end,
                                    })
                                    if Bridge.Effect and type(Bridge.Effect.floatText) == "function" then
                                        Bridge.Effect.floatText("|cffffd24a【星辉狂潮：伤害+28%！】|r", hx or 0, hy or 0, { r = 255, g = 210, b = 74, size = 0.026, lifespan = 2.0 })
                                    end
                                    break
                                end
                            end
                        end
                    end
                elseif mech.id == "sky_lightning" and ms.timer >= 6.0 and ms.room and type(SpireWorld.triggerHazardRing) == "function" then
                    ms.timer = 0
                    local leader = Entity.getHero(_state.leaderPid)
                    local lx, ly = leader and Bridge.Unit.getXY(leader) or ms.room.cx, ms.room.cy
                    for k = 1, 2 do
                        local rx = (k == 1) and ((lx or ms.room.cx) + (detRand(160) - 80)) or (ms.room.cx + detRand(560) - 280)
                        local ry = (k == 1) and ((ly or ms.room.cy) + (detRand(160) - 80)) or (ms.room.cy + detRand(440) - 220)
                        SpireWorld.triggerHazardRing(rx, ry, 200, 1.6, "|cffc066ff天穹落雷！|r", function(bx, by, r)
                            local r2 = r * r
                            local src = leader
                            if src and Bridge.Unit.isAlive(src) then
                                local mobs = SpireSkills.sortedEnemiesInRange(Bridge.Player.owner(src), bx, by, r)
                                for mi = 1, #mobs do
                                    local mmh = Bridge.Unit.getMaxHp(mobs[mi]) or 400
                                    Damage.fire({ source = src, target = mobs[mi], amount = math.max(35, math.floor(mmh * 0.15)), type = "magic", element = "thunder", isSecondary = true })
                                end
                            end
                            local hostileSrc = _state.roomEnemies and _state.roomEnemies[1]
                            if hostileSrc then
                                for hi = 1, #_state.humanPids do
                                    local h = Entity.getHero(_state.humanPids[hi])
                                    if h and Bridge.Unit.isAlive(h) then
                                        local hx, hy = Bridge.Unit.getXY(h)
                                        if ((hx or 0) - bx)^2 + ((hy or 0) - by)^2 <= r2 then
                                            local dmg = math.max(30, math.floor((Bridge.Unit.getMaxHp(h) or 600) * 0.12))
                                            local after = SpireSkills.absorbDamage(h, dmg)
                                            if after > 0 then
                                                Damage.fire({ source = hostileSrc, target = h, amount = after, type = "magic", isSecondary = true })
                                            end
                                        end
                                    end
                                end
                            end
                        end)
                    end
                end
            end

            -- C) 驱动 Boss 60% 血量双共振核心阶段（5F / 10F / 15F 通用）
            if _state.currentRoomKind == "boss" and not _state.bossCorePhase and _state.roomEnemies and _state.roomEnemies[1] then
                local boss = _state.roomEnemies[1]
                if Bridge.Unit.isAlive(boss) and Entity.hasTag and Entity.hasTag(boss, "boss") then
                    local bmh = Bridge.Unit.getMaxHp(boss) or 1000
                    local bch = Bridge.Unit.getHp(boss) or bmh
                    if bmh > 0 and (bch / bmh) <= 0.60 then
                        _state.bossCorePhase = true
                        local room = RoomsCfg.byId[_state.currentRoomId] or RoomsCfg.byId.boss_act1
                        local fstats = Balance.getFloorStats(_state.floor, _state.difficulty, #_state.humanPids, AIPartner.getUnit() ~= nil)
                        local coreHp = math.max(350, math.floor(fstats.mobHp * 1.45))
                        local scope = "spire_f" .. tostring(_state.floor)
                        local offsets = { { -340, 120 }, { 340, 120 } }
                        for ci = 1, 2 do
                            local cx, cy = room.cx + offsets[ci][1], room.cy + offsets[ci][2]
                            local core = Bridge.Unit.create(Bridge.Player.get(12), Bridge.Util.s2id("uske"), cx, cy, 270)
                            if core and core ~= 0 then
                                if Bridge.Unit.setMaxHp then Bridge.Unit.setMaxHp(core, coreHp, true) end
                                if Bridge.Unit.setBaseDamage then Bridge.Unit.setBaseDamage(core, 1) end
                                if Bridge.Unit.setMoveSpeed then pcall(Bridge.Unit.setMoveSpeed, core, 0) end
                                if Bridge.Unit.setScale then pcall(Bridge.Unit.setScale, core, 1.5, 1.5, 1.5) end
                                Entity.register(core, { kind = "boss_core", scope = scope, tags = { enemy = true, boss_core = true } })
                                local fx = type(SpireWorld.spawnPersistentZone) == "function"
                                    and SpireWorld.spawnPersistentZone([[common\models\CommonLootBeam.mdx]], cx, cy, 1.25) or nil
                                _state.bossCores[#_state.bossCores + 1] = { unit = core, fx = fx }
                            end
                        end
                        if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
                            Bridge.Player.broadcast("|cffff5555【首领二阶段！】|r两侧出现 2 枚深渊共振核心，快集火击破令首领眩晕易伤！", 5.5)
                        end
                    end
                end
            end

            -- D) 【机制】御星追猎（战斗中每 3s 自动发射追踪星弹轰击最近敌人）
            _state.autoOrbTimer = (_state.autoOrbTimer or 0) + dt
            if _state.autoOrbTimer >= 3.0 then
                _state.autoOrbTimer = 0
                for hi = 1, #_state.humanPids do
                    local h = Entity.getHero(_state.humanPids[hi])
                    if h and Bridge.Unit.isAlive(h) and SpireSkills.hasFlag(h, "mech_auto_orb") then
                        local hx, hy = Bridge.Unit.getXY(h)
                        local near = SpireSkills.sortedEnemiesInRange(Bridge.Player.owner(h), hx or 0, hy or 0, 720)
                        if #near > 0 then
                            local tgt = near[1]
                            local tx, ty = Bridge.Unit.getXY(tgt)
                            local orbDmg = SpireSkills.computeSkillDamage(h, "q", 58, 1.0)
                            Damage.fire({ source = h, target = tgt, amount = orbDmg, type = "magic", element = "light", isSecondary = true })
                            if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                                Bridge.Effect.timed([[astral\models\AstralBolt.mdx]], tx or 0, ty or 0, 0.55, 1.15, { core = false })
                            end
                        end
                    end
                end
            end
        end
        SpireWorld.tick(dt, _state)
        SpireUI.refresh()
    end)

    local proc = Procedure.create("astral_spire")
    Mode.procedure = proc
    proc:add("hub", {})
    proc:add("room_combat", {})
    proc:add("room_reward", {})
    proc:add("room_shop", {})
    proc:add("room_event", {})
    proc:add("post_victory", {})
    proc:start("hub")
    SpireUI.init(Mode)
end

return Mode
