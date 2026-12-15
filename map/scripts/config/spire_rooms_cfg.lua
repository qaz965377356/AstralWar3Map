---《碎渊高塔 / Astral Spire》12 房间坐标、怪物池、精英词缀与奇遇事件配置
---所有房间坐标与 docs/terrain/blueprint_astral_spire.json 严格一致。
local Rooms = {}

local function makeRoom(id, label, act, kind, cx, cy, hx, hy)
    return {
        id = id,
        label = label,
        act = act,
        kind = kind,
        cx = cx,
        cy = cy,
        hx = hx,
        hy = hy,
        heroSpawn = { x = cx, y = cy - 640 },
        aiSpawn = { x = cx + 160, y = cy - 600 },
        cameraBounds = {
            minX = cx - hx + 96,
            minY = cy - hy + 96,
            maxX = cx + hx - 96,
            maxY = cy + hy - 96,
        },
        portals = {
            { x = cx - 420, y = cy + 680 },
            { x = cx,       y = cy + 680 },
            { x = cx + 420, y = cy + 680 },
        },
        enemySpawns = {
            { x = cx - 520, y = cy + 320 },
            { x = cx,       y = cy + 380 },
            { x = cx + 520, y = cy + 320 },
            { x = cx - 480, y = cy - 60  },
            { x = cx + 480, y = cy - 60  },
        },
    }
end

Rooms.byId = {
    arena_main = {
        id = "arena_main",
        label = "星穹生存古庭 · 无限刷潮战场",
        act = 1,
        kind = "survival_arena",
        cx = 0,
        cy = 0,
        hx = 2688,
        hy = 2688,
        heroSpawn = { x = 0, y = -220 },
        aiSpawn = { x = 180, y = -220 },
        -- 镜头可以越过外墙，闪步、突进仍仅使用下方的战场边界。
        cameraDistance = 2380,
        cameraBounds = { minX = -3072, minY = -3200, maxX = 3072, maxY = 3072 },
        combatBounds = {
            minX = -2560,
            minY = -2560,
            maxX = 2560,
            maxY = 2560,
        },
        diagonalProps = { 960, 1240, 2448 },
        courtArt = true, -- 星盘、四泉镶嵌与外沿遗迹
        -- 由出生点两侧出发，分别沿西北、东南两翼游走，给四泉留出交互空间。
        visitors = {
            { id = "nDoe", facing = 146, pause = 2, route = {
                {-560, -40}, {-1120, 320}, {-1680, 80}, {-1510, 740},
                {-700, 1600}, {-160, 1650}, {-380, 860}, {-780, 540},
            } },
            { id = "nFox", facing = 330, pause = 3, route = {
                {560, -360}, {1040, -640}, {1640, -160}, {1560, -820},
                {760, -1500}, {140, -1650}, {340, -980}, {760, -760},
            } },
        },
        fountainUnit = "nFtn",
        fountainTravelCooldown = 20,
        fountains = {
            { id = "north", label = "北境星辉圣泉", x = 0,     y = 2048 },
            { id = "south", label = "南境星辉圣泉", x = 0,     y = -2048 },
            { id = "east",  label = "东境星辉圣泉", x = 2048,  y = 0 },
            { id = "west",  label = "西境星辉圣泉", x = -2048, y = 0 },
        },
        portals = {},
        enemySpawns = {
            { x = 0,     y = 2300 },
            { x = 1620,  y = 1620 },
            { x = 2300,  y = 0 },
            { x = 1620,  y = -1620 },
            { x = 0,     y = -2300 },
            { x = -1620, y = -1620 },
            { x = -2300, y = 0 },
            { x = -1620, y = 1620 },
        },
    },
    hub_hall       = makeRoom("hub_hall",       "塔底大厅",       0, "hub",    -4352, -3968, 1024, 1152),
    act1_courtyard = makeRoom("act1_courtyard", "第一幕·古庭石阵", 1, "combat", -4352,  3968, 1024, 1024),
    act1_bridge    = makeRoom("act1_bridge",    "第一幕·断桥水渠", 1, "combat", -1450,  3968, 1024, 1024),
    act2_gallery   = makeRoom("act2_gallery",   "第二幕·白玉回廊", 2, "combat",  1450,  3968, 1024, 1024),
    act2_octagon   = makeRoom("act2_octagon",   "第二幕·圣坛八角台", 2, "combat", 4352,  3968, 1024, 1024),
    act3_obsidian  = makeRoom("act3_obsidian",  "第三幕·黑曜祭坛", 3, "combat", -4352,     0, 1024, 1024),
    act3_fourgates = makeRoom("act3_fourgates", "第三幕·炼狱四门", 3, "combat", -1450,     0, 1024, 1024),
    shop_camp      = makeRoom("shop_camp",      "黑市营地",       0, "shop",    1450,     0, 1024, 1024),
    event_sanctum  = makeRoom("event_sanctum",  "虚空秘室",       0, "event",   4352,     0, 1024, 1024),
    boss_act1      = makeRoom("boss_act1",      "5F · 骸骨墓室",  1, "boss",   -1450, -3968, 1088, 1152),
    boss_act2      = makeRoom("boss_act2",      "10F · 极寒玉殿", 2, "boss",    1450, -3968, 1088, 1152),
    boss_act3      = makeRoom("boss_act3",      "15F · 深渊王座", 3, "boss",    4352, -3968, 1088, 1152),
}

