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
local Entity = require "core.entity"
local EventBus = require "core.event_bus"
local Match = require "core.match_state"
local UiSync = require "core.ui_sync"
local UiKit = require "ui_core.ui_kit"
local UiPool = require "ui_core.ui_pool"
local PanelDraft = require "ui_core.panel_draft"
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
local SpireSynergy = require "modules.spire_synergy"
local AIPartner = require "modules.spire_ai_partner"
local Coop = require "modules.spire_coop"

local SYNERGY_BTN_ICONS = {
    flame   = [[common\icons\BTNCommonSunAmulet.blp]],
    thunder = [[common\icons\BTNCommonLongsword.blp]],
    frost   = [[common\icons\BTNCommonTowerShield.blp]],
    blood   = [[common\icons\BTNCommonBattleAxe.blp]],
    arcane  = [[common\icons\BTNCommonArcaneStaff.blp]],
}

local SYNERGY_SHORT_NAMES = {
    flame   = "炽焰",
    thunder = "疾雷",
    frost   = "极寒",
    blood   = "嗜血",
    arcane  = "秘法",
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
        badge = "精英悬赏", color = "c084fc", barTex = UiLayoutCfg.tex.barFlame,
        rewardIcon = [[common\icons\BTNCommonRubyRing.blp]],
        rewardText = "限时高阶装备 + 遗物",
    },
    elemental = {
        badge = "元素试炼", color = "38bdf8", barTex = UiLayoutCfg.tex.barMp,
        rewardIcon = [[common\icons\BTNCommonArcaneStaff.blp]],
        rewardText = "元素共鸣额外遗物",
    },
    survival = {
        badge = "生存防线", color = "4ade80", barTex = UiLayoutCfg.tex.barHp,
        rewardIcon = [[common\icons\BTNCommonTowerShield.blp]],
        rewardText = "星尘嘉奖 + 构筑三选一",
    },
    gauntlet = {
        badge = "连波歼灭", color = "fb923c", barTex = UiLayoutCfg.tex.barFlame,
        rewardIcon = [[common\icons\BTNCommonIronHelm.blp]],
        rewardText = "1.45x 星尘 + 机制改造",
    },
    miniboss = {
        badge = "守关首领", color = "f87171", barTex = UiLayoutCfg.tex.barFlame,
        rewardIcon = [[common\icons\BTNCommonTreasureChest.blp]],
        rewardText = "高阶神装 + 丰厚星尘",
    },
    boss = {
        badge = "终焉首领", color = "f87171", barTex = UiLayoutCfg.tex.barFlame,
        rewardIcon = [[common\icons\BTNCommonSunAmulet.blp]],
        rewardText = "传说遗物 + 通关荣耀",
    },
    shop = {
        badge = "黑市营地", color = "ffd166", barTex = UiLayoutCfg.tex.barGold,
        rewardIcon = [[common\icons\BTNCommonTreasureChest.blp]],
        rewardText = "消耗星尘整备补给",
    },
    event = {
        badge = "虚空奇遇", color = "c084fc", barTex = UiLayoutCfg.tex.barMp,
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
    hp = "生命",
    armor = "护甲",
    physRes = "物抗",
    magRes = "魔抗%",
    str = "力量",
    agi = "敏捷",
    int = "智力",
    spellAmp = "技伤%",
    crit = "暴击%",
    spd = "移速",
    atkIntervalReduce = "攻间-",
    aspd = "攻速%",
    cdr = "冷却%",
}
local STAT_ORDER = { "dmg", "hp", "physRes", "magRes", "armor", "str", "agi", "int", "spellAmp", "crit", "spd", "atkIntervalReduce", "aspd", "cdr" }

local SLOT_DEFAULTS = {
    weapon  = { name = "武器位", icon = [[common\icons\BTNCommonLongsword.blp]],    hint = "提供基础攻击、主属性与攻间缩减" },
    armor   = { name = "护甲位", icon = [[common\icons\BTNCommonPlateArmor.blp]],   hint = "提供最大生命、物抗与魔抗" },
    trinket = { name = "饰品位", icon = [[common\icons\BTNCommonRubyRing.blp]],     hint = "提供技能增伤、主属性、暴击与魔抗" },
    boots   = { name = "机动位", icon = [[common\icons\BTNCommonLeatherBoots.blp]], hint = "提供移速、攻速与冷却缩减" },
}

local function formatStatsLines(stats)
    if type(stats) ~= "table" then
        return "暂无加成"
    end
    local parts = {}
    for i = 1, #STAT_ORDER do
        local k = STAT_ORDER[i]
        local v = stats[k]
        if v ~= nil and v ~= 0 then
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
    return #parts > 0 and table.concat(parts, "  ·  ") or "暂无加成"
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
            name = sc.name or slot:upper(),
            icon = sc.icon or [[common\icons\BTNCommonScrollTome.blp]],
            tip = sc.tip or "",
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
    if st.currentRoomKind == "boss" or st.currentRoomKind == "miniboss" then
        local bossUnit = (st.currentRoomKind == "miniboss") and st.miniBossUnit or (st.roomEnemies and st.roomEnemies[1])
        if bossUnit and Bridge.Unit.isAlive(bossUnit) then
            local bmh = Bridge.Unit.getMaxHp(bossUnit) or 1
            local bch = Bridge.Unit.getHp(bossUnit) or bmh
            bossHpPct = math.max(0, math.min(100, math.floor((bch / math.max(1, bmh)) * 100 + 0.5)))
        else
            bossHpPct = 0
        end
    end
    local rawRelics = Relics.list(p) or {}
    local relicList = {}
    for i = 1, #rawRelics do
        local entry = rawRelics[i]
        local def = RELIC_BY_ID[entry.id]
        if def then
            relicList[#relicList + 1] = {
                id = def.id,
                name = def.name,
                icon = def.icon or [[common\icons\BTNCommonScrollTome.blp]],
                rarity = def.rarity or 1,
                tags = def.tags or {},
                desc = def.desc or "",
                stacks = entry.stacks or 1,
            }
        end
    end
    local diffCfg = Balance.difficulties[st.difficulty]
    return {
        pid = p,
        leaderPid = st.leaderPid,
        phase = _modeRef.procedure and _modeRef.procedure:current() or "hub",
        floor = st.floor,
        roomLabel = room and room.label or st.currentRoomId,
        roomKind = st.currentRoomKind,
        roomModeLabel = kindMeta and kindMeta.label or st.currentRoomKind,
        roomElapsed = st.roomElapsed or 0,
        eliteBountyLimit = st.eliteBountyLimit or 35,
        elementalCount = st.elementalCount or 0,
        elementalTarget = st.elementalTarget or 6,
        survivalDuration = st.survivalDuration or 0,
        survivalRemain = st.survivalRemain or 0,
        survivalKills = st.survivalKills or 0,
        survivalKillTarget = st.survivalKillTarget or 0,
        gauntletWave = st.gauntletWave or 0,
        gauntletTotalWaves = st.gauntletTotalWaves or 0,
        bossHpPct = bossHpPct,
        aliveEnemies = aliveEnemies,
        stardust = st.stardust[p] or 0,
        heroId = heroId,
        heroName = hcfg and hcfg.name or heroId,
        heroChoices = st.heroChoices or {},
        heroLevel = sk and sk.level or 1,
        skillPoints = sk and sk.skillPoints or 0,
        dashCd = sk and (sk.dashCd or 0) or 0,
        skillRows = skillRows,
        relics = relicList,
        synergyCounts = SpireSynergy.getCounts(p) or {},
        synergyTiers = SpireSynergy.getActiveTiers(p) or {},
        synergyText = SpireSynergy.formatSummary(p),
        starterSynergy = (st.starterSynergy and st.starterSynergy[p]) or "flame",
        reviveTokens = (st.reviveTokens and st.reviveTokens[p]) or 0,
        equipSlots = SpireEquip.getSlots(p),
        equipTotal = SpireEquip.getTotalBonus(p),
        aiEnabled = st.aiEnabled,
        hasActiveAI = ai ~= nil,
        aiHeroId = st.aiHeroId,
        aiTactic = ai and ai.tactic or "follow",
        difficulty = st.difficulty,
        difficultyName = (diffCfg and diffCfg.name) or ("N" .. tostring(st.difficulty or 1)),
        portals = st.nextPortals or {},
        shopInventory = (st.shopInventories and st.shopInventories[p]) or st.shopInventory,
        currentEvent = st.currentEvent,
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
        localEventDone = (st.currentEvent ~= nil and st.currentEvent.resolvedByPid ~= nil and st.currentEvent.resolvedByPid[p] == true),
        eventDone = (st.currentEvent ~= nil and st.currentEvent.resolved == true),
        downedList = Coop.getDownedList(st.humanPids),
        metaRecord = Meta.getRecord(p),
    }
end

---智能上下文复开弹窗（随时恢复被关闭的三选一 / 奇遇 / 黑市 / 凯旋 / 能量门 / 大厅）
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
    if snap and snap.phase == "room_event" and not snap.localEventDone then
        UiPool.open("spire_event")
        SpireUI.refresh()
        return
    end
    if snap and snap.phase == "post_victory" then
        if snap.allDraftsDone then
            UiPool.open("spire_victory")
            SpireUI.refresh()
        elseif Bridge.Player and Bridge.Player.msg then
            Bridge.Player.msg(Bridge.Player.localPlayer(), "|cffffaa44[等待]|r 还有队友未完成三选一构筑！", 2.5)
        end
        return
    end
    if snap and snap.phase == "room_shop" then
        if UiPool.isVisible("spire_shop") then
            UiPool.open("spire_portals")
        else
            UiPool.open("spire_shop")
        end
        SpireUI.refresh()
        return
    end
    SpireUI.toggleModal("spire_portals")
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
        _frames.topHud.toggleBtn.setText(bc.state.collapsed and "战报 ∨" or "战报 ∧")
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

    local trim = Bridge.UI.createBackdrop("spire_top_trim", banner.root, UiLayoutCfg.tex.borderGoldBright, tb.w - 0.006, 0.002)
    Bridge.UI.setRelPos(trim, Bridge.UI.Anchor.TOP, banner.root, Bridge.UI.Anchor.TOP, 0, -0.001)
    Bridge.UI.setIgnoreTrackEvents(trim, true)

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
        text = "战报 ∧",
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

    banner.setVisible(false)
    toggleBtn.setVisible(false)
    resStrip.setVisible(false)

    _frames.topHud = {
        banner = banner,
        infoTxt = infoTxt,
        toggleBtn = toggleBtn,
        resStrip = resStrip,
        resTxt = resTxt,
        portalMode = false,
    }
