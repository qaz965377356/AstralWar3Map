---[L3] 《碎渊高塔 / Astral Spire》20 分钟无限刷潮生存进化总装入口
--- -> 6格极简金币直升装备 -> 每5分钟降临Boss(5/10/15/20m)，击杀20m终焉魔王获胜。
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
local StatApplier = require "core.stat_applier"
local UiSync = require "core.ui_sync"

local HeroRegistry = require "systems.hero_registry"
local Arena = require "systems.arena_spawner"
local Draft = require "systems.draft_system"
local Meta = require "systems.meta_progression"
local ElementPlugin = require "systems.element_plugin"

local Balance = require "config.spire_balance_cfg"
local RoomsCfg = require "config.spire_rooms_cfg"
local MetaCfg = require "config.meta_cfg"

local SpireSkills = require "modules.spire_skills"
local SpireEquip = require "modules.spire_equip"
local SpireArmory = require "modules.spire_armory"
local Resonance = require "modules.spire_resonance"
local Synergy = require "modules.spire_synergy"
local Rewards = require "modules.spire_rewards"
local Tactics = require "modules.spire_tactics"
local Graze = require "modules.spire_graze"
local FieldEvents = require "modules.spire_events"
local Journal = require "modules.spire_journal"
local AIPartner = require "modules.spire_ai_partner"
local Astra = require "modules.spire_astra"
local SpireWorld = require "modules.spire_world"
local Coop = require "modules.spire_coop"
local BossAI = require "modules.spire_boss_ai"
local EliteAI = require "modules.spire_elite_ai"
local SpireUI = require "ui.spire_ui"

local Mode = {}

local _state = nil
local _tickTimer = nil
local ARENA_SCOPE = "arena_main"
-- w3i 中的敌方电脑位。首领不走中立敌对野怪的回营逻辑。
local BOSS_PID = 11
local MUSIC_PATH = [[resource\music\Starfall.mp3]]