Rooms.combatByAct = {
    [1] = { "act1_courtyard", "act1_bridge" },
    [2] = { "act2_gallery", "act2_octagon" },
    [3] = { "act3_obsidian", "act3_fourgates" },
}

Rooms.bossByAct = {
    [1] = "boss_act1",
    [2] = "boss_act2",
    [3] = "boss_act3",
}

---三幕怪物物编池（全部采用主动进攻且非魔免的陆地怪物，禁 ugrm 石像形态、纯空军与 ninf 魔免地狱火）
Rooms.mobPoolsByAct = {
    [1] = { "ugho", "uske", "ucry", "nwlt", "nspb", "nska", "nogr", "nWeb" },
    [2] = { "uabo", "ucry", "nsqt", "nwlt", "unec", "nsko", "nska" },
    [3] = { "nfgb", "nfel", "unec", "nsko", "uabo", "ndrf", "ucry" },
}

-- 同一怪物跨幕保持相同行为。远程沿用物编射程，轻骑抢位，重卫慢速压线。
Rooms.mobRoles = {
    nwlt = "hunter", nspb = "hunter", nWeb = "hunter", nfel = "hunter", ndrf = "hunter",
    nogr = "guard", nsqt = "guard", uabo = "guard",
    ucry = "ranged", nska = "ranged", unec = "ranged",
}
Rooms.mobProfiles = {
    hunter = { hp = 0.72, atk = 0.90, speed = 386, scale = 0.92 },
    guard  = { hp = 1.50, atk = 1.18, speed = 222, scale = 1.12 },
    ranged = { hp = 0.82, atk = 1.08, speed = 250, scale = 1.00 },
    melee  = { hp = 1.00, atk = 1.00, speed = 295, scale = 1.00 },
}

---精英词缀池
Rooms.eliteAffixes = {
    { key = "furious",       name = "狂暴",   atkMult = 1.25, color = "ff4444" },
    { key = "swift",         name = "迅捷",   spdBonus = 55,  color = "66ddff" },
    { key = "tough",         name = "坚韧",   hpMult = 1.28,  armorBonus = 4, color = "ffcc44" },
    { key = "elementshield", name = "元素盾", shieldPct = 0.25, color = "5ce1e6" },
    { key = "thorns",        name = "雷棘",   color = "ff8a5c" },
    { key = "regenaura",     name = "再生",   regenPct = 0.02, color = "66ff88" },
    { key = "berserker",     name = "疾怒",   atkMult = 1.18, spdBonus = 42, color = "ff8263" },
    { key = "bulwark",       name = "魔铠",   hpMult = 1.15, magBonus = 22, color = "b39cff" },
}