end

---构建底栏上方左侧 6 格悬浮遗物栏（品质边框 + 叠层角标 + 悬停 Tooltip）
local function buildRelicBar()
    local rb = UiLayoutCfg.hud.relicBar
    local box = UiKit.CreateBox({
        name = "spire_relic_bar",
        parent = Bridge.UI.getGameUI(),
        w = rb.w,
        h = rb.h,
        borderTex = UiLayoutCfg.tex.borderSlate,
        fillTex = UiLayoutCfg.tex.fillObsidianHud,
        fillAlpha = 230,
        ignoreTrack = true,
    })
    Bridge.UI.setAbsPos(box.root, Bridge.UI.Anchor.BOTTOM_LEFT, rb.left, rb.bottom)

    local slots = {}
    local slotSize = 0.024
    local gap = 0.003
    local padX = 0.0045
    for i = 1, 6 do
        local idx = i
        local sx = padX + (i - 1) * (slotSize + gap)
        local sBox = UiKit.CreateBox({
            name = "spire_relic_slot_" .. i,
            parent = box.root,
            w = slotSize,
            h = slotSize,
            borderTex = UiLayoutCfg.tex.borderDim,
            fillTex = UiLayoutCfg.tex.fillInset,
            inset = 0.0014,
            ignoreTrack = true,
        })
        Bridge.UI.setRelPos(sBox.root, Bridge.UI.Anchor.LEFT, box.root, Bridge.UI.Anchor.LEFT, sx, 0)

        local ico = Bridge.UI.createBackdrop("spire_relic_ico_" .. i, sBox.root, [[common\icons\BTNCommonScrollTome.blp]], slotSize - 0.004, slotSize - 0.004)
        Bridge.UI.setRelPos(ico, Bridge.UI.Anchor.CENTER, sBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
        Bridge.UI.setIgnoreTrackEvents(ico, true)
        Bridge.UI.setVisible(ico, false)

        local stk = Bridge.UI.createText("spire_relic_stk_" .. i, sBox.root, "", 0.0086, Bridge.UI.Align.RIGHT, slotSize - 0.003, 0.011)
        Bridge.UI.setRelPos(stk, Bridge.UI.Anchor.BOTTOM_RIGHT, sBox.root, Bridge.UI.Anchor.BOTTOM_RIGHT, -0.0015, 0.001)
        Bridge.UI.setIgnoreTrackEvents(stk, true)

        local more = Bridge.UI.createText("spire_relic_more_" .. i, sBox.root, "", 0.0086, Bridge.UI.Align.LEFT, slotSize - 0.003, 0.011)
        Bridge.UI.setRelPos(more, Bridge.UI.Anchor.TOP_LEFT, sBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.0015, -0.001)
        Bridge.UI.setIgnoreTrackEvents(more, true)

        local hit = Bridge.japi.DzCreateFrameByTagName("BUTTON", "spire_relic_hit_" .. i, sBox.root, "", 0)
        if hit ~= nil and hit ~= 0 then
            Bridge.japi.DzFrameSetSize(hit, slotSize, slotSize)
            if type(Bridge.japi.DzFrameSetAllPoints) == "function" then
                Bridge.japi.DzFrameSetAllPoints(hit, sBox.root)
            else
                Bridge.UI.setRelPos(hit, Bridge.UI.Anchor.CENTER, sBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
            end
            Bridge.UI.onEvent(hit, Bridge.UI.Event.ENTER, function()
                local slot = slots[idx]
                if not slot or not slot.item then
                    return
                end
                local it = slot.item
                local tagLabels = {}
                for t = 1, #(it.tags or {}) do
                    local tid = it.tags[t]
                    tagLabels[#tagLabels + 1] = SYNERGY_SHORT_NAMES[tid] or tid
                end
                local title = UiKit.RarityColor(it.rarity or 1, it.name .. ((it.stacks or 1) > 1 and (" x" .. it.stacks) or ""))
                local body = (#tagLabels > 0 and ("|cff38bdf8[" .. table.concat(tagLabels, " · ") .. "]|r\n") or "") .. (it.desc or "")
                if slot.extraSummary and slot.extraSummary ~= "" then
                    body = body .. "\n|cffffd166其余遗物：|r" .. slot.extraSummary
                end
                UiKit.ShowTooltip(title, body, rb.left, rb.bottom + 0.165, 0.236, 0.092)
            end)
            Bridge.UI.onEvent(hit, Bridge.UI.Event.LEAVE, function()
                UiKit.HideTooltip()
            end)
        end

        slots[i] = { box = sBox, ico = ico, stk = stk, more = more, item = nil, extraSummary = nil }
    end

    box.setVisible(false)
    _frames.relicBar = { box = box, slots = slots }
end

---构建底栏上方右侧 5 键快捷功能带（闪步 / 技能 / 装备 / 天赋 / 档案）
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
        { key = "skills",  name = "spire_act_skills",  text = "技能", style = "gold",  onClick = function() SpireUI.toggleModal("spire_skills") end },
        { key = "equip",   name = "spire_act_equip",   text = "装备", style = "slate", onClick = function() SpireUI.toggleModal("spire_equip") end },
        { key = "talents", name = "spire_act_talents", text = "天赋", style = "gold",  onClick = function() SpireUI.toggleModal("spire_talents") end },
        { key = "meta",    name = "spire_act_meta",    text = "档案", style = "slate", onClick = function() PanelMeta.toggle() end },
    }
    local btns = {}
    local bw, bh, gap, padX = 0.034, 0.022, 0.0025, 0.0035
    for i = 1, #defs do
        local d = defs[i]
        local btn = UiKit.CreateButton({
            name = d.name,
            parent = box.root,
            w = bw,
            h = bh,
            text = d.text,
            style = d.style,
            fontSize = UiLayoutCfg.fonts.badge,
            onClick = d.onClick,
        })
        Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.LEFT, box.root, Bridge.UI.Anchor.LEFT, padX + (i - 1) * (bw + gap), 0)
        btns[d.key] = btn
    end

    box.setVisible(false)
    _frames.actionDock = { box = box, btns = btns }
end

---构建左侧窄条可折叠流派羁绊列（5 大流派图标 + 2/4/6 阶激活高亮 + 悬停 Tooltip）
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

    local headTxt = Bridge.UI.createText("spire_syn_head", box.root, "|cffffd166流派羁绊|r", UiLayoutCfg.fonts.badge, Bridge.UI.Align.LEFT, sd.w - 0.030, 0.018)
    Bridge.UI.setRelPos(headTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.005, -0.004)
    Bridge.UI.setIgnoreTrackEvents(headTxt, true)

    local state = { collapsed = false }
    local rows = {}
    for i = 1, #Content.synergyOrder do
        local sid = Content.synergyOrder[i]
        local scfg = Content.synergies[sid]
        local rowBox = UiKit.CreateBox({
            name = "spire_syn_row_" .. sid,
            parent = box.root,
            w = sd.w - 0.008,
            h = 0.024,
            borderTex = UiLayoutCfg.tex.borderDim,
            fillTex = UiLayoutCfg.tex.fillInset,
            inset = 0.0010,
            ignoreTrack = true,
        })
        Bridge.UI.setRelPos(rowBox.root, Bridge.UI.Anchor.TOP, box.root, Bridge.UI.Anchor.TOP, 0, -0.027 - (i - 1) * 0.0265)

        local ico = Bridge.UI.createBackdrop("spire_syn_ico_" .. sid, rowBox.root, SYNERGY_BTN_ICONS[sid] or [[common\icons\BTNCommonScrollTome.blp]], 0.018, 0.018)
        Bridge.UI.setRelPos(ico, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.003, 0)
        Bridge.UI.setIgnoreTrackEvents(ico, true)

        local nameTxt = Bridge.UI.createText("spire_syn_name_" .. sid, rowBox.root, SYNERGY_SHORT_NAMES[sid] or sid, UiLayoutCfg.fonts.badge, Bridge.UI.Align.LEFT, 0.036, 0.016)
        Bridge.UI.setRelPos(nameTxt, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.024, 0)
        Bridge.UI.setIgnoreTrackEvents(nameTxt, true)

        local cntTxt = Bridge.UI.createText("spire_syn_cnt_" .. sid, rowBox.root, "0/2", UiLayoutCfg.fonts.badge, Bridge.UI.Align.RIGHT, 0.028, 0.016)
        Bridge.UI.setRelPos(cntTxt, Bridge.UI.Anchor.RIGHT, rowBox.root, Bridge.UI.Anchor.RIGHT, -0.004, 0)
        Bridge.UI.setIgnoreTrackEvents(cntTxt, true)

        local hit = Bridge.japi.DzCreateFrameByTagName("BUTTON", "spire_syn_hit_" .. sid, rowBox.root, "", 0)
        if hit ~= nil and hit ~= 0 then
            Bridge.japi.DzFrameSetSize(hit, sd.w - 0.008, 0.024)
            if type(Bridge.japi.DzFrameSetAllPoints) == "function" then
                Bridge.japi.DzFrameSetAllPoints(hit, rowBox.root)
            else
                Bridge.UI.setRelPos(hit, Bridge.UI.Anchor.CENTER, rowBox.root, Bridge.UI.Anchor.CENTER, 0, 0)
            end
            Bridge.UI.onEvent(hit, Bridge.UI.Event.ENTER, function()
                local snap = SpireUI.getSnapshot(localPid())
                local cur = (snap and snap.synergyCounts and snap.synergyCounts[sid]) or 0
                local tier = (snap and snap.synergyTiers and snap.synergyTiers[sid]) or 0
                local lines = {}
                for _, tVal in ipairs({ 2, 4, 6 }) do
                    local td = scfg and scfg.tiers and scfg.tiers[tVal]
                    if td then
                        local col = tier >= tVal and "4ade80" or "94a3b8"
                        lines[#lines + 1] = Bridge.Util.colorText(col, string.format("[%d件] %s", tVal, td.desc))
                    end
                end
                local title = Bridge.Util.colorText(scfg and scfg.color or "ffd166",
                    string.format("%s（当前 %d 件）", scfg and scfg.name or sid, cur))
                UiKit.ShowTooltip(title, table.concat(lines, "\n"), sd.left + sd.w + 0.006, sd.top, 0.256, 0.104)
            end)
            Bridge.UI.onEvent(hit, Bridge.UI.Event.LEAVE, function()
                UiKit.HideTooltip()
            end)
        end

        rows[sid] = { box = rowBox, nameTxt = nameTxt, cntTxt = cntTxt, scfg = scfg }
    end

    local btnToggle = nil
    btnToggle = UiKit.CreateButton({
        name = "spire_syn_toggle", parent = box.root, w = 0.020, h = 0.017,
        text = "收", style = "slate", fontSize = 0.0088,
        onClick = function()
            state.collapsed = not state.collapsed
            box.setSize(sd.w, state.collapsed and sd.miniH or sd.fullH)
            btnToggle.setText(state.collapsed and "展" or "收")
            for i = 1, #Content.synergyOrder do
                local sid = Content.synergyOrder[i]
                rows[sid].box.setVisible(not state.collapsed)
            end
        end,
    })
    Bridge.UI.setRelPos(btnToggle.root, Bridge.UI.Anchor.TOP_RIGHT, box.root, Bridge.UI.Anchor.TOP_RIGHT, -0.003, -0.004)

    box.setVisible(false)
    _frames.synergyDock = { box = box, rows = rows, btnToggle = btnToggle, state = state, cfg = sd }
end

<<<<<<< HEAD
---构建塔底大厅面板（带头像图标的 8 英雄 + AI 搭档/孤狼 + N1~N4 难度 + 起手流派 + 准备/天赋/档案）
=======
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
            UiKit.ShowTooltip("|cffffd166英雄快速聚焦|r", "点击立即选中主角并把镜头拉回英雄位置", tl.left, tl.top - tl.h - 0.004, 0.210, 0.064)
        end,
        onLeave = function()
            UiKit.HideTooltip()
        end,
    })
    Bridge.UI.setRelPos(heroBtn.root, Bridge.UI.Anchor.LEFT, box.root, Bridge.UI.Anchor.LEFT, 0.004, 0)

    local defs = {
        { key = "skills", text = "技能", icon = [[common\icons\BTNCommonScrollTome.blp]], tip = "查看/升级 Q W E R 英雄技能", onClick = function() SpireUI.toggleModal("spire_skills") end },
        { key = "equip",  text = "装备", icon = [[common\icons\BTNCommonLongsword.blp]],  tip = "查看当前 4 格基础装备总加成", onClick = function() SpireUI.toggleModal("spire_equip") end },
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
                UiKit.ShowTooltip("|cffffd166" .. d.text .. "面板|r", d.tip, tl.left, tl.top - tl.h - 0.004, 0.210, 0.064)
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
    local mmTitle = Bridge.UI.createText("spire_cm_title", minimapBox.root, "|cffffd166星穹雷达|r",
        UiLayoutCfg.fonts.badge, Bridge.UI.Align.CENTER, cm.w - 0.008, 0.015)
    Bridge.UI.setRelPos(mmTitle, Bridge.UI.Anchor.TOP, minimapBox.root, Bridge.UI.Anchor.TOP, 0, -0.002)
    Bridge.UI.setIgnoreTrackEvents(mmTitle, true)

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
    local ltHead = Bridge.UI.createText("spire_lt_head", leftToolsBox.root, "|cffffd166碎渊控台|r",
        UiLayoutCfg.fonts.badge, Bridge.UI.Align.CENTER, cl.w - 0.008, 0.016)
    Bridge.UI.setRelPos(ltHead, Bridge.UI.Anchor.TOP, leftToolsBox.root, Bridge.UI.Anchor.TOP, 0, -0.004)
    Bridge.UI.setIgnoreTrackEvents(ltHead, true)

    local btnHpBar = nil
    btnHpBar = UiKit.CreateButton({
        name = "spire_lt_hpbar",
        parent = leftToolsBox.root,
        w = cl.w - 0.010,
        h = 0.032,
        text = "|cff4ade80[开] 头顶血条|r",
        style = "slate",
        active = PanelOverheadBars.isEnabled(),
        fontSize = 0.0086,
        onClick = function()
            local nextState = not PanelOverheadBars.isEnabled()
            PanelOverheadBars.setEnabled(nextState)
            btnHpBar.setActive(nextState)
            btnHpBar.setText(nextState and "|cff4ade80[开] 头顶血条|r" or "|cff94a3b8[关] 头顶血条|r")
        end,
    })
    Bridge.UI.setRelPos(btnHpBar.root, Bridge.UI.Anchor.TOP, leftToolsBox.root, Bridge.UI.Anchor.TOP, 0, -0.024)

    local btnTactic = UiKit.CreateButton({
        name = "spire_lt_tactic",
        parent = leftToolsBox.root,
        w = cl.w - 0.010,
        h = 0.032,
        text = "AI: 随行",
        style = "slate",
        fontSize = 0.0086,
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
        text = "门 / 整备",
        style = "gold",
        fontSize = 0.0088,
        onClick = function()
            openContextualModal()
        end,
    })
    Bridge.UI.setRelPos(btnContext.root, Bridge.UI.Anchor.BOTTOM, leftToolsBox.root, Bridge.UI.Anchor.BOTTOM, 0, 0.008)

    -- 3) 6 格行囊黑曜金底框（挂 LowerLevelFrame，绝不遮挡原生物品按钮）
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
    local invHead = Bridge.UI.createText("spire_ci_head", invBox.root, "|cffffd166行囊|r",
        UiLayoutCfg.fonts.badge, Bridge.UI.Align.CENTER, ci.w - 0.008, 0.015)
    Bridge.UI.setRelPos(invHead, Bridge.UI.Anchor.TOP, invBox.root, Bridge.UI.Anchor.TOP, 0, -0.002)
    Bridge.UI.setIgnoreTrackEvents(invHead, true)

    local invGridW = (ci.w - 0.014) / 2
    local invGridH = (ci.h - 0.024) / 3
    local invCell = math.min(invGridW, invGridH) - 0.002
    for slot = 0, 5 do
        local col = slot % 2
        local row = math.floor(slot / 2)
        local sx = ci.left + 0.006 + col * (invGridW + 0.002)
        local sy = ci.bottom + ci.h - 0.020 - (row + 1) * invGridH + 0.002
        if hasLower then
            local cellBg = UiKit.CreateBox({
                name = "spire_ci_slot_" .. slot,
                parent = invBox.root,
                w = invCell,
                h = invCell,
                borderTex = UiLayoutCfg.tex.borderDim,
                fillTex = UiLayoutCfg.tex.fillInset,
                inset = 0.0010,
                ignoreTrack = true,
            })
            Bridge.UI.setAbsPos(cellBg.root, Bridge.UI.Anchor.BOTTOM_LEFT, sx, sy)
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
    local cmdHead = Bridge.UI.createText("spire_cc_head", cmdBox.root, "|cffffd166技能指令|r",
        UiLayoutCfg.fonts.badge, Bridge.UI.Align.CENTER, cc.w - 0.008, 0.015)
    Bridge.UI.setRelPos(cmdHead, Bridge.UI.Anchor.TOP, cmdBox.root, Bridge.UI.Anchor.TOP, 0, -0.002)
    Bridge.UI.setIgnoreTrackEvents(cmdHead, true)

    local cmdGridW = (cc.w - 0.014) / 4
    local cmdGridH = (cc.h - 0.024) / 3
    local cmdCell = math.min(cmdGridW, cmdGridH) - 0.002
    for row = 0, 2 do
        for col = 0, 3 do
            local sx = cc.left + 0.006 + col * (cmdGridW + 0.0015)
            local sy = cc.bottom + cc.h - 0.020 - (row + 1) * cmdGridH + 0.002
            if hasLower then
                local cellBg = UiKit.CreateBox({
                    name = string.format("spire_cc_slot_%d_%d", row, col),
                    parent = cmdBox.root,
                    w = cmdCell,
                    h = cmdCell,
                    borderTex = UiLayoutCfg.tex.borderDim,
                    fillTex = UiLayoutCfg.tex.fillInset,
                    inset = 0.0010,
                    ignoreTrack = true,
                })
                Bridge.UI.setAbsPos(cellBg.root, Bridge.UI.Anchor.BOTTOM_LEFT, sx, sy)
            end
        end
    end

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

        local iGridW = (cInv.w - 0.014) / 2
        local iGridH = (cInv.h - 0.024) / 3
        local iCell = math.min(iGridW, iGridH) - 0.002
        for slot = 0, 5 do
            local col = slot % 2
            local row = math.floor(slot / 2)
            local sx = cInv.left + 0.006 + col * (iGridW + 0.002)
            local sy = cInv.bottom + cInv.h - 0.020 - (row + 1) * iGridH + 0.002
            local nativeInvBtn = type(Bridge.UI.getItemBarButton) == "function" and Bridge.UI.getItemBarButton(slot) or nil
            if nativeInvBtn ~= nil then
                Bridge.UI.repositionNativeFrame(nativeInvBtn, Bridge.UI.Anchor.BOTTOM_LEFT, sx + 0.001, sy + 0.001, iCell - 0.002, iCell - 0.002, true)
            end
        end

        local kGridW = (cCmd.w - 0.014) / 4
        local kGridH = (cCmd.h - 0.024) / 3
        local kCell = math.min(kGridW, kGridH) - 0.002
        for row = 0, 2 do
            for col = 0, 3 do
                local sx = cCmd.left + 0.006 + col * (kGridW + 0.0015)
                local sy = cCmd.bottom + cCmd.h - 0.020 - (row + 1) * kGridH + 0.002
                local nativeCmdBtn = type(Bridge.UI.getCommandBarButton) == "function" and Bridge.UI.getCommandBarButton(row, col) or nil
                if nativeCmdBtn ~= nil then
                    Bridge.UI.repositionNativeFrame(nativeCmdBtn, Bridge.UI.Anchor.BOTTOM_LEFT, sx + 0.001, sy + 0.001, kCell - 0.002, kCell - 0.002, true)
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
        syncNativePositions = syncNativeConsolePositions,
        nativeSyncedInRun = false,
    }
