---[L3] 《碎渊高塔 / Astral Spire》高颜值图文实机 UI 面板套件（基于 L2 ui_core）
---包含：
---  * 原版底部黑曜金英雄专属状态栏（PanelHeroStatus：含 5 位英雄专属能量/剑雨豆/红龙/血铠/护盾 + 16 槽 Buff 栏）
---  * 顶部常驻爬塔 HUD（层数/房间/剩怪/星尘/等级/羁绊摘要 + 技能/AI/装备/路线/档案按钮）
---  * 塔底大厅面板（带图标的 5 英雄选择 + AI 守护伙伴/孤狼 + N1~N4 难度 + 亮金高亮态）
---  * 2x2 图文基础装备面板（64x64 厚涂图标 + 品质边框 + 逐项中文属性 + 总计摘要，直观易懂）
---  * 技能渐进升级面板（带技能专属图标 + 当前伤害倍率 + Lv.3/Lv.5 突破说明 + 升级按钮）
---  * 3 卡片路线抉择面板（选完三选一自动弹出，清晰展示每扇能量门的关卡类型、机制与奖励方向）
---  * 3 卡片黑市营地、3 卡片虚空奇遇、15F 凯旋/无尽二选一，以及 L2 PanelDraft / PanelMeta
local Bridge = require "bridge.engine_bridge"
local Motion = require "ui_core.ui_motion"
local Entity = require "core.entity"
local EventBus = require "core.event_bus"
local Match = require "core.match_state"
local UiSync = require "core.ui_sync"
local UiKit = require "ui_core.ui_kit"
local UiPool = require "ui_core.ui_pool"
local PanelDraft = require "ui_core.panel_draft"
local Journal = require "modules.spire_journal"
local PanelMeta = require "ui_core.panel_meta"
local PanelHeroStatus = require "ui_core.panel_hero_status"
local PanelOverheadBars = require "ui_core.panel_overhead_bars"
local UiLayoutCfg = require "config.ui_layout_cfg"

local Draft = require "systems.draft_system"
local Relics = require "systems.relic_system"
local Meta = require "systems.meta_progression"
local Balance = require "config.spire_balance_cfg"
local Content = require "config.spire_content_cfg"
local MetaCfg = require "config.meta_cfg"
local RoomsCfg = require "config.spire_rooms_cfg"
local SpireSkills = require "modules.spire_skills"
local SpireEquip = require "modules.spire_equip"
local SpireArmory = require "modules.spire_armory"
local SpireSynergy = require "modules.spire_synergy"
local BossAI = require "modules.spire_boss_ai"
local Graze = require "modules.spire_graze"
local AIPartner = require "modules.spire_ai_partner"
local Coop = require "modules.spire_coop"

local SYNERGY_BTN_ICONS = {
    flame   = [[common\icons\BTNCommonSunAmulet.blp]],
    thunder = [[common\icons\BTNCommonLongsword.blp]],
    frost   = [[common\icons\BTNCommonTowerShield.blp]],
    blood   = [[common\icons\BTNCommonBattleAxe.blp]],
    arcane  = [[common\icons\BTNCommonArcaneStaff.blp]],
}

local RELIC_BY_ID = {}
for i = 1, #(Content.relics or {}) do
    local r = Content.relics[i]
    if r and r.id then
        RELIC_BY_ID[r.id] = r
    end
end

local ROOM_QUEST_META = {
    combat = {
        badge = "常规清剿", color = "c5d0e0", barTex = UiLayoutCfg.tex.barGold,
        rewardIcon = [[common\icons\BTNCommonTreasureChest.blp]],
        rewardText = "三选一遗物 + 星尘",
    },
    elite = {
        badge = "精英悬赏", color = "cbb2e5", barTex = UiLayoutCfg.tex.barFlame,
        rewardIcon = [[common\icons\BTNCommonRubyRing.blp]],
        rewardText = "限时高阶装备 + 遗物",
    },
    elemental = {
        badge = "元素试炼", color = "94cbe4", barTex = UiLayoutCfg.tex.barMp,
        rewardIcon = [[common\icons\BTNCommonArcaneStaff.blp]],
        rewardText = "元素共鸣额外遗物",
    },
    survival = {
        badge = "生存防线", color = "8cd5bc", barTex = UiLayoutCfg.tex.barHp,
        rewardIcon = [[common\icons\BTNCommonTowerShield.blp]],
        rewardText = "星尘嘉奖 + 构筑三选一",
    },
    gauntlet = {
        badge = "连波歼灭", color = "f2b58d", barTex = UiLayoutCfg.tex.barFlame,
        rewardIcon = [[common\icons\BTNCommonIronHelm.blp]],
        rewardText = "1.45x 星尘 + 机制改造",
    },
    miniboss = {
        badge = "守关首领", color = "f18c7b", barTex = UiLayoutCfg.tex.barFlame,
        rewardIcon = [[common\icons\BTNCommonTreasureChest.blp]],
        rewardText = "高阶神装 + 丰厚星尘",
    },
    boss = {
        badge = "终焉首领", color = "f18c7b", barTex = UiLayoutCfg.tex.barFlame,
        rewardIcon = [[common\icons\BTNCommonSunAmulet.blp]],
        rewardText = "传说遗物 + 通关荣耀",
    },
    shop = {
        badge = "黑市营地", color = "f0d39b", barTex = UiLayoutCfg.tex.barGold,
        rewardIcon = [[common\icons\BTNCommonTreasureChest.blp]],
        rewardText = "消耗星尘整备补给",
    },
    event = {
        badge = "虚空奇遇", color = "cbb2e5", barTex = UiLayoutCfg.tex.barMp,
        rewardIcon = [[common\icons\BTNCommonShadowCloak.blp]],
        rewardText = "抉择奇遇或诅咒契约",
    },
}

local SpireUI = {}

local _inited = false
local _modeRef = nil
local _frames = {}
local _tacticOrder = { "follow", "assault", "focus" }
local _tacticNames = { follow = "随行护卫", assault = "主动突击", focus = "集火首领" }

local STAT_LABELS = {
    dmg = "攻击",
    dmgPct = "攻击%",
    hp = "生命",
    hpPct = "生命%",
    mp = "法力",
    armor = "护甲",
    physRes = "物抗",
    magRes = "魔抗%",
    dmgReduce = "减伤%",
    leech = "吸血%",
    str = "力量",
    agi = "敏捷",
    int = "智力",
    spellAmp = "技伤%",
    crit = "暴击%",
    spellCrit = "法暴%",
    critDmg = "暴伤%",
    spellCritDmg = "法暴伤%",
    spd = "移速",
    atkIntervalReduce = "攻间-",
    aspd = "攻速%",
    cdr = "冷却%",
}
local STAT_ORDER = {
    "dmg", "dmgPct", "hp", "hpPct", "leech", "physRes", "magRes", "dmgReduce",
    "armor", "str", "agi", "int", "spellAmp", "crit", "spellCrit", "critDmg", "spellCritDmg", "spd", "atkIntervalReduce", "aspd", "cdr", "mp",
}

local function formatTimeMMSS(sec)
    local s = math.max(0, math.floor(tonumber(sec) or 0))
    return string.format("%02d:%02d", math.floor(s / 60), s % 60)
end

