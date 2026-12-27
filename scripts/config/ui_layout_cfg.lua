---UI 布局与视觉规格（对应「星夜与古金」半屏高可读设计）
---纯数据表：Design Tokens、品质/元素色、自定义 BLP 贴图、HUD 安全区坐标。
---坐标系：魔兽原生 UI（宽 0.80 × 高 0.60，左下角为原点）。

local UiLayoutCfg = {}

-- 是否启用全自定义界面（DzFrameHideInterface 隐藏原版底栏/顶栏 + 自绘全底栏 + 头顶自定义血条）
UiLayoutCfg.fullCustomHud = true

-- ===== Design Tokens（黑曜石底 + 曜金描边 + 高对比度字色）=====
UiLayoutCfg.colors = {
    panelBg    = "0D1823", -- 主面板黑曜底
    cardBg     = "192C3C", -- 次级卡片底
    hoverBg    = "2B4557", -- 悬浮高亮
    borderGold = "907A57", -- 主边框（曜金）
    divider    = "354A5C", -- 次级分隔线
    textMain   = "F9F1DD", -- 主文本（象牙白）
    textSub    = "BECFDA", -- 次级文本（高对比银蓝）
    danger     = "F18C7B", -- 警示红
    gold       = "F0D39B", -- 增益金
    ok         = "8CD5BC", -- 正向绿
    cyan       = "94CBE4", -- 冰青亮色
    purple     = "CBB2E5", -- 史诗紫
    orange     = "F2B58D", -- 橙色数值
}

-- 品质色（1普通/2优秀/3精良/4史诗/5传说/6暗金）
UiLayoutCfg.rarityColors = {
    [1] = "E2E8F0",
    [2] = "8CD5BC",
    [3] = "94CBE4",
    [4] = "CBB2E5",
    [5] = "EBC079",
    [6] = "F59286",
}

-- 元素色（火/冰/雷/水/光）
UiLayoutCfg.elementColors = {
    fire    = "FF6B4A",
    frost   = "5CE1E6",
    thunder = "CBB2E5",
    water   = "94CBE4",
    light   = "FFF3B0",
}