end

---构建塔底大厅面板（带头像图标的 7 英雄 + AI 搭档/孤狼 + N1~N4 难度 + 起手流派 + 准备/天赋/档案）
>>>>>>> origin/main
local function buildLobby()
    local panel = UiKit.CreatePanel({
        name = "spire_lobby",
        w = 0.688,
        h = 0.425,
        pos = { anchor = Bridge.UI.Anchor.CENTER, x = 0.40, y = 0.315 },
        title = "碎渊高塔 · 启程整备（1-4人动作肉鸽爬塔）",
        closable = false,
    })

    local heroBtns, heroLabels = {}, {}
    for i = 1, #Balance.heroOrder do
        local hid = Balance.heroOrder[i]
        local hcfg = Balance.heroes[hid]
        heroLabels[hid] = hcfg.name
        local btn = UiKit.CreateButton({
            name = "spire_lobby_h_" .. hid, parent = panel.root,
            w = 0.079, h = 0.040, text = hcfg.name, icon = hcfg.icon, iconSize = 0.016,
            style = "slate", active = (hid == Balance.defaultHeroId),
            onClick = function()
                for id2, b2 in pairs(heroBtns) do
                    local sel = (id2 == hid)
                    b2.setActive(sel)
                    b2.setText(sel and ("|cffffd24a▶ " .. heroLabels[id2] .. "|r") or ("|cffcccccc" .. heroLabels[id2] .. "|r"))
                end
                UiSync.request("spire_lobby_cfg", "hero=" .. hid)
            end,
        })
        Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.TOP_LEFT, panel.root, Bridge.UI.Anchor.TOP_LEFT,
            0.014 + (i - 1) * 0.083, -0.060)
        heroBtns[hid] = btn
    end

    local aiChoices = {
        { id = "H004", label = "AI:霍克(荐)", icon = Balance.heroes.H004.icon, aiEnabled = true },
        { id = "H001", label = "AI:破军",     icon = Balance.heroes.H001.icon, aiEnabled = true },
        { id = "H005", label = "AI:赤龙骑",   icon = Balance.heroes.H005.icon, aiEnabled = true },
        { id = "H007", label = "AI:游侠",     icon = Balance.heroes.H007.icon, aiEnabled = true },
        { id = "H008", label = "AI:剑仙",     icon = Balance.heroes.H008.icon, aiEnabled = true },
        { id = "H009", label = "AI:露米娜",   icon = Balance.heroes.H009.icon, aiEnabled = true },
        { id = "H010", label = "AI:大肥鱼",   icon = Balance.heroes.H010.icon, aiEnabled = true },
        { id = "H011", label = "AI:今汐",     icon = Balance.heroes.H011.icon, aiEnabled = true },
        { id = "SOLO", label = "孤狼(无AI)",  icon = [[common\icons\BTNCommonShadowCloak.blp]], aiEnabled = false },
    }
    local aiBtns, aiLabels = {}, {}
    for i = 1, #aiChoices do
        local c = aiChoices[i]
        aiLabels[c.id] = c.label
        local btn = UiKit.CreateButton({
            name = "spire_lobby_ai_" .. c.id, parent = panel.root,
            w = 0.071, h = 0.034, text = c.label, icon = c.icon, iconSize = 0.012,
            style = "slate", active = (c.id == Balance.defaultAIPartnerId),
            onClick = function()
                local snap = SpireUI.getSnapshot(localPid())
                if snap and ((snap.humanCount or 1) > 1 or snap.pid ~= snap.leaderPid) then
                    return
                end
                for id2, b2 in pairs(aiBtns) do
                    local sel = (id2 == c.id)
                    b2.setActive(sel)
                    b2.setText(sel and ("|cffffd24a▶ " .. aiLabels[id2] .. "|r") or ("|cffcccccc" .. aiLabels[id2] .. "|r"))
                end
                UiSync.request("spire_lobby_cfg", c.aiEnabled and ("ai=" .. c.id) or "solo=1")
            end,
        })
        Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.TOP_LEFT, panel.root, Bridge.UI.Anchor.TOP_LEFT,
            0.014 + (i - 1) * 0.074, -0.126)
        aiBtns[c.id] = btn
    end

    local diffBtns, diffLabels = {}, {}
    for d = 1, 4 do
        local dc = Balance.difficulties[d]
        diffLabels[d] = dc.name
        local btn = UiKit.CreateButton({
            name = "spire_lobby_d_" .. d, parent = panel.root,
            w = 0.136, h = 0.030, text = dc.name, style = "slate", active = (d == 1),
            onClick = function()
                local snap = SpireUI.getSnapshot(localPid())
                if snap and snap.pid ~= snap.leaderPid then
                    if Bridge.Player and Bridge.Player.msg then
                        Bridge.Player.msg(Bridge.Player.localPlayer(),
                            "|cffffaa44[大厅]|r 仅房主（玩家" .. tostring((snap.leaderPid or 0) + 1) .. "）可调整难度！", 2.5)
                    end
                    return
                end
                for d2, b2 in pairs(diffBtns) do
                    local sel = (d2 == d)
                    b2.setActive(sel)
                    b2.setText(sel and ("|cffffd24a▶ " .. diffLabels[d2] .. "|r") or ("|cffcccccc" .. diffLabels[d2] .. "|r"))
                end
                UiSync.request("spire_lobby_cfg", "diff=" .. tostring(d))
            end,
        })
        Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.TOP_LEFT, panel.root, Bridge.UI.Anchor.TOP_LEFT,
            0.056 + (d - 1) * 0.146, -0.184)
        diffBtns[d] = btn
    end

    local starterBtns, starterLabels = {}, {}
    for i = 1, #Content.synergyOrder do
        local sid = Content.synergyOrder[i]
        local scfg = Content.synergies[sid]
        local lbl = (scfg and scfg.name or sid)
        starterLabels[sid] = lbl
        local btn = UiKit.CreateButton({
            name = "spire_lobby_syn_" .. sid, parent = panel.root,
            w = 0.112, h = 0.030, text = lbl,
            icon = SYNERGY_BTN_ICONS[sid] or [[common\icons\BTNCommonScrollTome.blp]],
            iconSize = 0.014, style = "slate", active = (i == 1),
            onClick = function()
                for s2, b2 in pairs(starterBtns) do
                    local sel = (s2 == sid)
                    b2.setActive(sel)
                    b2.setText(sel and ("|cffffd24a▶ " .. starterLabels[s2] .. "|r") or ("|cffcccccc" .. starterLabels[s2] .. "|r"))
                end
                UiSync.request("spire_lobby_cfg", "starter=" .. sid)
            end,
        })
        Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.TOP_LEFT, panel.root, Bridge.UI.Anchor.TOP_LEFT,
            0.050 + (i - 1) * 0.118, -0.232)
        starterBtns[sid] = btn
    end

    local summaryTxt = Bridge.UI.createText(
        "spire_lobby_sum", panel.root,
        "主角：青莲剑仙·清玄  |  伙伴：铁幕统帅·霍克  |  难度：N1 常规",
        UiLayoutCfg.fonts.sub, Bridge.UI.Align.CENTER, 0.58, 0.052
    )
    Bridge.UI.setRelPos(summaryTxt, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.278)

    local readyBtn = UiKit.CreateButton({
        name = "spire_lobby_ready", parent = panel.root,
        w = 0.106, h = 0.038, text = "准备就绪", style = "green",
        onClick = function()
            local snap = SpireUI.getSnapshot(localPid())
            local nextVal = (snap and snap.isReady) and "0" or "1"
            UiSync.request("spire_lobby_cfg", "ready=" .. nextVal)
        end,
    })
    Bridge.UI.setRelPos(readyBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, -0.210, 0.018)

    local startBtn = UiKit.CreateButton({
        name = "spire_lobby_start", parent = panel.root,
        w = 0.172, h = 0.040, text = "踏入碎渊高塔 (1F)", style = "gold",
        onClick = function() UiSync.request("spire_start", "1") end,
    })
    Bridge.UI.setRelPos(startBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, -0.120, 0.018)

    local talentBtn = UiKit.CreateButton({
        name = "spire_lobby_talents", parent = panel.root,
        w = 0.106, h = 0.038, text = "塔魂天赋", style = "slate",
        onClick = function() SpireUI.toggleModal("spire_talents") end,
    })
    Bridge.UI.setRelPos(talentBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0.033, 0.018)

    local metaBtn = UiKit.CreateButton({
        name = "spire_lobby_meta", parent = panel.root,
        w = 0.106, h = 0.038, text = "局外档案", style = "slate",
        onClick = function() PanelMeta.toggle() end,
    })
    Bridge.UI.setRelPos(metaBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0.153, 0.018)

    UiPool.register("spire_lobby", panel.root, { layer = 2, group = "spire_modals", closable = false })
    _frames.lobby = {
        panel = panel,
        heroBtns = heroBtns, heroLabels = heroLabels,
        aiBtns = aiBtns, aiLabels = aiLabels,
        diffBtns = diffBtns, diffLabels = diffLabels,
        starterBtns = starterBtns, starterLabels = starterLabels,
        readyBtn = readyBtn, startBtn = startBtn, talentBtn = talentBtn, metaBtn = metaBtn,
        summaryTxt = summaryTxt,
    }
