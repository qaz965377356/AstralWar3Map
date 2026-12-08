---UI 布局与视觉规格（对应「曜金黑曜 Sunlit Obsidian」半屏高可读设计）
---纯数据表：Design Tokens、品质/元素色、自定义无损 BLP 贴图、HUD 安全区坐标。
---坐标系：魔兽原生 UI（宽 0.80 × 高 0.60，左下角为原点）。

local UiLayoutCfg = {}

-- ===== Design Tokens（黑曜石底 + 曜金描边 + 高对比度字色）=====
UiLayoutCfg.colors = {
    panelBg    = "0C1018", -- 主面板黑曜底
    cardBg     = "171E2D", -- 次级卡片底
    hoverBg    = "243047", -- 悬浮高亮
    borderGold = "B5924D", -- 主边框（曜金）
    divider    = "2E3950", -- 次级分隔线
    textMain   = "F5F2EB", -- 主文本（象牙白）
    textSub    = "C5D0E0", -- 次级文本（高对比银蓝）
    danger     = "F87171", -- 警示红
    gold       = "FFD166", -- 增益金
    ok         = "4ADE80", -- 正向绿
    cyan       = "38BDF8", -- 冰青亮色
    purple     = "C084FC", -- 史诗紫
    orange     = "FB923C", -- 橙色数值
}

-- 品质色（1普通/2优秀/3精良/4史诗/5传说/6暗金）
UiLayoutCfg.rarityColors = {
    [1] = "E2E8F0",
    [2] = "4ADE80",
    [3] = "38BDF8",
    [4] = "C084FC",
    [5] = "F59E0B",
    [6] = "EF4444",
}

-- 元素色（火/冰/雷/水/光）
UiLayoutCfg.elementColors = {
    fire    = "FF6B4A",
    frost   = "5CE1E6",
    thunder = "C084FC",
    water   = "38BDF8",
    light   = "FFF3B0",
}

-- ===== 贴图资源（26 张自定义 BLP1 无损贴图，登记于 map/table/imp.ini）=====
UiLayoutCfg.tex = {
    -- 填充渐变
    fillObsidian     = [[ui\fill_obsidian.blp]],
    fillObsidianHud  = [[ui\fill_obsidian_hud.blp]],
    fillHeader       = [[ui\fill_header.blp]],
    fillSlate        = [[ui\fill_slate.blp]],
    fillSlateHover   = [[ui\fill_slate_hover.blp]],
    fillInset        = [[ui\fill_inset.blp]],
    fillBtnGold      = [[ui\fill_btn_gold.blp]],
    fillBtnGreen     = [[ui\fill_btn_green.blp]],
    fillBtnRed       = [[ui\fill_btn_red.blp]],
    fillTabActive    = [[ui\fill_tab_active.blp]],
    fillScrim        = [[ui\fill_scrim.blp]],
    -- 语义进度条
    barTrack         = [[ui\bar_track.blp]],
    barHp            = [[ui\bar_hp.blp]],
    barMp            = [[ui\bar_mp.blp]],
    barGold          = [[ui\bar_gold.blp]],
    barFlame         = [[ui\bar_flame.blp]],
    -- 边框与品质光带
    borderGold       = [[ui\border_gold.blp]],
    borderGoldBright = [[ui\border_gold_bright.blp]],
    borderSlate      = [[ui\border_slate.blp]],
    borderDim        = [[ui\border_dim.blp]],
    accentWhite      = [[ui\accent_white.blp]],
    accentGreen      = [[ui\accent_green.blp]],
    accentBlue       = [[ui\accent_blue.blp]],
    accentPurple     = [[ui\accent_purple.blp]],
    accentOrange     = [[ui\accent_orange.blp]],
    accentRed        = [[ui\accent_red.blp]],
    -- 兼容别名（避免旧代码引用空值）
    darkBg           = [[ui\fill_inset.blp]],
    cardTex          = [[ui\fill_slate.blp]],
    panelTex         = [[ui\fill_obsidian.blp]],
    tipTex           = [[ui\fill_obsidian.blp]],
    goldBar          = [[ui\bar_gold.blp]],
}

-- 品质光带贴图映射（1~6 阶）
UiLayoutCfg.rarityTex = {
    [1] = [[ui\accent_white.blp]],
    [2] = [[ui\accent_green.blp]],
    [3] = [[ui\accent_blue.blp]],
    [4] = [[ui\accent_purple.blp]],
    [5] = [[ui\accent_orange.blp]],
    [6] = [[ui\accent_red.blp]],
}

-- ===== 半屏清晰度字号阶梯（0.80×0.60 坐标）=====
UiLayoutCfg.fonts = {
    title   = 0.0158,
    heading = 0.0132,
    body    = 0.0118,
    sub     = 0.0108,
    badge   = 0.0094,
}