---三大特色精英怪原型（与词缀叠加，赋予鲜明可交互战斗机制）
Rooms.eliteArchetypeOrder = {
    "ghoul_leaper", "spider_webber", "abom_cleaver",
    "necro_archmage", "demon_hellguard", "demon_doomcaller",
}
Rooms.elitePoolsByAct = {
    [1] = { "ghoul_leaper", "spider_webber", "abom_cleaver" },
    [2] = { "necro_archmage", "spider_webber", "abom_cleaver", "ghoul_leaper" },
    [3] = { "abom_cleaver", "demon_hellguard", "demon_doomcaller", "necro_archmage" },
}
Rooms.eliteArchetypes = {
    ghoul_leaper = {
        id = "ghoul_leaper",
        unitType = "ugho",
        name = "狂噬食尸鬼",
        skillTag = "扫尾跃袭",
        scale = 1.32,
        tint = { 255, 115, 115, 255 },
        color = "ff6655",
        cooldown = 5.0,
        initialCd = 2.5,
        windup = 0.45,
        flightDur = 0.40,
        range = 820,
        radius = 165,
        dmgMult = 1.45,
        stunDur = 1.2,
    },
    spider_webber = {
        id = "spider_webber",
        unitType = "ucry",
        name = "冥网魔蛛",
        skillTag = "蛛网束缚",
        scale = 1.30,
        tint = { 165, 255, 175, 255 },
        color = "66ff99",
        cooldown = 7.5,
        initialCd = 3.5,
        windup = 0.40,
        range = 880,
        speed = 760,
        maxDist = 900,
        radius = 95,
        dmgMult = 0.95,
        webDur = 3.0,
    },
    abom_cleaver = {
        id = "abom_cleaver",
        unitType = "uabo",
        name = "屠戮憎恶",
        skillTag = "举刀重斩",
        scale = 1.38,
        tint = { 255, 130, 100, 255 },
        color = "ff4433",
        cooldown = 8.5,
        initialCd = 4.0,
        windup = 1.5,
        range = 520,
        forwardOffset = 110,
        radius = 255,
        dmgMult = 2.15,
        bleedDur = 5.0,
        bleedInterval = 1.0,
        bleedHpPct = 0.035,
    },
    necro_archmage = {
        id = "necro_archmage",
        unitType = "unec",
        name = "死灵大法师",
        skillTag = "亡魂召阵",
        scale = 1.32,
        tint = { 210, 145, 255, 255 },
        color = "aa66ff",
        stripAbilities = { "Arai", "Auhf", "Acri" },
        cooldown = 6.2,
        initialCd = 2.8,
        windup = 1.0,
        range = 760,
        summonUnitType = "uske",
        summonCount = 2,
        summonHpMult = 0.24,
        summonLifetime = 12.0,
        zoneRadius = 210,
        zoneTicks = 4,
        zoneInterval = 0.75,
        zoneDmgMult = 0.55,
        slowDur = 2.5,
        slowAmt = 90,
    },
    demon_hellguard = {
        id = "demon_hellguard",
        unitType = "nfgb",
        name = "炼狱魔卫",
        skillTag = "三连狱爆",
        scale = 1.38,
        tint = { 255, 110, 75, 255 },
        color = "ff5533",
        cooldown = 5.4,
        initialCd = 2.6,
        windup = 0.9,
        range = 720,
        slamCount = 3,
        slamInterval = 0.45,
        slamRadius = 175,
        dmgMult = 1.15,
        burnSlowDur = 2.0,
        burnSlowAmt = 80,
    },
    demon_doomcaller = {
        id = "demon_doomcaller",
        unitType = "nbal",
        name = "末日灾厄",
        skillTag = "末日厄弹",
        scale = 1.35,
        tint = { 255, 85, 130, 255 },
        color = "ff2266",
        stripAbilities = { "ANrc", "ACrn", "ACcr", "ACds" },
        cooldown = 5.8,
        initialCd = 2.8,
        windup = 0.85,
        range = 860,
        volleyCount = 3,
        spreadRad = 0.30,
        speed = 760,
        radius = 75,
        maxDist = 900,
        dmgMult = 1.10,
        curseDur = 3.0,
        curseVulnPct = 0.18,
    },
}

---战斗房间交互奇观机制池（按楼层轮换，每房赋予鲜明走位/目标/收益交互！）
Rooms.roomMechanics = {
    {
        id = "mana_fountain",
        name = "星能泉涌阵",
        color = "5ce1e6",
        desc = "战场中央降下蓝色星阵：英雄站入阵内每秒回蓝 +8% 并加速全技能冷却 0.35s！",
    },
    {
        id = "power_orb",
        name = "星辉狂潮",
        color = "ffd24a",
        desc = "每 7.5 秒刷新星辉增幅光柱：抢先拾取获 6 秒【全伤 +28% · 移速 +45】并震退周身敌群！",
    },
    {
        id = "sky_lightning",
        name = "天穹雷暴",
        color = "c066ff",
        desc = "每 6 秒落下双红圈落雷（敌我通吃！）：走位躲避并把精英引入雷区借刀杀人！",
    },
    {
        id = "shield_pylon",
        name = "深渊护佑水晶",
        color = "ff6b6b",
        desc = "场上出现敌方护佑水晶（存活时敌方减伤 18%）：优先击破引发全屏星爆重创全房敌军并回血 15%！",
    },
}

