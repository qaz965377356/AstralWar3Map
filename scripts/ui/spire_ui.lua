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
local UiLayoutCfg = require "config.ui_layout_cfg"

local Draft = require "systems.draft_system"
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
    str = "力量",
    agi = "敏捷",
    int = "智力",
    spellAmp = "技伤%",
    crit = "暴击%",
    spd = "移速",
    aspd = "攻速%",
    cdr = "冷却%",
}
local STAT_ORDER = { "dmg", "hp", "armor", "str", "agi", "int", "spellAmp", "crit", "spd", "aspd", "cdr" }

local SLOT_DEFAULTS = {
    weapon  = { name = "武器位", icon = [[common\icons\BTNCommonLongsword.blp]],    hint = "提供基础攻击与主属性" },
    armor   = { name = "护甲位", icon = [[common\icons\BTNCommonPlateArmor.blp]],   hint = "提供最大生命与护甲" },
    trinket = { name = "饰品位", icon = [[common\icons\BTNCommonRubyRing.blp]],     hint = "提供技能增伤、主属性与暴击" },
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
            local lbl = STAT_LABELS[k] or k
            if lbl:sub(-1) == "%" then
                parts[#parts + 1] = string.format("%s +%g%%", lbl:sub(1, -2), v)
            else
                parts[#parts + 1] = string.format("%s +%g", lbl, v)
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
        heroLevel = sk and sk.level or 1,
        skillPoints = sk and sk.skillPoints or 0,
        dashCd = sk and (sk.dashCd or 0) or 0,
        skillRows = skillRows,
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

---构建顶部常驻 HUD（含智能上下文复开/选门按钮，随时可恢复被关闭的三选一/奇遇/黑市/大厅）
local function buildHud()
    local root = UiKit.CreateBox({
        name = "spire_hud_bar",
        parent = Bridge.UI.getGameUI(),
        w = 0.76,
        h = 0.046,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        fillAlpha = 238,
    })
    Bridge.UI.setAbsPos(root.root, Bridge.UI.Anchor.TOP, 0.40, 0.570)

    local infoTxt = Bridge.UI.createText(
        "spire_hud_txt", root.root, "碎渊高塔 · 备战中",
        UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, 0.365, 0.038
    )
    Bridge.UI.setRelPos(infoTxt, Bridge.UI.Anchor.LEFT, root.root, Bridge.UI.Anchor.LEFT, 0.008, 0)
    Bridge.UI.setIgnoreTrackEvents(infoTxt, true)

    local btnPortals = UiKit.CreateButton({
        name = "spire_btn_portals", parent = root.root, w = 0.058, h = 0.026,
        text = "选门", style = "green",
        onClick = function()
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
        end,
    })
    Bridge.UI.setRelPos(btnPortals.root, Bridge.UI.Anchor.RIGHT, root.root, Bridge.UI.Anchor.RIGHT, -0.323, 0)
    btnPortals.setVisible(false)

    local btnDash = UiKit.CreateButton({
        name = "spire_btn_dash", parent = root.root, w = 0.054, h = 0.026,
        text = "闪步[F]", style = "green",
        onClick = function() UiSync.request("spire_dash", "") end,
    })
    Bridge.UI.setRelPos(btnDash.root, Bridge.UI.Anchor.RIGHT, root.root, Bridge.UI.Anchor.RIGHT, -0.265, 0)

    local btnSkills = UiKit.CreateButton({
        name = "spire_btn_skills", parent = root.root, w = 0.052, h = 0.026,
        text = "技能", style = "gold",
        onClick = function() SpireUI.toggleModal("spire_skills") end,
    })
    Bridge.UI.setRelPos(btnSkills.root, Bridge.UI.Anchor.RIGHT, root.root, Bridge.UI.Anchor.RIGHT, -0.209, 0)

    local btnAI = UiKit.CreateButton({
        name = "spire_btn_ai", parent = root.root, w = 0.056, h = 0.026,
        text = "AI:随行", style = "slate",
        onClick = function()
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
        end,
    })
    Bridge.UI.setRelPos(btnAI.root, Bridge.UI.Anchor.RIGHT, root.root, Bridge.UI.Anchor.RIGHT, -0.149, 0)

    local btnEquip = UiKit.CreateButton({
        name = "spire_btn_equip", parent = root.root, w = 0.044, h = 0.026,
        text = "装备", style = "slate",
        onClick = function() SpireUI.toggleModal("spire_equip") end,
    })
    Bridge.UI.setRelPos(btnEquip.root, Bridge.UI.Anchor.RIGHT, root.root, Bridge.UI.Anchor.RIGHT, -0.101, 0)

    local btnTalents = UiKit.CreateButton({
        name = "spire_btn_talents", parent = root.root, w = 0.044, h = 0.026,
        text = "天赋", style = "gold",
        onClick = function() SpireUI.toggleModal("spire_talents") end,
    })
    Bridge.UI.setRelPos(btnTalents.root, Bridge.UI.Anchor.RIGHT, root.root, Bridge.UI.Anchor.RIGHT, -0.053, 0)

    local btnMeta = UiKit.CreateButton({
        name = "spire_btn_meta", parent = root.root, w = 0.044, h = 0.026,
        text = "档案", style = "slate",
        onClick = function() PanelMeta.toggle() end,
    })
    Bridge.UI.setRelPos(btnMeta.root, Bridge.UI.Anchor.RIGHT, root.root, Bridge.UI.Anchor.RIGHT, -0.005, 0)

    _frames.hud = {
        root = root.root, infoTxt = infoTxt,
        btnPortals = btnPortals, btnDash = btnDash, btnSkills = btnSkills,
        btnAI = btnAI, btnEquip = btnEquip, btnTalents = btnTalents,
    }
end

---构建塔底大厅面板（带头像图标的 7 英雄 + AI 搭档/孤狼 + N1~N4 难度 + 起手流派 + 准备/天赋）
local function buildLobby()
    local panel = UiKit.CreatePanel({
        name = "spire_lobby",
        w = 0.63,
        h = 0.425,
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
            w = 0.082, h = 0.040, text = hcfg.name, icon = hcfg.icon, iconSize = 0.018,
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
            0.014 + (i - 1) * 0.086, -0.060)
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
        { id = "SOLO", label = "孤狼(无AI)",  icon = [[common\icons\BTNCommonShadowCloak.blp]], aiEnabled = false },
    }
    local aiBtns, aiLabels = {}, {}
    for i = 1, #aiChoices do
        local c = aiChoices[i]
        aiLabels[c.id] = c.label
        local btn = UiKit.CreateButton({
            name = "spire_lobby_ai_" .. c.id, parent = panel.root,
            w = 0.072, h = 0.034, text = c.label, icon = c.icon, iconSize = 0.013,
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
            0.014 + (i - 1) * 0.0755, -0.126)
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
            0.028 + (d - 1) * 0.146, -0.184)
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
            0.022 + (i - 1) * 0.118, -0.232)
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
        w = 0.120, h = 0.038, text = "准备就绪", style = "green",
        onClick = function()
            local snap = SpireUI.getSnapshot(localPid())
            local nextVal = (snap and snap.isReady) and "0" or "1"
            UiSync.request("spire_lobby_cfg", "ready=" .. nextVal)
        end,
    })
    Bridge.UI.setRelPos(readyBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, -0.185, 0.018)

    local startBtn = UiKit.CreateButton({
        name = "spire_lobby_start", parent = panel.root,
        w = 0.185, h = 0.040, text = "踏入碎渊高塔 (1F)", style = "gold",
        onClick = function() UiSync.request("spire_start", "1") end,
    })
    Bridge.UI.setRelPos(startBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0.005, 0.018)

    local talentBtn = UiKit.CreateButton({
        name = "spire_lobby_talents", parent = panel.root,
        w = 0.125, h = 0.038, text = "塔魂天赋", style = "slate",
        onClick = function() SpireUI.toggleModal("spire_talents") end,
    })
    Bridge.UI.setRelPos(talentBtn.root, Bridge.UI.Anchor.BOTTOM, panel.root, Bridge.UI.Anchor.BOTTOM, 0.188, 0.018)

    UiPool.register("spire_lobby", panel.root, { layer = 2, group = "spire_modals", closable = false })
    _frames.lobby = {
        panel = panel,
        heroBtns = heroBtns, heroLabels = heroLabels,
        aiBtns = aiBtns, aiLabels = aiLabels,
        diffBtns = diffBtns, diffLabels = diffLabels,
        starterBtns = starterBtns, starterLabels = starterLabels,
        readyBtn = readyBtn, startBtn = startBtn, talentBtn = talentBtn,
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
        h = 0.34,
        title = "基础装备（4 格轻量数值面板 · 约占总战力 28%）",
        closable = true,
    })
    panel.onClose(function() UiPool.close("spire_equip") end)

    local sumBar = UiKit.CreateBox({
        name = "spire_eq_sumbox", parent = panel.root,
        w = 0.428, h = 0.034,
        borderTex = UiLayoutCfg.tex.borderGold,
        fillTex = UiLayoutCfg.tex.fillHeader,
    })
    Bridge.UI.setRelPos(sumBar.root, Bridge.UI.Anchor.TOP, panel.root, Bridge.UI.Anchor.TOP, 0, -0.044)
    local sumTxt = Bridge.UI.createText("spire_eq_sumtxt", sumBar.root, "装备总加成：暂无", UiLayoutCfg.fonts.sub, Bridge.UI.Align.CENTER, 0.41, 0.024)
    Bridge.UI.setRelPos(sumTxt, Bridge.UI.Anchor.CENTER, sumBar.root, Bridge.UI.Anchor.CENTER, 0, 0)
    Bridge.UI.setIgnoreTrackEvents(sumTxt, true)

    local slotCards = {}
    local positions = {
        weapon  = { x = 0.016, y = -0.088 },
        armor   = { x = 0.234, y = -0.088 },
        trinket = { x = 0.016, y = -0.194 },
        boots   = { x = 0.234, y = -0.194 },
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

        local tierTxt = Bridge.UI.createText("spire_eq_tier_" .. sl, box.root, "", UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, 0.144, 0.018)
        Bridge.UI.setRelPos(tierTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.060, -0.036)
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

---构建右上角可折叠队友战报监控卡（DPS / 血量 / 倒地救援进度）
local function buildBattleCard()
    local bc = UiLayoutCfg.hud.battleCard
    local box = UiKit.CreateBox({
        name = "spire_battle_card",
        parent = Bridge.UI.getGameUI(),
        w = bc.w,
        h = bc.fullH,
        borderTex = UiLayoutCfg.tex.borderSlate,
        fillTex = UiLayoutCfg.tex.fillObsidian,
        fillAlpha = 228,
    })
    Bridge.UI.setAbsPos(box.root, Bridge.UI.Anchor.TOP_RIGHT, bc.right, bc.top)

    local headTxt = Bridge.UI.createText(
        "spire_bc_head", box.root, "|cffffd24a队伍战报 · 实时输出|r",
        UiLayoutCfg.fonts.sub, Bridge.UI.Align.LEFT, bc.w - 0.042, 0.018
    )
    Bridge.UI.setRelPos(headTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.006, -0.004)
    Bridge.UI.setIgnoreTrackEvents(headTxt, true)

    local state = { collapsed = false }
    local rows = {}
    for i = 1, 4 do
        local rowTxt = Bridge.UI.createText(
            "spire_bc_r" .. i, box.root, "",
            UiLayoutCfg.fonts.badge, Bridge.UI.Align.LEFT, bc.w - 0.012, 0.032
        )
        Bridge.UI.setRelPos(rowTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT,
            0.006, -0.028 - (i - 1) * 0.036)
        Bridge.UI.setIgnoreTrackEvents(rowTxt, true)
        rows[i] = rowTxt
    end

    local footTxt = Bridge.UI.createText(
        "spire_bc_foot", box.root, "",
        UiLayoutCfg.fonts.badge, Bridge.UI.Align.LEFT, bc.w - 0.012, 0.030
    )
    Bridge.UI.setRelPos(footTxt, Bridge.UI.Anchor.TOP_LEFT, box.root, Bridge.UI.Anchor.TOP_LEFT, 0.006, -0.174)
    Bridge.UI.setIgnoreTrackEvents(footTxt, true)

    local btnToggle = nil
    btnToggle = UiKit.CreateButton({
        name = "spire_bc_toggle", parent = box.root, w = 0.026, h = 0.018,
        text = "收", style = "slate", fontSize = UiLayoutCfg.fonts.badge,
        onClick = function()
            state.collapsed = not state.collapsed
            box.setSize(bc.w, state.collapsed and bc.miniH or bc.fullH)
            btnToggle.setText(state.collapsed and "展" or "收")
            for i = 1, 4 do
                Bridge.UI.setVisible(rows[i], not state.collapsed)
            end
            Bridge.UI.setVisible(footTxt, not state.collapsed)
        end,
    })
    Bridge.UI.setRelPos(btnToggle.root, Bridge.UI.Anchor.TOP_RIGHT, box.root, Bridge.UI.Anchor.TOP_RIGHT, -0.004, -0.004)

    Bridge.UI.setVisible(box.root, false)
    _frames.battleCard = {
        box = box, headTxt = headTxt, rows = rows, footTxt = footTxt,
        btnToggle = btnToggle, state = state, cfg = bc,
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

---刷新所有可见面板与顶部 HUD
function SpireUI.refresh()
    local snap = SpireUI.getSnapshot(localPid())
    if not snap or not uiReady() then
        return snap
    end

    if _frames.hud then
        local floorText = snap.floor <= 0 and "塔底大厅"
            or (snap.floor <= 15 and ("第 " .. snap.floor .. "/15 层") or ("无尽第 " .. snap.floor .. " 层"))
        local extraTag = ""
        if snap.phase == "room_combat" then
            if snap.roomKind == "elite" then
                local rem = math.max(0, math.ceil((snap.eliteBountyLimit or 35) - (snap.roomElapsed or 0)))
                extraTag = " | 悬赏:" .. tostring(rem) .. "s"
            elseif snap.roomKind == "elemental" then
                extraTag = string.format(" | 反应:%d/%d", snap.elementalCount or 0, snap.elementalTarget or 6)
            elseif snap.roomKind == "survival" then
                extraTag = string.format(" | 生存:%ds 杀:%d/%d",
                    math.max(0, math.ceil(snap.survivalRemain or 0)),
                    snap.survivalKills or 0,
                    snap.survivalKillTarget or 0)
            elseif snap.roomKind == "gauntlet" then
                extraTag = string.format(" | 波次:%d/%d", snap.gauntletWave or 1, snap.gauntletTotalWaves or 3)
            elseif snap.roomKind == "boss" or snap.roomKind == "miniboss" then
                extraTag = string.format(" | 首领HP:%d%%", snap.bossHpPct or 0)
            elseif snap.roomKind == "combat" then
                extraTag = " | 全清"
            end
        end
        if snap.draftWait then
            extraTag = extraTag .. " | " .. snap.draftWait
        elseif snap.phase == "room_event" and snap.localEventDone and not snap.eventDone then
            extraTag = extraTag .. " | 等待队友奇遇"
        end
        local line = string.format("%s · %s | 剩怪:%d%s | 星尘:%d | Lv.%d(点:%d)\n%s",
            floorText, snap.roomLabel, snap.aliveEnemies, extraTag, snap.stardust, snap.heroLevel, snap.skillPoints, snap.synergyText)
        Bridge.UI.setText(_frames.hud.infoTxt, line)
        if _frames.hud.btnDash then
            local onCd = (snap.dashCd or 0) > 0.05
            _frames.hud.btnDash.setText(onCd and string.format("闪 %.1fs", snap.dashCd) or "闪步[F]")
            _frames.hud.btnDash.setActive(not onCd)
        end
        _frames.hud.btnSkills.setText(snap.skillPoints > 0 and ("加点(" .. snap.skillPoints .. ")") or "技能")
        _frames.hud.btnAI.setVisible(snap.hasActiveAI == true)
        _frames.hud.btnAI.setText("AI:" .. (_tacticNames[snap.aiTactic] or "随行"))
        local bp = _frames.hud.btnPortals
        if snap.hasLocalPendingDraft then
            bp.setVisible(true)
            bp.setText("|cffffd24a三选一!|r")
            bp.setActive(true)
        elseif snap.phase == "hub" then
            bp.setVisible(not UiPool.isVisible("spire_lobby"))
            bp.setText("返回大厅")
            bp.setActive(true)
        elseif snap.phase == "room_event" and not snap.localEventDone then
            bp.setVisible(true)
            bp.setText("|cffffd24a奇遇!|r")
            bp.setActive(true)
        elseif snap.phase == "post_victory" then
            bp.setVisible(true)
            bp.setText(snap.allDraftsDone and "|cffffd24a凯旋!|r" or string.format("待选(%d)", snap.pendingDraftCount or 1))
            bp.setActive(snap.allDraftsDone == true)
        elseif snap.phase == "room_shop" then
            bp.setVisible(true)
            bp.setText(UiPool.isVisible("spire_shop") and "选门" or "|cff4ade80黑市|r")
            bp.setActive(true)
        elseif (snap.phase == "room_reward" or (snap.phase == "room_event" and snap.eventDone))
            and snap.portals and #snap.portals > 0 then
            bp.setVisible(true)
            bp.setText(snap.allDraftsDone and "选门" or string.format("待选(%d)", snap.pendingDraftCount or 1))
            bp.setActive(snap.allDraftsDone == true)
        else
            bp.setVisible(false)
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
        local hcfg = Balance.heroes[snap.heroId]
        local aiText = isMulti and "多人联机(无AI)"
            or (snap.aiEnabled and (Balance.heroes[snap.aiHeroId] and Balance.heroes[snap.aiHeroId].name or snap.aiHeroId) or "孤狼模式(无AI)")
        local dName = Balance.difficulties[snap.difficulty] and Balance.difficulties[snap.difficulty].name or "N1"
        local synName = (Content.synergies[snap.starterSynergy] and Content.synergies[snap.starterSynergy].name) or snap.starterSynergy
        local readyLine = (snap.humanCount or 1) > 1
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
        local showBc = snap.floor > 0
        Bridge.UI.setVisible(bc.box.root, showBc)
        if showBc then
            local lb = snap.leaderboard or {}
            local downedMap = {}
            for _, d in ipairs(snap.downedList or {}) do
                downedMap[d.pid] = d
            end
            for i = 1, 4 do
                local r = lb[i]
                if r and not bc.state.collapsed then
                    local stateTag = downedMap[r.pid]
                        and string.format("|cffff6666倒地%d%%|r", downedMap[r.pid].pct)
                        or (r.alive and string.format("|cff4ade80HP:%d%%|r", r.hpPct) or "|cff999999阵亡|r")
                    Bridge.UI.setText(bc.rows[i], string.format(
                        "|cffffd24a[P%d]|r 伤:%d (%d/s)\n%s  杀:%d  救:%d",
                        r.pid + 1, r.damage, r.dps, stateTag, r.kills, r.rescues))
                    Bridge.UI.setVisible(bc.rows[i], true)
                else
                    Bridge.UI.setVisible(bc.rows[i], false)
                end
            end
            if not bc.state.collapsed then
                local fLine = ""
                if #(snap.downedList or {}) > 0 then
                    fLine = "|cffff6666有队友倒地，靠近墓碑 2.5s 拉起！|r"
                else
                    fLine = snap.draftWait or string.format("|cffaaaaaa本层用时 %.0fs|r", snap.roomElapsed or 0)
                end
                Bridge.UI.setText(bc.footTxt, fLine)
                Bridge.UI.setVisible(bc.footTxt, true)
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
        if _frames.battleCard then
            Bridge.UI.setVisible(_frames.battleCard.box.root, false)
        end
    end)

    if not uiReady() then
        return
    end

    UiPool.registerGroup("spire_modals", {
        "spire_lobby", "spire_skills", "spire_equip",
        "spire_shop", "spire_event", "spire_portals", "spire_victory", "spire_result", "spire_talents", "meta",
    })
    PanelHeroStatus.init()
    PanelMeta.init()
    PanelDraft.init()
    buildHud()
    buildLobby()
    buildSkillPanel()
    buildEquipPanel()
    buildBattleCard()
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
    local _restoringLobby = false
    UiPool.onModalStateChanged(function(isOpen)
        if isOpen or _restoringLobby or Match.isOver() then
            return
        end
        local st = _modeRef and _modeRef.getState and _modeRef.getState() or nil
        local phase = _modeRef and _modeRef.procedure and _modeRef.procedure:current() or nil
        if st and (st.floor or 0) == 0 and phase == "hub" then
            _restoringLobby = true
            UiPool.open("spire_lobby")
            SpireUI.refresh()
            _restoringLobby = false
        end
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