end

---构建高颜值技能渐进升级面板（带真实技能图标 + 等级倍率 + Lv.3/Lv.5 突破说明）
local function buildSkillPanel()
    local panel = UiKit.CreatePanel({
        name = "spire_skills",
        w = 0.44,
        h = 0.30,
        title = "英雄技能与渐进等级突破",
        closable = true,
    })
    panel.onClose(function() UiPool.close("spire_skills") end)

    local rows = {}
    for idx, slot in ipairs({ "q", "w", "e", "r" }) do
        local rowBox = UiKit.CreateBox({
            name = "spire_sk_row_" .. slot, parent = panel.root,
            w = 0.408, h = 0.052,
            borderTex = UiLayoutCfg.tex.borderSlate,
            fillTex = UiLayoutCfg.tex.fillSlate,
        })
        Bridge.UI.setRelPos(rowBox.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.048 - (idx - 1) * 0.058)

        local ico = Bridge.UI.createBackdrop("spire_sk_ico_" .. slot, rowBox.root, [[common\icons\BTNCommonScrollTome.blp]], 0.036, 0.036)
        Bridge.UI.setRelPos(ico, Bridge.UI.Anchor.LEFT, rowBox.root, Bridge.UI.Anchor.LEFT, 0.008, 0)
        Bridge.UI.setIgnoreTrackEvents(ico, true)

        local titleTxt = Bridge.UI.createText("spire_sk_t_" .. slot, rowBox.root, "", UiLayoutCfg.fonts.body, Bridge.UI.Align.LEFT, 0.27, 0.020)
        Bridge.UI.setRelPos(titleTxt, Bridge.UI.Anchor.TOP_LEFT, rowBox.root, Bridge.UI.Anchor.TOP_LEFT, 0.050, -0.006)
        Bridge.UI.setIgnoreTrackEvents(titleTxt, true)

        local subTxt = Bridge.UI.createText("spire_sk_s_" .. slot, rowBox.root, "", UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, 0.27, 0.020)
        Bridge.UI.setRelPos(subTxt, Bridge.UI.Anchor.BOTTOM_LEFT, rowBox.root, Bridge.UI.Anchor.BOTTOM_LEFT, 0.050, 0.006)
        Bridge.UI.setIgnoreTrackEvents(subTxt, true)

        local btn = UiKit.CreateButton({
            name = "spire_sk_btn_" .. slot, parent = rowBox.root,
            w = 0.074, h = 0.030, text = "升级 +1", style = "gold",
            onClick = function() UiSync.request("spire_upgrade_skill", slot) end,
        })
        Bridge.UI.setRelPos(btn.root, Bridge.UI.Anchor.RIGHT, rowBox.root, Bridge.UI.Anchor.RIGHT, -0.008, 0)
        rows[slot] = { box = rowBox, ico = ico, titleTxt = titleTxt, subTxt = subTxt, btn = btn }
    end

    UiPool.register("spire_skills", panel.root, { layer = 2, group = "spire_modals" })
    Bridge.UI.setVisible(panel.root, false)
    _frames.skills = { panel = panel, rows = rows }