local function formatStatsLines(stats, wrapAt)
    if type(stats) ~= "table" then
        return "暂无加成"
    end
    local parts = {}
    for i = 1, #STAT_ORDER do
        local k = STAT_ORDER[i]
        local v = stats[k]
        if v ~= nil and v ~= 0 and not (k == "armor" and Balance.combat.useCustomResist) then
            if k == "atkIntervalReduce" then
                parts[#parts + 1] = string.format("攻间 -%.2fs", v)
            else
                local lbl = STAT_LABELS[k] or k
                if lbl:sub(-1) == "%" then
                    parts[#parts + 1] = string.format("%s +%g%%", lbl:sub(1, -2), v)
                else
                    parts[#parts + 1] = string.format("%s +%g", lbl, v)
                end
            end
        end
    end
    if wrapAt and #parts > wrapAt then
        local midpoint = math.floor(#parts / 2)
        return table.concat(parts, " · ", 1, midpoint) .. "\n" .. table.concat(parts, " · ", midpoint + 1)
    end
    return #parts > 0 and table.concat(parts, " · ") or "暂无加成"
end

local function localPid()
    if Bridge.Player and type(Bridge.Player.localId) == "function" then
        return Bridge.Player.localId()
    end
    if Bridge.Player and type(Bridge.Player.localPlayer) == "function" then
        local lp = Bridge.Player.localPlayer()
        if lp ~= nil then
            return Bridge.Player.idOf(lp)
        end
    end
    return 0
end

local function uiReady()
    return Bridge.UI ~= nil and type(Bridge.UI.isAvailable) == "function" and Bridge.UI.isAvailable() == true
end

---构建指定玩家的只读 UI 快照
function SpireUI.getSnapshot(pid)
    local st = _modeRef and _modeRef.getState and _modeRef.getState() or nil
    if not st then
        return nil
    end
    local p = pid ~= nil and pid or localPid()
    local hero = Entity.getHero(p)
    local sk = hero and SpireSkills.getState(hero) or nil
    local ai = AIPartner.get()
    local room = RoomsCfg.byId[st.currentRoomId]
    local aliveEnemies = 0
    if st.roomEnemies then
        for i = 1, #st.roomEnemies do
            if Bridge.Unit.isAlive(st.roomEnemies[i]) then
                aliveEnemies = aliveEnemies + 1
            end
        end
    end

    local skillRows = {}
    local heroId = (sk and sk.heroId) or st.heroChoices[p] or Balance.defaultHeroId
    local hcfg = Balance.heroes[heroId]
    for _, slot in ipairs({ "q", "w", "e", "r" }) do
        local sc = hcfg and hcfg.skills[slot] or {}
        local unlockLv = Balance.skillProgression.unlockLevels[slot] or 1
        local maxLv = Balance.skillProgression.maxSkillLevels[slot] or 5
        local curLv = sk and (sk.skills[slot] or 0) or 0
        local mult = hero and SpireSkills.getSkillMultiplier(hero, slot) or 0
        local reqHeroLv = (slot == "r")
            and (curLv == 1 and 10 or 13)
            or (curLv * 2 - 1)
        skillRows[#skillRows + 1] = {
            slot = slot,
            pending = hcfg and hcfg.reservedSkills ~= nil,
            name = sc.name or slot:upper(),
            icon = sc.icon or [[common\icons\BTNCommonScrollTome.blp]],
            tip = sc.tip or "",
            link = hcfg and hcfg.combo and hcfg.combo.finisher == slot and
                string.format("  |cffffd880%s %s→%s %d秒|r", hcfg.combo.name,
                    hcfg.combo.opener:upper(), slot:upper(), Balance.comboWindow) or "",
            level = curLv,
            maxLevel = maxLv,
            unlockLevel = unlockLv,
            reqHeroLevel = reqHeroLv,
            unlocked = curLv >= 1,
            multPct = math.floor(mult * 100 + 0.5),
        }
    end

    local readyCount, readyTotal = Coop.getReadyCount(st.humanPids)
    local pendingDraftCount = 0
    local hPids = st.humanPids or { p }
    if type(Draft.getPending) == "function" then
        for i = 1, #hPids do
            if Draft.getPending(hPids[i]) ~= nil then
                pendingDraftCount = pendingDraftCount + 1
            end
        end
    end
    local kindMeta = RoomsCfg.kindMeta and RoomsCfg.kindMeta[st.currentRoomKind] or nil
    local bossHpPct = nil
    local activeBossName = nil
    local bossHpCur, bossHpMax, bossOptional = nil, nil, false
    if st.activeBoss and Bridge.Unit.isAlive(st.activeBoss) then
        local bmh = Bridge.Unit.getMaxHp(st.activeBoss) or 1
        local bch = Bridge.Unit.getHp(st.activeBoss) or bmh
        bossHpPct = math.max(0, math.min(100, math.floor((bch / math.max(1, bmh)) * 100 + 0.5)))
        activeBossName = st.activeBossCfg and st.activeBossCfg.name or "首领"
        bossHpCur = math.max(0, math.floor(bch))
        bossHpMax = math.max(1, math.floor(bmh))
        bossOptional = st.activeBossCfg and st.activeBossCfg.optional == true or false
    end
    local elapsedSec = st.elapsedSec or 0
    local durationSec = (Balance.survival and Balance.survival.durationSec) or 1200
    local sched = (Balance.survival and Balance.survival.bossSchedule) or {}
    local nextBossSec, nextBossName = nil, nil
    local spawnedCnt = st.bossesSpawned or 0
    if spawnedCnt < #sched then
        local nb = sched[spawnedCnt + 1]
        nextBossSec = math.max(0, math.ceil((nb.time or 300) - elapsedSec))
        nextBossName = nb.name
    end
    local equipViews = SpireEquip.getAllViews and SpireEquip.getAllViews(p) or {}
    local armoryViews = SpireArmory.getAllViews and SpireArmory.getAllViews(p) or {}
    local passives = (st.inheritedPassives and st.inheritedPassives[p]) or {}
    local evoStage = (st.evoStage and st.evoStage[p]) or 0
    local evoKills = (st.evoKills and st.evoKills[p]) or 0
    local nextEvoKills = (st.nextEvoKills and st.nextEvoKills[p]) or 30
    local streak = st.resonance and st.resonance[p] or {}

    local diffCfg = Balance.difficulties[st.difficulty]
    return {
        pid = p,
        leaderPid = st.leaderPid,
        phase = _modeRef.procedure and _modeRef.procedure:current() or "hub",
        floor = st.floor,
        elapsedSec = elapsedSec,
        durationSec = durationSec,
        nextBossSec = nextBossSec,
        nextBossName = nextBossName,
        bossesSpawned = spawnedCnt,
        bossesKilled = st.bossesKilled or 0,
        activeBossName = activeBossName,
        roomLabel = room and room.label or st.currentRoomId,
        roomKind = st.currentRoomKind,
        roomModeLabel = kindMeta and kindMeta.label or st.currentRoomKind,
        roomElapsed = st.roomElapsed or 0,
        bossHpPct = bossHpPct,
        bossHpCur = bossHpCur,
        bossHpMax = bossHpMax,
        bossOptional = bossOptional,
        aliveEnemies = aliveEnemies,
        stardust = st.stardust[p] or 0,
        reviveTokens = st.reviveTokens[p] or 0,
        heroId = heroId,
        heroName = hcfg and hcfg.name or heroId,
        heroStyleLabel = hcfg and hcfg.styleLabel or "近战",
        heroChoices = st.heroChoices or {},
        heroLevel = sk and sk.level or 1,
        skillPoints = sk and not hcfg.reservedSkills and sk.skillPoints or 0,
        dashCd = sk and (sk.dashCd or 0) or 0,
        skillRows = skillRows,
        equipViews = equipViews,
        equipSlots = SpireEquip.getSlots(p),
        equipTotal = SpireEquip.getTotalBonus(p),
        armoryViews = armoryViews,
        armoryTotal = SpireArmory.getTotalBonus(p),
        evoStage = evoStage,
        evoKills = evoKills,
        nextEvoKills = nextEvoKills,
        inheritedPassives = passives,
        combo = streak.kills or 0,
        comboSeconds = math.max(0, math.ceil((streak.expires or 0) - elapsedSec)),
        bestCombo = streak.best or 0,
        mastery = st.mastery and st.mastery[p] or 0,
        forgeReady = SpireEquip.isComplete(p),
        totalKills = (st.playerKills and st.playerKills[p]) or 0,
        aiEnabled = st.aiEnabled,
        hasActiveAI = ai ~= nil,
        aiHeroId = st.aiHeroId,
        aiTactic = ai and ai.tactic or "follow",
        difficulty = st.difficulty,
        difficultyName = (diffCfg and diffCfg.name) or ("N" .. tostring(st.difficulty or 1)),
        victoryCleared = st.victoryCleared,
        matchOutcome = st.matchOutcome,
        matchShards = st.matchShards or 0,
        matchMvp = st.matchMvp or "",
        maxReachedFloor = st.maxReachedFloor or st.floor or 0,
        humanCount = #(st.humanPids or { p }),
        readyCount = readyCount,
        readyTotal = readyTotal,
        isReady = Coop.isReady(p),
        leaderboard = Coop.getLeaderboard(st.humanPids),
        draftWait = Coop.getDraftWaitSummary(st.humanPids, Draft),
        pendingDraftCount = pendingDraftCount,
        allDraftsDone = (pendingDraftCount == 0),
        hasLocalPendingDraft = (type(Draft.getPending) == "function" and Draft.getPending(p) ~= nil),
        downedList = Coop.getDownedList(st.humanPids),
        metaRecord = Meta.getRecord(p),
        fieldEvent = st.fieldEvent,
        grazeSeconds = math.ceil(Graze.remaining(hero)),
        finalPhase = st.finalPhase,
        coresUp = #(st.bossCores or {}) > 0,
        shieldHp = st.bossShieldRemain or 0,
        newTitles = st.newTitles and st.newTitles[p] or {},
    }
end

local function openContextualModal()
    local snap = SpireUI.getSnapshot(localPid())
    if snap and snap.hasLocalPendingDraft and type(Draft.reopen) == "function" then
        Draft.reopen(localPid())
        SpireUI.refresh()
        return
    end
    if snap and snap.phase == "hub" then
        UiPool.open("spire_lobby")
        SpireUI.refresh()
        return
    end
    SpireUI.toggleModal("spire_equip")
end

local function syncRightColumnLayout()
    local bc = _frames.battleCard
    local qc = _frames.questCard
    if not bc or not qc then
        return
    end
    local bH = bc.state.collapsed and bc.cfg.miniH or (bc.state.currentFullH or bc.cfg.fullH)
    local qTop = bc.cfg.top - bH - 0.006
    Bridge.UI.setAbsPos(qc.box.root, Bridge.UI.Anchor.TOP_RIGHT, qc.cfg.right, qTop)
end

local function toggleBattleCardCollapse()
    local bc = _frames.battleCard
    if not bc then
        return
    end
    bc.state.collapsed = not bc.state.collapsed
    local targetH = bc.state.collapsed and bc.cfg.miniH or (bc.state.currentFullH or bc.cfg.fullH)
    bc.box.setSize(bc.cfg.w, targetH)
    bc.btnToggle.setText(bc.state.collapsed and "展" or "收")
    for i = 1, #(bc.colHeads or {}) do
        Bridge.UI.setVisible(bc.colHeads[i], not bc.state.collapsed)
    end
    for i = 1, 4 do
        local row = bc.rows[i]
        row.box.setVisible((not bc.state.collapsed) and row.active == true)
    end
    Bridge.UI.setVisible(bc.footTxt, not bc.state.collapsed)
    syncRightColumnLayout()
    if _frames.topHud and _frames.topHud.toggleBtn and not _frames.topHud.portalMode then
        _frames.topHud.toggleBtn.setText(bc.state.collapsed and "展开战报" or "收起战报")
    end
end

---构建顶部减负双件套：顶部居中状态胶囊 + 下方战报/选门挂件钮 + 右上紧凑资源条
local function buildTopHud()
    local gameUI = Bridge.UI.getGameUI()
    local tb = UiLayoutCfg.hud.spireTopBanner
    local tt = UiLayoutCfg.hud.spireTopToggle
    local rs = UiLayoutCfg.hud.spireResStrip

    local banner = UiKit.CreateBox({
        name = "spire_top_banner",
        parent = gameUI,
        w = tb.w,
        h = tb.h,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidianHud,
        fillAlpha = 236,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(banner.root, Bridge.UI.Anchor.TOP, tb.x, tb.y)

    local trim = Bridge.UI.createBackdrop("spire_top_trim", banner.root, UiLayoutCfg.tex.borderGoldBright, tb.w - 0.006, 0.0007)
    Bridge.UI.setRelPos(trim, Bridge.UI.Anchor.TOP, banner.root, Bridge.UI.Anchor.TOP, 0, -0.001)
    Bridge.UI.setIgnoreTrackEvents(trim, true)

    -- 金色表示下一位首领的到来进度，交战后切换为剩余生命。
    local trackW = tb.w-0.006
    local health = Bridge.UI.createBackdrop("spire_boss_health",banner.root,UiLayoutCfg.tex.barFlame,trackW,0.0028)
    Bridge.UI.setRelPos(health,Bridge.UI.Anchor.BOTTOM_LEFT,banner.root,Bridge.UI.Anchor.BOTTOM_LEFT,0.003,0.001)
    Bridge.UI.setIgnoreTrackEvents(health,true)
    Bridge.UI.setVisible(health,false)
    local comet = Motion.sweep("spire_clock_comet",banner.root,UiLayoutCfg.tex.starTrail,2.8,255,0.23,Bridge.UI.Anchor.BOTTOM_LEFT,0)
    local function showHealth(percent, arrival)
        if not percent and not arrival then
            Motion.stop(health)
            comet()
            Bridge.UI.setVisible(health,false)
            return
        end
        Bridge.UI.setVisible(health,true)
        local ratio = percent and percent/100 or arrival
        Bridge.UI.setTexture(health,percent and UiLayoutCfg.tex.barFlame or UiLayoutCfg.tex.barGold)
        Bridge.UI.setSize(health,math.max(0.001,trackW*ratio),0.0028)
        comet(tb.w,0.006)
        if percent then
            Motion.play(health,1.25,function(t)
                Bridge.UI.setAlpha(health,math.floor(205-50*math.cos(t*2*math.pi)))
            end,true)
        else
            Motion.stop(health)
            Bridge.UI.setAlpha(health,235)
        end
    end

    local infoTxt = Bridge.UI.createText(
        "spire_top_txt", banner.root, "碎渊高塔 · 整备中",
        UiLayoutCfg.fonts.sub, Bridge.UI.Align.CENTER, tb.w - 0.014, tb.h - 0.006
    )
    Bridge.UI.setRelPos(infoTxt, Bridge.UI.Anchor.CENTER, banner.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(infoTxt, true)

    local toggleBtn = UiKit.CreateButton({
        name = "spire_top_toggle",
        parent = gameUI,
        w = tt.w,
        h = tt.h,
        text = "收起战报",
        style = "slate",
        fontSize = UiLayoutCfg.fonts.badge,
        onClick = function()
            if _frames.topHud and _frames.topHud.portalMode then
                openContextualModal()
            else
                toggleBattleCardCollapse()
            end
        end,
    })
    Bridge.UI.setAbsPos(toggleBtn.root, Bridge.UI.Anchor.TOP, tt.x, tt.y)

    local bossLayout = UiLayoutCfg.hud.spireBossNow
    local bossBtn = UiKit.CreateButton({
        name = "spire_boss_now", shine = true, parent = gameUI, w = bossLayout.w, h = bossLayout.h,
        text = "提前挑战", style = "gold", fontSize = UiLayoutCfg.fonts.badge,
        onClick = function()
            local nextIndex = _frames.topHud and _frames.topHud.nextBossIndex
            if nextIndex then UiSync.request("spire_boss_now", tostring(nextIndex)) end
        end,
    })
    Bridge.UI.setAbsPos(bossBtn.root, Bridge.UI.Anchor.TOP, bossLayout.x, bossLayout.y)
    bossBtn.setVisible(false)

    local resStrip = UiKit.CreateBox({
        name = "spire_res_strip",
        parent = gameUI,
        w = rs.w,
        h = rs.h,
        borderTex = UiLayoutCfg.tex.borderSlate,
        fillTex = UiLayoutCfg.tex.fillObsidianHud,
        fillAlpha = 232,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(resStrip.root, Bridge.UI.Anchor.TOP_RIGHT, rs.right, rs.top)

    local resTxt = Bridge.UI.createText(
        "spire_res_txt", resStrip.root, "",
        UiLayoutCfg.fonts.badge, Bridge.UI.Align.CENTER, rs.w - 0.010, rs.h - 0.004
    )
    Bridge.UI.setRelPos(resTxt, Bridge.UI.Anchor.CENTER, resStrip.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(resTxt, true)

    -- 首领专属大血条：首领存活时显示（含可选首领红月之主·蕾咪），不依赖顶部细进度线
    local bb = UiLayoutCfg.hud.bossBar
    local bossBar = UiKit.CreateBox({
        name = "spire_boss_bar",
        parent = gameUI,
        w = bb.w,
        h = bb.h,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidianHud,
        fillAlpha = 242,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(bossBar.root, Bridge.UI.Anchor.TOP, bb.x, bb.y)
    local bossBarTrim = Bridge.UI.createBackdrop("spire_boss_bar_trim", bossBar.root,
        UiLayoutCfg.tex.borderGoldBright, bb.w - 0.008, 0.0008)
    Bridge.UI.setRelPos(bossBarTrim, Bridge.UI.Anchor.TOP, bossBar.root, Bridge.UI.Anchor.TOP, 0, -0.002)
    Bridge.UI.setIgnoreTrackEvents(bossBarTrim, true)
    local bossBarName = Bridge.UI.createText("spire_boss_bar_name", bossBar.root, "",
        UiLayoutCfg.fonts.body, Bridge.UI.Align.LEFT, bb.w - 0.084, 0.018)
    Bridge.UI.setRelPos(bossBarName, Bridge.UI.Anchor.TOP_LEFT, bossBar.root, Bridge.UI.Anchor.TOP_LEFT, 0.010, -0.005)
    Bridge.UI.setIgnoreTrackEvents(bossBarName, true)
    local bossBarPct = Bridge.UI.createText("spire_boss_bar_pct", bossBar.root, "",
        UiLayoutCfg.fonts.body, Bridge.UI.Align.RIGHT, 0.070, 0.018)
    Bridge.UI.setRelPos(bossBarPct, Bridge.UI.Anchor.TOP_RIGHT, bossBar.root, Bridge.UI.Anchor.TOP_RIGHT, -0.010, -0.005)
    Bridge.UI.setIgnoreTrackEvents(bossBarPct, true)
    local bossTrackW, bossTrackH = bb.w - 0.020, 0.015
    local bossTrack = Bridge.UI.createBackdrop("spire_boss_bar_track", bossBar.root,
        UiLayoutCfg.tex.barTrack, bossTrackW, bossTrackH)
    Bridge.UI.setRelPos(bossTrack, Bridge.UI.Anchor.BOTTOM_LEFT, bossBar.root, Bridge.UI.Anchor.BOTTOM_LEFT, 0.010, 0.006)
    Bridge.UI.setIgnoreTrackEvents(bossTrack, true)
    local bossFill = Bridge.UI.createBackdrop("spire_boss_bar_fill", bossTrack,
        UiLayoutCfg.tex.barFlame, bossTrackW, bossTrackH)
    Bridge.UI.setRelPos(bossFill, Bridge.UI.Anchor.LEFT, bossTrack, Bridge.UI.Anchor.LEFT, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(bossFill, true)
    local bossHpTxt = Bridge.UI.createText("spire_boss_bar_hp", bossTrack, "",
        0.0086, Bridge.UI.Align.CENTER, bossTrackW - 0.008, bossTrackH - 0.002)
    Bridge.UI.setRelPos(bossHpTxt, Bridge.UI.Anchor.CENTER, bossTrack, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(bossHpTxt, true)
    bossBar.setVisible(false)

    banner.setVisible(false)
    toggleBtn.setVisible(false)
    resStrip.setVisible(false)

    _frames.topHud = {
        banner = banner,
        showHealth = showHealth,
        infoTxt = infoTxt,
        toggleBtn = toggleBtn,
        bossBtn = bossBtn,
        resStrip = resStrip,
        resTxt = resTxt,
        portalMode = false,
        bossBar = bossBar,
        bossBarName = bossBarName,
        bossBarPct = bossBarPct,
        bossBarFill = bossFill,
        bossBarHp = bossHpTxt,
        bossTrackW = bossTrackW,
        bossTrackH = bossTrackH,
    }
end

---购买与升级状态由同步快照决定。满级巨斧只打开星铸入口，避免连点直接消耗金币。
local function showEquipmentTip(slot)
    local v = slot.view
    if not v then return end
    local rb = UiLayoutCfg.hud.relicBar
    local rank = v.owned and string.format("Lv.%d / %d", v.level, v.maxLevel) or "尚未购入"
    local title = UiKit.RarityColor(v.rarity or 1, v.name) .. "    " .. rank
    local lines = {}
    if v.owned then
        lines[#lines + 1] = UiKit.Color("textSub", "当前    ") .. formatStatsLines(v.stats, 3)
    end
    if not v.isMax then
        lines[#lines + 1] = UiKit.Color("ok", v.owned and "下级    " or "购入    ") .. formatStatsLines(v.nextStats, 3)
    end
    local bonus = (v.maxDesc or ""):gsub("^MAX突破：", ""):gsub("CDR", "冷却缩减")
    if bonus ~= "" then
        lines[#lines + 1] = UiKit.Color("gold", v.isMax and "已突破    " or "满级    ") .. bonus
    end
    if slot.forge then
        lines[#lines + 1] = UiKit.Color("gold", "打开装备面板进行星铸    /    " .. Balance.survival.forgeCost .. " 金")
    elseif not v.isMax then
        local cost = v.nextCost or 0
        local hint = string.format("点击%s    /    %d 金", v.owned and "升级" or "购买", cost)
        if slot.gold < cost then
            hint = string.format("需要 %d 金    /    还差 %d 金", cost, cost - slot.gold)
        end
        lines[#lines + 1] = UiKit.Color(slot.gold >= cost and "ok" or "danger", hint)
    end
    local body = table.concat(lines, "\n")
    local _, breaks = body:gsub("\n", "")
    local height = 0.042 + (breaks + 1) * 0.016
    -- 上移至状态图标带上方，靠左的槽位也避开被动列。
    local status = UiLayoutCfg.hud.heroStatus
    local base = status.buffBottom + math.ceil(status.buffMax / status.buffCols) * (status.buffSize + status.buffGap)
    UiKit.ShowTooltip(title, body, math.max(rb.left, UiLayoutCfg.hud.synergyDock.left + UiLayoutCfg.hud.synergyDock.w + 0.006),
        base + height, 0.292, height)
end

local function showArmoryTip(slot)
    local v = slot.view
    if not v then return end
    local title = UiKit.Color("gold", v.name)
    local lines = {}
    if v.kind == "kill" then
        local lbl = STAT_LABELS[v.stat] or tostring(v.stat or "属性")
        lines[#lines + 1] = UiKit.Color("textSub", "效果    ") .. string.format("团队击杀 / 每次 +1 %s（上限 +%d）", lbl, v.cap or 60)
        if v.owned then
            lines[#lines + 1] = UiKit.Color("ok", "成长    ") .. string.format("%s +%d / %d（已累计击杀 %d）", lbl, v.kills or 0, v.cap or 60, v.kills or 0)
            lines[#lines + 1] = UiKit.Color("gold", (v.kills or 0) >= (v.cap or 60) and "已满层 · 击杀不再增加" or "持续生效 · 击杀全队共享")
        else
            lines[#lines + 1] = UiKit.Color("gold", "价格    ") .. tostring(v.nextCost or 0) .. " 金（购入后开始累计）"
            lines[#lines + 1] = UiKit.Color("textSub", "提示    ") .. (v.desc or "")
        end
    else
        if v.owned then
            lines[#lines + 1] = UiKit.Color("textSub", "当前    ") .. formatStatsLines(v.stats, 3)
        end
        if not v.isMax then
            local cost = v.nextCost or 0
            lines[#lines + 1] = UiKit.Color("ok", v.owned and "下级    " or "购入    ") .. formatStatsLines(v.nextStats, 3)
            lines[#lines + 1] = UiKit.Color(slot.gold >= cost and "gold" or "danger", string.format("%s    /    %d 金", v.owned and "点击升级" or "点击购买", cost))
        else
            lines[#lines + 1] = UiKit.Color("gold", "已满级    ") .. (v.desc or "")
        end
    end
    local body = table.concat(lines, "\n")
    local _, breaks = body:gsub("\n", "")
    local height = 0.042 + (breaks + 1) * 0.016
    local ci = UiLayoutCfg.hud.consoleInventory
    UiKit.ShowTooltip(title, body, ci.left - 0.330, ci.bottom + ci.h + 0.006 + height, 0.300, height)
end

local function buildRelicBar()
    local rb = UiLayoutCfg.hud.relicBar
    local box = UiKit.CreateBox({
        name = "spire_relic_bar", parent = Bridge.UI.getGameUI(),
        w = rb.w, h = rb.h, borderTex = UiLayoutCfg.tex.borderSlate,
        fillTex = UiLayoutCfg.tex.fillObsidianHud, ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(box.root, Bridge.UI.Anchor.BOTTOM_LEFT, rb.left, rb.bottom)
    local slots = {}
    local count, gap = #SpireEquip.SLOTS, 0.002
    local width, height = (rb.w - gap * (count + 1)) / count, rb.h - gap * 2
    local iconSize = math.min(height - 0.006, width * 0.40)
    local labelW = width - iconSize - 0.005
    for i, key in ipairs(SpireEquip.SLOTS) do
        local def = Balance.simpleEquips[key]
        local card = UiKit.CreateBox({
            name = "spire_relic_slot_" .. i, parent = box.root,
            w = width, h = height, borderTex = UiLayoutCfg.tex.borderDim,
            fillTex = UiLayoutCfg.tex.fillInset, ignoreTrack = true,
        })
        Bridge.UI.setRelPos(card.root, Bridge.UI.Anchor.LEFT, box.root, Bridge.UI.Anchor.LEFT, gap + (i - 1) * (width + gap), 0)
        local icon = Bridge.UI.createBackdrop("spire_relic_ico_" .. i, card.root, def.icon, iconSize, iconSize)
        Bridge.UI.setRelPos(icon, Bridge.UI.Anchor.LEFT, card.root, Bridge.UI.Anchor.LEFT, 0.002, 0)
        Bridge.UI.setIgnoreTrackEvents(icon, true)
        local level = Bridge.UI.createText("spire_relic_more_" .. i, card.root, "", UiLayoutCfg.fonts.badge,
            Bridge.UI.Align.CENTER, labelW, height * 0.44)
        local cost = Bridge.UI.createText("spire_relic_stk_" .. i, card.root, "", UiLayoutCfg.fonts.badge,
            Bridge.UI.Align.CENTER, labelW, height * 0.44)
        for row, frame in ipairs({level, cost}) do
            Bridge.UI.setRelPos(frame, Bridge.UI.Anchor.RIGHT, card.root, Bridge.UI.Anchor.RIGHT,
                -0.0015, (1.5 - row) * height * 0.42)
            Bridge.UI.setIgnoreTrackEvents(frame, true)
        end
        local slot = { box = card, ico = icon, stk = cost, more = level, slotKey = key }
        slots[i] = slot
        local hit = Bridge.japi.DzCreateFrameByTagName("BUTTON", "spire_relic_hit_" .. i, card.root, "", 0)
        if hit and hit ~= 0 then
            Bridge.japi.DzFrameSetSize(hit, width, height)
            Bridge.UI.setRelPos(hit, Bridge.UI.Anchor.CENTER, card.root, Bridge.UI.Anchor.CENTER, 0, 0)
            Bridge.UI.onEvent(hit, Bridge.UI.Event.CLICK, function()
                if slot.forge then
                    SpireUI.toggleModal("spire_equip")
                elseif slot.view and not slot.view.isMax then
                    UiSync.request("spire_equip_click", slot.slotKey)
                end
            end)
            Bridge.UI.onEvent(hit, Bridge.UI.Event.ENTER, function()
                slot.hover = true
                card.setFillTex(UiLayoutCfg.tex.fillSlateHover)
                showEquipmentTip(slot)
            end)
            Bridge.UI.onEvent(hit, Bridge.UI.Event.LEAVE, function()
                slot.hover = false
                card.setFillTex(slot.fill)
                UiKit.HideTooltip()
            end)
        end
    end
    box.setVisible(false)
    _frames.relicBar = { box = box, slots = slots }
end

local function refreshGear(slot, v, gold, forge)
    if not v then
        slot.view = nil
        slot.box.setVisible(false)
        return
    end
    local changed = not slot.view or slot.view.level ~= v.level or slot.gold ~= gold or slot.forge ~= forge
    slot.view, slot.gold, slot.forge = v, gold, forge
    slot.box.setVisible(true)
    slot.fill = v.owned and UiLayoutCfg.tex.fillSlate or UiLayoutCfg.tex.fillInset
    slot.box.setFillTex(slot.hover and UiLayoutCfg.tex.fillSlateHover or slot.fill)
    slot.box.setBorderTex(forge and UiLayoutCfg.tex.borderGoldBright
        or (v.owned and UiLayoutCfg.rarityTex[v.rarity]) or UiLayoutCfg.tex.borderDim)
    Bridge.UI.setTexture(slot.ico, v.icon)
    Bridge.UI.setAlpha(slot.ico, v.owned and 255 or 145)
    local rank = v.owned and ("L" .. v.level) or "购入"
    Bridge.UI.setText(slot.more, UiKit.Color(v.owned and "textMain" or "textSub", rank))
    if v.isMax then
        Bridge.UI.setText(slot.stk, UiKit.Color(forge and "gold" or "ok", forge and "星铸" or "满级"))
    else
        local cost = v.nextCost or 0
        Bridge.UI.setText(slot.stk, UiKit.Color(gold >= cost and "gold" or "danger", cost .. "金"))
    end
    if slot.hover and changed then showEquipmentTip(slot) end
end

local function refreshArmorySlot(slot, v, gold)
    if not v then
        slot.view = nil
        return
    end
    local changed = not slot.view or slot.view.level ~= v.level or slot.view.kills ~= v.kills or slot.gold ~= gold
    slot.view, slot.gold = v, gold
    Bridge.UI.setTexture(slot.ico, v.icon)
    Bridge.UI.setAlpha(slot.ico, v.owned and 255 or 140)
    slot.fill = v.owned and UiLayoutCfg.tex.fillSlate or UiLayoutCfg.tex.fillInset
    slot.box.setFillTex(slot.hover and UiLayoutCfg.tex.fillSlateHover or slot.fill)
    if v.kind == "kill" then
        if v.owned then
            local full = (v.kills or 0) >= (v.cap or 60)
            slot.box.setBorderTex(full and UiLayoutCfg.tex.borderGoldBright or UiLayoutCfg.tex.borderGold)
            Bridge.UI.setText(slot.badge, UiKit.Color(full and "gold" or "ok", full and "满" or "杀"))
            Bridge.UI.setText(slot.cost, UiKit.Color(full and "gold" or "ok",
                string.format("%d/%d", v.kills or 0, v.cap or 60)))
        else
            slot.box.setBorderTex(UiLayoutCfg.tex.borderDim)
            Bridge.UI.setText(slot.badge, "")
            local cost = v.nextCost or 0
            Bridge.UI.setText(slot.cost, UiKit.Color(gold >= cost and "gold" or "danger", cost .. "金"))
        end
    else
        slot.box.setBorderTex(v.owned and (v.isMax and UiLayoutCfg.tex.borderGoldBright or UiLayoutCfg.tex.borderGold)
            or UiLayoutCfg.tex.borderDim)
        Bridge.UI.setText(slot.badge, v.owned and UiKit.Color("textMain", "L" .. v.level) or "")
        if v.isMax then
            Bridge.UI.setText(slot.cost, UiKit.Color("gold", "满级"))
        else
            local cost = v.nextCost or 0
            Bridge.UI.setText(slot.cost, UiKit.Color(gold >= cost and "gold" or "danger", cost .. "金"))
        end
    end
    if slot.hover and changed then showArmoryTip(slot) end
end

---战斗快捷功能带
local function buildActionDock()
    local ad = UiLayoutCfg.hud.actionDock
    local box = UiKit.CreateBox({
        name = "spire_action_dock",
        parent = Bridge.UI.getGameUI(),
        w = ad.w,
        h = ad.h,
        borderTex = UiLayoutCfg.tex.borderSlate,
        fillTex = UiLayoutCfg.tex.fillObsidianHud,
        fillAlpha = 230,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(box.root, Bridge.UI.Anchor.BOTTOM_LEFT, ad.left, ad.bottom)

    local defs = {
        { key = "dash",    name = "spire_act_dash",    text = "闪步", style = "green", onClick = function() UiSync.request("spire_dash", "") end },
        { key = "skills",  name = "spire_act_skills",  text = "技能", style = "slate",  onClick = function() SpireUI.toggleModal("spire_skills") end },
        { key = "equip",   name = "spire_act_equip",   text = "装备", style = "slate", onClick = function() SpireUI.toggleModal("spire_equip") end },
        { key = "bonds",   name = "spire_act_bonds",   text = "羁绊", style = "gold", onClick = function() SpireUI.toggleModal("spire_bonds") end },
        { key = "talents", name = "spire_act_talents", text = "天赋", style = "slate",  onClick = function() SpireUI.toggleModal("spire_talents") end },
        { key = "meta",    name = "spire_act_meta",    text = "档案", style = "slate", onClick = function() PanelMeta.toggle() end },
    }
    local btns = {}
    local gap, padX = 0.002, 0.003
    local bw, bh = (ad.w - padX * 2 - gap * (#defs - 1)) / #defs, ad.h - 0.008
    for i = 1, #defs do
        local d = defs[i]
        local btn = UiKit.CreateButton({
            name = d.name,
            shine = d.key == "skills" and "manual" or nil,
            parent = box.root,
            w = bw,
            h = bh,
            text = d.text,
            style = d.style,
            fontSize = 0.0092,
            onClick = d.onClick,
        })
        Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.LEFT, box.root, Bridge.UI.Anchor.LEFT, padX + (i - 1) * (bw + gap), 0)
        btns[d.key] = btn
    end

    box.setVisible(false)
    _frames.actionDock = { box = box, btns = btns }
end

---构建左侧窄条可折叠进化被动列（复用 spire_synergy_dock 坐标绑定，展示已继承进化被动）
local function buildSynergyDock()
    local sd = UiLayoutCfg.hud.synergyDock
    local box = UiKit.CreateBox({
        name = "spire_synergy_dock",
        parent = Bridge.UI.getGameUI(),
        w = sd.w,
        h = sd.fullH,
        borderTex = UiLayoutCfg.tex.borderSlate,
        fillTex = UiLayoutCfg.tex.fillObsidianHud,
        fillAlpha = 228,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(box.root, Bridge.UI.Anchor.TOP_LEFT, sd.left, sd.top)

    local headBar = Bridge.UI.createBackdrop("spire_syn_headbg", box.root, UiLayoutCfg.tex.fillHeader, sd.w - 0.004, 0.022)
    Bridge.UI.setRelPos(headBar, Bridge.UI.Anchor.TOP, box.root, Bridge.UI.Anchor.TOP, 0, -0.002)
    Bridge.UI.setIgnoreTrackEvents(headBar, true)

    local headTxt = Bridge.UI.createText("spire_syn_head", box.root, "", UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, sd.w - 0.030, 0.018)
    UiKit.bindHeading(headTxt, UiLayoutCfg.fonts.sub, UiKit.Color("gold", "进化被动"))
    Bridge.UI.setRelPos(headTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.005, -0.004)
    Bridge.UI.setIgnoreTrackEvents(headTxt, true)

    local state = { collapsed = false }
    local rows = {}
    for i = 1, 5 do
        local idx = i
        local rowBox = UiKit.CreateBox({
            name = "spire_syn_row_" .. i,
            parent = box.root,
            w = sd.w - 0.008,
            h = 0.024,
            borderTex = UiLayoutCfg.tex.borderDim,
            fillTex = UiLayoutCfg.tex.fillInset,
            inset = 0.0010,
            ignoreTrack = true,
        })
        Bridge.UI.setRelPos(rowBox.root, Bridge.UI.Anchor.TOP, box.root, Bridge.UI.Anchor.TOP, 0, -0.027 - (i - 1) * 0.0265)

        local ico = Bridge.UI.createBackdrop("spire_syn_ico_" .. i, rowBox.root, [[common\icons\BTNCommonScrollTome.blp]], 0.018, 0.018)
        Bridge.UI.setRelPos(ico, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.003, 0)
        Bridge.UI.setIgnoreTrackEvents(ico, true)

        local nameTxt = Bridge.UI.createText("spire_syn_name_" .. i, rowBox.root, "待解锁", UiLayoutCfg.fonts.badge, Bridge.UI.Align.LEFT, 0.044, 0.016)
        Bridge.UI.setRelPos(nameTxt, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.024, 0)
        Bridge.UI.setIgnoreTrackEvents(nameTxt, true)

        local cntTxt = Bridge.UI.createText("spire_syn_cnt_" .. i, rowBox.root, "", UiLayoutCfg.fonts.badge, Bridge.UI.Align.RIGHT, 0.018, 0.016)
        Bridge.UI.setRelPos(cntTxt, Bridge.UI.Anchor.RIGHT, rowBox.root, Bridge.UI.Anchor.RIGHT, -0.003, 0)
        Bridge.UI.setIgnoreTrackEvents(cntTxt, true)

        local hit = Bridge.japi.DzCreateFrameByTagName("BUTTON", "spire_syn_hit_" .. i, rowBox.root, "", 0)
        if hit ~= nil and hit ~= 0 then
            Bridge.japi.DzFrameSetSize(hit, sd.w - 0.008, 0.024)
            if type(Bridge.japi.DzFrameSetAllPoints) == "function" then
                Bridge.japi.DzFrameSetAllPoints(hit, rowBox.root)
            else
                Bridge.UI.setRelPos(hit, Bridge.UI.Anchor.CENTER, rowBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
            end
            Bridge.UI.onEvent(hit, Bridge.UI.Event.ENTER, function()
                local row = rows[idx]
                if row and row.passive then
                    UiKit.ShowTooltip("|cfff0d39b" .. row.passive.name .. "|r", row.passive.desc or "", sd.left + sd.w + 0.006, sd.top, 0.256, 0.088)
                else
                    UiKit.ShowTooltip("|cffa6b9ca进化被动槽|r", "转职或融合可永久继承新被动。超过五项后，点击被动切换查看。", sd.left + sd.w + 0.006, sd.top, 0.256, 0.076)
                end
            end)
            Bridge.UI.onEvent(hit, Bridge.UI.Event.CLICK, function()
                state.page = ((state.page or 0) + 1) % (state.pageCount or 1)
                UiKit.HideTooltip()
                SpireUI.refresh()
            end)
            Bridge.UI.onEvent(hit, Bridge.UI.Event.LEAVE, function()
                UiKit.HideTooltip()
            end)
        end

        rows[i] = { box = rowBox, ico = ico, nameTxt = nameTxt, cntTxt = cntTxt, passive = nil }
    end

    local btnToggle = nil
    btnToggle = UiKit.CreateButton({
        name = "spire_syn_toggle", parent = box.root, w = 0.020, h = 0.017,
        text = "收", style = "slate", fontSize = 0.0088,
        onClick = function()
            state.collapsed = not state.collapsed
            box.setSize(sd.w, state.collapsed and sd.miniH or sd.fullH)
            btnToggle.setText(state.collapsed and "展" or "收")
            for i = 1, 5 do
                rows[i].box.setVisible(not state.collapsed)
            end
        end,
    })
    Bridge.UI.setRelPos(btnToggle.root, Bridge.UI.Anchor.TOP_RIGHT, box.root, Bridge.UI.Anchor.TOP_RIGHT, -0.003, -0.004)

    box.setVisible(false)
    _frames.synergyDock = { box = box, rows = rows, btnToggle = btnToggle, state = state, cfg = sd }
end

---构建左上角英雄聚焦 + 快捷系统图标条（全自定义模式替代原生左上角英雄头像列）
local function buildTopLeftBar()
    if UiLayoutCfg.fullCustomHud ~= true or not UiLayoutCfg.hud.topLeftBar then
        return
    end
    local tl = UiLayoutCfg.hud.topLeftBar
    local gameUI = Bridge.UI.getGameUI()
    local box = UiKit.CreateBox({
        name = "spire_topleft_bar",
        parent = gameUI,
        w = tl.w,
        h = tl.h,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidianHud,
        fillAlpha = 232,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(box.root, Bridge.UI.Anchor.TOP_LEFT, tl.left, tl.top)

    local heroBtn = UiKit.CreateButton({
        name = "spire_tl_hero",
        parent = box.root,
        w = 0.036,
        h = 0.034,
        text = "",
        icon = [[common\icons\BTNCommonScrollTome.blp]],
        iconSize = 0.028,
        iconPad = 0.004,
        style = "gold",
        onClick = function()
            local lp = Bridge.Player and Bridge.Player.localPlayer and Bridge.Player.localPlayer()
            local h = Entity.getHero(localPid())
            if h ~= nil and lp ~= nil then
                if type(Bridge.Player.selectUnit) == "function" then
                    pcall(Bridge.Player.selectUnit, lp, h)
                end
                if type(Bridge.Player.panCamera) == "function" and type(Bridge.Unit.getXY) == "function" then
                    local hx, hy = Bridge.Unit.getXY(h)
                    if hx ~= nil and hy ~= nil then
                        pcall(Bridge.Player.panCamera, lp, hx, hy)
                    end
                end
            end
        end,
        onEnter = function()
            UiKit.ShowTooltip("|cfff0d39b英雄快速聚焦|r", "点击立即选中主角并把镜头拉回英雄位置", tl.left, tl.top - tl.h - 0.004, 0.210, 0.064)
        end,
        onLeave = function()
            UiKit.HideTooltip()
        end,
    })
    Bridge.UI.setRelPos(heroBtn.root, Bridge.UI.Anchor.LEFT, box.root, Bridge.UI.Anchor.LEFT, 0.004, 0)

    local defs = {
        { key = "skills", text = "技能", icon = [[common\icons\BTNCommonScrollTome.blp]], tip = "查看/升级 Q W E R 英雄技能", onClick = function() SpireUI.toggleModal("spire_skills") end },
        { key = "equip",  text = "装备", icon = [[common\icons\BTNCommonLongsword.blp]],  tip = "购买或使用金币升级 6 件神兵装备 (Lv.1->Lv.10 MAX)", onClick = function() SpireUI.toggleModal("spire_equip") end },
        { key = "meta",   text = "档案", icon = [[common\icons\BTNCommonSunAmulet.blp]],  tip = "查看通关记录、无尽最高层与局外加成", onClick = function() PanelMeta.toggle() end },
    }
    local btns = {}
    local bw, bh, gap = 0.040, 0.032, 0.003
    for i = 1, #defs do
        local d = defs[i]
        local b = UiKit.CreateButton({
            name = "spire_tl_" .. d.key,
            parent = box.root,
            w = bw,
            h = bh,
            text = d.text,
            style = "slate",
            fontSize = UiLayoutCfg.fonts.badge,
            onClick = d.onClick,
            onEnter = function()
                UiKit.ShowTooltip("|cfff0d39b" .. d.text .. "面板|r", d.tip, tl.left, tl.top - tl.h - 0.004, 0.210, 0.064)
            end,
            onLeave = function()
                UiKit.HideTooltip()
            end,
        })
        Bridge.UI.setRelPos(b.root, Bridge.UI.Anchor.LEFT, box.root, Bridge.UI.Anchor.LEFT, 0.044 + (i - 1) * (bw + gap), 0)
        btns[d.key] = b
    end

    box.setVisible(false)
    _frames.topLeftBar = { box = box, heroBtn = heroBtn, btns = btns }
end

---构建全自定义底部控制台（隐藏原版框体 + 自绘小地图框/左工具栏/6格行囊框/12格技能框并搬入原生交互网格）
local function buildCustomConsole()
    if UiLayoutCfg.fullCustomHud ~= true then
        return
    end
    if type(Bridge.UI.hideNativeInterface) == "function" then
        Bridge.UI.hideNativeInterface()
    end

    local gameUI = Bridge.UI.getGameUI()
    local hasLower = type(Bridge.UI.hasLowerLevelFrame) == "function" and Bridge.UI.hasLowerLevelFrame()
    local lowerUI = (type(Bridge.UI.getLowerLevelFrame) == "function" and Bridge.UI.getLowerLevelFrame()) or gameUI
    local bgFillAlpha = hasLower and 245 or 0
    local cm = UiLayoutCfg.hud.consoleMinimap
    local cl = UiLayoutCfg.hud.consoleLeftTools
    local ci = UiLayoutCfg.hud.consoleInventory
    local cc = UiLayoutCfg.hud.consoleCommand

    -- 底纹只挂在 LowerLevelFrame 上，保留原生指令、道具与拖放。
    local function heading(parent, key, width, label)
        if hasLower or key == "spire_lt_head" then
            local strip = Bridge.UI.createBackdrop(key .. "_strip", parent, UiLayoutCfg.tex.consoleHeader, width - 0.002, 0.017)
            Bridge.UI.setRelPos(strip, Bridge.UI.Anchor.TOP, parent, Bridge.UI.Anchor.TOP, 0, -0.001)
            Bridge.UI.setIgnoreTrackEvents(strip, true)
        end
        local text = Bridge.UI.createText(key, parent, "", UiLayoutCfg.fonts.body, Bridge.UI.Align.CENTER, width - 0.008, 0.017)
        UiKit.bindHeading(text, UiLayoutCfg.fonts.body, UiKit.Color("gold", label))
        Bridge.UI.setRelPos(text, Bridge.UI.Anchor.TOP, parent, Bridge.UI.Anchor.TOP, 0, -0.001)
        Bridge.UI.setIgnoreTrackEvents(text, true)
    end

    -- 槽底与可操作按钮使用相同的尺寸、间距和居中规则。
    local function socketRect(area, columns, row, col)
        local gap = 0.003
        local pitch = math.min((area.w - 0.006) / columns, (area.h - 0.021) / 3)
        local size = pitch - gap
        local x = area.left + (area.w - pitch * columns + gap) * 0.5 + col * pitch
        local y = area.bottom + (area.h - 0.017 - pitch * 3 + gap) * 0.5 + (2 - row) * pitch
        return x, y, size
    end
    local function sockets(parent, area, columns)
        if not hasLower then return end
        for row = 0, 2 do
            for col = 0, columns - 1 do
                local name = columns == 2 and ("spire_ci_slot_" .. (row * 2 + col))
                    or string.format("spire_cc_slot_%d_%d", row, col)
                local x, y, size = socketRect(area, columns, row, col)
                local cell = UiKit.CreateBox({
                    name = name, parent = parent, w = size, h = size,
                    borderTex = columns == 4 and row == 2 and UiLayoutCfg.tex.borderGold or UiLayoutCfg.tex.borderSlate,
                    fillTex = UiLayoutCfg.tex.consoleSocket, inset = 0.0008, ignoreTrack = true,
                })
                Bridge.UI.setRelPos(cell.root, Bridge.UI.Anchor.BOTTOM_LEFT, parent, Bridge.UI.Anchor.BOTTOM_LEFT,
                    x - area.left, y - area.bottom)
            end
        end
    end

    -- 1) 小地图黑曜金底座（挂 LowerLevelFrame，严格位于原生小地图下方）
    local minimapBox = UiKit.CreateBox({
        name = "spire_console_minimap",
        parent = lowerUI,
        w = cm.w,
        h = cm.h,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        fillAlpha = bgFillAlpha,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(minimapBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, cm.left, cm.bottom)
    heading(minimapBox.root, "spire_cm_title", cm.w, "星穹雷达")

    -- 2) 左侧便捷工具栏（头顶血条本地开关 / AI战术切换 / 上下文选门复开）
    local leftToolsBox = UiKit.CreateBox({
        name = "spire_console_left_tools",
        parent = gameUI,
        w = cl.w,
        h = cl.h,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        fillAlpha = 248,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(leftToolsBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, cl.left, cl.bottom)
    heading(leftToolsBox.root, "spire_lt_head", cl.w, "快捷操作")

    local btnHpBar = nil
    btnHpBar = UiKit.CreateButton({
        name = "spire_lt_hpbar",
        parent = leftToolsBox.root,
        w = cl.w - 0.010,
        h = 0.032,
        text = "|cff8cd5bc血条  开|r",
        style = "slate",
        active = PanelOverheadBars.isEnabled(),
        fontSize = UiLayoutCfg.fonts.sub,
        onClick = function()
            local nextState = not PanelOverheadBars.isEnabled()
            PanelOverheadBars.setEnabled(nextState)
            btnHpBar.setActive(nextState)
            btnHpBar.setText(nextState and "|cff8cd5bc血条  开|r" or "|cffa6b9ca血条  关|r")
        end,
    })
    Bridge.UI.setRelPos(btnHpBar.root, Bridge.UI.Anchor.TOP, leftToolsBox.root, Bridge.UI.Anchor.TOP, 0, -0.024)

    local btnTactic = UiKit.CreateButton({
        name = "spire_lt_tactic",
        parent = leftToolsBox.root,
        w = cl.w - 0.010,
        h = 0.032,
        text = "AI  随行",
        style = "slate",
        fontSize = UiLayoutCfg.fonts.sub,
        onClick = function()
            local snap = SpireUI.getSnapshot(localPid())
            if snap and snap.hasActiveAI then
                local cur = snap.aiTactic or "follow"
                local nextT = _tacticOrder[1]
                for idx = 1, #_tacticOrder do
                    if _tacticOrder[idx] == cur then
                        nextT = _tacticOrder[(idx % #_tacticOrder) + 1]
                        break
                    end
                end
                UiSync.request("spire_ai_tactic", nextT)
            else
                SpireUI.toggleModal("spire_equip")
            end
        end,
    })
    Bridge.UI.setRelPos(btnTactic.root, Bridge.UI.Anchor.TOP, leftToolsBox.root, Bridge.UI.Anchor.TOP, 0, -0.062)

    local btnContext = UiKit.CreateButton({
        name = "spire_lt_context",
        parent = leftToolsBox.root,
        w = cl.w - 0.010,
        h = 0.034,
        text = "进化 / 装备",
        style = "gold",
        fontSize = UiLayoutCfg.fonts.sub,
        onClick = function()
            openContextualModal()
        end,
    })
    Bridge.UI.setRelPos(btnContext.root, Bridge.UI.Anchor.BOTTOM, leftToolsBox.root, Bridge.UI.Anchor.BOTTOM, 0, 0.008)

    -- 3) 6 格属性商店黑曜金底框（挂 LowerLevelFrame，替代无用的原生空行囊）
    local invBox = UiKit.CreateBox({
        name = "spire_console_inventory",
        parent = lowerUI,
        w = ci.w,
        h = ci.h,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        fillAlpha = bgFillAlpha,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(invBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, ci.left, ci.bottom)
    heading(invBox.root, "spire_ci_head", ci.w, "属性商店")

    local armorySlots = {}
    for i = 1, #SpireArmory.ITEM_ORDER do
        local itemId = SpireArmory.ITEM_ORDER[i]
        local def = Balance.armoryItems[itemId]
        local row, col = math.floor((i - 1) / 2), (i - 1) % 2
        local sx, sy, size = socketRect(ci, 2, row, col)
        local cell = UiKit.CreateBox({
            name = "spire_armory_slot_" .. i,
            parent = invBox.root,
            w = size,
            h = size,
            borderTex = UiLayoutCfg.tex.borderDim,
            fillTex = UiLayoutCfg.tex.fillInset,
            inset = 0.0008,
            ignoreTrack = true,
        })
        Bridge.UI.setRelPos(cell.root, Bridge.UI.Anchor.BOTTOM_LEFT, invBox.root,
            Bridge.UI.Anchor.BOTTOM_LEFT, sx - ci.left, sy - ci.bottom)
        local icoSize = size * 0.62
        local ico = Bridge.UI.createBackdrop("spire_armory_ico_" .. i, cell.root,
            (def and def.icon) or [[common\icons\BTNCommonLongsword.blp]], icoSize, icoSize)
        Bridge.UI.setRelPos(ico, Bridge.UI.Anchor.TOP, cell.root, Bridge.UI.Anchor.TOP, 0, -0.0015)
        Bridge.UI.setIgnoreTrackEvents(ico, true)
        local badge = Bridge.UI.createText("spire_armory_badge_" .. i, cell.root, "",
            0.0070, Bridge.UI.Align.RIGHT, size * 0.52, 0.008)
        Bridge.UI.setRelPos(badge, Bridge.UI.Anchor.TOP_RIGHT, cell.root, Bridge.UI.Anchor.TOP_RIGHT, -0.001, -0.001)
        Bridge.UI.setIgnoreTrackEvents(badge, true)
        local costTxt = Bridge.UI.createText("spire_armory_cost_" .. i, cell.root, "",
            0.0072, Bridge.UI.Align.CENTER, size - 0.003, 0.009)
        Bridge.UI.setRelPos(costTxt, Bridge.UI.Anchor.BOTTOM, cell.root, Bridge.UI.Anchor.BOTTOM, 0, 0.0008)
        Bridge.UI.setIgnoreTrackEvents(costTxt, true)
        local slot = {
            box = cell, ico = ico, badge = badge, cost = costTxt,
            itemId = itemId, hover = false, fill = UiLayoutCfg.tex.fillInset,
        }
        armorySlots[i] = slot
        local hit = Bridge.japi.DzCreateFrameByTagName("BUTTON", "spire_armory_hit_" .. i, cell.root, "", 0)
        if hit and hit ~= 0 then
            Bridge.japi.DzFrameSetSize(hit, size, size)
            if type(Bridge.japi.DzFrameSetAllPoints) == "function" then
                Bridge.japi.DzFrameSetAllPoints(hit, cell.root)
            else
                Bridge.UI.setRelPos(hit, Bridge.UI.Anchor.CENTER, cell.root, Bridge.UI.Anchor.CENTER, 0, 0)
            end
            Bridge.UI.onEvent(hit, Bridge.UI.Event.CLICK, function()
                if slot.view and not slot.view.isMax then
                    UiSync.request("spire_armory_buy", slot.itemId)
                end
            end)
            Bridge.UI.onEvent(hit, Bridge.UI.Event.ENTER, function()
                slot.hover = true
                cell.setFillTex(UiLayoutCfg.tex.fillSlateHover)
                showArmoryTip(slot)
            end)
            Bridge.UI.onEvent(hit, Bridge.UI.Event.LEAVE, function()
                slot.hover = false
                cell.setFillTex(slot.fill or UiLayoutCfg.tex.fillInset)
                UiKit.HideTooltip()
            end)
        end
    end

    -- 4) 12 格技能指令黑曜金底框（挂 LowerLevelFrame，绝不遮挡原生 12 格技能图标）
    local cmdBox = UiKit.CreateBox({
        name = "spire_console_command",
        parent = lowerUI,
        w = cc.w,
        h = cc.h,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        fillAlpha = bgFillAlpha,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(cmdBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, cc.left, cc.bottom)
    heading(cmdBox.root, "spire_cc_head", cc.w, "技能指令")

    sockets(cmdBox.root, cc, 4)

    local function syncNativeConsolePositions()
        if type(Bridge.UI.repositionNativeFrame) ~= "function" then
            return
        end
        local cMinimap = UiLayoutCfg.hud.consoleMinimap
        local cInv = UiLayoutCfg.hud.consoleInventory
        local cCmd = UiLayoutCfg.hud.consoleCommand

        local nativeMinimap = type(Bridge.UI.getMinimap) == "function" and Bridge.UI.getMinimap() or nil
        if nativeMinimap ~= nil then
            Bridge.UI.repositionNativeFrame(nativeMinimap, Bridge.UI.Anchor.BOTTOM_LEFT,
                cMinimap.left + 0.005, cMinimap.bottom + 0.004, cMinimap.w - 0.010, cMinimap.h - 0.022, true)
        end

        for slot = 0, 5 do
            local nativeInvBtn = type(Bridge.UI.getItemBarButton) == "function" and Bridge.UI.getItemBarButton(slot) or nil
            if nativeInvBtn ~= nil then
                Bridge.UI.setVisible(nativeInvBtn, false)
            end
        end

        for row = 0, 2 do
            for col = 0, 3 do
                local sx, sy, kCell = socketRect(cCmd, 4, row, col)
                local nativeCmdBtn = type(Bridge.UI.getCommandBarButton) == "function" and Bridge.UI.getCommandBarButton(row, col) or nil
                if nativeCmdBtn ~= nil then
                    Bridge.UI.repositionNativeFrame(nativeCmdBtn, Bridge.UI.Anchor.BOTTOM_LEFT, sx + 0.002, sy + 0.002, kCell - 0.004, kCell - 0.004, true)
                end
            end
        end

        local tip = type(Bridge.UI.getTooltip) == "function" and Bridge.UI.getTooltip() or nil
        if tip ~= nil then
            Bridge.UI.repositionNativeFrame(tip, Bridge.UI.Anchor.BOTTOM_RIGHT, 0.792, 0.156, nil, nil, false)
        end
        local chatMsg = type(Bridge.UI.getChatMessage) == "function" and Bridge.UI.getChatMessage() or nil
        if chatMsg ~= nil then
            Bridge.UI.repositionNativeFrame(chatMsg, Bridge.UI.Anchor.BOTTOM_LEFT, 0.010, 0.160, nil, nil, false)
        end
    end

    syncNativeConsolePositions()

    minimapBox.setVisible(false)
    leftToolsBox.setVisible(false)
    invBox.setVisible(false)
    cmdBox.setVisible(false)
    _frames.customConsole = {
        minimapBox = minimapBox,
        leftToolsBox = leftToolsBox,
        invBox = invBox,
        cmdBox = cmdBox,
        btnHpBar = btnHpBar,
        btnTactic = btnTactic,
        btnContext = btnContext,
        armorySlots = armorySlots,
        syncNativePositions = syncNativeConsolePositions,
        nativeSyncedInRun = false,
    }
end

---首发和 AI 伙伴共用上阵名单，分两排以保留头像与全名。
local function buildLobby()
    local cfg = UiLayoutCfg.lobby
    local pitch = cfg.w - 2 * cfg.inset + cfg.gap
    local cols = math.ceil(#Balance.heroOrder / 2)
    local heroGap = cols >= 9 and .003 or cfg.gap
    local heroPitch = (pitch - cfg.gap + heroGap) / cols
    local aiPitch = (pitch - cfg.soloW - cfg.gap) / cols
    local panel = UiKit.CreatePanel({
        name = "spire_lobby", w = cfg.w, h = cfg.h,
        pos = { anchor = Bridge.UI.Anchor.CENTER, x = cfg.x, y = cfg.y },
        headerTex = UiLayoutCfg.tex.skyline, headerHeight = 0.082, closable = false,
    })
    local topLeft = Bridge.UI.Anchor.TOP_LEFT
    local function label(key, text, x, y, w, h, size, align, heading)
        local frame = Bridge.UI.createText("spire_lobby_" .. key, panel.root, text,
            size, align or Bridge.UI.Align.LEFT, w, h)
        Bridge.UI.setRelPos(frame, topLeft, panel.root, topLeft, x, -y)
        Bridge.UI.setIgnoreTrackEvents(frame, true)
        if heading then UiKit.bindHeading(frame, size, text) end
        return frame
    end
    local function section(key, title, y)
        return label(key, UiKit.Color("gold", title), 0.019, y, 0.120, 0.022, UiLayoutCfg.fonts.heading, nil, true)
    end
    local function place(btn, i, step, top, rowH, count)
        local column, row = (i-1) % cols, math.floor((i-1) / cols)
        local cells = math.min(cols, count - row * cols)
        Bridge.UI.setRelPos(btn.root, topLeft, panel.root, topLeft,
            cfg.inset + (column + (cols - cells)/2) * step, -top - row * (rowH + cfg.gap))
    end
    local function shortName(hid)
        local name = Balance.heroes[hid].name
        return name:match("·(.+)$") or name
    end
    label("brand", UiKit.Color("textMain", "碎 渊 高 塔"), 0.021, 0.009, 0.32, 0.040, UiLayoutCfg.fonts.brand, nil, true)
    label("subtitle", "|cffe0c594A S T R A L    S P I R E|r     |cffc2d4de生存试炼   /   四大首领|r",
        0.022, 0.050, 0.35, 0.020, UiLayoutCfg.fonts.sub)
    section("hero_head", "首发英雄", 0.094)
    local summaryTxt = label("sum", "", 0.145, 0.094, 0.524, 0.022, UiLayoutCfg.fonts.sub, Bridge.UI.Align.RIGHT)
    local aiHead = section("ai_head", "同行伙伴", 0.222)
    local aiInfo = label("ai_info", "", 0.145, 0.222, 0.524, 0.022, UiLayoutCfg.fonts.sub, Bridge.UI.Align.RIGHT)
    local roster = label("roster", "", cfg.inset, cfg.aiTop, pitch-cfg.gap, cfg.aiH*2+cfg.gap, UiLayoutCfg.fonts.body)
    section("diff_head", "试炼难度", 0.313)
    local diffInfo = label("diff_info", "", 0.145, 0.313, 0.524, 0.022, UiLayoutCfg.fonts.sub, Bridge.UI.Align.RIGHT)
    local heroBtns = {}
    for i, hid in ipairs(Balance.heroOrder) do
        -- Keep three- and four-character names on one line at nine columns.
        local _, letters = shortName(hid):gsub("[^\128-\191]", "")
        local iconSize = letters >= 4 and .021 or letters == 3 and .026 or .031
        local font = letters >= 4 and .0101 or letters == 3 and UiLayoutCfg.fonts.sub or UiLayoutCfg.fonts.heading
        local btn = UiKit.CreateButton({
            name = "spire_lobby_h_" .. hid, parent = panel.root,
            w = heroPitch - heroGap, h = cfg.heroH,
            icon = Balance.heroes[hid].icon, iconSize = iconSize, iconPad = 0.0025,
            text = shortName(hid), fontSize = font, heading = true,
            onClick = function() UiSync.request("spire_lobby_cfg", "hero=" .. hid) end,
        })
        place(btn, i, heroPitch, cfg.heroTop, cfg.heroH, #Balance.heroOrder)
        heroBtns[hid] = btn
    end

    local aiChoices = {}
    for _, hid in ipairs(Balance.skillHeroOrder) do aiChoices[#aiChoices+1] = hid end
    aiChoices[#aiChoices+1] = "SOLO"
    local aiBtns = {}
    for i, hid in ipairs(aiChoices) do
        local btn = UiKit.CreateButton({
            name = "spire_lobby_ai_" .. hid, parent = panel.root,
            w = hid == "SOLO" and cfg.soloW or aiPitch - cfg.gap,
            h = hid == "SOLO" and cfg.aiH * 2 + cfg.gap or cfg.aiH,
            text = hid == "SOLO" and "独行" or shortName(hid), fontSize = UiLayoutCfg.fonts.body,
            onClick = function()
                local snap = SpireUI.getSnapshot(localPid())
                if snap and ((snap.humanCount or 1) > 1 or snap.pid ~= snap.leaderPid) then return end
                UiSync.request("spire_lobby_cfg", hid == "SOLO" and "solo=1" or "ai=" .. hid)
            end,
        })
        if hid == "SOLO" then
            Bridge.UI.setRelPos(btn.root, topLeft, panel.root, topLeft, cfg.inset + cols*aiPitch, -cfg.aiTop)
        else
            place(btn, i, aiPitch, cfg.aiTop, cfg.aiH, #Balance.skillHeroOrder)
        end
        aiBtns[hid] = btn
    end

    local diffBtns = {}
    for d = 1, 4 do
        local btn = UiKit.CreateButton({
            name = "spire_lobby_d_" .. d, parent = panel.root,
            w = pitch / 4 - cfg.gap, h = 0.030, text = Balance.difficulties[d].name,
            fontSize = UiLayoutCfg.fonts.body, heading = true,
            onClick = function()
                local snap = SpireUI.getSnapshot(localPid())
                if snap and snap.pid ~= snap.leaderPid then
                    Bridge.Player.msg(Bridge.Player.localPlayer(), "仅房主可调整难度。", 2.5)
                    return
                end
                UiSync.request("spire_lobby_cfg", "diff=" .. tostring(d))
            end,
        })
        Bridge.UI.setRelPos(btn.root, topLeft, panel.root, topLeft, cfg.inset + (d-1) * pitch / 4, -0.339)
        diffBtns[d] = btn
    end
    local ruleBox = UiKit.CreateBox({
        name = "spire_lobby_rulebox", parent = panel.root, w = pitch - cfg.gap, h = 0.056,
        borderTex = UiLayoutCfg.tex.borderDim, fillTex = UiLayoutCfg.tex.fillInset, ignoreTrack = true,
    })
    Bridge.UI.setRelPos(ruleBox.root, topLeft, panel.root, topLeft, cfg.inset, -0.380)
    label("rules", "|cffedcf96挑战|r    |cffc3d3df每 5 分钟一位首领，打完四位通关。队长 -boss 提前挑战，-remi 邀战蕾咪。首通解锁蕾咪。|r",
        0.031, 0.386, 0.628, 0.021, UiLayoutCfg.fonts.sub)
    label("growth", "|cffedcf96进化|r    |cffc3d3df全队首轮 30 杀后可觉醒、融合或转职。精英与首领掉落遗物，六件装备满级后可用金币星铸。|r",
        0.031, 0.408, 0.628, 0.021, UiLayoutCfg.fonts.sub)

    local readyBtn = UiKit.CreateButton({
        name = "spire_lobby_ready", parent = panel.root,
        w = 0.106, h = 0.036, fontSize = UiLayoutCfg.fonts.body, heading = true, text = "准备就绪", style = "green",
        onClick = function()
            local snap = SpireUI.getSnapshot(localPid())
            local nextVal = (snap and snap.isReady) and "0" or "1"
            UiSync.request("spire_lobby_cfg", "ready=" .. nextVal)
        end,
    })
    Bridge.UI.setRelPos(readyBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0.086, 0.015)

    local startBtn = UiKit.CreateButton({
        name = "spire_lobby_start", shine = "manual", parent = panel.root,
        w = 0.172, h = 0.036, fontSize = UiLayoutCfg.fonts.heading, heading = true, text = "开 启 试 炼", style = "gold",
        onClick = function() UiSync.request("spire_start", "1") end,
    })
    Bridge.UI.setRelPos(startBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0.239, 0.015)

    local talentBtn = UiKit.CreateButton({
        name = "spire_lobby_talents", parent = panel.root,
        w = 0.106, h = 0.036, fontSize = UiLayoutCfg.fonts.body, heading = true, text = "塔魂天赋", style = "slate",
        onClick = function() SpireUI.toggleModal("spire_talents") end,
    })
    Bridge.UI.setRelPos(talentBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, -0.272, 0.015)

    local metaBtn = UiKit.CreateButton({
        name = "spire_lobby_meta", parent = panel.root,
        w = 0.106, h = 0.036, fontSize = UiLayoutCfg.fonts.body, heading = true, text = "局外档案", style = "slate",
        onClick = function() PanelMeta.toggle() end,
    })
    Bridge.UI.setRelPos(metaBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, -0.157, 0.015)

    UiPool.register("spire_lobby", panel.root, { layer = 2, group = "spire_modals", closable = false })
    _frames.lobby = {
        panel = panel,
        heroBtns = heroBtns, aiHead = aiHead, aiInfo = aiInfo,
        aiBtns = aiBtns, roster = roster,
        diffBtns = diffBtns, diffInfo = diffInfo,
        readyBtn = readyBtn, startBtn = startBtn, talentBtn = talentBtn, metaBtn = metaBtn,
        summaryTxt = summaryTxt,
    }
end

---构建高颜值技能渐进升级面板（带真实技能图标 + 等级倍率 + Lv.3/Lv.5 突破说明）
local function buildSkillPanel()
    local panel = UiKit.CreatePanel({
        name = "spire_skills",
        w = 0.58,
        h = 0.37,
        title = "英雄技能  ·  等级突破",
        closable = true,
    })
    panel.onClose(function() UiPool.close("spire_skills") end)

    local rows = {}
    for idx, slot in ipairs({ "q", "w", "e", "r" }) do
        local rowBox = UiKit.CreateBox({
            name = "spire_sk_row_" .. slot, parent = panel.root,
            w = 0.548, h = 0.071,
            borderTex = UiLayoutCfg.tex.borderSlate,
            fillTex = UiLayoutCfg.tex.fillSlate,
        })
        Bridge.UI.setRelPos(rowBox.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.048 - (idx - 1) * 0.078)

        local ico = Bridge.UI.createBackdrop("spire_sk_ico_" .. slot, rowBox.root, [[common\icons\BTNCommonScrollTome.blp]], 0.043, 0.043)
        Bridge.UI.setRelPos(ico, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.008, 0)
        Bridge.UI.setIgnoreTrackEvents(ico, true)

        local titleTxt = Bridge.UI.createText("spire_sk_t_" .. slot, rowBox.root, "", UiLayoutCfg.fonts.body, Bridge.UI.Align.LEFT, 0.395, 0.021)
        Bridge.UI.setRelPos(titleTxt, Bridge.UI.Anchor.TOP_LEFT, rowBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.061, -0.007)
        Bridge.UI.setIgnoreTrackEvents(titleTxt, true)

        local subTxt = Bridge.UI.createText("spire_sk_s_" .. slot, rowBox.root, "", UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, 0.395, 0.036)
        Bridge.UI.setRelPos(subTxt, Bridge.UI.Anchor.BOTTOM_LEFT, rowBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, 0.061, 0.006)
        Bridge.UI.setIgnoreTrackEvents(subTxt, true)

        local btn = UiKit.CreateButton({
            name = "spire_sk_btn_" .. slot, parent = rowBox.root,
            w = 0.078, h = 0.030, text = "升级 +1", style = "gold",
            onClick = function() UiSync.request("spire_upgrade_skill", slot) end,
        })
        Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.RIGHT, rowBox.root, Bridge.UI.Anchor.RIGHT, -0.008, 0)
        rows[slot] = { box = rowBox, ico = ico, titleTxt = titleTxt, subTxt = subTxt, btn = btn }
    end

    UiPool.register("spire_skills", panel.root, { layer = 2, group = "spire_modals" })
    Bridge.UI.setVisible(panel.root, false)
    _frames.skills = { panel = panel, rows = rows }
end

---构建 3×2 极简金币升级装备面板（6 件装备点击即买/花金币升级至 Lv.10 MAX）
local function buildEquipPanel()
    local panel = UiKit.CreatePanel({
        name = "spire_equip",
        w = 0.56,
        h = 0.36,
        title = "神兵装备",
        closable = true,
    })
    panel.onClose(function() UiPool.close("spire_equip") end)

    local sumBar = UiKit.CreateBox({
        name = "spire_eq_sumbox", parent = panel.root,
        w = 0.526, h = 0.042,
        borderTex = UiLayoutCfg.tex.borderDim,
        fillTex = UiLayoutCfg.tex.fillInset,
    })
    Bridge.UI.setRelPos(sumBar.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.042)
    local sumTxt = Bridge.UI.createText("spire_eq_sumtxt", sumBar.root, "装备总加成：暂无", UiLayoutCfg.fonts.badge, Bridge.UI.Align.CENTER, 0.510, 0.036)
    Bridge.UI.setRelPos(sumTxt, Bridge.UI.Anchor.CENTER, sumBar.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(sumTxt, true)

    local slotCards = {}
    local cardW, cardH = 0.168, 0.114
    local gapX, gapY = 0.011, 0.010
    local startX, startY = 0.017, -0.092
    for i = 1, #SpireEquip.SLOTS do
        local sl = SpireEquip.SLOTS[i]
        local def = Balance.simpleEquips[sl]
        local col = (i - 1) % 3
        local row = math.floor((i - 1) / 3)
        local px = startX + col * (cardW + gapX)
        local py = startY - row * (cardH + gapY)

        local box = UiKit.CreateBox({
            name = "spire_eq_card_" .. sl, parent = panel.root,
            w = cardW, h = cardH,
            borderTex = UiLayoutCfg.tex.borderSlate,
            fillTex = UiLayoutCfg.tex.fillSlate,
        })
        Bridge.UI.setRelPos(box.root, Bridge.UI.Anchor.TOP_LEFT, panel.root, Bridge.UI.Anchor.TOP_LEFT, px, py)

        local ico = Bridge.UI.createBackdrop("spire_eq_ico_" .. sl, box.root, (def and def.icon) or [[common\icons\BTNCommonLongsword.blp]], 0.036, 0.036)
        Bridge.UI.setRelPos(ico, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.008, -0.008)
        Bridge.UI.setIgnoreTrackEvents(ico, true)

        local nameTxt = Bridge.UI.createText("spire_eq_name_" .. sl, box.root, def and def.name or sl, UiLayoutCfg.fonts.heading, Bridge.UI.Align.LEFT, 0.112, 0.020)
        Bridge.UI.setRelPos(nameTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.048, -0.008)
        Bridge.UI.setIgnoreTrackEvents(nameTxt, true)

        local tierTxt = Bridge.UI.createText("spire_eq_tier_" .. sl, box.root, "未购买", UiLayoutCfg.fonts.badge, Bridge.UI.Align.LEFT, 0.112, 0.016)
        Bridge.UI.setRelPos(tierTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.048, -0.027)
        Bridge.UI.setIgnoreTrackEvents(tierTxt, true)

        local statTxt = Bridge.UI.createText("spire_eq_stat_" .. sl, box.root, def and def.desc or "", 0.0100, Bridge.UI.Align.LEFT, cardW - 0.016, 0.030)
        Bridge.UI.setRelPos(statTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.008, -0.048)
        Bridge.UI.setIgnoreTrackEvents(statTxt, true)

        local upgBtn = UiKit.CreateButton({
            name = "spire_eq_btn_" .. sl, parent = box.root,
            w = cardW - 0.016, h = 0.024, text = "购买", style = "slate",
            fontSize = UiLayoutCfg.fonts.sub,
            onClick = function()
                local forge = sl == "weapon" and SpireEquip.isComplete(localPid())
                UiSync.request("spire_equip_click", forge and "forge" or sl)
            end,
        })
        Bridge.UI.setRelPos(upgBtn.root, Bridge.UI.Anchor.BOTTOM, box.root, Bridge.UI.Anchor.BOTTOM, 0, 0.006)

        slotCards[sl] = { box = box, ico = ico, writeName = UiKit.bindHeading(nameTxt, UiLayoutCfg.fonts.heading, def and def.name or sl), tierTxt = tierTxt, statTxt = statTxt, upgBtn = upgBtn }
    end

    local footTxt = Bridge.UI.createText(
        "spire_eq_foot", panel.root,
        "|cffb3c2d0六件满级后，点击巨斧下方的星铸按钮消耗金币选取遗物。|r",
        UiLayoutCfg.fonts.badge, Bridge.UI.Align.CENTER, 0.52, 0.018
    )
    Bridge.UI.setRelPos(footTxt, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0, 0.010)
    Bridge.UI.setIgnoreTrackEvents(footTxt, true)

    UiPool.register("spire_equip", panel.root, { layer = 2, group = "spire_modals" })
    Bridge.UI.setVisible(panel.root, false)
    _frames.equip = { panel = panel, sumTxt = sumTxt, footTxt = footTxt, slotCards = slotCards }
end

-- 流派筛选只切换本机展示。属性与当前档位均读取实际结算使用的表。
local function buildBondsPanel()
    local ui, tex = Bridge.UI, UiLayoutCfg.tex
    local panel = UiKit.CreatePanel({name="spire_bonds", w=0.584, h=0.368, title="遗物羁绊"})
    panel.onClose(function() UiPool.close("spire_bonds") end)
    local function place(frame, parent, x, y)
        ui.setRelPos(frame, ui.Anchor.TOP_LEFT, parent, ui.Anchor.TOP_LEFT, x, -y)
    end
    local function label(key, parent, x, y, width, height, size)
        local t = ui.createText("spire_bond_" .. key, parent, "", size, ui.Align.LEFT, width, height)
        place(t, parent, x, y)
        ui.setIgnoreTrackEvents(t, true)
        return t
    end
    local tabs, rows, selected = {}, {}, nil
    local header = label("header", panel.root, 0.164, 0.042, 0.404, 0.022, 0.012)
    local owned = label("owned", panel.root, 0.016, 0.318, 0.550, 0.018, 0.0098)
    local rule = label("rule", panel.root, 0.016, 0.340, 0.550, 0.017, 0.0094)
    ui.setText(rule, "|cff9fb6cb双系遗物同时计入两系。同系只取最高档，施法次数不含 D 技能。|r")
    for i, tag in ipairs(Content.synergyOrder) do
        local btn = UiKit.CreateButton({
            name="spire_bond_tab_" .. tag, parent=panel.root, w=0.138, h=0.048,
            icon=SYNERGY_BTN_ICONS[tag], iconSize=0.030, iconPad=0.008, style="slate",
            fontSize=0.0106, onClick=function() selected = tag; SpireUI.refresh() end,
        })
        place(btn.root, panel.root, 0.014, 0.046 + (i-1)*0.054)
        tabs[tag] = btn
    end
    for i, tier in ipairs({2,4,6}) do
        local key = tostring(tier)
        local box = UiKit.CreateBox({name="spire_bond_tier_" .. key, parent=panel.root,
            w=0.406, h=0.076, borderTex=tex.borderSlate, fillTex=tex.fillInset})
        place(box.root, panel.root, 0.164, 0.069 + (i-1)*0.082)
        rows[tier] = {
            box=box,
            status=label("status_"..key, box.root, 0.010, 0.004, 0.386, 0.016, 0.0104),
            stats=label("stats_"..key, box.root, 0.010, 0.021, 0.386, 0.031, 0.0098),
            desc=label("desc_"..key, box.root, 0.010, 0.053, 0.386, 0.018, 0.0095),
        }
    end
    UiPool.register("spire_bonds", panel.root, {layer=2, group="spire_modals"})
    panel.setVisible(false)
    _frames.refreshBonds = function(pid)
        if not UiPool.isVisible("spire_bonds") then return end
        local counts, tiers = SpireSynergy.getCounts(pid), SpireSynergy.getActiveTiers(pid)
        local best = Content.synergyOrder[1]
        for _, tag in ipairs(Content.synergyOrder) do
            if counts[tag] > counts[best] then best = tag end
        end
        local tag = selected or best
        for _, sid in ipairs(Content.synergyOrder) do
            local group = Content.synergies[sid]
            tabs[sid].setActive(sid == tag)
            tabs[sid].setText(string.format("|cff%s%s|r   %d 件", group.color, group.name, counts[sid]))
        end
        local group, count, active = Content.synergies[tag], counts[tag], tiers[tag]
        local nextText = active == 6 and "已满阶" or string.format("再集齐 %d 件升至 %d 件档", active+2-count, active+2)
        ui.setText(header, string.format("|cff%s%s|r    已有 %d 件    |cfff0d39b%s|r", group.color, group.name, count, nextText))
        for _, tier in ipairs({2,4,6}) do
            local row, cfg = rows[tier], group.tiers[tier]
            local current = active == tier
            local state = current and "当前生效" or (tier < active and "已被高阶替代" or ("还差 " .. (tier-count) .. " 件"))
            row.box.setBorderTex(current and tex.borderGoldBright or tex.borderSlate)
            row.box.setFillTex(current and tex.fillSlate or tex.fillInset)
            ui.setText(row.status, (current and "|cffffd166" or "|cff9fb6cb") .. tier .. " 件    " .. state .. "|r")
            ui.setText(row.stats, "|cffe0eaf2" .. formatStatsLines(cfg.attrs, 4) .. "|r")
            ui.setText(row.desc, (current and "|cff91ebc5" or "|cffbbcada") .. cfg.desc .. "|r")
        end
        local names = {}
        for _, entry in ipairs(Relics.list(pid)) do
            local relic = RELIC_BY_ID[entry.id]
            for _, sid in ipairs(relic and relic.tags or {}) do
                if sid == tag then names[#names+1] = relic.name end
            end
        end
        ui.setText(owned, #names > 0 and ("|cfff0d39b本系遗物  |r" .. table.concat(names, " · "))
            or "|cffc1d2dd尚未获得本系遗物。击杀精英、首领或完成战场事件可获取遗物。|r")
    end
end

local TALENT_ICONS = {
    talentHpLv = [[common\icons\BTNCommonPlateArmor.blp]],
    talentGoldLv = [[common\icons\BTNCommonTreasureChest.blp]],
    talentRerollLv = [[common\icons\BTNCommonScrollTome.blp]],
}

---构建右上角头像表格版可折叠队伍战报卡（玩家头像 / 状态 / 击杀 / 大数总输出）
local function buildBattleCard()
    local bc = UiLayoutCfg.hud.battleCard
    local box = UiKit.CreateBox({
        name = "spire_battle_card",
        parent = Bridge.UI.getGameUI(),
        w = bc.w,
        h = bc.fullH,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidianHud,
        fillAlpha = 232,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(box.root, Bridge.UI.Anchor.TOP_RIGHT, bc.right, bc.top)

    local headBar = Bridge.UI.createBackdrop("spire_bc_headbg", box.root, UiLayoutCfg.tex.fillHeader, bc.w - 0.004, 0.022)
    Bridge.UI.setRelPos(headBar, Bridge.UI.Anchor.TOP, box.root, Bridge.UI.Anchor.TOP, 0, -0.002)
    Bridge.UI.setIgnoreTrackEvents(headBar, true)

    local headTxt = Bridge.UI.createText(
        "spire_bc_head", box.root, "",
        UiLayoutCfg.fonts.body, Bridge.UI.Align.LEFT, 0.088, 0.018
    )
    UiKit.bindHeading(headTxt, UiLayoutCfg.fonts.body, UiKit.Color("gold", "队伍战报"))
    Bridge.UI.setRelPos(headTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.006, -0.004)
    Bridge.UI.setIgnoreTrackEvents(headTxt, true)

    local diffTxt = Bridge.UI.createText(
        "spire_bc_diff", box.root, "|cffc5d0e0N1 常规|r",
        UiLayoutCfg.fonts.badge, Bridge.UI.Align.RIGHT, 0.082, 0.018
    )
    Bridge.UI.setRelPos(diffTxt, Bridge.UI.Anchor.TOP_RIGHT, box.root, Bridge.UI.Anchor.TOP_RIGHT, -0.030, -0.004)
    Bridge.UI.setIgnoreTrackEvents(diffTxt, true)

    -- 4 列精确对齐表头（与下方行内 4 列 X 偏移和对齐方式严格一致）
    local colDefs = {
        { id = "name", txt = "|cffa6b9ca玩家|r",   align = Bridge.UI.Align.LEFT,   x = 0.030, w = 0.052, right = false },
        { id = "stat", txt = "|cffa6b9ca状态|r",   align = Bridge.UI.Align.CENTER, x = 0.083, w = 0.044, right = false },
        { id = "kill", txt = "|cffa6b9ca击杀|r",   align = Bridge.UI.Align.RIGHT,  x = 0.128, w = 0.024, right = false },
        { id = "dmg",  txt = "|cffa6b9ca总输出|r", align = Bridge.UI.Align.RIGHT,  x = -0.008, w = 0.050, right = true },
    }
    local colHeads = {}
    for i = 1, #colDefs do
        local cd = colDefs[i]
        local ch = Bridge.UI.createText("spire_bc_col_" .. cd.id, box.root, cd.txt, 0.0088, cd.align, cd.w, 0.014)
        if cd.right then
            Bridge.UI.setRelPos(ch, Bridge.UI.Anchor.TOP_RIGHT, box.root, Bridge.UI.Anchor.TOP_RIGHT, cd.x, -0.025)
        else
            Bridge.UI.setRelPos(ch, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, cd.x, -0.025)
        end
        Bridge.UI.setIgnoreTrackEvents(ch, true)
        colHeads[#colHeads + 1] = ch
    end

    local state = { collapsed = false, currentFullH = bc.fullH }
    local rows = {}
    for i = 1, 4 do
        local rowBox = UiKit.CreateBox({
            name = "spire_bc_row_" .. i,
            parent = box.root,
            w = bc.w - 0.008,
            h = 0.025,
            borderTex = UiLayoutCfg.tex.borderDim,
            fillTex = (i % 2 == 1) and UiLayoutCfg.tex.fillSlate or UiLayoutCfg.tex.fillInset,
            inset = 0.0008,
            ignoreTrack = true,
        })
        Bridge.UI.setRelPos(rowBox.root, Bridge.UI.Anchor.TOP, box.root, Bridge.UI.Anchor.TOP, 0, -0.041 - (i - 1) * 0.027)

        local ico = Bridge.UI.createBackdrop("spire_bc_ico_" .. i, rowBox.root, [[warlord\icons\BTNWarlordBloodStance.blp]], 0.020, 0.020)
        Bridge.UI.setRelPos(ico, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.003, 0)
        Bridge.UI.setIgnoreTrackEvents(ico, true)

        local nameTxt = Bridge.UI.createText("spire_bc_name_" .. i, rowBox.root, "", UiLayoutCfg.fonts.badge, Bridge.UI.Align.LEFT, 0.052, 0.018)
        Bridge.UI.setRelPos(nameTxt, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.026, 0)
        Bridge.UI.setIgnoreTrackEvents(nameTxt, true)

        local statTxt = Bridge.UI.createText("spire_bc_stat_" .. i, rowBox.root, "", UiLayoutCfg.fonts.badge, Bridge.UI.Align.CENTER, 0.044, 0.018)
        Bridge.UI.setRelPos(statTxt, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.079, 0)
        Bridge.UI.setIgnoreTrackEvents(statTxt, true)

        local killTxt = Bridge.UI.createText("spire_bc_kill_" .. i, rowBox.root, "", UiLayoutCfg.fonts.badge, Bridge.UI.Align.RIGHT, 0.024, 0.018)
        Bridge.UI.setRelPos(killTxt, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.124, 0)
        Bridge.UI.setIgnoreTrackEvents(killTxt, true)

        local dmgTxt = Bridge.UI.createText("spire_bc_dmg_" .. i, rowBox.root, "", UiLayoutCfg.fonts.badge, Bridge.UI.Align.RIGHT, 0.050, 0.018)
        Bridge.UI.setRelPos(dmgTxt, Bridge.UI.Anchor.RIGHT, rowBox.root, Bridge.UI.Anchor.RIGHT, -0.004, 0)
        Bridge.UI.setIgnoreTrackEvents(dmgTxt, true)

        rowBox.setVisible(false)
        rows[i] = { box = rowBox, ico = ico, nameTxt = nameTxt, statTxt = statTxt, killTxt = killTxt, dmgTxt = dmgTxt, active = false }
    end

    local footTxt = Bridge.UI.createText(
        "spire_bc_foot", box.root, "",
        UiLayoutCfg.fonts.badge, Bridge.UI.Align.LEFT, bc.w - 0.012, 0.018
    )
    Bridge.UI.setRelPos(footTxt, Bridge.UI.Anchor.BOTTOM_LEFT, box.root, Bridge.UI.Anchor.BOTTOM_LEFT, 0.006, 0.004)
    Bridge.UI.setIgnoreTrackEvents(footTxt, true)

    local btnToggle = UiKit.CreateButton({
        name = "spire_bc_toggle", parent = box.root, w = 0.022, h = 0.017,
        text = "收", style = "slate", fontSize = 0.0088,
        onClick = toggleBattleCardCollapse,
    })
    Bridge.UI.setRelPos(btnToggle.root, Bridge.UI.Anchor.TOP_RIGHT, box.root, Bridge.UI.Anchor.TOP_RIGHT, -0.004, -0.004)

    Bridge.UI.setVisible(box.root, false)
    _frames.battleCard = {
        box = box, headTxt = headTxt, diffTxt = diffTxt, colHeads = colHeads,
        rows = rows, footTxt = footTxt, btnToggle = btnToggle, state = state, cfg = bc,
    }
end

---构建右中可折叠「当前目标 / 悬赏任务卡」（房型品质 + 进度条 + 奖励预览 + AI/选门快捷钮）
local function buildQuestCard()
    local qc = UiLayoutCfg.hud.questCard
    local box = UiKit.CreateBox({
        name = "spire_quest_card",
        parent = Bridge.UI.getGameUI(),
        w = qc.w,
        h = qc.fullH,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidianHud,
        fillAlpha = 232,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(box.root, Bridge.UI.Anchor.TOP_RIGHT, qc.right, qc.top)

    local headBar = Bridge.UI.createBackdrop("spire_qc_headbg", box.root, UiLayoutCfg.tex.fillHeader, qc.w - 0.004, 0.022)
    Bridge.UI.setRelPos(headBar, Bridge.UI.Anchor.TOP, box.root, Bridge.UI.Anchor.TOP, 0, -0.002)
    Bridge.UI.setIgnoreTrackEvents(headBar, true)

    local headTxt = Bridge.UI.createText("spire_qc_head", box.root, "", UiLayoutCfg.fonts.body, Bridge.UI.Align.LEFT, 0.078, 0.018)
    UiKit.bindHeading(headTxt, UiLayoutCfg.fonts.body, UiKit.Color("gold", "当前目标"))
    Bridge.UI.setRelPos(headTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.006, -0.004)
    Bridge.UI.setIgnoreTrackEvents(headTxt, true)

    local badgeTxt = Bridge.UI.createText("spire_qc_badge", box.root, "", UiLayoutCfg.fonts.badge, Bridge.UI.Align.RIGHT, 0.092, 0.018)
    Bridge.UI.setRelPos(badgeTxt, Bridge.UI.Anchor.TOP_RIGHT, box.root, Bridge.UI.Anchor.TOP_RIGHT, -0.030, -0.004)
    Bridge.UI.setIgnoreTrackEvents(badgeTxt, true)

    local objTxt = Bridge.UI.createText("spire_qc_obj", box.root, "清剿全部敌人", UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, 0.132, 0.016)
    Bridge.UI.setRelPos(objTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.006, -0.026)
    Bridge.UI.setIgnoreTrackEvents(objTxt, true)

    local progTxt = Bridge.UI.createText("spire_qc_prog", box.root, "", UiLayoutCfg.fonts.sub, Bridge.UI.Align.RIGHT, 0.068, 0.016)
    Bridge.UI.setRelPos(progTxt, Bridge.UI.Anchor.TOP_RIGHT, box.root, Bridge.UI.Anchor.TOP_RIGHT, -0.006, -0.026)
    Bridge.UI.setIgnoreTrackEvents(progTxt, true)

    local bar = UiKit.CreateProgressBar({
        animate = true,
        name = "spire_qc_bar", sweep = UiLayoutCfg.tex.sunSweep, period = 1.95,
        parent = box.root,
        w = qc.w - 0.012,
        h = 0.008,
        fillTex = UiLayoutCfg.tex.barGold,
    })
    Bridge.UI.setRelPos(bar.root, Bridge.UI.Anchor.TOP, box.root, Bridge.UI.Anchor.TOP, 0, -0.045)

    local rewardBox = UiKit.CreateBox({
        name = "spire_qc_reward",
        parent = box.root,
        w = qc.w - 0.010,
        h = 0.038,
        borderTex = UiLayoutCfg.tex.borderDim,
        fillTex = UiLayoutCfg.tex.fillInset,
        inset = 0.0010,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(rewardBox.root, Bridge.UI.Anchor.BOTTOM, box.root, Bridge.UI.Anchor.BOTTOM, 0, 0.005)

    local rewIcoBox = UiKit.CreateBox({
        name = "spire_qc_rew_ico_box",
        parent = rewardBox.root,
        w = 0.028,
        h = 0.028,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        inset = 0.0014,
        ignoreTrack = true,
    })
    Bridge.UI.setRelPos(rewIcoBox.root, Bridge.UI.Anchor.LEFT, rewardBox.root, Bridge.UI.Anchor.LEFT, 0.005, 0)

    local rewIco = Bridge.UI.createBackdrop("spire_qc_rew_ico", rewIcoBox.root, [[common\icons\BTNCommonTreasureChest.blp]], 0.024, 0.024)
    Bridge.UI.setRelPos(rewIco, Bridge.UI.Anchor.CENTER, rewIcoBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(rewIco, true)

    local rewTitle = Bridge.UI.createText("spire_qc_rew_t", rewardBox.root, "|cffa6b9ca战场动态|r", 0.0086, Bridge.UI.Align.LEFT, 0.102, 0.013)
    Bridge.UI.setRelPos(rewTitle, Bridge.UI.Anchor.TOP_LEFT, rewardBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.038, -0.004)
    Bridge.UI.setIgnoreTrackEvents(rewTitle, true)

    local rewDesc = Bridge.UI.createText("spire_qc_rew_d", rewardBox.root, "三选一遗物 + 星尘", UiLayoutCfg.fonts.badge, Bridge.UI.Align.LEFT, 0.102, 0.016)
    Bridge.UI.setRelPos(rewDesc, Bridge.UI.Anchor.BOTTOM_LEFT, rewardBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, 0.038, 0.004)
    Bridge.UI.setIgnoreTrackEvents(rewDesc, true)

    local state = { collapsed = false, actionMode = "ai" }
    local actionBtn = UiKit.CreateButton({
        name = "spire_qc_action",
        parent = rewardBox.root,
        w = 0.056,
        h = 0.024,
        text = "AI  随行",
        style = "slate",
        fontSize = UiLayoutCfg.fonts.badge,
        onClick = function()
            if state.actionMode == "portals" then
                openContextualModal()
            elseif state.actionMode == "ai" then
                local snap = SpireUI.getSnapshot(localPid())
                local cur = snap and snap.aiTactic or "follow"
                local nextIdx = 1
                for i = 1, #_tacticOrder do
                    if _tacticOrder[i] == cur then
                        nextIdx = (i % #_tacticOrder) + 1
                        break
                    end
                end
                UiSync.request("spire_ai_tactic", _tacticOrder[nextIdx])
            else
                SpireUI.toggleModal("spire_equip")
            end
        end,
    })
    Bridge.UI.setRelPos(actionBtn.root, Bridge.UI.Anchor.RIGHT, rewardBox.root, Bridge.UI.Anchor.RIGHT, -0.004, 0)

    local btnToggle = nil
    btnToggle = UiKit.CreateButton({
        name = "spire_qc_toggle", parent = box.root, w = 0.022, h = 0.017,
        text = "收", style = "slate", fontSize = 0.0088,
        onClick = function()
            state.collapsed = not state.collapsed
            box.setSize(qc.w, state.collapsed and qc.miniH or qc.fullH)
            btnToggle.setText(state.collapsed and "展" or "收")
            Bridge.UI.setVisible(objTxt, not state.collapsed)
            Bridge.UI.setVisible(progTxt, not state.collapsed)
            bar.setVisible(not state.collapsed)
            rewardBox.setVisible(not state.collapsed)
        end,
    })
    Bridge.UI.setRelPos(btnToggle.root, Bridge.UI.Anchor.TOP_RIGHT, box.root, Bridge.UI.Anchor.TOP_RIGHT, -0.004, -0.004)

    box.setVisible(false)
    _frames.questCard = {
        box = box, headTxt = headTxt, badgeTxt = badgeTxt,
        objTxt = objTxt, progTxt = progTxt, bar = bar,
        rewardBox = rewardBox, rewIco = rewIco, rewTitle = rewTitle, rewDesc = rewDesc,
        actionBtn = actionBtn, btnToggle = btnToggle, state = state, cfg = qc,
    }
end

---构建塔魂永久天赋弹窗（局外 soulShards 升级 生命 / 星尘 / 重随次数）
local function buildTalentsModal()
    local panel = UiKit.CreatePanel({
        name = "spire_talents",
        w = 0.44,
        h = 0.30,
        title = "星穹祭坛  ·  塔魂天赋",
        closable = true,
    })
    panel.onClose(function() UiPool.close("spire_talents") end)

    local shardsTxt = Bridge.UI.createText(
        "spire_tal_shards", panel.root, "当前可用塔魂：0",
        UiLayoutCfg.fonts.heading, Bridge.UI.Align.CENTER, 0.40, 0.022
    )
    Bridge.UI.setRelPos(shardsTxt, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.044)
    Bridge.UI.setIgnoreTrackEvents(shardsTxt, true)

    local rows = {}
    local list = MetaCfg.talents or {}
    for i = 1, #list do
        local t = list[i]
        local rowBox = UiKit.CreateBox({
            name = "spire_tal_r_" .. t.key, parent = panel.root,
            w = 0.41, h = 0.060,
            borderTex = UiLayoutCfg.tex.borderSlate,
            fillTex = UiLayoutCfg.tex.fillSlate,
            fillAlpha = 215,
        })
        Bridge.UI.setRelPos(rowBox.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP,
            0, -0.072 - (i - 1) * 0.068)

        local ico = Bridge.UI.createBackdrop("spire_tal_ico_" .. t.key, rowBox.root,
            TALENT_ICONS[t.key] or [[common\icons\BTNCommonScrollTome.blp]], 0.038, 0.038)
        Bridge.UI.setRelPos(ico, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.010, 0)

        local titleTxt = Bridge.UI.createText("spire_tal_t_" .. t.key, rowBox.root, t.name,
            UiLayoutCfg.fonts.body, Bridge.UI.Align.LEFT, 0.25, 0.020)
        Bridge.UI.setRelPos(titleTxt, Bridge.UI.Anchor.TOP_LEFT, rowBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.056, -0.010)
        Bridge.UI.setIgnoreTrackEvents(titleTxt, true)

        local subTxt = Bridge.UI.createText("spire_tal_s_" .. t.key, rowBox.root, t.desc,
            UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, 0.25, 0.020)
        Bridge.UI.setRelPos(subTxt, Bridge.UI.Anchor.BOTTOM_LEFT, rowBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, 0.056, 0.010)
        Bridge.UI.setIgnoreTrackEvents(subTxt, true)

        local btn = UiKit.CreateButton({
            name = "spire_tal_btn_" .. t.key, parent = rowBox.root,
            w = 0.092, h = 0.028, text = "升级", style = "gold",
            onClick = function() UiSync.request("spire_meta_upgrade", t.key) end,
        })
        Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.RIGHT, rowBox.root, Bridge.UI.Anchor.RIGHT, -0.010, 0)

        rows[t.key] = { titleTxt = titleTxt, subTxt = subTxt, btn = btn, def = t }
    end

    UiPool.register("spire_talents", panel.root, { layer = 2, group = "spire_modals" })
    Bridge.UI.setVisible(panel.root, false)
    _frames.talents = { panel = panel, shardsTxt = shardsTxt, rows = rows }
end

---构建 3 卡片通用面板（用于：下层路线抉择、虚空奇遇、黑市货架）
local function buildCardModal(name, title, cardCount, extraBottomBtns, onPick)
    local btnCount = extraBottomBtns and #extraBottomBtns or 0
    local panelW = btnCount > 3 and 0.54 or 0.50
    local panelH = extraBottomBtns and 0.345 or 0.295
    local panel = UiKit.CreatePanel({
        name = name,
        w = panelW,
        h = panelH,
        title = title,
        closable = true,
    })
    panel.onClose(function() UiPool.close(name) end)

    local cards = {}
    local cardW, cardH, gap = 0.148, 0.205, 0.014
    for i = 1, cardCount do
        local idx = i
        local card = UiKit.CreateCard({
            name = name .. "_c" .. idx, parent = panel.root,
            w = cardW, h = cardH,
            onClick = function() onPick(idx) end,
        })
        card.setVisible(false)
        cards[idx] = card
    end

    local bottomBtns = {}
    if extraBottomBtns then
        local bw = btnCount > 3 and 0.096 or 0.146
        local step = btnCount > 3 and 0.104 or 0.160
        local ox0 = btnCount > 3 and 0.014 or 0.016
        for i = 1, btnCount do
            local def = extraBottomBtns[i]
            local btn = UiKit.CreateButton({
                name = name .. "_bb" .. i, parent = panel.root,
                w = bw, h = 0.032, text = def.text, style = def.style or "gold",
                fontSize = btnCount > 3 and UiLayoutCfg.fonts.badge or nil,
                onClick = def.onClick,
            })
            Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.BOTTOM_LEFT, panel.root, Bridge.UI.Anchor.BOTTOM_LEFT,
                ox0 + (i - 1) * step, 0.014)
            bottomBtns[i] = btn
        end
    end

    UiPool.register(name, panel.root, { layer = 2, group = "spire_modals" })
    Bridge.UI.setVisible(panel.root, false)
    return { panel = panel, cards = cards, bottomBtns = bottomBtns, cardW = cardW, gap = gap }
end

local function layoutCards(modal, count)
    local totalW = count * modal.cardW + math.max(0, count - 1) * modal.gap
    local startX = -totalW * 0.5 + modal.cardW * 0.5
    for i = 1, #modal.cards do
        local c = modal.cards[i]
        if i <= count then
            Bridge.UI.setRelPos(c.root, Bridge.UI.Anchor.TOP, modal.panel.root, Bridge.UI.Anchor.TOP,
                startX + (i - 1) * (modal.cardW + modal.gap), -0.048)
            c.setVisible(true)
        else
            c.setVisible(false)
        end
    end
end

local function buildVictoryModal()
    local panel = UiKit.CreatePanel({
        name = "spire_victory",
        w = 0.42,
        h = 0.21,
        title = "15F 深渊魔王已击败 · 选择你的命运",
        closable = false,
    })
    local b1 = UiKit.CreateButton({
        name = "spire_vic_finish", parent = panel.root, w = 0.36, h = 0.042,
        text = "凯旋归巢（结算胜利并写入通关存档 +2 全属性）", style = "gold",
        onClick = function() UiSync.request("spire_post_victory", "finish") end,
    })
    Bridge.UI.setRelPos(b1.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.056)

    local b2 = UiKit.CreateButton({
        name = "spire_vic_endless", parent = panel.root, w = 0.36, h = 0.042,
        text = "踏入无尽深渊（挑战 16F+ 冲刺历史最高层）", style = "red",
        onClick = function() UiSync.request("spire_post_victory", "endless") end,
    })
    Bridge.UI.setRelPos(b2.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.112)

    UiPool.register("spire_victory", panel.root, { layer = 3, group = "spire_modals", closable = false })
    Bridge.UI.setVisible(panel.root, false)
    _frames.victory = { panel = panel, b1 = b1, b2 = b2 }
end

local function buildResultModal()
    local panel = UiKit.CreatePanel({
        name = "spire_result",
        w = 0.50,
        h = 0.31,
        title = "生存试炼  ·  战绩结算",
        closable = false,
    })
    local titleTxt = Bridge.UI.createText("spire_res_t", panel.root, "", UiLayoutCfg.fonts.title, Bridge.UI.Align.CENTER, 0.45, 0.026)
    Bridge.UI.setRelPos(titleTxt, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.042)

    local statBoxes = {}
    local statDefs = {
        { key = "time",  label = "存活时长", val = "00:00" },
        { key = "boss",  label = "斩杀首领", val = "0/4" },
        { key = "shard", label = "结算塔魂", val = "+0" },
    }
    local bw, bh, bgap = 0.144, 0.044, 0.012
    local startX = -((3 * bw + 2 * bgap) * 0.5) + bw * 0.5
    for i = 1, 3 do
        local sd = statDefs[i]
        local bx = UiKit.CreateBox({
            name = "spire_res_stat_" .. sd.key, parent = panel.root,
            w = bw, h = bh,
            borderTex = UiLayoutCfg.tex.borderSlate,
            fillTex = UiLayoutCfg.tex.fillSlate,
        })
        Bridge.UI.setRelPos(bx.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP,
            startX + (i - 1) * (bw + bgap), -0.074)
        local lblT = Bridge.UI.createText("spire_res_lbl_" .. sd.key, bx.root, "|cffa6b9ca" .. sd.label .. "|r",
            UiLayoutCfg.fonts.badge, Bridge.UI.Align.CENTER, bw - 0.010, 0.015)
        Bridge.UI.setRelPos(lblT, Bridge.UI.Anchor.TOP, bx.root, Bridge.UI.Anchor.TOP, 0, -0.005)
        Bridge.UI.setIgnoreTrackEvents(lblT, true)
        local valT = Bridge.UI.createText("spire_res_val_" .. sd.key, bx.root, sd.val,
            UiLayoutCfg.fonts.heading, Bridge.UI.Align.CENTER, bw - 0.010, 0.018)
        Bridge.UI.setRelPos(valT, Bridge.UI.Anchor.BOTTOM, bx.root, Bridge.UI.Anchor.BOTTOM, 0, 0.005)
        Bridge.UI.setIgnoreTrackEvents(valT, true)
        statBoxes[sd.key] = { box = bx, valTxt = valT }
    end

    local bodyTxt = Bridge.UI.createText("spire_res_b", panel.root, "", UiLayoutCfg.fonts.body, Bridge.UI.Align.CENTER, 0.45, 0.105)
    Bridge.UI.setRelPos(bodyTxt, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.126)

    local btnEnd = UiKit.CreateButton({
        name = "spire_res_end", parent = panel.root, w = 0.34, h = 0.040,
        text = "立即结束对局（返回战绩结算）", style = "gold",
        onClick = function() UiSync.request("spire_end_game", "1") end,
    })
    Bridge.UI.setRelPos(btnEnd.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0, 0.016)

    UiPool.register("spire_result", panel.root, { layer = 3, group = "spire_modals", closable = false })
    Bridge.UI.setVisible(panel.root, false)
    _frames.result = { panel = panel, titleTxt = titleTxt, statBoxes = statBoxes, bodyTxt = bodyTxt, btnEnd = btnEnd }
end

function SpireUI.toggleModal(name)
    if not uiReady() then
        return
    end
    UiPool.toggle(name)
    SpireUI.refresh()
end

local function hideAllAmbientHud()
    if _frames.topHud then
        _frames.topHud.banner.setVisible(false)
        _frames.topHud.showHealth(nil)
        if _frames.topHud.bossBar then _frames.topHud.bossBar.setVisible(false) end
        _frames.topHud.toggleBtn.setVisible(false)
        _frames.topHud.bossBtn.setVisible(false)
        _frames.topHud.nextBossIndex = nil
        _frames.topHud.resStrip.setVisible(false)
    end
    if _frames.battleCard then
        Bridge.UI.setVisible(_frames.battleCard.box.root, false)
    end
    if _frames.questCard then
        _frames.questCard.bar.setMotion(false)
        _frames.questCard.box.setVisible(false)
    end
    if _frames.synergyDock then
        _frames.synergyDock.box.setVisible(false)
    end
    if _frames.relicBar then
        _frames.relicBar.box.setVisible(false)
    end
    if _frames.actionDock then
        _frames.actionDock.btns.skills.setShine(false)
        _frames.actionDock.box.setVisible(false)
    end
    if _frames.topLeftBar then
        _frames.topLeftBar.box.setVisible(false)
    end
    if _frames.customConsole then
        local cc = _frames.customConsole
        cc.minimapBox.setVisible(false)
        cc.leftToolsBox.setVisible(false)
        cc.invBox.setVisible(false)
        cc.cmdBox.setVisible(false)
    end
    if PanelOverheadBars and type(PanelOverheadBars.refreshNow) == "function" then
        pcall(PanelOverheadBars.refreshNow)
    end
    UiKit.HideTooltip()
end

---刷新所有可见面板与常驻 HUD
function SpireUI.refresh()
    local snap = SpireUI.getSnapshot(localPid())
    if not snap or not uiReady() then
        return snap
    end

    local inRun = (snap.floor or 0) > 0 and snap.phase ~= "hub"
    local modalOpen = UiPool.topModal() ~= nil
    local showAmbient = inRun and (not modalOpen) and (not Match.isOver())
    local needsContextBtn = snap.hasLocalPendingDraft

    if _frames.topHud then
        local th = _frames.topHud
        th.banner.setVisible(showAmbient)
        local arrival
        if showAmbient and not snap.activeBossName and snap.nextBossSec then
            local schedule = Balance.survival.bossSchedule
            local prev = schedule[snap.bossesSpawned]
            local interval = schedule[snap.bossesSpawned+1].time - (prev and prev.time or 0)
            arrival = math.max(0,1-snap.nextBossSec/math.max(1,interval))
        end
        th.showHealth(showAmbient and snap.activeBossName and snap.bossHpPct or nil,arrival)
        th.resStrip.setVisible(showAmbient)
        local showBossBar = showAmbient and snap.activeBossName ~= nil
        th.bossBar.setVisible(showBossBar)
        if showBossBar then
            local pct = math.max(0, math.min(100, snap.bossHpPct or 0))
            local nameColor = snap.bossOptional and "ff8fb0" or "f18c7b"
            Bridge.UI.setText(th.bossBarName, string.format("|cff%s%s%s|r",
                nameColor, snap.bossOptional and "可选首领  " or "首领  ", tostring(snap.activeBossName)))
            Bridge.UI.setText(th.bossBarPct, UiKit.Color(pct <= 25 and "danger" or "gold", string.format("%d%%", pct)))
            local ratio = math.max(0.001, pct / 100)
            Bridge.UI.setSize(th.bossBarFill, math.max(0.001, th.bossTrackW * ratio), th.bossTrackH)
            local cur = snap.bossHpCur or 0
            local max = snap.bossHpMax or 1
            Bridge.UI.setText(th.bossBarHp, UiKit.Color("textMain",
                string.format("%s / %s", UiKit.FormatNumber(cur), UiKit.FormatNumber(max))))
        end
        th.toggleBtn.setVisible(showAmbient and not showBossBar)
        local canChallenge = showAmbient and snap.pid == snap.leaderPid and not snap.activeBossName
            and snap.nextBossSec ~= nil
        th.nextBossIndex = canChallenge and (snap.bossesSpawned + 1) or nil
        th.bossBtn.setVisible(canChallenge)
        if canChallenge then
            th.bossBtn.setText("提前挑战  " .. th.nextBossIndex .. "/" .. #Balance.survival.bossSchedule)
        end

        if showAmbient then
            local timeStr = formatTimeMMSS(snap.elapsedSec or 0) .. "   讨伐 " .. snap.bossesKilled .. "/" .. #Balance.survival.bossSchedule
            local bossPart = ""
            if snap.activeBossName then
                bossPart = string.format("|cfff18c7b激战 %s %d%%|r", snap.activeBossName, snap.bossHpPct or 0)
            elseif snap.nextBossSec ~= nil then
                bossPart = string.format("|cfff2b58d首领降临 %s|r", formatTimeMMSS(snap.nextBossSec))
            else
                bossPart = "|cfff0d39b最终决战中|r"
            end
            Bridge.UI.setText(th.infoTxt, string.format("|cfff0d39b生存  %s|r     /     %s", timeStr, bossPart))

            local tok = snap.reviveTokens or 0
            local tokCol = tok > 0 and "8cd5bc" or "f18c7b"
            Bridge.UI.setText(th.resTxt, string.format(
                "|cfff0d39b金币 %s|r  |  |cff94cbe4进化 %d/%d|r  |  |cff%s命 %d|r  |  Lv.%d",
                UiKit.FormatNumber(snap.stardust or 0), snap.evoKills or 0, snap.nextEvoKills or 30, tokCol, tok, snap.heroLevel or 1
            ))

            th.portalMode = needsContextBtn == true
            if snap.hasLocalPendingDraft then
                th.toggleBtn.setActive(true)
                th.toggleBtn.setText("|cfff0d39b选择进化|r")
            else
                th.toggleBtn.setActive(false)
                local bcCollapsed = _frames.battleCard and _frames.battleCard.state.collapsed == true
                th.toggleBtn.setText(bcCollapsed and "展开战报" or "收起战报")
            end
        end
    end

    if _frames.actionDock then
        local ad = _frames.actionDock
        ad.box.setVisible(showAmbient)
        ad.btns.skills.setShine(showAmbient and (snap.skillPoints or 0)>0)
        if showAmbient then
            local onCd = (snap.dashCd or 0) > 0.05
            ad.btns.dash.setText(onCd and string.format("%.1fs", snap.dashCd) or "闪步")
            ad.btns.dash.setActive(not onCd)
            local sp = snap.skillPoints or 0
            ad.btns.skills.setText(sp > 0 and ("技+" .. tostring(sp)) or "技能")
            ad.btns.skills.setActive(sp > 0)
        end
    end

    if _frames.topLeftBar then
        local tl = _frames.topLeftBar
        tl.box.setVisible(showAmbient)
        if showAmbient then
            local hcfg = Balance.heroes[snap.heroId]
            if hcfg and hcfg.icon then
                tl.heroBtn.setIcon(hcfg.icon)
            end
            local sp = snap.skillPoints or 0
            tl.btns.skills.setText(sp > 0 and ("技+" .. tostring(sp)) or "技能")
            tl.btns.skills.setActive(sp > 0)
        end
    end

    if _frames.customConsole then
        local cc = _frames.customConsole
        cc.minimapBox.setVisible(showAmbient)
        cc.leftToolsBox.setVisible(showAmbient)
        cc.invBox.setVisible(showAmbient)
        cc.cmdBox.setVisible(showAmbient)
        if showAmbient then
            if not cc.nativeSyncedInRun and type(cc.syncNativePositions) == "function" then
                cc.nativeSyncedInRun = true
                cc.syncNativePositions()
            end
            local hpOn = PanelOverheadBars.isEnabled()
            cc.btnHpBar.setActive(hpOn)
            cc.btnHpBar.setText(hpOn and "|cff8cd5bc血条  开|r" or "|cffa6b9ca血条  关|r")
            if snap.hasActiveAI then
                cc.btnTactic.setText("AI  " .. (_tacticNames[snap.aiTactic] or "随行"))
            else
                cc.btnTactic.setText("装备面板")
            end
            if cc.armorySlots then
                local views = snap.armoryViews or {}
                for i, slot in ipairs(cc.armorySlots) do
                    refreshArmorySlot(slot, views[i], snap.stardust or 0)
                end
            end
        else
            for _, slot in ipairs(cc.armorySlots or {}) do slot.hover = false end
        end
    end

    if _frames.relicBar then
        local rb = _frames.relicBar
        rb.box.setVisible(showAmbient)
        if showAmbient then
            for i, slot in ipairs(rb.slots) do
                refreshGear(slot, snap.equipViews[i], snap.stardust or 0, snap.forgeReady and slot.slotKey == "weapon")
            end
        else
            for _, slot in ipairs(rb.slots) do slot.hover = false end
        end
    end

    if _frames.synergyDock then
        local sd = _frames.synergyDock
        sd.box.setVisible(showAmbient)
        if showAmbient and not sd.state.collapsed then
            local passives = snap.inheritedPassives or {}
            sd.state.pageCount = math.max(1, math.ceil(#passives / #sd.rows))
            sd.state.page = (sd.state.page or 0) % sd.state.pageCount
            local offset = sd.state.page * #sd.rows
            for i = 1, 5 do
                local row = sd.rows[i]
                local p = passives[i + offset]
                if row then
                    row.passive = p
                    if p then
                        row.box.setBorderTex(UiLayoutCfg.tex.borderGold)
                        Bridge.UI.setTexture(row.ico, p.icon)
                        Bridge.UI.setAlpha(row.ico, 255)
                        Bridge.UI.setText(row.nameTxt, "|cfff0d39b" .. (p.shortName or p.name) .. "|r")
                        Bridge.UI.setText(row.cntTxt, sd.state.pageCount > 1 and "|cff94cbe4>>|r" or "|cff8cd5bc+|r")
                    else
                        row.box.setBorderTex(UiLayoutCfg.tex.borderDim)
                        Bridge.UI.setTexture(row.ico, [[common\icons\BTNCommonScrollTome.blp]])
                        Bridge.UI.setAlpha(row.ico, 110)
                        Bridge.UI.setText(row.nameTxt, "|cff64748b待继承|r")
                        Bridge.UI.setText(row.cntTxt, "")
                    end
                    row.box.setVisible(true)
                end
            end
        end
    end

    if _frames.lobby and snap.phase ~= "hub" then _frames.lobby.startBtn.setShine(false) end
    if _frames.lobby and snap.phase == "hub" then
        local lb = _frames.lobby
        local isMulti = (snap.humanCount or 1) > 1
        local isLeader = (snap.pid == snap.leaderPid)
        local clears = tonumber((snap.metaRecord or {}).clears) or 0
        for id, btn in pairs(lb.heroBtns) do
            btn.setActive(snap.heroId == id)
            if Balance.heroes[id].requiresClears then
                local open = clears >= Balance.heroes[id].requiresClears
                btn.setEnabledStyle(open)
                btn.setIcon(open and Balance.heroes[id].icon or [[ReplaceableTextures\CommandButtonsDisabled\DISBTNH018Hero.blp]])
            end
        end
        local activeAiKey = snap.aiEnabled and Balance.getPartnerHeroId(snap.aiHeroId, snap.heroId) or "SOLO"
        for id, btn in pairs(lb.aiBtns) do
            btn.setVisible(not isMulti)
            btn.setActive(id == activeAiKey)
            local hero = Balance.heroes[id]
            if hero and hero.requiresClears then btn.setEnabledStyle(clears >= hero.requiresClears) end
        end
        for d = 1, 4 do lb.diffBtns[d].setActive(snap.difficulty == d) end
        lb.readyBtn.setVisible(isMulti)
        lb.readyBtn.setText(snap.isReady and "|cff8cd5bc已准备|r" or "准备就绪")
        local waiting = isMulti and not isLeader
        lb.startBtn.setText(waiting and ("等待房主 P" .. tostring((snap.leaderPid or 0) + 1)) or "开 启 试 炼")
        lb.startBtn.setEnabledStyle(not waiting)
        lb.startBtn.setShine(not waiting and UiPool.isVisible("spire_lobby"))
        local hcfg = Balance.heroes[snap.heroId]
        Bridge.UI.setText(lb.summaryTxt, string.format("|cfff9f1dd%s|r    |cffb6cfde%s   /   %s|r",
            snap.heroName, snap.heroStyleLabel, hcfg and hcfg.tag or ""))
        Bridge.UI.setText(lb.aiHead, UiKit.Color("gold", isMulti and "队伍成员" or "同行伙伴"))
        Bridge.UI.setVisible(lb.roster, isMulti)
        if isMulti then
            local members = {}
            for _, row in ipairs(snap.leaderboard) do
                local hero = Balance.heroes[snap.heroChoices[row.pid]]
                members[#members + 1] = string.format("P%d  %s  %s", row.pid + 1,
                    hero and hero.name:match("·(.+)$") or "待选",
                    Coop.isReady(row.pid) and "|cff8cd5bc已准备|r" or "|cffa5b7c5整备中|r")
            end
            Bridge.UI.setText(lb.roster, table.concat(members, "       "))
            Bridge.UI.setText(lb.aiInfo, string.format("|cffb6cfde房主 P%d    /    已准备 %d / %d|r",
                snap.leaderPid + 1, snap.readyCount, snap.readyTotal))
        else
            local ai = Balance.heroes[activeAiKey]
            Bridge.UI.setText(lb.aiInfo, UiKit.Color("textSub", ai and ("AI   /   " .. ai.name .. "    " .. ai.tag) or "独行   /   无 AI 伙伴"))
        end
        local dc = Balance.difficulties[snap.difficulty]
        Bridge.UI.setText(lb.diffInfo, string.format("|cffb6cfde敌方生命 %.0f%%    攻击 %.0f%%    /    塔魂收益 %.0f%%    持有 %d|r",
            dc.hpMult * 100, dc.atkMult * 100, dc.shardMult * 100, (snap.metaRecord and snap.metaRecord.soulShards) or 0))
    end

    if _frames.skills then
        local marks = {}
        for _, card in ipairs(Content.blessings) do
            if card.pool == "tactical" and SpireSkills.hasFlag(Entity.getHero(snap.pid), card.flag) then
                marks[#marks+1] = card.title:gsub("^【.-】", "")
            end
        end
        _frames.skills.panel.setTitle(#marks > 0 and ("技能  /  " .. table.concat(marks, " · "))
            or "英雄技能  ·  等级突破")
        for i = 1, #snap.skillRows do
            local r = snap.skillRows[i]
            local rowUi = _frames.skills.rows[r.slot]
            if rowUi then
                Bridge.UI.setTexture(rowUi.ico, r.icon)
                local tip = r.tip or ""
                if not tip:match("^Lv%.") then
                    tip = tip:gsub(" · Lv%.", "\nLv.", 1)
                end
                if r.pending then
                    Bridge.UI.setText(rowUi.titleTxt, "|cffa6b9ca[" .. r.slot:upper() .. "] 技能位待改造|r")
                    Bridge.UI.setText(rowUi.subTxt, "|cff95a7b8暂未开放，不消耗技能点。|r")
                elseif r.unlocked then
                    tip = tip:gsub("(Lv%.%d+)", "|cffe4c58b%1|r|cffc3d1dc")
                    Bridge.UI.setText(rowUi.titleTxt,
                        string.format("|cfff0d39b%s   %s|r    |cff97d9c1Lv.%d/%d|r    |cffc1d2dd倍率 %d%%|r",
                            r.slot:upper(), r.name, r.level, r.maxLevel, r.multPct) .. r.link)
                    Bridge.UI.setText(rowUi.subTxt, "|cffc3d1dc" .. tip .. "|r")
                else
                    Bridge.UI.setText(rowUi.titleTxt,
                        string.format("|cffa6b9ca[%s] %s  （Lv.%d 自动解锁）|r", r.slot:upper(), r.name, r.unlockLevel) .. r.link)
                    Bridge.UI.setText(rowUi.subTxt, "|cff95a7b8" .. tip .. "|r")
                end
                local canUp = r.unlocked and r.level < r.maxLevel and snap.skillPoints > 0 and snap.heroLevel >= (r.reqHeroLevel or 1)
                if r.unlocked and r.level < r.maxLevel and snap.skillPoints > 0 then
                    rowUi.btn.setEnabledStyle(canUp)
                    rowUi.btn.setText(canUp and "升级 +1" or ("需Lv." .. tostring(r.reqHeroLevel or 1)))
                    rowUi.btn.setVisible(true)
                else
                    rowUi.btn.setVisible(false)
                end
            end
        end
    end

    if _frames.refreshBonds then _frames.refreshBonds(snap.pid) end
    if _frames.equip then
        local gold = snap.stardust or 0
        _frames.equip.panel.setTitle(string.format("神兵装备  ·  金币 %d  ·  遗物 %d  ·  超越 %d", gold, Relics.count(snap.pid), snap.mastery))
        Bridge.UI.setText(_frames.equip.sumTxt, "|cfff0d39b装备加成  |r" .. formatStatsLines(snap.equipTotal, 8))
        local progress = {}
        local counts = SpireSynergy.getCounts(snap.pid)
        for _, tag in ipairs(Content.synergyOrder) do
            local count = counts[tag]
            if count > 0 then
                local group = Content.synergies[tag]
                progress[#progress + 1] = string.format("|cff%s%s %d|r", group.color, group.name, count)
            end
        end
        Bridge.UI.setText(_frames.equip.footTxt, #progress > 0 and table.concat(progress, "   ·   ")
            or "|cffb3c2d0精英和首领掉落遗物，六件满级后可在巨斧下方星铸。|r")
        local views = snap.equipViews or {}
        for i = 1, #views do
            local v = views[i]
            local card = _frames.equip.slotCards[v.slot]
            if card then
                Bridge.UI.setTexture(card.ico, v.icon)
                if v.owned then
                    card.box.setBorderTex(UiLayoutCfg.rarityTex[v.rarity or 1] or UiLayoutCfg.tex.borderGold)
                    card.writeName(UiKit.RarityColor(v.rarity or 1, v.name))
                    Bridge.UI.setText(card.tierTxt, v.isMax and "|cfff0d39bLv.10 / 10|r" or string.format("|cff8cd5bcLv.%d / %d|r", v.level, v.maxLevel))
                    Bridge.UI.setText(card.statTxt, UiKit.Color("textMain", formatStatsLines(v.stats, 2)))
                else
                    card.box.setBorderTex(UiLayoutCfg.tex.borderSlate)
                    card.writeName(UiKit.Color("textSub", v.name))
                    Bridge.UI.setText(card.tierTxt, "|cffa6b9ca尚未购入|r")
                    Bridge.UI.setText(card.statTxt, "|cffa6b9ca" .. (v.desc or "") .. "|r")
                end
                local forge = snap.forgeReady and v.slot == "weapon"
                card.upgBtn.setEnabledStyle(forge or not v.isMax)
                if forge then
                    card.upgBtn.setText("星铸遗物 · " .. Balance.survival.forgeCost .. " 金")
                    card.upgBtn.setActive(gold >= Balance.survival.forgeCost)
                elseif v.isMax then
                    card.upgBtn.setText("已满级")
                    card.upgBtn.setActive(false)
                else
                    local cost = v.nextCost or 0
                    card.upgBtn.setText(string.format("%s    /    %d 金", v.owned and "升级" or "购买", cost))
                    card.upgBtn.setActive(gold >= cost)
                end
            end
        end
    end

    if _frames.portals and snap.portals then
        if _frames.portals.panel and type(_frames.portals.panel.setTitle) == "function" then
            _frames.portals.panel.setTitle(snap.allDraftsDone
                and "选择下一层能量门（点卡片或走入北侧光柱）"
                or string.format("等待全员选牌（剩余 %d 人未完成三选一）", snap.pendingDraftCount or 1))
        end
        local list = snap.portals
        local count = math.min(#list, #_frames.portals.cards)
        for i = 1, count do
            local p = list[i]
            local meta = RoomsCfg.kindMeta[p.kind] or RoomsCfg.kindMeta.combat
            local card = _frames.portals.cards[i]
            card.setQuality(p.rarity or 2)
            card.setIcon(p.icon or [[common\icons\BTNCommonScrollTome.blp]])
            card.setTexts(
                string.format("【%d号门】%s", i, meta.label or p.kind),
                string.format("%s\n\n|cff93d4be%s|r\n\n|cffb3c2d0点击或走入北侧 %d 号光柱进入|r",
                    p.label or "", p.rewardHint or meta.desc or "", i)
            )
        end
        layoutCards(_frames.portals, count)
    end

    if _frames.shop and snap.shopInventory then
        local inv = snap.shopInventory
        _frames.shop.panel.setTitle(string.format("黑市营地 · 星尘 %d · 复活币 %d/2",
            snap.stardust or 0, snap.reviveTokens or 0))
        local entries = {
            inv.relics[1] and {
                title = (inv.relics[1].sold and "[已售] " or "") .. inv.relics[1].name,
                desc = (inv.relics[1].desc or "") .. "\n\n|cfff0d39b价格：" .. inv.relics[1].price .. " 星尘|r",
                rarity = inv.relics[1].rarity or 2,
                icon = inv.relics[1].icon or [[common\icons\BTNCommonRubyRing.blp]],
            } or nil,
            inv.relics[2] and {
                title = (inv.relics[2].sold and "[已售] " or "") .. inv.relics[2].name,
                desc = (inv.relics[2].desc or "") .. "\n\n|cfff0d39b价格：" .. inv.relics[2].price .. " 星尘|r",
                rarity = inv.relics[2].rarity or 2,
                icon = inv.relics[2].icon or [[common\icons\BTNCommonSunAmulet.blp]],
            } or nil,
            inv.equips[1] and {
                title = (inv.equips[1].sold and "[已售] " or "") .. inv.equips[1].item.name,
                desc = formatStatsLines(inv.equips[1].item.stats) .. "\n\n|cfff0d39b价格：" .. inv.equips[1].price .. " 星尘|r",
                rarity = inv.equips[1].item.tier or 2,
                icon = inv.equips[1].item.icon,
            } or nil,
        }
        for i = 1, 3 do
            local e = entries[i]
            if e then
                _frames.shop.cards[i].setQuality(e.rarity)
                _frames.shop.cards[i].setIcon(e.icon)
                _frames.shop.cards[i].setTexts(e.title, e.desc)
            end
        end
        layoutCards(_frames.shop, 3)
    end

    if _frames.talents then
        local rec = snap.metaRecord or {}
        local shards = tonumber(rec.soulShards) or 0
        Bridge.UI.setText(_frames.talents.shardsTxt, string.format("|cfff0d39b当前可用塔魂：%d|r", shards))
        for key, row in pairs(_frames.talents.rows) do
            local curLv = tonumber(rec[key]) or 0
            local maxLv = row.def.maxLv or 1
            local cost = MetaCfg:getTalentCost(key, curLv)
            Bridge.UI.setText(row.titleTxt, string.format("|cfff0d39b%s|r  |cff97d9c1Lv.%d/%d|r  (%s)",
                row.def.name, curLv, maxLv, row.def.perLvText or ""))
            Bridge.UI.setText(row.subTxt, "|cffc3d1dc" .. (row.def.desc or "") .. "|r")
            if cost == nil then
                row.btn.setText("已满级")
                row.btn.setActive(false)
            else
                row.btn.setText(string.format("升级(%d魂)", cost))
                row.btn.setActive(shards >= cost)
            end
        end
    end

    if _frames.battleCard then
        local bc = _frames.battleCard
        Bridge.UI.setVisible(bc.box.root, showAmbient)
        if showAmbient then
            Bridge.UI.setText(bc.diffTxt, "|cffc5d0e0" .. tostring(snap.difficultyName or "N1 常规") .. "|r")
            local lb = snap.leaderboard or {}
            local rowCount = math.max(1, math.min(4, #lb))
            local desiredFullH = math.min(bc.cfg.fullH, 0.064 + rowCount * 0.027)
            bc.state.currentFullH = desiredFullH
            if not bc.state.collapsed then
                bc.box.setSize(bc.cfg.w, desiredFullH)
            end
            local downedMap = {}
            for _, d in ipairs(snap.downedList or {}) do
                downedMap[d.pid] = d
            end
            for i = 1, #(bc.colHeads or {}) do
                Bridge.UI.setVisible(bc.colHeads[i], not bc.state.collapsed)
            end
            local totalDps = 0
            for i = 1, 4 do
                local r = lb[i]
                local row = bc.rows[i]
                if r then
                    totalDps = totalDps + (r.dps or 0)
                    row.active = true
                    local pHeroId = (snap.heroChoices and snap.heroChoices[r.pid]) or Balance.defaultHeroId
                    local pHcfg = Balance.heroes[pHeroId]
                    Bridge.UI.setTexture(row.ico, (pHcfg and pHcfg.icon) or [[warlord\icons\BTNWarlordBloodStance.blp]])
                    local isMe = (r.pid == snap.pid)
                    Bridge.UI.setText(row.nameTxt, isMe
                        and string.format("|cfff0d39bP%d (你)|r", r.pid + 1)
                        or string.format("|cfff5f2ebP%d|r", r.pid + 1))
                    local stateTag = downedMap[r.pid]
                        and string.format("|cfff18c7b倒地%d%%|r", downedMap[r.pid].pct)
                        or (r.alive and string.format("|cff8cd5bc%d%%|r", r.hpPct) or "|cffa6b9ca阵亡|r")
                    Bridge.UI.setText(row.statTxt, stateTag)
                    Bridge.UI.setText(row.killTxt, "|cffc5d0e0" .. tostring(r.kills or 0) .. "|r")
                    Bridge.UI.setText(row.dmgTxt, "|cfff0d39b" .. UiKit.FormatNumber(r.damage or 0) .. "|r")
                    row.box.setVisible(not bc.state.collapsed)
                else
                    row.active = false
                    row.box.setVisible(false)
                end
            end
            if not bc.state.collapsed then
                local fLine = ""
                if #(snap.downedList or {}) > 0 then
                    fLine = "|cfff18c7b有队友倒地，靠近墓碑 2.5s 拉起！|r"
                elseif snap.draftWait then
                    fLine = "|cfff0d39b" .. tostring(snap.draftWait) .. "|r"
                else
                    fLine = string.format("|cffa6b9ca最高连斩 %d  ·  队伤 %s/s|r", snap.bestCombo, UiKit.FormatNumber(totalDps))
                end
                Bridge.UI.setText(bc.footTxt, fLine)
                Bridge.UI.setVisible(bc.footTxt, true)
            else
                Bridge.UI.setVisible(bc.footTxt, false)
            end
        end
    end

    if _frames.questCard then
        local qc = _frames.questCard
        qc.box.setVisible(showAmbient)
        qc.bar.setMotion(showAmbient)
        if showAmbient then
            syncRightColumnLayout()
            local bossKilled = snap.bossesKilled or 0
            local hasBoss = snap.activeBossName ~= nil
            local held = (snap.grazeSeconds or 0) > 0
            local badge = held and string.format("掠星 %d秒",snap.grazeSeconds) or string.format("首领 %d/4", bossKilled)
            Bridge.UI.setText(qc.badgeTxt, Bridge.Util.colorText(held and "ffcf63" or (hasBoss and "f18c7b" or "94cbe4"),badge))
            Bridge.UI.setTexture(qc.rewIco, (held or hasBoss) and [[common\icons\BTNCommonSunAmulet.blp]] or [[common\icons\BTNCommonTreasureChest.blp]])
            local detail = string.format("|cfff5f2eb进化%d阶 · 敌%d|r", snap.evoStage or 0, snap.aliveEnemies or 0)
            local heading = "|cffa6b9ca战场动态|r"
            if snap.combo > 0 then
                detail = string.format("|cfff0d39b%d 连斩|r · 敌%d", snap.combo, snap.aliveEnemies)
                local goal = 10 - snap.combo % 10
                local reward = (snap.combo + goal) % 30 == 0 and "震荡" or "减冷却"
                heading = string.format("|cff%s%d 秒内续斩|r · 再杀%d%s",
                    snap.comboSeconds <= 2 and "ff805b" or "67e8f9", snap.comboSeconds, goal, reward)
            end
            local ev = snap.fieldEvent
            local fight = hasBoss and BossAI.getActiveState()
            if fight and fight.sanctuary then
                heading, detail = "|cffffd166末日陨石|r", "进入金色光柱"
            elseif hasBoss and snap.finalPhase then
                heading = "|cfff18c7b终焉决战|r"
                detail = ({"留意圣泉侵蚀", "集火首领", "施法后移动", "狂暴 · 散开"})[snap.finalPhase]
                if snap.coresUp then detail = "击破共振核心" end
                if snap.shieldHp > 0 then
                    heading = string.format("|cff94cbe4护盾 %d|r", math.ceil(snap.shieldHp))
                end
            elseif fight and fight.fstats.boss.optional then
                heading = snap.bossHpPct <= 50 and "|cffff799c红月 · 远离光柱|r" or "|cffff799c绯棘 · 躲开星阵|r"
                detail = "-remi off 送别"
                if fight.staggerVulnRemain > 0 then heading, detail = "|cffffbcaa月蚀 · 易伤20%|r", "立即反击" end
            elseif fight and fight.act == 1 then
                if fight.staggerVulnRemain > 0 then
                    heading, detail = "|cff91ebc5失衡 · 易伤20%|r", "立即集火首领"
                else
                    heading, detail = "|cfff18c7b蛛袭 · 横向躲避|r", held and "施法触发反击" or "出红圈留金边掠星"
                end
            elseif fight and fight.act == 2 then
                if #fight.prisons > 0 then
                    heading, detail = "|cff74c0fc寒冰囚笼|r", "击碎冰牢救人"
                elseif fight.share and fight.share.solo or (snap.humanCount == 1 and not snap.hasActiveAI) then
                    heading, detail = "|cff74c0fc霜爆 · 离开红圈|r", "冰棱向上下躲"
                else
                    heading, detail = "|cff74c0fc极寒分摊|r", "靠拢点名队友"
                end
            elseif fight and not fight.fstats.boss.isFinal then
                if fight.chain then
                    heading, detail = "|cfff18c7b扯断炽链|r", fight.chain.u2 and "拉开520码" or "离锚点420码"
                else
                    heading = "|cfff18c7b十字狱火|r"
                    detail = snap.bossHpPct <= 50 and "斜十字直走" or "向斜角躲避"
                end
            elseif ev then
                local left = math.max(0, math.ceil(ev.ends - snap.elapsedSec))
                heading = string.format("|cfff0d39b%s   %d秒|r", ev.def.name, left)
                local where = ev.direction or ""
                if ev.def.kind == "altar" then
                    local pid = localPid()
                    local offer = ev.offers and ev.offers[pid]
                    if ev.claimed[pid] then
                        detail = "已献祭"
                    elseif ev.low and ev.low[pid] then
                        detail = "最大生命25% · 不足"
                    elseif offer then
                        local remain = math.max(0, ev.def.channel-(snap.elapsedSec-offer.start))
                        detail = string.format("离圈取消 · %.1f秒",remain)
                    else
                        detail = "西侧停1.5秒 扣25%"
                    end
                elseif ev.def.kind == "hold" and ev.radius then
                    detail = string.format("%d码 驻守%d/%d",math.floor(ev.radius),math.floor(ev.count),ev.def.goal)
                else
                    local action = ({rift="击杀", twins="精英", hold="驻守", echo="闪避"})[ev.def.kind] or "金灯"
                    detail = string.format("%s%s  %d/%d", where, action, math.floor(ev.count), ev.def.goal)
                end
            end
            Bridge.UI.setText(qc.rewTitle, heading)
            Bridge.UI.setText(qc.rewDesc, detail)

            local evoCur = snap.evoKills or 0
            local evoNeed = math.max(1, snap.nextEvoKills or 30)
            local objStr, progStr, ratio
            if hasBoss then
                objStr = "击杀 " .. tostring(snap.activeBossName)
                progStr = string.format("|cfff18c7b%d%%|r", snap.bossHpPct or 0)
                ratio = (snap.bossHpPct or 0) / 100.0
                qc.bar.setFillTex(UiLayoutCfg.tex.barFlame)
            else
                objStr = "下次进化"
                progStr = string.format("|cff94cbe4%d / %d|r", evoCur, evoNeed)
                ratio = math.min(1.0, evoCur / evoNeed)
                qc.bar.setFillTex(UiLayoutCfg.tex.barGold)
            end
            Bridge.UI.setText(qc.objTxt, "|cfff5f2eb" .. objStr .. "|r")
            Bridge.UI.setText(qc.progTxt, progStr)
            qc.bar.setRatio(ratio)

            if snap.hasActiveAI == true then
                qc.state.actionMode = "ai"
                qc.actionBtn.setText("AI  " .. (_tacticNames[snap.aiTactic] or "随行"):sub(1, 6))
                qc.actionBtn.setActive(false)
            else
                qc.state.actionMode = "equip"
                qc.actionBtn.setText("升级装备")
                qc.actionBtn.setActive(false)
            end
        end
    end

    if _frames.result and snap.matchOutcome ~= nil then
        local isWin = (snap.matchOutcome == "victory") or (snap.victoryCleared == true)
        local dName = Balance.difficulties[snap.difficulty] and Balance.difficulties[snap.difficulty].name or "N1"
        local mvpPart = (snap.matchMvp and snap.matchMvp ~= "") and ("\n" .. snap.matchMvp) or ""
        Bridge.UI.setText(_frames.result.titleTxt,
            isWin and "|cfff0d39b【破渊凯旋 · 终焉征服】|r" or "|cffff5555【防线失守 · 挑战结束】|r")
        if _frames.result.statBoxes then
            Bridge.UI.setText(_frames.result.statBoxes.time.valTxt, "|cff94cbe4" .. formatTimeMMSS(snap.elapsedSec or 0) .. "|r")
            Bridge.UI.setText(_frames.result.statBoxes.boss.valTxt, string.format("|cfff18c7b%d / 4|r", snap.bossesKilled or 0))
            Bridge.UI.setText(_frames.result.statBoxes.shard.valTxt, "|cfff0d39b+" .. tostring(snap.matchShards or 0) .. "|r")
        end
        if #snap.newTitles > 0 then
            mvpPart = mvpPart .. "\n|cff8cd5bc新称号  " .. table.concat(snap.newTitles, " · ") .. "|r"
        end
        Bridge.UI.setText(_frames.result.bodyTxt, string.format(
            "%s（%s） · %s · 进化 %d 阶 · 击杀 %d%s\n最高连斩 %d  ·  超越 %d  ·  6 秒后进入战绩页面",
            snap.heroName or "", snap.heroStyleLabel or "近战", dName,
            snap.evoStage or 0, snap.totalKills or 0, mvpPart, snap.bestCombo, snap.mastery))
        local isNonLeaderMulti = (snap.humanCount or 1) > 1 and snap.pid ~= snap.leaderPid
        _frames.result.btnEnd.setText(isNonLeaderMulti and "等待房主或 6 秒后自动结算" or "立即结束对局（返回战绩结算）")
    end

    if PanelHeroStatus and type(PanelHeroStatus.refreshNow) == "function" then
        pcall(PanelHeroStatus.refreshNow)
    end
    if PanelOverheadBars and type(PanelOverheadBars.refreshNow) == "function" then
        pcall(PanelOverheadBars.refreshNow)
    end
    return snap
end

---根据爬塔状态机阶段自动切换界面
function SpireUI.onPhaseChanged(toPhase)
    if not uiReady() then
        return
    end
    if toPhase == "hub" then
        UiPool.close("spire_result")
        UiPool.open("spire_lobby")
    elseif toPhase == "room_combat" then
        UiPool.close("spire_lobby")
        UiPool.close("spire_shop")
        UiPool.close("spire_event")
        UiPool.close("spire_portals")
        UiPool.close("spire_victory")
        UiPool.close("spire_result")
    elseif toPhase == "room_shop" then
        UiPool.open("spire_shop")
    elseif toPhase == "room_event" then
        UiPool.open("spire_event")
    elseif toPhase == "room_reward" then
        if not PanelDraft.isVisible() then
            UiPool.open("spire_portals")
        end
    elseif toPhase == "post_victory" then
        if not PanelDraft.isVisible() then
            UiPool.open("spire_victory")
        end
    elseif toPhase == "match_over" then
        if PanelDraft and type(PanelDraft.close) == "function" then
            pcall(PanelDraft.close)
        end
        UiPool.open("spire_result")
    end
    SpireUI.refresh()
end

---展示三选一弹窗（复用 L2 PanelDraft）
function SpireUI.showDraft(targetPid, title, choices, canReroll)
    if not uiReady() then
        return false
    end
    return PanelDraft.show(targetPid, {
        title = title or "碎渊高塔 · 三选一构筑",
        choices = choices or {},
        canReroll = canReroll == true,
    })
end

function SpireUI.init(modeRef)
    _modeRef = modeRef
    if _inited then
        return
    end
    _inited = true

    PanelMeta.configure({
        title = "碎渊高塔  ·  局外档案",
        pages = Journal.pages,
        icon = [[common\icons\BTNCommonScrollTome.blp]],
        group = "spire_modals",
    })
    PanelHeroStatus.configure({
        getHero = function(player)
            local pid = Bridge.Player.idOf(player)
            return Entity.getHero(pid)
        end,
        getScore = function(pid)
            local snap = SpireUI.getSnapshot(pid)
            if not snap then return "" end
            return string.format("生存 %s · 金币 %d · 进化 %d/%d · 首领 %d/4",
                formatTimeMMSS(snap.elapsedSec or 0), snap.stardust or 0, snap.evoKills or 0, snap.nextEvoKills or 30, snap.bossesKilled or 0)
        end,
        getExtraBadge = function(pid)
            local snap = SpireUI.getSnapshot(pid)
            if not snap then return nil end
            local tok = snap.reviveTokens or 0
            return Bridge.Util.colorText(tok > 0 and "8cd5bc" or "f18c7b", "命数 " .. tostring(tok))
        end,
        getCombatReadout = function(unit)
            return SpireSkills.getCombatReadout and SpireSkills.getCombatReadout(unit) or nil
        end,
    })
    PanelOverheadBars.configure({
        getUnits = function()
            local out = {}
            local st = _modeRef and _modeRef.getState and _modeRef.getState() or nil
            if not st or (st.floor or 0) <= 0 then
                return out
            end
            local lp = localPid()
            local myHero = Entity.getHero(lp)
            if myHero ~= nil and Bridge.Unit.isAlive(myHero) then
                out[#out + 1] = myHero
            end
            local hPids = st.humanPids or {}
            for i = 1, #hPids do
                local pid = hPids[i]
                if pid ~= lp then
                    local h = Entity.getHero(pid)
                    if h ~= nil and Bridge.Unit.isAlive(h) then
                        out[#out + 1] = h
                    end
                end
            end
            local aiUnit = AIPartner and AIPartner.getUnit and AIPartner.getUnit() or nil
            if aiUnit ~= nil and Bridge.Unit.isAlive(aiUnit) then
                out[#out + 1] = aiUnit
            end
            return out
        end,
        getUnitInfo = function(unit)
            local pid = Entity.getHeroPid(unit)
            local st = SpireSkills.getState and SpireSkills.getState(unit) or nil
            local readout = SpireSkills.getCombatReadout and SpireSkills.getCombatReadout(unit) or nil
            local hcfg = st and Balance.heroes[st.heroId] or nil
            local modeSt = _modeRef and _modeRef.getState and _modeRef.getState() or nil
            local downed = nil
            if pid ~= nil and modeSt and Coop and Coop.getDownedList then
                for _, d in ipairs(Coop.getDownedList(modeSt.humanPids) or {}) do
                    if d.pid == pid then
                        downed = d.pct
                        break
                    end
                end
            end
            return {
                pid = pid,
                isLocal = (pid ~= nil and pid == localPid()),
                name = (hcfg and hcfg.name) or (Bridge.Unit.name and Bridge.Unit.name(unit)) or "英雄",
                level = (st and st.level) or (Bridge.Hero and Bridge.Hero.getLevel and Bridge.Hero.getLevel(unit)) or 1,
                shield = readout and readout.shield or 0,
                physRes = readout and readout.physRes or 0,
                magRes = readout and readout.magRes or 0,
                downedPct = downed,
            }
        end,
    })
    -- 监听 L2 Draft 选卡与保留形态跳过事件
    EventBus.on("ON_DRAFT_PICKED", function(ev)
        if not ev or ev.pid == nil then
            return
        end
        local player = Bridge.Player.get(ev.pid)
        if player and Bridge.Player.msg and ev.item then
            if ev.item.heroId then
                Bridge.Player.msg(player, "|cfff0d39b[进化]|r 已选择 " .. tostring(ev.item.title or ev.item.id), 3.0)
            end
        end
        local isLocal = (player == nil) or (type(Bridge.Player.isLocal) ~= "function") or Bridge.Player.isLocal(player)
        if isLocal and uiReady() then
            PanelDraft.close()
        end
        SpireUI.refresh()
    end, 10)

    EventBus.on("ON_DRAFT_SKIPPED", function(ev)
        if not ev or ev.pid == nil then
            return
        end
        local player = Bridge.Player.get(ev.pid)
        local isLocal = (player == nil) or (type(Bridge.Player.isLocal) ~= "function") or Bridge.Player.isLocal(player)
        if isLocal and uiReady() then
            PanelDraft.close()
        end
        SpireUI.refresh()
    end, 10)

    EventBus.on("ON_SPIRE_EVENT_PICKED", function(ev)
        if not ev or ev.pid == nil or not uiReady() then
            return
        end
        local player = Bridge.Player.get(ev.pid)
        local isLocal = (player == nil) or (type(Bridge.Player.isLocal) ~= "function") or Bridge.Player.isLocal(player)
        if isLocal then
            UiPool.close("spire_event")
            SpireUI.refresh()
        end
    end, 10)

    EventBus.on("ON_ALL_DRAFTS_READY", function(ev)
        if not ev or not uiReady() then
            return
        end
        if localPid() == (ev.leaderPid or 0) then
            if ev.phase == "post_victory" then
                UiPool.open("spire_victory")
            elseif ev.phase == "room_reward" then
                local snap = SpireUI.getSnapshot(localPid())
                if snap and snap.portals and #snap.portals > 0 then
                    UiPool.open("spire_portals")
                end
            end
        end
        SpireUI.refresh()
    end, 10)

    Match.onFinish(function()
        if not uiReady() then
            return
        end
        PanelDraft.close()
        for _, mname in ipairs({ "spire_lobby", "spire_skills", "spire_equip", "spire_bonds", "spire_shop", "spire_event", "spire_portals", "spire_victory", "spire_talents", "meta" }) do
            UiPool.close(mname)
        end
        hideAllAmbientHud()
    end)

    if not uiReady() then
        return
    end

    UiPool.registerGroup("spire_modals", {
        "spire_lobby", "spire_skills", "spire_equip", "spire_bonds",
        "spire_shop", "spire_event", "spire_portals", "spire_victory", "spire_result", "spire_talents", "meta",
    })

    -- 先创建头顶血条与所有常驻 HUD（Z 序低于后续弹窗），再创建模态面板，最后初始化全局 Tooltip 置于最顶层
    Motion.start()
    PanelOverheadBars.init()
    buildCustomConsole()
    PanelHeroStatus.init()
    buildTopLeftBar()
    buildTopHud()
    buildBattleCard()
    buildQuestCard()
    buildSynergyDock()
    buildRelicBar()
    buildActionDock()

    PanelMeta.init()
    PanelDraft.init()
    buildLobby()
    buildSkillPanel()
    buildEquipPanel()
    buildBondsPanel()
    buildTalentsModal()

    _frames.portals = buildCardModal("spire_portals", "选择下一层能量门（点卡片或走入北侧光柱）", 3, nil, function(i)
        local snap = SpireUI.getSnapshot(localPid())
        local f = snap and snap.floor or 0
        UiSync.request("spire_portal", tostring(f) .. ":" .. tostring(i))
    end)

    _frames.event = buildCardModal("spire_event", "虚空秘室 · 风险与机遇抉择", 3, nil, function(i)
        UiSync.request("spire_event_pick", tostring(i))
    end)

    _frames.shop = buildCardModal("spire_shop", "黑市营地 · 消耗星尘补给", 3, {
        { text = "回血(" .. Balance.shop.healFullCost .. ")", style = "green", onClick = function() UiSync.request("spire_shop_buy", "heal:1") end },
        { text = "复活币(" .. (Balance.shop.reviveTokenCost or 220) .. ")", style = "gold", onClick = function() UiSync.request("spire_shop_buy", "revive_token:1") end },
        { text = "技能书(" .. Balance.shop.skillPointTomeCost .. ")", style = "gold", onClick = function() UiSync.request("spire_shop_buy", "skill_point:1") end },
        { text = "刷新(" .. (Balance.shop.rerollShopCost or 75) .. ")", style = "slate", onClick = function() UiSync.request("spire_shop_buy", "refresh:1") end },
        { text = "选门", style = "slate", onClick = function() UiPool.open("spire_portals"); SpireUI.refresh() end },
    }, function(i)
        if i == 1 then UiSync.request("spire_shop_buy", "relic:1")
        elseif i == 2 then UiSync.request("spire_shop_buy", "relic:2")
        elseif i == 3 then UiSync.request("spire_shop_buy", "equip:1") end
    end)

    buildVictoryModal()
    buildResultModal()
    UiKit.InitTooltip()

    local _reopeningLobby = false
    UiPool.onModalStateChanged(function(isOpen)
        if isOpen then
            UiKit.HideTooltip()
        elseif not _reopeningLobby and not Match.isOver() then
            local phase = _modeRef and _modeRef.procedure and _modeRef.procedure:current() or nil
            if phase == "hub" then
                _reopeningLobby = true
                UiPool.open("spire_lobby")
                _reopeningLobby = false
                SpireUI.refresh()
                return
            end
        end
        SpireUI.refresh()
    end)

    if Bridge.Event and type(Bridge.Event.onKeyDown) == "function" then
        Bridge.Event.onKeyDown(0x46, function() -- VK_F
            if Match.isOver() or PanelDraft.isVisible() or UiPool.topModal() ~= nil then
                return
            end
            local st = _modeRef and _modeRef.getState and _modeRef.getState() or nil
            if not st or (st.floor or 0) <= 0 then
                return
            end
            local payload = ""
            if Bridge.UI and type(Bridge.UI.getMouseTerrainXY) == "function" then
                local mx, my = Bridge.UI.getMouseTerrainXY()
                if mx ~= nil and my ~= nil then
                    payload = string.format("%.1f,%.1f", mx, my)
                end
            end
            UiSync.request("spire_dash", payload)
        end)
    end
    UiPool.open("spire_lobby")
    SpireUI.refresh()
end

return SpireUI