-- ===== HUD 安全区坐标（严格避让原版顶条/小地图/背包与技能栏）=====
UiLayoutCfg.hud = {
    -- 顶部波次词缀条（资源条下方）
    affixBar = { anchor = "TOP", x = 0.40, y = 0.568, w = 0.34, h = 0.032 },
    -- 随机事件横幅（词缀条下方，仅事件期间显示）
    eventBanner = { anchor = "TOP", x = 0.40, y = 0.526, w = 0.36, h = 0.042 },
    -- 待选天赋角标（最小化入口）
    talentBadge = { anchor = "TOP", x = 0.40, y = 0.480, w = 0.148, h = 0.030 },
    -- 左侧精简战术指令栏
    tacticsDock = { left = 0.006, top = 0.515, w = 0.162, fullH = 0.352, miniH = 0.026 },
    -- 《碎渊高塔》顶部居中状态胶囊条（替代宽顶栏，避让原生顶条 y=0.576）
    spireTopBanner = { anchor = "TOP", x = 0.400, y = 0.572, w = 0.284, h = 0.030 },
    -- 《碎渊高塔》顶中下方折叠战报 / 选门提示挂件钮
    spireTopToggle = { anchor = "TOP", x = 0.400, y = 0.539, w = 0.092, h = 0.020 },
    -- 《碎渊高塔》顶部右侧精简资源条（星尘 / 命数 / 等级与难度）
    spireResStrip = { right = 0.794, top = 0.572, w = 0.214, h = 0.026 },
    -- 右上角自绘战局情报卡（头像+分列对齐；弹窗开启时自动避让隐藏）
    battleCard = { right = 0.794, top = 0.540, w = 0.214, fullH = 0.172, miniH = 0.024 },
    -- 右中可折叠房间目标 / 悬赏任务卡（紧贴战报卡下方，战报折叠时自动上移）
    questCard = { right = 0.794, top = 0.362, w = 0.214, fullH = 0.116, miniH = 0.024 },
    -- 左侧窄条可折叠流派羁绊徽章列（悬停显示 2/4/6 阶共鸣）
    synergyDock = { left = 0.006, top = 0.486, w = 0.096, fullH = 0.162, miniH = 0.024 },
    -- 底栏上方左侧 6 格悬浮遗物栏（品质边框 + 层数 + 悬停 Tooltip）
    relicBar = { left = 0.196, bottom = 0.149, w = 0.190, h = 0.032 },
    -- 底栏上方右侧 5 键快捷功能带（避让原生 6 格背包顶 0.146 与 12 格技能栏左 0.604）
    actionDock = { left = 0.390, bottom = 0.149, w = 0.210, h = 0.032 },
    -- 底部英雄状态栏上方 6 键系统功能横条（兼容旧模式）
    sysRibbon = { left = 0.194, bottom = 0.148, w = 0.320, h = 0.026 },
    -- 自绘英雄状态栏（100% 铺满原版底部信息槽 x: 0.196~0.510, y: 0.000~0.145）
    heroStatus = {
        dock = { left = 0.196, bottom = 0.000, w = 0.314, h = 0.145 },
        dockGap = 0.003,
        dockMinW = 0.220,
        hidePortrait = true,
        -- 独立浮动活跃 Buff/Debuff 带（位于悬浮遗物栏正上方，最多 16 槽：10 列 × 2 行）
        buffMax = 16,
        buffCols = 10,
        buffSize = 0.024,
        buffGap = 0.004,
        buffBottom = 0.186,
        -- 显示自绘栏时按名称隐藏的原生 SimpleFrame（退出/隐藏时全部恢复）
        hideNames = {
            "SimpleNameValue", "SimpleClassValue",
            "SimpleHeroLevelBar", "SimpleHpBarConsole", "SimpleManaBarConsole",
            "SimpleInfoPanelIconDamage", "SimpleInfoPanelIconArmor",
            "SimpleInfoPanelIconHero", "SimpleInfoPanelIconRank", "SimpleInfoPanelIconAlly",
            "SimpleInfoPanelIconFood", "SimpleInfoPanelIconGold",
            "SimpleInfoPanelUnitDetail",
        },
        keepPatterns = { "Inventory", "ItemSlot", "ItemBar", "ItemButton" },
    },
    -- 居中挑战弹窗（与装备/军团/商店同组互斥；容纳全部 6 项挑战 + 阶位切换 + 自动传送）
    challengePanel = { anchor = "CENTER", x = 0.40, y = 0.355, w = 0.560, h = 0.418 },
}

-- ===== 刷新纪律 =====
UiLayoutCfg.refresh = {
    throttle = 0.15,
    board    = 0.25,
}

return UiLayoutCfg