-- ===== 贴图资源（自定义 BLP1 贴图，登记于 map/table/imp.ini）=====
UiLayoutCfg.tex = {
    -- 填充渐变
    fillObsidian     = [[ui\fill_obsidian.blp]],
    fillObsidianHud  = [[ui\fill_obsidian_hud.blp]],
    consoleSocket    = [[ui\console_socket.blp]],
    consoleHeader    = [[ui\console_header.blp]],
    portraitMount    = [[ui\portrait_mount.blp]],
    statPanel        = [[ui\stat_panel.blp]],
    skyline          = [[ui\skyline.blp]],
    oracle           = [[ui\oracle.blp]],
    oracleHover      = [[ui\oracle_hover.blp]],
    fillHeader       = [[ui\fill_header.blp]],
    fillSlate        = [[ui\fill_slate.blp]],
    fillSlateHover   = [[ui\fill_slate_hover.blp]],
    fillInset        = [[ui\fill_inset.blp]],
    fillBtnGold      = [[ui\fill_btn_gold.blp]],
    fillBtnGreen     = [[ui\fill_btn_green.blp]],
    fillBtnRed       = [[ui\fill_btn_red.blp]],
    fillTabActive    = [[ui\fill_tab_active.blp]],
    fillScrim        = [[ui\fill_scrim.blp]],
    sunSweep         = [[ui\sun_sweep.blp]],
    tideSweep        = [[ui\tide_sweep.blp]],
    starTrail        = [[ui\star_trail.blp]],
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
-- 仅展示字使用静态 TTF 子集。下列字表同时供 docs/py/build_spire_type.py 与运行时回退判断使用。
-- w3x2lni 的 obj 模式按普通文件导入 TTF，保留 resource 前缀。
UiLayoutCfg.displayFont = [[resource\ui\spire_serif.ttf]]
UiLayoutCfg.displayGlyphs = [[
红月之主蕾咪夜蝠回廊绯影瞬身绯棘庭园加冕穿心夜宴血印月蚀首通解锁光柱伤害由提升至
绯契狐铃绡式神收网三响寄萤步赤绳百灯夜行千绾由至
第五精灵河琴里不灭之焰炮冠日轮弹道再爆燃熔芯灼烂歼鬼落震地三连
游龙踏光斩贯日息天降岁华双印回流护身合璧鳞补印每枚增伤提升至
冰丝蛛后织夜寒霜巫妖凛烬暗影魔蛛乘岁凌霄熠日炳星逐云惊霆斩妄开天腐毒护主崩坏照局长明局灯偶栖羽灯芯
碎渊高塔生存进化首发英雄同行伙伴试炼难度出征开启战斗准备就绪已等待房主单人独行组队成员塔魂天赋局外档案
斗神破军铁幕统帅霍克炽焰龙裔赤龙骑士逐风游侠希尔维娅青莲剑仙清玄星穹圣女露米娜深海蓝鲸大肥鱼岁华令尹今汐青溟剑主叶瞬光明心境踏影双飞回响命中获得额外剑势护盾强化映月照斩流光阵开天
暮翼鸦翎穿身切栖羽归剪留巢灯棋师弥萝控场芯子移杀生丸大妖之躯毒痕华爪光鞭天牙爆碎崩坏裂界脉领主渊潮魔蛛虚空煞灵余为沿途敌施加减速斜在后追倾路崩解末轮只名该烬翅烛蛾曜蚀
常规噩梦炼狱深渊融合血怒圣盾连矢意折射共振韶光印本体觉醒断岳甲心猎虚棱镜分流驻停淬全属性
狂战巨斧疾风刃泰坦重甲嗜血魔面秘法星杖迅影神靴兵装备金币遗物超越技能突破等级星穹祭坛永久跨局效成长对绩结算
选择一项强化三构筑阶杀伤害提高额外造成易龙形击回蓝增期间双暴率每次都召唤太虚剑上限翻倍同时射出道激流延长秒浮空自动落炼与生命技
星穹雷达快捷操作行囊技能指令进化被动队伍战报当前目标·，。（）
苍穹圣剑瑟蕾娅星辉天裁回枪断陨环痕每层叠决
渡雨使听澜伞阙集露剪回踏镜合流龙门双鲤接化倒影金珠]]
UiLayoutCfg.fonts = {
    brand   = 0.0270,
    title   = 0.0158,
    heading = 0.0132,
    body    = 0.0118,
    sub     = 0.0108,
    badge   = 0.0094,
}

-- 整备大厅。首发与搭档各两排，独行按钮独占最右一列。
UiLayoutCfg.lobby = {
    x = 0.400, y = 0.312, w = 0.688, h = 0.502,
    inset = 0.019, gap = 0.006, heroTop = 0.118, heroH = 0.045,
    aiTop = 0.247, aiH = 0.027, soloW = 0.068,
}

-- ===== HUD 安全区坐标（全自定义底栏 + 顶部信息区 + 英雄头顶血条）=====
UiLayoutCfg.hud = {
    -- 顶部波次词缀条（资源条下方）
    affixBar = { anchor = "TOP", x = 0.40, y = 0.568, w = 0.34, h = 0.032 },
    -- 随机事件横幅（词缀条下方，仅事件期间显示）
    eventBanner = { anchor = "TOP", x = 0.40, y = 0.526, w = 0.36, h = 0.042 },
    -- 待选天赋角标（最小化入口）
    talentBadge = { anchor = "TOP", x = 0.40, y = 0.480, w = 0.148, h = 0.030 },
    -- 左侧精简战术指令栏
    tacticsDock = { left = 0.006, top = 0.515, w = 0.162, fullH = 0.352, miniH = 0.026 },
    -- 左上角英雄快捷头像 + 系统图标入口条（全自定义模式替代原生左上角英雄条）
    topLeftBar = { left = 0.008, top = 0.592, w = 0.172, h = 0.042 },
    -- 《碎渊高塔》顶部居中状态胶囊条（无原生顶栏后上移至 y=0.592）
    spireTopBanner = { anchor = "TOP", x = 0.400, y = 0.592, w = 0.296, h = 0.030 },
    -- 《碎渊高塔》顶中下方折叠战报 / 选门提示挂件钮
    spireTopToggle = { anchor = "TOP", x = 0.400, y = 0.558, w = 0.092, h = 0.020 },
    spireBossNow = { anchor = "TOP", x = 0.500, y = 0.558, w = 0.096, h = 0.020 },
    -- 首领专属血条（首领存活时替代提前挑战/折叠按钮，常驻显示名字、血量与百分比）
    bossBar = { anchor = "TOP", x = 0.400, y = 0.556, w = 0.352, h = 0.046 },
    -- 《碎渊高塔》顶部右侧精简资源条（星尘 / 命数 / 等级与难度）
    spireResStrip = { right = 0.792, top = 0.592, w = 0.214, h = 0.026 },
    -- 右上角自绘战局情报卡（头像+分列对齐；弹窗开启时自动避让隐藏）
    battleCard = { right = 0.792, top = 0.564, w = 0.214, fullH = 0.172, miniH = 0.024 },
    -- 右中可折叠房间目标 / 悬赏任务卡（紧贴战报卡下方，底边 >= 0.282 留足右侧技能 Tooltip 空间）
    questCard = { right = 0.792, top = 0.386, w = 0.214, fullH = 0.104, miniH = 0.024 },
    -- 左侧窄条可折叠流派羁绊徽章列（悬停显示 2/4/6 阶共鸣）
    synergyDock = { left = 0.008, top = 0.540, w = 0.098, fullH = 0.162, miniH = 0.024 },
    -- 图标、等级和费用分列，右边缘保留原生命令提示区。
    relicBar = { left = 0.008, bottom = 0.155, w = 0.322, h = 0.038 },
    actionDock = { left = 0.334, bottom = 0.155, w = 0.182, h = 0.038 },
    -- 底部英雄状态栏上方 6 键系统功能横条（兼容旧模式）
    sysRibbon = { left = 0.194, bottom = 0.148, w = 0.320, h = 0.026 },
    -- 全自定义底部控制台 4 大区块（小地图 / 左工具栏 / 6格背包框 / 12格技能框）
    consoleMinimap = { left = 0.008, bottom = 0.006, w = 0.144, h = 0.144 },
    consoleLeftTools = { left = 0.156, bottom = 0.006, w = 0.088, h = 0.144 },
    consoleInventory = { left = 0.530, bottom = 0.006, w = 0.090, h = 0.144 },
    consoleCommand = { left = 0.624, bottom = 0.006, w = 0.168, h = 0.144 },
    -- 英雄头顶自定义血条配置（真实 bar_track 贴图根容器，无绿框、名字悬浮条上方）
    overheadBar = {
        enabled = true,
        w = 0.056,
        h = 0.0084,
        hpH = 0.0084,
        mpH = 0.0036,
        zOffset = 148,
        screenOx = 0.000,
        screenOy = 0.002,
        showName = true,
        showMp = true,
        showShield = true,
        showResist = false,
        hideNativeBar = true,
    },
    -- 自绘英雄状态栏（全自定义底部中央信息区 x: 0.248~0.526, y: 0.006~0.150）
    heroStatus = {
        dock = { left = 0.248, bottom = 0.006, w = 0.278, h = 0.144 },
        dockGap = 0.003,
        dockMinW = 0.220,
        hidePortrait = true,
        -- 独立浮动活跃 Buff/Debuff 带（位于左移后的遗物栏正上方，最多 16 槽：10 列 × 2 行）
        buffMax = 16,
        buffCols = 10,
        buffSize = 0.024,
        buffGap = 0.004,
        buffLeft = 0.156,
        buffBottom = 0.198,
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