end

---构建 2x2 图文基础装备面板（带厚涂图标、品阶高亮边框、中文属性明细与总属性摘要）
local function buildEquipPanel()
    local panel = UiKit.CreatePanel({
        name = "spire_equip",
        w = 0.46,
        h = 0.36,
        title = "基础装备（4 格轻量数值面板 · 约占总战力 28%）",
        closable = true,
    })
    panel.onClose(function() UiPool.close("spire_equip") end)

    local sumBar = UiKit.CreateBox({
        name = "spire_eq_sumbox", parent = panel.root,
        w = 0.428, h = 0.046,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillHeader,
    })
    Bridge.UI.setRelPos(sumBar.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.044)
    local sumTxt = Bridge.UI.createText("spire_eq_sumtxt", sumBar.root, "装备总加成：暂无", UiLayoutCfg.fonts.sub, Bridge.UI.Align.CENTER, 0.412, 0.040)
    Bridge.UI.setRelPos(sumTxt, Bridge.UI.Anchor.CENTER, sumBar.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(sumTxt, true)

    local slotCards = {}
    local positions = {
        weapon  = { x = 0.016, y = -0.098 },
        armor   = { x = 0.234, y = -0.098 },
        trinket = { x = 0.016, y = -0.202 },
        boots   = { x = 0.234, y = -0.202 },
    }
    for i = 1, #SpireEquip.SLOTS do
        local sl = SpireEquip.SLOTS[i]
        local pos = positions[sl]
        local def = SLOT_DEFAULTS[sl]
        local box = UiKit.CreateBox({
            name = "spire_eq_card_" .. sl, parent = panel.root,
            w = 0.210, h = 0.096,
            borderTex = UiLayoutCfg.tex.borderSlate,
            fillTex = UiLayoutCfg.tex.fillSlate,
        })
        Bridge.UI.setRelPos(box.root, Bridge.UI.Anchor.TOP_LEFT, panel.root, Bridge.UI.Anchor.TOP_LEFT, pos.x, pos.y)

        local ico = Bridge.UI.createBackdrop("spire_eq_ico_" .. sl, box.root, def.icon, 0.044, 0.044)
        Bridge.UI.setRelPos(ico, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.010, -0.012)
        Bridge.UI.setIgnoreTrackEvents(ico, true)

        local nameTxt = Bridge.UI.createText("spire_eq_name_" .. sl, box.root, def.name .. " · 空槽", UiLayoutCfg.fonts.body, Bridge.UI.Align.LEFT, 0.144, 0.022)
        Bridge.UI.setRelPos(nameTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.060, -0.012)
        Bridge.UI.setIgnoreTrackEvents(nameTxt, true)

        local tierTxt = Bridge.UI.createText("spire_eq_tier_" .. sl, box.root, "", UiLayoutCfg.fonts.badge, Bridge.UI.Align.LEFT, 0.144, 0.020)
        Bridge.UI.setRelPos(tierTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.060, -0.035)
        Bridge.UI.setIgnoreTrackEvents(tierTxt, true)

        local statTxt = Bridge.UI.createText("spire_eq_stat_" .. sl, box.root, def.hint, UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, 0.190, 0.032)
        Bridge.UI.setRelPos(statTxt, Bridge.UI.Anchor.BOTTOM_LEFT, box.root, Bridge.UI.Anchor.BOTTOM_LEFT, 0.010, 0.008)
        Bridge.UI.setIgnoreTrackEvents(statTxt, true)

        slotCards[sl] = { box = box, ico = ico, nameTxt = nameTxt, tierTxt = tierTxt, statTxt = statTxt }
    end

    local footTxt = Bridge.UI.createText(
        "spire_eq_foot", panel.root,
        "|cffaaaaaa规则：清房掉落更高品阶装备自动穿戴并熔炼旧装，低阶装自动熔炼为星尘。|r",
        UiLayoutCfg.fonts.sub, Bridge.UI.Align.CENTER, 0.43, 0.022
    )
    Bridge.UI.setRelPos(footTxt, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0, 0.012)
    Bridge.UI.setIgnoreTrackEvents(footTxt, true)

    UiPool.register("spire_equip", panel.root, { layer = 2, group = "spire_modals" })
    Bridge.UI.setVisible(panel.root, false)
    _frames.equip = { panel = panel, sumTxt = sumTxt, slotCards = slotCards }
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
        "spire_bc_head", box.root, "|cffffd166队伍战报|r",
        UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, 0.088, 0.018
    )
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
        { id = "name", txt = "|cff94a3b8玩家|r",   align = Bridge.UI.Align.LEFT,   x = 0.030, w = 0.052, right = false },
        { id = "stat", txt = "|cff94a3b8状态|r",   align = Bridge.UI.Align.CENTER, x = 0.083, w = 0.044, right = false },
        { id = "kill", txt = "|cff94a3b8击杀|r",   align = Bridge.UI.Align.RIGHT,  x = 0.128, w = 0.024, right = false },
        { id = "dmg",  txt = "|cff94a3b8总输出|r", align = Bridge.UI.Align.RIGHT,  x = -0.008, w = 0.050, right = true },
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

    local headTxt = Bridge.UI.createText("spire_qc_head", box.root, "|cffffd166当前目标|r", UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, 0.078, 0.018)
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
        name = "spire_qc_bar",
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

    local rewTitle = Bridge.UI.createText("spire_qc_rew_t", rewardBox.root, "|cff94a3b8完成奖励|r", 0.0086, Bridge.UI.Align.LEFT, 0.102, 0.013)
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
        text = "AI:随行",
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
        rewardBox = rewardBox, rewIco = rewIco, rewDesc = rewDesc,
        actionBtn = actionBtn, btnToggle = btnToggle, state = state, cfg = qc,
    }
end