local function chooseHero(pool, previous)
    local fresh = {}
    for index = 1, #pool do
        if not previous[pool[index]] then fresh[#fresh + 1] = pool[index] end
    end
    local choices = #fresh > 0 and fresh or pool
    local index = Bridge.Random and type(Bridge.Random.int) == "function" and Bridge.Random.int(1, #choices) or 1
    return choices[index]
end

local function resetState(humanPids)
    _state = {
        humanPids = humanPids,
        leaderPid = humanPids[1] or 0,
        heroChoices = {},         -- pid -> heroId
        defenseWatchers = {},
        aiEnabled = (#humanPids == 1),
        aiHeroId = Balance.defaultAIPartnerId, -- 默认铁幕统帅·霍克 H004
        difficulty = 1,           -- N1..N4
        started = false,
        floor = 0,                -- 0=大厅, 1+=已开局(用于兼容大厅/游戏态判定与 UI 显示)
        elapsedSec = 0,           -- 生存总秒数（0..1200+）
        maxReachedFloor = 0,      -- 兼容存档字段：记录存活分钟数(1..20)
        currentRoomId = "arena_main",
        currentRoomKind = "survival_arena",
        stardust = {},            -- pid -> gold（统一沿用字段名以兼容外围展示，UI呈现为金币）
        reviveTokens = {},        -- pid -> 命数
        roomElapsed = 0,
        roomEnemies = {},
        enemyMeta = {},
        eliteRecords = {},
        activeBoss = nil,         -- 当前存活 Boss 单位
        activeBossCfg = nil,      -- 当前存活 Boss 配置
        bossesSpawned = 0,        -- 已刷出的定时 Boss 索引 (0..4)
        bossesKilled = 0,         -- 已击杀 Boss 数 (0..4)
        bossPhaseTriggered = false,
        bossShieldRemain = 0,
        bossCorePhase = false,
        bossCores = {},
        bossStaggerRemain = 0,
        spawnTimer = 0,
        pursuitTimer = 0,
        eliteTimer = 0,
        eventIndex = 1,
        eventsWon = 0,
        fallen = {}, changedHero = {}, newTitles = {},
        spawnCursor = 0,
        sectorCursor = 0,
        fountainMsgTimer = {},
        playerKills = {},         -- pid -> 真实击杀数
        evoKills = {},            -- pid -> 进化累计杀敌进度
        evoStage = {},            -- pid -> 已完成的进化次数 (0, 1, 2...)
        nextEvoKills = {},        -- pid -> 下一次进化所需杀敌数
        inheritedPassives = {},   -- pid -> 有序列表 { { id, name, shortName, icon, desc, heroId }, ... }
        mastery = {},
        tacticsPicked = {},
        resonance = {},
        relicQueue = {},
        elitesKilled = 0,
        victoryCleared = false,
        matchOutcome = nil,
        matchShards = 0,
        matchMvp = "",
    }
    for i = 1, #humanPids do
        local pid = humanPids[i]
        _state.heroChoices[pid] = Balance.defaultHeroId
        _state.stardust[pid] = 120
        _state.reviveTokens[pid] = 3
        _state.playerKills[pid] = 0
        _state.evoKills[pid] = 0
        _state.evoStage[pid] = 0
        _state.nextEvoKills[pid] = Balance.getNextEvolutionKills(0)
        _state.inheritedPassives[pid] = {}
        _state.mastery[pid] = 0
        _state.tacticsPicked[pid] = 0
        _state.resonance[pid] = Resonance.create()
        _state.relicQueue[pid] = {}
    end
end

local function formatPidNames(pids)
    if type(pids) ~= "table" or #pids == 0 then
        return ""
    end
    local out = {}
    for i = 1, #pids do
        out[i] = "玩家" .. tostring(pids[i] + 1)
    end
    return table.concat(out, "、")
end

local function evolutionEffect(passive)
    local card = passive.card
    if card then
        return card.benefit .. "\n|cffc0d0df" .. card.trigger .. "|r"
    end
    -- 旧卡仍从描述拆行，结构化卡片可以独立调整文案。
    local benefits, trigger = passive.desc:match("^(.-)。(.*)$")
    if not benefits then benefits, trigger = passive.desc:match("^(.-)；(.*)$") end
    if not benefits then return passive.desc end
    local stats, lines = {}, {}
    for stat in (benefits .. "、"):gmatch("(.-)、") do stats[#stats + 1] = stat end
    for j = 1, #stats, 2 do lines[#lines + 1] = table.concat(stats, "    ", j, math.min(j+1, #stats)) end
    return table.concat(lines, "\n") .. "\n|cffc0d0df" .. trigger .. "|r"
end

-- 权限逐玩家验证，旧档缺失记录时按零通关处理。
local function unlocked(pid, id)
    local hero = Balance.heroes[id]
    if not hero then return false end
    return not hero.requiresClears or (tonumber((Meta.getRecord(pid) or {}).clears) or 0) >= hero.requiresClears
end

---首发、转职、融合使用同一套通关限制。
local function buildEvolutionChoices(pid, previousChoices)
    local curHeroId = (_state and _state.heroChoices[pid]) or Balance.defaultHeroId
    local previous, owned = {}, {}
    for _, card in ipairs(previousChoices or {}) do previous[card.heroId] = true end
    for _, passive in ipairs(_state.inheritedPassives[pid]) do owned[passive.heroId] = true end
    local melees, rangeds, unowned = {}, {}, {}
    for i = 1, #Balance.skillHeroOrder do
        local hid = Balance.skillHeroOrder[i]
        if hid ~= curHeroId and unlocked(pid, hid) then
            local hc = Balance.heroes[hid]
            if hc then
                if not owned[hid] then unowned[#unowned + 1] = hid end
                if hc.combatStyle == "melee" then
                    melees[#melees + 1] = hid
                else
                    rangeds[#rangeds + 1] = hid
                end
            end
        end
    end
    local fusion = #unowned > 0 and chooseHero(unowned, previous) or nil
    local pickedIds = {}
    for _, pool in ipairs({ melees, rangeds }) do
        local rest = {}
        for _, hid in ipairs(pool) do
            if hid ~= fusion then rest[#rest + 1] = hid end
        end
        pickedIds[#pickedIds + 1] = chooseHero(rest, previous)
    end
    if fusion then
        pickedIds[3] = fusion
    else
        local rest = {}
        for _, hid in ipairs(Balance.skillHeroOrder) do
            if unlocked(pid, hid) and hid ~= curHeroId and hid ~= pickedIds[1] and hid ~= pickedIds[2] then rest[#rest + 1] = hid end
        end
        pickedIds[3] = chooseHero(rest, previous)
    end

    local items = {}
    for i = 1, #pickedIds do
        local hid = pickedIds[i]
        local hc = Balance.heroes[hid]
        local isFusion = hid == fusion
        local action = isFusion and "|cff8cd5bc融合   /   保留当前技能|r"
            or "|cff9bd1e7转职   /   替换当前技能|r"
        local passive = hc.evoPassive
        local detail
        if isFusion then
            detail = "获得" .. hc.name .. "的被动\n\n" .. evolutionEffect(passive)
        else
            local benefit = owned[hid] and ("|cffe8ca90已继承 " .. passive.shortName .. "|r\n" .. hc.tag)
                or ("|cffe8ca90获得 " .. passive.shortName .. "|r\n" .. evolutionEffect(passive))
            detail = hc.styleLabel .. " · " .. hc.roleLabel .. " · 保留原被动\n" .. benefit
        end
        items[#items + 1] = {
            id = (isFusion and "fusion_" or "evo_to_") .. hid,
            fusion = isFusion,
            heroId = hid,
            combatStyle = hc.combatStyle,
            title = isFusion and ("融合·" .. passive.shortName) or hc.name,
            name = hc.name,
            rarity = 4,
            icon = hc.icon,
            desc = action .. "\n" .. detail,
            apply = function(p)
                if isFusion then return Mode.fusePassive(p, hid) end
                return Mode.evolveHero(p, hid)
            end,
        }
    end
    return items
end

---大厅配置：选择主角、AI 伙伴（或孤狼模式）、难度 N1~N4 与准备状态
function Mode.configureLobby(opts)
    if not _state or _state.floor > 0 then
        return false, "already_started"
    end
    opts = opts or {}
    local pid = opts.pid ~= nil and opts.pid or _state.leaderPid
    if (opts.heroId and Balance.isSelectableHero(opts.heroId) and not unlocked(pid, opts.heroId))
        or (opts.aiHeroId and Balance.isSelectableHero(opts.aiHeroId) and not unlocked(_state.leaderPid, opts.aiHeroId)) then
        return false, "first_clear_required"
    end
    if opts.heroId and Balance.isSelectableHero(opts.heroId) then
        _state.heroChoices[pid] = opts.heroId
    end
    if opts.ready ~= nil then
        Coop.setReady(pid, opts.ready == true)
    end
    if opts.aiEnabled ~= nil then
        _state.aiEnabled = (#_state.humanPids == 1) and (opts.aiEnabled == true)
    end
    if opts.aiHeroId and Balance.isSelectableHero(opts.aiHeroId) and not Balance.heroes[opts.aiHeroId].reservedSkills then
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
    if not Archive.save(pid) then
        -- 保存回执仅影响提示，客户端不得据此回滚同步属性。
        Bridge.Player.msg(Bridge.Player.get(pid), "天赋本局生效，未能保存，将在结算时再试。", 4)
    end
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
    if pid ~= nil and _state.defenseWatchers[pid] then _state.defenseWatchers[pid]() end
    local unwatch = CombatNative.watchUnit(unit, function(amount, source, target)
        if not amount or amount <= 0 then
            return
        end
        local afterRes = amount
        if Balance.combat.useCustomResist then
            local stats = Damage.getTargetStats(target) or (pid ~= nil and AttrManager.getTotal(pid) or nil)
            local physRes = stats and stats.physRes or 0
            afterRes = Damage.applyPhysicalResist(amount, physRes)
        end
        local net = SpireSkills.absorbDamage(target, afterRes)
        local absorbed = math.max(0, amount - net)
        if pid ~= nil then
            Coop.recordTaken(pid, net)
            if net > 0 then Tactics.hurt(target) end
        end
        -- 密集受击时直接结算净伤害，避免同帧下一击先于延时补血落地。
        if absorbed > 0 and not (Bridge.Unit.setEventDamage and Bridge.Unit.setEventDamage(net)) then
            CombatNative.applyDamageAbsorption(target, amount, absorbed, false)
        end
    end)
    if pid ~= nil then _state.defenseWatchers[pid] = unwatch end
end

local function grantInheritedPassive(pid, heroId)
    if not _state or pid == nil then
        return
    end
    local hcfg = Balance.heroes[heroId]
    local pdef = hcfg and hcfg.evoPassive
    if not pdef then
        return
    end
    local list = _state.inheritedPassives[pid]
    for i = 1, #list do
        if list[i].id == pdef.id then
            return
        end
    end
    list[#list + 1] = {
        id = pdef.id,
        heroId = heroId,
        name = pdef.name,
        shortName = pdef.shortName,
        icon = pdef.icon or hcfg.icon,
        desc = pdef.desc,
        stats = pdef.stats,
        procKey = pdef.procKey,
    }
end

local function syncEvolutionAttrSources(pid, hero)
    if not _state or pid == nil then
        return
    end
    local evoAttr = {}
    local list = _state.inheritedPassives[pid] or {}
    for i = 1, #list do
        local st = list[i].stats
        if st then
            for k, v in pairs(st) do
                evoAttr[k] = (evoAttr[k] or 0) + v
            end
        end
        if hero and list[i].procKey then
            SpireSkills.setFlag(hero, list[i].procKey)
        end
    end
    local stage = _state.evoStage[pid] or 0
    if stage > 0 then
        local tb = Balance.survival.evolutionTierBonus
        for k, v in pairs(tb) do
            evoAttr[k] = (evoAttr[k] or 0) + v * stage
        end
    end
    AttrManager.setSource(pid, "evo_passives", evoAttr)
end

local function advanceEvolution(pid)
    _state.evoStage[pid] = _state.evoStage[pid] + 1
    _state.nextEvoKills[pid] = Balance.getNextEvolutionKills(_state.evoStage[pid])
end

function Mode.fusePassive(pid, heroId)
    local hero = Entity.getHero(pid)
    if not _state or Match.isOver() or not hero or not unlocked(pid, heroId) then return false end
    local list = _state.inheritedPassives[pid]
    local count = #list
    grantInheritedPassive(pid, heroId)
    if #list == count then return false end
    advanceEvolution(pid)
    syncEvolutionAttrSources(pid, hero)
    SpireSkills.syncHeroBaseStats(hero)
    local posX, posY = Bridge.Unit.getXY(hero)
    Bridge.Effect.timed([[common\models\VfxSpellHolyAura.mdx]], posX, posY, 1.1, 1.25, { core = true })
    return true
end

---执行杀敌 3 选 1 进化转职：继承原英雄专属被动，原地无缝切换为目标英雄
function Mode.evolveHero(pid, targetHeroId)
    if not _state or Match.isOver() or pid == nil then
        return false, "invalid_state"
    end
    local newHcfg = Balance.heroes[targetHeroId]
    if not newHcfg or newHcfg.reservedSkills or not unlocked(pid, targetHeroId) then
        return false, "invalid_hero"
    end
    local oldHero = Entity.getHero(pid)
    if not oldHero or not Bridge.Unit.isAlive(oldHero) then
        return false, "no_hero"
    end
    local oldSt = SpireSkills.getState(oldHero)
    local oldHeroId = (oldSt and oldSt.heroId) or _state.heroChoices[pid] or Balance.defaultHeroId

    -- 在替换玩家绑定前保存坐标、面向、等级、技能与血蓝比例。
    local ox, oy = Bridge.Unit.getXY(oldHero)
    local facing = (Bridge.Unit.getFacing and Bridge.Unit.getFacing(oldHero)) or 270
    local oldMaxHp = math.max(1, Bridge.Unit.getMaxHp(oldHero) or (oldSt and oldSt.maxHpCache) or 600)
    local oldHp = Bridge.Unit.getHp(oldHero) or oldMaxHp
    local hpRatio = math.max(0.65, math.min(1.0, oldHp / oldMaxHp))
    local mpRatio = (oldSt and (oldSt.maxMana or 0) > 0)
        and math.max(0.75, math.min(1.0, (oldSt.mana or 0) / oldSt.maxMana))
        or 1.0

    local snap = {
        level = oldSt and oldSt.level or 1,
        exp = oldSt and oldSt.exp or 0,
        skills = oldSt and {
            q = oldSt.skills.q or 1,
            w = oldSt.skills.w or 0,
            e = oldSt.skills.e or 0,
            r = oldSt.skills.r or 0,
        } or { q = 1 },
        flags = oldSt and oldSt.flags or {},
        waveProgress = oldSt and oldSt.waveProgress or nil,
        hpRatio = hpRatio,
        mpRatio = mpRatio,
    }

    -- 先创建并绑定新英雄。失败时旧英雄、被动和待选卡均原样保留。
    local player = Bridge.Player.get(pid)
    local newHero = HeroRegistry.spawnHero(player, {
        id = targetHeroId,
        x = ox or 0,
        y = oy or 0,
        facing = facing,
        useDefaultApplier = false,
    })
    if not newHero then
        Bridge.Player.msg(player, "转职未成功，已保留原英雄，请重新选牌。", 3)
        return false, "spawn_failed"
    end
    BuffManager.removeAll(oldHero)
    SpireSkills.unregisterUnit(oldHero, { keepAttrs = true })
    StatApplier.unregisterUnit(oldHero)
    Entity.unregister(oldHero)
    if Bridge.Unit.remove then
        pcall(Bridge.Unit.remove, oldHero)
    end
    -- 新建时旧英雄还占着原坐标，原生寻路可能将新单位挤到怪群中。
    if ox and oy and Bridge.Unit.setXYKeepOrder then
        Bridge.Unit.setXYKeepOrder(newHero, ox, oy)
    end
    grantInheritedPassive(pid, oldHeroId)
    grantInheritedPassive(pid, targetHeroId)
    snap.inheritedPassives = _state.inheritedPassives[pid]
    _state.heroChoices[pid] = targetHeroId
    advanceEvolution(pid)

    SpireSkills.registerUnit(newHero, { heroId = targetHeroId, pid = pid, isAI = false, attrKey = pid })
    SpireEquip.setPrimaryAttr(pid, newHcfg.primary)
    syncEvolutionAttrSources(pid, newHero)
    SpireSkills.transferState(snap, newHero, targetHeroId, { minHpRatio = 0.65, minMpRatio = 0.75 })
    watchPartyDefense(newHero, pid)
    -- 选牌期间旧单位的盾可能耗尽。按新英雄的最终生命上限重新给一次转职保护。
    SpireSkills.addShield(newHero, Bridge.Unit.getMaxHp(newHero) * Balance.survival.draftShieldPct,
        Balance.survival.draftShieldDuration)
    Bridge.Log.info("[转职]", pid, oldHeroId, targetHeroId, _state.elapsedSec,
        "hp", Bridge.Unit.getHp(newHero), "tokens", _state.reviveTokens[pid])

    if Bridge.Player and type(Bridge.Player.selectUnit) == "function" then
        pcall(Bridge.Player.selectUnit, player, newHero)
    end
    if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
        Bridge.Effect.timed([[common\models\VfxSpellHolyAura.mdx]], ox or 0, oy or 0, 1.1, 1.45, { core = true })
    end
    if Bridge.Effect and type(Bridge.Effect.floatText) == "function" then
        Bridge.Effect.floatText("|cffffd24a【进化转职：" .. newHcfg.name .. "！】|r", ox or 0, oy or 0,
            { r = 255, g = 210, b = 74, size = 0.028, lifespan = 2.4, priority = true })
    end
    if Bridge.Player and type(Bridge.Player.msg) == "function" then
        local oldCfg = Balance.heroes[oldHeroId]
        local oldPName = oldCfg and oldCfg.evoPassive and oldCfg.evoPassive.shortName or ""
        Bridge.Player.msg(player, string.format("|cffffd24a[进化完成]|r 形态已进化为【%s（%s）】%s！下次进化需 %d 杀。",
            newHcfg.name, newHcfg.styleLabel or "全能", oldPName ~= "" and ("，永久继承【" .. oldPName .. "】") or "", _state.nextEvoKills[pid]), 4.5)
    end
    _state.changedHero[pid] = true
    EventBus.emit("ON_HERO_EVOLVED", {
        pid = pid,
        fromHeroId = oldHeroId,
        toHeroId = targetHeroId,
        stage = _state.evoStage[pid],
        hero = newHero,
    })
    -- 若杀敌积攒已越过下一档阈值，不在此处递归弹窗（由 tick 自动补发下一轮）
    SpireUI.refresh()
    return true, newHero
end

---放弃进化转职：保留当前英雄形态与全部已继承被动，换取高额永久全属性强化
function Mode.skipEvolution(pid)
    if not _state or Match.isOver() or pid == nil then
        return false, "invalid_state"
    end
    local hero = Entity.getHero(pid)
    if not hero then
        return false, "no_hero"
    end
    local curHeroId = _state.heroChoices[pid] or Balance.defaultHeroId
    grantInheritedPassive(pid, curHeroId)

    local awakening = Balance.survival.awakenings[curHeroId]
    local awakened = not awakening or SpireSkills.hasFlag(hero, awakening.flag)
    if awakening then SpireSkills.setFlag(hero, awakening.flag) end
    local sb = Balance.survival.skipEvolutionBonus
    local prev = AttrManager.getSource(pid, "evo_skip_bonus") or {}
    local merged = {}
    for k, v in pairs(prev) do merged[k] = v end
    for k, v in pairs(sb) do merged[k] = (merged[k] or 0) + v end
    AttrManager.setSource(pid, "evo_skip_bonus", merged)

    advanceEvolution(pid)

    syncEvolutionAttrSources(pid, hero)
    SpireSkills.syncHeroBaseStats(hero)
    SpireSkills.syncHeroSpec(hero)
    local mh = Bridge.Unit.getMaxHp(hero) or 600
    local ch = Bridge.Unit.getHp(hero) or mh
    Bridge.Unit.setHp(hero, math.min(mh, math.floor(ch + mh * 0.25)))

    local hx, hy = Bridge.Unit.getXY(hero)
    if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
        Bridge.Effect.timed([[common\models\VfxShockwaveRing.mdx]], hx or 0, hy or 0, 0.9, 1.35, { core = true })
    end
    if Bridge.Player and type(Bridge.Player.msg) == "function" then
        Bridge.Player.msg(Bridge.Player.get(pid), string.format(
            "|cff4ade80[%s]|r %s全属性 +%d、生命与技伤 +%d%%，恢复 25%% 生命。",
            awakened and "淬炼" or awakening.label, awakened and "" or (awakening.text .. "。"), sb.str, sb.hpPct), 4.0)
    end
    SpireUI.refresh()
    return true
end

---为玩家触发一次杀敌 3 选 1 进化转职弹窗
function Mode.triggerEvolutionDraft(pid, showUI)
    if not _state or Match.isOver() or pid == nil then
        return nil
    end
    if Draft.getPending(pid) ~= nil then
        return Draft.getPending(pid)
    end
    local choices = buildEvolutionChoices(pid)
    local stage = _state.evoStage[pid] or 0
    local nextNeed = _state.nextEvoKills[pid] or 30
    local awakening = Balance.survival.awakenings[_state.heroChoices[pid]]
    local awakened = not awakening or SpireSkills.hasFlag(Entity.getHero(pid), awakening.flag)
    local skipText = awakened and "淬炼本体·全属性+10" or ("本体觉醒·" .. awakening.label)
    local rerolls = (Meta.getRecord(pid) or {}).talentRerollLv or 0

    -- 暂存自定义选项清单到独立临时池，由 Draft.roll 抽取固定 3 张（保底 1 近战 + 1 远程）
    local poolId = "spire_evo_" .. tostring(pid)
    Draft.registerPool(poolId, choices)
    local rolled = Draft.roll(pid, {
        poolId = poolId,
        count = #choices,
        title = string.format("进化 %d 阶  ·  %d 杀     /     %s", stage + 1, nextNeed,
            awakened and "淬炼额外提高生命与技伤 6%" or ("觉醒 · " .. awakening.text)),
        canReroll = rerolls > 0,
        maxRerolls = rerolls,
        rebuildPool = buildEvolutionChoices,
        canSelect = Rewards.canSelect,
        skipText = skipText,
        onSkip = function(p)
            Mode.skipEvolution(p)
        end,
        showUI = showUI ~= false,
    })
    return rolled
end

---极简装备点击：购买（Lv.0->1）或金币升级（Lv.1..9->+1）
function Mode.buyOrUpgradeEquip(pid, slotKey)
    if not _state or Match.isOver() or _state.floor <= 0 then
        return false, "not_in_match"
    end
    local gold = _state.stardust[pid] or 0
    if slotKey == "forge" then
        if not SpireEquip.isComplete(pid) then return false, "not_complete" end
        local cost = Balance.survival.forgeCost
        if gold < cost then return false, "insufficient_gold", cost end
        if not Rewards.offer(pid, "forge") then return false, "unavailable" end
        _state.stardust[pid] = gold - cost
        SpireWorld.syncGoldDisplay(pid, gold - cost)
        return true, { action = "forge", cost = cost }
    end
    local ok, res, needCost = SpireEquip.buyOrUpgrade(pid, slotKey, gold)
    if not ok then
        return false, res, needCost
    end
    _state.stardust[pid] = math.max(0, gold - (res.cost or 0))
    SpireWorld.syncGoldDisplay(pid, _state.stardust[pid])
    local hero = Entity.getHero(pid)
    if hero and Bridge.Unit.isAlive(hero) then
        SpireSkills.syncHeroBaseStats(hero)
        local hx, hy = Bridge.Unit.getXY(hero)
        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
            Bridge.Effect.timed([[common\models\VfxSpellHolyAura.mdx]], hx or 0, hy or 0, 0.55, 0.85, { core = false })
        end
    end
    SpireUI.refresh()
    return true, res
end

---属性商店购买/升级：底部 6 格行囊，支持三维装备与杀敌成长装备
function Mode.buyArmoryItem(pid, itemId)
    if not _state or Match.isOver() or _state.floor <= 0 then
        return false, "not_in_match"
    end
    local gold = _state.stardust[pid] or 0
    local ok, res, needCost = SpireArmory.buyOrUpgrade(pid, itemId, gold)
    if not ok then
        return false, res, needCost
    end
    _state.stardust[pid] = math.max(0, gold - (res.cost or 0))
    SpireWorld.syncGoldDisplay(pid, _state.stardust[pid])
    local hero = Entity.getHero(pid)
    if hero and Bridge.Unit.isAlive(hero) then
        SpireSkills.syncHeroBaseStats(hero)
        local hx, hy = Bridge.Unit.getXY(hero)
        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
            Bridge.Effect.timed([[common\models\VfxSpellHolyAura.mdx]], hx or 0, hy or 0, 0.5, 0.78, { core = false })
        end
    end
    SpireUI.refresh()
    return true, res
end

---兼容旧接口别名（避免遗留调用报 nil）
function Mode.shopPurchase(pid, kind, index)
    if kind == "equip" then
        local slot = SpireEquip.SLOTS[index or 1] or "weapon"
        return Mode.buyOrUpgradeEquip(pid, slot)
    end
    return false, "unsupported_in_survival"
end

---从大厅正式开战：进入 20 分钟无限刷潮开放战场
function Mode.beginClimb()
    if not _state or _state.floor > 0 then
        return false, "already_started"
    end
    for _, pid in ipairs(_state.humanPids) do
        if not unlocked(pid, _state.heroChoices[pid]) then return false, "first_clear_required" end
    end
    if _state.aiEnabled and not unlocked(_state.leaderPid, _state.aiHeroId) then return false, "first_clear_required" end
    local arena = RoomsCfg.byId.arena_main
    _state.floor = 1
    _state.started = true
    _state.soloStart = #_state.humanPids == 1 and not _state.aiEnabled
    _state.elapsedSec = 0
    _state.roomElapsed = 0
    _state.maxReachedFloor = 1
    _state.currentRoomId = "arena_main"
    _state.currentRoomKind = "survival_arena"

    SpireSkills.setRoomBounds(arena.combatBounds)
    if Bridge.Player.setCreepSleepEnabled then
        Bridge.Player.setCreepSleepEnabled(Bridge.Player.get(12), false)
    end

    for i = 1, #_state.humanPids do
        local pid = _state.humanPids[i]
        local hid = _state.heroChoices[pid] or Balance.defaultHeroId
        local hcfg = Balance.heroes[hid]
        local player = Bridge.Player.get(pid)
        local hero = HeroRegistry.spawnHero(player, {
            id = hid,
            x = arena.heroSpawn.x + (i - 1) * 90,
            y = arena.heroSpawn.y,
            useDefaultApplier = false,
        })
        SpireSkills.registerUnit(hero, { heroId = hid, pid = pid, isAI = false, attrKey = pid })
        SpireEquip.initPlayer(pid, hcfg.primary)
        SpireArmory.initPlayer(pid)
        grantInheritedPassive(pid, hid)
        syncEvolutionAttrSources(pid, hero)
        SpireSkills.syncHeroBaseStats(hero)
        watchPartyDefense(hero, pid)

        local rec = Meta.getRecord(pid) or {}
        _state.stardust[pid] = 120 + (tonumber(rec.talentGoldLv) or 0) * 50
        SpireWorld.syncGoldDisplay(pid, _state.stardust[pid])
    end
    Coop.reset(_state.humanPids)
    if Balance.difficulties[_state.difficulty].earlyElite then
        _state.eliteTimer = Balance.survival.horde.eliteInterval * 0.5
    end

    if #_state.humanPids == 1 and _state.aiEnabled then
        local aiHid = Balance.getPartnerHeroId(_state.aiHeroId, _state.heroChoices[_state.leaderPid])
        _state.aiEnabled, _state.aiHeroId = aiHid ~= nil, aiHid
        local aiRec = aiHid and AIPartner.spawn(_state.leaderPid, aiHid, arena.aiSpawn.x, arena.aiSpawn.y)
        if aiRec and aiRec.unit then
            watchPartyDefense(aiRec.unit, nil)
        end
    end

    SpireWorld.clearRoomVisuals()
    SpireWorld.spawnArenaFountains(arena)
    Astra.spawn(arena, _state.humanPids)
    SpireWorld.focusCameraOnRoom(_state.humanPids, "arena_main")

    Arena.startRoom({
        scope = ARENA_SCOPE,
        owner = Bridge.Player.get(12),
        waves = {},
        autoClear = false,
    })

    Mode.spawnHordeWave(Balance.survival.horde.initialBatchCount or 8, false, { innerRing = true })

    if Mode.procedure then
        Mode.procedure:transition("room_combat", { floor = 1, roomId = "arena_main", kind = "survival_arena" })
    end
    SpireUI.onPhaseChanged("room_combat")
    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        Bridge.Player.broadcast("|cffffd24a【尸潮来袭】|r先用 Q 清前排，普攻每第三击震荡并回 8 蓝。25 秒后追猎悬赏精英，30 杀可进化。", 6.5)
    end
    return true, "room_combat"
end

---为 Boss 50% 锁血护盾拦截（防超额单发秒杀跳过二阶段）
function Mode.applyBossDamageGuard(target, incomingDmg)
    if not _state or not Entity.hasTag or not Entity.hasTag(target, "boss") then
        return incomingDmg
    end
    local bcfg = _state.activeBossCfg
    if target ~= _state.activeBoss or not bcfg or not bcfg.phaseShieldPct then
        return incomingDmg
    end
    local maxHp = Bridge.Unit.getMaxHp(target) or bcfg.hp
    local curHp = Bridge.Unit.getHp(target) or maxHp
    local threshold = math.floor(maxHp * bcfg.phaseShieldPct)
    if #_state.bossCores > 0 then incomingDmg = incomingDmg * 0.55 end
    -- 同一帧多段攻击在 0.5 秒主循环生成核心前不可穿过锁血线。
    if _state.bossPhaseTriggered and not _state.bossCorePhase then return 0 end

    if not _state.bossPhaseTriggered and (curHp - incomingDmg) <= threshold then
        _state.bossPhaseTriggered = true
        _state.bossShieldRemain = math.floor(maxHp * (bcfg.shieldHpPct or 0.22))
        EventBus.emit("ON_BOSS_PHASE_SHIELD", {
            elapsedSec = _state.elapsedSec, boss = target, shield = _state.bossShieldRemain,
        })
        return math.max(0, curHp - threshold)
    end

    if _state.bossPhaseTriggered and _state.bossShieldRemain > 0 then
        local absorb = math.min(_state.bossShieldRemain, incomingDmg)
        _state.bossShieldRemain = _state.bossShieldRemain - absorb
        if _state.bossShieldRemain <= 0 then
            EventBus.emit("ON_BOSS_SHIELD_BROKEN", { elapsedSec = _state.elapsedSec, boss = target })
        end
        return incomingDmg - absorb
    end
    return incomingDmg
end

local function buildEliteSpec(seedIdx, eliteIdx)
    local affixes = RoomsCfg.eliteAffixes or {}
    if #affixes == 0 then
        return nil
    end
    return affixes[((seedIdx + (eliteIdx or 1) - 1) % #affixes) + 1]
end

local function pickEliteArchetype(act, seedIdx, eliteIdx)
    local map = RoomsCfg.eliteArchetypes
    if not map then
        return nil
    end
    local a = math.min(3, math.max(1, act or 1))
    local pool = (RoomsCfg.elitePoolsByAct and RoomsCfg.elitePoolsByAct[a]) or RoomsCfg.eliteArchetypeOrder
    if not pool or #pool == 0 then
        return nil
    end
    local idx = ((seedIdx + (eliteIdx or 1) - 1) % #pool) + 1
    return map[pool[idx]]
end

local function pickAttackTargetXY(room)
    if _state and _state.humanPids then
        for i = 1, #_state.humanPids do
            local h = Entity.getHero(_state.humanPids[i])
            if h and Bridge.Unit.isAlive(h) then
                local hx, hy = Bridge.Unit.getXY(h)
                if hx ~= nil and hy ~= nil then
                    return hx, hy
                end
            end
        end
    end
    return room.heroSpawn.x, room.heroSpawn.y
end

local function applyLeech(source, damage)
    local skill = SpireSkills.getState(source)
    if not skill or not Bridge.Unit.isAlive(source) then return end
    local rate = AttrManager.getTotal(skill.attrKey).leech or 0
    if rate <= 0 then return end
    local hp = Bridge.Unit.getHp(source)
    local heal = math.min(Bridge.Unit.getMaxHp(source) - hp, math.floor(damage * rate / 100))
    if heal > 0 then
        Bridge.Unit.setHp(source, hp + heal)
        if not skill.isAI then Coop.recordHeal(skill.pid, heal) end
    end
end

local function absorbEliteShield(target, amount)
    if amount <= 0 or not Entity.hasTag(target, "elite") then return amount end
    for _, rec in ipairs(_state.eliteRecords) do
        if rec.unit == target and rec.shieldRemain > 0 then
            local absorbed = math.min(rec.shieldRemain, amount)
            rec.shieldRemain = rec.shieldRemain - absorbed
            if rec.shieldRemain <= 0 and Bridge.Unit.isAlive(target) then
                BuffManager.apply(target, { key = "elite_shield_break", duration = 1.5, pausesUnit = true })
                local x,y = Bridge.Unit.getXY(target)
                if Bridge.Effect.floatText then
                    Bridge.Effect.floatText("|cff5ce1e6破盾眩晕|r", x, y, {size=0.019, lifespan=1.4})
                end
            end
            return amount - absorbed
        end
    end
    return amount
end

local function watchEnemyNativeHit(u, isBoss)
    return CombatNative.watchUnit(u, function(amount, source, target)
        if not amount or amount <= 0 then
            return
        end
        local attackRaw = amount
        local finalDmg = amount * Tactics.mult(source, target) * SpireSkills.basicHitMultiplier(source)
        local isPhysCrit = false
        if source ~= nil and Entity.hasTag and Entity.hasTag(source, "hero") then
            local st = SpireSkills.getState(source)
            local stats = st and AttrManager.getTotal(st.attrKey) or nil
            if st and not st.isAI then
                finalDmg = finalDmg * (Entity.hasTag(target, "elite") and Balance.combat.autoEliteMult or Balance.combat.autoMult)
            end
            if stats ~= nil then
                local triggered, mult = Damage.rollPhysicalCrit(stats)
                if triggered and mult > 1 then
                    isPhysCrit = true
                    attackRaw = amount * mult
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
        if isBoss then
            if _state.bossStaggerRemain > 0 then finalDmg = finalDmg * 1.35 end
            finalDmg = Mode.applyBossDamageGuard(target, finalDmg * BossAI.getBossVulnerabilityMult())
        end
        finalDmg = absorbEliteShield(target, finalDmg)
        local delta = finalDmg - amount
        if delta < -0.5 then
            CombatNative.applyDamageAbsorption(target, amount, -delta, false)
        elseif delta >= 1 and Bridge.Unit.isAlive(target) and source ~= nil then
            Damage.fire({
                source = source,
                target = target,
                amount = delta,
                type = Damage.TYPE_TRUE,
                fromNativeAttack = true,
                silent = true,
            })
        end
        if source ~= nil and Entity.hasTag and Entity.hasTag(source, "hero") and finalDmg >= 1 then
            local srcPid = Entity.getHeroPid(source)
            applyLeech(source, finalDmg)
            SpireSkills.onBasicHit(source, target, attackRaw)
            Resonance.attack(_state.resonance[srcPid], source, target, amount)
            Damage.showFloatText(target, finalDmg, {
                isCrit = isPhysCrit,
                critKind = "physical",
            })
            if srcPid ~= nil then
                Coop.recordDamage(srcPid, finalDmg, isPhysCrit)
            end
        end
    end)
end

local function removeEliteLabel(rec)
    if rec.label then Bridge.Effect.destroyLabel(rec.label) end
    rec.label = nil
end

local function labelElite(rec, bounty)
    removeEliteLabel(rec)
    if not Bridge.Effect.staticLabel then return end
    local x, y = Bridge.Unit.getXY(rec.unit)
    local title = (bounty and "|cffffce55悬赏" or "|cffffda89精英") .. "·|r|cff"
        .. rec.affix.color .. rec.affix.name .. "|r"
    rec.label = Bridge.Effect.staticLabel(title, x-63, y, {size=0.017, z=172, g=255, b=255})
end

local function setupSpawnedEnemy(u, room, sstats, opts)
    if not u or u == 0 then
        return
    end
    opts = opts or {}
    if Bridge.Unit.prepareCreep then Bridge.Unit.prepareCreep(u) end
    local eliteAction
    Entity.addTag(u, "enemy")
    if _state then
        local ePhys = opts.physRes
        local eMag = opts.magRes
        if ePhys == nil then
            local basePhys = sstats and sstats.physRes or 4
            local baseMag = sstats and sstats.magRes or 3
            ePhys = opts.isBoss and math.floor(basePhys * 1.4 + 6)
                or (opts.affix and math.floor(basePhys * 1.25 + 3) or basePhys)
            eMag = opts.isBoss and math.min(45, baseMag + 8)
                or (opts.affix and math.min(45, baseMag + 5) or baseMag)
        end
        AttrManager.setSource(u, "enemy_base", {
            physRes = ePhys + (opts.affix and opts.affix.armorBonus or 0),
            magRes = (eMag or 0) + (opts.affix and opts.affix.magBonus or 0),
        })
        if Balance.combat.useCustomResist and Bridge.Unit.setArmor then
            Bridge.Unit.setArmor(u, 0)
        end
    end
    if opts.isBoss then
        Entity.addTag(u, "boss")
    elseif opts.affix then
        Entity.addTag(u, "elite")
        local affix = opts.affix
        if affix.spdBonus and Bridge.Unit.setMoveSpeed and Bridge.Unit.getMoveSpeed then
            pcall(Bridge.Unit.setMoveSpeed, u, math.min(522, (Bridge.Unit.getMoveSpeed(u) or 280) + affix.spdBonus))
        end
        local rec = {unit=u, affix=affix, timer=0, bounty=opts.bounty,
            shieldRemain=math.floor(Bridge.Unit.getMaxHp(u) * (affix.shieldPct or 0))}
        _state.eliteRecords[#_state.eliteRecords + 1] = rec
        labelElite(rec, opts.bounty)
        if Bridge.Unit.setScale then Bridge.Unit.setScale(u, 1.24, 1.24, 1.24) end
        if opts.archetype and _state then
            eliteAction = EliteAI.register(u, {
                archetypeId = opts.archetype.id,
                room = room,
                scope = ARENA_SCOPE,
                humanPids = _state.humanPids,
                atk = opts.eliteAtk,
            })
        end
    end
    local unwatch = watchEnemyNativeHit(u, opts.isBoss)
    if not opts.isBoss and type(Bridge.Unit.issueAttackMove) == "function" then
        local ax, ay = pickAttackTargetXY(room)
        Bridge.Unit.issueAttackMove(u, ax, ay)
    end
    if _state and _state.roomEnemies then
        _state.roomEnemies[#_state.roomEnemies + 1] = u
    end
    if _state then
        _state.enemyMeta = _state.enemyMeta or {}
        _state.enemyMeta[u] = {
            unwatch = unwatch,
            elite = eliteAction,
            kind = opts.isBoss and "boss" or (opts.affix and "elite" or "normal"),
            gold = opts.goldReward or (sstats and sstats.killGold or 12),
            exp = opts.expReward or (sstats and sstats.killExp or 20),
        }
    end
end

-- 进攻旧坐标后可能停在空地。仅空闲怪重新追击，首领与精英蓄力由专属 AI 控制。
local function resumeIdlePursuit(dt)
    local U = Bridge.Unit
    if not U.isIdle or not U.issueAttackMove then return end
    _state.pursuitTimer = _state.pursuitTimer + dt
    if _state.pursuitTimer < 1.5 then return end
    _state.pursuitTimer = _state.pursuitTimer % 1.5
    local targets = {}
    for _, pid in ipairs(_state.humanPids) do
        local hero = Entity.getHero(pid)
        if hero and U.isAlive(hero) then
            local x, y = U.getXY(hero)
            targets[#targets+1] = {x=x, y=y}
        end
    end
    if #targets == 0 then return end
    for _, u in ipairs(Entity.listByTag("enemy")) do
        local meta = _state.enemyMeta[u]
        local canPursue = meta and meta.kind ~= "boss" and not (meta.elite and meta.elite.activeAction)
        if (canPursue or Entity.hasTag(u, "summon")) and U.isAlive(u)
            and U.isIdle(u) and not BuffManager.isPaused(u) then
            local x, y = U.getXY(u)
            local goal, best
            for _, pos in ipairs(targets) do
                local d = (pos.x - x)^2 + (pos.y - y)^2
                if not best or d < best then goal, best = pos, d end
            end
            U.issueAttackMove(u, goal.x, goal.y)
        end
    end
end

-- 普通潮与首领共用安全间距，实际选点策略各自独立。
local function spawnClearance(room)
    local avoid = {}
    local function reserve(x, y, radius)
        avoid[#avoid + 1] = { x = x, y = y, r2 = radius * radius }
    end
    local function avoidUnit(u, radius)
        if u and Bridge.Unit.isAlive(u) then
            local x, y = Bridge.Unit.getXY(u)
            reserve(x, y, radius)
        end
    end
    for i = 1, #room.fountains do
        local f = room.fountains[i]
        reserve(f.x, f.y, 440)
    end
    for i = 1, #_state.humanPids do avoidUnit(Entity.getHero(_state.humanPids[i]), 480) end
    avoidUnit(AIPartner.getUnit(), 480)
    for i = 1, #_state.roomEnemies do avoidUnit(_state.roomEnemies[i], 144) end

    local function free(x, y)
        for _, d in ipairs(room.diagonalProps) do
            if (math.abs(x) - d)^2 + (math.abs(y) - d)^2 < 192^2 then return false end
        end
        for i = 1, #avoid do
            local p = avoid[i]
            if (x - p.x)^2 + (y - p.y)^2 < p.r2 then return false end
        end
        return true
    end
    return free, reserve
end

local function planHordePositions(room)
    local free, reserve = spawnClearance(room)
    return function()
        for _ = 1, 64 do
            local n = _state.sectorCursor
            _state.sectorCursor = n + 1
            local q = n % 4
            local cell = (math.floor(n / 4) * 7 + q * 5) % 16
            local sx = q % 2 == 0 and 1 or -1
            local sy = (q == 0 or q == 3) and 1 or -1
            for k = 0, 8 do
                local j = (cell + q + math.floor(n / 64) * 4 + k * 5) % 9
                local x = sx * (300 + (cell % 4) * 600 + (j % 3 - 1) * 180)
                local y = sy * (300 + math.floor(cell / 4) * 600 + (math.floor(j / 3) - 1) * 180)
                if free(x, y) then
                    reserve(x, y, 144)
                    return x, y
                end
            end
        end
    end
end

-- 首领在队长附近入场；队长倒地时按同步玩家顺序寻找存活队友。
-- 独立于刷潮游标，先找未占用的格子，拥挤时仍保留全部安全间距。
local function bossPosition(room)
    local free = spawnClearance(room)
    local bounds = room.combatBounds
    local occupied = {}
    local function cell(x, y)
        return math.floor(x / 600) .. "/" .. math.floor(y / 600)
    end
    for _, u in ipairs(_state.roomEnemies) do
        if Bridge.Unit.isAlive(u) then occupied[cell(Bridge.Unit.getXY(u))] = true end
    end
    local function near(pid)
        local hero = Entity.getHero(pid)
        if not hero or not Bridge.Unit.isAlive(hero) then return end
        local hx, hy = Bridge.Unit.getXY(hero)
        local fallbackX, fallbackY
        for _, radius in ipairs({600, 720, 510, 840}) do
            for i = 0, 15 do
                local a = i * math.pi / 8
                local x = math.floor(hx + radius * math.cos(a) + 0.5)
                local y = math.floor(hy + radius * math.sin(a) + 0.5)
                if x >= bounds.minX + 280 and x <= bounds.maxX - 280
                    and y >= bounds.minY + 280 and y <= bounds.maxY - 280
                    and free(x, y) and (not Bridge.Unit.canStandAt or Bridge.Unit.canStandAt(x, y)) then
                    if not occupied[cell(x, y)] then return x, y end
                    if not fallbackX then fallbackX, fallbackY = x, y end
                end
            end
        end
        return fallbackX, fallbackY
    end
    local x, y = near(_state.leaderPid)
    if x then return x, y end
    for _, pid in ipairs(_state.humanPids) do
        if pid ~= _state.leaderPid then
            x, y = near(pid)
            if x then return x, y end
        end
    end
end

function Mode.spawnHordeWave(countOverride, includeElite, opts)
    if not _state or Match.isOver() or _state.floor <= 0 then
        return {}
    end
    opts = opts or {}
    local room = RoomsCfg.byId.arena_main
    local hasAI = AIPartner.getUnit() ~= nil
    local sstats = Balance.getSurvivalStats(_state.elapsedSec, _state.difficulty, #_state.humanPids, hasAI)
    local aliveNow = Arena.aliveCount(ARENA_SCOPE)
    -- 悬赏允许临时多出两名精英，避免满场时整个事件没有目标。
    local canSpawn = math.max(0, sstats.maxAlive + (opts.bounty and 2 or 0) - aliveNow)
    if canSpawn <= 0 then
        return {}
    end
    local eliteCount = includeElite and 1 or 0
    local wantNorm = math.min(canSpawn - eliteCount, countOverride or sstats.batchCount)
    local mobPool = RoomsCfg.mobPoolsByAct[sstats.act] or RoomsCfg.mobPoolsByAct[1]
    local nextPosition = planHordePositions(room)
    -- 仅为短程扇扫调近开场两排，中心对齐同步队伍的出生点。
    local closeOpening = false
    if opts.innerRing then
        for _, pid in ipairs(_state.humanPids) do
            local hero = Balance.heroes[_state.heroChoices[pid]]
            local q = hero and hero.skills.q
            if q and q.halfAngle and q.castRange < 350 then closeOpening = true end
        end
    end
    local waves = {}
    for i = 1, wantNorm do
        _state.spawnCursor = (_state.spawnCursor or 0) + 1
        local cur = _state.spawnCursor
        local posX, posY
        local hp = sstats.mobHp
        if opts.innerRing then
            local column = (i - 1) % 4
            local row = math.floor((i - 1) / 4)
            if closeOpening then
                posX = room.heroSpawn.x + (#_state.humanPids - 1) * 45 + (column - 1.5) * 80
                posY = room.heroSpawn.y + 148 + row * 80
            else
                posX = room.heroSpawn.x + (column - 1.5) * 85
                posY = room.heroSpawn.y + 350 + row * 100
            end
            hp = math.floor(hp * Balance.survival.horde.openingHpRatio)
        elseif (opts.reinforcement == 1 and i == 1) or (opts.reinforcement == 2 and i == wantNorm) then
            -- 两次增援分别从左、右前方衔接首波连斩。
            posX = room.heroSpawn.x + (opts.reinforcement == 1 and -420 or 420)
            posY = room.heroSpawn.y + 360
        else
            posX, posY = nextPosition()
            if not posX then break end
        end
        if opts.reinforcement then
            hp = math.floor(hp * Balance.survival.horde.reinforcementHpRatio)
        end
        local uid = mobPool[((cur - 1) % #mobPool) + 1]
        local role = RoomsCfg.mobRoles[uid] or "melee"
        local profile = RoomsCfg.mobProfiles[role]
        waves[#waves + 1] = {
            unitType = uid,
            count = 1,
            x = posX,
            y = posY,
            -- 首轮增援后再拉开血量差，保留全英雄裸装清场的开局。
            hp = (opts.innerRing or opts.reinforcement) and hp or math.floor(hp * profile.hp),
            dmg = math.floor(sstats.mobAtk * profile.atk),
            speed = profile.speed,
            scale = profile.scale,
            armor = sstats.armor,
            tags = { enemy = true, [role] = true },
        }
    end
    local aff, arch, eAtk = nil, nil, nil
    if eliteCount > 0 then
        _state.spawnCursor = (_state.spawnCursor or 0) + 1
        local cur = _state.spawnCursor
        local ex, ey = nextPosition()
        if not ex then return {}, false end
        _state.eliteCursor = (_state.eliteCursor or 0) + 1
        aff = buildEliteSpec(_state.eliteCursor - 1, 1)
        arch = pickEliteArchetype(sstats.act, _state.eliteCursor - 1, 1)
        eAtk = math.floor(sstats.mobAtk * sstats.eliteAtkMult * ((aff and aff.atkMult) or 1.0))
        waves[#waves + 1] = {
            unitType = (arch and arch.unitType) or mobPool[#mobPool],
            count = 1,
            x = ex,
            y = ey,
            hp = math.max(120, math.floor(sstats.mobHp * sstats.eliteHpMult * ((aff and aff.hpMult) or 1.0))),
            dmg = eAtk,
            armor = sstats.armor + ((aff and aff.armorBonus) or 0),
            tags = { enemy = true, elite = true },
        }
    end
    local spawned = Arena.spawnWave(ARENA_SCOPE, waves, Bridge.Player.get(12))
    local spawnedElite = false
    for i = 1, #spawned do
        local isEl = Entity.hasTag(spawned[i], "elite")
        spawnedElite = spawnedElite or isEl
        setupSpawnedEnemy(spawned[i], room, sstats, {
            affix = isEl and aff or nil,
            bounty = isEl and opts.bounty,
            archetype = isEl and arch or nil,
            eliteAtk = isEl and eAtk or nil,
            -- 增加怪量后收紧单怪收益，保留第一分钟的升级和首轮进化节奏。
            goldReward = isEl and (sstats.killGold * 3) or math.floor(sstats.killGold * 0.8),
            expReward = isEl and (sstats.killExp * 2) or math.floor(sstats.killExp * (sstats.minute == 1 and 1 or 0.75)),
        })
    end
    return spawned, spawnedElite
end

---生成定时首领（1～4）或额外邀请的蕾咪（"remi"）。
function Mode.spawnScheduledBoss(bossIdx)
    if not _state or Match.isOver() then
        return nil
    end
    local sched = bossIdx == "remi" and Balance.survival.remi or Balance.survival.bossSchedule[bossIdx]
    if not sched or (_state.activeBossCfg and _state.activeBossCfg.optional)
        or (sched.optional and (_state.activeBoss or _state.remiAttempted or _state.floor <= 0)) then
        return nil
    end
    local room = RoomsCfg.byId.arena_main
    local diff = Balance.difficulties[_state.difficulty or 1] or Balance.difficulties[1]
    local hasAI = AIPartner.getUnit() ~= nil
    local party = Balance.getPartyScale(#_state.humanPids, hasAI)
    local bossScale = Balance.survival.bossPartyHp[#_state.humanPids] or party.hp
    local scaledHp = math.max(500, math.floor(sched.hp * diff.hpMult * bossScale))
    local scaledAtk = math.max(20, math.floor(sched.atk * diff.atkMult * party.atk))

    local bx, by = bossPosition(room)
    if not bx then return nil end
    local spawned = Arena.spawnWave(ARENA_SCOPE, {
        {
            unitType = sched.id,
            count = 1,
            x = bx,
            y = by,
            hp = scaledHp,
            dmg = scaledAtk,
            armor = sched.armor or 8,
            scale = sched.scale,
            tags = { enemy = true, boss = true },
        },
    }, Bridge.Player.get(BOSS_PID))
    local boss = spawned[1]
    if not boss then
        return nil
    end

    local bcfg = {
        id = sched.id,
        name = sched.name,
        act = sched.act,
        optional = sched.optional,
        isFinal = sched.isFinal == true,
        hp = scaledHp,
        atk = scaledAtk,
        armor = sched.armor,
        physRes = math.floor((sched.armor or 6) * 3.0),
        magRes = math.min(45, math.floor((sched.armor or 6) * 1.8)),
        shockMult = sched.shockMult or 2.15,
        phaseShieldPct = sched.phaseShieldPct,
        shieldHpPct = sched.shieldHpPct,
        goldReward = sched.goldReward or 500,
    }
    _state.activeBoss = boss
    _state.activeBossCfg = bcfg
    if sched.optional then
        _state.remiAttempted = true
    else
        _state.bossesSpawned = bossIdx
    end
    _state.finalPhase = nil
    _state.bossPhaseTriggered = false
    _state.bossStaggerRemain = 0
    _state.bossShieldRemain = 0
    _state.bossCorePhase = false
    _state.bossCores = {}

    local sstats = Balance.getSurvivalStats(_state.elapsedSec, _state.difficulty, #_state.humanPids, hasAI)
    setupSpawnedEnemy(boss, room, sstats, {
        isBoss = true,
        physRes = bcfg.physRes,
        magRes = bcfg.magRes,
        goldReward = bcfg.goldReward,
        expReward = sstats.killExp * 8,
    })

    BossAI.start(boss, (sched.act or 1) * 5, room, _state.humanPids, {
        act = sched.act or 1,
        mobHp = sstats.mobHp,
        boss = bcfg,
    })

    if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
        Bridge.Effect.timed([[common\models\VfxShockwaveRing.mdx]], bx, by, 1.0, 2.2, { core = true })
    end
    if Bridge.Player and Bridge.Player.shakeAll then
        Bridge.Player.shakeAll(10, 14, 0.35)
    end
    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        if sched.optional then
            Bridge.Player.broadcast("|cffff7397【红月夜宴】|r蕾咪应邀降临。避开星阵，半血后小心红月。下位首领登场时退场。", 5.5)
        else
            local prefix = sched.isFinal and "|cffff3333【终焉降临 · 最终首领】|r" or "|cffff6644【首领降临！】|r"
            Bridge.Player.broadcast(string.format("%s%s 已降临战场！（%d/4）", prefix, sched.name, bossIdx), 5.5)
        end
    end
    SpireUI.refresh()
    return boss
end

-- 手动与定时共用一个入口。接收端重新核对序号，防止延迟到达的旧点击召出下一只。
local function advanceBoss(expected)
    if not _state or _state.floor <= 0 or Match.isOver() or _state.victoryCleared then return false end
    local index = _state.bossesSpawned + 1
    if _state.activeBoss or _state.bossesKilled ~= index - 1 or expected ~= index
        or not Balance.survival.bossSchedule[index] then return false end
    local boss = Mode.spawnScheduledBoss(index)
    if not boss then return false end
    if Bridge.Player.pingObjective then Bridge.Player.pingObjective(Bridge.Unit.getXY(boss)) end
    return true
end

-- 共用首领血条和战斗状态。退场不走死亡/掉落路径，也不推迟主线。
local function dismissRemi()
    local u = _state.activeBoss
    local meta = _state.enemyMeta[u]
    BossAI.clear()
    if meta and meta.unwatch then meta.unwatch() end
    _state.enemyMeta[u] = nil
    _state.activeBoss, _state.activeBossCfg = nil, nil
    for i = #_state.roomEnemies, 1, -1 do
        if _state.roomEnemies[i] == u then table.remove(_state.roomEnemies, i); break end
    end
    BuffManager.removeAll(u)
    AttrManager.clearTarget(u)
    Arena.detachUnit(u)
    Entity.unregister(u)
    Bridge.Unit.remove(u)
    Bridge.Player.broadcast("红月消隐，蕾咪已退场。主线进度保持不变。", 3.5)
end

local function challengeRemi(player, leave)
    if not _state or Match.isOver() or _state.floor <= 0 then return end
    local nextBoss = Balance.survival.bossSchedule[_state.bossesSpawned + 1]
    if Bridge.Player.idOf(player) ~= _state.leaderPid then
        Bridge.Player.msg(player, "仅队长可邀请或送别蕾咪。", 2.5)
    elseif leave then
        if _state.activeBossCfg and _state.activeBossCfg.optional then dismissRemi() end
        SpireUI.refresh()
    elseif _state.remiAttempted then
        Bridge.Player.msg(player, "每局限邀一次。挑战中输入 -remi off 可送别蕾咪。", 3)
    elseif _state.activeBoss or not nextBoss or nextBoss.time <= _state.elapsedSec then
        Bridge.Player.msg(player, "请在两场首领战之间输入 -remi。", 3)
    else
        local u = Mode.spawnScheduledBoss("remi")
        if u and Bridge.Player.pingObjective then Bridge.Player.pingObjective(Bridge.Unit.getXY(u)) end
    end
end

local function challengeBoss(player, expected)
    if not _state or Match.isOver() or _state.floor <= 0 then return end
    if Bridge.Player.idOf(player) ~= _state.leaderPid then
        Bridge.Player.msg(player, "仅队长可提前召唤首领。", 2.5)
    elseif _state.activeBoss then
        Bridge.Player.msg(player, "击败当前首领后即可继续挑战。", 2.5)
    elseif not advanceBoss(expected) then
        Bridge.Player.msg(player, "本次挑战未生效，请查看当前首领进度。", 2.5)
    end
end

---检查圣泉恢复与终焉核心阶段。
local function checkFountainsAndCores(dt)
    local room = RoomsCfg.byId.arena_main
    local fRad = (Balance.survival.horde and Balance.survival.horde.fountainRadius) or 260
    local r2 = fRad * fRad
    local hpRate = (Balance.survival.horde and Balance.survival.horde.fountainHpPctPerSec) or 0.12
    local mpRate = (Balance.survival.horde and Balance.survival.horde.fountainMpPctPerSec) or 0.15

    local allies = {}
    for i = 1, #_state.humanPids do
        local h = Entity.getHero(_state.humanPids[i])
        if h and Bridge.Unit.isAlive(h) then
            allies[#allies + 1] = h
        end
    end
    local ai = AIPartner.getUnit()
    if ai and Bridge.Unit.isAlive(ai) then
        allies[#allies + 1] = ai
    end

    for i = 1, #allies do
        local u = allies[i]
        local ux, uy = Bridge.Unit.getXY(u)
        for fi = 1, #room.fountains do
            local f = room.fountains[fi]
            local dx, dy = (ux or 0) - f.x, (uy or 0) - f.y
            if dx * dx + dy * dy <= r2 and not BossAI.isFountainSealed(fi) then
                local mh = Bridge.Unit.getMaxHp(u) or 600
                local ch = Bridge.Unit.getHp(u) or mh
                if ch < mh then
                    Bridge.Unit.setHp(u, math.min(mh, ch + math.max(1, math.floor(mh * hpRate * dt))))
                end
                local st = SpireSkills.getState(u)
                if st and (st.mana or 0) < (st.maxMana or 0) then
                    st.mana = math.min(st.maxMana, st.mana + st.maxMana * mpRate * dt)
                end
                local lastT = _state.fountainMsgTimer[u] or -99
                if (_state.elapsedSec - lastT) >= 2.5 and Bridge.Effect and type(Bridge.Effect.floatText) == "function" then
                    _state.fountainMsgTimer[u] = _state.elapsedSec
                    Bridge.Effect.floatText("|cff4ade80圣泉恢复|r", ux or f.x, uy or f.y, { r = 74, g = 222, b = 128, size = 0.020, lifespan = 1.0 })
                end
                break
            end
        end
    end

    -- 最终 Boss <= 60% 血量召唤 2 枚共振核心
    if _state.activeBoss and Bridge.Unit.isAlive(_state.activeBoss)
        and _state.activeBossCfg and _state.activeBossCfg.isFinal
        and not _state.bossCorePhase then
        local boss = _state.activeBoss
        local bmh = Bridge.Unit.getMaxHp(boss) or 1000
        local bch = Bridge.Unit.getHp(boss) or bmh
        if bmh > 0 and (bch / bmh) <= 0.60 then
            _state.bossCorePhase = true
            local sstats = Balance.getSurvivalStats(_state.elapsedSec, _state.difficulty, #_state.humanPids, AIPartner.getUnit() ~= nil)
            local coreHp = math.max(600, math.floor(sstats.mobHp * 2.4))
            local offsets = { { -380, 140 }, { 380, 140 } }
            local bx, by = Bridge.Unit.getXY(boss)
            bx, by = bx or 0, by or 0
            for ci = 1, 2 do
                local cx = math.max(-2400, math.min(2400, bx + offsets[ci][1]))
                local cy = math.max(-2400, math.min(2400, by + offsets[ci][2]))
                local core = Bridge.Unit.create(Bridge.Player.get(12), Bridge.Util.s2id("nRes"), cx, cy, 270)
                if core and core ~= 0 then
                    if Bridge.Unit.setMaxHp then Bridge.Unit.setMaxHp(core, coreHp, true) end
                    if Bridge.Unit.setBaseDamage then Bridge.Unit.setBaseDamage(core, 1) end
                    if Bridge.Unit.setMoveSpeed then pcall(Bridge.Unit.setMoveSpeed, core, 0) end
                    if Bridge.Unit.setScale then pcall(Bridge.Unit.setScale, core, 1, 1, 1) end
                    Entity.register(core, { kind = "boss_core", scope = ARENA_SCOPE, tags = { enemy = true, boss_core = true } })
                    _state.bossCores[#_state.bossCores + 1] = { unit = core }
                end
            end
            if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
                Bridge.Player.broadcast("|cffff5555【终焉二阶段！】|r共振核心令魔王减伤 45%，击破两枚可令其眩晕易伤！", 5.5)
            end
        end
    end
end

---推进生存战场单帧逻辑（可供 0.5s 主定时器与单元测试直接驱动）
function Mode.stepSimulation(dt)
    if not _state or Match.isOver() or _state.floor <= 0 then
        return
    end
    local stepDt = dt or 0.5
    SpireSkills.tick(stepDt)
    _state.elapsedSec = (_state.elapsedSec or 0) + stepDt
    _state.roomElapsed = _state.elapsedSec
    _state.maxReachedFloor = math.max(1, math.min(20, math.floor(_state.elapsedSec / 60) + 1))
    Coop.setRoomElapsed(_state.elapsedSec)

    if (_state.bossStaggerRemain or 0) > 0 then
        _state.bossStaggerRemain = math.max(0, _state.bossStaggerRemain - stepDt)
    end

    Coop.tickRescue(stepDt, _state.humanPids)
    if Mode.checkPartyDefeat() then
        return
    end
    for _, pid in ipairs(_state.humanPids) do
        Tactics.tick(Entity.getHero(pid), stepDt)
        if Match.isOver() then return end
        Resonance.tick(_state.resonance[pid], Entity.getHero(pid), _state.elapsedSec)
        if Match.isOver() then return end
    end

    -- 1. 检测定时 Boss 降临 (5 / 10 / 15 / 20 分钟)
    local sched = Balance.survival.bossSchedule
    local nextIdx = _state.bossesSpawned + 1
    if _state.activeBossCfg and _state.activeBossCfg.optional
        and sched[nextIdx] and _state.elapsedSec >= sched[nextIdx].time then dismissRemi() end
    if not _state.activeBoss and sched[nextIdx] and _state.elapsedSec >= sched[nextIdx].time then
        advanceBoss(nextIdx)
    end

    -- 2. 驱动当前在场 Boss AI
    if _state.activeBoss and Bridge.Unit.isAlive(_state.activeBoss) then
        BossAI.tick(stepDt, _state)
    end

    FieldEvents.tick(_state, stepDt, Mode.spawnHordeWave)

    -- 3. 持续刷潮与精英生成（最后最终 Boss 已降临后减缓小怪刷新但保持压迫感）
    local hordeCfg = Balance.survival.horde
    _state.spawnTimer = (_state.spawnTimer or 0) + stepDt
    _state.eliteTimer = (_state.eliteTimer or 0) + stepDt
    local phase = _state.elapsedSec % 60
    local interval = hordeCfg.spawnInterval
    if _state.bossesSpawned >= #sched or phase >= 50 then
        interval = interval * 1.8
    elseif phase >= 15 and phase < 35 then
        interval = interval * 0.6
    end
    if _state.spawnTimer >= interval then
        _state.spawnTimer = 0
        local opening = _state.elapsedSec <= hordeCfg.spawnInterval * 2
        local _, spawnedElite = Mode.spawnHordeWave(nil, _state.eliteTimer >= hordeCfg.eliteInterval,
            opening and { reinforcement = math.ceil(_state.elapsedSec / hordeCfg.spawnInterval) } or nil)
        if spawnedElite then _state.eliteTimer = 0 end
    end

    -- 4. 驱动精英技能与词缀（再生/元素盾/雷棘）
    EliteAI.tick(stepDt)
    resumeIdlePursuit(stepDt)
    for i = 1, #(_state.eliteRecords or {}) do
        local rec = _state.eliteRecords[i]
        if rec.unit and Bridge.Unit.isAlive(rec.unit) and rec.affix then
            if rec.bounty and not (_state.fieldEvent and _state.fieldEvent.targets[rec.unit]) then
                rec.bounty = false
                labelElite(rec, false)
            end
            rec.timer = (rec.timer or 0) + stepDt
            local k = rec.affix.key
            if k == "regenaura" then
                local emh = Bridge.Unit.getMaxHp(rec.unit) or 800
                local ech = Bridge.Unit.getHp(rec.unit) or emh
                if ech < emh then
                    Bridge.Unit.setHp(rec.unit, math.min(emh, ech + emh * rec.affix.regenPct * stepDt))
                end
            elseif k == "elementshield" and rec.timer >= 10.0 then
                rec.timer = 0
                local emh = Bridge.Unit.getMaxHp(rec.unit) or 800
                rec.shieldRemain = math.floor(emh * (rec.affix.shieldPct or 0.18))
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

    -- 5. 驱动四边圣泉 & 终焉共振核心
    checkFountainsAndCores(stepDt)

    -- 6. 检查是否到达杀敌进化阈值（自动弹出 3 选 1 进化窗口）
    for i = 1, #_state.humanPids do
        local pid = _state.humanPids[i]
        local kills = _state.evoKills[pid] or 0
        local need = _state.nextEvoKills[pid] or 30
        if Draft.getPending(pid) == nil and Rewards.canSelect(pid) then
            local queue = _state.relicQueue[pid]
            local offered
            if kills >= need then
                offered = Mode.triggerEvolutionDraft(pid, true)
            elseif #queue > 0 then
                offered = Rewards.offer(pid, table.remove(queue, 1))
            else
                local slot = _state.tacticsPicked[pid] + 1
                local due = Balance.survival.tacticalTimes[slot]
                if due and _state.elapsedSec >= due then
                    offered = Tactics.offer(pid, Rewards.canSelect)
                    if offered then _state.tacticsPicked[pid] = slot end
                end
            end
            if offered then
                local hero = Entity.getHero(pid)
                SpireSkills.addShield(hero, Bridge.Unit.getMaxHp(hero) * Balance.survival.draftShieldPct,
                    Balance.survival.draftShieldDuration)
            end
        end
    end

    -- 7. AI 伙伴持续步进（带自动随等级同步成长）
    local aiUnit = AIPartner.getUnit()
    if aiUnit and Bridge.Unit.isAlive(aiUnit) then
        local leader = Entity.getHero(_state.leaderPid)
        local lSt = leader and SpireSkills.getState(leader) or nil
        if lSt then
            SpireSkills.syncLevelTo(aiUnit, lSt.level or 1)
        end
        -- 冰牢是独立实体，不加入刷潮计数。破冰后恢复原战术。
        local fight = BossAI.getActiveState()
        local prison = fight and fight.prisons[1]
        local rescue = prison and prison.targetHero == leader and Bridge.Unit.isAlive(prison.unit)
        AIPartner.step(stepDt, { leader = leader, enemies = rescue and {prison.unit} or _state.roomEnemies })
    end
end

---原生复活仍待确认时，先让死亡事件退出。下一次同步步进再检查团灭。
function Mode.checkPartyDefeat(deadUnit)
    if not _state or Match.isOver() or _state.floor <= 0 then
        return false
    end
    for i = 1, #_state.humanPids do
        local pid = _state.humanPids[i]
        local h = Entity.getHero(pid)
        if h and (Bridge.Unit.isAlive(h) or Coop.isReviving(pid, h)) then
            return false
        end
    end
    local aiUnit = AIPartner.getUnit()
    if aiUnit and aiUnit ~= deadUnit and Bridge.Unit.isAlive(aiUnit) and not AIPartner.get().rescueUsedInRoom then
        return false
    end
    Bridge.Log.info("[团灭]", _state.elapsedSec, "players", #_state.humanPids,
        "AI", aiUnit ~= nil and Bridge.Unit.isAlive(aiUnit))
    Mode.finishMatch("defeat")
    return true
end

local function runTime()
    local seconds = math.floor(_state.elapsedSec or 0)
    return string.format("%02d:%02d", math.floor(seconds / 60), seconds % 60)
end

function Mode.triggerNativeEndGame()
    if not _state or not Match.isOver() or _state.nativeEnded or _state.ending then
        return false
    end
    local isVictory = (_state.matchOutcome == "victory") or (_state.victoryCleared == true)
    local archive = require "core.archive"
    local endMsg = isVictory
        and string.format("【破渊凯旋】用时 %s 斩杀终焉魔王，结算 +%d 塔魂。", runTime(), _state.matchShards or 0)
        or string.format("【防线失守】坚持 %s · 击杀 %d/4 首领，结算 +%d 塔魂。", runTime(), _state.bossesKilled or 0, _state.matchShards or 0)
    local pids = _state.settlePids or _state.humanPids or {}
    _state.ending = true
    _state.resultsSent = _state.resultsSent or {}
    for i = 1, #pids do
        local pid = pids[i]
        if not _state.resultsSent[pid] then
            local ok, sent = pcall(function()
                local status = archive.lastSaveSucceeded(pid) and "存档已同步" or "未能保存，请检查平台连接"
                return Bridge.Player.finishGame(Bridge.Player.get(pid), isVictory, endMsg .. "（" .. status .. "）", false)
            end)
            if ok and sent then
                _state.resultsSent[pid] = true
            else
                Bridge.Log.warn("[结算] 登记胜负失败", pid, sent)
            end
        end
    end
    local ok, ended = pcall(Bridge.Player.endGame)
    _state.ending = false
    _state.nativeEnded = ok and ended == true
    if not _state.nativeEnded then Bridge.Log.warn("[结算] 原生退出失败", ended) end
    return _state.nativeEnded
end

function Mode.finishMatch(outcome)
    if Match.isOver() then
        return
    end
    local effectiveCleared = (outcome == "victory") or (_state.victoryCleared == true)
    local diff = Balance.difficulties[_state.difficulty] or Balance.difficulties[1]
    local partyScale = Balance.getPartyScale(#_state.humanPids, AIPartner.getUnit() ~= nil)
    local mins = math.max(1, math.floor((_state.elapsedSec or 0) / 60))
    local shards = math.floor((mins * 15 + (_state.bossesKilled or 0) * 45 + (effectiveCleared and 180 or 0)) * diff.shardMult * (1 + partyScale.shardBonus))

    local mvp = Coop.computeMvpSummary(_state.humanPids) or ""
    local Archive = require "core.archive"
    local settlePids = {}
    for i = 1, #_state.humanPids do
        local pid = _state.humanPids[i]
        settlePids[#settlePids + 1] = pid
        local prevMax = tonumber(Archive.get(pid, "maxFloor")) or 0
        if mins > prevMax then
            Archive.set(pid, "maxFloor", mins)
        end
        if effectiveCleared then
            local prevAsc = tonumber(Archive.get(pid, "ascension")) or 1
            if _state.difficulty >= prevAsc then
                Archive.set(pid, "ascension", math.min(4, _state.difficulty + 1))
            end
        end
        _state.newTitles[pid] = Journal.settle(_state, pid, effectiveCleared)
        Archive.increment(pid, "soulShards", shards)
        if outcome ~= "victory" then
            if _state.victoryCleared then
                Meta.grantClear(pid, 1)
            else
                Archive.save(pid)
            end
        end
        if Bridge.Archive ~= nil and type(Bridge.Archive.reportStat) == "function" then
            local p = Bridge.Player.get(pid)
            Bridge.Archive.reportStat(p, "max_minutes", mins)
            Bridge.Archive.reportStat(p, "outcome", outcome)
        end
    end
    table.sort(settlePids)

    _state.matchOutcome = outcome
    _state.victoryCleared = effectiveCleared
    _state.matchShards = shards
    _state.matchMvp = mvp
    _state.settlePids = settlePids
    _state.archiveFlushReady = false
    _state.pendingEarlyEnd = false

    if _tickTimer and _tickTimer.cancel then
        _tickTimer.cancel()
        _tickTimer = nil
    end
    if SpireSkills.clearActiveChannels then
        SpireSkills.clearActiveChannels()
    end
    FieldEvents.clear(_state)
    if _state.labelTimer then _state.labelTimer.cancel() end
    for _, rec in ipairs(_state.eliteRecords) do removeEliteLabel(rec) end
    EliteAI.clear()
    Astra.destroy()
    BossAI.clear()
    for i = 1, #_state.humanPids do
        local h = Entity.getHero(_state.humanPids[i])
        Draft.clear(_state.humanPids[i])
        if h ~= nil then
            BuffManager.removeAll(h)
        end
    end
    local aiU = AIPartner.getUnit()
    if aiU ~= nil then
        BuffManager.removeAll(aiU)
    end
    for _, eu in ipairs(Entity.listByTag("enemy")) do
        BuffManager.removeAll(eu)
    end
    for _, su in ipairs(Entity.listByScope(ARENA_SCOPE)) do
        BuffManager.removeAll(su)
    end
    Coop.clearAll(_state.humanPids)
    Arena.cleanupRoom(ARENA_SCOPE)
    AIPartner.destroy()

    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
        local tag = (outcome == "victory") and "|cffffd24a【破渊凯旋 · 胜利！】|r" or "|cffff5555【防线陨落】|r"
        local mvpLine = (mvp ~= "") and ("\n" .. mvp) or ""
        Bridge.Player.broadcast(string.format("%s 用时 %s · 斩杀 %d/4 首领 · 塔魂 +%d%s",
            tag, runTime(), _state.bossesKilled or 0, shards, mvpLine), 6.0)
    end

    Match.finish(outcome)
    -- 先在所有端安装兜底，防止本机结算面板刷新异常阻断定时器。
    if Bridge.Timer and type(Bridge.Timer.after) == "function" then
        Bridge.Timer.after(2.5, function()
            if not _state then return end
            _state.archiveFlushReady = true
            if _state.pendingEarlyEnd then
                Mode.triggerNativeEndGame()
            end
        end)
        Bridge.Timer.after(6.0, function()
            _state.archiveFlushReady = true
            Mode.triggerNativeEndGame()
        end)
        -- EndGame 无返回值。若引擎接受调用后仍未退出，保留独立的原生出口。
        if Bridge.Player.showScoreDialog then
            Bridge.Timer.after(8.0, function()
                Bridge.Player.showScoreDialog(settlePids)
            end)
        end
    else
        _state.archiveFlushReady = true
    end
    SpireUI.onPhaseChanged("match_over")
end

function Mode.getState()
    return _state
end

function Mode.start()
    local users = Bridge.Player.activeUsers()
    if #users > 1 or (Bridge.Archive ~= nil and type(Bridge.Archive.isServerAvailable) == "function" and Bridge.Archive.isServerAvailable()) then
        Bridge.DEBUG_MODE = false
    end
    Entity.init()
    BuffManager.setVfxProvider(function() return Balance.statusEffects end)
    BuffManager.init()
    ElementPlugin.enable()
    if Bridge.Unit.unlockAttackSpeedLimit then
        Bridge.Unit.unlockAttackSpeedLimit(0.20, 8.00)
    end
    Damage.configure({
        baseCritDamage = math.floor(Balance.combat.baseCritMult * 100 + 0.5),
        resist = {
            enabled = Balance.combat.useCustomResist == true,
            minPhysicalDamage = Balance.combat.minPhysicalDamage or 1,
            maxMagicResist = Balance.attrCaps.magRes or 75,
        },
    })
    Damage.setSpellCritRoller(function(hero, fx, fy)
        local st = SpireSkills.getState(hero)
        local stats = st and AttrManager.getTotal(st.attrKey)
            or (Entity.getHeroPid(hero) ~= nil and AttrManager.getTotal(Entity.getHeroPid(hero)) or nil)
        if not stats then
            return 1
        end
        local cap = Balance.attrCaps.spellCrit or 80
        local critChance = math.min(cap, math.max(stats.spellCrit or 0, stats.crit or 0))
        if critChance <= 0 then
            return 1
        end
        local roll = (Bridge.Random and type(Bridge.Random.int) == "function")
            and Bridge.Random.int(1, 10000) or math.random(1, 10000)
        if roll > critChance * 100 then
            return 1
        end
        local critBonus = math.max(stats.spellCritDmg or 0, stats.critDmg or 0)
        local mult = (Balance.combat.baseCritMult * 100 + critBonus) / 100
        if Bridge.Effect ~= nil and type(Bridge.Effect.floatText) == "function" then
            local x, y = fx, fy
            if x == nil then
                x, y = Bridge.Unit.getXY(hero)
            end
            Bridge.Effect.floatText("法术暴击!", x, y, { r = 80, g = 170, b = 255, size = 0.028, z = 58, lifespan = 1.2, priority = true })
        end
        return mult
    end)
    AttrManager.setCaps(Balance.attrCaps)

    local humanPids = {}
    for i = 1, #users do
        humanPids[i] = Bridge.Player.idOf(users[i])
    end
    if #humanPids == 0 then
        humanPids[1] = 0
    end
    resetState(humanPids)
    Synergy.init()
    EventBus.on("ON_SPELL_CAST", function(event)
        if event and event.pid ~= nil and not Match.isOver() then
            Resonance.cast(_state.resonance[event.pid], event)
            Tactics.cast(event)
            BossAI.onHeroCast(event)
            Graze.onCast(event)
        end
    end, 15)

    local arena = RoomsCfg.byId.arena_main
    local allyPids = {}
    for i = 1, #humanPids do
        allyPids[#allyPids + 1] = humanPids[i]
    end
    local soloAiPid = (humanPids[1] == 1) and 0 or 1
    if #humanPids == 1 then
        allyPids[#allyPids + 1] = soloAiPid
    end
    Team.presetPvE(allyPids, { 12, BOSS_PID }, {
        allySpawns = { { x = arena.heroSpawn.x, y = arena.heroSpawn.y } },
    })
    if #humanPids == 1 and Bridge.Player.setAlliance then
        Bridge.Player.setAlliance(Bridge.Player.get(humanPids[1]), Bridge.Player.get(soloAiPid), true)
        Bridge.Player.setAlliance(Bridge.Player.get(soloAiPid), Bridge.Player.get(12), false)
    end
    Meta.init(MetaCfg)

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

    -- 伤害前拦截：终焉庇护结界免伤 + 末日厄弹易伤 + 共振核心/冲锋失衡易伤 + 元素盾 + 终焉魔王锁血护盾
    EventBus.on("ON_DAMAGE_PRE", function(ctx)
        if not ctx or not ctx.target or not ctx.amount then
            return
        end
        local sourcePid = Entity.getHeroPid(ctx.source)
        if sourcePid ~= nil and not ctx.fromNativeAttack then
            ctx.amount = ctx.amount * Synergy.getBloodLowHpMult(sourcePid, ctx.source)
            if not ctx.isSecondary then ctx.amount = ctx.amount * Tactics.mult(ctx.source, ctx.target) end
        end
        if not (Entity.hasTag and Entity.hasTag(ctx.target, "enemy"))
            and BossAI.isUnitInSanctuary and BossAI.isUnitInSanctuary(ctx.target) then
            ctx.amount = 0
            return
        end
        local curse = BuffManager.get and BuffManager.get(ctx.target, "elite_demon_curse")
        if curse and curse.data and (curse.data.vulnPct or 0) > 0 then
            ctx.amount = math.floor(ctx.amount * (1.0 + curse.data.vulnPct) + 0.5)
        end
        if not ctx.fromNativeAttack and Entity.hasTag and Entity.hasTag(ctx.target, "boss") then
            if _state and (_state.bossStaggerRemain or 0) > 0 then
                ctx.amount = math.floor(ctx.amount * 1.35 + 0.5)
            end
            local vuln = BossAI.getBossVulnerabilityMult()
            if vuln > 1.0 then
                ctx.amount = math.floor(ctx.amount * vuln + 0.5)
            end
        end
        if _state and not ctx.fromNativeAttack then
            ctx.amount = absorbEliteShield(ctx.target, ctx.amount)
        end
    end, 50)

    EventBus.on("ON_DAMAGE_RESOLVED", function(ctx)
        if not ctx.fromNativeAttack and ctx.target == _state.activeBoss then
            ctx.finalAmount = Mode.applyBossDamageGuard(ctx.target, ctx.finalAmount)
        end
    end, 1)

    -- 伤害后全能吸血与实时 DPS 战报计数
    EventBus.on("ON_DAMAGE_POST", function(ctx)
        if not ctx or ctx.fromNativeAttack or not ctx.source or not ctx.finalAmount or ctx.finalAmount <= 0 then
            return
        end
        local srcPid = Entity.getHeroPid(ctx.source)
        local isCrit = (ctx.physCrit == true) or (ctx.spellCritMult ~= nil and ctx.spellCritMult > 1)
        if srcPid ~= nil then
            Coop.recordDamage(srcPid, ctx.finalAmount, isCrit)
            Tactics.afterHit(ctx, _state.elapsedSec)
        elseif Entity.getHeroPid(ctx.target) ~= nil then
            Tactics.hurt(ctx.target)
        end
        applyLeech(ctx.source, ctx.finalAmount)
    end, 10)

    -- 单位死亡监听：冰牢/共振核心/小怪/精英/定时 Boss 结算与杀敌进化计数
    Bridge.Event.onUnitDeath(function(victim, killer)
        if not _state or Match.isOver() then
            return
        end
        SpireSkills.onUnitDeath(victim)
        if BossAI.onUnitDeath(victim) then
            return
        end
        -- 共振核心击破 -> Boss 眩晕易伤
        if _state.bossCores and #_state.bossCores > 0 then
            local wasCore = false
            local aliveCores = 0
            for i = 1, #_state.bossCores do
                local c = _state.bossCores[i]
                if c.unit == victim then
                    wasCore = true
                    local x,y=Bridge.Unit.getXY(victim)
                    if Bridge.Effect and Bridge.Effect.timed then
                        Bridge.Effect.timed([[starcourt\vfx\VoidTear.mdx]],x,y,.95,.81,{core=true})
                    end
                    require("modules.spire_sound").cue("Throne",x,y,85,1.16)
                elseif c.unit and Bridge.Unit.isAlive(c.unit) then
                    aliveCores = aliveCores + 1
                end
            end
            if wasCore then
                if aliveCores == 0 then
                    _state.bossCores = {}
                    _state.bossStaggerRemain = 5.0
                    local boss = _state.activeBoss
                    if boss and Bridge.Unit.isAlive(boss) then
                        BuffManager.apply(boss, { key = "boss_core_stagger", duration = 3.5, pausesUnit = true })
                        local bx, by = Bridge.Unit.getXY(boss)
                        if Bridge.Effect and type(Bridge.Effect.timed) == "function" then
                            Bridge.Effect.timed([[common\models\VfxShockwaveRing.mdx]], bx or 0, by or 0, 0.9, 2.0, { core = true })
                        end
                    end
                    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
                        Bridge.Player.broadcast("|cffffd24a【共振击破！】|r终焉魔王陷入 3.5 秒眩晕与 5 秒 +35% 易伤！", 4.5)
                    end
                end
                return
            end
        end

        local enemyMeta = _state.enemyMeta and _state.enemyMeta[victim] or nil
        if enemyMeta ~= nil or (Entity.hasTag and Entity.hasTag(victim, "enemy")) then
            if _state.enemyMeta then
                _state.enemyMeta[victim] = nil
            end
            EliteAI.unregister(victim)
            if enemyMeta and enemyMeta.unwatch then enemyMeta.unwatch() end
            AttrManager.clearTarget(victim)
            FieldEvents.onKill(_state, victim, enemyMeta and enemyMeta.kind)
            if enemyMeta and enemyMeta.kind == "elite" then
                Rewards.enqueue(_state, false)
                for index = #_state.eliteRecords, 1, -1 do
                    if _state.eliteRecords[index].unit == victim then
                        removeEliteLabel(_state.eliteRecords[index])
                        table.remove(_state.eliteRecords, index)
                        break
                    end
                end
            end
            -- 从 roomEnemies 摘除已死单位
            for ri = #_state.roomEnemies, 1, -1 do
                if _state.roomEnemies[ri] == victim then
                    table.remove(_state.roomEnemies, ri)
                    break
                end
            end

            local killerPid = killer and Entity.getHeroPid(killer) or nil
            if killerPid ~= nil then
                _state.playerKills[killerPid] = (_state.playerKills[killerPid] or 0) + 1
                Tactics.kill(killer)
                Resonance.kill(_state.resonance[killerPid], killer, victim, _state.elapsedSec)
            end
            Coop.onEnemyKilled(killerPid)

            -- 击杀金币与经验分发全队（确保辅助/前排都能同步升级、买装与进化）
            local goldGain = (enemyMeta and enemyMeta.gold) or 12
            local expGain = (enemyMeta and enemyMeta.exp) or 20
            for i = 1, #_state.humanPids do
                local pid = _state.humanPids[i]
                _state.stardust[pid] = (_state.stardust[pid] or 0) + goldGain
                SpireWorld.syncGoldDisplay(pid, _state.stardust[pid])
                local h = Entity.getHero(pid)
                if h and Bridge.Unit.isAlive(h) then
                    Rewards.grantExp(_state, pid, h, expGain)
                    _state.evoKills[pid] = (_state.evoKills[pid] or 0) + 1
                elseif h then
                    _state.evoKills[pid] = (_state.evoKills[pid] or 0) + 1
                end
                if SpireArmory.onKill(pid) then
                    local hk = Entity.getHero(pid)
                    if hk and Bridge.Unit.isAlive(hk) then
                        SpireSkills.syncHeroBaseStats(hk)
                    end
                end
            end

            local enemyKind = (enemyMeta and enemyMeta.kind)
                or (Entity.hasTag and Entity.hasTag(victim, "boss") and "boss")
                or (Entity.hasTag and Entity.hasTag(victim, "elite") and "elite")
                or "normal"

            EventBus.emitUnitKill({
                killer = killer,
                victim = victim,
                kind = enemyKind,
                wave = _state.maxReachedFloor or 1,
            })

            -- 检测是否击杀当前定时 Boss
            if victim == _state.activeBoss then
                local bcfg = _state.activeBossCfg
                _state.activeBoss = nil
                _state.activeBossCfg = nil
                BossAI.clear()
                if bcfg and bcfg.optional then
                    _state.remiDefeated = true
                    Rewards.enqueue(_state, true)
                    Bridge.Player.broadcast("|cffff95a6【夜宴落幕】|r击败蕾咪，全队各得 " .. bcfg.goldReward .. " 金币与首领遗物选择。", 4.5)
                    SpireUI.refresh()
                    return
                end
                _state.bossesKilled = (_state.bossesKilled or 0) + 1
                if bcfg and bcfg.isFinal then
                    _state.victoryCleared = true
                    Mode.finishMatch("victory")
                    return
                else
                    if _state.bossesKilled == 2 and not _state.remiAttempted then
                        Bridge.Player.broadcast("可选挑战 · 队长输入 -remi 邀请蕾咪，-remi off 送别。击败她不计入主线。", 6)
                    end
                    Rewards.enqueue(_state, true)
                    for i = 1, #_state.humanPids do
                        local pid = _state.humanPids[i]
                        _state.reviveTokens[pid] = math.min(5, (_state.reviveTokens[pid] or 0) + 1)
                        local hero = Entity.getHero(pid)
                        if hero and not Bridge.Unit.isAlive(hero) then
                            Coop.onHeroDowned(pid, hero, _state.reviveTokens, _state.humanPids)
                        end
                    end
                    if Bridge.Player and type(Bridge.Player.broadcast) == "function" then
                        Bridge.Player.broadcast(string.format("|cff4ade80【首领伏诛！】|r击杀 %s（%d/4），全队获得丰厚金币与 +1 复活币！",
                            bcfg and bcfg.name or "首领", _state.bossesKilled), 5.0)
                    end
                end
            end
            return
        end

        local pid = Entity.getHeroPid(victim)
        if pid ~= nil then
            if Bridge.Unit.isAlive(victim) or Coop.isReviving(pid, victim) then return end
            _state.fallen[pid] = true
            _state.resonance[pid].kills = 0
            _state.resonance[pid].attacks = 0
            _state.resonance[pid].pending = {}
            if Synergy.tryCheatDeath(pid, victim) and Bridge.Unit.isAlive(victim) then return end
            local result = Coop.onHeroDowned(pid, victim, _state.reviveTokens, _state.humanPids)
            Bridge.Log.info("[阵亡]", pid, _state.heroChoices[pid], _state.elapsedSec,
                "killer", killer and Bridge.Unit.typeId and Bridge.Unit.typeId(killer) or 0,
                result, "tokens", _state.reviveTokens[pid])
            if result == "token_revived" or result == "reviving" then return end
        end
        if pid ~= nil or victim == AIPartner.getUnit() then Mode.checkPartyDefeat(victim) end
    end)

    -- 玩家断线/离开监听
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
            if _state.defenseWatchers[leftPid] then _state.defenseWatchers[leftPid]() end
            Coop.onPlayerLeft(leftPid)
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

    -- 同步请求注册
    UiSync.register("spire_lobby_cfg", function(player, raw)
        if type(raw) ~= "string" then return end
        local pid = Bridge.Player.idOf(player)
        local opts = { pid = pid }
        for k, v in raw:gmatch("([%w_]+)=([%w_]+)") do
            if k == "hero" then
                opts.heroId = v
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
        local ok, why = Mode.configureLobby(opts)
        if not ok and why == "first_clear_required" then
            Bridge.Player.msg(player, "蕾咪 · 通关任意难度一次后解锁，无需击败可选首领。", 4)
        end
        SpireUI.refresh()
    end)
    UiSync.register("spire_dash", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        local hero = Entity.getHero(pid)
        if not hero then return end
        local tx, ty = nil, nil
        if type(raw) == "string" and raw ~= "" then
            local sx, sy = raw:match("^%s*([%-]?%d+%.?%d*)%s*,%s*([%-]?%d+%.?%d*)%s*$")
            if sx ~= nil and sy ~= nil then
                local nx, ny = tonumber(sx), tonumber(sy)
                if nx ~= nil and ny ~= nil and nx == nx and ny == ny
                    and math.abs(nx) <= 32768 and math.abs(ny) <= 32768 then
                    tx, ty = nx, ny
                end
            end
        end
        local ok, reason = SpireSkills.castDash(hero, tx, ty)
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
        if _state.floor ~= 0 then
            return
        end
        if pid ~= _state.leaderPid then
            if Bridge.Player and Bridge.Player.msg then
                Bridge.Player.msg(player, "|cffffaa44[大厅]|r 仅房主（玩家" .. tostring((_state.leaderPid or 0) + 1) .. "）可开启战斗！", 2.5)
            end
            return
        end
        Mode.beginClimb()
    end)
    UiSync.register("spire_boss_now", function(player, raw)
        if type(raw) == "string" and raw:match("^[1-9]%d*$") then
            challengeBoss(player, tonumber(raw))
        end
    end)
    UiSync.register("spire_equip_click", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        if type(raw) ~= "string" or raw == "" then return end
        local ok, res, needCost = Mode.buyOrUpgradeEquip(pid, raw)
        if Bridge.Player and Bridge.Player.msg then
            if ok and res.action == "forge" then
                Bridge.Player.msg(player, "|cffffd166星铸遗物|r  -" .. res.cost .. " 金币", 2)
            elseif ok then
                local act = res.action == "bought" and "购入" or "升级"
                local maxTag = res.isMax and "（MAX 突破激活！）" or ""
                Bridge.Player.msg(player, string.format("|cff4ade80[装备%s]|r %s -> Lv.%d%s（-%d 金币）",
                    act, res.name, res.level, maxTag, res.cost or 0), 2.2)
            elseif res == "insufficient_gold" then
                Bridge.Player.msg(player, string.format("|cffff6666[装备]|r 金币不足（需要 %d 金币）！", needCost or 0), 2.0)
            elseif res == "max_level" then
                Bridge.Player.msg(player, "|cffffd24a[装备]|r 该装备已达 Lv.10 MAX！", 2.0)
            elseif res == "unavailable" then
                Bridge.Player.msg(player, "|cffffd24a请先完成选牌，或已集齐全部单系遗物。|r", 2.5)
            end
        end
    end)
    UiSync.register("spire_armory_buy", function(player, raw)
        local pid = Bridge.Player.idOf(player)
        if type(raw) ~= "string" or raw == "" then return end
        local ok, res, needCost = Mode.buyArmoryItem(pid, raw)
        if Bridge.Player and Bridge.Player.msg then
            if ok then
                local act = res.action == "bought" and "购入" or "升级"
                local tail = res.kind == "kill" and "（击杀累计成长）" or (res.isMax and "（已满级）" or "")
                Bridge.Player.msg(player, string.format("|cff4ade80[属性商店%s]|r %s -> Lv.%d%s（-%d 金币）",
                    act, res.name, res.level, tail, res.cost or 0), 2.2)
            elseif res == "insufficient_gold" then
                Bridge.Player.msg(player, string.format("|cffff6666[属性商店]|r 金币不足（需要 %d 金币）！", needCost or 0), 2.0)
            elseif res == "max_level" then
                Bridge.Player.msg(player, "|cffffd24a[属性商店]|r 该装备已满级/已拥有！", 2.0)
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
    UiSync.register("spire_end_game", function(player)
        if not _state or not Match.isOver() then return end
        local pid = Bridge.Player.idOf(player)
        if #_state.humanPids > 1 and pid ~= _state.leaderPid then
            if Bridge.Player and Bridge.Player.msg then
                Bridge.Player.msg(player, "|cffffaa44[结算]|r 等待房主立即结束，或 6 秒后自动弹出战绩结算。", 2.5)
            end
            return
        end
        if _state.archiveFlushReady then
            Mode.triggerNativeEndGame()
        else
            _state.pendingEarlyEnd = true
            if Bridge.Player and Bridge.Player.msg then
                Bridge.Player.msg(player, "|cff5ce1e6[结算]|r 存档同步中，缓冲完成后将立即结束对局...", 2.0)
            end
        end
    end)

    if Bridge.Event and type(Bridge.Event.onChat) == "function" then
        Bridge.Event.onChat("-", false, function(player, text)
            if Match.isOver() or type(text) ~= "string" then return end
            local pid = Bridge.Player.idOf(player)
            local cmd, arg1 = text:match("^%-(%w+)%s*(%S*)")
            if cmd == "start" and pid == _state.leaderPid and _state.floor == 0 then
                Mode.beginClimb()
            elseif text:lower():match("^%-remi%s*$") or text:lower():match("^%-remi%s+off%s*$") then
                challengeRemi(player, arg1:lower() == "off")
            elseif text:lower():match("^%-boss%s*$") then
                challengeBoss(player, _state.bossesSpawned + 1)
            elseif cmd == "up" and arg1 ~= "" then
                local h = Entity.getHero(pid)
                if h then SpireSkills.upgradeSkill(h, arg1:lower()) end
                SpireUI.refresh()
            elseif cmd == "eq" and arg1 ~= "" then
                Mode.buyOrUpgradeEquip(pid, arg1:lower())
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
            elseif cmd == "bgm" and Bridge.setMusicVolume then
                local pct = tonumber(arg1)
                if pct then
                    pct = math.max(0, math.min(100, math.floor(pct)))
                    Bridge.setMusicVolume(pct / 100, player)
                    Bridge.Player.msg(player, "本机背景音乐已调整为 " .. pct .. "%", 3)
                end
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

    if Bridge.setMusicVolume then Bridge.setMusicVolume(0.50) end
    if type(Bridge.setMasterVolume) == "function" then
        Bridge.setMasterVolume(0.5)
        if Bridge.getMasterVolume and Bridge.Timer and type(Bridge.Timer.after) == "function" then
            Bridge.Timer.after(0.2, function()
                if not Match.isOver() then
                    Bridge.setMasterVolume(Bridge.getMasterVolume())
                end
            end)
        end
    end

    SpireWorld.init({})
    if Bridge.startBackgroundMusic then
        Bridge.Timer.after(0.65, function()
            if not Match.isOver() then Bridge.startBackgroundMusic(MUSIC_PATH, 128000) end
        end)
        Match.onFinish(Bridge.stopBackgroundMusic)
    end
    if Bridge.Effect.moveLabel then
        _state.labelTimer = Bridge.Timer.every(0.10, function()
            for _, rec in ipairs(_state.eliteRecords) do
                if rec.label and Bridge.Unit.isAlive(rec.unit) then
                    local x, y = Bridge.Unit.getXY(rec.unit)
                    Bridge.Effect.moveLabel(rec.label, x-63, y, 172)
                end
            end
        end)
    end
    SpireWorld.focusCameraOnRoom(humanPids, "arena_main")

    _tickTimer = Bridge.Timer.every(0.5, function()
        if Match.isOver() then
            if _tickTimer and _tickTimer.cancel then _tickTimer.cancel() end
            return
        end
        local inCombat = _state and Mode.procedure and Mode.procedure:current() == "room_combat"
        if inCombat then
            Mode.stepSimulation(0.5)
        end
        SpireWorld.tick(0.5, _state)
        SpireUI.refresh()
    end)

    local proc = Procedure.create("astral_spire")
    Mode.procedure = proc
    proc:add("hub", {})
    proc:add("room_combat", {})
    proc:start("hub")
    SpireUI.init(Mode)
end

return Mode