---7 类房间元信息（供传送门与 HUD 渲染）
Rooms.kindMeta = {
    combat    = { label = "全清试炼", color = "ffd24a", desc = "消灭房内全部守卫完成全清，获得星尘、经验与三选一" },
    gauntlet  = { label = "连波歼灭", color = "ff9f43", desc = "迎战 3 波连续增援（终波含词缀精英），全清获 1.45x 星尘与丰厚经验" },
    survival  = { label = "限时生存", color = "44ddff", desc = "倒计时结束前持续刷怪！坚持存活即净化清场，击杀越多星尘越丰厚" },
    miniboss  = { label = "首领挑战", color = "ff4757", desc = "提前迎战秘境首领（带 Boss 机制），斩首首领即通关，奖 1.75x 星尘与稀有遗物" },
    elite     = { label = "精英悬赏", color = "ff5e5e", desc = "35s 限时击败词缀精英，额外获得高阶装备与稀有遗物" },
    elemental = { label = "元素试炼", color = "5ce1e6", desc = "战斗中触发元素反应达成试炼，获得专属元素遗物" },
    shop      = { label = "黑市营地", color = "66ff88", desc = "消耗星尘购买遗物、高阶基础装备、生命回复或技能书" },
    event     = { label = "虚空奇遇", color = "c066ff", desc = "高风险高回报的随机事件或虚空契约" },
    boss      = { label = "守层首领", color = "ff3333", desc = "击败守层首领，获得传说遗物并进入下一幕" },
}

---限时生存房间配置（倒计时未结束时持续按波次增援刷怪）
Rooms.survival = {
    durationByAct = { [1] = 30.0, [2] = 34.0, [3] = 38.0 },
    spawnInterval = 4.5,
    initialBatchCount = 5,
    batchCount = 3,
    maxAliveBase = 14,
    eliteInterval = 12.0,
    mobHpMult = 0.78,
    killGoldBase = 6,
    killGoldPerFloor = 0.5,
    killGoldCap = 240,
    bonusKillTargetByAct = { [1] = 14, [2] = 16, [3] = 18 },
}

---连波歼灭房间配置（连续 3 波增援全清）
Rooms.gauntlet = {
    totalWaves = 3,
    waveRatios = { 0.45, 0.50, 0.55 },
    minPerWave = 3,
    mobHpMult = 0.85,
}

---首领挑战（普通层秘境小 Boss 战）配置（均使用已验证的非魔免陆地首领 ID）
Rooms.miniBossByAct = {
    [1] = { id = "Ucrl", name = "骸骨先锋·碎甲者",     scale = 1.32, hpMult = 6.2, atkMult = 1.65, armorBonus = 2, shockMult = 1.75 },
    [2] = { id = "Ulic", name = "霜魂祭司·寒渊使者",   scale = 1.32, hpMult = 6.8, atkMult = 1.65, armorBonus = 3, shockMult = 1.80 },
    [3] = { id = "Nplh", name = "炼狱督军·深渊行刑者", scale = 1.35, hpMult = 7.2, atkMult = 1.68, armorBonus = 3, shockMult = 1.85 },
}

---虚空奇遇房事件池（3 选 1 风险收益抉择）
Rooms.events = {
    {
        id = "blood_altar",
        title = "鲜血祭坛",
        desc = "献祭 30% 当前生命，立刻获得 1 件随机稀有/传说遗物",
        costHpPct = 0.30,
        reward = { kind = "relic", minRarity = 3 },
    },
    {
        id = "void_forge",
        title = "虚空锻炉",
        desc = "消耗 80 星尘，立刻获得 1 点额外技能点并回复 35% 生命",
        costGold = 80,
        reward = { kind = "skill_point", amount = 1, healPct = 0.35 },
    },
    {
        id = "greedy_chest",
        title = "鎏金秘匣",
        desc = "免费开启宝箱，获得 180 星尘与 1 件当前层高阶基础装备",
        reward = { kind = "gold_and_equip", gold = 180 },
    },
    {
        id = "void_pact",
        title = "虚空契约",
        desc = "接下来 2 层敌方攻击 +25%，但下 2 次三选一额外获得 +180 星尘与稀有保底",
        pact = { floors = 2, enemyAtkBonus = 0.25, bonusGold = 180, minRarity = 3 },
    },
    {
        id = "spring_sanctuary",
        title = "星辉圣泉",
        desc = "全队（含 AI 伙伴）恢复 100% 生命与法力，并永久 +120 最大生命",
        reward = { kind = "full_heal_and_hp", maxHpBonus = 120 },
    },
}

Rooms.byId.hub_hall = Rooms.byId.arena_main

return Rooms