---构建塔魂永久天赋弹窗（局外 soulShards 升级 生命 / 星尘 / 重随次数）
local function buildTalentsModal()
    local panel = UiKit.CreatePanel({
        name = "spire_talents",
        w = 0.44,
        h = 0.30,
        title = "星穹祭坛 · 塔魂永久天赋（跨局生效）",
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
        w = 0.48,
        h = 0.27,
        title = "碎渊高塔 · 对局战绩结算",
        closable = false,
    })
    local titleTxt = Bridge.UI.createText("spire_res_t", panel.root, "", UiLayoutCfg.fonts.title, Bridge.UI.Align.CENTER, 0.43, 0.028)
    Bridge.UI.setRelPos(titleTxt, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.046)

    local bodyTxt = Bridge.UI.createText("spire_res_b", panel.root, "", UiLayoutCfg.fonts.body, Bridge.UI.Align.CENTER, 0.43, 0.115)
    Bridge.UI.setRelPos(bodyTxt, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.082)

    local btnEnd = UiKit.CreateButton({
        name = "spire_res_end", parent = panel.root, w = 0.34, h = 0.042,
        text = "立即结束对局（返回战绩结算）", style = "gold",
        onClick = function() UiSync.request("spire_end_game", "1") end,
    })
    Bridge.UI.setRelPos(btnEnd.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0, 0.020)

    UiPool.register("spire_result", panel.root, { layer = 3, group = "spire_modals", closable = false })
    Bridge.UI.setVisible(panel.root, false)
    _frames.result = { panel = panel, titleTxt = titleTxt, bodyTxt = bodyTxt, btnEnd = btnEnd }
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
        _frames.topHud.toggleBtn.setVisible(false)
        _frames.topHud.resStrip.setVisible(false)
    end
    if _frames.battleCard then
        Bridge.UI.setVisible(_frames.battleCard.box.root, false)
    end
    if _frames.questCard then
        _frames.questCard.box.setVisible(false)
    end
    if _frames.synergyDock then
        _frames.synergyDock.box.setVisible(false)
    end
    if _frames.relicBar then
        _frames.relicBar.box.setVisible(false)
    end
    if _frames.actionDock then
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
    local eventDone = snap.eventDone == true
    local showPortals = (snap.phase == "room_reward" or snap.phase == "room_shop" or eventDone)
        and snap.portals and #snap.portals > 0
    local needsContextBtn = snap.hasLocalPendingDraft
        or (snap.phase == "room_event" and not snap.localEventDone)
        or (snap.phase == "post_victory")
        or (snap.phase == "room_shop")
        or showPortals

    if _frames.topHud then
        local th = _frames.topHud
        local showTop = inRun and (not Match.isOver())
        th.banner.setVisible(showTop)
        th.resStrip.setVisible(showTop)
        th.toggleBtn.setVisible(showAmbient)

        if showTop then
            local floorText = snap.floor <= 15
                and ("第 " .. snap.floor .. "/15 层")
                or ("无尽第 " .. snap.floor .. " 层")
            local extraTag = ""
            if snap.phase == "room_combat" then
                if snap.roomKind == "elite" then
                    local rem = math.max(0, math.ceil((snap.eliteBountyLimit or 35) - (snap.roomElapsed or 0)))
                    extraTag = "  |  |cfffb923c悬赏 " .. tostring(rem) .. "s|r"
                elseif snap.roomKind == "elemental" then
                    extraTag = string.format("  |  |cff38bdf8反应 %d/%d|r", snap.elementalCount or 0, snap.elementalTarget or 6)
                elseif snap.roomKind == "survival" then
                    extraTag = string.format("  |  |cff4ade80生存 %ds|r", math.max(0, math.ceil(snap.survivalRemain or 0)))
                elseif snap.roomKind == "gauntlet" then
                    extraTag = string.format("  |  |cfffb923c波次 %d/%d|r", snap.gauntletWave or 1, snap.gauntletTotalWaves or 3)
                elseif snap.roomKind == "boss" or snap.roomKind == "miniboss" then
                    extraTag = string.format("  |  |cfff87171首领 %d%%|r", snap.bossHpPct or 0)
                else
                    extraTag = "  |  |cff4ade80剩怪 " .. tostring(snap.aliveEnemies or 0) .. "|r"
                end
            else
                extraTag = "  |  |cffffd166" .. tostring(snap.roomModeLabel or "整备") .. "|r"
            end
            Bridge.UI.setText(th.infoTxt, string.format("|cffffd166%s|r · %s%s", floorText, snap.roomLabel, extraTag))

            local tok = snap.reviveTokens or 0
            local tokCol = tok > 0 and "4ade80" or "f87171"
            Bridge.UI.setText(th.resTxt, string.format(
                "|cffffd166星尘 %s|r  |  |cff%s命 %d|r  |  |cff38bdf8Lv.%d|r · %s",
                UiKit.FormatNumber(snap.stardust or 0), tokCol, tok, snap.heroLevel or 1,
                string.match(snap.difficultyName or "N1", "^(N%d+)") or "N1"
            ))

            th.portalMode = needsContextBtn == true
            if snap.hasLocalPendingDraft then
                th.toggleBtn.setActive(true)
                th.toggleBtn.setText("|cffffd166三选一!|r")
            elseif snap.phase == "room_event" and not snap.localEventDone then
                th.toggleBtn.setActive(true)
                th.toggleBtn.setText("|cffffd166奇遇!|r")
            elseif snap.phase == "post_victory" then
                th.toggleBtn.setActive(snap.allDraftsDone == true)
                th.toggleBtn.setText(snap.allDraftsDone and "|cffffd166凯旋!|r" or string.format("|cffffd166待选 (%d)|r", snap.pendingDraftCount or 1))
            elseif snap.phase == "room_shop" then
                th.toggleBtn.setActive(true)
                th.toggleBtn.setText("|cff4ade80黑市/选门|r")
            elseif showPortals then
                th.toggleBtn.setActive(true)
                th.toggleBtn.setText(snap.allDraftsDone
                    and ("|cff4ade80选门 (" .. tostring(#snap.portals) .. ")|r")
                    or string.format("|cffffd166待选 (%d)|r", snap.pendingDraftCount or 1))
            else
                th.toggleBtn.setActive(false)
                local bcCollapsed = _frames.battleCard and _frames.battleCard.state.collapsed == true
                th.toggleBtn.setText(bcCollapsed and "战报 ∨" or "战报 ∧")
            end
        end
    end

    if _frames.actionDock then
        local ad = _frames.actionDock
        ad.box.setVisible(showAmbient)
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
            cc.btnHpBar.setText(hpOn and "|cff4ade80[开] 头顶血条|r" or "|cff94a3b8[关] 头顶血条|r")
            if snap.hasActiveAI then
                cc.btnTactic.setText("AI:" .. (_tacticNames[snap.aiTactic] or "随行"):sub(1, 6))
            else
                cc.btnTactic.setText("装备面板")
            end
        end
    end

    if _frames.relicBar then
        local rb = _frames.relicBar
        rb.box.setVisible(showAmbient)
        if showAmbient then
            local list = snap.relics or {}
            local count = #list
            for i = 1, 6 do
                local slot = rb.slots[i]
                local item = nil
                local extraSummary = nil
                local moreLabel = ""
                if i < 6 then
                    item = list[i]
                elseif count == 6 then
                    item = list[6]
                elseif count > 6 then
                    item = list[count]
                    moreLabel = "|cffffd166+" .. tostring(count - 5) .. "|r"
                    local names = {}
                    for k = 6, count - 1 do
                        names[#names + 1] = list[k].name
                    end
                    extraSummary = table.concat(names, "、")
                end
                slot.item = item
                slot.extraSummary = extraSummary
                if item then
                    local bTex = UiLayoutCfg.rarityTex[item.rarity or 1] or UiLayoutCfg.tex.borderGold
                    slot.box.setBorderTex(bTex)
                    Bridge.UI.setTexture(slot.ico, item.icon)
                    Bridge.UI.setVisible(slot.ico, true)
                    Bridge.UI.setText(slot.stk, (item.stacks or 1) > 1 and ("|cffffd166x" .. tostring(item.stacks) .. "|r") or "")
                    Bridge.UI.setText(slot.more, moreLabel)
                else
                    slot.box.setBorderTex(UiLayoutCfg.tex.borderDim)
                    Bridge.UI.setVisible(slot.ico, false)
                    Bridge.UI.setText(slot.stk, "")
                    Bridge.UI.setText(slot.more, "")
                end
            end
        end
    end

    if _frames.synergyDock then
        local sd = _frames.synergyDock
        sd.box.setVisible(showAmbient)
        if showAmbient and not sd.state.collapsed then
            local counts = snap.synergyCounts or {}
            local tiers = snap.synergyTiers or {}
            for i = 1, #Content.synergyOrder do
                local sid = Content.synergyOrder[i]
                local row = sd.rows[sid]
                if row then
                    local cur = counts[sid] or 0
                    local tier = tiers[sid] or 0
                    local nextTarget = tier >= 6 and 6 or (tier >= 4 and 6 or (tier >= 2 and 4 or 2))
                    local borderTex = UiLayoutCfg.tex.borderDim
                    local cntCol = "64748b"
                    local nameCol = "94a3b8"
                    if tier >= 6 then
                        borderTex = UiLayoutCfg.tex.borderGoldBright
                        cntCol = "ffd166"
                        nameCol = "ffd166"
                    elseif tier >= 4 then
                        borderTex = UiLayoutCfg.tex.accentPurple
                        cntCol = "c084fc"
                        nameCol = "f5f2eb"
                    elseif tier >= 2 then
                        borderTex = UiLayoutCfg.tex.accentBlue
                        cntCol = "38bdf8"
                        nameCol = "f5f2eb"
                    elseif cur > 0 then
                        borderTex = UiLayoutCfg.tex.borderSlate
                        cntCol = "c5d0e0"
                        nameCol = "c5d0e0"
                    end
                    row.box.setBorderTex(borderTex)
                    Bridge.UI.setText(row.nameTxt, Bridge.Util.colorText(nameCol, SYNERGY_SHORT_NAMES[sid] or sid))
                    Bridge.UI.setText(row.cntTxt, Bridge.Util.colorText(cntCol, string.format("%d/%d", cur, nextTarget)))
                    row.box.setVisible(true)
                end
            end
        end
    end

    if _frames.lobby and snap.phase == "hub" then
        local lb = _frames.lobby
        local isMulti = (snap.humanCount or 1) > 1
        local isLeader = (snap.pid == snap.leaderPid)
        for i = 1, #Balance.heroOrder do
            local hid = Balance.heroOrder[i]
            local btn = lb.heroBtns[hid]
            if btn then
                local sel = (snap.heroId == hid)
                btn.setActive(sel)
                btn.setText(sel and ("|cffffd24a▶ " .. lb.heroLabels[hid] .. "|r") or ("|cffcccccc" .. lb.heroLabels[hid] .. "|r"))
            end
        end
        local activeAiKey = snap.aiEnabled and snap.aiHeroId or "SOLO"
        for id, btn in pairs(lb.aiBtns) do
            btn.setVisible(not isMulti)
            if not isMulti then
                local sel = (id == activeAiKey)
                btn.setActive(sel)
                btn.setText(sel and ("|cffffd24a▶ " .. lb.aiLabels[id] .. "|r") or ("|cffcccccc" .. lb.aiLabels[id] .. "|r"))
            end
        end
        for d = 1, 4 do
            local btn = lb.diffBtns[d]
            if btn then
                local sel = (snap.difficulty == d)
                btn.setActive(sel)
                btn.setText(sel and ("|cffffd24a▶ " .. lb.diffLabels[d] .. "|r") or ("|cffcccccc" .. lb.diffLabels[d] .. "|r"))
            end
        end
        for sid, btn in pairs(lb.starterBtns or {}) do
            local sel = (sid == snap.starterSynergy)
            btn.setActive(sel)
            btn.setText(sel and ("|cffffd24a▶ " .. lb.starterLabels[sid] .. "|r") or ("|cffcccccc" .. lb.starterLabels[sid] .. "|r"))
        end
        if lb.readyBtn then
            lb.readyBtn.setVisible(isMulti)
            lb.readyBtn.setText(snap.isReady and "|cff4ade80已准备|r" or "准备就绪")
        end
        if lb.startBtn then
            if isMulti and not isLeader then
                lb.startBtn.setText("等待房主启程(P" .. tostring((snap.leaderPid or 0) + 1) .. ")")
                lb.startBtn.setActive(false)
            else
                lb.startBtn.setText("踏入碎渊高塔 (1F)")
                lb.startBtn.setActive(true)
            end
        end
        if isMulti then
            Bridge.UI.setRelPos(lb.startBtn.root, Bridge.UI.Anchor.BOTTOM, lb.panel.root, Bridge.UI.Anchor.BOTTOM, -0.059, 0.018)
            Bridge.UI.setRelPos(lb.talentBtn.root, Bridge.UI.Anchor.BOTTOM, lb.panel.root, Bridge.UI.Anchor.BOTTOM, 0.092, 0.018)
            if lb.metaBtn then
                Bridge.UI.setRelPos(lb.metaBtn.root, Bridge.UI.Anchor.BOTTOM, lb.panel.root, Bridge.UI.Anchor.BOTTOM, 0.210, 0.018)
            end
        else
            Bridge.UI.setRelPos(lb.startBtn.root, Bridge.UI.Anchor.BOTTOM, lb.panel.root, Bridge.UI.Anchor.BOTTOM, -0.120, 0.018)
            Bridge.UI.setRelPos(lb.talentBtn.root, Bridge.UI.Anchor.BOTTOM, lb.panel.root, Bridge.UI.Anchor.BOTTOM, 0.033, 0.018)
            if lb.metaBtn then
                Bridge.UI.setRelPos(lb.metaBtn.root, Bridge.UI.Anchor.BOTTOM, lb.panel.root, Bridge.UI.Anchor.BOTTOM, 0.153, 0.018)
            end
        end
        local hcfg = Balance.heroes[snap.heroId]
        local aiText = isMulti and "多人联机(无AI)"
            or (snap.aiEnabled and (Balance.heroes[snap.aiHeroId] and Balance.heroes[snap.aiHeroId].name or snap.aiHeroId) or "孤狼模式(无AI)")
        local dName = Balance.difficulties[snap.difficulty] and Balance.difficulties[snap.difficulty].name or "N1"
        local synName = (Content.synergies[snap.starterSynergy] and Content.synergies[snap.starterSynergy].name) or snap.starterSynergy
        local readyLine = isMulti
            and string.format("\n|cff99ffaa多人联机：%d 人 · 已准备 %d/%d  |  起手流派：%s|r",
                snap.humanCount, snap.readyCount or 0, snap.readyTotal or snap.humanCount, synName)
            or string.format("\n|cff99ffaa起手流派：%s  |  塔魂点数：%d|r",
                synName, (snap.metaRecord and snap.metaRecord.soulShards) or 0)
        Bridge.UI.setText(lb.summaryTxt,
            string.format("|cffffd24a主角：%s|r (%s)  |  伙伴：%s  |  难度：%s%s",
                snap.heroName, hcfg and hcfg.tag or "", aiText, dName, readyLine))
    end

    if _frames.skills then
        for i = 1, #snap.skillRows do
            local r = snap.skillRows[i]
            local rowUi = _frames.skills.rows[r.slot]
            if rowUi then
                Bridge.UI.setTexture(rowUi.ico, r.icon)
                if r.unlocked then
                    Bridge.UI.setText(rowUi.titleTxt,
                        string.format("|cffffd24a[%s] %s|r  |cff66ff88Lv.%d/%d|r  (伤害倍率 %d%%)",
                            r.slot:upper(), r.name, r.level, r.maxLevel, r.multPct))
                    Bridge.UI.setText(rowUi.subTxt, "|cffcccccc" .. (r.tip or "") .. "|r")
                else
                    Bridge.UI.setText(rowUi.titleTxt,
                        string.format("|cff999999[%s] %s  （Lv.%d 自动解锁）|r", r.slot:upper(), r.name, r.unlockLevel))
                    Bridge.UI.setText(rowUi.subTxt, "|cff777777" .. (r.tip or "") .. "|r")
                end
                local canUp = r.unlocked and r.level < r.maxLevel and snap.skillPoints > 0 and snap.heroLevel >= (r.reqHeroLevel or 1)
                if r.unlocked and r.level < r.maxLevel and snap.skillPoints > 0 then
                    rowUi.btn.setText(canUp and "升级 +1" or ("需Lv." .. tostring(r.reqHeroLevel or 1)))
                    rowUi.btn.setVisible(true)
                else
                    rowUi.btn.setVisible(false)
                end
            end
        end
    end

    if _frames.equip then
        Bridge.UI.setText(_frames.equip.sumTxt, "|cffffd24a当前装备总属性：|r" .. formatStatsLines(snap.equipTotal))
        for i = 1, #SpireEquip.SLOTS do
            local sl = SpireEquip.SLOTS[i]
            local card = _frames.equip.slotCards[sl]
            local def = SLOT_DEFAULTS[sl]
            local it = snap.equipSlots and snap.equipSlots[sl]
            if card then
                if it then
                    Bridge.UI.setTexture(card.ico, it.icon or def.icon)
                    card.box.setBorderTex(it.tier >= 4 and UiLayoutCfg.tex.borderGoldBright or UiLayoutCfg.tex.borderGold)
                    Bridge.UI.setText(card.nameTxt, string.format("|cff%s%s|r", it.color or "ffffff", it.name))
                    Bridge.UI.setText(card.tierTxt, string.format("|cffcccccc%s · %s阶 · 熔炼 %d 星尘|r", it.slotName, it.tierName, it.salvageValue or 0))
                    Bridge.UI.setText(card.statTxt, "|cff66ff88" .. formatStatsLines(it.stats) .. "|r")
                else
                    Bridge.UI.setTexture(card.ico, def.icon)
                    card.box.setBorderTex(UiLayoutCfg.tex.borderSlate)
                    Bridge.UI.setText(card.nameTxt, "|cffaaaaaa" .. def.name .. " · 空槽|r")
                    Bridge.UI.setText(card.tierTxt, "|cff777777待拾取|r")
                    Bridge.UI.setText(card.statTxt, "|cff888888" .. def.hint .. "|r")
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
                string.format("%s\n\n|cff99ffaa%s|r\n\n|cffaaaaaa点击或走入北侧 %d 号光柱进入|r",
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
                desc = (inv.relics[1].desc or "") .. "\n\n|cffffd24a价格：" .. inv.relics[1].price .. " 星尘|r",
                rarity = inv.relics[1].rarity or 2,
                icon = inv.relics[1].icon or [[common\icons\BTNCommonRubyRing.blp]],
            } or nil,
            inv.relics[2] and {
                title = (inv.relics[2].sold and "[已售] " or "") .. inv.relics[2].name,
                desc = (inv.relics[2].desc or "") .. "\n\n|cffffd24a价格：" .. inv.relics[2].price .. " 星尘|r",
                rarity = inv.relics[2].rarity or 2,
                icon = inv.relics[2].icon or [[common\icons\BTNCommonSunAmulet.blp]],
            } or nil,
            inv.equips[1] and {
                title = (inv.equips[1].sold and "[已售] " or "") .. inv.equips[1].item.name,
                desc = formatStatsLines(inv.equips[1].item.stats) .. "\n\n|cffffd24a价格：" .. inv.equips[1].price .. " 星尘|r",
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
        Bridge.UI.setText(_frames.talents.shardsTxt, string.format("|cffffd24a当前可用塔魂：%d|r", shards))
        for key, row in pairs(_frames.talents.rows) do
            local curLv = tonumber(rec[key]) or 0
            local maxLv = row.def.maxLv or 1
            local cost = MetaCfg:getTalentCost(key, curLv)
            Bridge.UI.setText(row.titleTxt, string.format("|cffffd24a%s|r  |cff66ff88Lv.%d/%d|r  (%s)",
                row.def.name, curLv, maxLv, row.def.perLvText or ""))
            Bridge.UI.setText(row.subTxt, "|cffcccccc" .. (row.def.desc or "") .. "|r")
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
                        and string.format("|cffffd166P%d (你)|r", r.pid + 1)
                        or string.format("|cfff5f2ebP%d|r", r.pid + 1))
                    local stateTag = downedMap[r.pid]
                        and string.format("|cfff87171倒地%d%%|r", downedMap[r.pid].pct)
                        or (r.alive and string.format("|cff4ade80%d%%|r", r.hpPct) or "|cff94a3b8阵亡|r")
                    Bridge.UI.setText(row.statTxt, stateTag)
                    Bridge.UI.setText(row.killTxt, "|cffc5d0e0" .. tostring(r.kills or 0) .. "|r")
                    Bridge.UI.setText(row.dmgTxt, "|cffffd166" .. UiKit.FormatNumber(r.damage or 0) .. "|r")
                    row.box.setVisible(not bc.state.collapsed)
                else
                    row.active = false
                    row.box.setVisible(false)
                end
            end
            if not bc.state.collapsed then
                local fLine = ""
                if #(snap.downedList or {}) > 0 then
                    fLine = "|cfff87171有队友倒地，靠近墓碑 2.5s 拉起！|r"
                elseif snap.draftWait then
                    fLine = "|cffffd166" .. tostring(snap.draftWait) .. "|r"
                else
                    fLine = string.format("|cff94a3b8本层 %.0fs  ·  队伤 %s/s|r", snap.roomElapsed or 0, UiKit.FormatNumber(totalDps))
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
        if showAmbient then
            syncRightColumnLayout()
            local qm = ROOM_QUEST_META[snap.roomKind] or ROOM_QUEST_META.combat
            Bridge.UI.setText(qc.badgeTxt, Bridge.Util.colorText(qm.color, qm.badge))
            Bridge.UI.setTexture(qc.rewIco, qm.rewardIcon)
            Bridge.UI.setText(qc.rewDesc, "|cfff5f2eb" .. qm.rewardText .. "|r")

            local objStr, progStr, ratio = "清剿当前区域敌人", "剩 " .. tostring(snap.aliveEnemies or 0), 0.5
            if snap.phase == "room_combat" then
                if snap.roomKind == "elite" then
                    local limit = math.max(1, snap.eliteBountyLimit or 35)
                    local rem = math.max(0, math.ceil(limit - (snap.roomElapsed or 0)))
                    objStr = string.format("%ds 内击杀精英首领", limit)
                    progStr = "|cfffb923c" .. tostring(rem) .. "s|r"
                    ratio = rem / limit
                elseif snap.roomKind == "elemental" then
                    local tgt = math.max(1, snap.elementalTarget or 6)
                    local cur = snap.elementalCount or 0
                    objStr = "触发元素共鸣反应"
                    progStr = string.format("|cff38bdf8%d / %d|r", cur, tgt)
                    ratio = cur / tgt
                elseif snap.roomKind == "survival" then
                    local dur = math.max(1, snap.survivalDuration or 45)
                    local rem = math.max(0, math.ceil(snap.survivalRemain or 0))
                    objStr = string.format("坚守并击杀 (%d/%d)", snap.survivalKills or 0, snap.survivalKillTarget or 0)
                    progStr = "|cff4ade80" .. tostring(rem) .. "s|r"
                    ratio = 1 - (rem / dur)
                elseif snap.roomKind == "gauntlet" then
                    local tot = math.max(1, snap.gauntletTotalWaves or 3)
                    local cur = math.max(1, snap.gauntletWave or 1)
                    objStr = "抵御连波增援清场"
                    progStr = string.format("|cfffb923c%d / %d 波|r", cur, tot)
                    ratio = cur / tot
                elseif snap.roomKind == "boss" or snap.roomKind == "miniboss" then
                    local pct = snap.bossHpPct or 0
                    objStr = "击败区域守关首领"
                    progStr = string.format("|cfff87171%d%%|r", pct)
                    ratio = pct / 100
                else
                    local alive = snap.aliveEnemies or 0
                    objStr = "清剿全部区域敌人"
                    progStr = "|cff4ade80剩 " .. tostring(alive) .. "|r"
                    ratio = alive == 0 and 1.0 or math.max(0.08, 1.0 - math.min(1.0, alive / 12.0))
                end
            elseif showPortals then
                objStr = "区域已清空 · 前往下一层"
                progStr = "|cff4ade80完成|r"
                ratio = 1.0
            else
                objStr = snap.roomModeLabel or "整备休整中"
                progStr = "|cffffd166进行中|r"
                ratio = 1.0
            end
            Bridge.UI.setText(qc.objTxt, "|cfff5f2eb" .. objStr .. "|r")
            Bridge.UI.setText(qc.progTxt, progStr)
            qc.bar.setFillTex(qm.barTex)
            qc.bar.setRatio(ratio)

            if showPortals then
                qc.state.actionMode = "portals"
                qc.actionBtn.setText(snap.allDraftsDone and "|cffffd166选门|r" or "待选")
                qc.actionBtn.setActive(true)
            elseif snap.hasActiveAI == true then
                qc.state.actionMode = "ai"
                qc.actionBtn.setText("AI:" .. (_tacticNames[snap.aiTactic] or "随行"):sub(1, 6))
                qc.actionBtn.setActive(false)
            else
                qc.state.actionMode = "equip"
                qc.actionBtn.setText("装备")
                qc.actionBtn.setActive(false)
            end
        end
    end

    if _frames.event and snap.currentEvent then
        local list = snap.currentEvent.choices or {}
        local count = math.min(#list, 3)
        for i = 1, count do
            local ev = list[i]
            local card = _frames.event.cards[i]
            card.setQuality(ev.pact and 4 or 3)
            card.setIcon(ev.pact and [[common\icons\BTNCommonShadowCloak.blp]] or [[common\icons\BTNCommonTreasureChest.blp]])
            card.setTexts(ev.title, ev.desc .. "\n\n|cffffd24a点击确认抉择|r")
        end
        layoutCards(_frames.event, count)
    end

    if _frames.result and snap.matchOutcome ~= nil then
        local isWin = (snap.matchOutcome == "victory") or (snap.victoryCleared == true)
        local dName = Balance.difficulties[snap.difficulty] and Balance.difficulties[snap.difficulty].name or "N1"
        local mvpPart = (snap.matchMvp and snap.matchMvp ~= "") and ("\n" .. snap.matchMvp) or ""
        Bridge.UI.setText(_frames.result.titleTxt,
            isWin and "|cffffd24a【凯旋登顶 · 碎渊征服】|r" or "|cffff5555【高塔陨落 · 挑战失败】|r")
        Bridge.UI.setText(_frames.result.bodyTxt, string.format(
            "英雄：%s  |  难度：%s  |  最高抵达：%dF\n本局获得塔魂：|cffffd24a+%d|r（已自动同步存档，可于塔魂天赋永久强化）%s\n6 秒后自动跳转原生战绩页面，也可点击下方按钮提前结束。",
            snap.heroName or "", dName, snap.maxReachedFloor or snap.floor or 0, snap.matchShards or 0, mvpPart))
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
        title = "碎渊高塔 · 局外成长档案",
        ruleText = "通关 15F 永久 +2 全属性（上限 50 次），并记录最高无尽层数与塔魂点数。",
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
            return string.format("第%d层 · 星尘 %d · %s", snap.floor, snap.stardust, snap.synergyText)
        end,
        getExtraBadge = function(pid)
            local snap = SpireUI.getSnapshot(pid)
            if not snap then return nil end
            local tok = snap.reviveTokens or 0
            return Bridge.Util.colorText(tok > 0 and "4ade80" or "f87171", "命数 " .. tostring(tok))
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
    -- 监听 L2 Draft 选卡事件：每人选完关闭各自弹窗；仅当全员都选完时才提示并由队长自动弹出选门 / 15F 凯旋抉择
    EventBus.on("ON_DRAFT_PICKED", function(ev)
        if not ev or ev.pid == nil then
            return
        end
        local player = Bridge.Player.get(ev.pid)
        if player and Bridge.Player.msg and ev.item then
            Bridge.Player.msg(player, "|cffffd24a[构筑]|r 已选择：" .. tostring(ev.item.title or ev.item.id), 3.0)
        end
        local snap = SpireUI.getSnapshot(ev.pid)
        local allDone = snap and snap.allDraftsDone == true
        local isLocal = (player == nil) or (type(Bridge.Player.isLocal) ~= "function") or Bridge.Player.isLocal(player)
        if isLocal and uiReady() then
            PanelDraft.close()
            if not allDone and player and Bridge.Player.msg then
                Bridge.Player.msg(player, "|cff99ffaa[构筑]|r 你已完成选牌，等待其余队友选完后开启下层选门。", 3.5)
            end
        end
        if allDone and snap then
            if (snap.humanCount or 1) > 1 then
                local leader = Bridge.Player.get(snap.leaderPid or 0)
                if leader and Bridge.Player.msg then
                    Bridge.Player.msg(leader, "|cff4ade80[全员就绪]|r 全体队友已完成三选一构筑，队长可选择下一层能量门！", 3.5)
                end
            end
            if uiReady() and localPid() == (snap.leaderPid or 0) then
                if snap.phase == "post_victory" then
                    UiPool.open("spire_victory")
                elseif snap.phase == "room_reward" and snap.portals and #snap.portals > 0 then
                    UiPool.open("spire_portals")
                end
            end
        end
        SpireUI.refresh()
    end, 10)

    EventBus.on("ON_DRAFT_REROLLED", function(ev)
        if not ev or ev.pid == nil or not uiReady() then
            return
        end
        local player = Bridge.Player.get(ev.pid)
        local isLocal = (player == nil) or (type(Bridge.Player.isLocal) ~= "function") or Bridge.Player.isLocal(player)
        if isLocal and type(ev.choices) == "table" and #ev.choices > 0 then
            PanelDraft.show(ev.pid, {
                title = ev.title or "碎渊高塔 · 三选一构筑",
                choices = ev.choices,
                canReroll = ev.canReroll == true,
            })
        end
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
        for _, mname in ipairs({ "spire_lobby", "spire_skills", "spire_equip", "spire_shop", "spire_event", "spire_portals", "spire_victory", "spire_talents", "meta" }) do
            UiPool.close(mname)
        end
        hideAllAmbientHud()
    end)

    if not uiReady() then
        return
    end

    UiPool.registerGroup("spire_modals", {
        "spire_lobby", "spire_skills", "spire_equip",
        "spire_shop", "spire_event", "spire_portals", "spire_victory", "spire_result", "spire_talents", "meta",
    })

    -- 先创建头顶血条与所有常驻 HUD（Z 序低于后续弹窗），再创建模态面板，最后初始化全局 Tooltip 置于最顶层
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
